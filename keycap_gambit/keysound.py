"""Real mechanical keyboard recordings for the typing school.

Every sound here is a recording of a real keyboard (see sounds/CREDITS.md):
the Mechvibes built-in packs (CC BY 4.0) and the kbs.im switches (MIT). A pack
holds, for each physical key, the press (key going down) and the release (key
coming back up) and when the release happens in the recording, so a keystroke
can be played whole, as recorded, or only one of its halves.

You can add your own Mechvibes packs (folder or .zip, config v1 or v2) in
~/.local/share/keycap-gambit/soundpacks; packs installed by Mechvibes itself
are found too. Decoding .ogg or .mp3 needs ffmpeg; the result is cached.
"""

from __future__ import annotations

import array
import hashlib
import io
import json
import os
import random
import shutil
import subprocess
import threading
import time
import wave
import zipfile
from dataclasses import dataclass

RATE = 44100
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds")

# Physical keys (web KeyboardEvent.code names) by row and column of trainer.Layout.
ROWS = (
    ("Digit1", "Digit2", "Digit3", "Digit4", "Digit5", "Digit6", "Digit7", "Digit8", "Digit9", "Digit0",
     "Minus", "Equal"),
    ("KeyQ", "KeyW", "KeyE", "KeyR", "KeyT", "KeyY", "KeyU", "KeyI", "KeyO", "KeyP", "BracketLeft",
     "BracketRight", "Backslash"),
    ("KeyA", "KeyS", "KeyD", "KeyF", "KeyG", "KeyH", "KeyJ", "KeyK", "KeyL", "Semicolon", "Quote",
     "Backslash"),
    ("KeyZ", "KeyX", "KeyC", "KeyV", "KeyB", "KeyN", "KeyM", "Comma", "Period", "Slash"),
)
SPECIAL = ("Space", "Enter", "Backspace", "Backquote", "IntlBackslash")
CODES = tuple(dict.fromkeys([c for row in ROWS for c in row] + list(SPECIAL)))
# Scancodes used as key names by Mechvibes v1 packs.
SCANCODE = {"Backquote": 41, "Minus": 12, "Equal": 13, "Backspace": 14, "BracketLeft": 26,
            "BracketRight": 27, "Enter": 28, "Semicolon": 39, "Quote": 40, "Backslash": 43,
            "Comma": 51, "Period": 52, "Slash": 53, "Space": 57, "IntlBackslash": 86}
for _i, _c in enumerate("1234567890"):
    SCANCODE["Digit" + _c] = 2 + _i
