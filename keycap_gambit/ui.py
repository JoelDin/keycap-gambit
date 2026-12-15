"""Curses drawing helpers: colours, boxes, logo, keyboard widget, cards."""

from __future__ import annotations

import curses
import os
import sys
import textwrap
import unicodedata

from . import content as C

_PAIRS: dict[str, int] = {}
_ATTRS: dict[str, int] = {}

# name: (fg256, bg256, fg8, bg8, extra)
_SPEC = {
    "text": (252, -1, curses.COLOR_WHITE, -1, 0),
    "dim": (242, -1, curses.COLOR_WHITE, -1, curses.A_DIM),
    "faint": (238, -1, curses.COLOR_BLACK, -1, curses.A_BOLD),
    "bright": (231, -1, curses.COLOR_WHITE, -1, curses.A_BOLD),
    "error": (203, -1, curses.COLOR_RED, -1, curses.A_BOLD),
    "extra": (124, -1, curses.COLOR_RED, -1, 0),
    "caret": (16, 220, curses.COLOR_BLACK, curses.COLOR_YELLOW, 0),
    "chips": (231, 25, curses.COLOR_WHITE, curses.COLOR_BLUE, curses.A_BOLD),
    "mult": (231, 160, curses.COLOR_WHITE, curses.COLOR_RED, curses.A_BOLD),
    "chips_fg": (75, -1, curses.COLOR_BLUE, -1, curses.A_BOLD),
    "mult_fg": (203, -1, curses.COLOR_RED, -1, curses.A_BOLD),
    "money": (220, -1, curses.COLOR_YELLOW, -1, curses.A_BOLD),
    "title": (213, -1, curses.COLOR_MAGENTA, -1, curses.A_BOLD),
    "accent": (87, -1, curses.COLOR_CYAN, -1, curses.A_BOLD),
    "boss": (201, -1, curses.COLOR_MAGENTA, -1, curses.A_BOLD),
    "good": (84, -1, curses.COLOR_GREEN, -1, curses.A_BOLD),
    "panel": (240, -1, curses.COLOR_WHITE, -1, 0),
    "sel": (16, 220, curses.COLOR_BLACK, curses.COLOR_YELLOW, curses.A_BOLD),
    "key": (250, 237, curses.COLOR_WHITE, curses.COLOR_BLACK, 0),
    "key_flash": (16, 231, curses.COLOR_BLACK, curses.COLOR_WHITE, curses.A_BOLD),
    "sw_red": (231, 160, curses.COLOR_WHITE, curses.COLOR_RED, curses.A_BOLD),
    "sw_blue": (231, 27, curses.COLOR_WHITE, curses.COLOR_BLUE, curses.A_BOLD),
    "sw_brown": (231, 94, curses.COLOR_WHITE, curses.COLOR_YELLOW, curses.A_BOLD),
    "sw_gold": (16, 178, curses.COLOR_BLACK, curses.COLOR_YELLOW, curses.A_BOLD),
    "sw_cyan": (16, 87, curses.COLOR_BLACK, curses.COLOR_CYAN, curses.A_BOLD),
    "sw_silent": (231, 97, curses.COLOR_WHITE, curses.COLOR_MAGENTA, curses.A_BOLD),
    "fg_red": (203, -1, curses.COLOR_RED, -1, curses.A_BOLD),
    "fg_blue": (75, -1, curses.COLOR_BLUE, -1, curses.A_BOLD),
    "fg_brown": (172, -1, curses.COLOR_YELLOW, -1, 0),
    "fg_gold": (220, -1, curses.COLOR_YELLOW, -1, curses.A_BOLD),
    "fg_cyan": (87, -1, curses.COLOR_CYAN, -1, curses.A_BOLD),
    "fg_silent": (183, -1, curses.COLOR_MAGENTA, -1, 0),
    "fg_white": (252, -1, curses.COLOR_WHITE, -1, curses.A_BOLD),
    "fg_magenta": (213, -1, curses.COLOR_MAGENTA, -1, curses.A_BOLD),
    "fg_green": (84, -1, curses.COLOR_GREEN, -1, curses.A_BOLD),
    "fg_yellow": (227, -1, curses.COLOR_YELLOW, -1, curses.A_BOLD),
    "gadget": (141, -1, curses.COLOR_MAGENTA, -1, curses.A_BOLD),
    "f_pinky": (16, 182, curses.COLOR_BLACK, curses.COLOR_MAGENTA, 0),
    "f_ring": (16, 117, curses.COLOR_BLACK, curses.COLOR_BLUE, 0),
    "f_middle": (16, 156, curses.COLOR_BLACK, curses.COLOR_GREEN, 0),
    "f_index": (16, 229, curses.COLOR_BLACK, curses.COLOR_YELLOW, 0),
    "f_thumb": (16, 250, curses.COLOR_BLACK, curses.COLOR_WHITE, 0),
    "k_target": (231, 202, curses.COLOR_WHITE, curses.COLOR_RED, curses.A_BOLD),
    "k_wrong": (231, 160, curses.COLOR_WHITE, curses.COLOR_RED, curses.A_BOLD | curses.A_REVERSE),
    "switch": (214, -1, curses.COLOR_YELLOW, -1, curses.A_BOLD),
    "manual": (75, -1, curses.COLOR_CYAN, -1, curses.A_BOLD),
}

