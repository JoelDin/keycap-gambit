"""Realistic mechanical keyboard sounds for the typing school.

Nothing is recorded: every keystroke is synthesised from the parts that make
noise in a real keyboard (modal synthesis, short excitations ringing
resonators), so any board can be combined with any switch:

* bottom-out: the stem hits the bottom housing and the keycap jolts. Nylon or
  POM housings give a deep "thock", polycarbonate a brighter "clack".
* the plate rings: aluminium and steel ping, FR4 is medium, PC and PP are soft.
* the case resonates: aluminium sounds solid and low, plastic hollow unless foamed.
* gasket mounting softens the transient; foam shortens the hollow ring.
* top-out: when the key comes back up the stem hits the top housing. That second
  sound is played a few tens of milliseconds after the press, like a real key.
* extras: spring ping, scratch of dry switches, tactile bump, click jacket or
  click bar, stabiliser rattle on the big keys and a bit of room reflection.
"""

from __future__ import annotations

import array
import math
import random
import threading
from dataclasses import dataclass

from . import synth

SR = synth.SR


# ================================================================== catalogue
@dataclass(frozen=True)
class Switch:
    id: str
    name: str           # product name; "" = use the translated name of its kind
    kind: str           # linear tactile clicky bar silent topre buckling membrane scissor
    bottom: float       # bottom-out: 0 deep (nylon, POM) .. 1 bright (PC, long pole)
    top: float          # top-out brightness 0..1
    lube: float         # 0 dry and scratchy .. 1 buttery
    tag: str            # sound character: thock creamy clack click muted marbly soft
    weight: float = 1.0  # spring: >1 heavier, harder bottom-out


@dataclass(frozen=True)
class Board:
    id: str
    name: str
    case: str           # aluminum | plastic
    plate: str          # fr4 pc pp alu steel none
    mount: str          # gasket tray top integrated
    foam: float         # 0..1
    caps: str           # pbt | abs
    stock: str          # switch it ships with
    stabs: float        # 0 rattly .. 1 tuned
    size: str


SWITCHES = [
    Switch("kailh_cocoa", "Kailh Cocoa", "linear", 0.38, 0.85, 0.8, "marbly"),
    Switch("leobog_reaper", "LEOBOG Reaper", "linear", 0.28, 0.45, 0.85, "creamy"),
    Switch("leobog_graywood", "LEOBOG Graywood V3", "linear", 0.35, 0.7, 0.85, "creamy", 0.9),
    Switch("hmx_violet", "HMX Violet", "linear", 0.42, 0.6, 0.75, "marbly"),
    Switch("cherry_red", "Cherry MX Red", "linear", 0.45, 0.45, 0.15, "clack", 0.95),
    Switch("cherry_black", "Cherry MX Black", "linear", 0.4, 0.42, 0.2, "thock", 1.3),
    Switch("cherry_brown", "Cherry MX Brown", "tactile", 0.45, 0.45, 0.15, "clack"),
    Switch("cherry_blue", "Cherry MX Blue", "clicky", 0.5, 0.5, 0.15, "click", 1.15),
    Switch("gateron_yellow", "Gateron Yellow", "linear", 0.45, 0.65, 0.45, "clack"),
    Switch("gateron_milky", "Gateron Milky Yellow", "linear", 0.25, 0.3, 0.4, "thock"),
    Switch("gateron_oil_king", "Gateron Oil King", "linear", 0.18, 0.35, 0.9, "thock", 1.1),
    Switch("gateron_ink", "Gateron Ink Black V2", "linear", 0.78, 0.85, 0.6, "clack", 1.15),
    Switch("gateron_jupiter", "Gateron Jupiter Red", "linear", 0.45, 0.5, 0.75, "creamy"),
    Switch("gateron_brown", "Gateron Brown", "tactile", 0.45, 0.55, 0.3, "clack"),
    Switch("gateron_blue", "Gateron Blue", "clicky", 0.5, 0.6, 0.3, "click", 1.1),
    Switch("akko_cream", "Akko Cream Yellow", "linear", 0.2, 0.35, 0.65, "creamy"),
    Switch("nk_cream", "NovelKeys Cream", "linear", 0.15, 0.25, 0.45, "thock", 1.1),
    Switch("holy_panda", "Holy Panda", "tactile", 0.4, 0.6, 0.35, "thock", 1.1),
    Switch("boba_u4t", "Gazzew Boba U4T", "tactile", 0.22, 0.3, 0.55, "thock", 1.15),
    Switch("boba_u4", "Gazzew Boba U4", "silent", 0.2, 0.2, 0.6, "muted"),
    Switch("box_white", "Kailh Box White", "bar", 0.55, 0.6, 0.35, "click"),
    Switch("box_jade", "Kailh Box Jade", "bar", 0.55, 0.65, 0.3, "click", 1.2),
    Switch("topre", "Topre 45g", "topre", 0.3, 0.4, 0.8, "thock"),
    Switch("buckling", "", "buckling", 0.6, 0.6, 0.1, "click", 1.4),
    Switch("membrane", "", "membrane", 0.2, 0.2, 0.5, "muted"),
    Switch("scissor", "", "scissor", 0.6, 0.5, 0.6, "soft"),
]
SWITCH_BY_ID = {s.id: s for s in SWITCHES}

