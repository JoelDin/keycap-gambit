"""Typing school logic (no curses here, so it can be unit tested).

* keyboard layouts with the finger that presses every key
* the lessons of the course and the exercises they generate
* ``Drill``: course exercise, the caret only moves on the right key
* ``TestSession``: monkeytype-style test (words / time / endless text)
"""

from __future__ import annotations

import math
import random
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from . import texts as T
from . import words as W

# ==================================================================== layouts
# Fingers: 0-3 left pinky..index, 4 thumbs, 6-9 right index..pinky.
_FINGERS = [0, 1, 2, 3, 3, 6, 6, 7, 8, 9, 9, 9]
PINKY_L, PINKY_R, THUMB = 0, 9, 4


@dataclass(frozen=True)
class Layout:
    id: str
    name: str
    rows: tuple          # number, top, home, bottom row (physical columns from the left)
    iso: str             # extra key left of the bottom row ("" on ANSI boards)
    shift: dict          # shifted char -> base key
    dead: dict           # dead key (as typed, maybe a shifted char) -> letters it makes
    direct: str = ""     # accented letters that have their own key

    def find(self, ch: str):
        """(row, col) of an unshifted key, or None. col -1 = ISO extra key."""
        for r, row in enumerate(self.rows):
            c = row.find(ch)
            if c >= 0:
                return r, c
        if self.iso and ch == self.iso:
            return 3, -1
        return None

    def finger_at(self, r: int, c: int) -> int:
        if c < 0:
            return PINKY_L
        return _FINGERS[min(c, len(_FINGERS) - 1)]

    def strokes(self, ch: str) -> list:
        """Keys needed for ``ch``: list of (label, row, col, finger). row -1 = shift / space."""
        if ch == " ":
            return [("␣", 4, 0, THUMB)]
        pos = self.find(ch)
        if pos:
            return [(ch, pos[0], pos[1], self.finger_at(*pos))]
        if ch in self.shift:
            base = self.shift[ch]
            inner = self.strokes(base)
            if inner:
                return [self._shift_for(inner[-1][3])] + inner
        low = ch.lower()
        if low != ch and self.find(low):
            inner = self.strokes(low)
            return [self._shift_for(inner[-1][3])] + inner
        for dk, letters in self.dead.items():
            if low in letters:
                vowel = unicodedata.normalize("NFD", low)[0]
                keys = self.strokes(dk) + self.strokes(vowel)
                if ch != low:
                    keys = keys[:-1] + [self._shift_for(keys[-1][3]), keys[-1]]
                return keys
        return []

    def _shift_for(self, finger: int):
        if finger < 5:
            return ("⇧", 3, 99, PINKY_R)
        return ("⇧", 3, -2, PINKY_L)

    def finger(self, ch: str) -> int | None:
        s = self.strokes(ch)
        return s[-1][3] if s else None


_ES_SHIFT = {"!": "1", '"': "2", "·": "3", "$": "4", "%": "5", "&": "6", "/": "7", "(": "8",
             ")": "9", "=": "0", "?": "'", "¿": "¡", ";": ",", ":": ".", "_": "-", ">": "<",
             "^": "`", "*": "+", "¨": "´", "Ç": "ç", "Ñ": "ñ"}
_US_SHIFT = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8",
             "(": "9", ")": "0", "_": "-", "+": "=", "{": "[", "}": "]", ":": ";", '"': "'",
             "<": ",", ">": ".", "?": "/"}

