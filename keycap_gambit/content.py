"""Static game content: keyboards (decks), switches (seals), gadgets, bosses, hand types."""

from __future__ import annotations

from dataclasses import dataclass, field

# ------------------------------------------------------------------- hand types
# id -> (base chips, base mult, chips per level, mult per level)
HAND_TYPES: dict[str, tuple[int, float, int, float]] = {
    "stumble": (5, 1, 5, 0.5),
    "paragraph": (10, 2, 10, 1),
    "streak": (25, 3, 15, 1),
    "sprinter": (35, 4, 20, 2),
    "flawless": (45, 4, 20, 2),
    "divine": (80, 8, 30, 3),
}
HAND_ORDER = ["divine", "flawless", "sprinter", "streak", "paragraph", "stumble"]


def hand_values(hand: str, level: int) -> tuple[int, float]:
    c, m, dc, dm = HAND_TYPES[hand]
    return c + dc * (level - 1), m + dm * (level - 1)


# -------------------------------------------------------------------- keyboards
@dataclass(frozen=True)
class Keyboard:
    id: str
    sound: str
    art_color: str
    start_switches: dict = field(default_factory=dict)
    unlock: tuple | None = None  # ("ante", n) | ("win",) | None


KEYBOARDS: list[Keyboard] = [
    Keyboard("office", "membrane", "white"),
    Keyboard("redmech", "red", "red", {"e": "red", "a": "red"}),
    Keyboard("bluemech", "blue", "blue", {"o": "blue"}),
    Keyboard("laptop", "chiclet", "cyan", unlock=("ante", 3)),
    Keyboard("sixty", "thock", "magenta", unlock=("ante", 5)),
    Keyboard("split", "silent", "green", unlock=("ante", 7)),
    Keyboard("typewriter", "typewriter", "yellow", unlock=("win",)),
]
KEYBOARD_BY_ID = {k.id: k for k in KEYBOARDS}

# --------------------------------------------------------------------- switches
@dataclass(frozen=True)
class Switch:
    id: str
    price: int
    color: str
    sound: str


SWITCHES: list[Switch] = [
    Switch("red", 3, "red", "red"),
    Switch("blue", 4, "blue", "blue"),
    Switch("brown", 4, "brown", "brown"),
    Switch("panda", 7, "gold", "panda"),
    Switch("glass", 5, "cyan", "glass"),
    Switch("silent", 4, "silent", "silent"),
]
SWITCH_BY_ID = {s.id: s for s in SWITCHES}

# ---------------------------------------------------------------------- gadgets
@dataclass(frozen=True)
class Gadget:
    id: str
    price: int
    icon: str


GADGETS: list[Gadget] = [
    Gadget("coffee", 4, "∪"),
    Gadget("wristrest", 4, "▭"),
    Gadget("rgb", 7, "✦"),
    Gadget("duck", 5, "◐"),
    Gadget("metronome", 6, "♩"),
    Gadget("coil", 5, "§"),
    Gadget("plant", 5, "♣"),
    Gadget("dictionary", 5, "¶"),
    Gadget("postit", 6, "▤"),
    Gadget("bin", 4, "∇"),
    Gadget("headphones", 6, "♫"),
    Gadget("piggy", 5, "$"),
    Gadget("corrector", 5, "✎"),
    Gadget("energy", 4, "ϟ"),
    Gadget("cat", 6, "^"),
    Gadget("chair", 5, "♜"),
]
GADGET_BY_ID = {g.id: g for g in GADGETS}

MANUAL_PRICE = 3
MAX_GADGETS = 5

# ----------------------------------------------------------------------- bosses
# category: text (changes which words), display (changes how they look), rule
@dataclass(frozen=True)
class Boss:
    id: str
    category: str
    min_ante: int = 1
    final_ok: bool = True  # may be paired with a text boss on the final ante


BOSSES: list[Boss] = [
    Boss("tourist", "text"),
    Boss("polyglot", "text", 2),
    Boss("academy", "text"),
    Boss("accountant", "text"),
    Boss("lefty", "text"),
    Boss("coder", "text", 2),
    Boss("grammar", "text"),
    Boss("shouter", "display"),
    Boss("mirror", "display", 3, final_ok=False),
    Boss("fog", "display"),
    Boss("ghost", "display", 3),
    Boss("perfectionist", "rule", 3, final_ok=False),
    Boss("nobackspace", "rule"),
    Boss("thief", "rule"),
    Boss("clock", "rule", 2),
]
BOSS_BY_ID = {b.id: b for b in BOSSES}
PERFECTIONIST_SLIPS = 3  # The Perfectionist ends the hand on this many mistakes

FINAL_ANTE = 8

# score targets for the small blind of each ante; big = x1.5, boss = x1.7
BASE_TARGETS = [300, 750, 1800, 4000, 8000, 14000, 23000, 36000]
BLIND_MULT = {"small": 1.0, "big": 1.5, "boss": 1.7}
BLIND_REWARD = {"small": 3, "big": 4, "boss": 5}


def target_for(ante: int, kind: str) -> int:
    if ante <= len(BASE_TARGETS):
        base = BASE_TARGETS[ante - 1]
    else:
        base = BASE_TARGETS[-1] * (1.7 ** (ante - len(BASE_TARGETS)))
    value = base * BLIND_MULT[kind]
    step = 50 if value < 10000 else 500
    return int(round(value / step) * step)


KEY_ROWS = ["qwertyuiop", "asdfghjklñ", "zxcvbnm"]
ALL_KEYS = set("".join(KEY_ROWS))
