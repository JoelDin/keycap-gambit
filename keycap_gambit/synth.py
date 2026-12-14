"""Procedural audio: keyboard switch sounds, sound effects and music loops.

Everything is synthesised in pure Python (no assets, no dependencies).
Music takes a few seconds to render, so it is rendered in a child process
(``python -m keycap_gambit.synth <dir>``) and cached on disk.
"""

from __future__ import annotations

import array
import math
import os
import random
import sys

SR = 22050
SYNTH_VERSION = 3
_TAB = 2048
_MASK = _TAB - 1


def _table(fn):
    return [fn(2 * math.pi * i / _TAB) for i in range(_TAB)]


TABLES = {
    "sine": _table(math.sin),
    "tri": _table(lambda x: (2 / math.pi) * math.asin(math.sin(x))),
    "square": _table(lambda x: sum(math.sin(k * x) / k for k in (1, 3, 5, 7)) * 0.9),
    "saw": _table(lambda x: sum(math.sin(k * x) / k for k in range(1, 8)) * 0.55),
    "ep": _table(lambda x: math.sin(x) + 0.25 * math.sin(2 * x) + 0.08 * math.sin(3 * x)),
    "organ": _table(lambda x: 0.6 * math.sin(x) + 0.3 * math.sin(2 * x) + 0.2 * math.sin(4 * x)),
}


def midi(n: float) -> float:
    return 440.0 * 2 ** ((n - 69) / 12)


def to_pcm(buf, gain: float = 1.0) -> array.array:
    out = array.array("h")
    out.extend(max(-32767, min(32767, int(v * gain * 32767))) for v in buf)
    return out


def normalize(buf, peak: float = 0.9):
    m = max((abs(v) for v in buf), default=0.0)
    if m <= 1e-9:
        return buf
    g = peak / m
    return [v * g for v in buf]


# ================================================================ primitives
def _noise(n, rng):
    return [rng.uniform(-1, 1) for _ in range(n)]


def _lowpass(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / SR)
    y, out = 0.0, []
    for v in x:
        y = (1 - a) * v + a * y
        out.append(y)
    return out


def _highpass(x, cutoff):
    lp = _lowpass(x, cutoff)
    return [a - b for a, b in zip(x, lp)]


def _decay(x, ms):
    k = math.exp(-1.0 / max(1.0, ms * SR / 1000))
    e, out = 1.0, []
    for v in x:
        out.append(v * e)
        e *= k
    return out


def _mix_into(buf, src, offset, gain=1.0):
    need = offset + len(src)
    if need > len(buf):
        buf.extend([0.0] * (need - len(buf)))
    for i, v in enumerate(src):
        buf[offset + i] += v * gain


def click(rng, ms, hp, decay_ms, amp):
    n = int(SR * ms / 1000)
    return [v * amp for v in _decay(_highpass(_noise(n, rng), hp), decay_ms)]


def mute_noise(rng, ms, lp, decay_ms, amp):
    n = int(SR * ms / 1000)
    return [v * amp for v in _decay(_lowpass(_noise(n, rng), lp), decay_ms)]


def ping(freq, ms, decay_ms, amp, wave="sine"):
    n = int(SR * ms / 1000)
    tab = TABLES[wave]
    inc = freq * _TAB / SR
    k = math.exp(-1.0 / max(1.0, decay_ms * SR / 1000))
    out, ph, e = [], 0.0, amp
    for _ in range(n):
        out.append(tab[int(ph) & _MASK] * e)
        ph += inc
        e *= k
    return out


def thud(freq, ms, decay_ms, amp, drop=0.5):
    """Sine with a quick downward pitch sweep: the bottom-out 'thock'."""
    n = int(SR * ms / 1000)
    tab = TABLES["sine"]
    k = math.exp(-1.0 / max(1.0, decay_ms * SR / 1000))
    out, ph, e = [], 0.0, amp
    for i in range(n):
        f = freq * (1 + drop * math.exp(-i / (SR * 0.006)))
        ph += f * _TAB / SR
        out.append(tab[int(ph) & _MASK] * e)
        e *= k
    return out


# ============================================================ switch sounds
SWITCH_PROFILES = ["membrane", "red", "blue", "brown", "panda", "glass", "silent",
                   "chiclet", "thock", "typewriter"]