LAYOUTS = {
    "es": Layout("es", "Español · QWERTY",
                 ("1234567890'¡", "qwertyuiop`+", "asdfghjklñ´ç", "zxcvbnm,.-"), "<",
                 _ES_SHIFT, {"´": "áéíóú", "¨": "äëïöü", "`": "àèìòù", "^": "âêîôû"}),
    "us": Layout("us", "English (US) · QWERTY",
                 ("1234567890-=", "qwertyuiop[]", "asdfghjkl;'", "zxcvbnm,./"), "",
                 _US_SHIFT, {"'": "áéíóúç", '"': "äëïöü", "`": "àèìòù", "^": "âêîôû", "~": "ãõñ"}),
    "pt": Layout("pt", "Português (PT) · QWERTY",
                 ("1234567890'«", "qwertyuiop+´", "asdfghjklçº~", "zxcvbnm,.-"), "<",
                 {"!": "1", '"': "2", "#": "3", "$": "4", "%": "5", "&": "6", "/": "7", "(": "8",
                  ")": "9", "=": "0", "?": "'", "»": "«", ";": ",", ":": ".", "_": "-", "*": "+",
                  "`": "´", "^": "~", "ª": "º", "Ç": "ç"},
                 {"´": "áéíóú", "`": "àèìòù", "~": "ãõ", "^": "âêô"}),
    "br": Layout("br", "Português (BR) · ABNT2",
                 ("1234567890-=", "qwertyuiop´[", "asdfghjklç~]", "zxcvbnm,.;/"), "\\",
                 {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "¨": "6", "&": "7", "*": "8",
                  "(": "9", ")": "0", "_": "-", "+": "=", "`": "´", "{": "[", "^": "~", "}": "]",
                  "<": ",", ">": ".", ":": ";", "?": "/", "Ç": "ç"},
                 {"´": "áéíóú", "`": "àèìòù", "~": "ãõ", "^": "âêô"}),
    "fr": Layout("fr", "Français · AZERTY",
                 ("&é\"'(-è_çà)=", "azertyuiop^$", "qsdfghjklmù*", "wxcvbn,;:!"), "<",
                 {"1": "&", "2": "é", "3": '"', "4": "'", "5": "(", "6": "-", "7": "è", "8": "_",
                  "9": "ç", "0": "à", "°": ")", "+": "=", "¨": "^", "£": "$", "%": "ù", "µ": "*",
                  "?": ",", ".": ";", "/": ":", "§": "!", ">": "<"},
                 {"^": "âêîôû", "¨": "äëïöüÿ"}, "éèçàù"),
    "de": Layout("de", "Deutsch · QWERTZ",
                 ("1234567890ß´", "qwertzuiopü+", "asdfghjklöä#", "yxcvbnm,.-"), "<",
                 {"!": "1", '"': "2", "§": "3", "$": "4", "%": "5", "&": "6", "/": "7", "(": "8",
                  ")": "9", "=": "0", "?": "ß", "`": "´", "*": "+", "'": "#", ";": ",", ":": ".",
                  "_": "-", ">": "<", "Ü": "ü", "Ö": "ö", "Ä": "ä"},
                 {"´": "áéíóú", "`": "àèìòù"}, "äöüß"),
    "it": Layout("it", "Italiano · QWERTY",
                 ("1234567890'ì", "qwertyuiopè+", "asdfghjklòàù", "zxcvbnm,.-"), "<",
                 {"!": "1", '"': "2", "£": "3", "$": "4", "%": "5", "&": "6", "/": "7", "(": "8",
                  ")": "9", "=": "0", "?": "'", "^": "ì", "é": "è", "*": "+", "ç": "ò", "°": "à",
                  "§": "ù", ";": ",", ":": ".", "_": "-", ">": "<"},
                 {}, "ìèòàù"),
}
LAYOUT_IDS = list(LAYOUTS)
_DEFAULT_LAYOUT = {"es": "es", "gl": "es", "en": "us", "pt": "pt", "fr": "fr", "de": "de", "it": "it"}


def default_layout(lang: str) -> str:
    return _DEFAULT_LAYOUT.get(lang, "us")


# ==================================================================== lessons
@dataclass(frozen=True)
class Lesson:
    id: str
    kind: str               # keys words caps punct accents numbers rhythm exam
    pos: tuple = ()         # new keys as (row, col)
    goal2: int = 15         # wpm for two stars
    goal3: int = 25         # wpm for three stars
    min_acc: float = 0.9    # accuracy needed to pass
    min_wpm: int = 0        # wpm needed to pass (exam)


