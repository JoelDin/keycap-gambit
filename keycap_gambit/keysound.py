"""Real mechanical keyboard recordings for the typing school.

Every sound is a recording of a real keyboard (credits in sounds/CREDITS.md):
the Mechvibes packs (CC BY 4.0), kbs.im (MIT), the Sony keyboard sound dataset
(MIT, cut by Switchtone), and CC0 recordings from Freesound (some cut by
Mechanify, the rest by tools/slicer.py). A pack holds, for each physical key,
the press (key going down), the release (key coming back up) and when the
release happens in the recording.

How it plays, after what Mechvibes, Klack, Mechanify and kbs.im do:

* In terminals that report real key down / up events (kitty protocol, see
  kbproto.py) the press sounds when the key goes down and the release when it
  really comes back up. Holding a key down makes no extra sound.
* Elsewhere only typed characters arrive, so the release is played after a
  natural hold time, and auto-repeat (a held key) is recognised and kept quiet.
* Each key sits where it is on the keyboard in stereo, every stroke gets a
  slightly different pitch and level (±3 %), and a tone control makes the
  board deeper or brighter.

You can add your own Mechvibes packs (folder or .zip, config v1 or v2) in
~/.local/share/keycap-gambit/soundpacks; packs installed by Mechvibes itself
are found too. Decoding .ogg or .mp3 needs ffmpeg; the result is cached.
"""

from __future__ import annotations

import array
import hashlib
import io
import json
import math
import os
import random
import shutil
import subprocess
import sys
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
SPECIAL = ("Space", "Enter", "Backspace", "Backquote", "IntlBackslash", "Tab", "CapsLock", "ShiftLeft",
           "ShiftRight", "ControlLeft", "ControlRight", "AltLeft", "AltRight", "MetaLeft", "Escape",
           "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight")
CODES = tuple(dict.fromkeys([c for row in ROWS for c in row] + list(SPECIAL)))
BIG_KEYS = ("Space", "Enter", "Backspace", "ShiftLeft", "ShiftRight", "Tab", "CapsLock")
# Key names used by Mechvibes v1 packs (libuiohook key codes).
SCANCODE = {"Backquote": 41, "Minus": 12, "Equal": 13, "Backspace": 14, "BracketLeft": 26,
            "BracketRight": 27, "Enter": 28, "Semicolon": 39, "Quote": 40, "Backslash": 43,
            "Comma": 51, "Period": 52, "Slash": 53, "Space": 57, "IntlBackslash": 86, "Escape": 1,
            "Tab": 15, "CapsLock": 58, "ShiftLeft": 42, "ShiftRight": 54, "ControlLeft": 29,
            "AltLeft": 56, "MetaLeft": 3675, "AltRight": 3640, "ControlRight": 3613,
            "ArrowUp": 57416, "ArrowLeft": 57419, "ArrowRight": 57421, "ArrowDown": 57424}
for _i, _c in enumerate("1234567890"):
    SCANCODE["Digit" + _c] = 2 + _i
