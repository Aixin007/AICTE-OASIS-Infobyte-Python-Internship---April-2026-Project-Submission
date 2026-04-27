#!/usr/bin/env python3
"""
NexusChat Server - Multi-room encrypted terminal chat server
Run: python server.py [port]
"""

import socket
import threading
import json
import hashlib
import os
import time
import base64
import struct
from datetime import datetime
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# ─── Config ───────────────────────────────────────────────────────────────────
HOST = "0.0.0.0"
DEFAULT_PORT = 9999
MAX_MSG_SIZE = 10 * 1024 * 1024  # 10MB for media
HISTORY_FILE = "chat_history.json"
USERS_FILE   = "users.json"
SHARED_KEY   = b"NexusChatSecretKey2024!"  # shared symmetric key seed

# ─── Derive Fernet key from shared secret ────────────────────────────────────
def derive_key(secret: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b"nexuschat_salt", iterations=100_000)
    return base64.urlsafe_b64encode(kdf.derive(secret))

FERNET = Fernet(derive_key(SHARED_KEY))

def encrypt(data: str) -> bytes:
    return FERNET.encrypt(data.encode())

def decrypt(data: bytes) -> str:
    return FERNET.decrypt(data).decode()

# ─── Persistence ─────────────────────────────────────────────────────────────
def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            pass
    return default

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

# ─── Server State ─────────────────────────────────────────────────────────────
users    = load_json(USERS_FILE, {})   # {username: hashed_password}
history  = load_json(HISTORY_FILE, {}) # {room: [msg, ...]}
clients  = {}   # {username: {'conn': conn, 'room': room, 'addr': addr}}
rooms    = {"general": set(), "random": set(), "dev": set(), "media": set()}
lock     = threading.Lock()

def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

def send_packet(conn, payload: dict):
    """Send length-prefixed encrypted JSON packet."""
    try:
        raw  = json.dumps(payload)
        enc  = encrypt(raw)
        conn.sendall(struct.pack(">I", len(enc)) + enc)
    except Exception:
        pass

def recv_packet(conn) -> dict | None:
    """Receive length-prefixed encrypted JSON packet."""
    try:
        header = b""
        while len(header) < 4:
            chunk = conn.recv(4 - len(header))
            if not chunk:
                return None
            header += chunk
        length = struct.unpack(">I", header)[0]
        if length > MAX_MSG_SIZE:
            return None
        data = b""
        while len(data) < length:
            chunk = conn.recv(min(length - len(data), 65536))
            if not chunk:
                return None
            data += chunk
        return json.loads(decrypt(data))
    except Exception:
        return None

def broadcast(room: str, payload: dict, exclude: str = None):
    with lock:
        members = list(rooms.get(room, set()))
    for uname in members:
        if uname == exclude:
            continue
        with lock:
            info = clients.get(uname)
        if info:
            send_packet(info["conn"], payload)

def add_history(room: str, entry: dict):
    with lock:
        history.setdefault(room, [])
        history[room].append(entry)
        if len(history[room]) > 500:
            history[room] = history[room][-500:]
    save_json(HISTORY_FILE, history)

def system_msg(room: str, text: str):
    entry = {"type": "system", "room": room, "text": text,
             "ts": datetime.now().strftime("%H:%M:%S")}
    broadcast(room, entry)
    add_history(room, entry)

def get_room_list():
    with lock:
        return {r: len(m) for r, m in rooms.items()}

def get_online_users(room: str):
    with lock:
        return list(rooms.get(room, set()))