PROFILE_GAIN = {"membrane": 0.55, "red": 0.8, "blue": 0.9, "brown": 0.8, "panda": 0.9,
                "glass": 0.7, "silent": 0.45, "chiclet": 0.6, "thock": 0.95, "typewriter": 1.0}


def switch_sound(profile: str, rng: random.Random, space: bool = False) -> list:
    p = rng.uniform(0.93, 1.07) * (0.72 if space else 1.0)
    b: list = []
    ms = lambda v: int(SR * v / 1000)  # noqa: E731
    if profile == "membrane":
        _mix_into(b, mute_noise(rng, 30, 1800, 6, 0.5), 0)
        _mix_into(b, thud(140 * p, 45, 14, 0.45, 0.3), 0)
    elif profile == "red":
        _mix_into(b, click(rng, 12, 2200, 2.0, 0.4), 0)
        _mix_into(b, thud(230 * p, 60, 16, 0.7), ms(1))
        _mix_into(b, ping(1150 * p, 30, 6, 0.12), ms(1))
        _mix_into(b, click(rng, 8, 2500, 1.5, 0.15), ms(65))
    elif profile == "blue":
        _mix_into(b, click(rng, 8, 3500, 1.2, 0.85), 0)
        _mix_into(b, ping(4300 * p, 20, 3.5, 0.35), 0)
        _mix_into(b, thud(270 * p, 45, 12, 0.5), ms(16))
        _mix_into(b, click(rng, 8, 1600, 1.6, 0.4), ms(16))
        _mix_into(b, click(rng, 8, 3500, 1.2, 0.5), ms(72))
        _mix_into(b, ping(3800 * p, 15, 3, 0.2), ms(72))
    elif profile == "brown":
        _mix_into(b, click(rng, 10, 2000, 1.8, 0.45), 0)
        _mix_into(b, ping(900 * p, 25, 5, 0.2), 0)
        _mix_into(b, thud(240 * p, 50, 15, 0.55), ms(9))
        _mix_into(b, click(rng, 8, 2500, 1.4, 0.15), ms(68))
    elif profile == "panda":
        _mix_into(b, click(rng, 12, 1300, 2.5, 0.5), 0)
        _mix_into(b, ping(720 * p, 30, 8, 0.22), 0)
        _mix_into(b, thud(170 * p, 80, 24, 0.85, 0.6), ms(6))
        _mix_into(b, mute_noise(rng, 20, 900, 5, 0.25), ms(6))
    elif profile == "glass":
        _mix_into(b, click(rng, 6, 4500, 0.9, 0.4), 0)
        _mix_into(b, ping(2650 * p, 160, 55, 0.35), 0)
        _mix_into(b, ping(4150 * p, 120, 38, 0.2), 0)
        _mix_into(b, ping(6350 * p, 70, 20, 0.12), 0)
        _mix_into(b, thud(300 * p, 30, 8, 0.25), ms(3))
    elif profile == "silent":
        _mix_into(b, mute_noise(rng, 25, 900, 5, 0.4), 0)
        _mix_into(b, thud(120 * p, 45, 14, 0.45, 0.2), 0)
    elif profile == "chiclet":
        _mix_into(b, click(rng, 6, 2600, 1.0, 0.5), 0)
        _mix_into(b, thud(330 * p, 25, 6, 0.35), 0)
        _mix_into(b, mute_noise(rng, 12, 2500, 3, 0.25), 0)
    elif profile == "thock":
        _mix_into(b, mute_noise(rng, 18, 1200, 4, 0.4), 0)
        _mix_into(b, thud(150 * p, 90, 28, 0.95, 0.8), 0)
        _mix_into(b, ping(480 * p, 30, 8, 0.12), 0)
    elif profile == "typewriter":
        _mix_into(b, click(rng, 25, 1500, 5, 1.0), 0)
        _mix_into(b, ping(1250 * p, 120, 35, 0.3), 0)
        _mix_into(b, ping(2730 * p, 90, 25, 0.22), 0)
        _mix_into(b, thud(110 * p, 60, 22, 0.5), 0)
        _mix_into(b, click(rng, 12, 2200, 2.5, 0.55), ms(38))
    if space:
        _mix_into(b, click(rng, 10, 1800, 2, 0.25), ms(5))
        _mix_into(b, thud(95, 50, 18, 0.35), 0)
    return normalize(b, PROFILE_GAIN.get(profile, 0.8))