for _row, _first in (("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
    for _i, _c in enumerate(_row):
        SCANCODE["Key" + _c.upper()] = _first + _i

MODES = ("full", "press", "release")


# ================================================================== catalogue
@dataclass(frozen=True)
class PackInfo:
    id: str
    name: str
    kind: str          # linear tactile clicky topre buckling alps ("" = unknown)
    source: str        # "Mechvibes", "kbs.im" or "user"
    path: str          # .kgs file (built in) or the user's pack folder / zip
    detail: str = ""   # keycaps, notes


BUILTIN = (
    # id, name, kind, detail
    ("mv-eg-oreo", "Everglide Oreo", "linear", ""),
    ("mv-eg-crystal-purple", "Everglide Crystal Purple", "tactile", ""),
    ("mv-mx-black-pbt", "Cherry MX Black", "linear", "PBT"),
    ("mv-mx-black-abs", "Cherry MX Black", "linear", "ABS"),
    ("mv-mx-red-abs", "Cherry MX Red", "linear", "ABS"),
    ("mv-mx-brown-pbt", "Cherry MX Brown", "tactile", "PBT"),
    ("mv-mx-brown-abs", "Cherry MX Brown", "tactile", "ABS"),
    ("mv-mx-blue-pbt", "Cherry MX Blue", "clicky", "PBT"),
    ("mv-mx-blue-abs", "Cherry MX Blue", "clicky", "ABS"),
    ("mv-topre-purple", "Topre Purple Hybrid", "topre", "PBT"),
    ("kb-cream", "NovelKeys Cream", "linear", ""),
    ("kb-holypanda", "Holy Panda", "tactile", ""),
    ("kb-alpaca", "Alpaca", "linear", ""),
    ("kb-turquoise", "Turquoise Tealios", "linear", ""),
    ("kb-blackink", "Gateron Black Ink", "linear", ""),
    ("kb-redink", "Gateron Red Ink", "linear", ""),
    ("kb-mxblack", "Cherry MX Black", "linear", ""),
    ("kb-mxbrown", "Cherry MX Brown", "tactile", ""),
    ("kb-mxblue", "Cherry MX Blue", "clicky", ""),
    ("kb-boxnavy", "Kailh Box Navy", "clicky", ""),
    ("kb-buckling", "IBM Model M", "buckling", ""),
    ("kb-bluealps", "SKCM Blue Alps", "alps", ""),
    ("kb-topre", "Topre", "topre", ""),
)
DEFAULT = "mv-eg-oreo"


def user_dirs() -> list[str]:
    home = os.path.expanduser("~")
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return [os.path.join(data, "keycap-gambit", "soundpacks"),
            os.path.join(data, "mechvibes", "soundpacks", "keyboard"),
            os.path.join(home, ".config", "Mechvibes", "custom")]


def _user_packs() -> list[PackInfo]:
    found = []
    for base in user_dirs():
        try:
            names = sorted(os.listdir(base))
        except OSError:
            continue
        for n in names:
            p = os.path.join(base, n)
            try:
                cfg = _read_config(p)
            except Exception:
                continue
            if not cfg:
                continue
            name = str(cfg.get("name") or n)[:40]
            pid = "user:" + hashlib.sha1(p.encode()).hexdigest()[:10]
            found.append(PackInfo(pid, name, "", "user", p))
    return found


_catalogue: list[PackInfo] | None = None


def catalogue(refresh: bool = False) -> list[PackInfo]:
    global _catalogue
    if _catalogue is None or refresh:
        built = [PackInfo(i, n, k, "Mechvibes" if i.startswith("mv-") else "kbs.im",
                          os.path.join(HERE, i + ".kgs"), d) for i, n, k, d in BUILTIN]
        _catalogue = [p for p in built if os.path.exists(p.path)] + _user_packs()
    return _catalogue


def info(pack_id: str | None) -> PackInfo | None:
    cat = catalogue()
    for p in cat:
        if p.id == pack_id:
            return p
    return next((p for p in cat if p.id == DEFAULT), cat[0] if cat else None)


# ====================================================================== packs
class Pack:
    """Decoded clips of one recording: {code: (press, release, release_at_samples)}."""

    def __init__(self, keys: dict):
        self.keys = dict(keys)
        for c in CODES:                    # keys a pack lacks borrow the nearest one
            if c not in self.keys:
                self.keys[c] = keys.get(_neighbour(c, keys)) or next(iter(keys.values()))

    def clip(self, code: str, mode: str):
        press, release, at = self.keys.get(code) or self.keys["KeyF"]
        if mode == "press" or not release:
            return press, None, 0
        if mode == "release":
            return release, None, 0
        return press, release, at


def _neighbour(code: str, keys: dict) -> str:
    if code == "Backquote":
        return "Digit1"
    if code == "IntlBackslash":
        return "KeyZ"
    if code in ("Space", "Enter", "Backspace"):
        return "KeyF"
    for row in ROWS:
        if code in row:
            i = row.index(code)
            for d in range(1, len(row)):
                for j in (i - d, i + d):
                    if 0 <= j < len(row) and row[j] in keys:
                        return row[j]
    return "KeyF"


def load_builtin(path: str) -> Pack:
    with zipfile.ZipFile(path) as z:
        meta = json.loads(z.read("meta.json"))
        pcm = array.array("h")
        pcm.frombytes(z.read("pcm.raw"))
    keys = {}
    for code, (po, pl, ro, rl, at) in meta["keys"].items():
        keys[code] = (pcm[po:po + pl], pcm[ro:ro + rl] if rl else None, at)
    return Pack(keys)


def write_pack(pack: dict, path: str) -> None:
    """Store converted clips: {"keys": {code: (press, release, at)}, ...meta}."""
    pcm = array.array("h")
    keys = {}
    seen: dict[int, int] = {}                # identical clips are stored once

    def put(c):
        if id(c) not in seen:
            seen[id(c)] = len(pcm)
            pcm.extend(c)
        return seen[id(c)]

    for code, (press, release, at) in pack["keys"].items():
        po = put(press)
        ro = put(release) if release else 0
        keys[code] = [po, len(press), ro, len(release) if release else 0, at]
    meta = {k: v for k, v in pack.items() if k != "keys"}
    meta.update(rate=RATE, keys=keys)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("meta.json", json.dumps(meta, separators=(",", ":")))
        z.writestr("pcm.raw", pcm.tobytes())


# ============================================================ decoding audio
def decode(data: bytes, name: str) -> array.array:
    """Any audio file -> mono s16 at RATE. WAV natively, the rest through ffmpeg."""
    if name.lower().endswith(".wav"):
        try:
            return _decode_wav(data)
        except Exception:
            pass
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg")
    out = subprocess.run([ff, "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(RATE),
                          "-f", "s16le", "pipe:1"], input=data, capture_output=True, timeout=120)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.decode(errors="replace")[:200])
    pcm = array.array("h")
    pcm.frombytes(out.stdout[: len(out.stdout) // 2 * 2])
    return pcm


def _decode_wav(data: bytes) -> array.array:
    with wave.open(io.BytesIO(data)) as w:
        ch, sw, sr = w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(w.getnframes())
    if sw != 2:
        raise ValueError("not 16-bit")
    a = array.array("h")
    a.frombytes(raw)
    if ch > 1:
        a = array.array("h", (sum(a[i:i + ch]) // ch for i in range(0, len(a), ch)))
    if sr != RATE:
        n = int(len(a) * RATE / sr)
        a = array.array("h", (a[min(len(a) - 1, int(i * sr / RATE))] for i in range(n)))
    return a


def _ms(pcm, start_ms: float, end_ms: float):
    a = max(0, int(start_ms * RATE / 1000))
    b = max(a, min(len(pcm), int(end_ms * RATE / 1000)))
    return pcm[a:b]


def _trim(clip, keep_ms: float = 400.0):
    """Start right at the hit (quiet noise before it would make the sound late) and fade the tail."""
    if not clip:
        return clip, 0
    peak = max(abs(v) for v in clip) or 1
    hit = next((i for i, v in enumerate(clip) if abs(v) > peak * 0.3), 0)
    start = max(0, hit - int(RATE * 0.0015))
    end = len(clip)
    while end > start + 1 and abs(clip[end - 1]) < peak * 0.004:
        end -= 1
    end = min(end, start + int(RATE * keep_ms / 1000))
    out = array.array("h", clip[start:end])
    fin = min(len(out), int(RATE * 0.0005))
    for i in range(fin):
        out[i] = int(out[i] * i / fin)
    fade = min(len(out), int(RATE * 0.006))
    for i in range(fade):
        k = len(out) - fade + i
        out[k] = int(out[k] * (fade - i) / fade)
    return out, start


def _loudness(c) -> float:
    n = min(len(c), int(RATE * 0.04))
    return (sum(v * v for v in c[:n]) / n) ** 0.5 if n else 0.0


def _normalize(keys: dict, target: float = 0.06) -> dict:
    """Same loudness for every pack (median RMS of the first 40 ms of the presses), no clipping."""
    levels = sorted(_loudness(p) for p, _r, _a in keys.values())
    ref = levels[len(levels) // 2] if levels else 0
    if not ref:
        return keys
    peaks = sorted(max(abs(v) for v in c) for p, r, _a in keys.values() for c in (p, r) if c)
    g = min(target * 32767 / ref, 0.8 * 32767 / peaks[int(len(peaks) * 0.95)])
    done: dict[int, array.array] = {}

    def sc(c):
        if not c:
            return c
        if id(c) not in done:
            done[id(c)] = array.array("h", (max(-32767, min(32767, int(v * g))) for v in c))
        return done[id(c)]
    return {k: (sc(p), sc(r), at) for k, (p, r, at) in keys.items()}


def _clips_from_segments(pcm, segs) -> tuple | None:
    """Mechvibes timing [[press], [release]] in ms -> (press, release, at)."""
    if not segs:
        return None
    s0, e0 = segs[0][0], segs[0][1]
    press, lead = _trim(_ms(pcm, s0, e0))
    if not press:
        return None
    release, at = None, 0
    if len(segs) > 1:
        s1, e1 = segs[1][0], segs[1][1]
        release, rlead = _trim(_ms(pcm, s1, e1))
        at = int((s1 - s0) * RATE / 1000) - lead + rlead
        if not release or at <= 0:
            release, at = None, 0
    return press, release, at


# ============================================================ Mechvibes packs
def _open(path: str):
    """(read(name) -> bytes, names) for a pack folder or zip (config may sit in a subfolder)."""
    if os.path.isdir(path):
        def read(name):
            with open(os.path.join(path, name), "rb") as f:
                return f.read()
        return read, sorted(os.listdir(path))
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        names = [n for n in z.namelist() if not n.endswith("/")]
        cfg = min((n for n in names if n.endswith("config.json")), key=len, default="")
        prefix = cfg[: -len("config.json")]
        return (lambda name: z.read(prefix + name)), [n[len(prefix):] for n in names if n.startswith(prefix)]
    raise ValueError("not a pack")


def _read_config(path: str) -> dict | None:
    read, names = _open(path)
    if "config.json" not in names:
        return None
    cfg = json.loads(read("config.json").decode("utf-8-sig"))
    return cfg if isinstance(cfg, dict) else None


def convert_mechvibes(path: str) -> dict:
    """Mechvibes pack (v1 or v2, single or multi file) -> {"name", "keys"}."""
    read, _names = _open(path)
    cfg = json.loads(read("config.json").decode("utf-8-sig"))
    defs = cfg.get("definitions") or cfg.get("defs")
    keys = {}
    files: dict[str, array.array] = {}

    def audio(name):
        if name not in files:
            files[name] = decode(read(name), name)
        return files[name]

    if defs:                                     # v2
        multi = cfg.get("definition_method") == "multi"
        for code in CODES:
            d = defs.get(code)
            if not isinstance(d, dict):
                continue
            src = d.get("audio_file") if multi else cfg.get("audio_file")
            if not src:
                continue
            pcm = audio(src)
            timing = d.get("timing") or [[0, len(pcm) * 1000 / RATE]]
            got = _clips_from_segments(pcm, timing[:2])
            if got:
                keys[code] = got
    else:                                        # v1
        defines = cfg.get("defines") or {}
        multi = cfg.get("key_define_type") == "multi"
        for code in CODES:
            d = defines.get(str(SCANCODE.get(code, -1)))
            if not d:
                continue
            if multi:
                if not isinstance(d, str):
                    continue
                pcm = audio(d)
                got = _clips_from_segments(pcm, [[0, len(pcm) * 1000 / RATE]])
            else:
                pcm = audio(cfg.get("sound") or "sound.ogg")
                got = _clips_from_segments(pcm, [[d[0], d[0] + d[1]]])
            if got:
                keys[code] = got
    if not keys:
        raise ValueError("no keys")
    return {"name": cfg.get("name", ""), "keys": _normalize(keys)}


def convert_kbsim(folder: str) -> dict:
    """kbs.im switch folder (press/*.mp3 + release/*.mp3) -> {"keys"}."""

    def clip(side, name):
        p = os.path.join(folder, side, name + ".mp3")
        if not os.path.exists(p):
            return None
        with open(p, "rb") as f:
            return _trim(decode(f.read(), p))[0]

    release = clip("release", "GENERIC")
    at = int(RATE * 0.095)                       # typical time a key is held down
    keys = {}
    row_clip = {r: clip("press", f"GENERIC_R{r + 1}") or clip("press", "GENERIC_R2") for r in range(4)}
    for r, row in enumerate(ROWS):
        for code in row:
            keys.setdefault(code, (row_clip[r], release, at))
    keys["Backquote"] = (row_clip[0], release, at)
    keys["IntlBackslash"] = (row_clip[3], release, at)
    for code, name in (("Space", "SPACE"), ("Enter", "ENTER"), ("Backspace", "BACKSPACE")):
        keys[code] = (clip("press", name) or row_clip[2], clip("release", name) or release, at)
    return {"keys": _normalize(keys)}


def _cache_dir() -> str:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "keycap-gambit", "soundpacks")


def load_user(path: str) -> Pack:
    stamp = f"{path}|{os.path.getmtime(path)}|v1"
    cached = os.path.join(_cache_dir(), hashlib.sha1(stamp.encode()).hexdigest()[:16] + ".kgs")
    if os.path.exists(cached):
        return load_builtin(cached)
    pack = convert_mechvibes(path)
    try:
        os.makedirs(_cache_dir(), exist_ok=True)
        tmp = cached + f".tmp{os.getpid()}"
        write_pack(pack, tmp)
        os.replace(tmp, cached)
    except OSError:
        pass
    return Pack(pack["keys"])


def load(p: PackInfo) -> Pack:
    return load_user(p.path) if p.source == "user" else load_builtin(p.path)


_FALLBACK_ROWS = ("1234567890-=", "qwertyuiop[]\\", "asdfghjkl;'", "zxcvbnm,./")


def code_for(ch: str, layout=None) -> str:
    """Physical key that types ``ch`` (its last stroke) on ``layout``."""
    if ch in (" ", "SPACE"):
        return "Space"
    if ch in ("\n", "ENTER"):
        return "Enter"
    if ch == "BACKSPACE":
        return "Backspace"
    if layout is not None:
        strokes = layout.strokes(ch)
        if strokes:
            _lbl, r, c, _f = strokes[-1]
            if r == 4:
                return "Space"
            if c == -1:
                return "IntlBackslash"
            if 0 <= r < len(ROWS) and 0 <= c < len(ROWS[r]):
                return ROWS[r][c]
    low = ch.lower()
    for r, keys in enumerate(_FALLBACK_ROWS):
        if low in keys:
            return ROWS[r][keys.index(low)]
    return "KeyF"


# ==================================================================== player
class KeyPlayer:
    """Plays the selected pack on its own low-latency stream."""

    def __init__(self, audio):
        from .audio import Mixer
        self.audio = audio
        self.mixer = Mixer(RATE, enabled=audio.enabled, dump_path=os.environ.get("KG_KEYS_DUMP"),
                           name="keys")
        self.packs: dict[str, Pack] = {}
        self.errors: dict[str, str] = {}
        self.current: str | None = None
        self.mode = "full"
        self.layout = None
        self._building: str | None = None
        self._lock = threading.Lock()
        self.rng = random.Random()

    def select(self, pack_id: str | None, mode: str = "full", layout=None) -> None:
        p = info(pack_id)
        self.current = p.id if p else None
        self.mode = mode if mode in MODES else "full"
        self.layout = layout
        self._kick()

    def _kick(self) -> None:
        with self._lock:
            want = self.current
            if want is None or want in self.packs or want in self.errors or self._building:
                return
            self._building = want
        threading.Thread(target=self._build, args=(want,), daemon=True).start()

    def _build(self, pid: str) -> None:
        try:
            pack = load(info(pid))
            with self._lock:
                self.packs[pid] = pack
                for old in [k for k in self.packs if k != self.current][:-4]:
                    del self.packs[old]
        except Exception as e:  # a broken user pack must not break the game
            self.errors[pid] = str(e) or type(e).__name__
        finally:
            with self._lock:
                self._building = None
            self._kick()

    @property
    def ready(self) -> bool:
        return self.current in self.packs

    @property
    def error(self) -> str | None:
        return self.errors.get(self.current or "")

    def wait(self, timeout: float = 3.0) -> bool:
        end = time.monotonic() + timeout
        while not self.ready and self.current not in self.errors and time.monotonic() < end:
            time.sleep(0.01)
        return self.ready

    def press(self, ch: str) -> None:
        pack = self.packs.get(self.current)
        if pack is None or not self.audio.enabled:
            return
        if not self.mixer.active:
            self.mixer.set_enabled(True)
        press, release, at = pack.clip(code_for(ch, self.layout), self.mode)
        g = self.rng.uniform(0.88, 1.0) * self.audio.sfx_vol / 0.8
        self.mixer.play_pcm(press, g)
        if release:
            self.mixer.play_pcm(release, g * 0.95, at / RATE)

    def close(self) -> None:
        self.mixer.close()
