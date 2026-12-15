"""Typing school: course, speed test, endless texts and keyboard sound setup."""

from __future__ import annotations

import curses
import os
import random
from datetime import date

from . import keysound as KS
from . import trainer as TR
from . import ui
from . import words as W
from .app import Menu, MenuScreen, Screen
from .i18n import NATIVE_NAMES, get_lang, t
from .ui import A, center, put, wrap

FINGER_ATTR = {0: "f_pinky", 1: "f_ring", 2: "f_middle", 3: "f_index", 4: "f_thumb",
               5: "f_thumb", 6: "f_index", 7: "f_middle", 8: "f_ring", 9: "f_pinky"}
TIMES = [15, 30, 60, 120]
COUNTS = [10, 25, 50, 100]


# ================================================================== helpers
def prefs(app) -> dict:
    return app.save["practice"]


def layout_of(app) -> TR.Layout:
    lid = prefs(app).get("layout") or TR.default_layout(get_lang())
    return TR.LAYOUTS.get(lid, TR.LAYOUTS["us"])


def keys_of(app) -> KS.KeyPlayer:
    if getattr(app, "keyplayer", None) is None:
        app.keyplayer = KS.KeyPlayer(app.audio)
    p = prefs(app)
    app.keyplayer.live = getattr(app, "kitty", False)
    app.keyplayer.select(p.get("sound"), p.get("sound_mode") or "full", layout_of(app),
                         p.get("sound_tone") or "normal", p.get("sound_stereo", True))
    return app.keyplayer


def pack_label(i: KS.PackInfo) -> str:
    label = i.name + (f" · {i.detail}" if i.detail else "")
    same = [o for o in KS.catalogue() if o.name == i.name and o.detail == i.detail]
    return label + (f" · {i.source}" if len(same) > 1 and i.source != "user" else "")


def sound_name(app) -> str:
    i = KS.info(prefs(app).get("sound"))
    return pack_label(i) if i else "—"


def _short_path(path: str) -> str:
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home) else path


def finger_name(f: int) -> str:
    return t(f"fg.{f}")


def lesson_title(i: int, layout: TR.Layout) -> str:
    les = TR.LESSONS[i]
    keys = " ".join(k.upper() for k in TR.lesson_keys(les, layout))
    return t(f"L.{les.id}.t", keys=keys)


def lesson_unlocked(app, i: int) -> bool:
    if i == 0 or app.args.unlock_all:
        return True
    rec = app.save["lessons"].get(TR.LESSONS[i - 1].id)
    return bool(rec and rec.get("stars", 0) > 0)


def stars_text(n: int) -> str:
    return "★" * n + "☆" * (3 - n)


BIG = {
    "0": ["█▀█", "█ █", "▀▀▀"], "1": ["▀█ ", " █ ", "▀▀▀"], "2": ["▀▀█", "█▀▀", "▀▀▀"],
    "3": ["▀▀█", " ▀█", "▀▀▀"], "4": ["█ █", "▀▀█", "  ▀"], "5": ["█▀▀", "▀▀█", "▀▀▀"],
    "6": ["█▀▀", "█▀█", "▀▀▀"], "7": ["▀▀█", "  █", "  ▀"], "8": ["█▀█", "█▀█", "▀▀▀"],
    "9": ["█▀█", "▀▀█", "▀▀▀"], "%": ["▀ █", " █ ", "█ ▄"],
}


def big_text(win, y: int, x: int, text: str, attr: int) -> int:
    for r in range(3):
        put(win, y + r, x, " ".join(BIG.get(c, ["   "] * 3)[r] for c in text), attr)
    return len(text) * 4 - 1


def wrap_indices(text: str, width: int) -> list[tuple[int, int]]:
    """Split text into lines no wider than width, keeping character indices."""
    lines, start, last_space = [], 0, -1
    for i, ch in enumerate(text):
        if ch == " ":
            last_space = i
        if i - start >= width and last_space > start:
            lines.append((start, last_space + 1))
            start = last_space + 1
    lines.append((start, len(text)))
    return lines


# ---------------------------------------------------------- keyboard widget
KB_W = 58


def kb_positions(layout: TR.Layout, x: int) -> dict:
    """Screen x of every key: {(row, col): x}. col -1 ISO key, -2/99 shifts."""
    pos = {}
    offs = [0, 2, 3, 5]
    for r, row in enumerate(layout.rows):
        for c in range(len(row)):
            pos[(r, c)] = x + 4 + offs[r] + c * 4
    if layout.iso:
        pos[(3, -1)] = x + 5
    pos[(3, -2)] = x
    pos[(3, 99)] = x + 9 + len(layout.rows[3]) * 4
    return pos


def draw_layout(win, y: int, x: int, layout: TR.Layout, targets=(), flash: dict | None = None,
                now: float = 0.0, fingers: bool = True) -> None:
    flash = flash or {}
    pos = kb_positions(layout, x)
    target_set = {(s[1], s[2]) for s in targets}
    for (r, c), kx in pos.items():
        if c == -1:
            label, finger = layout.iso, TR.PINKY_L
        elif c in (-2, 99):
            label, finger = "⇧", TR.PINKY_L if c < 0 else TR.PINKY_R
        else:
            label, finger = layout.rows[r][c], layout.finger_at(r, c)
        text = f" {label.upper()} " if c not in (-2, 99) else " ⇧  "
        if (r, c) in flash and flash[(r, c)][0] > now:
            attr = A(flash[(r, c)][1])
        elif (r, c) in target_set:
            attr = A("k_target")
        elif fingers:
            attr = A(FINGER_ATTR[finger])
        else:
            attr = A("key")
        put(win, y + r, kx, text, attr)
    sp = (4, 0) in target_set
    sp_flash = (4, 0) in flash and flash[(4, 0)][0] > now
    attr = A(flash[(4, 0)][1]) if sp_flash else A("k_target") if sp else A("f_thumb") if fingers else A("key")
    put(win, y + 4, x + 17, " " * 24, attr)


