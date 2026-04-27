# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  USER CONFIG
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MUSIC_FOLDER   = r"C:\Users\Annika Dubey\Music"
GEMINI_API_KEY = "AIzaSyDkPdVySlbcAmTF6Nl-SfA1gBeHY-ZeJLQ"         
OPENAI_API_KEY = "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"
USER_NAME      = "Boss"
WAKE_WORD      = "jarvis"    
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import tkinter as tk
from tkinter import font as tkfont
import threading, time, math, random, os, re
import subprocess, webbrowser, datetime, glob, queue, sys

try:
    import speech_recognition as sr
    SR_OK = True
except ImportError:
    SR_OK = False

try:
    import pyttsx3
    TTS_OK = True
except ImportError:
    TTS_OK = False

try:
    import pygame
    pygame.mixer.init()
    PG_OK = True
except ImportError:
    PG_OK = False

try:
    import requests
    REQ_OK = True
except ImportError:
    REQ_OK = False

try:
    import wikipedia
    WIKI_OK = True
except ImportError:
    WIKI_OK = False

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  PALETTE  — Deep Cyberpunk
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
BG       = "#000000"
PANEL    = "#04080f"
CYAN     = "#00f5ff"
CYAN2    = "#00bfff"
PINK     = "#ff2d78"
PURPLE   = "#9b00ff"
GREEN    = "#00ff9d"
DIMGRAY  = "#1a2535"
TEXTMAIN = "#b8e8ff"
TEXTDIM  = "#2a4055"
BORDER   = "#0a1f33"
WHITE    = "#e8f8ff"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  TTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class TTS:
    """Uses Windows SAPI via PowerShell — avoids pyttsx3 COM thread crash."""
    def __init__(self):
        self.q     = queue.Queue()
        self._sp   = False
        self._win  = sys.platform == "win32"
        self._voice = ""
        self._pyttsx = None

        if self._win:
            try:
                res = subprocess.run(
                    ["powershell", "-Command",
                     "Add-Type -AssemblyName System.Speech; "
                     "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                     "$s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }"],
                    capture_output=True, text=True, timeout=8)
                voices = [l.strip() for l in res.stdout.strip().splitlines() if l.strip()]
                print(f"[TTS] SAPI voices: {voices}")
                for v in voices:
                    if any(x in v.lower() for x in ["zira","hazel","eva"]):
                        self._voice = v; break
                if not self._voice and voices:
                    self._voice = voices[0]
                print(f"[TTS] Using: {self._voice or 'default'}")
            except Exception as e:
                print(f"[TTS] SAPI probe failed: {e}")
                self._win = False

        if not self._win and TTS_OK:
            try:
                self._pyttsx = pyttsx3.init()
                self._pyttsx.setProperty('rate', 160)
                print("[TTS] pyttsx3 fallback ready")
            except Exception as e:
                print(f"[TTS] pyttsx3 also failed: {e}")

        threading.Thread(target=self._worker, daemon=True).start()

    def say(self, text):
        text = re.sub(r"[◈◎◉●♪►▶◼⬤]", "", text).strip()
        print(f"[JARVIS SPEAKS]: {text}")
        self.q.put(text)

    def _worker(self):
        while True:
            text = self.q.get()
            if not text:
                continue
            self._sp = True
            try:
                if self._win:
                    safe = text.replace("'", " ").replace('"', " ")
                    vc   = f"$s.SelectVoice('{self._voice}'); " if self._voice else ""
                    cmd  = (
                        "Add-Type -AssemblyName System.Speech; "
                        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                        "$s.Volume=100; $s.Rate=0; "
                        f"{vc}$s.Speak('{safe}');"
                    )
                    subprocess.run(
                        ["powershell", "-WindowStyle", "Hidden", "-Command", cmd],
                        capture_output=True, timeout=30)
                elif self._pyttsx:
                    self._pyttsx.say(text)
                    self._pyttsx.runAndWait()
            except Exception as e:
                print(f"[TTS] speak error: {e}")
            self._sp = False

    @property
    def speaking(self): return self._sp

tts = TTS()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  CONTINUOUS VOICE LISTENER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class VoiceLoop:
    """Runs in background, always listening. Puts recognised text into .result_q"""
    def __init__(self):
        self.result_q = queue.Queue()
        self.active   = False
        self.paused   = False   # paused while TTS speaks
        self._thread  = None
        if SR_OK:
            self.rec = sr.Recognizer()
            self.rec.pause_threshold       = 0.8
            self.rec.dynamic_energy_threshold = True

    def start(self):
        if not SR_OK: return
        self.active  = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self.active = False

    def _loop(self):
        while self.active:
            if self.paused or tts.speaking:
                time.sleep(0.2)
                continue
            try:
                with sr.Microphone() as src:
                    self.rec.adjust_for_ambient_noise(src, duration=0.3)
                    audio = self.rec.listen(src, timeout=4, phrase_time_limit=12)
                text = self.rec.recognize_google(audio).lower()
                self.result_q.put(text)
            except (sr.WaitTimeoutError, sr.UnknownValueError):
                pass
            except Exception as e:
                time.sleep(0.5)