LESSONS = [
    Lesson("f_j", "keys", ((2, 3), (2, 6)), 8, 14),
    Lesson("d_k", "keys", ((2, 2), (2, 7)), 9, 15),
    Lesson("s_l", "keys", ((2, 1), (2, 8)), 10, 16),
    Lesson("a_n", "keys", ((2, 0), (2, 9)), 10, 17),
    Lesson("g_h", "keys", ((2, 4), (2, 5)), 12, 19),
    Lesson("e_i", "keys", ((1, 2), (1, 7)), 12, 20),
    Lesson("r_u", "keys", ((1, 3), (1, 6)), 13, 21),
    Lesson("t_y", "keys", ((1, 4), (1, 5)), 14, 22),
    Lesson("w_o", "keys", ((1, 1), (1, 8)), 14, 23),
    Lesson("q_p", "keys", ((1, 0), (1, 9)), 15, 24),
    Lesson("v_m", "keys", ((3, 3), (3, 6)), 15, 25),
    Lesson("c_comma", "keys", ((3, 2), (3, 7)), 16, 26),
    Lesson("b_n", "keys", ((3, 4), (3, 5)), 17, 27),
    Lesson("x_dot", "keys", ((3, 1), (3, 8)), 17, 28),
    Lesson("z_dash", "keys", ((3, 0), (3, 9)), 18, 29),
    Lesson("words", "words", (), 22, 32),
    Lesson("caps", "caps", (), 20, 30, 0.92),
    Lesson("punct", "punct", (), 20, 30, 0.92),
    Lesson("accents", "accents", (), 20, 30, 0.92),
    Lesson("numbers", "numbers", tuple((0, c) for c in range(10)), 15, 25),
    Lesson("rhythm", "rhythm", (), 30, 40, 0.94),
    Lesson("exam", "exam", (), 35, 45, 0.95, 25),
]
LESSON_BY_ID = {les.id: les for les in LESSONS}


def lesson_keys(lesson: Lesson, layout: Layout) -> list[str]:
    return [layout.rows[r][c] for r, c in lesson.pos if c < len(layout.rows[r])]


def learned_keys(index: int, layout: Layout) -> list[str]:
    """Keys of every letter lesson up to and including ``index``."""
    out = []
    for les in LESSONS[: index + 1]:
        if les.kind == "keys":
            out += lesson_keys(les, layout)
    return out


def stars_for(lesson: Lesson, wpm: float, acc: float) -> int:
    if acc < lesson.min_acc or wpm < lesson.min_wpm:
        return 0
    if wpm >= lesson.goal3 and acc >= 0.98:
        return 3
    if wpm >= lesson.goal2 and acc >= 0.95:
        return 2
    return 1


def _groups(keys: list[str], n: int, lo: int, hi: int, rng: random.Random, weight=None) -> str:
    out = []
    for _ in range(n):
        k = rng.randint(lo, hi)
        out.append("".join(rng.choice(weight or keys) for _ in range(k)))
    return " ".join(out)


def _words_with(lang: str, allowed: set, rng: random.Random, n: int, need: str = "") -> list[str]:
    pool = [w for w in W.word_list(lang) if set(w) <= allowed and (not need or set(w) & set(need))]
    if len(set(pool)) < 6:
        return []
    return [rng.choice(pool) for _ in range(n)]


def _pseudo(keys: list[str], new: list[str], rng: random.Random, n: int) -> list[str]:
    vowels = [k for k in keys if k in "aeiouáéíóú"]
    cons = [k for k in keys if k.isalpha() and k not in vowels] or keys
    out = []
    for _ in range(n):
        length = rng.randint(3, 5)
        w = ""
        for i in range(length):
            pool = vowels if (i % 2 and vowels) else cons
            w += rng.choice(pool)
        if new and not set(w) & set(new):
            w = w[:-1] + rng.choice(new)
        out.append(w)
    return out


