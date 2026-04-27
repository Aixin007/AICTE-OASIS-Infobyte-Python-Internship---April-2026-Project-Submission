#!/usr/bin/env python3
"""
NexusChat Client v2.1 - Windows & Linux/Mac compatible
--------------------------------------------------------
Install:  python -m pip install cryptography windows-curses colorama
Run:      python client.py [host] [port]

Commands:
  /join <room>      Switch room
  /create <room>    Create new room
  /dm <user> <msg>  Direct message
  /who              List users in room
  /rooms            List all rooms
  /history          Reload last 100 messages
  /send <filepath>  Share a file / image
  /vk               Virtual keyboard (emoji/kaomoji picker)
  /clear            Clear chat view
  /quit             Exit
  /help             Show all commands
"""

import sys, os, socket, threading, json, struct, base64, time, mimetypes, re
from datetime import datetime
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# ── Windows curses shim ───────────────────────────────────────────────────────
try:
    import curses
    HAS_CURSES = True
except ImportError:
    try:
        import windows_curses as curses
        sys.modules['curses'] = curses
        HAS_CURSES = True
    except ImportError:
        curses = None
        HAS_CURSES = False

# ─── Encryption (must match server) ──────────────────────────────────────────
SHARED_KEY = b"NexusChatSecretKey2024!"

def derive_key(secret):
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                     salt=b"nexuschat_salt", iterations=100_000)
    return base64.urlsafe_b64encode(kdf.derive(secret))

FERNET = Fernet(derive_key(SHARED_KEY))

def encrypt(data):
    return FERNET.encrypt(data.encode())

def decrypt(data):
    return FERNET.decrypt(data).decode()

def send_packet(conn, payload):
    raw = json.dumps(payload)
    enc = encrypt(raw)
    conn.sendall(struct.pack(">I", len(enc)) + enc)

def recv_packet(conn):
    try:
        hdr = b""
        while len(hdr) < 4:
            c = conn.recv(4 - len(hdr))
            if not c: return None
            hdr += c
        n = struct.unpack(">I", hdr)[0]
        if n > 50 * 1024 * 1024: return None
        data = b""
        while len(data) < n:
            c = conn.recv(min(n - len(data), 65536))
            if not c: return None
            data += c
        return json.loads(decrypt(data))
    except Exception:
        return None

# ─── Virtual Keyboard pages ───────────────────────────────────────────────────
VK_PAGES = {
    "ABC": [
        list("qwertyuiop"),
        list("asdfghjkl"),
        ["SHIFT", "z", "x", "c", "v", "b", "n", "m", "BACK"],
        ["123", "EMOJI", "KAOMOJI", "SPACE", "ENTER"],
    ],
    "ABC_SHIFT": [
        list("QWERTYUIOP"),
        list("ASDFGHJKL"),
        ["shift", "Z", "X", "C", "V", "B", "N", "M", "BACK"],
        ["123", "EMOJI", "KAOMOJI", "SPACE", "ENTER"],
    ],
    "123": [
        list("1234567890"),
        ["-", "/", ":", ";", "(", ")", "$", "&", "@", '"'],
        ["#+=", ".", ",", "?", "!", "'", "BACK"],
        ["ABC", "EMOJI", "KAOMOJI", "SPACE", "ENTER"],
    ],
    "#+=": [
        ["[", "]", "{", "}", "#", "%", "^", "*", "+", "="],
        ["_", "\\", "|", "~", "<", ">", "€", "£", "¥", "·"],
        ["123", ".", ",", "?", "!", "'", "BACK"],
        ["ABC", "EMOJI", "KAOMOJI", "SPACE", "ENTER"],
    ],
    "EMOJI": [
        ["😀", "😂", "🥹", "😍", "🤩", "😎", "🥳", "😭", "😤", "🤯"],
        ["😱", "🥶", "🤔", "🤫", "😴", "🥱", "🤮", "😈", "👻", "💀"],
        ["❤️", "🔥", "✨", "💯", "👍", "👎", "🙏", "💪", "🫶", "🎉"],
        ["🌈", "🚀", "💎", "🎮", "🍕", "🐱", "🌸", "⚡", "🌊", "💫"],
        ["😊", "😋", "🤣", "😘", "🤗", "🤭", "😐", "😑", "😶", "😏"],
        ["ABC", "123", "KAOMOJI", "SPACE", "ENTER"],
    ],
    "KAOMOJI": [
        ["(nod)OvO", "(hug)", "(bear)", "(flip)", "(shrug)"],
        ["(lenny)", "(pleased)", "(disappoint)", "(yay)", "(stare)"],
        ["(mad)", "(happy)", "(meh)", "(cry)", "(shock)"],
        ["(joy)", "(cute)", "(pup)", "(cub)", "(cat)"],
        ["(point_r)", "(point_l)", "(wink)", "(flower)", "(smile)"],
        ["ABC", "123", "EMOJI", "SPACE", "ENTER"],
    ],
}