def handle_client(conn, addr):
    username = None
    try:
        # ── Auth handshake ────────────────────────────────────────────────────
        pkt = recv_packet(conn)
        if not pkt or pkt.get("type") != "auth":
            conn.close(); return

        action   = pkt.get("action")   # "login" or "register"
        username = pkt.get("username", "").strip()
        password = pkt.get("password", "")

        if not username or len(username) > 20:
            send_packet(conn, {"type": "auth_result", "ok": False,
                               "msg": "Invalid username (max 20 chars)."})
            conn.close(); return

        with lock:
            if action == "register":
                if username in users:
                    send_packet(conn, {"type": "auth_result", "ok": False,
                                       "msg": "Username already taken."})
                    conn.close(); return
                users[username] = hash_pw(password)
                save_json(USERS_FILE, users)
                send_packet(conn, {"type": "auth_result", "ok": True,
                                   "msg": f"Registered as {username}!"})
            elif action == "login":
                if username not in users or users[username] != hash_pw(password):
                    send_packet(conn, {"type": "auth_result", "ok": False,
                                       "msg": "Wrong credentials."})
                    conn.close(); return
                if username in clients:
                    send_packet(conn, {"type": "auth_result", "ok": False,
                                       "msg": "Already logged in from another terminal."})
                    conn.close(); return
                send_packet(conn, {"type": "auth_result", "ok": True,
                                   "msg": f"Welcome back, {username}!"})
            else:
                conn.close(); return

        # ── Join general room ─────────────────────────────────────────────────
        default_room = "general"
        with lock:
            clients[username] = {"conn": conn, "room": default_room, "addr": addr}
            rooms.setdefault(default_room, set()).add(username)

        # Send room list + history
        send_packet(conn, {"type": "room_list", "rooms": get_room_list()})
        send_packet(conn, {"type": "history",   "room": default_room,
                           "messages": history.get(default_room, [])[-50:]})
        send_packet(conn, {"type": "users",     "room": default_room,
                           "users": get_online_users(default_room)})
        system_msg(default_room, f"✦ {username} joined the room.")

        # ── Main message loop ─────────────────────────────────────────────────
        while True:
            pkt = recv_packet(conn)
            if pkt is None:
                break

            t = pkt.get("type")

            if t == "message":
                room = clients[username]["room"]
                text = pkt.get("text", "").strip()
                if not text:
                    continue
                entry = {
                    "type": "message", "room": room,
                    "username": username,
                    "text": text,
                    "ts": datetime.now().strftime("%H:%M:%S")
                }
                broadcast(room, entry, exclude=username)
                add_history(room, entry)
                # Echo back to sender with confirmation
                send_packet(conn, {**entry, "self": True})

            elif t == "media":
                room = clients[username]["room"]
                entry = {
                    "type": "media",
                    "room": room,
                    "username": username,
                    "filename": pkt.get("filename", "file"),
                    "mime": pkt.get("mime", "application/octet-stream"),
                    "data": pkt.get("data", ""),
                    "ts": datetime.now().strftime("%H:%M:%S")
                }
                broadcast(room, entry, exclude=username)
                add_history(room, {**entry, "data": "<binary>"})
                send_packet(conn, {**entry, "self": True})

            elif t == "join_room":
                room_name = pkt.get("room", "").strip().lower()
                old_room  = clients[username]["room"]
                if room_name == old_room:
                    send_packet(conn, {"type": "error", "msg": f"Already in #{room_name}"})
                    continue
                # Leave old room
                with lock:
                    rooms[old_room].discard(username)
                system_msg(old_room, f"✦ {username} left.")
                # Join/create new room
                with lock:
                    rooms.setdefault(room_name, set()).add(username)
                    clients[username]["room"] = room_name
                send_packet(conn, {"type": "room_list",  "rooms": get_room_list()})
                send_packet(conn, {"type": "history",    "room": room_name,
                                   "messages": history.get(room_name, [])[-50:]})
                send_packet(conn, {"type": "users",      "room": room_name,
                                   "users": get_online_users(room_name)})
                system_msg(room_name, f"✦ {username} joined.")

            elif t == "create_room":
                room_name = pkt.get("room", "").strip().lower().replace(" ", "_")
                if not room_name or len(room_name) > 30:
                    send_packet(conn, {"type": "error", "msg": "Invalid room name."})
                    continue
                with lock:
                    rooms.setdefault(room_name, set())
                # notify all connected users
                with lock:
                    all_users = list(clients.values())
                for info in all_users:
                    send_packet(info["conn"], {"type": "room_list", "rooms": get_room_list()})

            elif t == "dm":
                target = pkt.get("to", "")
                text   = pkt.get("text", "").strip()
                with lock:
                    target_info = clients.get(target)
                if not target_info:
                    send_packet(conn, {"type": "error", "msg": f"{target} is not online."})
                    continue
                ts = datetime.now().strftime("%H:%M:%S")
                send_packet(target_info["conn"], {
                    "type": "dm", "from": username, "text": text, "ts": ts
                })
                send_packet(conn, {
                    "type": "dm_sent", "to": target, "text": text, "ts": ts
                })

            elif t == "who":
                room = clients[username]["room"]
                send_packet(conn, {"type": "users", "room": room,
                                   "users": get_online_users(room)})

            elif t == "rooms":
                send_packet(conn, {"type": "room_list", "rooms": get_room_list()})

            elif t == "history_req":
                room = clients[username]["room"]
                send_packet(conn, {"type": "history", "room": room,
                                   "messages": history.get(room, [])[-100:]})

    except Exception as e:
        print(f"[ERR] {username or addr}: {e}")
    finally:
        if username:
            room = None
            with lock:
                info = clients.pop(username, None)
                if info:
                    room = info["room"]
                    rooms.get(room, set()).discard(username)
            if room:
                system_msg(room, f"✦ {username} disconnected.")
        try:
            conn.close()
        except Exception:
            pass
        print(f"[INFO] {username or addr} disconnected.")

def main():
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    srv  = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, port))
    srv.listen(100)
    print(f"""
╔══════════════════════════════════════════╗
║        NexusChat Server v2.0             ║
║  Encrypted · Multi-Room · Multi-Client   ║
╚══════════════════════════════════════════╝
  Listening on port {port}...
  Press Ctrl+C to stop.
""")
    try:
        while True:
            conn, addr = srv.accept()
            print(f"[INFO] Connection from {addr}")
            threading.Thread(target=handle_client, args=(conn, addr),
                             daemon=True).start()
    except KeyboardInterrupt:
        print("\n[INFO] Server shutting down.")
    finally:
        srv.close()

if __name__ == "__main__":
    main()