def _sentences(lang: str, rng: random.Random, n_chars: int, *, caps=True, punct=True,
               accents=True) -> str:
    """Whole sentences of real text, about ``n_chars`` long (may span paragraphs)."""
    paras = list(T.paragraphs(lang))
    rng.shuffle(paras)
    out: list[str] = []
    for n, para in enumerate(paras * 2):
        sents = _split_sentences(para)
        if n == 0:
            sents = sents[rng.randrange(len(sents)):]
        for sent in sents:
            out.append(sent)
            if len(" ".join(out)) >= n_chars:
                break
        if len(" ".join(out)) >= n_chars:
            break
    return " ".join(transform(" ".join(out).split(), caps=caps, punct=punct, accents=accents))


def _split_sentences(text: str) -> list[str]:
    out, cur = [], ""
    for ch in text:
        cur += ch
        if ch in ".?!" and len(cur.strip()) > 1:
            out.append(cur.strip())
            cur = ""
    if cur.strip():
        out.append(cur.strip())
    return out


def lesson_exercises(index: int, layout: Layout, lang: str, rng: random.Random) -> list[str]:
    """The texts of the exercises of a lesson."""
    les = LESSONS[index]
    if les.kind == "keys":
        new = lesson_keys(les, layout)
        known = learned_keys(index, layout)
        letters = [k for k in known if k.isalpha()]
        ex1 = _groups(new, 12, 2, 4, rng)
        weighted = known + new * 3
        ex2 = _groups(known, 14, 3, 5, rng, weighted)
        allowed = set(letters)
        words = _words_with(lang, allowed, rng, 12, "".join(k for k in new if k.isalpha()))
        if not words:
            words = _pseudo(letters or known, [k for k in new if k.isalpha()], rng, 12)
        non_letters = [k for k in new if not k.isalpha()]
        if non_letters:
            for i in range(1, len(words), 3):
                words[i] += non_letters[i % len(non_letters)]
        return [ex1, ex2, " ".join(words)]
    if les.kind == "words":
        pool = W.word_list(lang)
        short = [w for w in pool if len(w) <= 5] or pool
        return [" ".join(rng.choice(short) for _ in range(14)),
                " ".join(rng.choice(pool) for _ in range(14)),
                " ".join(rng.choice(pool) for _ in range(18))]
    if les.kind == "caps":
        pool = W.word_list(lang)
        ex1 = " ".join(w.capitalize() if i % 2 == 0 else w
                       for i, w in enumerate(rng.choice(pool) for _ in range(14)))
        ex2 = " ".join(rng.choice(pool).capitalize() for _ in range(12))
        return [ex1, ex2, _sentences(lang, rng, 110, punct=False)]
    if les.kind == "punct":
        pool = W.word_list(lang)
        marks = [",", ".", ",", ";", ":"]
        ex1 = " ".join(w + (rng.choice([",", "."]) if i % 2 else "")
                       for i, w in enumerate(rng.choice(pool) for _ in range(14)))
        q = ("¿", "?") if lang in ("es", "gl") else ("", "?")
        e = ("¡", "!") if lang in ("es", "gl") else ("", "!")
        parts = []
        for i in range(6):
            a, b = rng.choice(pool), rng.choice(pool)
            if i % 3 == 0:
                parts.append(f"{q[0]}{a.capitalize()} {b}{q[1]}")
            elif i % 3 == 1:
                parts.append(f"{e[0]}{a.capitalize()}{e[1]}")
            else:
                parts.append(f"{a}{rng.choice(marks)} {b}.")
        return [ex1, " ".join(parts), _sentences(lang, rng, 120)]
    if les.kind == "accents":
        acc = W.accented_list(lang) if lang in W.ACCENTED else []
        if not acc:
            acc = ["don't", "it's", "I'm", "you're", "can't", "we'll", "that's", "isn't",
                   "they're", "won't", "let's", "I've"]
        plain = W.word_list(lang)
        ex1 = " ".join(rng.choice(acc) for _ in range(12))
        ex2 = " ".join(rng.choice(acc) if i % 2 == 0 else rng.choice(plain) for i in range(14))
        return [ex1, ex2, _sentences(lang, rng, 120)]
    if les.kind == "numbers":
        d1, d2 = "12345", "67890"
        ex1 = _groups(list(d1), 12, 2, 4, rng)
        ex2 = _groups(list(d2), 12, 2, 4, rng)
        pool = W.word_list(lang)
        parts = []
        for i in range(10):
            if i % 3 == 0:
                parts.append(str(rng.randint(1900, 2030)))
            elif i % 3 == 1:
                parts.append(str(rng.randint(2, 99)))
            else:
                parts.append(rng.choice(pool))
        return [ex1, ex2, " ".join(parts)]
    if les.kind == "rhythm":
        return [_sentences(lang, rng, 140) for _ in range(3)]
    return [_sentences(lang, rng, 320)]