voice_loop = VoiceLoop()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  BRAIN
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class Brain:
    def __init__(self):
        self.notes        = []
        self.music_on     = False
        self.current_song = None

    def process(self, raw: str):
        """Returns (spoken_reply, info_panel_text|None)"""
        t = raw.lower().strip()
        info = None

        # ── greet ──────────────────────────────────────────
        if any(w in t for w in ["hello","hi jarvis","hey jarvis","good morning","good night"]):
            h = datetime.datetime.now().hour
            g = "Morning" if h<12 else "Afternoon" if h<18 else "Evening"
            return f"Good {g}, {USER_NAME}.", None

        # ── time / date ─────────────────────────────────────
        if re.search(r"\btime\b", t):
            return f"It's {datetime.datetime.now().strftime('%I:%M %p')}.", None
        if re.search(r"\bdate\b|\btoday\b|\bday\b", t):
            return f"Today is {datetime.datetime.now().strftime('%A, %d %B %Y')}.", None

        # ── web search ──────────────────────────────────────
        m = re.search(r"(?:search|google|look up|find)\s+(?:for\s+)?(.+)", t)
        if m:
            q = m.group(1).strip()
            url = f"https://www.google.com/search?q={q.replace(' ','+')}"
            self._open_edge(url)
            return f"Searching for '{q}'.", None

        # ── open site ───────────────────────────────────────
        m = re.search(r"open\s+(youtube|github|gmail|reddit|wikipedia|linkedin|twitter|instagram|spotify)(\s|$)", t)
        if m:
            s = m.group(1)
            sites = {"youtube":"https://youtube.com","github":"https://github.com",
                     "gmail":"https://mail.google.com","reddit":"https://reddit.com",
                     "wikipedia":"https://wikipedia.org","linkedin":"https://linkedin.com",
                     "twitter":"https://twitter.com","instagram":"https://instagram.com",
                     "spotify":"https://open.spotify.com"}
            webbrowser.open(sites.get(s,"https://"+s+".com"))
            return f"Opening {s.capitalize()}.", None

        # ── music ───────────────────────────────────────────
        if re.search(r"play\s+music|play\s+song|play\s+something|start\s+music", t):
            r, i = self._play_music()
            return r, i
        if re.search(r"next\s+(song|track)", t):
            r, i = self._play_music()
            return r, i
        if re.search(r"stop\s+music|pause\s+music|stop\s+playing", t):
            if PG_OK: pygame.mixer.music.stop(); self.music_on = False
            return "Music stopped.", None
        m = re.search(r"play\s+(.+)", t)
        if m:
            r, i = self._play_music(name=m.group(1))
            return r, i

        # ── math ────────────────────────────────────────────
        if re.search(r"calculat|compute|what(?:'s| is)\s+[\d]|solve", t):
            ans, detail = self._calc(t)
            return ans, detail

        # ── weather ─────────────────────────────────────────
        m = re.search(r"weather\s+(?:in\s+)?(.+)", t)
        if m:
            r, i = self._weather(m.group(1).strip())
            return r, i
        if "weather" in t:
            r, i = self._weather("Lucknow")
            return r, i

        # ── wiki / knowledge ────────────────────────────────
        m = re.search(r"(?:what is|who is|tell me about|explain|define)\s+(.+)", t)
        if m:
            r, i = self._wiki(m.group(1))
            return r, i

        # ── notes ───────────────────────────────────────────
        m = re.search(r"(?:note|write down|remember that)\s+(.+)", t)
        if m:
            self.notes.append(m.group(1))
            return f"Noted, {USER_NAME}.", None
        if re.search(r"my notes|show notes|read notes", t):
            if not self.notes: return "No notes saved.", None
            txt = "\n".join(f"• {n}" for n in self.notes)
            return f"You have {len(self.notes)} note{'s' if len(self.notes)>1 else ''}. I'll show them.", txt

        # ── reminder ────────────────────────────────────────
        m = re.search(r"remind me (?:to\s+)?(.+?)(?:\s+at\s+(.+))?$", t)
        if m:
            task = m.group(1); when = m.group(2)
            return f"Reminder set{' for '+when if when else ''}: {task}.", None

        # ── lock ────────────────────────────────────────────
        if "lock" in t and ("computer" in t or "screen" in t or "workstation" in t):
            if sys.platform=="win32":
                subprocess.run(["rundll32.exe","user32.dll,LockWorkStation"])
            return "Locking your workstation.", None

        # ── fun ─────────────────────────────────────────────
        if "joke" in t:
            jokes = [
                "Why do programmers prefer dark mode? Because light attracts bugs!",
                "I tried recursion once. I tried recursion once. I tried recursion once.",
                "A SQL query walks into a bar, sees two tables and asks: 'Can I join you?'",
                "There are 10 kinds of people — those who understand binary, and those who don't.",
            ]
            return random.choice(jokes), None
        if "flip" in t and "coin" in t:
            return f"It's {'Heads' if random.random()>0.5 else 'Tails'}!", None
        if re.search(r"roll\s+(?:a\s+)?dice?", t):
            return f"You rolled a {random.randint(1,6)}!", None

        # ── status / help ────────────────────────────────────
        if re.search(r"how are you|your status|systems check", t):
            return f"All systems nominal, {USER_NAME}. Running at full capacity.", None
        if re.search(r"what can you do|help|commands|capabilities", t):
            h = ("I can: search the web, open sites, play your music, check weather, "
                 "answer questions, do math, take notes, set reminders, tell jokes, and more.")
            return h, ("CAPABILITIES\n\n"
                       "• Search Google  — 'search for black holes'\n"
                       "• Open sites     — 'open YouTube'\n"
                       "• Play music     — 'play music' / 'play [song name]'\n"
                       "• Weather        — 'weather in Delhi'\n"
                       "• Wikipedia      — 'what is quantum computing'\n"
                       "• Math           — 'calculate 234 times 17'\n"
                       "• Notes          — 'note that...'\n"
                       "• Reminders      — 'remind me to...'\n"
                       "• Lock screen    — 'lock the computer'\n"
                       "• Fun            — 'tell me a joke' / 'flip a coin'")

        # ── AI fallback ──────────────────────────────────────
        if GEMINI_API_KEY:
            ans = self._gemini(raw)
            return f"Here's what I found. {ans[:120]}...", ans
        if OPENAI_API_KEY:
            ans = self._openai(raw)
            return f"Here's what I found. {ans[:120]}...", ans

        return (f"I didn't quite catch that, {USER_NAME}. "
                "Try rephrasing, or say 'help' for a list of commands."), None

    # ── helpers ──────────────────────────────────────────────────────────────
    def _open_edge(self, url):
        for p in [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                  r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]:
            if os.path.exists(p):
                subprocess.Popen([p, url]); return
        webbrowser.open(url)

    def _play_music(self, name=None):
        if not PG_OK: return "pygame not installed.", None
        if not os.path.isdir(MUSIC_FOLDER):
            return f"Music folder not found. Please update MUSIC_FOLDER in the script.", None
        files = []
        for ext in ["*.mp3","*.wav","*.ogg","*.flac","*.m4a"]:
            files += glob.glob(os.path.join(MUSIC_FOLDER,"**",ext), recursive=True)
        if not files: return "No music files found in your music folder.", None

        track = None
        if name:
            name_clean = re.sub(r"[^a-z0-9\s]", "", name.lower()).strip()
            name_words = set(name_clean.split())
            best_score, best_file = 0, None
            for f in files:
                base = os.path.splitext(os.path.basename(f))[0]
                base_clean = re.sub(r"[^a-z0-9\s]", "", base.lower())
                base_words = set(base_clean.split())
                # score: number of query words found in filename
                score = len(name_words & base_words)
                if score > best_score:
                    best_score, best_file = score, f
                # also try simple substring match
                if name_clean in base_clean and score == 0:
                    best_score, best_file = 1, f
            track = best_file if best_score > 0 else None
            if not track:
                return f"Couldn't find '{name}' in your music folder. Playing something random instead.", None
                track = random.choice(files)
        if not track:
            track = random.choice(files)

        try:
            pygame.mixer.music.load(track)
            pygame.mixer.music.play()
            self.music_on     = True
            self.current_song = os.path.basename(track)
            name_spoken = os.path.splitext(self.current_song)[0]
            return f"Playing {name_spoken}.", f"♪  NOW PLAYING\n\n{self.current_song}"
        except Exception as e:
            return f"Playback error: {e}", None

    def _calc(self, text):
        expr = text.lower().strip()

        # Step 1: remove filler words BEFORE anything else
        for filler in ["calculate", "compute", "what is", "what's", "solve",
                        "the answer to", "how much is", "how many is"]:
            expr = expr.replace(filler, " ")

        # Step 2: replace word operators with SPACED symbol versions
        # Order matters — longer phrases first
        replacements = [
            ("multiplied by",  " * "),
            ("divided by",     " / "),
            ("to the power of"," ** "),
            ("to the power",   " ** "),
            ("plus",           " + "),
            ("minus",          " - "),
            ("times",          " * "),
            ("over",           " / "),
            ("squared",        " **2 "),
            ("cubed",          " **3 "),
            ("percent of",     " /100* "),
            ("percent",        " /100 "),
            ("x",              " * "),   # spoken "x" as multiply
        ]
        for word, sym in replacements:
            # only replace whole words
            expr = re.sub(r'\b' + re.escape(word) + r'\b', sym, expr)

        # Step 3: strip everything not valid in a math expression
        expr = re.sub(r"[^0-9\+\-\*\/\(\)\.\s]", "", expr)

        # Step 4: collapse multiple spaces into one
        expr = re.sub(r"\s+", " ", expr).strip()

        # Step 5: remove spaces that are NOT between a number and operator
        # "243 * 17" → keep spaces around operator, then remove the spaces
        # so "243 * 17" → "243*17"
        expr = re.sub(r"\s*\*\*\s*", "**", expr)
        expr = re.sub(r"\s*\*\s*",   "*",  expr)
        expr = re.sub(r"\s*\/\s*",   "/",  expr)
        expr = re.sub(r"\s*\+\s*",   "+",  expr)
        # minus is tricky — only collapse if flanked by digit or )
        expr = re.sub(r"(\d)\s*\-\s*(\d)", r"\1-\2", expr)

        # Step 6: remove any remaining whitespace
        expr = expr.replace(" ", "")

        if not expr or not re.search(r"\d", expr):
            return "I couldn't parse that. Try: 'calculate 243 times 17'.", None

        try:
            result = eval(expr, {"__builtins__": {}}, {})
            if isinstance(result, float) and result == int(result):
                result = int(result)
            # make result readable
            result_str = f"{result:,}" if isinstance(result, int) else f"{result:.4f}".rstrip('0').rstrip('.')
            detail = (f"CALCULATION\n\n"
                      f"  Input      : {text}\n"
                      f"  Expression : {expr}\n"
                      f"  Result     : {result_str}")
            return f"The answer is {result_str}.", detail
        except Exception as e:
            return f"Couldn't evaluate '{expr}'. Try: 'calculate 10 times 5 plus 3'.", None

    def _weather(self, city):
        if not REQ_OK: return "requests not installed.", None
        try:
            r = requests.get(f"https://wttr.in/{city.replace(' ','+')}?format=j1", timeout=6)
            d = r.json()["current_condition"][0]
            temp  = d["temp_C"]
            feels = d["FeelsLikeC"]
            desc  = d["weatherDesc"][0]["value"]
            humid = d["humidity"]
            wind  = d["windspeedKmph"]
            spoken = f"In {city.title()}, it's {desc}, {temp} degrees."
            detail = (f"WEATHER  —  {city.upper()}\n\n"
                      f"  Condition  : {desc}\n"
                      f"  Temperature: {temp}°C  (feels {feels}°C)\n"
                      f"  Humidity   : {humid}%\n"
                      f"  Wind       : {wind} km/h")
            return spoken, detail
        except Exception as e:
            return f"Couldn't fetch weather.", None

    def _wiki(self, topic):
        if not REQ_OK:
            return "Requests library not available.", None
        try:
            # Step 1: search for best matching title
            s = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action":"query","list":"search","srsearch":topic,
                        "srlimit":1,"format":"json","utf8":1},
                timeout=8, headers={"User-Agent":"JarvisBot/1.0"}
            )
            s.raise_for_status()
            search_data = s.json()
            results = search_data.get("query", {}).get("search", [])
            if not results:
                return f"I couldn't find anything on {topic}.", None
            title = results[0]["title"]

            # Step 2: get plain-text extract for that title
            e = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={"action":"query","titles":title,"prop":"extracts",
                        "exintro":1,"explaintext":1,"format":"json","utf8":1},
                timeout=8, headers={"User-Agent":"JarvisBot/1.0"}
            )
            e.raise_for_status()
            pages   = e.json().get("query", {}).get("pages", {})
            extract = next(iter(pages.values())).get("extract", "").strip()

            if not extract:
                return f"Found '{title}' but the page had no summary.", None

            # clean up excessive newlines
            extract = re.sub(r"\n{3,}", "\n\n", extract).strip()

            # spoken = first 2 sentences, max 260 chars
            sents      = re.split(r'(?<=[.!?])\s+', extract)
            spoken_txt = " ".join(sents[:2])[:260]
            spoken     = f"Here's what I found about {title}. {spoken_txt}"

            # panel = up to 900 chars
            panel = f"WIKIPEDIA  —  {title.upper()}\n\n" + extract[:900]
            if len(extract) > 900:
                panel += "..."

            return spoken, panel

        except requests.exceptions.ConnectionError:
            return "No internet connection to reach Wikipedia.", None
        except Exception as e:
            return f"Wikipedia lookup failed: {str(e)[:80]}", None

    def _gemini(self, text):
        try:
            url  = "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent"
            body = {"contents":[{"parts":[{"text":text}]}]}
            r    = requests.post(f"{url}?key={GEMINI_API_KEY}",
                                 json=body, timeout=12)
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e: return str(e)

    def _openai(self, text):
        try:
            h = {"Authorization":f"Bearer {OPENAI_API_KEY}","Content-Type":"application/json"}
            b = {"model":"gpt-3.5-turbo",
                 "messages":[{"role":"system","content":"You are JARVIS, a concise AI assistant."},
                              {"role":"user","content":text}],
                 "max_tokens":300}
            r = requests.post("https://api.openai.com/v1/chat/completions",
                              headers=h, json=b, timeout=12)
            return r.json()["choices"][0]["message"]["content"]
        except Exception as e: return str(e)