# Kaomoji lookup (for plain text terminals that can't render Unicode properly)
KAOMOJI_MAP = {
    "(nod)OvO":    "(ﾉ◕ヮ◕)ﾉ",
    "(hug)":       "(づ｡◕‿◕｡)づ",
    "(bear)":      "ʕ•ᴥ•ʔ",
    "(flip)":      "(╯°□°）╯ ┻━┻",
    "(shrug)":     "¯\\_(ツ)_/¯",
    "(lenny)":     "( ͡° ͜ʖ ͡°)",
    "(pleased)":   "(◕‿◕✿)",
    "(disappoint)":"ヽ(°〇°)ﾉ",
    "(yay)":       "\\(^▽^)/",
    "(stare)":     "(•_•)",
    "(mad)":       "(>_<)",
    "(happy)":     "(^_^)",
    "(meh)":       "(-_-)",
    "(cry)":       "(T_T)",
    "(shock)":     "(o_O)",
    "(joy)":       "(≧▽≦)",
    "(cute)":      "(｡◕‿◕｡)",
    "(pup)":       "(ᵔᴥᵔ)",
    "(cub)":       "ʕ•́ᴥ•̀ʔ",
    "(cat)":       "(•ω•)",
    "(point_r)":   "(☞ﾟヮﾟ)☞",
    "(point_l)":   "☜(ﾟヮﾟ☜)",
    "(wink)":      "(^_~)",
    "(flower)":    "(✿◠‿◠)",
    "(smile)":     "(ʘ‿ʘ)",
}

PAGE_ORDER = ["ABC", "123", "#+=", "EMOJI", "KAOMOJI"]

SAVE_DIR = Path("received_files")
SAVE_DIR.mkdir(exist_ok=True)

def save_media(filename, data_b64):
    raw  = base64.b64decode(data_b64)
    dest = SAVE_DIR / filename
    c = 1
    while dest.exists():
        dest = SAVE_DIR / f"{Path(filename).stem}_{c}{Path(filename).suffix}"
        c += 1
    dest.write_bytes(raw)
    return dest

def strip_ansi(s):
    return re.sub(r'\033\[[0-9;]*m', '', s)

def bell():
    sys.stdout.write("\a")
    sys.stdout.flush()

def resolve_kaomoji(text):
    """Replace kaomoji tokens with actual kaomoji."""
    for token, real in KAOMOJI_MAP.items():
        text = text.replace(token, real)
    return text


