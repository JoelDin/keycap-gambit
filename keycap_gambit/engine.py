"""Game rules: typing sessions, scoring, runs and the shop. No curses in here."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import content as C
from . import words as W
from .i18n import t

TEXT_KINDS = {"tourist", "polyglot", "academy", "accountant", "lefty", "coder", "grammar"}


# ============================================================== typing session
@dataclass
class HandResult:
    wpm: float
    accuracy: float
    elapsed: float
    correct_words: list
    total_words: int
    max_streak: int
    perfect_words: int
    correct_keys: int
    wrong_keys: int
    all_correct: bool
    ended_by: str


class TypingSession:
    """Monkeytype-style word-by-word typing state."""

    def __init__(self, words, *, no_backspace=False, sudden_death=False, time_limit=None):
        self.words = list(words)
        n = len(self.words)
        self.typed = [""] * n
        self.committed: list = [None] * n
        self.word_errors = [0] * n
        self.idx = 0
        self.correct_keys = 0
        self.wrong_keys = 0
        self.forgiven = 0
        self.start: float | None = None
        self.end: float | None = None
        self.ended_by: str | None = None
        self.no_backspace = no_backspace
        # sudden death: how many mistakes end the hand (0 = off; True counts as 1)
        self.sudden_death = int(sudden_death)
        self.slips = 0
        self.time_limit = time_limit

    # ------------------------------------------------------------------ state
    @property
    def started(self) -> bool:
        return self.start is not None

    @property
    def finished(self) -> bool:
        return self.ended_by is not None

    def elapsed(self, now: float) -> float:
        if self.start is None:
            return 0.0
        return max(0.0, (self.end if self.end is not None else now) - self.start)

    def time_left(self, now: float) -> float | None:
        if self.time_limit is None:
            return None
        return max(0.0, self.time_limit - self.elapsed(now))

    def _finish(self, now: float, why: str) -> None:
        if self.ended_by is None:
            self.end = now
            self.ended_by = why

    def abort(self, now: float, why: str = "manual") -> None:
        if self.start is None:
            self.start = now
        self._finish(now, why)

    def tick(self, now: float) -> bool:
        """Check the time limit. Returns True if the session just ended."""
        if self.finished or self.time_limit is None or self.start is None:
            return False
        if now - self.start >= self.time_limit:
            self._finish(self.start + self.time_limit, "timeout")
            return True
        return False

    # ------------------------------------------------------------------ input
    def type_char(self, ch: str, now: float) -> str:
        if self.finished:
            return "ignored"
        if ch == " ":
            return self._space(now)
        if self.start is None:
            self.start = now
        i = self.idx
        word = self.words[i]
        typed = self.typed[i]
        pos = len(typed)
        if pos >= len(word) + 8:
            return "ignored"
        self.typed[i] = typed + ch
        if pos < len(word) and word[pos] == ch:
            self.correct_keys += 1
            res = "correct"
        else:
            self.wrong_keys += 1
            self.word_errors[i] += 1
            res = "wrong"
        if res == "wrong" and self._slip():
            self._finish(now, "sudden")
            return res
        if i == len(self.words) - 1 and self.typed[i] == word:
            self.committed[i] = True
            self._finish(now, "complete")
        return res

    def _space(self, now: float) -> str:
        i = self.idx
        if self.start is None or not self.typed[i]:
            return "ignored"
        ok = self.typed[i] == self.words[i]
        self.committed[i] = ok
        if ok:
            self.correct_keys += 1
        else:
            self.wrong_keys += 1
            self.word_errors[i] += 1
            if self._slip():
                self._finish(now, "sudden")
                return "space_bad"
        if i == len(self.words) - 1:
            self._finish(now, "complete")
        else:
            self.idx += 1
        return "space_ok" if ok else "space_bad"

    def _slip(self) -> bool:
        """Count a mistake under sudden death. True when it ends the hand."""
        if not self.sudden_death:
            return False
        self.slips += 1
        return self.slips >= self.sudden_death

    def slips_left(self) -> int:
        return max(0, self.sudden_death - self.slips)

    def backspace(self, whole_word: bool = False) -> bool:
        if self.no_backspace or self.finished:
            return False
        i = self.idx
        if self.typed[i]:
            self.typed[i] = "" if whole_word else self.typed[i][:-1]
            return True
        if i > 0 and self.committed[i - 1] is False:
            self.idx -= 1
            self.committed[self.idx] = None
            if whole_word:
                self.typed[self.idx] = ""
            return True
        return False

    def forgive(self) -> None:
        if self.wrong_keys - self.forgiven > 0:
            self.forgiven += 1

    # ------------------------------------------------------------ save / load
    _STATE = ("words", "typed", "committed", "word_errors", "idx", "correct_keys", "wrong_keys",
              "forgiven", "no_backspace", "sudden_death", "time_limit", "slips")

    def to_dict(self, now: float) -> dict:
        """The hand as it stands, with the time spent so far (the clock is not saved)."""
        d = {f: getattr(self, f) for f in self._STATE}
        d["elapsed"] = self.elapsed(now) if self.started else None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "TypingSession":
        s = cls(d["words"], no_backspace=d.get("no_backspace", False),
                sudden_death=d.get("sudden_death", False), time_limit=d.get("time_limit"))
        n = len(s.words)
        for f in ("typed", "committed", "word_errors"):
            v = d.get(f)
            if isinstance(v, list) and len(v) == n:
                setattr(s, f, list(v))
        for f in ("idx", "correct_keys", "wrong_keys", "forgiven", "slips"):
            setattr(s, f, int(d.get(f, 0)))
        s.idx = max(0, min(s.idx, n - 1))
        return s

    # ----------------------------------------------------------------- result
    def accuracy(self) -> float:
        wrong = max(0, self.wrong_keys - self.forgiven)
        total = self.correct_keys + wrong
        return self.correct_keys / total if total else 0.0

    def live_wpm(self, now: float) -> float:
        el = self.elapsed(now)
        if el < 1.0:
            return 0.0
        chars = sum(len(w) + 1 for w, c in zip(self.words, self.committed) if c)
        return chars / 5 / (el / 60)

    def result(self, now: float) -> HandResult:
        el = max(1.0, self.elapsed(now))
        correct = [w for w, c in zip(self.words, self.committed) if c]
        chars = sum(len(w) + 1 for w in correct)
        if correct and self.committed[-1]:
            chars -= 1
        streak = best = 0
        for c in self.committed:
            if c:
                streak += 1
                best = max(best, streak)
            else:
                streak = 0
        perfect = sum(1 for c, e in zip(self.committed, self.word_errors) if c and e == 0)
        return HandResult(
            wpm=round(chars / 5 / (el / 60), 1),
            accuracy=self.accuracy(),
            elapsed=el,
            correct_words=correct,
            total_words=len(self.words),
            max_streak=best,
            perfect_words=perfect,
            correct_keys=self.correct_keys,
            wrong_keys=max(0, self.wrong_keys - self.forgiven),
            all_correct=all(c is True for c in self.committed),
            ended_by=self.ended_by or "manual",
        )


# ==================================================================== scoring
@dataclass
class Step:
    label: str
    kind: str  # base | chips | mult | xmult | money | info | acc
    value: float
    chips: int
    mult: float


@dataclass
class Breakdown:
    hand: str
    level: int
    steps: list
    chips: int
    mult: float
    acc_factor: float
    total: int
    money: int = 0
    messages: list = field(default_factory=list)


def fmt_mult(m: float) -> str:
    if m >= 1000:
        return f"{m:,.0f}"
    return f"{m:.1f}".rstrip("0").rstrip(".") if m != int(m) else str(int(m))


def speed_mult(wpm: float) -> float:
    """Typing speed multiplies the score: 40 wpm = x1, 70 wpm = x1.5, 100 wpm = x2.
    Going faster pays off a bit more than a few mistakes cost (see acc_penalty)."""
    return round(max(0.7, 1 / 3 + wpm / 60), 2)


ACC_FREE = 0.97   # mistakes up to 3% cost nothing
ACC_SLOPE = 2.0   # then every 1% of accuracy below that costs 2% of the score
ACC_FLOOR = 0.25  # a messy hand still keeps a quarter of its score


def acc_penalty(accuracy: float) -> float:
    """Share of the score lost to mistakes (before items that halve it)."""
    return min(1 - ACC_FLOOR, ACC_SLOPE * max(0.0, ACC_FREE - accuracy))


def gadget_desc(g: dict | str) -> str:
    """Description of a gadget id (shop) or an owned gadget dict (with its counter)."""
    if isinstance(g, str):
        return t("gd." + g, n=5 if g == "energy" else 0)
    n = g.get("n", 0)
    return t("gd." + g["id"], n=2 * n if g["id"] == "plant" else n)


# ======================================================================== run
class Run:
    def __init__(self, keyboard_id: str, typing_lang: str, seed: int | None = None):
        self.rng = random.Random(seed)
        self.kb = C.KEYBOARD_BY_ID[keyboard_id]
        self.typing_lang = typing_lang
        self.money = 10 if self.kb.id == "laptop" else 4
        self.ante = 1
        self.blind_idx = 0
        self.round = 1
        self.gadgets: list[dict] = []
        self.switches: dict[str, str] = dict(self.kb.start_switches)
        self.hand_levels = {h: 1 for h in C.HAND_TYPES}
        self.bosses: dict[int, dict] = {}
        self.used_bosses: set[str] = set()
        self.last_wpm: float | None = None
        self.stats = {"hands": 0, "words": 0, "best_hand": 0, "best_wpm": 0.0,
                      "acc_sum": 0.0, "max_ante": 1}
        self.score = 0
        self.hands_left = 0
        self.discards_left = 0
        self.endless = False
        self.won = False
        self.target_scale = 1.0
        self.recorded = False   # the run already counted in the stats (a win)
        self.in_blind = False   # a blind has started and not been cashed out yet
        self._reset_hand_tracking()

    # ---------------------------------------------------------- save / load
    _FIELDS = ("typing_lang", "money", "ante", "blind_idx", "round", "gadgets", "switches",
               "hand_levels", "used_bosses", "last_wpm", "stats", "score", "hands_left",
               "discards_left", "endless", "won", "target_scale", "recorded", "in_blind")

    def to_dict(self) -> dict:
        d = {f: getattr(self, f) for f in self._FIELDS}
        d["used_bosses"] = sorted(self.used_bosses)
        d["keyboard"] = self.kb.id
        d["bosses"] = {str(k): v for k, v in self.bosses.items()}
        version, state, gauss = self.rng.getstate()
        d["rng"] = [version, list(state), gauss]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Run":
        run = cls(d["keyboard"], d["typing_lang"])
        for f in cls._FIELDS:
            if f in d:
                setattr(run, f, d[f])
        run.used_bosses = set(d.get("used_bosses", []))
        run.bosses = {int(k): v for k, v in d.get("bosses", {}).items()}
        if d.get("rng"):
            version, state, gauss = d["rng"]
            run.rng.setstate((version, tuple(state), gauss))
        return run

    # ------------------------------------------------------------ blind info
    @property
    def blind_kind(self) -> str:
        return ("small", "big", "boss")[self.blind_idx]

    def target(self, idx: int | None = None) -> int:
        kind = ("small", "big", "boss")[self.blind_idx if idx is None else idx]
        return max(1, int(C.target_for(self.ante, kind) * self.target_scale))

    def reward(self, idx: int | None = None) -> int:
        kind = ("small", "big", "boss")[self.blind_idx if idx is None else idx]
        return C.BLIND_REWARD[kind]

    def boss_for(self, ante: int) -> dict:
        if ante not in self.bosses:
            final = ante % C.FINAL_ANTE == 0
            pool = [b for b in C.BOSSES if b.min_ante <= ante]
            fresh = [b for b in pool if b.id not in self.used_bosses] or pool
            if final:
                texts = [b.id for b in pool if b.category == "text"]
                others = [b.id for b in pool if b.category != "text" and b.final_ok]
                spec = {"id": "final", "effects": [self.rng.choice(texts), self.rng.choice(others)]}
            else:
                b = self.rng.choice(fresh)
                self.used_bosses.add(b.id)
                spec = {"id": b.id, "effects": [b.id]}
            self.bosses[ante] = spec
        return self.bosses[ante]

    def effects(self) -> list[str]:
        return self.boss_for(self.ante)["effects"] if self.blind_kind == "boss" else []

    def boss_name(self, spec: dict) -> str:
        return t("b." + spec["id"])

    def effect_desc(self, eid: str) -> str:
        if eid == "tourist":
            return t("bd.tourist", lang=t("langname." + W.other_language(self.typing_lang)))
        if eid == "clock":
            return t("bd.clock", s=self.clock_seconds())
        return t("bd." + eid)

    def boss_desc_lines(self, spec: dict) -> list[str]:
        if spec["id"] == "final":
            return [f"{t('b.' + e)}: {self.effect_desc(e)}" for e in spec["effects"]]
        return [self.effect_desc(spec["effects"][0])]

    def clock_seconds(self) -> int:
        return int(round(self.words_per_hand() * 2.4))

    # ---------------------------------------------------------------- gadgets
    def has(self, gid: str) -> bool:
        return any(g["id"] == gid for g in self.gadgets)

    def gadget(self, gid: str) -> dict | None:
        return next((g for g in self.gadgets if g["id"] == gid), None)

    def gadget_desc(self, g: dict | str) -> str:
        return gadget_desc(g)

    def add_gadget(self, gid: str) -> None:
        g = {"id": gid, "n": 0}
        if gid == "energy":
            g["n"] = 5
        self.gadgets.append(g)

    # ------------------------------------------------------------------ blind
    def words_per_hand(self) -> int:
        return 12 if self.kb.id == "sixty" else 15

    def start_blind(self) -> None:
        self.in_blind = True
        self.score = 0
        self.hands_left = 4 + (1 if self.has("postit") else 0) - (1 if self.kb.id == "sixty" else 0)
        self.discards_left = 3 + (1 if self.kb.id == "bluemech" else 0) + (2 if self.has("bin") else 0)

    def make_session(self) -> tuple[TypingSession, dict]:
        effects = self.effects()
        kind = next((e for e in effects if e in TEXT_KINDS), "normal")
        n = self.words_per_hand()
        words = W.generate(kind, self.typing_lang, n, self.ante, self.rng)
        if "shouter" in effects:
            words = [w.upper() for w in words]
        if self.has("cat"):
            for _ in range(2):
                pos = self.rng.randrange(1, len(words))
                words[pos] = self.rng.choice(W.NONSENSE)
        display = {"mirror": "mirror" in effects, "fog": "fog" in effects,
                   "ghost": "ghost" in effects}
        session = TypingSession(
            words,
            no_backspace="nobackspace" in effects or self.kb.id == "typewriter",
            sudden_death=C.PERFECTIONIST_SLIPS if "perfectionist" in effects else 0,
            time_limit=self.clock_seconds() if "clock" in effects else None,
        )
        self._reset_hand_tracking()
        return session, display

    def hand_tracking(self) -> dict:
        return {"counts": dict(self.hand_switch_counts), "brown": self.hand_brown_money,
                "broken": list(self.hand_broken)}

    def restore_hand_tracking(self, d: dict) -> None:
        self.hand_switch_counts = dict(d.get("counts", {}))
        self.hand_brown_money = int(d.get("brown", 0))
        self.hand_broken = list(d.get("broken", []))

    def _reset_hand_tracking(self) -> None:
        self.hand_switch_counts: dict[str, int] = {}
        self.hand_brown_money = 0
        self.hand_broken: list[str] = []

    def switches_active(self) -> bool:
        return "thief" not in self.effects()

    def press_key(self, ch: str) -> dict:
        """Called for every correctly typed character. Returns sound + events."""
        k = W.strip_accents(ch)
        sid = self.switches.get(k)
        sound = C.SWITCH_BY_ID[sid].sound if sid else self.kb.sound
        ev = {"sound": sound, "switch": sid, "key": k}
        if sid is None or not self.switches_active():
            return ev
        self.hand_switch_counts[sid] = self.hand_switch_counts.get(sid, 0) + 1
        if sid == "brown" and self.hand_brown_money < 3 and self.rng.random() < 0.25:
            self.hand_brown_money += 1
            self.money += 1
            ev["money"] = 1
        elif sid == "glass" and self.rng.random() < 0.08:
            del self.switches[k]
            self.hand_broken.append(k)
            ev["broke"] = k
        elif sid == "silent":
            ev["forgive"] = True
        return ev

    def sound_for(self, ch: str) -> str:
        sid = self.switches.get(W.strip_accents(ch))
        return C.SWITCH_BY_ID[sid].sound if sid else self.kb.sound

    # ---------------------------------------------------------------- scoring
    def fast_threshold(self) -> int:
        return 50 if self.kb.id == "split" else 60

    def classify(self, r: HandResult) -> str:
        fast = self.fast_threshold()
        perfect = r.wrong_keys == 0 and r.all_correct
        if perfect and r.wpm >= fast:
            return "divine"
        if perfect:
            return "flawless"
        if r.wpm >= fast and r.accuracy >= 0.92:
            return "sprinter"
        if r.max_streak >= 10:
            return "streak"
        if r.accuracy < 0.80:
            return "stumble"
        return "paragraph"

    def score_hand(self, r: HandResult, forgiven: int = 0) -> Breakdown:
        hand = self.classify(r)
        level = self.hand_levels[hand]
        chips, mult = C.hand_values(hand, level)
        steps: list[Step] = []
        messages: list[str] = []
        money = 0

        def add(label, kind, value):
            nonlocal chips, mult
            if kind == "chips":
                chips += int(value)
            elif kind == "mult":
                mult += value
            elif kind == "xmult":
                mult *= value
            steps.append(Step(label, kind, value, chips, mult))

        steps.append(Step(f"{t('hand.' + hand)} {t('play.lvl', n=level)}", "base", 0, chips, mult))
        word_chips = 0
        for w in r.correct_words:
            c = len(w)
            if self.has("dictionary") and len(w) >= 7:
                c *= 2
            word_chips += c
        add(t("play.words", n=len(r.correct_words)), "chips", word_chips)

        counts = self.hand_switch_counts
        if counts.get("red"):
            add(f"{t('sw.red')} ×{counts['red']}", "chips", 3 * counts["red"])
        if counts.get("blue"):
            add(f"{t('sw.blue')} ×{counts['blue']}", "mult", 0.3 * counts["blue"])
        if counts.get("panda"):
            add(f"{t('sw.panda')} ×{counts['panda']}", "xmult", round(1.03 ** counts["panda"], 2))
        if counts.get("glass"):
            add(f"{t('sw.glass')} ×{counts['glass']}", "xmult", round(1.1 ** counts["glass"], 2))
        if self.hand_brown_money:
            steps.append(Step(f"{t('sw.brown')}", "money", self.hand_brown_money, chips, mult))
        if forgiven:
            steps.append(Step(t("play.forgiven", n=forgiven), "info", 0, chips, mult))

        if self.kb.id == "sixty":
            add(t("kb.sixty"), "mult", 3)
        if self.kb.id == "typewriter":
            add(t("kb.typewriter"), "xmult", 2)

        boss = self.blind_kind == "boss"
        for g in list(self.gadgets):
            gid = g["id"]
            name = t("g." + gid)
            if gid == "coffee":
                add(name, "mult", 6)
            elif gid == "wristrest":
                add(name, "chips", 60)
            elif gid == "rgb":
                add(name, "xmult", 2)
            elif gid == "duck":
                m = r.perfect_words // 4
                if m:
                    money += m
                    steps.append(Step(name, "money", m, chips, mult))
            elif gid == "metronome":
                if self.last_wpm is not None and r.wpm > 0 and r.wpm >= self.last_wpm * 0.9:
                    add(name, "xmult", 2)
            elif gid == "coil":
                if r.max_streak:
                    add(name, "chips", 6 * r.max_streak)
            elif gid == "plant":
                if g["n"]:
                    add(name, "mult", 2 * g["n"])
            elif gid == "headphones" and boss:
                add(name, "xmult", 3)
            elif gid == "energy":
                add(name, "mult", 15)
                g["n"] -= 1
                if g["n"] <= 0:
                    self.gadgets.remove(g)
                    messages.append(t("play.energy_gone", name=name))
            elif gid == "cat":
                add(name, "xmult", 3)
            elif gid == "chair":
                if self.money > 0:
                    add(name, "chips", 3 * self.money)

        add(t("play.speed", w=int(round(r.wpm))), "xmult", speed_mult(r.wpm))
        penalty = acc_penalty(r.accuracy)
        if self.has("corrector"):
            penalty /= 2
        if self.kb.id == "split":
            penalty /= 2
        factor = max(0.0, 1 - penalty)
        steps.append(Step(t("play.accfactor", p=int(round(r.accuracy * 100))), "acc", factor, chips, mult))
        total = int(chips * mult * factor)

        self.money += money
        self.score += total
        self.hands_left -= 1
        self.last_wpm = r.wpm
        st = self.stats
        st["hands"] += 1
        st["words"] += len(r.correct_words)
        st["best_hand"] = max(st["best_hand"], total)
        st["best_wpm"] = max(st["best_wpm"], r.wpm)
        st["acc_sum"] += r.accuracy
        return Breakdown(hand, level, steps, chips, mult, factor, total, money, messages)

    def blind_beaten(self) -> bool:
        return self.score >= self.target()

    def out_of_hands(self) -> bool:
        return self.hands_left <= 0 and not self.blind_beaten()

    # --------------------------------------------------------------- cash out
    def cash_out(self) -> list[tuple[str, int]]:
        self.in_blind = False
        lines = [(t("cash.blind"), self.reward())]
        if self.hands_left > 0:
            lines.append((t("cash.hands", n=self.hands_left), self.hands_left))
        cap = 7 if self.kb.id == "laptop" else 5
        interest = min(self.money // 5, cap)
        if interest:
            lines.append((t("cash.interest"), interest))
        if self.has("piggy"):
            lines.append((t("g.piggy"), 3))
        for g in self.gadgets:
            if g["id"] == "plant":
                g["n"] += 1
        self.money += sum(v for _, v in lines)
        self.advance()
        return lines

    def advance(self) -> None:
        self.blind_idx += 1
        self.round += 1
        if self.blind_idx >= 3:
            self.blind_idx = 0
            self.ante += 1
            self.stats["max_ante"] = max(self.stats["max_ante"], self.ante)
            if self.ante > C.FINAL_ANTE and not self.endless:
                self.won = True
        self.score = 0

    def discard(self) -> bool:
        if self.discards_left <= 0:
            return False
        self.discards_left -= 1
        return True


# ======================================================================= shop
class Shop:
    def __init__(self, run: Run):
        self.run = run
        self.reroll_cost = 3
        self.items: list[dict] = []
        self.roll()

    def roll(self) -> None:
        rng = self.run.rng
        owned = {g["id"] for g in self.run.gadgets}
        gpool = [g for g in C.GADGETS if g.id not in owned]
        gadgets = rng.sample(gpool, min(2, len(gpool)))
        switches = rng.sample(C.SWITCHES, 2)
        manual = rng.choice([h for h in C.HAND_TYPES if h != "stumble"])
        self.items = (
            [{"kind": "gadget", "id": g.id, "price": g.price, "sold": False} for g in gadgets]
            + [{"kind": "switch", "id": s.id, "price": s.price, "sold": False} for s in switches]
            + [{"kind": "manual", "id": manual, "price": C.MANUAL_PRICE, "sold": False}]
        )

    def to_dict(self) -> dict:
        return {"items": self.items, "reroll_cost": self.reroll_cost}

    @classmethod
    def from_dict(cls, run: Run, d: dict) -> "Shop":
        shop = cls.__new__(cls)
        shop.run = run
        shop.items = d["items"]
        shop.reroll_cost = d["reroll_cost"]
        return shop

    def reroll(self) -> bool:
        if self.run.money < self.reroll_cost:
            return False
        self.run.money -= self.reroll_cost
        self.reroll_cost += 1
        self.roll()
        return True

    def can_buy(self, i: int) -> str:
        item = self.items[i]
        if item["sold"]:
            return "sold"
        if self.run.money < item["price"]:
            return "money"
        if item["kind"] == "gadget" and len(self.run.gadgets) >= C.MAX_GADGETS:
            return "full"
        return "ok"

    def buy(self, i: int, key: str | None = None) -> str:
        status = self.can_buy(i)
        if status != "ok":
            return status
        item = self.items[i]
        if item["kind"] == "switch":
            if key is None:
                return "install"
            self.run.switches[key] = item["id"]
        elif item["kind"] == "gadget":
            self.run.add_gadget(item["id"])
        else:
            self.run.hand_levels[item["id"]] += 1
        self.run.money -= item["price"]
        item["sold"] = True
        return "ok"

    def sell_price(self, gi: int) -> int:
        g = self.run.gadgets[gi]
        return max(1, C.GADGET_BY_ID[g["id"]].price // 2)

    def sell(self, gi: int) -> int:
        price = self.sell_price(gi)
        self.run.gadgets.pop(gi)
        self.run.money += price
        return price