RAINBOW = ["fg_red", "fg_yellow", "fg_green", "fg_cyan", "fg_blue", "fg_magenta"]


def init_colors() -> None:
    try:
        curses.start_color()
        curses.use_default_colors()
    except curses.error:
        pass
    rich = getattr(curses, "COLORS", 8) >= 256
    try:
        exact = rich and curses.can_change_color() and palette_works()
    except curses.error:
        exact = False
    if exact:
        used = {v for spec in _SPEC.values() for v in spec[:2] if isinstance(v, int) and v >= 16}
        _TRUE[:] = [i for i in range(17, 256) if i not in used]
    for i, (name, (f256, b256, f8, b8, extra)) in enumerate(_SPEC.items(), start=1):
        fg, bg = (f256, b256) if rich else (f8, b8)
        try:
            curses.init_pair(i, fg, bg)
            _ATTRS[name] = curses.color_pair(i) | extra
        except (curses.error, ValueError):
            _ATTRS[name] = extra


def A(name: str) -> int:
    return _ATTRS.get(name, 0)


# ------------------------------------------------------------- any colour
# Keyboard designs need many colours: they are given as "#rrggbb", turned into the nearest
# of the 256 xterm colours (or of the 8 basic ones) and get colour pairs on demand.
_CUBE = (0, 95, 135, 175, 215, 255)
_BASIC = ((0, 0, 0), (205, 0, 0), (0, 205, 0), (205, 205, 0), (0, 0, 238), (205, 0, 205), (0, 205, 205),
          (229, 229, 229))
_RGB_PAIRS: dict = {}
_rgb_next = [0]
_xterm_cache: dict = {}
_TRUE: list = []          # palette slots we may redefine (terminals that can change colours)
_true_next = [0]
palette_changed = [False]