# ══════════════════════════════════════════════════════════════════════════════
#  APP CORE
# ══════════════════════════════════════════════════════════════════════════════
class NexusChat:
    def __init__(self, host, port):
        self.host      = host
        self.port      = port
        self.conn      = None
        self.username  = ""
        self.room      = "general"
        self.rooms     = {}
        self.users     = []
        self.running   = False
        self.chat_log  = []
        self.log_lock  = threading.Lock()
        self.input_buf = []
        self.cursor    = 0
        self.notifications = []
        self.vk_visible = False
        self.vk_page   = "ABC"
        self.vk_row    = 0
        self.vk_col    = 0
        self.stdscr    = None
        self._draw_fn  = lambda: None

    def connect(self):
        self.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn.connect((self.host, self.port))

    # ── Packet handling ───────────────────────────────────────────────────────
    def handle_packet(self, pkt):
        t = pkt.get("type")
        if t == "message":
            u, ts, tx = pkt.get("username","?"), pkt.get("ts",""), pkt.get("text","")
            if pkt.get("self"):
                self.add_log(f" {ts} [you] {tx}", "self")
            else:
                self.add_log(f" {ts} [{u}] {tx}", "msg"); bell()
        elif t == "media":
            u  = pkt.get("username", "?")
            fn = pkt.get("filename", "file")
            d  = pkt.get("data", "")
            ts = pkt.get("ts", "")
            if d:
                path = save_media(fn, d)
                self.add_log(f" {ts} [{u} shared] {fn} -> {path}", "media")
            else:
                self.add_log(f" {ts} [{u} shared] {fn}", "media")
            if not pkt.get("self"): bell()
        elif t == "system":
            self.add_log(f"  * {pkt.get('text','')}", "system")
        elif t == "history":
            self.room = pkt.get("room", self.room)
            msgs = pkt.get("messages", [])
            self.add_log(f"  -- #{self.room} history ({len(msgs)}) --", "system")
            for m in msgs:
                mt, ts = m.get("type"), m.get("ts","")
                if mt == "message":
                    self.add_log(f" {ts} [{m.get('username','?')}] {m.get('text','')}", "history")
                elif mt == "media":
                    self.add_log(f" {ts} [{m.get('username','?')} shared] {m.get('filename','')}", "history")
                elif mt == "system":
                    self.add_log(f"  * {m.get('text','')}", "system")
            self.add_log("  -- end --", "system")
        elif t == "room_list":
            self.rooms = pkt.get("rooms", {})
        elif t == "users":
            self.users = pkt.get("users", [])
        elif t == "dm":
            frm = pkt.get("from", "?")
            self.add_log(f" {pkt.get('ts','')} [DM from {frm}] {pkt.get('text','')}", "dm")
            self.notifications.append(f"DM from {frm}"); bell()
        elif t == "dm_sent":
            self.add_log(f" {pkt.get('ts','')} [DM -> {pkt.get('to','?')}] {pkt.get('text','')}", "self")
        elif t == "error":
            self.add_log(f"  ! {pkt.get('msg','Error')}", "error")

    def add_log(self, text, kind="msg"):
        with self.log_lock:
            self.chat_log.append({"raw": text, "kind": kind})
            if len(self.chat_log) > 2000:
                self.chat_log = self.chat_log[-2000:]
        if not self.stdscr:
            colors = {
                "self": "\033[96m", "msg": "\033[92m", "system": "\033[93m",
                "error": "\033[91m", "dm": "\033[95m", "media": "\033[95m",
                "history": "\033[90m"
            }
            c = colors.get(kind, "")
            print(f"{c}{strip_ansi(text)}\033[0m")

    # ── Commands ──────────────────────────────────────────────────────────────
    def handle_command(self, line):
        parts = line.split()
        cmd   = parts[0].lower()
        if cmd == "/join" and len(parts) > 1:
            send_packet(self.conn, {"type": "join_room", "room": parts[1]})
        elif cmd == "/create" and len(parts) > 1:
            send_packet(self.conn, {"type": "create_room", "room": parts[1]})
            self.add_log(f"  Creating #{parts[1]}...", "system")
        elif cmd == "/dm" and len(parts) > 2:
            send_packet(self.conn, {"type": "dm", "to": parts[1], "text": " ".join(parts[2:])})
        elif cmd == "/who":
            send_packet(self.conn, {"type": "who"})
        elif cmd == "/rooms":
            send_packet(self.conn, {"type": "rooms"})
        elif cmd == "/history":
            send_packet(self.conn, {"type": "history_req"})
        elif cmd == "/send" and len(parts) > 1:
            self.send_file(parts[1])
        elif cmd == "/vk":
            if HAS_CURSES and self.stdscr:
                self.vk_visible = not self.vk_visible
            else:
                self._plain_vk_menu()
        elif cmd == "/clear":
            with self.log_lock: self.chat_log = []
            if not self.stdscr:
                os.system("cls" if os.name == "nt" else "clear")
        elif cmd == "/help":
            for l in [
                "+----- NexusChat Commands ----------------------------+",
                "| /join <room>         Switch room                    |",
                "| /create <room>       Create room                    |",
                "| /dm <user> <msg>     Direct message                 |",
                "| /who                 Users in current room          |",
                "| /rooms               All rooms + member count       |",
                "| /history             Last 100 messages              |",
                "| /send <file>         Share file or image (max 10MB) |",
                "| /vk                  Virtual keyboard / emoji picker|",
                "| /clear               Clear screen                   |",
                "| /quit                Exit NexusChat                 |",
                "+-----------------------------------------------------+",
            ]: self.add_log(l, "system")
        elif cmd == "/quit":
            self.running = False
        else:
            self.add_log("  ! Unknown command. Type /help", "error")

    def send_file(self, filepath):
        p = Path(filepath)
        if not p.exists():
            self.add_log(f"  ! Not found: {filepath}", "error"); return
        if p.stat().st_size > 10 * 1024 * 1024:
            self.add_log("  ! File too large (max 10 MB)", "error"); return
        mime, _ = mimetypes.guess_type(str(p))
        send_packet(self.conn, {
            "type": "media", "filename": p.name,
            "mime": mime or "application/octet-stream",
            "data": base64.b64encode(p.read_bytes()).decode()
        })
        self.add_log(f"  Sending {p.name}...", "system")

    def submit(self):
        line = resolve_kaomoji("".join(self.input_buf).strip())
        self.input_buf = []; self.cursor = 0
        if not line: return
        if line.startswith("/"):
            self.handle_command(line)
        else:
            send_packet(self.conn, {"type": "message", "text": line})

    # ── Virtual keyboard (curses mode) ────────────────────────────────────────
    def vk_move(self, dr, dc):
        pd = VK_PAGES.get(self.vk_page, [])
        if not pd: return
        self.vk_row = (self.vk_row + dr) % len(pd)
        rl = len(pd[self.vk_row])
        self.vk_col = max(0, min(self.vk_col, rl - 1))
        if dc: self.vk_col = (self.vk_col + dc) % rl

    def vk_press(self):
        pd = VK_PAGES.get(self.vk_page, [])
        if not pd: return
        row = pd[self.vk_row]
        if self.vk_col >= len(row): return
        key = row[self.vk_col]
        if key == "SPACE":
            self.input_buf.insert(self.cursor, " "); self.cursor += 1
        elif key == "ENTER":
            self.submit()
        elif key == "BACK":
            if self.cursor > 0:
                self.input_buf.pop(self.cursor - 1); self.cursor -= 1
        elif key in ("SHIFT", "shift"):
            self.vk_page = "ABC_SHIFT" if self.vk_page == "ABC" else "ABC"
            self.vk_row = self.vk_col = 0
        elif key in PAGE_ORDER:
            self.vk_page = key; self.vk_row = self.vk_col = 0
        else:
            real = KAOMOJI_MAP.get(key, key)
            for ch in real:
                self.input_buf.insert(self.cursor, ch); self.cursor += 1
            if self.vk_page == "ABC_SHIFT":
                self.vk_page = "ABC"

    # ── Plain terminal VK menu ────────────────────────────────────────────────
    def _plain_vk_menu(self):
        os.system("cls" if os.name == "nt" else "clear")
        pages = {
            "1": ("Emoji", [item for row in VK_PAGES["EMOJI"][:-1] for item in row]),
            "2": ("Kaomoji", list(KAOMOJI_MAP.values())),
            "3": ("Symbols", [item for row in VK_PAGES["#+="][:2] for item in row]),
        }
        print("\033[96m")
        print("  +------ Virtual Keyboard --------+")
        print("  |  1) Emoji                      |")
        print("  |  2) Kaomoji                    |")
        print("  |  3) Symbols                    |")
        print("  |  0) Cancel                     |")
        print("  +--------------------------------+\033[0m")
        choice = input("  Page > ").strip()
        if choice not in pages: return
        name, items = pages[choice]
        print(f"\n\033[93m  {name}:\033[0m")
        for i, item in enumerate(items):
            end = "   " if (i+1) % 4 != 0 else "\n"
            print(f"  \033[92m{i+1:>3}\033[0m) {item}", end=end)
        print()
        sel = input("\n  Pick number (0 to cancel) > ").strip()
        if not sel.isdigit(): return
        idx = int(sel) - 1
        if 0 <= idx < len(items):
            chosen = items[idx]
            line   = input(f"  Message (will append: {chosen}) > ").strip()
            text   = (line + " " + chosen).strip() if line else chosen
            send_packet(self.conn, {"type": "message", "text": text})
            self.add_log(f"  Sent: {text}", "self")

    # ── Login ─────────────────────────────────────────────────────────────────
    def login_screen(self):
        print("""\033[96m
  +==========================================================+
  |  NexusChat v2.1                                          |
  |  Encrypted * Multi-Room * Windows Ready                  |
  +==========================================================+\033[0m""")
        print(f"  \033[90mConnected to {self.host}:{self.port}\033[0m\n")
        while True:
            a = input("  \033[93m[L]\033[0mogin  \033[93m[R]\033[0megister  > ").strip().lower()
            if a in ("l", "login"):    action = "login";    break
            if a in ("r", "register"): action = "register"; break
        self.username = input("  Username > ").strip()
        import getpass
        password = getpass.getpass("  Password > ")
        send_packet(self.conn, {"type": "auth", "action": action,
                                "username": self.username, "password": password})
        resp = recv_packet(self.conn)
        if not resp or not resp.get("ok"):
            print(f"\n  \033[91m! {resp.get('msg', 'Failed')}\033[0m")
            self.conn.close(); sys.exit(1)
        print(f"\n  \033[92m> {resp.get('msg')}\033[0m")
        time.sleep(0.4)

    # ── Main run ──────────────────────────────────────────────────────────────
    def run(self):
        try:
            self.connect()
        except Exception as e:
            print(f"\033[91m! Cannot connect to {self.host}:{self.port}: {e}\033[0m")
            sys.exit(1)

        self.login_screen()
        self.running = True

        if HAS_CURSES:
            threading.Thread(target=self._recv_loop_curses, daemon=True).start()
            time.sleep(0.3)
            try:
                curses.wrapper(self._curses_main)
            except Exception as e:
                print(f"TUI error: {e}")
        else:
            threading.Thread(target=self._recv_loop_plain, daemon=True).start()
            time.sleep(0.3)
            self._plain_loop()

        self.running = False
        try: self.conn.close()
        except Exception: pass
        print("\n\033[96mGoodbye from NexusChat!\033[0m\n")

    # ── Recv loops ────────────────────────────────────────────────────────────
    def _recv_loop_curses(self):
        while self.running:
            pkt = recv_packet(self.conn)
            if pkt is None:
                self.add_log("! Disconnected.", "error"); self.running = False; break
            self.handle_packet(pkt)
            try:
                if self.stdscr: self._draw_all(self.stdscr)
            except Exception: pass

    def _recv_loop_plain(self):
        while self.running:
            pkt = recv_packet(self.conn)
            if pkt is None:
                self.add_log("! Disconnected.", "error"); self.running = False; break
            self.handle_packet(pkt)

    # ── Plain terminal loop ───────────────────────────────────────────────────
    def _plain_loop(self):
        print("\033[93m  Type /help for commands, /vk for emoji/kaomoji picker.\033[0m\n")
        while self.running:
            try:
                line = input(f"\033[93m#{self.room}\033[0m > ")
            except (EOFError, KeyboardInterrupt):
                break
            line = line.strip()
            if not line: continue
            if line == "/quit": break
            if line.startswith("/"):
                self.handle_command(line)
            else:
                send_packet(self.conn, {"type": "message", "text": line})

    # ── Curses main ───────────────────────────────────────────────────────────
    def _curses_main(self, stdscr):
        self.stdscr = stdscr
        curses.curs_set(0)
        stdscr.nodelay(True)
        stdscr.keypad(True)
        self._init_colors()
        self._draw_all(stdscr)

        while self.running:
            self._draw_all(stdscr)
            try:
                key = stdscr.get_wch()
            except curses.error:
                time.sleep(0.03); continue

            if isinstance(key, int):
                if key == curses.KEY_RESIZE:
                    pass
                elif key in (curses.KEY_BACKSPACE, 127, 8):
                    if self.cursor > 0:
                        self.input_buf.pop(self.cursor - 1); self.cursor -= 1
                elif key == curses.KEY_LEFT:
                    if self.vk_visible: self.vk_move(0, -1)
                    else: self.cursor = max(0, self.cursor - 1)
                elif key == curses.KEY_RIGHT:
                    if self.vk_visible: self.vk_move(0, 1)
                    else: self.cursor = min(len(self.input_buf), self.cursor + 1)
                elif key == curses.KEY_UP:
                    if self.vk_visible: self.vk_move(-1, 0)
                elif key == curses.KEY_DOWN:
                    if self.vk_visible: self.vk_move(1, 0)
                elif key in (10, 13, curses.KEY_ENTER):
                    if self.vk_visible: self.vk_press()
                    else: self.submit()
                elif key == curses.KEY_F5:
                    self.vk_visible = not self.vk_visible
                elif key == curses.KEY_DC:
                    if self.cursor < len(self.input_buf):
                        self.input_buf.pop(self.cursor)
                elif key == curses.KEY_HOME:
                    self.cursor = 0
                elif key == curses.KEY_END:
                    self.cursor = len(self.input_buf)
            elif isinstance(key, str):
                o = ord(key)
                if o in (10, 13):
                    if self.vk_visible: self.vk_press()
                    else: self.submit()
                elif o == 27:
                    self.vk_visible = False
                elif o >= 32 or o > 127:
                    self.input_buf.insert(self.cursor, key); self.cursor += 1

        stdscr.clear(); stdscr.refresh()

    def _init_colors(self):
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_CYAN,    -1)
        curses.init_pair(2, curses.COLOR_GREEN,   -1)
        curses.init_pair(3, curses.COLOR_YELLOW,  -1)
        curses.init_pair(4, curses.COLOR_RED,     -1)
        curses.init_pair(5, curses.COLOR_MAGENTA, -1)
        curses.init_pair(6, curses.COLOR_WHITE,   -1)
        curses.init_pair(7, curses.COLOR_BLACK,   curses.COLOR_CYAN)
        curses.init_pair(8, curses.COLOR_BLACK,   curses.COLOR_WHITE)
        curses.init_pair(9, curses.COLOR_BLACK,   curses.COLOR_CYAN)
        curses.init_pair(10, curses.COLOR_BLACK,  curses.COLOR_YELLOW)

    def _kind_pair(self, kind):
        return {
            "self":    curses.color_pair(1),
            "msg":     curses.color_pair(2),
            "system":  curses.color_pair(3),
            "error":   curses.color_pair(4),
            "dm":      curses.color_pair(5),
            "media":   curses.color_pair(5),
            "history": curses.color_pair(6),
        }.get(kind, 0)

    def _draw_all(self, s):
        if not s: return
        try:
            rows, cols = s.getmaxyx()
            s.erase()
            sw = min(22, max(10, cols // 5))
            cw = cols - sw

            vk_h = 0
            if self.vk_visible:
                vk_h = len(VK_PAGES.get(self.vk_page, [])) + 4

            hdr_h  = 3
            inp_h  = 3
            chat_h = max(1, rows - hdr_h - inp_h - vk_h)

            # ── Header ────────────────────────────────────────────────────────
            try:
                hw = s.derwin(hdr_h, cols, 0, 0)
                hw.bkgd(' ', curses.color_pair(9) | curses.A_BOLD)
                hw.erase()
                title = f" NexusChat v2.1  |  #{self.room}  |  {self.username} "
                rm    = "  ".join(f"#{r}({c})" for r, c in list(self.rooms.items())[:5])
                hw.addstr(0, 0, title[:cols-1], curses.color_pair(9) | curses.A_BOLD)
                hw.addstr(1, 0, f" {rm}"[:cols-1], curses.color_pair(9))
                hw.addstr(2, 0, ("-" * (cols-1))[:cols-1], curses.color_pair(9))
                hw.refresh()
            except curses.error: pass

            # ── Chat area ─────────────────────────────────────────────────────
            try:
                cwin = s.derwin(chat_h, cw, hdr_h, 0)
                cwin.erase()
                with self.log_lock:
                    log = list(self.chat_log)
                lines = []
                for e in log:
                    raw  = strip_ansi(e["raw"])
                    pair = self._kind_pair(e["kind"])
                    while len(raw) > cw - 1:
                        lines.append((raw[:cw-1], pair))
                        raw = "  " + raw[cw-1:]
                    lines.append((raw, pair))
                vis = lines[max(0, len(lines) - chat_h):]
                for i, (ln, pair) in enumerate(vis):
                    if i >= chat_h: break
                    try: cwin.addstr(i, 0, ln[:cw-1], pair)
                    except curses.error: pass
                cwin.refresh()
            except curses.error: pass

            # ── Sidebar ───────────────────────────────────────────────────────
            try:
                sbh = rows - hdr_h
                swin = s.derwin(sbh, sw, hdr_h, cw)
                swin.erase(); swin.border()
                swin.addstr(0, 1, " Online "[:sw-2], curses.color_pair(3) | curses.A_BOLD)
                avail = sbh - 4
                for i, u in enumerate(self.users[:avail]):
                    mk  = ">" if u == self.username else " "
                    col = curses.color_pair(1) if u == self.username else curses.color_pair(2)
                    try: swin.addstr(i+1, 1, f"{mk}{u}"[:sw-2], col)
                    except curses.error: pass
                sep = min(len(self.users) + 2, sbh - 8)
                try:
                    swin.addstr(sep, 1, " Rooms "[:sw-2], curses.color_pair(3))
                    for j, (r, c) in enumerate(list(self.rooms.items())[:sbh-sep-4]):
                        mk  = "*" if r == self.room else " "
                        col = curses.color_pair(1) if r == self.room else 0
                        swin.addstr(sep+1+j, 1, f"{mk}#{r}({c})"[:sw-2], col)
                except curses.error: pass
                try: swin.addstr(sbh-2, 1, "F5=/vk kbd"[:sw-2], curses.color_pair(6))
                except curses.error: pass
                swin.refresh()
            except curses.error: pass

            # ── Input bar ─────────────────────────────────────────────────────
            iy = rows - inp_h - vk_h
            try:
                iwin = s.derwin(inp_h, cols, iy, 0)
                iwin.erase(); iwin.border()
                prompt  = f"#{self.room} > "
                buf_str = "".join(self.input_buf)
                full    = prompt + buf_str
                mx      = cols - 2
                if len(full) > mx: full = full[len(full)-mx:]
                iwin.addstr(1, 1, full[:cols-2], curses.A_BOLD)
                cx = min(1 + len(full), cols - 2)
                try: iwin.addstr(1, cx, "|", curses.color_pair(1) | curses.A_BLINK)
                except curses.error: pass
                iwin.refresh()
            except curses.error: pass

            # ── Virtual Keyboard ──────────────────────────────────────────────
            if self.vk_visible:
                vy = rows - vk_h
                page_data = VK_PAGES.get(self.vk_page, [])
                try:
                    vwin = s.derwin(vk_h, cols, vy, 0)
                    vwin.erase(); vwin.border()
                    # Tab bar
                    tx = 1
                    for pg in PAGE_ORDER:
                        lbl  = f" {pg} "
                        attr = (curses.color_pair(7) | curses.A_BOLD) if pg == self.vk_page \
                               else curses.color_pair(8)
                        try: vwin.addstr(1, tx, lbl[:cols-tx-1], attr)
                        except curses.error: pass
                        tx += len(lbl) + 1
                    # Keys
                    for ri, row in enumerate(page_data):
                        widths = []
                        for k in row:
                            if k == "SPACE":                            widths.append(10)
                            elif k in ("ENTER","SHIFT","shift","BACK"): widths.append(6)
                            elif k in ("EMOJI","KAOMOJI","#+=","ABC","123"): widths.append(8)
                            elif len(k) > 4:                            widths.append(max(len(k)+2, 8))
                            else:                                        widths.append(4)
                        total = sum(widths) + len(row) - 1
                        sx    = max(1, (cols - total) // 2)
                        cx2   = sx
                        for ci, key in enumerate(row):
                            kw    = widths[ci]
                            label = ("SPACE" if key == "SPACE" else key).center(kw)
                            sel   = (ri == self.vk_row and ci == self.vk_col)
                            if sel:
                                attr = curses.color_pair(7) | curses.A_BOLD
                            elif key in ("SHIFT","shift","ENTER","BACK","ABC","123",
                                         "#+=","EMOJI","KAOMOJI"):
                                attr = curses.color_pair(10) | curses.A_BOLD
                            else:
                                attr = curses.color_pair(8)
                            try: vwin.addstr(ri+2, cx2, label[:cols-cx2-1], attr)
                            except curses.error: pass
                            cx2 += kw + 1
                    vwin.refresh()
                except curses.error: pass

            # ── Notification badge ─────────────────────────────────────────────
            if self.notifications:
                msg = f" ! {self.notifications[-1]} "
                nx  = cols - len(msg) - 2
                if nx > 0:
                    try: s.addstr(hdr_h, nx, msg, curses.color_pair(5) | curses.A_BOLD)
                    except curses.error: pass

            s.refresh()
        except curses.error: pass


# ─── Entry point ──────────────────────────────────────────────────────────────
def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9999

    if not HAS_CURSES:
        print("\033[93m")
        print("  windows-curses not found. Running in plain terminal mode.")
        print("  For the full TUI: python -m pip install windows-curses")
        print("\033[0m")

    NexusChat(host, port).run()

if __name__ == "__main__":
    main()