BOARDS = [
    Board("rainy75", "Wobkey Rainy75 Pro", "aluminum", "fr4", "gasket", 0.85, "pbt",
          "kailh_cocoa", 0.9, "75%"),
    Board("rainy75lite", "Wobkey Rainy75 Lite", "aluminum", "pp", "gasket", 0.75, "pbt",
          "hmx_violet", 0.85, "75%"),
    Board("aulaf75", "Epomaker x Aula F75", "plastic", "pc", "gasket", 0.95, "pbt",
          "leobog_reaper", 0.8, "75%"),
    Board("v3max", "Keychron V3 Max", "plastic", "pc", "gasket", 0.8, "pbt",
          "gateron_jupiter", 0.8, "TKL"),
    Board("k2", "Keychron K2", "plastic", "steel", "tray", 0.2, "abs",
          "gateron_brown", 0.4, "75%"),
    Board("hhkb", "HHKB Professional", "plastic", "steel", "integrated", 0.3, "pbt",
          "topre", 0.7, "60%"),
    Board("modelm", "IBM Model M", "plastic", "steel", "integrated", 0.0, "pbt",
          "buckling", 0.3, "100%"),
    Board("office", "", "plastic", "none", "integrated", 0.4, "abs", "membrane", 0.5, "100%"),
    Board("laptop", "", "aluminum", "none", "integrated", 0.3, "abs", "scissor", 0.9, "—"),
]
BOARD_BY_ID = {b.id: b for b in BOARDS}

# plate: (ring frequency Hz, decay ms, gain)
_PLATE = {"alu": (3100, 20, 0.5), "steel": (3500, 28, 0.55), "fr4": (2400, 11, 0.35),
          "pc": (1750, 8, 0.28), "pp": (1350, 7, 0.24), "none": (2000, 4, 0.08)}
# mount: (transient cutoff Hz, case coupling, plate ping factor)
_MOUNT = {"gasket": (3600, 0.6, 0.7), "tray": (7000, 1.05, 1.3), "top": (5200, 0.85, 1.0),
          "integrated": (4200, 0.8, 1.0)}


# ================================================================ primitives
def _excite(rng: random.Random, ms: float, cutoff: float, amp: float = 1.0) -> list:
    """A knock: one sharp sample followed by a short decaying noise burst."""
    n = max(2, int(SR * ms / 1000))
    x = [rng.uniform(-1, 1) * amp * (1 - i / n) for i in range(n)]
    x[0] += amp * 1.6
    a = math.exp(-2 * math.pi * min(cutoff, SR * 0.45) / SR)
    y, out = 0.0, []
    for v in x:
        y = (1 - a) * v + a * y
        out.append(y)
    return out


def _ring(buf: list, exc: list, at: int, modes) -> None:
    """Add the excitation filtered by two-pole resonators into ``buf`` at ``at``."""
    n = len(buf) - at
    if n <= 0:
        return
    ne = len(exc)
    for freq, decay_ms, gain in modes:
        if gain <= 0 or freq >= SR * 0.47:
            continue
        r = math.exp(-1.0 / max(1.0, decay_ms * SR / 1000))
        w = 2 * math.pi * freq / SR
        c, r2 = 2 * r * math.cos(w), r * r
        g = gain * math.sin(w) * 0.5
        y1 = y2 = 0.0
        stop = min(n, int(decay_ms * SR / 1000 * 7) + ne)
        for i in range(stop):
            y = (exc[i] if i < ne else 0.0) + c * y1 - r2 * y2
            buf[at + i] += y * g
            y2, y1 = y1, y