for _row, _first in (("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
    for _i, _c in enumerate(_row):
        SCANCODE["Key" + _c.upper()] = _first + _i

MODES = ("full", "press", "release")
TONES = ("normal", "deep", "bright")


def key_x(code: str) -> float:
    """Left-right position of a key on the board, 0 .. 1."""
    for r, row in enumerate(ROWS):
        if code in row:
            c = row.index(code)
            if code == "Backslash":
                c = 12 if r == 1 else 11
            return (c + (0.5, 1.5, 1.8, 2.3)[r]) / 14.5
    return {"Space": 0.45, "Enter": 0.93, "Backspace": 0.96, "Backquote": 0.02, "IntlBackslash": 0.1,
            "Tab": 0.03, "CapsLock": 0.04, "ShiftLeft": 0.07, "ShiftRight": 0.9, "ControlLeft": 0.03,
            "ControlRight": 0.88, "AltLeft": 0.2, "AltRight": 0.68, "MetaLeft": 0.12, "Escape": 0.02,
            "ArrowUp": 0.92, "ArrowDown": 0.92, "ArrowLeft": 0.87, "ArrowRight": 0.97}.get(code, 0.5)


# ================================================================== catalogue
@dataclass(frozen=True)
class PackInfo:
    id: str
    name: str
    kind: str          # linear tactile clicky topre alps buckling typewriter scissor membrane ("" unknown)
    source: str        # where the recording comes from, see SOURCES
    path: str          # .kgs file (built in) or the user's pack folder / zip
    detail: str = ""   # keycaps, keyboard, notes
    author: str = ""   # who recorded it


SOURCES = {
    "Mechvibes": ("CC BY 4.0", "Hai Nguyen"),
    "kbs.im": ("MIT", "Thomas Lai"),
    "Freesound": ("CC0", ""),
    "Mechanify": ("CC0", ""),          # Freesound / OpenGameArt recordings cut by Mechanify
    "Sony": ("MIT", "Sony Corporation"),
    "user": ("", ""),
}

BUILTIN = (
    # id, name, kind, source, detail (keycaps / keyboard), recorded by
    ("mv-eg-oreo", "Everglide Oreo", "linear", "Mechvibes", "", "Hai Nguyen"),
    ("fs-thocky", "Thocky custom", "linear", "Freesound", "", "aliyahb"),
    ("kb-cream", "NovelKeys Cream", "linear", "kbs.im", "", "Thomas Lai"),
    ("mf-mx-red", "Cherry MX Red", "linear", "Mechanify", "", "handygaber"),
    ("mv-mx-red-abs", "Cherry MX Red", "linear", "Mechvibes", "ABS", "Hai Nguyen"),
    ("st-linear", "Red switches", "linear", "Sony", "", "Sony Keyboard Sound Dataset"),
    ("mv-mx-black-pbt", "Cherry MX Black", "linear", "Mechvibes", "PBT", "Hai Nguyen"),
    ("mv-mx-black-abs", "Cherry MX Black", "linear", "Mechvibes", "ABS", "Hai Nguyen"),
    ("fs-leopold-black", "Leopold FC980M", "linear", "Freesound", "Cherry MX Black", "ujonathan"),
    ("kb-mxblack", "Cherry MX Black", "linear", "kbs.im", "", "Thomas Lai"),
    ("mf-gateron-black", "Gateron Black", "linear", "Mechanify", "", "el_boss"),
    ("kb-blackink", "Gateron Black Ink", "linear", "kbs.im", "", "Thomas Lai"),
    ("kb-redink", "Gateron Red Ink", "linear", "kbs.im", "", "Thomas Lai"),
    ("kb-alpaca", "Alpaca", "linear", "kbs.im", "", "Thomas Lai"),
    ("kb-turquoise", "Turquoise Tealios", "linear", "kbs.im", "", "Thomas Lai"),
    ("fs-razer-yellow", "Razer Yellow", "linear", "Freesound", "", "loganzsound"),
    ("fs-whitefox", "WhiteFox", "linear", "Freesound", "", "grcekh"),
    ("fs-custom", "Custom mechanical", "linear", "Freesound", "", "tofu_delivery"),
    ("kb-holypanda", "Holy Panda", "tactile", "kbs.im", "", "Thomas Lai"),
    ("mv-eg-crystal-purple", "Everglide Crystal Purple", "tactile", "Mechvibes", "", "Hai Nguyen"),
    ("mv-mx-brown-pbt", "Cherry MX Brown", "tactile", "Mechvibes", "PBT", "Hai Nguyen"),
    ("mv-mx-brown-abs", "Cherry MX Brown", "tactile", "Mechvibes", "ABS", "Hai Nguyen"),
    ("fs-kinesis-brown", "Kinesis Advantage", "tactile", "Freesound", "Cherry MX Brown", "DarcyConroy"),
    ("kb-mxbrown", "Cherry MX Brown", "tactile", "kbs.im", "", "Thomas Lai"),
    ("mf-mx-clear", "Cherry MX Clear", "tactile", "Mechanify", "", "humi74"),
    ("fs-baby-kangaroo", "Gateron Baby Kangaroo", "tactile", "Freesound", "", "redpanda69"),
    ("st-tactile", "Tactile switches", "tactile", "Freesound", "", "Dustin_Davis"),
    ("mv-mx-blue-pbt", "Cherry MX Blue", "clicky", "Mechvibes", "PBT", "Hai Nguyen"),
    ("mv-mx-blue-abs", "Cherry MX Blue", "clicky", "Mechvibes", "ABS", "Hai Nguyen"),
    ("mf-mx-blue", "Cherry MX Blue", "clicky", "Mechanify", "", "UberBosser"),
    ("kb-mxblue", "Cherry MX Blue", "clicky", "kbs.im", "", "Thomas Lai"),
    ("st-clicky", "Blue switches", "clicky", "Sony", "", "Sony Keyboard Sound Dataset"),
    ("fs-gateron-blue", "Gateron Blue", "clicky", "Freesound", "", "forfii"),
    ("fs-box-jade", "Kailh Box Jade", "clicky", "Freesound", "", "el_boss"),
    ("kb-boxnavy", "Kailh Box Navy", "clicky", "kbs.im", "", "Thomas Lai"),
    ("mf-classic", "Cherry KC 1000", "clicky", "Mechanify", "", "unicaegames"),
    ("mv-topre-purple", "Topre Purple Hybrid", "topre", "Mechvibes", "PBT", "Hai Nguyen"),
    ("fs-hhkb", "HHKB Professional", "topre", "Freesound", "", "grcekh"),
    ("kb-topre", "Topre", "topre", "kbs.im", "", "Thomas Lai"),
    ("kb-buckling", "IBM Model M", "buckling", "kbs.im", "", "Thomas Lai"),
    ("fs-model-f", "IBM Model F", "buckling", "Freesound", "", "Fractal_"),
    ("fs-buckling", "Buckling spring", "buckling", "Freesound", "", "nakkivene66"),
    ("kb-bluealps", "SKCM Blue Alps", "alps", "kbs.im", "", "Thomas Lai"),
    ("fs-apple-alps", "Apple Standard Keyboard", "alps", "Freesound", "Alps SKCM Orange", "robni7"),
    ("fs-omnikey", "Omnikey 101", "alps", "Freesound", "", "zrrion"),
    ("fs-technics", "Technics", "alps", "Freesound", "", "zrrion"),
    ("fs-typewriter", "Electric typewriter", "typewriter", "Freesound", "", "zrrion"),
    ("fs-macbook", "MacBook Pro 2013", "scissor", "Freesound", "", "Sadiquecat"),
    ("fs-membrane", "Office keyboard", "membrane", "Freesound", "", "Robhog"),
)
KIND_ORDER = ("linear", "tactile", "clicky", "topre", "buckling", "alps", "typewriter", "scissor",
              "membrane", "")
DEFAULT = "mv-eg-oreo"


def user_dirs() -> list[str]:
    from .save import app_dir
    home = os.path.expanduser("~")
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    dirs = [os.path.join(app_dir(), "soundpacks"),
            os.path.join(data, "mechvibes", "soundpacks", "keyboard"),
            os.path.join(home, ".config", "Mechvibes", "custom")]
    appdata = os.environ.get("APPDATA")
    if appdata:
        dirs.append(os.path.join(appdata, "Mechvibes", "custom"))
    if sys.platform == "darwin":
        dirs.append(os.path.join(home, "Library", "Application Support", "Mechvibes", "custom"))
    return dirs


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
    """Built-in packs grouped by switch type, then the user's."""
    global _catalogue
    if _catalogue is None or refresh:
        built = [PackInfo(i, n, k, s, os.path.join(HERE, i + ".kgs"), d, a) for i, n, k, s, d, a in BUILTIN]
        built = [p for p in built if os.path.exists(p.path)]
        built.sort(key=lambda p: KIND_ORDER.index(p.kind) if p.kind in KIND_ORDER else 99)
        _catalogue = built + _user_packs()
    return _catalogue


def info(pack_id: str | None) -> PackInfo | None:
    cat = catalogue()
    for p in cat:
        if p.id == pack_id:
            return p
    return next((p for p in cat if p.id == DEFAULT), cat[0] if cat else None)


# ====================================================================== packs
def _onepole(clip, fc: float) -> list:
    a = 1 - math.exp(-2 * math.pi * fc / RATE)
    y = 0.0
    out = [0.0] * len(clip)
    for i, x in enumerate(clip):
        y += a * (x - y)
        out[i] = y
    return out


def _tone(clip, tone: str):
    """deep: softer highs (like a thicker case or o-rings); bright: crisper top end."""
    if not clip or tone == "normal":
        return clip
    if tone == "deep":
        lp = _onepole(clip, 1800)
        lp2 = _onepole(lp, 3500)
        y = [0.8 * a + 0.2 * x for a, x in zip(lp2, clip)]
    else:
        lp = _onepole(clip, 2500)
        y = [x + 0.9 * (x - a) for a, x in zip(lp, clip)]
    n = min(len(clip), int(RATE * 0.04))
    e0 = sum(v * v for v in clip[:n]) ** 0.5
    e1 = sum(v * v for v in y[:n]) ** 0.5 or 1.0
    g = min(3.0, e0 / e1)
    return array.array("h", (max(-32767, min(32767, int(v * g))) for v in y))


def _resample(clip, f: float):
    """Play ``clip`` f times faster (f > 1 = higher pitch), linear interpolation."""
    n = int(len(clip) / f)
    out = array.array("h", bytes(2 * n))
    last = len(clip) - 1
    for i in range(n):
        p = i * f
        k = int(p)
        if k >= last:
            out[i] = clip[last]
        else:
            fr = p - k
            out[i] = int(clip[k] + (clip[k + 1] - clip[k]) * fr)
    return out


class Pack:
    """Decoded clips of one recording: {code: (press, release, release_at_samples)}."""

    PITCHES = (1.0, 0.97, 1.03)

    def __init__(self, keys: dict):
        self.keys = dict(keys)
        for c in CODES:                    # keys a pack lacks borrow the nearest one
            if c not in self.keys:
                self.keys[c] = keys.get(_neighbour(c, keys)) or next(iter(keys.values()))
        self._var: dict = {}

    def clip(self, code: str, mode: str = "full"):
        """(first sound, release or None, release_at) for a keystroke played without key-up events."""
        press, release, at = self.keys.get(code) or self.keys["KeyF"]
        if mode == "press" or not release:
            return press, None, 0
        if mode == "release":
            return release, None, 0
        return press, release, at

    def part(self, code: str, which: int, variant: int = 0):
        """The press (0) or release (1) of a key, in one of three slightly different pitches."""
        c = (self.keys.get(code) or self.keys["KeyF"])[which]
        if c is None or not variant:
            return c
        k = (id(c), variant)
        v = self._var.get(k)
        if v is None:
            v = self._var[k] = _resample(c, self.PITCHES[variant])
        return v

    def toned(self, tone: str) -> Pack:
        if tone == "normal":
            return self
        done: dict[int, array.array] = {}

        def t(c):
            if c is None:
                return None
            if id(c) not in done:
                done[id(c)] = _tone(c, tone)
            return done[id(c)]
        return Pack({k: (t(p), t(r), at) for k, (p, r, at) in self.keys.items()})


def _neighbour(code: str, keys: dict) -> str:
    if code == "Backquote":
        return "Digit1"
    if code == "IntlBackslash":
        return "KeyZ"
    if code in ("ShiftLeft", "ShiftRight", "CapsLock", "Tab"):
        return "Enter" if "Enter" in keys else "KeyF"
    if code in ("Space", "Enter", "Backspace"):
        return "KeyF"
    if code in SPECIAL:
        return "KeyJ" if "KeyJ" in keys else "KeyF"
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


def _trim(clip, keep_ms: float = 160.0):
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
    fade = min(len(out), int(RATE * (0.006 if end - start < RATE * keep_ms / 1000 else 0.025)))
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
    from .save import app_dir
    return os.path.join(app_dir("cache"), "soundpacks")


def load_user(path: str) -> Pack:
    stamp = f"{path}|{os.path.getmtime(path)}|v2"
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
    if ch in ("BACKSPACE", "CTRL_W"):
        return "Backspace"
    if ch == "ESC":
        return "Escape"
    if ch == "TAB":
        return "Tab"
    if ch in ("UP", "DOWN", "LEFT", "RIGHT"):
        return "Arrow" + ch.title()
    if layout is not None and len(ch) == 1:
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
REPEAT_GAP = 0.085           # auto-repeat sends the same key faster than anyone can type it
FIRST_REPEAT = (0.2, 0.9)    # ...after a first delay of 250-660 ms


class KeyPlayer:
    """Plays the selected pack on its own low-latency stereo stream.

    ``down`` / ``up`` are fed real key events when the terminal reports them
    (``live``); otherwise ``press`` gets the typed characters.
    """

    def __init__(self, audio):
        from .audio import Mixer
        self.audio = audio
        self.mixer = Mixer(RATE, enabled=audio.enabled, dump_path=os.environ.get("KG_KEYS_DUMP"),
                           name="keys", channels=2)
        self.packs: dict[tuple, Pack] = {}
        self.errors: dict[str, str] = {}
        self.current: str | None = None
        self.mode = "full"
        self.tone = "normal"
        self.width = 0.6
        self.layout = None
        self.live = False
        self._building: tuple | None = None
        self._lock = threading.Lock()
        self.rng = random.Random()
        self.held: dict[str, float] = {}     # keys down right now (live mode)
        self._last_code: str | None = None
        self._last_t = 0.0

    # -------------------------------------------------------------- selection
    def select(self, pack_id: str | None, mode: str = "full", layout=None, tone: str = "normal",
               stereo: bool = True) -> None:
        p = info(pack_id)
        self.current = p.id if p else None
        self.mode = mode if mode in MODES else "full"
        self.tone = tone if tone in TONES else "normal"
        self.width = 0.6 if stereo else 0.0
        self.layout = layout
        self._kick()

    @property
    def _key(self) -> tuple:
        return (self.current, self.tone)

    def _kick(self) -> None:
        with self._lock:
            want = self._key
            if (want[0] is None or want in self.packs or want[0] in self.errors
                    or self._building is not None):
                return
            self._building = want
        threading.Thread(target=self._build, args=(want,), daemon=True).start()

    def _build(self, key: tuple) -> None:
        pid, tone = key
        try:
            base = self.packs.get((pid, "normal")) or load(info(pid))
            pack = base.toned(tone)
            with self._lock:
                self.packs[(pid, "normal")] = base
                self.packs[key] = pack
                for old in [k for k in self.packs if k[0] != self.current][:-6]:
                    del self.packs[old]
        except Exception as e:  # a broken user pack must not break the game
            self.errors[pid] = str(e) or type(e).__name__
        finally:
            with self._lock:
                self._building = None
            self._kick()

    @property
    def ready(self) -> bool:
        return self._key in self.packs

    @property
    def error(self) -> str | None:
        return self.errors.get(self.current or "")

    def wait(self, timeout: float = 3.0) -> bool:
        end = time.monotonic() + timeout
        while not self.ready and self.current not in self.errors and time.monotonic() < end:
            time.sleep(0.01)
        return self.ready

    def latency(self) -> float | None:
        try:
            return self.mixer.latency()
        except Exception:
            return None

    # ---------------------------------------------------------------- playing
    def _pack(self) -> Pack | None:
        if not self.audio.enabled:
            return None
        if not self.mixer.active:
            self.mixer.set_enabled(True)
        return self.packs.get(self._key)

    def _play(self, pack: Pack, code: str, which: int, delay: float = 0.0, tag=None, gain=1.0) -> None:
        clip = pack.part(code, which, self.rng.randrange(3))
        if not clip:
            return
        g = gain * self.rng.uniform(0.9, 1.0) * self.audio.sfx_vol / 0.8
        pan = (key_x(code) - 0.5) * 2 * self.width
        self.mixer.play_pcm(clip, g, delay, pan, tag)

    def down(self, code: str | None) -> None:
        """A key really went down (live mode)."""
        pack = self._pack()
        if pack is None or code is None:
            return
        self.held[code] = time.monotonic()
        self.mixer.stop(("p", code), 0.004)       # the same key can't sound twice at once
        self.mixer.stop(("r", code), 0.004)
        if self.mode != "release":
            self._play(pack, code, 0, tag=("p", code))

    def up(self, code: str | None) -> None:
        """A key really came back up (live mode)."""
        self.held.pop(code, None)
        pack = self._pack()
        if pack is None or code is None or self.mode == "press":
            return
        self._play(pack, code, 1, tag=("r", code), gain=1.0 if self.mode == "release" else 0.95)

    def press(self, ch: str) -> None:
        """A typed character (terminals without key-up events)."""
        if self.live:
            return                                  # the real events already made the sound
        pack = self._pack()
        if pack is None:
            return
        code = code_for(ch, self.layout)
        now = time.monotonic()
        gap = now - self._last_t
        same = code == self._last_code
        self._last_t, self._last_code = now, code
        if same and gap < REPEAT_GAP:
            # the key is being held down: auto-repeat. No new stroke; its release
            # (and a press that was waiting to see if this was a repeat) wait.
            self.mixer.stop(("maybe", code))
            self.mixer.stop(("r", code))
            if self.mode != "press":
                self._play(pack, code, 1, delay=0.1, tag=("r", code))
            return
        # the first repeat comes after a longer delay: hold that press back a
        # moment, the next repeat (if any) will cancel it.
        wait = 0.05 if same and FIRST_REPEAT[0] <= gap <= FIRST_REPEAT[1] else 0.0
        self.mixer.stop(("p", code), 0.004)
        if self.mode == "release":
            self._play(pack, code, 1, delay=wait, tag=("maybe", code) if wait else ("r", code))
            return
        self._play(pack, code, 0, delay=wait, tag=("maybe", code) if wait else ("p", code))
        if self.mode == "full":
            _p, _r, at = pack.keys.get(code) or pack.keys["KeyF"]
            hold = at / RATE if at else 0.095
            self._play(pack, code, 1, delay=wait + hold, tag=("r", code), gain=0.95)

    def close(self) -> None:
        self.mixer.close()