# ============================================================= sound effects
def _tone_seq(notes, wave="square", amp=0.3, gap=0.0):
    """notes: list of (freq, ms, decay_ms)."""
    b: list = []
    pos = 0
    for f, ms_, dec in notes:
        _mix_into(b, ping(f, ms_, dec, amp, wave), pos)
        pos += int(SR * (ms_ * (1 - gap)) / 1000)
    return b


def _sweep(f0, f1, ms, amp, wave="square", decay_ms=None):
    n = int(SR * ms / 1000)
    tab = TABLES[wave]
    out, ph = [], 0.0
    k = math.exp(-1.0 / max(1.0, (decay_ms or ms) * SR / 1000))
    e = amp
    for i in range(n):
        f = f0 + (f1 - f0) * i / n
        ph += f * _TAB / SR
        out.append(tab[int(ph) & _MASK] * e)
        e *= k
    return out


def build_sfx(rng: random.Random) -> dict:
    s: dict = {}
    s["error"] = [_lowpass(_sweep(150, 95, 90, 0.5, "square", 60), 1500)]
    s["select"] = [ping(1600, 18, 5, 0.35, "tri")]
    s["confirm"] = [_tone_seq([(midi(76), 60, 40), (midi(83), 140, 60)], "tri", 0.4)]
    s["back"] = [_tone_seq([(midi(79), 50, 30), (midi(72), 100, 50)], "tri", 0.35)]
    s["coin"] = [_tone_seq([(midi(83), 70, 60), (midi(88), 260, 90)], "square", 0.22)]
    s["chips"] = [_sweep(500, 900, 50, 0.35, "tri")]
    s["mult"] = [_sweep(330, 220, 70, 0.3, "square")]
    s["xmult"] = [_sweep(400, 1400, 160, 0.3, "saw", 120)]
    s["money"] = [_tone_seq([(midi(91), 50, 40), (midi(96), 120, 60)], "square", 0.16)]
    for i in range(12):
        s[f"tick{i}"] = [ping(midi(72 + i * 2), 40, 14, 0.3, "tri")]
    s["win"] = [_tone_seq([(midi(n), d, d * 0.8) for n, d in
                           [(72, 110), (76, 110), (79, 110), (84, 420)]], "square", 0.22)]
    s["lose"] = [_tone_seq([(midi(n), d, d * 0.9) for n, d in
                            [(67, 220), (63, 220), (60, 220), (55, 700)]], "tri", 0.4)]
    s["fanfare"] = [_tone_seq([(midi(n), d, d) for n, d in
                               [(72, 120), (72, 120), (72, 120), (77, 360), (81, 200),
                                (84, 700)]], "square", 0.2)]
    shatter: list = []
    _mix_into(shatter, click(rng, 220, 3000, 45, 0.7), 0)
    for _ in range(9):
        _mix_into(shatter, ping(rng.uniform(3500, 8000), 200, rng.uniform(20, 70), 0.18),
                  int(SR * rng.uniform(0, 0.09)))
    s["shatter"] = [normalize(shatter, 0.8)]
    bell: list = []
    _mix_into(bell, ping(2093, 900, 300, 0.5), 0)
    _mix_into(bell, ping(5230, 600, 140, 0.25), 0)
    _mix_into(bell, ping(3100, 400, 80, 0.12), 0)
    s["bell"] = [bell]
    gong: list = []
    for ratio, amp, dec in [(1, 0.6, 900), (1.48, 0.3, 600), (2.2, 0.2, 400), (2.9, 0.12, 250)]:
        _mix_into(gong, ping(62 * ratio, 1800, dec, amp), 0)
    _mix_into(gong, mute_noise(rng, 120, 900, 40, 0.3), 0)
    s["boss"] = [normalize(gong, 0.85)]
    total: list = []
    _mix_into(total, _sweep(200, 1600, 260, 0.25, "saw", 400), 0)
    for n in (72, 76, 79, 84):
        _mix_into(total, ping(midi(n), 500, 180, 0.15, "square"), int(SR * 0.2))
    s["score"] = [normalize(total, 0.8)]
    s["buy"] = [_tone_seq([(midi(79), 60, 50), (midi(84), 60, 50), (midi(91), 200, 80)],
                          "square", 0.2)]
    s["install"] = [normalize(thud(180, 120, 30, 0.8) + [0.0] * 50, 0.7)]
    s["discard"] = [_lowpass(click(rng, 160, 400, 50, 0.6), 3000)]
    peaks = {"select": 0.35, "error": 0.45, "boss": 0.85, "score": 0.75, "shatter": 0.75,
             "bell": 0.7}
    for name, variants in s.items():
        peak = peaks.get(name, 0.4 if name.startswith("tick") else 0.6)
        s[name] = [normalize(v, peak) for v in variants]
    return s