def _noise_band(buf: list, rng: random.Random, at: int, ms: float, lo: float, hi: float,
                amp: float) -> None:
    """Band-limited noise with a soft envelope (scratch, rubber, rattle)."""
    n = int(SR * ms / 1000)
    a_lo = math.exp(-2 * math.pi * lo / SR)
    a_hi = math.exp(-2 * math.pi * hi / SR)
    l1 = l2 = 0.0
    for i in range(n):
        if at + i >= len(buf):
            break
        v = rng.uniform(-1, 1)
        l1 = (1 - a_hi) * v + a_hi * l1      # low-pass at hi
        l2 = (1 - a_lo) * l1 + a_lo * l2     # minus low-pass at lo = band
        env = math.sin(math.pi * i / n)
        buf[at + i] += (l1 - l2) * amp * env


def _tone(buf: list, at: int, freq: float, decay_ms: float, amp: float) -> None:
    k = math.exp(-1.0 / max(1.0, decay_ms * SR / 1000))
    inc = 2 * math.pi * freq / SR
    e, ph = amp, 0.0
    for i in range(int(decay_ms * SR / 1000 * 6)):
        if at + i >= len(buf):
            break
        buf[at + i] += math.sin(ph) * e
        ph += inc
        e *= k


def _room(buf: list) -> list:
    """Early reflections from the desk and the walls (darker and quieter copies)."""
    out = buf + [0.0] * int(SR * 0.03)
    for delay_ms, gain in ((4.5, 0.16), (11.0, 0.1), (19.0, 0.06), (27.0, 0.035)):
        d = int(SR * delay_ms / 1000)
        y = 0.0
        for i, v in enumerate(buf):
            y = 0.55 * v + 0.45 * y
            out[i + d] += y * gain
    return out


# ================================================================= one sound
_ms = lambda v: int(SR * v / 1000)  # noqa: E731


def _press(board: Board, sw: Switch, rng: random.Random, pitch: float, edge: float,
           big: float) -> list:
    """Key going down. ``big`` > 0 for stabilised keys (space 1.0, enter 0.6)."""
    buf = [0.0] * _ms(170)
    cut, coupling, ping_f = _MOUNT[board.mount]
    pf, pd, pg = _PLATE[board.plate]
    hard = 0.3 + 0.7 * sw.bottom
    w = sw.weight
    t0 = 0
    kind = sw.kind

    # things that happen on the way down, before the bottom-out
    if kind in ("linear", "tactile", "clicky", "bar") and sw.lube < 0.6:
        _noise_band(buf, rng, 0, 7, 1800, 5000, 0.05 * (0.6 - sw.lube))
    if kind == "tactile":
        _ring(buf, _excite(rng, 1.5, 1500, 0.35), 0, [(700 * pitch, 6, 0.5), (1600 * pitch, 4, 0.3)])
        t0 = _ms(8)
    elif kind == "clicky":
        _ring(buf, _excite(rng, 0.4, 9000, 1.0), 0,
              [(3600 * pitch, 3.5, 1.2), (5200 * pitch, 2.5, 0.7), (2200 * pitch, 4, 0.4)])
        t0 = _ms(13)
    elif kind == "bar":
        _ring(buf, _excite(rng, 0.3, 10000, 1.2), 0,
              [(4300 * pitch, 3, 1.4), (6100 * pitch, 2.2, 0.8), (2900 * pitch, 3, 0.5)])
        t0 = _ms(10)
    elif kind == "buckling":
        # the spring buckles and its hammer hits the membrane: the famous click and ping
        _ring(buf, _excite(rng, 0.6, 8000, 1.3), 0,
              [(2600 * pitch, 6, 1.1), (4100 * pitch, 4, 0.6), (1400 * pitch, 8, 0.5)])
        _tone(buf, 0, 2150 * pitch, 70, 0.07)
        _tone(buf, 0, 3350 * pitch, 50, 0.04)
        t0 = _ms(7)

    # the bottom-out
    exc = _excite(rng, 0.5 + (1 - hard) * 1.4, min(cut, 2500 + 7000 * hard), 0.9 * w)
    cap_f, cap_d = (1850, 6.0) if board.caps == "pbt" else (2650, 7.5)
    cap_f *= (1 - 0.32 * big)
    housing = 650 + 1750 * sw.bottom
    body = 260 + 300 * sw.bottom
    if kind == "silent":
        exc = _excite(rng, 2.5, 1400, 0.45)
    elif kind == "topre":
        exc = _excite(rng, 2.0, 2600, 0.9)
        housing, body = 760, 360
    elif kind == "membrane":
        exc = _excite(rng, 3.5, 1800, 0.6)
        housing, body = 520, 260
    elif kind == "scissor":
        exc = _excite(rng, 0.6, 6000, 0.55)
        housing, body = 2600, 900
    modes = [
        (housing * pitch, 4 + (1 - sw.bottom) * 5, 0.45 + 0.65 * sw.bottom),
        (body * pitch, 12 + (1 - sw.bottom) * 10, (0.55 + 0.7 * (1 - sw.bottom)) if kind != "scissor" else 0.2),
        (cap_f * pitch, cap_d * (1 + big), 0.55 + 0.25 * big),
        (pf * pitch * (1 + 0.04 * edge), pd * (1 - 0.5 * board.foam), pg * ping_f),
        (pf * 1.63 * pitch, pd * 0.6 * (1 - 0.5 * board.foam), pg * ping_f * 0.4),
    ]
    if board.case == "aluminum":
        case_modes = [(240 * pitch, 16, 0.55), (610, 9, 0.18)]
    else:
        hollow = 1 - board.foam
        case_modes = [(470 * pitch, 14 + 26 * hollow, 0.35 + 0.45 * hollow),
                      (930, 8 + 14 * hollow, 0.12 + 0.2 * hollow)]
    modes += [(f, d, g * coupling * (0.85 + 0.3 * edge)) for f, d, g in case_modes]
    if kind == "silent":
        modes = [(f, d * 0.6, g * (0.5 if f > 1000 else 1.0)) for f, d, g in modes]
    _ring(buf, exc, t0, modes)
    if kind == "topre":
        _noise_band(buf, rng, t0, 9, 200, 900, 0.12)       # rubber dome collapse
    if kind == "membrane":
        _noise_band(buf, rng, t0, 14, 150, 900, 0.2)

    # stabilisers on the big keys
    if big > 0:
        _ring(buf, _excite(rng, 2.0, 1800, 0.6 * big), t0, [(185, 22, 0.8), (380, 14, 0.4)])
        rattle = max(0.0, 0.75 - board.stabs)
        if rattle:
            for k in range(rng.randint(2, 3)):
                _ring(buf, _excite(rng, 0.3, 9000, rattle * big * 0.9), t0 + _ms(2 + 3.5 * k + rng.random()),
                      [(3900 * pitch, 2.5, 0.9), (2300, 3, 0.4)])

    # spring ping (dry switches on pingy plates)
    ping_amt = (1 - sw.lube) * (0.6 if board.plate in ("alu", "steel") else 0.35)
    if ping_amt > 0.05 and kind in ("linear", "tactile", "clicky", "bar"):
        _tone(buf, t0, rng.uniform(4700, 6200), 45, 0.025 * ping_amt)
    return _room(buf)