# ====================================================================== drill
class Drill:
    """Course exercise: the caret only moves when you press the right key."""

    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.errors = 0
        self.start: float | None = None
        self.end: float | None = None
        self.missed: Counter = Counter()
        self.err_at: set = set()
        self.last_wrong: str | None = None

    @property
    def done(self) -> bool:
        return self.end is not None

    @property
    def expected(self) -> str | None:
        return None if self.done else self.text[self.pos]

    def type(self, ch: str, now: float) -> str:
        if self.done:
            return "ignored"
        if self.start is None:
            self.start = now
        if ch == self.text[self.pos]:
            self.pos += 1
            self.last_wrong = None
            if self.pos >= len(self.text):
                self.end = now
                return "done"
            return "correct"
        self.errors += 1
        self.err_at.add(self.pos)
        self.missed[self.text[self.pos]] += 1
        self.last_wrong = ch
        return "wrong"

    def elapsed(self, now: float) -> float:
        if self.start is None:
            return 0.0
        return (self.end or now) - self.start

    def wpm(self, now: float) -> float:
        el = self.elapsed(now)
        return self.pos / 5 / (el / 60) if el > 0.5 else 0.0

    def accuracy(self) -> float:
        total = self.pos + self.errors
        return self.pos / total if total else 1.0


@dataclass
class LessonResult:
    wpm: float
    accuracy: float
    stars: int
    weak: list = field(default_factory=list)


def combine(drills: list[Drill], lesson: Lesson) -> LessonResult:
    chars = sum(d.pos for d in drills)
    errors = sum(d.errors for d in drills)
    secs = sum(d.elapsed(d.end or 0) for d in drills if d.end)
    wpm = chars / 5 / (secs / 60) if secs > 0 else 0.0
    acc = chars / (chars + errors) if chars + errors else 1.0
    missed: Counter = Counter()
    for d in drills:
        missed.update(d.missed)
    weak = [k for k, n in missed.most_common(4) if n >= 2]
    return LessonResult(round(wpm, 1), acc, stars_for(lesson, wpm, acc), weak)


# =================================================================== text gen
_PUNCT = set(".,;:!?¿¡\"()«»-")


def transform(tokens: list[str], *, caps=True, punct=True, accents=True) -> list[str]:
    out = []
    for tok in tokens:
        if not punct:
            tok = "".join(c for c in tok if c not in _PUNCT)
            parts = [p for p in tok.replace("'", " ").split() if p]
        else:
            parts = [tok]
        for p in parts:
            if not caps:
                p = p.lower()
            if not accents:
                p = "".join(_plain(c) for c in p)
            if p:
                out.append(p)
    return out


def _plain(c: str) -> str:
    if c in "ñÑß":
        return c
    base = unicodedata.normalize("NFD", c)[0]
    return base


def test_words(lang: str, n: int, rng: random.Random, punct: bool = False) -> list[str]:
    """Monkeytype-like random common words, optionally with punctuation."""
    pool = W.word_list(lang)
    words = []
    for _ in range(n):
        w = rng.choice(pool)
        while words and w == words[-1]:
            w = rng.choice(pool)
        words.append(w)
    if not punct:
        return words
    out = []
    since = 0
    cap = True
    q = lang in ("es", "gl")
    for i, w in enumerate(words):
        if cap:
            w = w.capitalize()
            cap = False
        since += 1
        if since >= rng.randint(4, 11) and i < len(words) - 1:
            end = rng.choices([".", "?", "!"], [6, 1, 1])[0]
            if end == "?" and q:
                # open the question at the start of the sentence
                j = len(out) - since + 1
                out[j] = "¿" + out[j]
            elif end == "!" and q:
                j = len(out) - since + 1
                out[j] = "¡" + out[j]
            w += end
            cap = True
            since = 0
        elif rng.random() < 0.1:
            w += rng.choice([",", ",", ";", ":"])
        out.append(w)
    return out