def build_bank(seed: int = 7) -> dict:
    """All short sounds: {name: [variant, ...]} as float lists."""
    rng = random.Random(seed)
    bank = build_sfx(rng)
    for prof in SWITCH_PROFILES:
        bank["sw_" + prof] = [switch_sound(prof, rng) for _ in range(4)]
        bank["sp_" + prof] = [switch_sound(prof, rng, space=True) for _ in range(2)]
    return bank


# ===================================================================== music
class Track:
    def __init__(self, bpm: float, bars: int, seed: int):
        self.bpm = bpm
        self.step = 60 / bpm / 4  # sixteenth note in seconds
        self.length = int(SR * self.step * 16 * bars)
        self.buf = [0.0] * self.length
        self.rng = random.Random(seed)
        self.drums = _drum_kit(random.Random(seed + 1))

    def pos(self, bar: int, step: float) -> int:
        return int(SR * self.step * (bar * 16 + step))

    def note(self, start: int, dur_steps: float, freq: float, amp: float, wave: str = "sine",
             attack: float = 0.005, decay: float | None = None, release: float = 0.04,
             vibrato: float = 0.0, swing_hold: bool = False):
        buf, L = self.buf, self.length
        tab = TABLES[wave]
        n_main = int(SR * self.step * dur_steps)
        n_rel = int(SR * release)
        n_att = max(1, int(SR * attack))
        k = math.exp(-1.0 / (decay * SR)) if decay else 1.0
        inc = freq * _TAB / SR
        ph = 0.0
        e = 1.0
        vib_inc = 5.5 * _TAB / SR
        vph = 0.0
        sine = TABLES["sine"]
        for i in range(n_main + n_rel):
            if i < n_att:
                env = i / n_att
            else:
                env = e
                e *= k
            if i >= n_main:
                env *= 1 - (i - n_main) / n_rel
            if vibrato:
                ph += inc * (1 + vibrato * sine[int(vph) & _MASK])
                vph += vib_inc
            else:
                ph += inc
            j = start + i
            if j >= L:
                j -= L
            buf[j] += tab[int(ph) & _MASK] * env * amp

    def chord(self, start, dur, notes, amp, **kw):
        for n in notes:
            self.note(start, dur, midi(n), amp, **kw)

    def hit(self, start: int, name: str, amp: float):
        buf, L = self.buf, self.length
        for i, v in enumerate(self.drums[name]):
            j = start + i
            if j >= L:
                j -= L
            buf[j] += v * amp

    def pcm(self) -> array.array:
        return to_pcm(normalize(self.buf, 0.85))


def _drum_kit(rng):
    kick: list = []
    _mix_into(kick, thud(52, 260, 110, 1.0, 1.8), 0)
    _mix_into(kick, click(rng, 8, 1500, 1.5, 0.3), 0)
    snare: list = []
    _mix_into(snare, click(rng, 180, 1200, 45, 0.6), 0)
    _mix_into(snare, ping(190, 90, 25, 0.4), 0)
    hat = click(rng, 40, 7000, 7, 0.35)
    ohat = click(rng, 160, 6000, 45, 0.3)
    rim: list = []
    _mix_into(rim, click(rng, 25, 2500, 4, 0.5), 0)
    _mix_into(rim, ping(820, 40, 10, 0.3), 0)
    return {"kick": kick, "snare": snare, "hat": hat, "ohat": ohat, "rim": rim}


# chord helper: root midi + intervals
def _ch(root, kind):
    iv = {"m7": (0, 3, 7, 10), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m9": (0, 3, 7, 10, 14),
          "maj": (0, 4, 7), "min": (0, 3, 7), "6": (0, 4, 7, 9), "sus": (0, 5, 7)}[kind]
    return [root + i for i in iv]