def draw_school_kb(app, win, top: int, bottom: int, targets=(), flash: dict | None = None, now: float = 0.0,
                   fingers: bool = True) -> int | None:
    """The player's keyboard design, bottom aligned between two rows. None if it doesn't fit."""
    from . import kbdesign as KD
    from .workshop import design_of
    w = win.getmaxyx()[1]
    got = KD.fit(design_of(app), bottom - top + 1, w - 2)
    if got is None:
        return None
    colors = KD.finger_colors(layout_of(app)) if fingers else {}
    for s in targets:
        code = KD.code_at(s[1], s[2])
        if code:
            colors[code] = KD.TARGET
    for (r, c), (until, attr) in (flash or {}).items():
        code = KD.code_at(r, c)
        if until > now and code:
            colors[code] = KD.FLASH if attr == "key_flash" else KD.WRONG
    kh, kw = KD.size(*got)
    y = bottom - kh + 1
    KD.draw(win, y, (w - kw) // 2, *got, colors)
    return y


def draw_finger_legend(win, y: int, x: int, width: int) -> None:
    items = [("f_pinky", t("fg.pinky")), ("f_ring", t("fg.ring")), ("f_middle", t("fg.middle")),
             ("f_index", t("fg.index")), ("f_thumb", t("fg.thumb"))]
    total = sum(len(n) + 4 for _, n in items)
    cx = x + max(0, (width - total) // 2)
    for attr, name in items:
        put(win, y, cx, "  ", A(attr))
        put(win, y, cx + 3, name, A("dim"))
        cx += len(name) + 5


def stroke_hint(layout: TR.Layout, ch: str) -> str:
    parts = []
    for label, _r, _c, f in layout.strokes(ch):
        if label == "␣":
            name = t("pr.space")
        elif label == "⇧":
            name = t("pr.shift")
        else:
            name = label.upper()
        parts.append(f"{name} → {finger_name(f)}")
    return "  +  ".join(parts)


def flash_key(layout: TR.Layout, ch: str, flash: dict, now: float, attr: str) -> None:
    for _label, r, c, _f in layout.strokes(ch)[-1:]:
        flash[(r, c)] = (now + 0.15, attr)


# ===================================================================== hub
class PracticeHubScreen(Screen):
    music = "menu"
    ITEMS = ["course", "test", "text", "sound", "workshop", "back"]

    def __init__(self, app):
        super().__init__(app)
        self.menu = Menu(self.ITEMS)
        keys_of(app)

    def key(self, k, now):
        app = self.app
        if k == "ESC":
            app.audio.play("back")
            app.goto(MenuScreen(app))
            return
        choice = self.menu.key(k, app.audio)
        if choice == "course":
            app.goto(CourseScreen(app))
        elif choice == "test":
            app.goto(TestSetupScreen(app))
        elif choice == "text":
            app.goto(TextSetupScreen(app))
        elif choice == "sound":
            app.goto(KeyboardSetupScreen(app))
        elif choice == "workshop":
            from .workshop import WorkshopScreen
            app.goto(WorkshopScreen(app, PracticeHubScreen))
        elif choice == "back":
            app.goto(MenuScreen(app))

    def draw(self, win, now):
        h, w = win.getmaxyx()
        ui.draw_logo(win, 2, now * 2)
        center(win, 5, t("pr.title"), A("title"))
        labels = {i: t("pr." + i) for i in self.ITEMS}
        gap = 2 if 8 + len(self.ITEMS) * 2 + 2 <= h - 3 else 1
        self.menu.draw(win, 8, labels, 30, gap)
        sel = self.ITEMS[self.menu.i]
        if sel != "back":
            for n, line in enumerate(wrap(t(f"pr.{sel}.d"), min(70, w - 6))[:2]):
                center(win, 8 + len(self.ITEMS) * gap + n, line, A("accent"))
        done = sum(1 for les in TR.LESSONS if self.app.save["lessons"].get(les.id, {}).get("stars"))
        stars = sum(r.get("stars", 0) for r in self.app.save["lessons"].values())
        center(win, h - 3, ui.clip(t("pr.status", done=done, total=len(TR.LESSONS), stars=stars,
                                     sound=sound_name(self.app), layout=layout_of(self.app).name), w - 2),
               A("dim"))
        center(win, h - 2, t("menu.hint"), A("faint"))


# ================================================================== course
class CourseScreen(Screen):
    music = "menu"

    def __init__(self, app, select: int | None = None):
        super().__init__(app)
        if select is None:
            select = 0
            for i in range(len(TR.LESSONS)):
                if lesson_unlocked(app, i):
                    select = i
        self.i = select
        self.tip = random.randrange(5)

    def key(self, k, now):
        app = self.app
        n = len(TR.LESSONS)
        if k == "ESC":
            app.audio.play("back")
            app.goto(PracticeHubScreen(app))
        elif k in ("UP", "k"):
            self.i = (self.i - 1) % n
            app.audio.play("select")
        elif k in ("DOWN", "j"):
            self.i = (self.i + 1) % n
            app.audio.play("select")
        elif k in ("ENTER", " "):
            if lesson_unlocked(app, self.i):
                app.audio.play("confirm")
                app.goto(LessonScreen(app, self.i))
            else:
                app.audio.play("error")
                app.toast(t("co.locked"), "error")

    def draw(self, win, now):
        h, w = win.getmaxyx()
        app = self.app
        lay = layout_of(app)
        center(win, 1, t("co.title"), A("title"))
        recs = app.save["lessons"]
        done = sum(1 for les in TR.LESSONS if recs.get(les.id, {}).get("stars"))
        stars = sum(recs.get(les.id, {}).get("stars", 0) for les in TR.LESSONS)
        center(win, 2, t("co.progress", done=done, total=len(TR.LESSONS), stars=stars,
                         max=3 * len(TR.LESSONS)), A("money"))
        list_h = h - 12
        top = max(0, min(self.i - list_h // 2, len(TR.LESSONS) - list_h))
        lw = min(46, w // 2)
        x = 2
        for row in range(list_h):
            i = top + row
            if i >= len(TR.LESSONS):
                break
            les = TR.LESSONS[i]
            rec = recs.get(les.id, {})
            unlocked = lesson_unlocked(app, i)
            mark = stars_text(rec.get("stars", 0)) if unlocked else " ⊘ "
            label = f"{i + 1:2}. {lesson_title(i, lay)}"
            sel = i == self.i
            attr = A("sel") if sel else A("text") if unlocked else A("faint")
            put(win, 4 + row, x, ui.clip(("▶ " if sel else "  ") + label, lw - 5).ljust(lw - 5), attr)
            put(win, 4 + row, x + lw - 4, mark, A("money") if unlocked else A("faint"))
        # detail of the selected lesson
        les = TR.LESSONS[self.i]
        dx = x + lw + 2
        dw = w - dx - 2
        put(win, 4, dx, ui.clip(lesson_title(self.i, lay), dw), A("accent"))
        yy = 6
        for line in wrap(lesson_tip(self.i, lay), dw)[:7]:
            put(win, yy, dx, line, A("text"))
            yy += 1
        yy += 1
        for line in wrap(t("co.goal", acc=int(les.min_acc * 100), w2=les.goal2, w3=les.goal3), dw)[:2]:
            put(win, yy, dx, line, A("dim"))
            yy += 1
        yy -= 1
        rec = recs.get(les.id)
        if rec:
            put(win, yy + 1, dx, ui.clip(t("co.best", wpm=rec.get("wpm", 0), acc=rec.get("acc", 0)), dw),
                A("money"))
        if not lesson_unlocked(app, self.i):
            put(win, yy + 3, dx, ui.clip(t("co.locked"), dw), A("error"))
        for n, line in enumerate(wrap("✦ " + t(f"co.tip{self.tip}"), w - 8)[:2]):
            center(win, h - 5 + n, line, A("good"))
        center(win, h - 2, t("co.hint"), A("dim"))


def lesson_tip(i: int, layout: TR.Layout) -> str:
    les = TR.LESSONS[i]
    home = layout.rows[2]
    return t(f"L.{les.id}.d", left=" ".join(home[:4].upper()), right=" ".join(home[6:10].upper()),
             keys=" ".join(k.upper() for k in TR.lesson_keys(les, layout)),
             wpm=les.min_wpm, acc=int(les.min_acc * 100))


# ================================================================== lesson
class LessonScreen(Screen):
    music = None
    key_sounds = True

    def __init__(self, app, index: int):
        super().__init__(app)
        self.index = index
        self.lesson = TR.LESSONS[index]
        self.layout = layout_of(app)
        self.keys = keys_of(app)
        rng = random.Random()
        self.texts = TR.lesson_exercises(index, self.layout, app.typing_lang, rng)
        self.drills: list[TR.Drill] = []
        self.ex = 0
        self.state = "intro"
        self.flash: dict = {}
        self.result: TR.LessonResult | None = None
        self.new_record = False

    def show_kb(self) -> bool:
        return prefs(self.app).get("show_kb", True)

    def key(self, k, now):
        app = self.app
        if k == "ESC":
            app.audio.play("back")
            app.goto(CourseScreen(app, self.index))
            return
        if k == "TAB":
            prefs(app)["show_kb"] = not self.show_kb()
            app.save.write()
            return
        if self.state == "intro":
            if k == "ENTER":
                self.start_drill()
            return
        if self.state == "between":
            if k in ("ENTER", " "):
                self.start_drill()
            return
        if self.state == "result":
            if k in ("r", "R"):
                app.goto(LessonScreen(app, self.index))
            elif k == "ENTER":
                if self.result.stars and self.index + 1 < len(TR.LESSONS):
                    app.goto(LessonScreen(app, self.index + 1))
                elif self.result.stars:
                    app.goto(CourseScreen(app, self.index))
                else:
                    app.goto(LessonScreen(app, self.index))
            return
        # drilling
        if k == "BACKSPACE":
            self.keys.press("BACKSPACE")
            return
        if k == "ENTER":
            self.keys.press("ENTER")
            return
        if len(k) != 1:
            return
        self.keys.press(k)
        d = self.drills[-1]
        expected = d.expected
        res = d.type(k, now)
        if res == "wrong":
            flash_key(self.layout, k, self.flash, now, "k_wrong")
            if app.save["error_sound"]:
                app.audio.play("error", 0.35, min_gap=0.08)
        else:
            flash_key(self.layout, expected, self.flash, now, "key_flash")
        if res == "done":
            self.ex += 1
            if self.ex >= len(self.texts):
                self.finish()
            else:
                self.state = "between"

    def start_drill(self):
        self.app.audio.play("confirm")
        self.drills.append(TR.Drill(self.texts[self.ex]))
        self.state = "drill"

    def finish(self):
        app = self.app
        self.result = TR.combine(self.drills, self.lesson)
        self.state = "result"
        rec = app.save["lessons"].get(self.lesson.id, {})
        acc = round(self.result.accuracy * 100, 1)
        if self.result.stars:
            self.new_record = self.result.wpm > rec.get("wpm", 0)
            app.save["lessons"][self.lesson.id] = {
                "stars": max(self.result.stars, rec.get("stars", 0)),
                "wpm": max(self.result.wpm, rec.get("wpm", 0)),
                "acc": max(acc, rec.get("acc", 0)),
            }
            app.audio.play("win")
        else:
            app.audio.play("lose")
        app.save.write()

    # ---------------------------------------------------------------- draw
    def draw(self, win, now):
        h, w = win.getmaxyx()
        title = t("le.header", n=self.index + 1, title=lesson_title(self.index, self.layout))
        put(win, 0, 2, ui.clip(title, w - 4), A("title"))
        kb_x = (w - KB_W) // 2
        kb_y = h - 8
        if self.state == "intro":
            self.draw_intro(win, now, w, h, kb_x, kb_y)
        elif self.state in ("drill", "between"):
            self.draw_drill(win, now, w, h, kb_x, kb_y)
        else:
            self.draw_result(win, now, w, h)

    def draw_intro(self, win, now, w, h, kb_x, kb_y):
        tw = min(72, w - 6)
        x = (w - tw) // 2
        y = 2
        for line in wrap(lesson_tip(self.index, self.layout), tw)[:6]:
            put(win, y, x, line, A("text"))
            y += 1
        new = TR.lesson_keys(self.lesson, self.layout)
        targets = []
        if new:
            y += 1
            if len(new) <= 4:
                for k in new:
                    put(win, y, x, ui.clip(f"  {k.upper()}  →  {finger_name(self.layout.finger(k))}", tw),
                        A("accent"))
                    y += 1
            for k in new:
                targets += self.layout.strokes(k)
        goal = t("co.goal", acc=int(self.lesson.min_acc * 100), w2=self.lesson.goal2, w3=self.lesson.goal3)
        put(win, y + 1, x, ui.clip(goal, tw), A("dim"))
        if draw_school_kb(self.app, win, y + 3, h - 4, targets) is not None:
            draw_finger_legend(win, h - 3, 0, w)
        else:
            draw_layout(win, kb_y, kb_x, self.layout, targets, fingers=True)
            draw_finger_legend(win, kb_y + 5, 0, w)
        center(win, h - 1, t("le.start"), A("money"))

    def draw_drill(self, win, now, w, h, kb_x, kb_y):
        d = self.drills[-1]
        tw = min(70, w - 8)
        x = (w - tw) // 2
        shown = self.ex if self.state == "between" else self.ex + 1
        info = t("le.ex", i=min(shown, len(self.texts)), n=len(self.texts))
        stats = f"{d.wpm(now):.0f} {t('rs.wpm')}  ·  {d.accuracy() * 100:.0f}%"
        put(win, 2, x, info, A("dim"))
        put(win, 2, x + tw - len(stats), stats, A("accent"))
        lines = wrap_indices(d.text, tw)
        cur_line = next((n for n, (a, b) in enumerate(lines) if a <= d.pos < b), len(lines) - 1)
        first = max(0, cur_line - 1)
        y = 4
        for a, b in lines[first:first + 4]:
            cx = x
            for i in range(a, b):
                ch = d.text[i]
                if i < d.pos:
                    attr = A("error") if i in d.err_at else A("good")
                elif i == d.pos and not d.done:
                    attr = A("k_wrong") if d.last_wrong is not None else A("caret")
                    ch = ch if ch != " " else "·" if d.last_wrong is not None else " "
                else:
                    attr = A("dim")
                put(win, y, cx, ch, attr)
                cx += 1
            y += 2
        if self.state == "between":
            last = self.drills[-1]
            msg = t("le.ex_done", wpm=f"{last.wpm(now):.0f}", acc=f"{last.accuracy() * 100:.0f}")
            center(win, y + 1, msg, A("money"))
            center(win, y + 2, t("le.continue"), A("dim"))
        exp = d.expected
        if self.show_kb():
            targets = self.layout.strokes(exp) if exp else []
            top = draw_school_kb(self.app, win, y + 2, h - 3, targets, self.flash, now)
            if top is None:
                top = kb_y
                draw_layout(win, kb_y, kb_x, self.layout, targets, self.flash, now)
            if exp:
                center(win, top - 1, ui.clip(stroke_hint(self.layout, exp), w - 4), A("accent"))
        else:
            center(win, kb_y + 1, t("le.kb_hidden"), A("faint"))
        center(win, h - 1, t("le.hint"), A("dim"))

    def draw_result(self, win, now, w, h):
        r = self.result
        y = 3
        ok = r.stars > 0
        center(win, y, t("le.passed") if ok else t("le.failed", acc=int(self.lesson.min_acc * 100)),
               A("good") if ok else A("error"))
        center(win, y + 2, stars_text(r.stars), A("money"))
        wpm_s, acc_s = f"{r.wpm:.0f}", f"{r.accuracy * 100:.0f}"
        bw = len(wpm_s) * 4 + len(acc_s) * 4 + 12
        x = (w - bw) // 2
        put(win, y + 4, x, t("rs.wpm"), A("dim"))
        big_text(win, y + 5, x, wpm_s, A("accent"))
        x2 = x + len(wpm_s) * 4 + 8
        put(win, y + 4, x2, t("rs.acc"), A("dim"))
        big_text(win, y + 5, x2, acc_s + "%", A("money"))
        yy = y + 10
        if self.new_record:
            center(win, yy, t("rs.newpb"), A("good"))
            yy += 1
        if r.weak:
            center(win, yy, t("le.weak", keys="  ".join(k if k != " " else "␣" for k in r.weak)), A("error"))
            yy += 1
        goal = t("co.goal", acc=int(self.lesson.min_acc * 100), w2=self.lesson.goal2, w3=self.lesson.goal3)
        center(win, yy + 1, goal, A("dim"))
        if self.lesson.min_wpm:
            center(win, yy + 2, t("le.exam_need", wpm=self.lesson.min_wpm), A("dim"))
        if ok and self.index == len(TR.LESSONS) - 1:
            center(win, yy + 4, t("le.course_done"), A("title"))
        hint = t("le.res_next") if ok and self.index + 1 < len(TR.LESSONS) else t("le.res_retry")
        center(win, h - 2, hint, A("money"))


# ============================================================== test setup
class TestSetupScreen(Screen):
    music = "menu"
    ROWS = ["mode", "amount", "punct", "lang", "start"]

    def __init__(self, app):
        super().__init__(app)
        self.i = len(self.ROWS) - 1

    def config(self) -> dict:
        p = prefs(self.app)
        mode = p.get("test_mode", "time")
        amount = p.get("test_time", 30) if mode == "time" else p.get("test_words", 25)
        return {"kind": "test", "mode": mode, "amount": amount, "punct": p.get("test_punct", False),
                "lang": self.app.typing_lang}

    def key(self, k, now):
        app, p = self.app, prefs(self.app)
        if k == "ESC":
            app.audio.play("back")
            app.save.write()
            app.goto(PracticeHubScreen(app))
            return
        if k in ("UP", "DOWN"):
            self.i = (self.i + (1 if k == "DOWN" else -1)) % len(self.ROWS)
            app.audio.play("select")
            return
        if k == "ENTER" or (k == " " and self.ROWS[self.i] == "start"):
            app.save.write()
            app.audio.play("confirm")
            app.goto(TypingTestScreen(app, self.config()))
            return
        if k not in ("LEFT", "RIGHT", " "):
            return
        d = -1 if k == "LEFT" else 1
        row = self.ROWS[self.i]
        if row == "mode":
            p["test_mode"] = "words" if p.get("test_mode", "time") == "time" else "time"
        elif row == "amount":
            if p.get("test_mode", "time") == "time":
                p["test_time"] = _cycle(TIMES, p.get("test_time", 30), d)
            else:
                p["test_words"] = _cycle(COUNTS, p.get("test_words", 25), d)
        elif row == "punct":
            p["test_punct"] = not p.get("test_punct", False)
        elif row == "lang":
            cycle_typing_lang(app, d)
        app.audio.play("select")

    def draw(self, win, now):
        h, w = win.getmaxyx()
        center(win, 1, t("ts.title"), A("title"))
        cfg = self.config()
        bw = min(60, w - 6)
        x = (w - bw) // 2
        values = {
            "mode": t("ts.time") if cfg["mode"] == "time" else t("ts.words"),
            "amount": (f"{cfg['amount']} s" if cfg["mode"] == "time" else str(cfg["amount"])),
            "punct": t("yes") if cfg["punct"] else t("no"),
            "lang": NATIVE_NAMES.get(cfg["lang"], cfg["lang"]),
            "start": "",
        }
        labels = {"mode": t("ts.mode"), "amount": t("ts.amount_t") if cfg["mode"] == "time" else t("ts.amount_w"),
                  "punct": t("ts.punct"), "lang": t("opt.type_lang"), "start": "▶ " + t("ts.start")}
        for n, row in enumerate(self.ROWS):
            y = 4 + n * 2
            sel = n == self.i
            put(win, y, x, ("▶ " if sel and row != "start" else "  ") + labels[row],
                A("sel") if sel else A("text") if row != "start" else A("money"))
            val = values[row]
            if val:
                val = f"◀ {val} ▶" if sel else val
                put(win, y, x + bw - ui.width_of(val), val, A("money") if sel else A("dim"))
        pb = self.app.save["pbs"].get(pb_key(cfg))
        y = 4 + len(self.ROWS) * 2 + 1
        center(win, y, t("ts.pb", wpm=round(pb["wpm"]), acc=round(pb["acc"])) if pb else t("ts.nopb"),
               A("good") if pb else A("faint"))
        hist = [r for r in self.app.save["history"] if r.get("kind") == "test"][-5:][::-1]
        if hist:
            center(win, y + 2, t("ts.recent"), A("dim"))
            for n, r in enumerate(hist):
                line = f"{r['wpm']:>5.0f} {t('rs.wpm')}  {r['acc']:>5.1f}%   {describe(r)}   {r.get('date', '')}"
                center(win, y + 3 + n, ui.clip(line, w - 4), A("text"))
        center(win, h - 2, t("ts.hint"), A("dim"))


def _cycle(options: list, value, d: int):
    i = options.index(value) if value in options else 0
    return options[(i + d) % len(options)]


def cycle_typing_lang(app, d: int) -> None:
    langs = W.LANGS_TYPING
    cur = app.typing_lang
    i = langs.index(cur) if cur in langs else 0
    app.save["typing_lang"] = langs[(i + d) % len(langs)]


def pb_key(cfg: dict) -> str:
    if cfg["kind"] == "text":
        return "text:{}:{}{}{}".format(cfg["lang"], int(cfg["caps"]), int(cfg["punct"]), int(cfg["accents"]))
    return "{}:{}:{}:{}".format(cfg["mode"], cfg["amount"], cfg["lang"], int(cfg["punct"]))


def describe(cfg: dict) -> str:
    lang = NATIVE_NAMES.get(cfg.get("lang"), cfg.get("lang", ""))
    if cfg.get("kind") == "text":
        return f"{t('pr.text')} · {lang}"
    amount = f"{cfg['amount']} s" if cfg["mode"] == "time" else f"{cfg['amount']} {t('ts.words').lower()}"
    extra = f" · {t('ts.punct_short')}" if cfg.get("punct") else ""
    return f"{amount} · {lang}{extra}"


# ============================================================== text setup
class TextSetupScreen(Screen):
    music = "menu"
    ROWS = ["punct", "caps", "accents", "lang", "start"]

    def __init__(self, app):
        super().__init__(app)
        self.i = len(self.ROWS) - 1
        self.seed = random.randrange(1 << 30)

    def config(self) -> dict:
        p = prefs(self.app)
        return {"kind": "text", "caps": p.get("text_caps", True), "punct": p.get("text_punct", True),
                "accents": p.get("text_accents", True), "lang": self.app.typing_lang}

    def key(self, k, now):
        app, p = self.app, prefs(self.app)
        if k == "ESC":
            app.audio.play("back")
            app.save.write()
            app.goto(PracticeHubScreen(app))
            return
        if k in ("UP", "DOWN"):
            self.i = (self.i + (1 if k == "DOWN" else -1)) % len(self.ROWS)
            app.audio.play("select")
            return
        if k == "ENTER" or (k == " " and self.ROWS[self.i] == "start"):
            app.save.write()
            app.audio.play("confirm")
            app.goto(TypingTestScreen(app, self.config()))
            return
        if k not in ("LEFT", "RIGHT", " "):
            return
        row = self.ROWS[self.i]
        if row in ("punct", "caps", "accents"):
            p["text_" + row] = not p.get("text_" + row, True)
        elif row == "lang":
            cycle_typing_lang(app, -1 if k == "LEFT" else 1)
        app.audio.play("select")

    def draw(self, win, now):
        h, w = win.getmaxyx()
        center(win, 1, t("tx.title"), A("title"))
        for n, line in enumerate(wrap(t("pr.text.d"), min(76, w - 4))[:2]):
            center(win, 2 + n, line, A("dim"))
        cfg = self.config()
        bw = min(60, w - 6)
        x = (w - bw) // 2
        labels = {"punct": t("tx.punct"), "caps": t("tx.caps"), "accents": t("tx.accents"),
                  "lang": t("opt.type_lang"), "start": "▶ " + t("ts.start")}
        for n, row in enumerate(self.ROWS):
            y = 5 + n * 2
            sel = n == self.i
            put(win, y, x, ("▶ " if sel and row != "start" else "  ") + labels[row],
                A("sel") if sel else A("text") if row != "start" else A("money"))
            if row == "start":
                continue
            val = NATIVE_NAMES.get(cfg["lang"], cfg["lang"]) if row == "lang" else \
                (t("yes") if cfg[row] else t("no"))
            val = f"◀ {val} ▶" if sel else val
            put(win, y, x + bw - ui.width_of(val), val, A("money") if sel else A("dim"))
        stream = TR.TextStream(cfg["lang"], random.Random(self.seed), caps=cfg["caps"],
                               punct=cfg["punct"], accents=cfg["accents"])
        sample = " ".join(stream.take(40))
        y = 5 + len(self.ROWS) * 2 + 1
        center(win, y, t("tx.preview"), A("dim"))
        for n, line in enumerate(wrap(sample, min(70, w - 8))[:3]):
            center(win, y + 1 + n, line, A("text"))
        pb = self.app.save["pbs"].get(pb_key(cfg))
        if pb:
            center(win, y + 5, t("ts.pb", wpm=round(pb["wpm"]), acc=round(pb["acc"])), A("good"))
        center(win, h - 2, t("ts.hint"), A("dim"))


# ============================================================== typing test
class TypingTestScreen(Screen):
    music = None
    key_sounds = True

    def __init__(self, app, cfg: dict):
        super().__init__(app)
        self.cfg = cfg
        self.keys = keys_of(app)
        self.layout = layout_of(app)
        self.flash: dict = {}
        self.restart()

    def restart(self):
        cfg = self.cfg
        rng = random.Random()
        if cfg["kind"] == "text":
            stream = TR.TextStream(cfg["lang"], rng, caps=cfg["caps"], punct=cfg["punct"],
                                   accents=cfg["accents"])
            self.session = TR.TestSession(stream.take(80), "zen", more=stream.take)
        elif cfg["mode"] == "time":
            more = lambda n: TR.test_words(cfg["lang"], n, rng, cfg["punct"])  # noqa: E731
            self.session = TR.TestSession(more(80), "time", float(cfg["amount"]), more=more)
        else:
            self.session = TR.TestSession(TR.test_words(cfg["lang"], cfg["amount"], rng, cfg["punct"]),
                                          "words")
        self.anchors = [0]
        self.width = None

    def key(self, k, now):
        s, app = self.session, self.app
        if k == "ESC":
            if self.cfg["kind"] == "text" and s.start is not None and s.done_words > 0:
                s.stop(now)
                self.finish(now)
                return
            app.audio.play("back")
            back = TextSetupScreen if self.cfg["kind"] == "text" else TestSetupScreen
            app.goto(back(app))
            return
        if k == "TAB":
            app.audio.play("select")
            self.restart()
            return
        if k == "BACKSPACE":
            self.keys.press("BACKSPACE")
            s.backspace()
            return
        if k == "CTRL_W":
            self.keys.press("BACKSPACE")
            s.backspace(whole_word=True)
            return
        if k == "ENTER":
            self.keys.press("ENTER")
            return
        if len(k) != 1:
            return
        self.keys.press(k)
        flash_key(self.layout, k, self.flash, now, "key_flash" if k == self.next_char() else "k_wrong")
        res = s.type_char(k, now)
        if res == "done":
            self.finish(now)

    def update(self, now):
        if self.session.tick(now):
            self.finish(now)

    def next_char(self) -> str:
        """The character the player should type now (a space once the word is complete)."""
        s = self.session
        if s.idx >= len(s.words):
            return ""
        word, typed = s.words[s.idx], s.typed[s.idx] if s.idx < len(s.typed) else ""
        return word[len(typed)] if len(typed) < len(word) else " "

    def finish(self, now):
        s, app = self.session, self.app
        summary = s.summary(now)
        wpm, sec, err = s.per_second(now)
        record = {**{k: v for k, v in self.cfg.items()}, **summary,
                  "date": date.today().isoformat()}
        key = pb_key(self.cfg)
        pb = app.save["pbs"].get(key)
        valid = summary["time"] >= 5 and summary["acc"] >= 50
        new_pb = valid and (pb is None or summary["wpm"] > pb["wpm"])
        if new_pb:
            app.save["pbs"][key] = {"wpm": summary["wpm"], "acc": summary["acc"], "raw": summary["raw"],
                                    "date": record["date"]}
        if valid:
            app.save["history"] = (app.save["history"] + [record])[-60:]
            st = app.save["stats"]
            st["best_wpm"] = max(st["best_wpm"], summary["wpm"])
            st["words"] += summary["words"]
        app.save.write()
        app.audio.play("win" if new_pb else "confirm")
        app.goto(TestResultScreen(app, self.cfg, summary, wpm, err, new_pb, pb, sec))

    # ---------------------------------------------------------------- draw
    def word_cells(self, i: int):
        s = self.session
        word = s.words[i]
        typed = s.typed[i] if i < len(s.typed) else ""
        cells = []
        if i < s.idx:
            wrong = typed != word
            for j in range(max(len(word), len(typed))):
                if j < len(typed) and j < len(word):
                    cells.append((word[j], "good_txt" if typed[j] == word[j] else "error"))
                elif j < len(typed):
                    cells.append((typed[j], "extra"))
                else:
                    cells.append((word[j], "missed"))
            if wrong:
                cells = [(c, a + "_u") for c, a in cells]
        elif i == s.idx:
            for j in range(max(len(word), len(typed))):
                if j < len(typed) and j < len(word):
                    cells.append((word[j], "good_txt" if typed[j] == word[j] else "error"))
                elif j < len(typed):
                    cells.append((typed[j], "extra"))
                else:
                    cells.append((word[j], "dim"))
        else:
            cells = [(c, "dim") for c in word]
        return cells

    def lines_from(self, start: int, width: int, max_lines: int):
        s = self.session
        lines, cur, cw = [], [], 0
        i = start
        while i < len(s.words) and len(lines) < max_lines:
            wlen = max(len(s.words[i]), len(s.typed[i])) + 1
            if cw + wlen > width and cur:
                lines.append(cur)
                cur, cw = [], 0
                continue
            cur.append(i)
            cw += wlen
            i += 1
        if cur and len(lines) < max_lines:
            lines.append(cur)
        return lines

    def draw(self, win, now):
        h, w = win.getmaxyx()
        s = self.session
        tw = min(78, w - 8)
        x = (w - tw) // 2
        if tw != self.width:
            self.width = tw
            self.anchors = [0]
        while self.anchors and s.idx < self.anchors[-1]:
            self.anchors.pop()
        if not self.anchors:
            self.anchors = [0]
        lines = self.lines_from(self.anchors[-1], tw, 6)
        cur = next((n for n, ln in enumerate(lines) if s.idx in ln), 0)
        while cur >= 2 and len(lines) > 1:
            self.anchors.append(lines[1][0])
            lines = self.lines_from(self.anchors[-1], tw, 6)
            cur = next((n for n, ln in enumerate(lines) if s.idx in ln), 0)
        # header
        if self.cfg["kind"] == "text":
            top = f"{s.done_words} {t('ts.words').lower()}   {s.elapsed(now):.0f} s"
        elif s.mode == "time":
            top = f"{s.time_left(now):.0f}"
        else:
            top = f"{s.done_words}/{len(s.words)}"
        # text block (header + 3 lines = 7 rows) and, if it fits, the player's keyboard under it
        from . import kbdesign as KD
        from .workshop import design_of
        got = KD.fit(design_of(self.app), h - 4 - 9 - 2, w - 2)
        kb_h = KD.size(*got)[0] if got else 0
        if got:
            y0 = 2 + max(1, (h - 5 - (9 + kb_h)) // 2) + 2
            nxt = self.next_char()
            targets = self.layout.strokes(nxt) if nxt else ()
            draw_school_kb(self.app, win, y0 + 7, y0 + 6 + kb_h, targets, self.flash, now, fingers=False)
        else:
            y0 = max(3, (h - 6) // 2 - 2)
        put(win, y0 - 2, x, top, A("money"))
        if s.start is not None:
            live = f"{s.wpm(now):.0f} {t('rs.wpm')}  {s.accuracy() * 100:.0f}%"
            put(win, y0 - 2, x + tw - len(live), live, A("faint"))
        else:
            center(win, y0 - 2, t("ty.start"), A("faint"))
        center(win, 1, describe(self.cfg), A("dim"))
        for n, ln in enumerate(lines[:3]):
            cx = x
            for i in ln:
                cells = self.word_cells(i)
                caret_j = len(s.typed[i]) if i == s.idx else None
                for j, (c, a) in enumerate(cells):
                    attr = _cell_attr(a)
                    if caret_j is not None and j == caret_j:
                        attr = A("caret")
                    put(win, y0 + n * 2, cx + j, c, attr)
                if caret_j is not None and caret_j >= len(cells):
                    put(win, y0 + n * 2, cx + len(cells), " ", A("caret"))
                cx += len(cells) + 1
        hint = t("ty.hint_text") if self.cfg["kind"] == "text" else t("ty.hint")
        center(win, h - 2, hint, A("dim"))
        center(win, h - 1, f"⌨ {sound_name(self.app)}", A("faint"))


def _cell_attr(name: str) -> int:
    under = name.endswith("_u")
    base = name[:-2] if under else name
    attr = {"good_txt": A("bright"), "error": A("error"), "extra": A("extra"),
            "missed": A("dim"), "dim": A("dim")}.get(base, A("text"))
    return attr | (curses.A_UNDERLINE if under else 0)


# ================================================================== results
class TestResultScreen(Screen):
    music = None

    def __init__(self, app, cfg, summary, wpm_series, err_series, new_pb, old_pb, raw_series=None):
        super().__init__(app)
        self.cfg, self.s = cfg, summary
        self.series, self.errs, self.raw = wpm_series, err_series, raw_series or []
        self.new_pb, self.old_pb = new_pb, old_pb

    def key(self, k, now):
        app = self.app
        if now - self.t0 < 0.4:
            return
        if k in ("TAB", "ENTER"):
            app.audio.play("confirm")
            app.goto(TypingTestScreen(app, self.cfg))
        elif k == "ESC":
            app.audio.play("back")
            app.goto(TextSetupScreen(app) if self.cfg["kind"] == "text" else TestSetupScreen(app))

    def draw(self, win, now):
        h, w = win.getmaxyx()
        s = self.s
        center(win, 1, describe(self.cfg), A("dim"))
        x = max(2, (w - 70) // 2)
        put(win, 3, x, t("rs.wpm"), A("dim"))
        big_text(win, 4, x, f"{s['wpm']:.0f}", A("accent"))
        put(win, 8, x, t("rs.acc"), A("dim"))
        big_text(win, 9, x, f"{s['acc']:.0f}%", A("money"))
        if self.new_pb:
            put(win, 13, x, t("rs.newpb"), A("good"))
        elif self.old_pb:
            put(win, 13, x, ui.clip(t("ts.pb", wpm=round(self.old_pb["wpm"]), acc=round(self.old_pb["acc"])), 27),
                A("faint"))
        gx = x + 28
        gw = min(w - gx - 2, 52)
        self.draw_graph(win, 3, gx, gw, 9)
        y = 15
        cols = [(t("rs.raw"), f"{s['raw']:.0f}"), (t("rs.cons"), f"{s['consistency']:.0f}%"),
                (t("rs.time"), f"{s['time']:.0f}s"),
                (t("rs.chars"), f"{s['correct']}/{s['incorrect']}/{s['extra']}/{s['missed']}")]
        cw = max(14, (w - 2 * x) // len(cols))
        for n, (label, val) in enumerate(cols):
            put(win, y, x + n * cw, label, A("dim"))
            put(win, y + 1, x + n * cw, val, A("bright"))
        center(win, y + 3, ui.clip(f"{t('rs.chars')}: {t('rs.chars_d')}", w - 4), A("faint"))
        center(win, h - 2, t("rs.hint"), A("dim"))

    def draw_graph(self, win, y, x, width, height):
        data = self.series
        if not data or width < 12:
            return
        put(win, y, x, t("rs.graph"), A("dim"))
        y += 1
        height -= 2
        cells = width - 6
        vals = data + list(self.raw or [])
        top = max(max(vals), 10)
        low = int(min(vals) * 0.7 // 10 * 10)
        if top - low < 20:
            low = max(0, int(top) - 20)
        put(win, y, x, f"{top:>4.0f}", A("faint"))
        put(win, y + height - 1, x, f"{low:>4}", A("faint"))
        if self.raw:
            for row, line in enumerate(braille_plot(self.raw, cells, height, top, low)):
                for c, ch in enumerate(line):
                    if ch != " ":
                        put(win, y + row, x + 6 + c, ch, A("faint"))
        for row, line in enumerate(braille_plot(data, cells, height, top, low)):
            for c, ch in enumerate(line):
                if ch != " ":
                    put(win, y + row, x + 6 + c, ch, A("accent"))
        n = len(self.errs)
        for i, e in enumerate(self.errs):
            if e:
                cx = x + 6 + min(cells - 1, int((i + 0.5) / n * cells))
                put(win, y + height, cx, "×", A("error"))


_DOTS = {(0, 0): 0x01, (0, 1): 0x02, (0, 2): 0x04, (0, 3): 0x40,
         (1, 0): 0x08, (1, 1): 0x10, (1, 2): 0x20, (1, 3): 0x80}


def braille_plot(values: list, width: int, height: int, top: float, low: float = 0.0) -> list[str]:
    """A line chart drawn with braille dots (2x4 dots per character cell)."""
    w, h = width * 2, height * 4
    grid = [[0] * width for _ in range(height)]
    n = len(values)
    prev = None
    for px in range(w):
        pos = px / max(1, w - 1) * (n - 1) if n > 1 else 0
        i = int(pos)
        frac = pos - i
        v = values[i] if i + 1 >= n else values[i] * (1 - frac) + values[i + 1] * frac
        py = h - 1 - round((min(max(v, low), top) - low) / max(1e-9, top - low) * (h - 1))
        for yy in (range(min(py, prev), max(py, prev) + 1) if prev is not None else (py,)):
            grid[yy // 4][px // 2] |= _DOTS[(px % 2, yy % 4)]
        prev = py
    return ["".join(chr(0x2800 + c) if c else " " for c in row) for row in grid]


# ========================================================= keyboard + sound
class KeyboardSetupScreen(Screen):
    music = None
    key_sounds = True
    ROWS = ("sound_mode", "sound_tone", "sound_stereo", "layout")

    def __init__(self, app):
        super().__init__(app)
        self.packs = KS.catalogue(refresh=True)
        self.keys = keys_of(app)
        cur = self.keys.current
        self.pi = next((n for n, i in enumerate(self.packs) if i.id == cur), 0)
        self.focus = 0     # 0 recordings, then one per ROWS entry
        self.typed = ""
        self.flash: dict = {}
        self.lat = None
        self.lat_t = 0.0

    def apply(self):
        p = prefs(self.app)
        if self.packs:
            p["sound"] = self.packs[self.pi].id
        keys_of(self.app)

    def demo(self):
        if self.keys.wait(0.6):
            if self.keys.live:
                self.keys.down("KeyF")
                self.keys.up("KeyF")      # the release follows right after the press
            else:
                self.keys.press("f")

    def _value(self, row: str) -> str:
        p = prefs(self.app)
        if row == "sound_mode":
            return t("sd.mode." + (p.get("sound_mode") or "full"))
        if row == "sound_tone":
            return t("sd.tone." + (p.get("sound_tone") or "normal"))
        if row == "sound_stereo":
            return t("sd.on") if p.get("sound_stereo", True) else t("sd.off")
        return layout_of(self.app).name

    def key(self, k, now):
        app = self.app
        if k == "ESC":
            app.save.write()
            app.audio.play("back")
            app.goto(PracticeHubScreen(app))
            return
        if k in ("TAB", "BTAB"):
            n = len(self.ROWS) + 1
            self.focus = (self.focus + (1 if k == "TAB" else -1)) % n
            app.audio.play("select")
            return
        if self.focus and k in ("LEFT", "RIGHT", "UP", "DOWN"):
            d = -1 if k in ("LEFT", "UP") else 1
            p = prefs(app)
            row = self.ROWS[self.focus - 1]
            if row == "sound_mode":
                p[row] = _cycle(KS.MODES, p.get(row) or "full", d)
            elif row == "sound_tone":
                p[row] = _cycle(KS.TONES, p.get(row) or "normal", d)
            elif row == "sound_stereo":
                p[row] = not p.get(row, True)
            else:
                p["layout"] = _cycle(TR.LAYOUT_IDS, layout_of(app).id, d)
            keys_of(app)
            if row == "layout":
                app.audio.play("select")
            else:
                self.demo()
            return
        if k in ("UP", "DOWN") and self.packs:
            self.pi = (self.pi + (-1 if k == "UP" else 1)) % len(self.packs)
            self.apply()
            self.demo()
            return
        if k in ("LEFT", "RIGHT"):
            return
        if k == "BACKSPACE":
            self.keys.press("BACKSPACE")
            self.typed = self.typed[:-1]
            return
        if k == "ENTER":
            self.keys.press("ENTER")
            self.typed = ""
            return
        if len(k) == 1:
            self.keys.press(k)
            self.typed = (self.typed + k)[-60:]
            flash_key(layout_of(app), k, self.flash, now, "key_flash")

    def _rows(self):
        rows, last = [], None
        for n, i in enumerate(self.packs):
            group = t("sd.mine") if i.source == "user" else t("sdk." + (i.kind or "other"))
            if group != last:
                rows.append((None, group))
                last = group
            rows.append((n, i))
        return rows

    def update(self, now):
        if now - self.lat_t > 1.0:
            self.lat_t = now
            self.lat = self.keys.latency()

    def draw(self, win, now):
        h, w = win.getmaxyx()
        center(win, 1, t("sd.title"), A("title"))
        for n, row in enumerate(self.ROWS):
            sel = self.focus == n + 1
            label = t("sd." + row.replace("sound_", "")) if row != "layout" else t("sd.layout")
            val = self._value(row)
            center(win, 3 + n, f"{label}:  " + (f"◀ {val} ▶" if sel else val), A("sel") if sel else A("text"))
        colw = min(60, w - 6)
        x = (w - colw) // 2
        top_y = 4 + len(self.ROWS)
        list_h = max(4, min(14, h - 20))
        rows = self._rows()
        at = next((r for r, (n, _i) in enumerate(rows) if n == self.pi), 0)
        top = max(0, min(at - list_h // 2, len(rows) - list_h))
        for row in range(list_h):
            r = top + row
            if r >= len(rows):
                break
            n, i = rows[r]
            if n is None:
                put(win, top_y + row, x, ui.clip(f"── {i} ", colw).ljust(colw, "─"),
                    A("accent") if self.focus == 0 else A("dim"))
                continue
            label = ("▶ " if n == self.pi else "  ") + pack_label(i)
            attr = A("sel") if n == self.pi and self.focus == 0 else A("money") if n == self.pi else A("text")
            put(win, top_y + row, x, ui.clip(label, colw).ljust(colw), attr)
        y = top_y + list_h + 1
        dw = min(90, w - 4)
        lines = []
        if self.packs:
            i = self.packs[self.pi]
            if self.keys.error:
                err = t("sd.ffmpeg") if self.keys.error == "ffmpeg" else self.keys.error
                lines.append((t("sd.error", err=err), A("money")))
            elif i.source == "user":
                lines.append((t("sd.user_d", path=_short_path(i.path)), A("text")))
            else:
                lic = KS.SOURCES.get(i.source, ("", ""))[0]
                by = t("sd.by", who=i.author) if i.author and i.author != i.source else ""
                lines.append((t("sd.pack_d", source=i.source, license=lic) + by, A("text")))
        info = t("sd.live") if self.keys.live else t("sd.compat")
        if self.lat is not None:
            ms = int(self.lat * 1000)
            info += " · " + t("sd.lat", ms=ms)
            if ms > 80:
                info += " · " + t("sd.bt")
        lines.append((info, A("money") if self.lat and self.lat > 0.08 else A("dim")))
        lines.append((t("sd.add", path=_short_path(KS.user_dirs()[0])), A("faint")))
        out = []
        for text, attr in lines:
            out += [(ln, attr) for ln in wrap(text, dw)[:2]]
        for n, (ln, attr) in enumerate(out):
            put(win, y + n, (w - dw) // 2, ln, attr)
        y += len(out) + 1
        status = t("sd.loading") if not self.keys.ready and not self.keys.error else t("sd.try")
        center(win, y, status, A("money") if self.keys.ready else A("faint"))
        box_w = min(64, w - 6)
        shown = self.typed[-(box_w - 2):]
        put(win, y + 1, (w - box_w) // 2, ("› " + shown).ljust(box_w), A("key"))
        if draw_school_kb(self.app, win, y + 3, h - 2, (), self.flash, now, fingers=False) is None and h >= y + 9:
            draw_layout(win, y + 3, (w - KB_W) // 2, layout_of(self.app), (), self.flash, now, fingers=False)
        center(win, h - 1, ui.clip(t("sd.hint"), w - 2), A("dim"))
