"""Drive the game in tmux and render the terminal (with its colours) to PNG.

Developer tool for checking screens and making README screenshots. Needs tmux and Pillow
(the game itself needs neither):

    from term_shot import start, keys, text, plain, shot
    start("--debug-screen workshop", {"ui_lang": "en"}, cols=100, rows=32)
    keys("Tab", "Down"); shot("/tmp/workshop.png", 100, 32)
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time

from PIL import Image, ImageDraw, ImageFont

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get("KG_SHOT_DIR") or tempfile.mkdtemp(prefix="kg-shot-")
SESSION = "kgshot"
CW, CH = 9, 18
BG, FG = (22, 22, 27), (220, 220, 220)
_FONTS = ("/usr/share/fonts/jetbrains-mono-fonts/JetBrainsMono-Regular.otf",
          os.path.expanduser("~/.local/share/fonts/JetBrainsMonoNerd/JetBrainsMonoNerdFontMono-Regular.ttf"),
          "/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf",
          "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
          "/usr/share/fonts/google-noto-vf/NotoSansMono[wght].ttf")
FONTS = [ImageFont.truetype(p, 14) for p in _FONTS if os.path.exists(p)] or [ImageFont.load_default()]
_NOTDEF = [bytes(f.getmask("\U0010FFFD")) for f in FONTS]
_PICK: dict = {}


def font_for(ch: str):
    """First font that really has ``ch`` (not its 'missing glyph' box)."""
    if ch not in _PICK:
        _PICK[ch] = FONTS[0]
        for f, nd in zip(FONTS, _NOTDEF):
            m = f.getmask(ch)
            if m.getbbox() and bytes(m) != nd:
                _PICK[ch] = f
                break
    return _PICK[ch]


def sh(*a) -> str:
    return subprocess.run(a, capture_output=True, text=True).stdout


def start(args: str, save: dict, cols: int = 100, rows: int = 30) -> None:
    """Start the game (muted) with a fresh save file in a detached tmux session."""
    sh("tmux", "kill-session", "-t", SESSION)
    path = os.path.join(WORK, "save.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(save, f)
    cmd = (f"cd {REPO} && KG_SAVE={path} XDG_CACHE_HOME={WORK}/cache python3 -m keycap_gambit --mute "
           f"{args} 2>{WORK}/err.log; sleep 120")
    sh("tmux", "new-session", "-d", "-s", SESSION, "-x", str(cols), "-y", str(rows), cmd)


def errors() -> str:
    try:
        with open(os.path.join(WORK, "err.log"), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def keys(*ks: str, wait: float = 0.4) -> None:
    for k in ks:
        sh("tmux", "send-keys", "-t", SESSION, k)
        time.sleep(wait)


def text(s: str, delay: float = 0.06) -> None:
    for ch in s:
        sh("tmux", "send-keys", "-t", SESSION, "-l", ch)
        time.sleep(delay)


def plain() -> str:
    return sh("tmux", "capture-pane", "-t", SESSION, "-p")


def _xterm(n: int) -> tuple:
    base = [(0, 0, 0), (205, 0, 0), (0, 205, 0), (205, 205, 0), (0, 0, 238), (205, 0, 205), (0, 205, 205),
            (229, 229, 229), (127, 127, 127), (255, 0, 0), (0, 255, 0), (255, 255, 0), (92, 92, 255),
            (255, 0, 255), (0, 255, 255), (255, 255, 255)]
    if n < 16:
        return base[n]
    if n < 232:
        n -= 16
        lv = [0, 95, 135, 175, 215, 255]
        return lv[n // 36], lv[n // 6 % 6], lv[n % 6]
    v = 8 + (n - 232) * 10
    return v, v, v


_BLOCKS = {"▀": (0, 0, 1, .5), "▄": (0, .5, 1, 1), "█": (0, 0, 1, 1), "▌": (0, 0, .5, 1), "▐": (.5, 0, 1, 1),
           "▘": (0, 0, .5, .5), "▝": (.5, 0, 1, .5), "▖": (0, .5, .5, 1), "▗": (.5, .5, 1, 1)}


def shot(out: str, cols: int, rows: int) -> str:
    """Render the tmux pane to ``out`` (PNG)."""
    raw = sh("tmux", "capture-pane", "-t", SESSION, "-e", "-p")
    img = Image.new("RGB", (cols * CW, rows * CH), BG)
    d = ImageDraw.Draw(img)
    for y, line in enumerate(raw.split("\n")[:rows]):
        fg, bg, rev, bold, x = FG, None, False, False, 0
        for tok in re.split(r"(\x1b\[[0-9;:]*m)", line):
            if tok.startswith("\x1b["):
                ps = [int(p) if p.isdigit() else 0 for p in re.split("[;:]", tok[2:-1])] or [0]
                i = 0
                while i < len(ps):
                    p = ps[i]
                    if p == 0:
                        fg, bg, rev, bold = FG, None, False, False
                    elif p == 1:
                        bold = True
                    elif p == 22:
                        bold = False
                    elif p == 7:
                        rev = True
                    elif p == 27:
                        rev = False
                    elif 30 <= p <= 37:
                        fg = _xterm(p - 30)
                    elif 90 <= p <= 97:
                        fg = _xterm(p - 82)
                    elif 40 <= p <= 47:
                        bg = _xterm(p - 40)
                    elif 100 <= p <= 107:
                        bg = _xterm(p - 92)
                    elif p == 39:
                        fg = FG
                    elif p == 49:
                        bg = None
                    elif p in (38, 48) and i + 1 < len(ps):
                        if ps[i + 1] == 5:
                            c = _xterm(ps[i + 2])
                            i += 2
                        else:
                            c = tuple(ps[i + 2:i + 5])
                            i += 4
                        if p == 38:
                            fg = c
                        else:
                            bg = c
                    i += 1
                continue
            for ch in tok:
                f, b = (bg or BG, fg) if rev else (fg, bg)
                x0, y0 = x * CW, y * CH
                if b:
                    d.rectangle([x0, y0, x0 + CW - 1, y0 + CH - 1], fill=b)
                if ch in _BLOCKS:
                    a, bb, c, e = _BLOCKS[ch]
                    d.rectangle([x0 + a * CW, y0 + bb * CH, x0 + c * CW - 1, y0 + e * CH - 1], fill=f)
                elif ch != " ":
                    font = font_for(ch)
                    d.text((x0, y0 + 1), ch, font=font, fill=f, stroke_width=0)
                    if bold:
                        d.text((x0 + 1, y0 + 1), ch, font=font, fill=f)
                x += 1
    img.save(out)
    return out