def track_menu() -> Track:
    """Smoky casino lounge: Am7 Dm7 G7 Cmaj7 Fmaj7 Dm7 E7 Am7."""
    tr = Track(96, 8, 11)
    prog = [(57, "m7"), (50, "m7"), (55, "7"), (48, "maj7"), (53, "maj7"), (50, "m7"),
            (52, "7"), (57, "m7")]
    scale = [69, 72, 74, 76, 79, 81, 84]
    for bar, (root, kind) in enumerate(prog):
        notes = _ch(root + 12, kind)
        for st in (0, 6, 10):
            tr.chord(tr.pos(bar, st), 3 if st else 4, notes, 0.07, wave="ep", decay=0.35, release=0.08)
        bass = [root - 12, root - 12 + 7, root - 12 + 12, root - 12 + 7]
        for b, st in enumerate((0, 4, 8, 12)):
            tr.note(tr.pos(bar, st), 3.5, midi(bass[b]), 0.28, "tri", decay=0.5)
        for st in range(0, 16, 2):
            tr.hit(tr.pos(bar, st + (0.35 if st % 4 == 2 else 0)), "hat", 0.25)
        tr.hit(tr.pos(bar, 0), "kick", 0.55)
        tr.hit(tr.pos(bar, 8), "kick", 0.4)
        tr.hit(tr.pos(bar, 4), "rim", 0.35)
        tr.hit(tr.pos(bar, 12), "rim", 0.35)
        rng = tr.rng
        if bar % 2 == 0 or rng.random() < 0.6:
            st = rng.choice([2, 3, 6])
            for _ in range(rng.randint(2, 4)):
                n = rng.choice(scale)
                d = rng.choice([2, 3, 4])
                tr.note(tr.pos(bar, st), d, midi(n), 0.08, "square", decay=0.25, vibrato=0.004)
                st += d
                if st >= 15:
                    break
    return tr


def track_shop() -> Track:
    """Bouncy jazzy shop tune: Fmaj7 Dm7 Gm7 C7 (x2) with walking bass."""
    tr = Track(118, 8, 23)
    prog = [(53, "maj7"), (50, "m7"), (55, "m7"), (48, "7")] * 2
    scale = [72, 74, 76, 77, 79, 81, 84, 86]
    for bar, (root, kind) in enumerate(prog):
        notes = _ch(root + 12, kind)
        tr.chord(tr.pos(bar, 2.5), 1.5, notes, 0.06, wave="ep", decay=0.2)
        tr.chord(tr.pos(bar, 10.5), 1.5, notes, 0.06, wave="ep", decay=0.2)
        nxt = prog[(bar + 1) % len(prog)][0]
        walk = [root - 12, root - 12 + 4, root - 12 + 7, nxt - 12 - 1]
        for b, st in enumerate((0, 4, 8, 12)):
            tr.note(tr.pos(bar, st), 3.6, midi(walk[b]), 0.3, "tri", decay=0.4)
        for st in (0, 4, 8, 12):
            tr.hit(tr.pos(bar, st), "hat", 0.22)
            tr.hit(tr.pos(bar, st + 2.7), "hat", 0.16)
        tr.hit(tr.pos(bar, 0), "kick", 0.45)
        tr.hit(tr.pos(bar, 4), "snare", 0.18)
        tr.hit(tr.pos(bar, 12), "snare", 0.18)
        rng = tr.rng
        st = 0
        while st < 16:
            if rng.random() < 0.55:
                n = rng.choice(scale)
                d = rng.choice([2, 2, 3, 4])
                tr.note(tr.pos(bar, st + (0.3 if st % 2 else 0)), d, midi(n), 0.11, "sine",
                        decay=0.3, vibrato=0.006)
                st += d
            else:
                st += 2
    return tr