class TextStream:
    """Endless meaningful text: paragraphs in random order."""

    def __init__(self, lang: str, rng: random.Random, caps=True, punct=True, accents=True):
        self.lang, self.rng = lang, rng
        self.opts = dict(caps=caps, punct=punct, accents=accents)
        self.bag: list = []

    def take(self, n: int) -> list[str]:
        out = []
        while len(out) < n:
            if not self.bag:
                paras = list(T.paragraphs(self.lang))
                self.rng.shuffle(paras)
                for p in paras:
                    self.bag.extend(transform(p.split(), **self.opts))
            out.append(self.bag.pop(0))
        return out


# ============================================================ monkeytype test
def kogasa(cv: float) -> float:
    """Monkeytype's consistency curve: 100 = perfectly even typing."""
    return 100 * (1 - math.tanh(cv + cv ** 3 / 3 + cv ** 5 / 5))


class TestSession:
    """Word by word like monkeytype: errors stay visible, space moves on.

    mode: "words" (finish after the last word), "time" (finish when the time is
    up) or "zen" (endless until you stop it). ``more`` supplies extra words.
    """

    def __init__(self, words: list[str], mode: str = "words", limit: float | None = None,
                 more=None):
        self.words = list(words)
        self.typed = [""] * len(self.words)
        self.done_words = 0
        self.idx = 0
        self.mode = mode
        self.limit = limit
        self.more = more
        self.start: float | None = None
        self.end: float | None = None
        self.keys_ok = 0
        self.keys_bad = 0
        self.events: list[tuple[float, bool]] = []   # every keystroke: (time, correct)

    # -------------------------------------------------------------- state
    @property
    def finished(self) -> bool:
        return self.end is not None

    def elapsed(self, now: float) -> float:
        if self.start is None:
            return 0.0
        return (self.end if self.end is not None else now) - self.start

    def time_left(self, now: float) -> float | None:
        if self.mode != "time" or self.limit is None:
            return None
        return max(0.0, self.limit - self.elapsed(now))

    def tick(self, now: float) -> bool:
        if self.finished or self.start is None or self.mode != "time":
            return False
        if now - self.start >= self.limit:
            self.end = self.start + self.limit
            return True
        return False

    def stop(self, now: float) -> None:
        """Stop by hand: the clock stops at the last keystroke, not at the Esc."""
        if self.end is None:
            if self.start is None:
                self.start = now
            self.end = max(self.start, self.events[-1][0]) if self.events else now

    def _grow(self) -> None:
        if self.more and self.idx > len(self.words) - 30:
            extra = self.more(40)
            self.words += extra
            self.typed += [""] * len(extra)

    # -------------------------------------------------------------- input
    def type_char(self, ch: str, now: float) -> str:
        if self.finished:
            return "ignored"
        if ch == " ":
            return self._space(now)
        if self.start is None:
            self.start = now
        i = self.idx
        word, typed = self.words[i], self.typed[i]
        if len(typed) >= len(word) + 10:
            return "ignored"
        pos = len(typed)
        self.typed[i] = typed + ch
        ok = pos < len(word) and word[pos] == ch
        self._key(now, ok)
        if self.mode == "words" and i == len(self.words) - 1 and self.typed[i] == word:
            self.idx += 1
            self.done_words = self.idx
            self.end = now
            return "done"
        return "correct" if ok else "wrong"

    def _key(self, now: float, ok: bool) -> None:
        if ok:
            self.keys_ok += 1
        else:
            self.keys_bad += 1
        self.events.append((now, ok))

    def _space(self, now: float) -> str:
        i = self.idx
        if self.start is None or not self.typed[i]:
            return "ignored"
        ok = self.typed[i] == self.words[i]
        self._key(now, ok)
        self.idx += 1
        self.done_words = self.idx
        if self.mode == "words" and self.idx >= len(self.words):
            self.end = now
            return "done"
        self._grow()
        return "space_ok" if ok else "space_bad"

    def backspace(self, whole_word: bool = False) -> bool:
        if self.finished:
            return False
        i = self.idx
        if self.typed[i]:
            self.typed[i] = "" if whole_word else self.typed[i][:-1]
            return True
        if i > 0 and self.typed[i - 1] != self.words[i - 1]:
            self.idx -= 1
            self.done_words = self.idx
            if whole_word:
                self.typed[self.idx] = ""
            return True
        return False

    # -------------------------------------------------------------- stats
    def char_stats(self) -> dict:
        correct = incorrect = extra = missed = 0
        last = self.idx if self.finished and self.idx >= len(self.words) else self.idx + 1
        for i in range(min(last, len(self.words))):
            word, typed = self.words[i], self.typed[i]
            current = i == self.idx
            for j in range(max(len(word), len(typed))):
                if j < len(typed) and j < len(word):
                    if typed[j] == word[j]:
                        correct += 1
                    else:
                        incorrect += 1
                elif j < len(typed):
                    extra += 1
                elif not current:
                    missed += 1
        return {"correct": correct, "incorrect": incorrect, "extra": extra, "missed": missed}

    def _good_chars(self) -> int:
        """Characters of correctly typed words, plus their spaces (monkeytype wpm)."""
        n = 0
        for i in range(min(self.idx, len(self.words))):
            if self.typed[i] == self.words[i]:
                n += len(self.words[i]) + (1 if i < self.idx - 1 or not self.finished else 0)
        if self.idx < len(self.words):
            word, typed = self.words[self.idx], self.typed[self.idx]
            if typed and word.startswith(typed):
                n += len(typed)
        return n

    def wpm(self, now: float) -> float:
        el = self.elapsed(now)
        return self._good_chars() / 5 / (el / 60) if el > 0.5 else 0.0

    def raw(self, now: float) -> float:
        el = self.elapsed(now)
        return len(self.events) / 5 / (el / 60) if el > 0.5 else 0.0

    def accuracy(self) -> float:
        total = self.keys_ok + self.keys_bad
        return self.keys_ok / total if total else 0.0

    def per_second(self, now: float) -> tuple[list, list, list]:
        """(wpm so far, raw that second, errors that second) for every second."""
        if self.start is None:
            return [], [], []
        secs = max(1, math.ceil(self.elapsed(now) - 1e-9))
        raw = [0] * secs
        err = [0] * secs
        good = [0] * secs
        for t, ok in self.events:
            s = min(secs - 1, int(t - self.start))
            raw[s] += 1
            if ok:
                good[s] += 1
            else:
                err[s] += 1
        el = self.elapsed(now)
        last = el - (secs - 1)          # the last second may be partial
        wpm, acc = [], 0
        for s in range(secs):
            acc += good[s]
            span = el if s == secs - 1 else s + 1
            wpm.append(acc / 5 / (max(span, 0.5) / 60))
        raw_wpm = [r * 12 for r in raw]
        if secs > 1 and 0.2 < last < 1:
            raw_wpm[-1] = raw_wpm[-1] / last
        elif secs > 1 and last <= 0.2:
            raw_wpm[-1] = raw_wpm[-2]
        return wpm, raw_wpm, err

    def consistency(self, now: float) -> float:
        _, raw, _ = self.per_second(now)
        if len(raw) < 2:
            return 100.0
        mean = sum(raw) / len(raw)
        if mean <= 0:
            return 0.0
        sd = math.sqrt(sum((r - mean) ** 2 for r in raw) / len(raw))
        return round(kogasa(sd / mean), 1)

    def summary(self, now: float) -> dict:
        return {"wpm": round(self.wpm(now), 1), "raw": round(self.raw(now), 1),
                "acc": round(self.accuracy() * 100, 1), "consistency": self.consistency(now),
                "time": round(self.elapsed(now), 1), "words": self.done_words, **self.char_stats()}