brain = Brain()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  GUI
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class GUI:
    STATES = {
        "STANDBY":    (TEXTDIM,  0.0),
        "LISTENING":  (CYAN,     0.6),
        "PROCESSING": (PURPLE,   0.4),
        "SPEAKING":   (PINK,     0.9),
    }

    def __init__(self, root):
        self.root  = root
        self.root.title("J.A.R.V.I.S")
        self.root.configure(bg=BG)
        self.root.geometry("1280x800")
        self.root.minsize(1000, 650)

        self.state     = "STANDBY"
        self.amp       = 0.0        # 0‒1 halo amplitude
        self.t0        = time.time()
        self.particles = []
        self.scan_y    = 0          # scan-line y position

        self._fonts()
        self._layout()
        self._spawn_particles(55)
        self._poll_voice()          # check voice queue every 100 ms
        self._animate()
        self._greet()

        # fullscreen toggle
        self.fullscreen = False
        self.root.bind("<F11>",  self._toggle_fs)
        self.root.bind("<Escape>", self._exit_fs)

        # start listening
        voice_loop.start()

    # ── fonts ──────────────────────────────────────────────
    def _fonts(self):
        self.fT  = tkfont.Font(family="Courier New", size=14, weight="bold")
        self.fS  = tkfont.Font(family="Courier New", size=8,  weight="bold")
        self.fL  = tkfont.Font(family="Courier New", size=10)
        self.fI  = tkfont.Font(family="Courier New", size=11)
        self.fIN = tkfont.Font(family="Courier New", size=12)
        self.fBIG= tkfont.Font(family="Courier New", size=9,  weight="bold")

    # ── layout ─────────────────────────────────────────────
    def _layout(self):
        # ── top bar ─────────────────────────────────────────
        bar = tk.Frame(self.root, bg=PANEL, height=44)
        bar.pack(fill=tk.X)
        bar.pack_propagate(False)

        tk.Label(bar, text="◈  J · A · R · V · I · S",
                 font=self.fT, bg=PANEL, fg=CYAN).pack(side=tk.LEFT, padx=18, pady=10)
        tk.Label(bar, text="JUST A RATHER VERY INTELLIGENT SYSTEM",
                 font=self.fS, bg=PANEL, fg=TEXTDIM).pack(side=tk.LEFT, pady=10)

        self.lbl_clock = tk.Label(bar, text="", font=self.fS, bg=PANEL, fg=CYAN2)
        self.lbl_clock.pack(side=tk.RIGHT, padx=18)
        tk.Button(bar, text="⛶", font=self.fT, bg=PANEL, fg=TEXTDIM,
                  bd=0, relief=tk.FLAT, cursor="hand2",
                  activebackground=PANEL, activeforeground=CYAN,
                  command=self._toggle_fs).pack(side=tk.RIGHT, padx=8)
        self._tick()

        # ── main 3-column body ───────────────────────────────
        body = tk.Frame(self.root, bg=BG)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4,0))

        # LEFT — info panel ──────────────────────────────────
        left = tk.Frame(body, bg=BG, width=310)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0,6))
        left.pack_propagate(False)

        tk.Label(left, text="◈  INTEL DISPLAY", font=self.fS,
                 bg=BG, fg=TEXTDIM).pack(anchor=tk.W, pady=(6,2))

        info_wrap = tk.Frame(left, bg=BORDER, bd=1)
        info_wrap.pack(fill=tk.BOTH, expand=True, pady=(0,6))

        self.info_box = tk.Text(
            info_wrap, bg="#020b14", fg=GREEN,
            font=self.fI, bd=0, relief=tk.FLAT,
            wrap=tk.WORD, state=tk.DISABLED,
            padx=12, pady=10, insertbackground=CYAN,
            selectbackground=DIMGRAY,
        )
        self.info_box.pack(fill=tk.BOTH, expand=True)

        # mic toggle button
        self.btn_mic = tk.Button(
            left, text="◉  MIC: ON" if SR_OK else "◎  MIC: OFFLINE",
            font=self.fS, bg=PANEL, fg=CYAN if SR_OK else TEXTDIM,
            activebackground=DIMGRAY, activeforeground=CYAN,
            relief=tk.FLAT, bd=0, padx=16, pady=7, cursor="hand2",
            command=self._toggle_mic,
        )
        self.btn_mic.pack(fill=tk.X, pady=2)

        # CENTRE — visualiser ────────────────────────────────
        mid = tk.Frame(body, bg=BG)
        mid.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.cv = tk.Canvas(mid, bg=BG, highlightthickness=0)
        self.cv.pack(fill=tk.BOTH, expand=True)

        self.lbl_state = tk.Label(mid, text="● STANDBY", font=self.fBIG,
                                  bg=BG, fg=TEXTDIM)
        self.lbl_state.pack(pady=(2,4))

        # RIGHT — dialogue log ────────────────────────────────
        right = tk.Frame(body, bg=BG, width=320)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(6,0))
        right.pack_propagate(False)

        tk.Label(right, text="◈  DIALOGUE LOG", font=self.fS,
                 bg=BG, fg=TEXTDIM).pack(anchor=tk.W, pady=(6,2))

        log_wrap = tk.Frame(right, bg=BORDER, bd=1)
        log_wrap.pack(fill=tk.BOTH, expand=True, pady=(0,4))

        self.log = tk.Text(
            log_wrap, bg="#02080f", fg=TEXTMAIN,
            font=self.fL, bd=0, relief=tk.FLAT,
            wrap=tk.WORD, state=tk.DISABLED,
            padx=10, pady=8,
        )
        self.log.pack(fill=tk.BOTH, expand=True)
        sb = tk.Scrollbar(log_wrap, command=self.log.yview,
                          bg=PANEL, troughcolor=BG, activebackground=CYAN)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.log.config(yscrollcommand=sb.set)
        self.log.tag_configure("you",    foreground=CYAN2,  font=self.fL)
        self.log.tag_configure("jarvis", foreground=CYAN,   font=self.fL)
        self.log.tag_configure("sys",    foreground=TEXTDIM,font=self.fS)
        self.log.tag_configure("err",    foreground=PINK)

        # input row
        row = tk.Frame(right, bg=BG)
        row.pack(fill=tk.X, pady=(0,2))
        tk.Label(row, text="❯", font=self.fIN, bg=BG, fg=CYAN).pack(side=tk.LEFT, padx=(0,4))
        self.entry = tk.Entry(
            row, font=self.fIN, bg="#020b14", fg=TEXTMAIN,
            insertbackground=CYAN, relief=tk.FLAT, bd=0,
            highlightthickness=1, highlightcolor=CYAN, highlightbackground=BORDER,
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7, padx=(0,6))
        self.entry.bind("<Return>", self._on_type)
        self.history = []; self.hidx = -1
        self.entry.bind("<Up>",   self._hup)
        self.entry.bind("<Down>", self._hdn)
        tk.Button(row, text="▶", font=self.fS,
                  bg=CYAN2, fg=BG, activebackground=CYAN,
                  relief=tk.FLAT, bd=0, padx=10, pady=7, cursor="hand2",
                  command=self._on_type).pack(side=tk.LEFT)

        # ── status bar ───────────────────────────────────────
        bot = tk.Frame(self.root, bg=PANEL, height=24)
        bot.pack(fill=tk.X, side=tk.BOTTOM)
        bot.pack_propagate(False)
        self.lbl_status = tk.Label(
            bot,
            text=f"  MIC:{'ON' if SR_OK else 'OFF'}  ·  TTS:{'ON' if TTS_OK else 'OFF'}  ·  MUSIC:{'ON' if PG_OK else 'OFF'}  ·  F11=FULLSCREEN  ·  ESC=EXIT FULLSCREEN",
            font=self.fS, bg=PANEL, fg=TEXTDIM,
        )
        self.lbl_status.pack(side=tk.LEFT, padx=10, pady=3)
        self.lbl_track = tk.Label(bot, text="", font=self.fS, bg=PANEL, fg=GREEN)
        self.lbl_track.pack(side=tk.RIGHT, padx=10)

    # ── fullscreen ─────────────────────────────────────────
    def _toggle_fs(self, e=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)
    def _exit_fs(self, e=None):
        self.fullscreen = False
        self.root.attributes("-fullscreen", False)

    # ── clock ──────────────────────────────────────────────
    def _tick(self):
        self.lbl_clock.config(text=datetime.datetime.now().strftime("  %H:%M:%S  ·  %a %d %b %Y  "))
        self.root.after(1000, self._tick)

    # ── particles ──────────────────────────────────────────
    def _spawn_particles(self, n):
        for _ in range(n):
            self.particles.append({
                "a": random.uniform(0, 2*math.pi),
                "r": random.uniform(90, 210),
                "s": random.uniform(0.004, 0.014),
                "z": random.uniform(1.0, 3.5),
                "ph":random.uniform(0, 2*math.pi),
                "col": random.choice([CYAN, CYAN2, PURPLE, PINK]),
            })

    # ── animation ──────────────────────────────────────────
    def _animate(self):
        self._draw()
        self.root.after(28, self._animate)

    def _draw(self):
        cv = self.cv
        W  = cv.winfo_width();  H = cv.winfo_height()
        if W < 10 or H < 10: return
        cx = W/2;  cy = H/2
        cv.delete("all")
        t = time.time() - self.t0

        # ── target amplitude by state ────────────────────────
        target_amp = {
            "STANDBY":    0.05,
            "LISTENING":  0.55 + 0.3*math.sin(t*7),
            "PROCESSING": 0.35 + 0.15*math.sin(t*12),
            "SPEAKING":   0.8  + 0.18*math.sin(t*9),
        }.get(self.state, 0.05)
        self.amp += (target_amp - self.amp) * 0.12

        col = self.STATES.get(self.state, (CYAN, 0.5))[0]

        # ── scanline (subtle) ───────────────────────────────
        self.scan_y = (self.scan_y + 2) % H
        cv.create_line(0, self.scan_y, W, self.scan_y,
                       fill=self._alpha(CYAN, 0.04), width=1)

        # ── grid lines ──────────────────────────────────────
        for gx in range(0, W, 60):
            cv.create_line(gx, 0, gx, H, fill=self._alpha(CYAN, 0.03), width=1)
        for gy in range(0, H, 60):
            cv.create_line(0, gy, W, gy, fill=self._alpha(CYAN, 0.03), width=1)

        # ── outer deco rings ────────────────────────────────
        for r, a, dash in [(205, 0.06, (4,8)), (195, 0.10, (2,12)), (185, 0.15, None)]:
            kw = {"fill":"", "outline":self._alpha(CYAN2, a), "width":1}
            if dash: kw["dash"] = dash
            cv.create_oval(cx-r, cy-r, cx+r, cy+r, **kw)

        # ── spinning arcs ────────────────────────────────────
        angle = (t * 45) % 360
        for i, (r, spd, clr, n, gap) in enumerate([
            (175, 1.0, CYAN,   16, 14),
            (162, -0.7, CYAN2, 10, 20),
            (148, 1.3, PURPLE, 8,  25),
        ]):
            seg = 360/n
            off = (t*spd*30) % 360
            for j in range(n):
                a1 = off + j*seg
                a2 = a1 + seg - gap
                cv.create_arc(cx-r, cy-r, cx+r, cy+r,
                              start=a1, extent=seg-gap,
                              style=tk.ARC, outline=clr, width=2 if i==0 else 1)

        # ── halo wave ────────────────────────────────────────
        self._draw_halo(cv, cx, cy, t, col)

        # ── inner glow core ──────────────────────────────────
        core = 68 + self.amp*14
        for dr, a in [(28,0.04),(20,0.09),(13,0.18),(7,0.35),(2,0.7)]:
            cv.create_oval(cx-core-dr, cy-core-dr, cx+core+dr, cy+core+dr,
                           fill="", outline=self._alpha(col, a), width=1)
        cv.create_oval(cx-core, cy-core, cx+core, cy+core,
                       fill="#010b17", outline=col, width=2)

        # ── core label ───────────────────────────────────────
        cv.create_text(cx, cy-12, text="J.A.R.V.I.S",
                       font=("Courier New",14,"bold"), fill=col)
        cv.create_text(cx, cy+8,  text=self.state,
                       font=("Courier New", 7,"bold"), fill=self._alpha(col, 0.7))

        # ── particles ────────────────────────────────────────
        for p in self.particles:
            p["a"] += p["s"]
            r = p["r"] + self.amp*20*math.sin(t*2+p["ph"])
            px = cx + r*math.cos(p["a"])
            py = cy + r*math.sin(p["a"])
            a  = 0.4 + 0.5*abs(math.sin(t*1.2+p["ph"]))
            c  = self._alpha(p["col"], a*0.8)
            z  = p["z"]
            cv.create_oval(px-z, py-z, px+z, py+z, fill=c, outline="")

        # ── HUD bars ─────────────────────────────────────────
        labels = ["SYS","CPU","NET","AI "]
        speeds = [0.17, 0.29, 0.41, 0.13]
        for i,(lab,spd) in enumerate(zip(labels, speeds)):
            val = int(25 + 70*abs(math.sin(t*spd + i*1.3)))
            bx, by = 12, 80 + i*26
            bw = 95
            cv.create_text(bx, by, text=f"{lab} {val:02d}%",
                           font=("Courier New",7,"bold"), fill=TEXTDIM, anchor=tk.W)
            cv.create_rectangle(bx, by+10, bx+bw, by+16, fill="#050f1e", outline="")
            bar_col = CYAN if val<70 else PINK if val>85 else CYAN2
            cv.create_rectangle(bx, by+10, bx+int(bw*val/100), by+16,
                                fill=bar_col, outline="")

    def _draw_halo(self, cv, cx, cy, t, col):
        """Multi-layer frequency-style halo — looks like the screenshot reference."""
        base = 95
        rings = [
            # (n_pts, freq1, freq2, amp_mult, radius_add, color, width, alpha)
            (180, 5,  11,  1.00, 0,  col,    2, 1.0),
            (180, 7,  13,  0.70, 12, CYAN2,  1, 0.6),
            (180, 3,  9,   0.45, 22, PURPLE, 1, 0.4),
            (180, 9,  17,  0.25, 30, PINK,   1, 0.3),
        ]
        for n, f1, f2, amul, radd, clr, width, base_alpha in rings:
            pts = []
            r0 = base + radd
            for i in range(n+1):
                ang = 2*math.pi*i/n
                w = (self.amp * amul * 32 *
                     (0.55*math.sin(f1*ang + t*6) +
                      0.45*math.sin(f2*ang - t*8)))
                r = r0 + w
                pts.append((cx + r*math.cos(ang), cy + r*math.sin(ang)))
            if len(pts) < 3: continue
            flat = [c for pt in pts for c in pt]
            # glow pass
            cv.create_line(*flat, fill=self._alpha(clr, base_alpha*self.amp*0.5),
                           width=width+3, smooth=True)
            # sharp pass
            cv.create_line(*flat, fill=self._alpha(clr, base_alpha*(0.3+self.amp*0.7)),
                           width=width, smooth=True)

    @staticmethod
    def _alpha(hex_col, a):
        a = max(0.0, min(1.0, a))
        r = int(int(hex_col[1:3],16)*a)
        g = int(int(hex_col[3:5],16)*a)
        b = int(int(hex_col[5:7],16)*a)
        return f"#{r:02x}{g:02x}{b:02x}"

    # ── voice poll (checks queue every 100 ms) ─────────────
    def _poll_voice(self):
        try:
            while True:
                text = voice_loop.result_q.get_nowait()
                self._log("you", text, "you")
                threading.Thread(target=self._respond, args=(text,), daemon=True).start()
        except queue.Empty:
            pass
        self.root.after(100, self._poll_voice)

    def _toggle_mic(self):
        if not SR_OK:
            self._log("sys","SpeechRecognition not installed.","err"); return
        if voice_loop.active:
            voice_loop.stop()
            self.btn_mic.config(text="◎  MIC: OFF", fg=TEXTDIM)
        else:
            voice_loop.start()
            self.btn_mic.config(text="◉  MIC: ON",  fg=CYAN)

    # ── text input ─────────────────────────────────────────
    def _on_type(self, e=None):
        text = self.entry.get().strip()
        if not text: return
        self.entry.delete(0, tk.END)
        self.history.append(text); self.hidx = len(self.history)
        self._log("you", text, "you")
        threading.Thread(target=self._respond, args=(text,), daemon=True).start()

    def _hup(self, e=None):
        if self.hidx > 0:
            self.hidx -= 1
            self.entry.delete(0,tk.END); self.entry.insert(0, self.history[self.hidx])
    def _hdn(self, e=None):
        if self.hidx < len(self.history)-1:
            self.hidx += 1
            self.entry.delete(0,tk.END); self.entry.insert(0, self.history[self.hidx])
        else:
            self.hidx = len(self.history); self.entry.delete(0,tk.END)

    # ── respond pipeline ───────────────────────────────────
    def _respond(self, text):
        self._set_state("PROCESSING")
        spoken, info = brain.process(text)
        # update info panel
        if info:
            self.root.after(0, lambda: self._set_info(info))
        # log
        self.root.after(0, lambda: self._log("jarvis", spoken, "jarvis"))
        # speak
        self._set_state("SPEAKING")
        tts.say(spoken)
        while tts.speaking: time.sleep(0.08)
        self._set_state("LISTENING" if voice_loop.active else "STANDBY")
        # track label
        if brain.music_on:
            self.root.after(0, lambda: self.lbl_track.config(
                text=f"♪ {brain.current_song[:28]}"))

    # ── log helpers ────────────────────────────────────────
    def _log(self, who, msg, tag):
        self.root.after(0, lambda: self._log_main(who, msg, tag))

    def _log_main(self, who, msg, tag):
        self.log.config(state=tk.NORMAL)
        pfx = {"you":"\n[YOU]    ","jarvis":"\n[JARVIS] ","sys":"\n[SYS]    ","err":"\n[ERR]    "}.get(tag,"\n> ")
        self.log.insert(tk.END, pfx, tag)
        self.log.insert(tk.END, msg, tag)
        self.log.see(tk.END)
        self.log.config(state=tk.DISABLED)

    def _set_info(self, text):
        self.info_box.config(state=tk.NORMAL)
        self.info_box.delete("1.0", tk.END)
        self.info_box.insert(tk.END, text)
        self.info_box.config(state=tk.DISABLED)

    def _set_state(self, s):
        self.state = s
        col = self.STATES.get(s, (TEXTDIM, 0))[0]
        self.root.after(0, lambda: self.lbl_state.config(text=f"● {s}", fg=col))

    # ── greeting ───────────────────────────────────────────
    def _greet(self):
        self._log_main("sys", "Systems online.", "sys")
        self._log_main("sys", f"Voice: {'ACTIVE' if SR_OK else 'OFFLINE'}", "sys")
        msg = f"Online, {USER_NAME}. What do you need?"
        self._log_main("jarvis", msg, "jarvis")
        threading.Thread(target=tts.say, args=(msg,), daemon=True).start()
        self._set_state("LISTENING" if SR_OK else "STANDBY")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if __name__ == "__main__":
    root = tk.Tk()
    app  = GUI(root)
    root.mainloop()


# py -3.11 jarvis_v2.py