def track_loading() -> Track:
    """Driving arpeggio for loading screens: Em C G D."""
    tr = Track(128, 4, 37)
    prog = [(52, "min"), (48, "maj"), (55, "maj"), (50, "maj")]
    for bar, (root, kind) in enumerate(prog):
        notes = _ch(root + 12, kind)
        arp = notes + [notes[1] + 12, notes[0] + 12] + notes[::-1][:3]
        for st in range(16):
            tr.note(tr.pos(bar, st), 0.9, midi(arp[st % len(arp)]), 0.09, "saw", decay=0.12)
        for st in range(0, 16, 2):
            tr.note(tr.pos(bar, st), 1.6, midi(root - 12), 0.28, "square", decay=0.15)
        tr.chord(tr.pos(bar, 0), 16, [n - 12 for n in notes], 0.04, wave="organ",
                 attack=0.3, release=0.2)
        for st in (0, 4, 8, 12):
            tr.hit(tr.pos(bar, st), "kick", 0.55)
            tr.hit(tr.pos(bar, st + 2), "ohat", 0.2)
        tr.hit(tr.pos(bar, 4), "snare", 0.25)
        tr.hit(tr.pos(bar, 12), "snare", 0.25)
    return tr


def track_game() -> Track:
    """Soft lofi bed for typing: Dm9 G7 Cmaj7 A7."""
    tr = Track(80, 8, 51)
    prog = [(50, "m9"), (55, "7"), (48, "maj7"), (57, "7")] * 2
    for bar, (root, kind) in enumerate(prog):
        notes = _ch(root + 12, kind)
        tr.chord(tr.pos(bar, 0), 15, notes, 0.035, wave="tri", attack=0.25, release=0.3)
        tr.chord(tr.pos(bar, 7), 2, notes[1:], 0.04, wave="ep", decay=0.4)
        tr.note(tr.pos(bar, 0), 6, midi(root - 12), 0.22, "sine", decay=0.9)
        tr.note(tr.pos(bar, 10), 4, midi(root - 12 + 7), 0.16, "sine", decay=0.9)
        tr.hit(tr.pos(bar, 0), "kick", 0.4)
        tr.hit(tr.pos(bar, 10), "kick", 0.3)
        tr.hit(tr.pos(bar, 8), "rim", 0.22)
        for st in range(0, 16, 4):
            tr.hit(tr.pos(bar, st + 2.4), "hat", 0.12)
    return tr


def track_boss() -> Track:
    """Tense boss music: Cm Ab Fm G with pulsing bass."""
    tr = Track(104, 4, 67)
    prog = [(48, "min"), (44, "maj"), (41, "min"), (43, "maj")]
    for bar, (root, kind) in enumerate(prog):
        notes = _ch(root + 12, kind)
        for st in range(0, 16, 2):
            tr.note(tr.pos(bar, st), 1.4, midi(root - 12), 0.3, "saw", decay=0.12)
        tr.chord(tr.pos(bar, 0), 16, notes, 0.04, wave="organ", attack=0.2, release=0.2,
                 vibrato=0.01)
        lead = [notes[2] + 12, notes[1] + 12, notes[0] + 12, notes[1] + 12]
        for i, st in enumerate((0, 3, 6, 12)):
            tr.note(tr.pos(bar, st), 2.5, midi(lead[i]), 0.07, "square", decay=0.3, vibrato=0.008)
        tr.hit(tr.pos(bar, 0), "kick", 0.6)
        tr.hit(tr.pos(bar, 6), "kick", 0.45)
        tr.hit(tr.pos(bar, 8), "kick", 0.6)
        tr.hit(tr.pos(bar, 4), "snare", 0.3)
        tr.hit(tr.pos(bar, 12), "snare", 0.3)
        for st in range(0, 16, 2):
            tr.hit(tr.pos(bar, st + 1), "hat", 0.15)
    return tr


TRACKS = {
    "loading": track_loading,
    "menu": track_menu,
    "shop": track_shop,
    "game": track_game,
    "boss": track_boss,
}


def cache_dir() -> str:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "keycap-gambit", f"music-v{SYNTH_VERSION}")


def render_all(directory: str) -> None:
    os.makedirs(directory, exist_ok=True)
    for name, fn in TRACKS.items():
        path = os.path.join(directory, name + ".raw")
        if os.path.exists(path):
            continue
        data = fn().pcm()
        tmp = path + f".tmp{os.getpid()}"
        with open(tmp, "wb") as f:
            f.write(data.tobytes())
        os.replace(tmp, path)


def write_wav(path: str, pcm: array.array) -> None:
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    render_all(sys.argv[1] if len(sys.argv) > 1 else cache_dir())