def palette_works(env=None) -> bool:
    """Terminals known to really repaint when a palette colour is redefined (OSC 4). Others
    (macOS Terminal, tmux, Windows consoles...) say they can and then ignore it."""
    env = os.environ if env is None else env
    if env.get("KG_TRUECOLOR"):
        return env["KG_TRUECOLOR"] != "0"
    if sys.platform == "win32" or env.get("TMUX") or env.get("STY"):
        return False
    term = env.get("TERM", "")
    prog = env.get("TERM_PROGRAM", "")
    return bool(env.get("KITTY_WINDOW_ID") or "kitty" in term or "foot" in term or "alacritty" in term
                or "ghostty" in term or env.get("GHOSTTY_RESOURCES_DIR") or env.get("WEZTERM_PANE")
                or prog in ("WezTerm", "iTerm.app", "ghostty") or env.get("VTE_VERSION"))


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def xterm_color(h: str | None) -> int:
    """Nearest terminal colour for "#rrggbb" (-1 = the terminal's default background)."""
    if not h:
        return -1
    got = _xterm_cache.get(h)
    if got is not None:
        return got
    if _TRUE:                                   # exact colour: redefine a palette slot
        if _true_next[0] >= len(_TRUE):
            _true_next[0] = 0
            _xterm_cache.clear()
            _RGB_PAIRS.clear()
        idx = _TRUE[_true_next[0]]
        _true_next[0] += 1
        r, g, b = hex_rgb(h)
        try:
            curses.init_color(idx, r * 1000 // 255, g * 1000 // 255, b * 1000 // 255)
            palette_changed[0] = True
            _xterm_cache[h] = idx
            return idx
        except curses.error:
            _TRUE.clear()
    lab = _lab(hex_rgb(h))
    if getattr(curses, "COLORS", 8) >= 256:
        out = min(range(16, 256), key=lambda i: _dist(lab, _xterm_lab(i)))
    else:
        out = min(range(8), key=lambda i: _dist(lab, _lab(_BASIC[i])))
    _xterm_cache[h] = out
    return out


_LAB256: dict = {}


def _xterm_rgb(i: int) -> tuple:
    if i >= 232:
        v = 8 + (i - 232) * 10
        return v, v, v
    i -= 16
    return _CUBE[i // 36], _CUBE[(i // 6) % 6], _CUBE[i % 6]


def _xterm_lab(i: int) -> tuple:
    got = _LAB256.get(i)
    if got is None:
        got = _LAB256[i] = _lab(_xterm_rgb(i))
    return got


def _lab(c: tuple) -> tuple:
    """sRGB -> CIELAB, to find the colour that looks closest (not just numerically)."""
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in c)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _dist(a: tuple, b: tuple) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def rgb(fg: str | None, bg: str | None = None, extra: int = 0) -> int:
    """Attribute for a foreground / background given as "#rrggbb" (None = default)."""
    key = (xterm_color(fg), xterm_color(bg))
    pair = _RGB_PAIRS.get(key)
    if pair is None:
        first = len(_SPEC) + 1
        last = min(255, getattr(curses, "COLOR_PAIRS", 64) - 1)
        if last < first:
            return extra
        if _rgb_next[0] < first or _rgb_next[0] > last:   # full: start again (a frame needs far fewer)
            _rgb_next[0] = first
            _RGB_PAIRS.clear()
        pair = _rgb_next[0]
        _rgb_next[0] += 1
        try:
            curses.init_pair(pair, key[0], key[1])
        except (curses.error, ValueError):
            return extra
        _RGB_PAIRS[key] = pair
    try:
        return curses.color_pair(pair) | extra
    except curses.error:
        return extra


def switch_bg(sid: str) -> str:
    return "sw_" + C.SWITCH_BY_ID[sid].color


def switch_fg(sid: str) -> str:
    return "fg_" + C.SWITCH_BY_ID[sid].color


# ------------------------------------------------------------------ drawing
def width_of(s: str) -> int:
    w = 0
    for ch in s:
        if unicodedata.combining(ch):
            continue
        w += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return w


def clip(text: str, width: int) -> str:
    """Cut text to a display width (accounts for wide characters)."""
    if width_of(text) <= width:
        return text
    out = ""
    for ch in text:
        if width_of(out + ch) > width:
            break
        out += ch
    return out


def put(win, y: int, x: int, text: str, attr: int = 0) -> None:
    h, w = win.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    if x < 0:
        text = text[-x:]
        x = 0
    room = w - x
    if y == h - 1:
        room -= 1
    if room <= 0:
        return
    text = clip(text, room)
    try:
        win.addstr(y, x, text, attr)
    except curses.error:
        pass


def center(win, y: int, text: str, attr: int = 0, x0: int = 0, width: int | None = None) -> None:
    w = width if width is not None else win.getmaxyx()[1]
    put(win, y, x0 + max(0, (w - width_of(text)) // 2), text, attr)


def fill(win, y: int, x: int, h: int, w: int, attr: int = 0) -> None:
    for r in range(h):
        put(win, y + r, x, " " * w, attr)


def box(win, y: int, x: int, h: int, w: int, attr: int = 0, title: str | None = None,
        title_attr: int | None = None, heavy: bool = False) -> None:
    if h < 2 or w < 2:
        return
    tl, tr, bl, br, hz, vt = ("┏", "┓", "┗", "┛", "━", "┃") if heavy else ("╭", "╮", "╰", "╯", "─", "│")
    put(win, y, x, tl + hz * (w - 2) + tr, attr)
    for r in range(1, h - 1):
        put(win, y + r, x, vt, attr)
        put(win, y + r, x + w - 1, vt, attr)
    put(win, y + h - 1, x, bl + hz * (w - 2) + br, attr)
    if title:
        put(win, y, x + 2, f" {title} ", title_attr if title_attr is not None else attr)


def wrap(text: str, width: int) -> list[str]:
    out: list[str] = []
    for para in text.split("\n"):
        out.extend(textwrap.wrap(para, max(4, width)) or [""])
    return out


# --------------------------------------------------------------------- logo
_GLYPHS = {
    "K": ("█▄▀", "█ █"), "E": ("█▀▀", "██▄"), "Y": ("█▄█", " █ "), "C": ("█▀▀", "█▄▄"),
    "A": ("▄▀█", "█▀█"), "P": ("█▀█", "█▀▀"), "G": ("█▀▀", "█▄█"), "M": ("█▀▄▀█", "█ ▀ █"),
    "B": ("█▄▄", "█▄█"), "I": ("█", "█"), "T": ("▀█▀", " █ "), " ": ("  ", "  "),
}


def logo_lines(text: str = "KEYCAP GAMBIT") -> list[list[tuple[str, int]]]:
    """Return two rows; each a list of (glyph_part, letter_index)."""
    rows: list[list[tuple[str, int]]] = [[], []]
    for i, ch in enumerate(text):
        g = _GLYPHS.get(ch, ("?", "?"))
        for r in range(2):
            rows[r].append((g[r] + " ", i))
    return rows


def draw_logo(win, y: int, phase: float, text: str = "KEYCAP GAMBIT") -> None:
    rows = logo_lines(text)
    total = sum(width_of(p) for p, _ in rows[0])
    w = win.getmaxyx()[1]
    for r, row in enumerate(rows):
        x = max(0, (w - total) // 2)
        for part, i in row:
            color = RAINBOW[int(i + phase) % len(RAINBOW)]
            put(win, y + r, x, part, A(color))
            x += width_of(part)


# ----------------------------------------------------------------- keyboard
KEY_W = 4
ROW_OFFSETS = [0, 1, 3]


def keyboard_size() -> tuple[int, int]:
    return 4, len(C.KEY_ROWS[0]) * KEY_W + 1


def draw_keyboard(win, y: int, x: int, switches: dict, flash: dict | None = None,
                  now: float = 0.0, dim_switches: bool = False, pending: str | None = None) -> None:
    flash = flash or {}
    for r, row in enumerate(C.KEY_ROWS):
        cx = x + ROW_OFFSETS[r]
        for k in row:
            sid = switches.get(k)
            if flash.get(k, -1) > now:
                attr = A("key_flash")
            elif pending is not None and sid is None:
                attr = A("key")
            elif sid and not dim_switches:
                attr = A(switch_bg(sid))
            elif sid:
                attr = A("dim") | curses.A_REVERSE
            else:
                attr = A("key")
            put(win, y + r, cx, f" {k.upper()} ", attr)
            cx += KEY_W
    sp_attr = A("key_flash") if flash.get(" ", -1) > now else A("key")
    put(win, y + 3, x + 9, " " * 18, sp_attr)


# --------------------------------------------------------------------- card
def draw_card(win, y: int, x: int, h: int, w: int, color: str, lines: list[tuple[str, int]],
              selected: bool = False, faded: bool = False) -> None:
    border = A("sel") if selected else (A("faint") if faded else A(color))
    box(win, y, x, h, w, border, heavy=selected)
    for i, (text, attr) in enumerate(lines[: h - 2]):
        center(win, y + 1 + i, text, attr, x0=x + 1, width=w - 2)


# -------------------------------------------------------------------- input
def normalize_key(k) -> str | None:
    if isinstance(k, int):
        table = {
            curses.KEY_LEFT: "LEFT", curses.KEY_RIGHT: "RIGHT", curses.KEY_UP: "UP",
            curses.KEY_DOWN: "DOWN", curses.KEY_ENTER: "ENTER", curses.KEY_BACKSPACE: "BACKSPACE",
            curses.KEY_RESIZE: "RESIZE", curses.KEY_DC: "DELETE", curses.KEY_BTAB: "BTAB",
        }
        return table.get(k)
    if k in ("\n", "\r"):
        return "ENTER"
    if k == "\x1b":
        return "ESC"
    if k in ("\x7f", "\x08"):
        return "BACKSPACE"
    if k == "\x17":
        return "CTRL_W"
    if k == "\t":
        return "TAB"
    if k == "\x03":
        return "CTRL_C"
    if len(k) == 1 and (k.isprintable() or k == " "):
        return k
    return None