def _release(board: Board, sw: Switch, rng: random.Random, pitch: float, big: float) -> list:
    """Key coming back up: the top-out."""
    buf = [0.0] * _ms(110)
    cut, coupling, ping_f = _MOUNT[board.mount]
    pf, pd, pg = _PLATE[board.plate]
    kind = sw.kind
    amp = 0.35 + 0.35 * sw.top
    top = 1500 + 2300 * sw.top
    if kind == "silent":
        amp, top = 0.08, 900
    elif kind == "topre":
        amp, top = 0.55, 1100
    elif kind == "membrane":
        amp, top = 0.12, 700
    elif kind == "scissor":
        amp, top = 0.3, 3000
    elif kind == "buckling":
        amp, top = 0.6, 2300
    exc = _excite(rng, 0.4 + (1 - sw.top), min(cut + 1500, 3000 + 6000 * sw.top), amp)
    cap_f = (1850 if board.caps == "pbt" else 2650) * (1 - 0.32 * big)
    modes = [(top * pitch, 3 + 3 * (1 - sw.top), 0.9),
             (cap_f * pitch * 1.05, 4.5, 0.4),
             (pf * pitch, pd * 0.7 * (1 - 0.5 * board.foam), pg * ping_f * 0.6),
             (300 + 200 * sw.top, 9, 0.25 * coupling)]
    _ring(buf, exc, 0, modes)
    if kind == "clicky":
        _ring(buf, _excite(rng, 0.4, 8000, 0.35), _ms(1), [(3300 * pitch, 3, 0.8)])
    elif kind == "bar":
        _ring(buf, _excite(rng, 0.3, 10000, 0.5), 0, [(4500 * pitch, 2.6, 1.0), (6300 * pitch, 2, 0.5)])
    elif kind == "buckling":
        _tone(buf, 0, 2150 * pitch, 60, 0.05)
    if big > 0 and board.stabs < 0.75:
        _ring(buf, _excite(rng, 0.3, 9000, (0.75 - board.stabs) * big * 0.7), _ms(3),
              [(3700 * pitch, 2.5, 0.8)])
    return _room(buf)


