"""Keyboard designs: shapes (60 %, 65 %, 75 %, TKL, full size, laptops), colourways, little
pixel drawings and famous keyboards, drawn in the terminal with real colours.

A board is a list of keys placed in key units (1u = one letter key). Keys are named with the
browser's KeyboardEvent codes (KeyA, ShiftLeft, ...), the same names the keyboard sounds and the
kitty keyboard protocol use, so a real key press can light up its own key. Legends come from the
chosen language layout, so every design can be Spanish ISO, US ANSI, AZERTY...
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import keysound as KS
from . import ui


# ======================================================================= keys
@dataclass
class Key:
    code: str | None     # None: the knob
    x: float             # position and width in key units
    w: float
    row: int
    kind: str            # alpha, mod, accent, space, fn, nav, arrow, num, knob
    label: str = ""
    join: bool = False   # carries on in the row below (ISO Enter, numpad + and Enter)
    alias: tuple = ()    # other codes this key answers to (a split ↑↓ key)


@dataclass
class Board:
    keys: list
    width: float
    rows: int
    frow: bool                      # the first row is the function row
    marks: list = field(default_factory=list)

    def without_frow(self) -> Board:
        if not self.frow:
            return self
        keys = [Key(k.code, k.x, k.w, k.row - 1, k.kind, k.label, k.join, k.alias) for k in self.keys if k.row > 0]
        marks = [m for m in self.marks if m[0] != "frow"]
        return Board(keys, self.width, self.rows - 1, False, marks)

    def codes(self) -> set:
        out = set()
        for k in self.keys:
            if k.code:
                out.add(k.code)
                out.update(k.alias)
        return out


# legends that are not in the layout's rows
EXTRA = {
    "es": {"Backquote": "º"}, "us": {"Backquote": "`", "Backslash": "\\"}, "pt": {"Backquote": "\\"},
    "br": {"Backquote": "'"}, "fr": {"Backquote": "²"}, "de": {"Backquote": "^"}, "it": {"Backquote": "\\"},
}
MODS = {
    "Escape": "esc", "Tab": "⇥", "CapsLock": "⇪", "ShiftLeft": "⇧", "ShiftRight": "⇧", "Enter": "⏎",
    "Backspace": "⌫", "ControlLeft": "ctrl", "ControlRight": "ctrl", "AltLeft": "alt", "AltRight": "alt",
    "MetaLeft": "❖", "MetaRight": "❖", "ContextMenu": "≡", "Fn": "fn", "Delete": "del", "Insert": "ins",
    "Home": "⇱", "End": "⇲", "PageUp": "⇞", "PageDown": "⇟", "PrintScreen": "prt", "ScrollLock": "scr",
    "Pause": "pau", "ArrowLeft": "←", "ArrowRight": "→", "ArrowUp": "↑", "ArrowDown": "↓", "Space": "",
    "NumLock": "num", "NumpadDivide": "/", "NumpadMultiply": "*", "NumpadSubtract": "-", "NumpadAdd": "+",
    "NumpadEnter": "⏎", "NumpadDecimal": ".", "Power": "⏻", "Light": "☼",
}
SHORT = {"altgr": "alt", "ctrl": "ctl", "num": "nm", "esc": "es", "del": "dl", "ins": "in", "prt": "pr",
         "scr": "sc", "pau": "pa", "F10": "10", "F11": "11", "F12": "12"}
for _i in range(10):
    MODS[f"Numpad{_i}"] = str(_i)
for _i in range(1, 13):
    MODS[f"F{_i}"] = f"F{_i}"
_CHAR_POS: dict = {}
for _r, _row in enumerate(KS.ROWS):
    for _c, _code in enumerate(_row):
        _CHAR_POS.setdefault(_code, []).append((_r, _c))
_CHAR_POS["IntlRo"] = [(3, 10)]


def legend(code: str, layout, labels: dict | None = None) -> str:
    if labels and code in labels:
        return labels[code]
    if code == "IntlBackslash":
        return (layout.iso or "<").upper()
    for r, c in _CHAR_POS.get(code, ()):
        row = layout.rows[r]
        if c < len(row):
            ch = row[c]
            up = ch.upper()
            return up if len(up) == 1 else ch
    extra = EXTRA.get(layout.id, {}).get(code)
    if extra:
        return extra
    if code == "AltRight" and layout.iso:
        return "altgr"
    return MODS.get(code, "")


# ===================================================================== shapes
SIZES = ("60", "65", "75", "tkl", "100")


def _main(layout, rshift: float, iso_key: bool = True):
    """The four typing rows (number, top, home, bottom), 15u plus (rshift - 2.75)."""
    iso = bool(layout.iso)
    ro = len(layout.rows[3]) > 10
    a = "alpha"
    num = [("Backquote", 1, a)] + [(c, 1, a) for c in KS.ROWS[0]] + [("Backspace", 2, "mod")]
    top = [("Tab", 1.5, "mod")] + [(c, 1, a) for c in KS.ROWS[1][:12]]
    home = [("CapsLock", 1.75, "mod")] + [(c, 1, a) for c in KS.ROWS[2][:11]]
    if iso:
        top += [("Enter", 1.5, "accent", True)]
        home += [("Backslash", 1, a), ("Enter", 1.25, "accent")]
    else:
        top += [("Backslash", 1.5, a)]
        home += [("Enter", 2.25, "accent")]
    if iso and iso_key:
        bottom = [("ShiftLeft", 1.25, "mod"), ("IntlBackslash", 1, a)]
    else:
        bottom = [("ShiftLeft", 2.25, "mod")]
    bottom += [(c, 1, a) for c in KS.ROWS[3]]
    if ro:
        bottom += [("IntlRo", 1, a)]
    bottom += [("ShiftRight", rshift - (1 if ro else 0), "mod")]
    return [num, top, home, bottom]


def _frow(style: str):
    g = (None, 0.25, "")
    f = [(f"F{i}", 1, "fn") for i in range(1, 13)]
    if style == "tkl":
        return [("Escape", 1, "accent"), (None, 1, "")] + f[:4] + [(None, 0.5, "")] + f[4:8] + \
            [(None, 0.5, "")] + f[8:] + [g, ("PrintScreen", 1, "fn"), ("ScrollLock", 1, "fn"), ("Pause", 1, "fn")]
    if style == "knob":
        return [("Escape", 1, "accent"), g] + f[:4] + [g] + f[4:8] + [g] + f[8:] + [g, ("Delete", 1, "fn"),
                                                                                    (None, 1, "knob")]
    if style == "nogap":
        return [("Escape", 1, "accent")] + f + [("PrintScreen", 1, "fn"), ("Delete", 1, "fn"), ("Light", 1, "fn")]
    return [("Escape", 1, "accent"), g] + f[:4] + [g] + f[4:8] + [g] + f[8:] + [g, ("Delete", 1, "fn"),
                                                                                ("Insert", 1, "fn")]


def _mods(style: str):
    m = "mod"
    if style == "65":
        return [("ControlLeft", 1.25, m), ("MetaLeft", 1.25, m), ("AltLeft", 1.25, m), ("Space", 6.25, "space"),
                ("AltRight", 1, m), ("Fn", 1, m), ("ControlRight", 1, m),
                ("ArrowLeft", 1, "arrow"), ("ArrowDown", 1, "arrow"), ("ArrowRight", 1, "arrow")]
    if style == "hhkb":
        return [(None, 1.5, ""), ("AltLeft", 1, m), ("MetaLeft", 1.5, m), ("Space", 6, "space"),
                ("MetaRight", 1.5, m), ("AltRight", 1, m), (None, 1.5, "")]
    return [("ControlLeft", 1.25, m), ("MetaLeft", 1.25, m), ("AltLeft", 1.25, m), ("Space", 6.25, "space"),
            ("AltRight", 1.25, m), ("MetaRight", 1.25, m), ("ContextMenu", 1.25, m), ("ControlRight", 1.25, m)]


def _numpad(rows: list, first: int) -> None:
    """Append a numpad (4u) to rows[first:first + 5]."""
    n = "num"
    pad = [
        [("NumLock", 1, n), ("NumpadDivide", 1, n), ("NumpadMultiply", 1, n), ("NumpadSubtract", 1, n)],
        [("Numpad7", 1, n), ("Numpad8", 1, n), ("Numpad9", 1, n), ("NumpadAdd", 1, n, True)],
        [("Numpad4", 1, n), ("Numpad5", 1, n), ("Numpad6", 1, n), ("NumpadAdd", 1, n)],
        [("Numpad1", 1, n), ("Numpad2", 1, n), ("Numpad3", 1, n), ("NumpadEnter", 1, "accent", True)],
        [("Numpad0", 2, n), ("NumpadDecimal", 1, n), ("NumpadEnter", 1, "accent")],
    ]
    for i, keys in enumerate(pad):
        rows[first + i] += [(None, 0.25, "")] + keys


def build(shape: str, layout) -> Board:
    """Place every key of a shape. Rows: [function row], number, top, home, bottom, modifiers."""
    nav = "nav"
    if shape == "60":
        rows = _main(layout, 2.75) + [_mods("60")]
        return _place(rows, False)
    if shape in ("65", "75", "75k", "75n"):
        main = _main(layout, 1.75)
        right = ["Delete" if shape == "65" else "Home", "PageUp", "PageDown"]
        for i in range(3):
            main[i] = main[i] + [(right[i], 1, nav)]
        main[3] = main[3] + [("ArrowUp", 1, "arrow"), ("End", 1, nav)]
        rows = main + [_mods("65")]
        if shape == "65":
            return _place(rows, False)
        style = {"75k": "knob", "75n": "nogap"}.get(shape, "75")
        return _place([_frow(style)] + rows, True)
    if shape in ("tkl", "100"):
        main = _main(layout, 2.75)
        g = (None, 0.25, "")
        main[0] = main[0] + [g, ("Insert", 1, nav), ("Home", 1, nav), ("PageUp", 1, nav)]
        main[1] = main[1] + [g, ("Delete", 1, nav), ("End", 1, nav), ("PageDown", 1, nav)]
        main[2] = main[2] + [(None, 3.25, "")]
        main[3] = main[3] + [(None, 1.25, ""), ("ArrowUp", 1, "arrow"), (None, 1, "")]
        mods = _mods("60") + [g, ("ArrowLeft", 1, "arrow"), ("ArrowDown", 1, "arrow"), ("ArrowRight", 1, "arrow")]
        rows = [_frow("tkl")] + main + [mods]
        if shape == "100":
            rows[0] = rows[0] + [(None, 4.25, "")]
            _numpad(rows, 1)
        return _place(rows, True)
    if shape == "hhkb":
        a = "alpha"
        rows = [
            [("Escape", 1, "accent")] + [(c, 1, a) for c in KS.ROWS[0]] + [("Backslash", 1, a), ("Backquote", 1, a)],
            [("Tab", 1.5, "mod")] + [(c, 1, a) for c in KS.ROWS[1][:12]] + [("Backspace", 1.5, "mod")],
            [("ControlLeft", 1.75, "mod")] + [(c, 1, a) for c in KS.ROWS[2][:11]] + [("Enter", 2.25, "accent")],
            [("ShiftLeft", 2.25, "mod")] + [(c, 1, a) for c in KS.ROWS[3]] + [("ShiftRight", 1.75, "mod"),
                                                                                ("Fn", 1, "mod")],
            _mods("hhkb"),
        ]
        return _place(rows, False)
    if shape == "victus":           # HP Victus 16: low keys, numpad, < next to AltGr
        f = [("Escape", 1, "accent")] + [(f"F{i}", 1, "fn") for i in range(1, 13)] + \
            [("PrintScreen", 1, "fn"), ("Delete", 1, "fn"), (None, 0.25, ""), ("Home", 1, "fn"),
             ("PageUp", 1, "fn"), ("PageDown", 1, "fn"), ("Power", 1, "fn")]
        main = _main(layout, 2.75, iso_key=False)
        mods = [("ControlLeft", 1.25, "mod"), ("Fn", 1, "mod"), ("MetaLeft", 1, "mod"), ("AltLeft", 1, "mod"),
                ("Space", 5.75, "space"), ("AltRight", 1, "mod")]
        mods += [("IntlBackslash", 1, "alpha")] if layout.iso else [("ControlRight", 1, "mod")]
        mods += [("ArrowLeft", 1, "arrow"), ("ArrowUp", 1, "arrow"), ("ArrowRight", 1, "arrow")]
        rows = [f] + main + [mods]
        _numpad(rows, 1)
        board = _place(rows, True)
        for k in board.keys:
            if k.code == "ArrowUp":
                k.alias, k.label = ("ArrowDown",), "↑↓"
        return board
    if shape == "mac":
        f = [("Escape", 1.5, "accent")] + [(f"F{i}", 1, "fn") for i in range(1, 13)] + [("Power", 1.5, "fn")]
        main = _main(layout, 2.75)
        mods = [("Fn", 1, "mod"), ("ControlLeft", 1, "mod"), ("AltLeft", 1, "mod"), ("MetaLeft", 1.25, "mod"),
                ("Space", 5.5, "space"), ("MetaRight", 1.25, "mod"), ("AltRight", 1, "mod"),
                ("ArrowLeft", 1, "arrow"), ("ArrowUp", 1, "arrow"), ("ArrowRight", 1, "arrow")]
        board = _place([f] + main + [mods], True)
        for k in board.keys:
            if k.code == "ArrowUp":
                k.alias, k.label = ("ArrowDown",), "↑↓"
        return board
    if shape == "thinkpad":
        f = [("Escape", 1, "accent")] + [(f"F{i}", 1, "fn") for i in range(1, 13)] + \
            [("Home", 1, "fn"), ("End", 1, "fn")]
        main = _main(layout, 2.75)
        mods = [("Fn", 1, "mod"), ("ControlLeft", 1.25, "mod"), ("MetaLeft", 1, "mod"), ("AltLeft", 1, "mod"),
                ("Space", 4.75, "space"), ("AltRight", 1, "mod"), ("PrintScreen", 1, "mod"),
                ("ControlRight", 1, "mod"), ("ArrowLeft", 1, "arrow"), ("ArrowUp", 1, "arrow"),
                ("ArrowRight", 1, "arrow")]
        board = _place([f] + main + [mods], True)
        for k in board.keys:
            if k.code == "ArrowUp":
                k.alias, k.label = ("ArrowDown",), "↑↓"
        return board
    return build("75", layout)


def _place(rows: list, frow: bool) -> Board:
    keys, width = [], 0.0
    for r, row in enumerate(rows):
        x = 0.0
        for spec in row:
            code, w, kind = spec[:3]
            if code is not None or kind == "knob":
                keys.append(Key(code, x, w, r, kind, join=len(spec) > 3 and spec[3]))
            x += w
        width = max(width, x)
    return Board(keys, width, len(rows), frow)


# =================================================================== colours
@dataclass
class Theme:
    case: str
    alpha: tuple                    # (keycap, legend)
    mod: tuple
    accent: tuple
    space: tuple | None = None      # default: like the modifiers
    fn: tuple | None = None         # function row, default: like the modifiers
    arrow: tuple | None = None
    nav: tuple | None = None
    keys: dict = field(default_factory=dict)       # code -> (keycap, legend)
    rows: tuple = ()                # per-row keycap colour for the letters (gradients)
    knob: str = "#c9ccd1"
    esc: str = ""                   # artisan legend on Esc
    lower: bool = False             # lower-case legends

    def colors(self, k: Key) -> tuple:
        if k.code in self.keys:
            return self.keys[k.code]
        kind = k.kind
        if kind == "alpha" and self.rows:
            bg = self.rows[min(k.row, len(self.rows) - 1)]
            return (bg, self.alpha[1])
        if kind in ("alpha", "num"):
            return self.alpha
        if kind == "accent":
            return self.accent
        if kind == "space":
            return self.space or self.mod
        if kind == "fn":
            return self.fn or self.mod
        if kind == "arrow":
            return self.arrow or self.mod
        if kind == "nav":
            return self.nav or self.mod
        return self.mod


THEMES = {
    "gambit": Theme("#2b1d40", ("#efe4cc", "#2b1d40"), ("#5d3d86", "#f1e6ff"), ("#e0aa2e", "#2b1d40"),
                    space=("#efe4cc", "#2b1d40"), arrow=("#e0aa2e", "#2b1d40"), esc="♞"),
    "panda": Theme("#f2f2f0", ("#fbfbfa", "#1c1c1c"), ("#fbfbfa", "#1c1c1c"), ("#1c1c1e", "#f5f5f5"),
                   space=("#1c1c1e", "#f5f5f5"), keys={"ArrowUp": ("#1c1c1e", "#f5f5f5")}),
    "sakura": Theme("#f4c9d6", ("#fff5f8", "#b5466b"), ("#eaa3bb", "#5b1f33"), ("#b5466b", "#fff5f8"),
                    space=("#fff5f8", "#b5466b"), esc="✿"),
    "ocean": Theme("#0e2a47", ("#bfe6f2", "#0e2a47"), ("#1f5c8a", "#dff4ff"), ("#f2b84b", "#0e2a47"),
                   rows=("#e4f6fb", "#d0eef7", "#b9e4f1", "#9fd8ea", "#84cbe2", "#6bbedb")),
    "retro": Theme("#d9d1bb", ("#ece6d4", "#3b3a36"), ("#9c978a", "#f4f1e8"), ("#c8433a", "#f4f1e8"),
                   space=("#ece6d4", "#3b3a36"), fn=("#9c978a", "#f4f1e8")),
    "matcha": Theme("#e9e4d4", ("#f6f2e6", "#4d6b3c"), ("#94b07a", "#24351b"), ("#4d6b3c", "#f6f2e6"),
                    space=("#94b07a", "#24351b"), esc="❦"),
    "synthwave": Theme("#130d26", ("#2a1b4a", "#ff71ce"), ("#3b1d6b", "#01cdfe"), ("#ff71ce", "#130d26"),
                       rows=("#4b1d6e", "#43207a", "#3a2387", "#302792", "#262b9c", "#1d2fa6"),
                       space=("#01cdfe", "#130d26"), esc="☼"),
    "coffee": Theme("#3d2a20", ("#f0e2cc", "#3d2a20"), ("#8a5a3b", "#f7ecdc"), ("#c58b4d", "#2a1a12"),
                    space=("#8a5a3b", "#f7ecdc")),
    "midnight": Theme("#0b0f1a", ("#1b2438", "#9fb4d9"), ("#121a2b", "#5d7299"), ("#f2c94c", "#0b0f1a"),
                      esc="☾"),
    "rainbow": Theme("#f7f7f7", ("#ffffff", "#333333"), ("#e8e8e8", "#555555"), ("#ff5c5c", "#ffffff"),
                     rows=("#ff8a8a", "#ffb36b", "#ffe36b", "#8fe38f", "#7fc4ff", "#c49bff"), esc="♥"),
    "mint": Theme("#cdeee2", ("#f4fffa", "#2e6b57"), ("#7fd1b5", "#123d30"), ("#2e6b57", "#f4fffa"),
                  space=("#7fd1b5", "#123d30")),
    "carbon": Theme("#26282b", ("#3a3d42", "#e8e8e8"), ("#2a2c30", "#a9adb5"), ("#ff6b2c", "#111111"),
                    space=("#2a2c30", "#a9adb5"), arrow=("#ff6b2c", "#111111")),
}
THEME_IDS = list(THEMES)


# ================================================================== drawings
# Pixel art, two pixels per character cell (half blocks). "." is transparent. The bottom row of a
# drawing sits on the keyboard's top edge.
@dataclass
class Art:
    pixels: tuple
    palette: dict


ARTS = {
    "none": None,
    "knight": Art(("...gg....",
                   "..gggg...",
                   ".ggkgggg.",
                   "gggggggg.",
                   "gg..gggg.",
                   "....gggg.",
                   "...ggggg.",
                   "..ggggggg"), {"g": "#e0aa2e", "k": "#2b1d40"}),
    "cat": Art(("o.....o...",
                "oo...oo...",
                "ooooooo...",
                "okoooko...",
                "oowpwoo..o",
                ".osooso..o",
                ".oooooooo.",
                ".oo.oo...."), {"o": "#f0a04b", "s": "#c9772c", "k": "#1c1c1c", "w": "#fff4e6",
                                 "p": "#f29bb6"}),
    "blossom": Art(("bb.........",
                    ".bbb...pp..",
                    "..pwbbbpyp.",
                    ".pypp.bpp..",
                    "..pp...bb.p",
                    ".......pyp.",
                    "........p.."), {"b": "#6b3f2a", "p": "#f39ab8", "w": "#ffd6e3", "y": "#ffd34d"}),
    "panda": Art(("kk.....kk",
                  "kwwwwwwwk",
                  "wkkwwwkkw",
                  "wkowwwokw",
                  "wwwwkwwww",
                  ".wwwwwww.",
                  "..kkkkk.."), {"k": "#1c1c1c", "w": "#fbfbfa", "o": "#fbfbfa"}),
    "whale": Art(("..w.w.......",
                  "...w........",
                  ".bbbbb....b.",
                  "bbbbbbbb.bb.",
                  "bkbbbbbbbb..",
                  "lllllllbb...",
                  ".lllllll...."), {"b": "#2f6fae", "l": "#a9d6f5", "k": "#0e2a47", "w": "#bfe6f2"}),
    "floppy": Art(("kkkkkkkkk.",
                   "kkssssskkk",
                   "kkssksskkk",
                   "kkkkkkkkkk",
                   "kwwwwwwwwk",
                   "kwrrrrrrwk",
                   "kwwwwwwwwk"), {"k": "#3d4f8f", "s": "#c9ccd1", "w": "#f4f1e8", "r": "#c8433a"}),
    "cactus": Art(("...gg....",
                   "g..gg..g.",
                   "gg.gg.gg.",
                   ".gggggg..",
                   "...gg....",
                   "..tttt...",
                   "..tttt..."), {"g": "#5d9b4a", "t": "#c56a3c"}),
    "sun": Art(("...yyyy...",
                ".yyyyyyyy.",
                "oooooooooo",
                "..........",
                "pppppppppp",
                "..........",
                ".mmmmmmmm."), {"y": "#ffd34d", "o": "#ff9a3c", "p": "#ff5fa2", "m": "#c13bd6"}),
    "coffee": Art(("..s..s...",
                   "...s..s..",
                   "..s..s...",
                   "wwwwwww..",
                   "wcccccwww",
                   "wwwwwwww.",
                   ".wwwww..."), {"s": "#c9ccd1", "w": "#f7ecdc", "c": "#6b3f2a"}),
    "moon": Art(("..yyy...*.",
                 ".yy......",
                 "yy....*...",
                 "yy........",
                 "yy...*....",
                 ".yy.......",
                 "..yyy....."), {"y": "#f2c94c", "*": "#dfe8ff"}),
    "heart": Art((".rr.rr.",
                  "rwrrrrr",
                  "rrrrrrr",
                  ".rrrrr.",
                  "..rrr..",
                  "...r..."), {"r": "#ff4d6d", "w": "#ffc2cf"}),
    "duck": Art(("..yyy....",
                 ".yykyoo..",
                 ".yyyy....",
                 "...yyyy.y",
                 "..yyyyyyy",
                 "..yyyyyy.",
                 "...yyyy.."), {"y": "#ffd34d", "k": "#1c1c1c", "o": "#ff8c2a"}),
    "rocket": Art(("....r....",
                   "...www...",
                   "...wbw...",
                   "...www...",
                   "..rwwwr..",
                   "..r.o.r..",
                   "....o...."), {"r": "#e8484d", "w": "#f2f2f2", "b": "#5aa8e8", "o": "#ff9a3c"}),
    "dots": Art(("rr.yy.gg",), {"r": "#ff5f56", "y": "#ffbd2e", "g": "#27c93f"}),
}
ART_IDS = list(ARTS)
THEME_ART = {"gambit": "knight", "panda": "panda", "sakura": "blossom", "ocean": "whale", "retro": "floppy",
             "matcha": "cactus", "synthwave": "sun", "coffee": "coffee", "midnight": "moon", "rainbow": "heart",
             "mint": "cat", "carbon": "rocket"}


# ==================================================================== models
@dataclass
class Model:
    id: str
    name: str
    shape: str
    theme: Theme
    art: str = "none"
    year: str = ""
    marks: tuple = ()               # ("top"/"bottom", align, text, colour) or ("gap", code, text, colour)
    labels: dict = field(default_factory=dict)
    ansi_only: bool = False


_MAC = {"MetaLeft": "⌘", "MetaRight": "⌘", "AltLeft": "⌥", "AltRight": "⌥", "ControlLeft": "⌃", "Escape": "esc"}
FAMOUS = [
    Model("victus16", "HP Victus 16", "victus",
          Theme("#3a3c42", ("#141518", "#bfe3ff"), ("#141518", "#a7d3f7"), ("#141518", "#bfe3ff"),
                knob="#bfe3ff"),
          year="2021", marks=(("bottom", "left", "VICTUS", "#8e939c"),), labels={"CapsLock": "⇪"}),
    Model("keychron-k3", "Keychron K3", "75n",
          Theme("#2b2c30", ("#62656b", "#f2f2f2"), ("#3e4044", "#e6e6e6"), ("#3e4044", "#e6e6e6"),
                keys={"Escape": ("#e0473a", "#ffffff")}),
          year="2020"),
    Model("aula-f75", "Aula F75", "75k",
          Theme("#eef0f2", ("#f7f7f5", "#24314d"), ("#b9cde2", "#24314d"), ("#263553", "#eef3fa"),
                space=("#263553", "#eef3fa"), arrow=("#263553", "#eef3fa"), knob="#8d939c",
                keys={"F5": ("#b9cde2", "#24314d"), "F6": ("#b9cde2", "#24314d"), "F7": ("#b9cde2", "#24314d"),
                      "F8": ("#b9cde2", "#24314d"), "Backspace": ("#b9cde2", "#24314d")},
                fn=("#f7f7f5", "#24314d")),
          year="2024"),
    Model("hhkb", "HHKB Professional", "hhkb",
          Theme("#e7e6e1", ("#f3f2ee", "#3a3a3a"), ("#b9b8b3", "#2f2f2f"), ("#b9b8b3", "#2f2f2f"),
                space=("#f3f2ee", "#3a3a3a")),
          year="1996", labels={"MetaLeft": "◆", "MetaRight": "◆", "AltLeft": "◇", "AltRight": "◇",
                               "ControlLeft": "ctrl"}, ansi_only=True),
    Model("apple-magic", "Apple Magic Keyboard", "mac",
          Theme("#d6d8db", ("#fbfbfb", "#2c2c2e"), ("#fbfbfb", "#2c2c2e"), ("#fbfbfb", "#2c2c2e"),
                space=("#fbfbfb", "#2c2c2e")),
          year="2015", labels=_MAC),
    Model("macbook", "MacBook Air", "mac",
          Theme("#bfc3c8", ("#1d1d1f", "#e8e8ea"), ("#1d1d1f", "#e8e8ea"), ("#1d1d1f", "#e8e8ea"),
                space=("#1d1d1f", "#e8e8ea")),
          year="2020", labels=_MAC),
    Model("thinkpad", "ThinkPad T", "thinkpad",
          Theme("#1b1b1c", ("#262628", "#e6e6e6"), ("#262628", "#e6e6e6"), ("#262628", "#e6e6e6")),
          year="1992", marks=(("gap", "KeyH", "●", "#e1141e"), ("bottom", "center", "━━━━━ ━━━ ━━━━━", "#4a4a4c"))),
    Model("model-m", "IBM Model M", "100",
          Theme("#d8d0b9", ("#ebe5d3", "#2b2b2b"), ("#9d988b", "#1f1f1f"), ("#9d988b", "#1f1f1f"),
                fn=("#9d988b", "#1f1f1f"), nav=("#9d988b", "#1f1f1f"),
                keys={k: ("#9d988b", "#1f1f1f") for k in ("NumLock", "NumpadDivide", "NumpadMultiply",
                                                          "NumpadSubtract", "NumpadAdd", "NumpadEnter")}),
          year="1985", marks=(("frow", 18.75, "•  •  •", "#3fbf3f"),)),
    Model("k70", "Corsair K70", "100",
          Theme("#141414", ("#0d0d0d", "#ff2b2b"), ("#0d0d0d", "#ff2b2b"), ("#0d0d0d", "#ff2b2b"),
                space=("#0d0d0d", "#ff2b2b")),
          year="2013", marks=(("frow", 18.75, "◂ ◼ ▸", "#9a9a9a"),)),
    Model("mx-keys", "Logitech MX Keys", "100",
          Theme("#6b6e74", ("#2a2b2f", "#ededed"), ("#2a2b2f", "#ededed"), ("#2a2b2f", "#ededed"),
                space=("#2a2b2f", "#ededed")),
          year="2019"),
]
FAMOUS_BY_ID = {m.id: m for m in FAMOUS}
MODEL_IDS = ["custom"] + [m.id for m in FAMOUS]


@dataclass
class Design:
    """What to draw: a board for a layout, its colours and its drawing."""
    board: Board
    theme: Theme
    art: Art | None
    name: str


def design_for(prefs: dict, layout) -> Design:
    mid = prefs.get("kb_model") or "custom"
    m = FAMOUS_BY_ID.get(mid)
    if m is not None:
        lay = layout
        if m.ansi_only and layout.iso:
            lay = _ansi(layout)
        board = build(m.shape, lay)
        board.marks = list(m.marks)
        _label(board, lay, m.labels, m.theme)
        _blank(board, prefs, m.theme)
        return Design(board, m.theme, ARTS.get(m.art), m.name)
    theme_id = prefs.get("kb_theme") if prefs.get("kb_theme") in THEMES else "gambit"
    theme = THEMES[theme_id]
    size = prefs.get("kb_size") if prefs.get("kb_size") in SIZES else "75"
    art = prefs.get("kb_art", THEME_ART.get(theme_id))
    board = build(size, layout)
    labels = {"Escape": theme.esc} if theme.esc else {}
    _label(board, layout, labels, theme)
    _blank(board, prefs, theme)
    return Design(board, theme, ARTS.get(art if art in ARTS else "none"), "")


def _blank(board: Board, prefs: dict, theme: Theme) -> None:
    """Blank keycaps (prefs["kb_blank"]): no legends at all, the classic way to learn not to look.
    An artisan Esc keeps its drawing: it is a decoration, not a legend."""
    if not prefs.get("kb_blank"):
        return
    for k in board.keys:
        if not (k.code == "Escape" and theme.esc):
            k.label = ""


def _ansi(layout):
    from dataclasses import replace
    return replace(layout, iso="")


def _label(board: Board, layout, labels: dict, theme: Theme) -> None:
    for k in board.keys:
        if k.code and not k.label:
            k.label = legend(k.code, layout, labels)
            if theme.lower and len(k.label) == 1:
                k.label = k.label.lower()


# ===================================================================== draw
def shade(h: str, f: float = 0.7) -> str:
    r, g, b = ui.hex_rgb(h)
    return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))


def _col(xu: float, unit: int) -> int:
    return int(xu * unit + 0.5)          # half up: round() would give uneven keys


def art_lines(art: Art | None) -> int:
    """Text lines a drawing needs above the keyboard (its last row sits on the top edge)."""
    if art is None:
        return 0
    return (len(art.pixels) - 1 + 1) // 2


def size(d: Design, unit: int = 4, tall: bool = False, art: bool = True) -> tuple:
    b = d.board
    w = _col(b.width, unit) - 1 + 4
    h = 2 + (b.rows * 2 if tall else b.rows)
    if any(m[0] == "top" for m in b.marks):
        h += 1
    if any(m[0] == "bottom" for m in b.marks):
        h += 1
    if art:
        h += art_lines(d.art)
    return h, w


def fit(d: Design, max_h: int, max_w: int, allow_tall: bool = True, allow_art: bool = True,
        prefer_tall: bool = False):
    """Biggest way to draw ``d`` in the room given: (design, unit, tall, art) or None.

    ``prefer_tall``: a board with real key height (and its skirt) beats one with the drawing
    or the F-row; only a room too low for any tall board gets the flat one."""
    tries = []
    if prefer_tall and allow_tall:
        for unit in (4, 3):
            for dd in (d, Design(d.board.without_frow(), d.theme, d.art, d.name)):
                if allow_art and dd.art is not None:
                    tries.append((dd, unit, True, True))
                tries.append((dd, unit, True, False))
    for unit in (4, 3):
        for dd in (d, Design(d.board.without_frow(), d.theme, d.art, d.name)):
            if allow_tall:
                tries.append((dd, unit, True, allow_art and dd.art is not None))
            if allow_art and dd.art is not None:
                tries.append((dd, unit, False, True))
            tries.append((dd, unit, False, False))
    for dd, unit, tall, art in tries:
        h, w = size(dd, unit, tall, art)
        if h <= max_h and w <= max_w:
            return dd, unit, tall, art
    return None


def draw(win, y: int, x: int, d: Design, unit: int = 4, tall: bool = False, art: bool = True,
         colors: dict | None = None) -> None:
    """Draw a design with its top-left corner (drawing included) at y, x.

    ``colors`` overrides keys: code -> (keycap, legend), for highlights, fingers or switches."""
    colors = colors or {}
    b, th = d.board, d.theme
    case = th.case
    wcols = _col(b.width, unit) - 1 + 4
    left = x + 2
    above = art_lines(d.art) if art else 0
    # ------------------------------------------- drawing + top edge
    canvas_rows = 2 * (above + 1)
    grid = [[None] * wcols for _ in range(canvas_rows)]
    for cx in range(wcols):
        grid[-1][cx] = case
    if art and d.art is not None:
        px = d.art.pixels
        aw = max(len(r) for r in px)
        ax = wcols - aw - 3
        top = canvas_rows - 1 - len(px)
        for ry, row in enumerate(px):
            for rx, ch in enumerate(row):
                if ch != ".":
                    yy = top + ry
                    if 0 <= yy < canvas_rows and 0 <= ax + rx < wcols:
                        grid[yy][ax + rx] = d.art.palette.get(ch, case)
    for line in range(above + 1):
        for cx in range(wcols):
            up, down = grid[2 * line][cx], grid[2 * line + 1][cx]
            if up is None and down is None:
                continue
            if line == above and up is None and cx in (0, wcols - 1):
                ui.put(win, y + line, x + cx, "▗" if cx == 0 else "▖", ui.rgb(case))
            elif up is None:
                ui.put(win, y + line, x + cx, "▄", ui.rgb(down))
            elif down is None:
                ui.put(win, y + line, x + cx, "▀", ui.rgb(up))
            else:
                ui.put(win, y + line, x + cx, "▀", ui.rgb(up, down))
    yy = y + above + 1
    case_attr = ui.rgb(None, case)
    # ------------------------------------------- top marks
    if any(m[0] == "top" for m in b.marks):
        ui.put(win, yy, x, " " * wcols, case_attr)
        _bezel_marks(win, yy, x, wcols, b.marks, "top", case)
        yy += 1
    first = yy
    step = 2 if tall else 1
    for line in range(b.rows * step):
        ui.put(win, yy + line, x, " " * wcols, case_attr)
    # ------------------------------------------- keys
    bottoms = {}
    for k in b.keys:
        if k.join:
            continue
        bottoms[(k.code, k.row)] = k
    for k in b.keys:
        x0 = left + _col(k.x, unit)
        x1 = left + _col(k.x + k.w, unit) - 1
        cw = x1 - x0
        if cw <= 0:
            continue
        ky = first + k.row * step
        if k.kind == "knob":
            ui.put(win, ky, x0, "◉".center(cw), ui.rgb(th.knob, case, ui.curses.A_BOLD))
            continue
        bg, fg = colors.get(k.code) or next((colors[a] for a in k.alias if a in colors), None) or th.colors(k)
        label = k.label
        if ui.width_of(label) > cw:
            label = ui.clip(SHORT.get(label, label), cw)
        if k.kind in ("alpha", "num", "fn", "arrow", "knob") or k.w <= 1 or len(label) <= 1 and k.w < 1.6:
            text = label.center(cw) if cw > 2 else label.ljust(cw)
        else:
            text = (" " + label).ljust(cw) if ui.width_of(label) < cw else label
        text = ui.clip(text, cw) + " " * max(0, cw - ui.width_of(text))
        ui.put(win, ky, x0, text, ui.rgb(fg, bg, ui.curses.A_BOLD if k.kind != "space" else 0))
        if tall:
            below = bottoms.get((k.code, k.row + 1)) if k.join else None
            for cx in range(x0, x1):
                if below is not None and left + _col(below.x, unit) <= cx < left + _col(below.x + below.w, unit) - 1:
                    ui.put(win, ky + 1, cx, " ", ui.rgb(None, bg))
                else:
                    ui.put(win, ky + 1, cx, "▀", ui.rgb(shade(bg), case))
    # ------------------------------------------- marks between keys / on the function row
    for m in b.marks:
        if m[0] == "gap":
            k = next((k for k in b.keys if k.code == m[1]), None)
            if k is not None:
                ui.put(win, first + k.row * step + (1 if tall else 0), left + _col(k.x, unit) - 1, m[2],
                       ui.rgb(m[3], case, ui.curses.A_BOLD))
        elif m[0] == "frow" and b.frow:
            ui.put(win, first, left + _col(m[1], unit), m[2], ui.rgb(m[3], case, ui.curses.A_BOLD))
    yy = first + b.rows * step
    if any(m[0] == "bottom" for m in b.marks):
        ui.put(win, yy, x, " " * wcols, case_attr)
        _bezel_marks(win, yy, x, wcols, b.marks, "bottom", case)
        yy += 1
    ui.put(win, yy, x, "▝" + "▀" * (wcols - 2) + "▘", ui.rgb(case))


def _bezel_marks(win, y, x, wcols, marks, where, case):
    for m in marks:
        if m[0] != where:
            continue
        text = m[2]
        if m[1] == "left":
            cx = x + 3
        elif m[1] == "right":
            cx = x + wcols - 3 - ui.width_of(text)
        else:
            cx = x + (wcols - ui.width_of(text)) // 2
        ui.put(win, y, cx, text, ui.rgb(m[3], case, ui.curses.A_BOLD))


# ============================================================ highlighting
SWITCH_RGB = {"red": ("#d70000", "#ffffff"), "blue": ("#005fff", "#ffffff"), "brown": ("#875f00", "#ffffff"),
              "gold": ("#d7af00", "#000000"), "cyan": ("#5fffff", "#000000"), "silent": ("#875faf", "#ffffff")}
FLASH = ("#ffffff", "#000000")
TARGET = ("#ff5f00", "#ffffff")
WRONG = ("#d70000", "#ffffff")
FINGER_RGB = {0: ("#d7afd7", "#000000"), 1: ("#87d7ff", "#000000"), 2: ("#afff87", "#000000"),
              3: ("#ffffaf", "#000000"), 4: ("#bcbcbc", "#000000")}
for _f, _v in ((5, 4), (6, 3), (7, 2), (8, 1), (9, 0)):
    FINGER_RGB[_f] = FINGER_RGB[_v]


def code_at(r: int, c: int) -> str | None:
    """Physical key of a typing-school position (row, col); -1 ISO key, -2 / 99 shifts, row 4 space."""
    if r == 4:
        return "Space"
    if c == -1:
        return "IntlBackslash"
    if c == -2:
        return "ShiftLeft"
    if c == 99:
        return "ShiftRight"
    if r == 3 and c == 10:
        return "IntlRo"
    if 0 <= r < len(KS.ROWS) and 0 <= c < len(KS.ROWS[r]):
        code = KS.ROWS[r][c]
        if code == "Backslash" and r == 1:
            return "Backslash"
        return code
    return None


def finger_colors(layout) -> dict:
    """Keycap colours by finger for every key the typing school uses."""
    out = {}
    for r, row in enumerate(layout.rows):
        for c in range(len(row)):
            code = code_at(r, c)
            if code:
                out[code] = FINGER_RGB[layout.finger_at(r, c)]
    if layout.iso:
        out["IntlBackslash"] = FINGER_RGB[0]
    out["ShiftLeft"] = FINGER_RGB[0]
    out["ShiftRight"] = FINGER_RGB[9]
    out["Space"] = FINGER_RGB[4]
    return out