# ===================================================================== banks
# Keys of a real board do not all sound the same: the row changes the keycap
# height and the column changes how close the key is to the case and mounts.
ROWS = ["1234567890", "qwertyuiop", "asdfghjklñ", "zxcvbnm"]
_ROW_PITCH = [-0.035, 0.0, 0.018, 0.03]
SPECIAL = {" ": "space", "\n": "enter", "ENTER": "enter", "BACKSPACE": "back"}


def variant_for(ch: str) -> str:
    if ch in SPECIAL:
        return SPECIAL[ch]
    base = ch.lower()
    for r, row in enumerate(ROWS):
        c = row.find(base)
        if c >= 0:
            return f"{r}{min(2, c * 3 // len(row))}"
    return "33"   # punctuation lives on the right of the bottom row


class KeyBank:
    def __init__(self, board: Board, sw: Switch, seed: int = 11):
        rng = random.Random(f"{board.id}/{sw.id}/{seed}")
        self.press: dict[str, list] = {}
        self.release: dict[str, list] = {}
        gain = {"buckling": 1.0, "bar": 0.95, "clicky": 0.92, "membrane": 0.55, "silent": 0.42,
                "scissor": 0.5}.get(sw.kind, 0.8)
        names = [f"{r}{g}" for r in range(4) for g in range(3)] + ["33", "space", "enter", "back"]
        for name in names:
            big = {"space": 1.0, "enter": 0.6, "back": 0.55}.get(name, 0.0)
            if big:
                pitch, edge = rng.uniform(0.98, 1.02), 0.5
            else:
                r, g = int(name[0]), int(name[1])
                pitch = (1 + _ROW_PITCH[min(r, 3)]) * rng.uniform(0.975, 1.025)
                edge = (1.0 if g != 1 else 0.0) * rng.uniform(0.6, 1.0)
            p = _press(board, sw, rng, pitch, edge, big)
            u = _release(board, sw, rng, pitch, big)
            peak = max(max(abs(v) for v in p), 1e-9)
            k = gain / peak
            self.press[name] = _pcm(p, k * (1.08 if big else 1.0))
            self.release[name] = _pcm(u, k * (1.08 if big else 1.0))


def _pcm(buf: list, k: float) -> array.array:
    return array.array("h", (max(-32767, min(32767, int(v * k * 32767))) for v in buf))


# ==================================================================== player
class KeyPlayer:
    """Plays the selected board + switch. Banks are built in the background."""

    def __init__(self, audio):
        self.audio = audio
        self.banks: dict[tuple, KeyBank] = {}
        self.current: tuple | None = None
        self._building: tuple | None = None
        self._lock = threading.Lock()
        self.rng = random.Random()

    def select(self, board_id: str, switch_id: str) -> None:
        board_id = board_id if board_id in BOARD_BY_ID else BOARDS[0].id
        switch_id = switch_id if switch_id in SWITCH_BY_ID else BOARD_BY_ID[board_id].stock
        self.current = (board_id, switch_id)
        self._kick()

    def _kick(self) -> None:
        with self._lock:
            want = self.current
            if want is None or want in self.banks or self._building is not None:
                return
            self._building = want
        threading.Thread(target=self._build, args=(want,), daemon=True).start()

    def _build(self, key: tuple) -> None:
        try:
            bank = KeyBank(BOARD_BY_ID[key[0]], SWITCH_BY_ID[key[1]])
            with self._lock:
                self.banks[key] = bank
                if len(self.banks) > 6:
                    for old in list(self.banks):
                        if old != self.current and len(self.banks) > 6:
                            del self.banks[old]
        finally:
            with self._lock:
                self._building = None
            self._kick()

    @property
    def ready(self) -> bool:
        return self.current in self.banks

    def wait(self, timeout: float = 3.0) -> bool:
        import time
        end = time.monotonic() + timeout
        while not self.ready and time.monotonic() < end:
            time.sleep(0.01)
        return self.ready

    def press(self, ch: str) -> None:
        bank = self.banks.get(self.current)
        if bank is None:
            self.audio.play_switch("red", space=(ch == " "))
            return
        v = variant_for(ch)
        g = self.rng.uniform(0.86, 1.0)
        self.audio.play_pcm(bank.press[v], g)
        hold = self.rng.uniform(0.07, 0.11) + (0.03 if v == "space" else 0.0)
        self.audio.play_pcm(bank.release[v], g * self.rng.uniform(0.9, 1.0), delay=hold)
