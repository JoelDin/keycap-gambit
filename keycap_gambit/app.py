"""Main loop and every screen of the game."""

from __future__ import annotations

import argparse
import curses
import locale
import os
import random
import sys
import time

from . import __version__
from . import content as C
from . import kbproto, ui
from . import words as W
from .audio import AudioEngine
from .engine import Run, Shop, TypingSession, fmt_mult, gadget_desc
from .i18n import NATIVE_NAMES, UI_LANGS, detect_lang, get_lang, set_lang, t
from .save import Save
from .ui import A, box, center, fill, put, wrap

MIN_W, MIN_H = 80, 24
SUITS = "♠♥♦♣"


# ============================================================== base classes
class Screen:
    music: str | None = None
    music_scale = 1.0

    def __init__(self, app: "App"):
        self.app = app
        self.t0 = time.monotonic()

    def enter(self) -> None:
        self.app.audio.music(self.music, self.music_scale)

    def key(self, k: str, now: float) -> None:
        pass

    def update(self, now: float) -> None:
        pass

    def draw(self, win, now: float) -> None:
        pass

    def save_point(self) -> None:
        """Save the run exactly as this screen has it (runs screens only)."""


class Menu:
    """Tiny vertical list helper."""

    def __init__(self, items: list[str]):
        self.items = items
        self.i = 0

    def key(self, k: str, audio) -> str | None:
        if k in ("UP", "k"):
            self.i = (self.i - 1) % len(self.items)
            audio.play("select")
        elif k in ("DOWN", "j"):
            self.i = (self.i + 1) % len(self.items)
            audio.play("select")
        elif k in ("ENTER", " "):
            audio.play("confirm")
            return self.items[self.i]
        return None

    def draw(self, win, y: int, labels: dict[str, str] | None = None, width: int = 28,
             gap: int = 2) -> None:
        w = win.getmaxyx()[1]
        x = (w - width) // 2
        for n, item in enumerate(self.items):
            label = labels.get(item, item) if labels else item
            if n == self.i:
                put(win, y + n * gap, x, f" ▶ {label}".ljust(width), A("sel"))
            else:
                put(win, y + n * gap, x, f"   {label}".ljust(width), A("text"))


# ======================================================================= app
class App:
    def __init__(self, scr, args):
        self.scr = scr
        self.args = args
        self.save = Save()
        if args.lang:
            self.save["ui_lang"] = args.lang
        if self.save["ui_lang"]:
            set_lang(self.save["ui_lang"])
        else:
            set_lang(detect_lang(os.environ.get("LANG")))
        if args.unlock_all:
            self.save["unlocked"] = [k.id for k in C.KEYBOARDS]
        self.audio = AudioEngine(enabled=self.save["sound"] and not args.mute,
                                 sfx_vol=self.save["sfx_vol"], music_vol=self.save["music_vol"])
        self.run: Run | None = None
        self.keyplayer = None
        # real key down / up events (kitty keyboard protocol), for the keyboard sounds
        self.kitty = False
        if not getattr(args, "no_kitty", False) and sys.platform != "win32" and kbproto.likely_supported():
            try:
                self.kitty = kbproto.probe(scr)
            except Exception:
                self.kitty = False
        self.kparser = kbproto.Parser()
        self.running = True
        self.overlays: list[Screen] = []
        self.toast_text = ""
        self.toast_until = 0.0
        self.toast_attr = "accent"
        self.screen: Screen = LangPickScreen(self) if not self.save["ui_lang"] else BootScreen(self)
        if getattr(args, "debug_screen", None) and self.save["ui_lang"]:
            from . import practice as P
            screens = {"practice": P.CourseScreen, "course": P.CourseScreen,
                       "test": P.TestSetupScreen, "text": P.TextSetupScreen,
                       "sound": P.KeyboardSetupScreen}
            if args.debug_screen == "workshop":
                from .workshop import WorkshopScreen
                self.screen = WorkshopScreen(self, lambda a: MenuScreen(a, "kb"))
            else:
                self.screen = screens[args.debug_screen](self)
        self.screen.enter()

    # ------------------------------------------------------------- navigation
    def goto(self, screen: Screen) -> None:
        self.overlays.clear()
        self.screen = screen
        screen.enter()

    def push(self, overlay: Screen) -> None:
        self.overlays.append(overlay)
        overlay.enter()

    def pop(self) -> None:
        if self.overlays:
            self.overlays.pop()
        if self.overlays:
            return
        if hasattr(self.screen, "resumed"):
            self.screen.resumed()

    def toast(self, text: str, attr: str = "accent", dur: float = 2.2) -> None:
        self.toast_text = text
        self.toast_attr = attr
        self.toast_until = time.monotonic() + dur

    @property
    def typing_lang(self) -> str:
        return self.save["typing_lang"] or get_lang()

    def music_scale_game(self) -> float:
        return 0.55 if self.save["music_in_game"] else 0.0

    # ------------------------------------------------------------------- loop
    def loop(self) -> None:
        try:
            self._loop()
        finally:
            if self.run:
                self.screen.save_point()     # closing mid-run (even Ctrl+C) keeps the hand you were typing
            if self.kitty:
                kbproto.disable()
            if self.keyplayer is not None:
                self.keyplayer.close()
            self.audio.close()

    def _loop(self) -> None:
        scr = self.scr
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        ui.init_colors()
        scr.keypad(not self.kitty)          # kitty mode: we parse the escape codes ourselves
        if self.kitty:
            kbproto.enable()
        while self.running:
            scr.timeout(16)
            raw = []
            try:
                k = scr.get_wch()
            except curses.error:
                k = None
            scr.timeout(0)
            while k is not None:
                raw.append(k)
                try:
                    k = scr.get_wch()
                except curses.error:
                    k = None
            now = time.monotonic()
            if self.kitty:
                events = self.kparser.feed(raw, now)
            else:
                events = [kbproto.KeyEvent(ui.normalize_key(k), None) for k in raw]
            for ev in events:
                if self.kitty and ev.code is not None:
                    self._key_sound(ev)
                if ev.kind == kbproto.RELEASE or not ev.name:
                    continue
                nk = ev.name
                if nk == "CTRL_C":
                    self.running = False
                    break
                if nk == "RESIZE":
                    if sys.platform == "win32" and hasattr(curses, "resize_term"):
                        try:
                            curses.resize_term(0, 0)       # PDCurses: pick up the new console size
                        except curses.error:
                            pass
                    continue
                target = self.overlays[-1] if self.overlays else self.screen
                target.key(nk, now)
            self.screen.update(now)
            for o in list(self.overlays):
                o.update(now)
            self.draw(now)

    def _key_sound(self, ev) -> None:
        """Real key events go straight to the keyboard sound, before anything else."""
        kp = self.keyplayer
        target = self.overlays[-1] if self.overlays else self.screen
        hook = getattr(target, "key_event", None)
        if hook is not None:
            hook(ev)
        if ev.kind == kbproto.PRESS and getattr(target, "key_sounds", False):
            if kp is not None:
                kp.down(ev.code)
        elif ev.kind == kbproto.RELEASE and kp is not None and ev.code in kp.held:
            kp.up(ev.code)

    def draw(self, now: float) -> None:
        scr = self.scr
        scr.erase()
        h, w = scr.getmaxyx()
        if w < MIN_W or h < MIN_H:
            center(scr, h // 2, t("term.small", w=MIN_W, h=MIN_H), A("money"))
            center(scr, h // 2 + 1, f"{w}x{h}", A("dim"))
        else:
            self.screen.draw(scr, now)
            for o in self.overlays:
                o.draw(scr, now)
            if self.toast_text and now < self.toast_until:
                msg = f"  {self.toast_text}  "
                center(scr, h - 3, msg, A(self.toast_attr) | curses.A_REVERSE)
        scr.noutrefresh()
        curses.doupdate()

    # ------------------------------------------------------ save / resume runs
    def checkpoint(self, phase: str, shop: Shop | None = None, hand: dict | None = None) -> None:
        """Save the run in progress so it can be continued after closing the game."""
        if self.run:
            self.save.store_run({"phase": phase, "run": self.run.to_dict(),
                                 "shop": shop.to_dict() if shop else None, "hand": hand})

    def save_and_leave(self) -> None:
        """Keep the run exactly where it is and go back to the home menu."""
        self.screen.save_point()
        self.run = None
        self.goto(MenuScreen(self, "continue"))

    def end_run(self) -> list[str]:
        """The run is over (lost or abandoned): count it and forget the saved copy."""
        run = self.run
        if not run:
            return []
        new = self.save.record_run(run, run.won, count=not run.recorded)
        run.recorded = True
        self.save.store_run(None)
        return new

    def record_win(self) -> list[str]:
        run = self.run
        new = self.save.record_run(run, True, count=not run.recorded)
        run.recorded = True
        self.checkpoint("victory")
        return new

    def load_saved_run(self) -> Run | None:
        snap = self.save.saved_run()
        if not snap:
            return None
        try:
            return Run.from_dict(snap["run"])
        except (KeyError, TypeError, ValueError):
            self.save.store_run(None)
            return None

    def discard_saved_run(self) -> None:
        """Starting a new run abandons the saved one (it still counts as played)."""
        old = self.load_saved_run()
        if old is not None:
            self.save.record_run(old, old.won, count=not old.recorded)
        self.save.store_run(None)

    def resume_run(self) -> None:
        snap = self.save.saved_run()
        run = self.load_saved_run()
        if run is None:
            return
        self.run = run
        phase = snap.get("phase")
        if phase == "victory":
            nxt = lambda: self.goto(VictoryScreen(self))  # noqa: E731
        elif phase == "shop":
            shop = Shop.from_dict(run, snap["shop"]) if snap.get("shop") else None
            nxt = lambda: self.goto(ShopScreen(self, shop))  # noqa: E731
        elif phase == "play" and run.in_blind and run.blind_beaten():
            nxt = lambda: self.goto(CashOutScreen(self))  # noqa: E731
        elif phase == "play" and run.in_blind and run.hands_left <= 0:
            nxt = lambda: self.goto(GameOverScreen(self))  # noqa: E731
        elif phase == "play" and run.in_blind:
            hand = snap.get("hand")
            nxt = lambda: self.goto(PlayScreen(self, hand))  # noqa: E731
        else:
            nxt = lambda: self.goto(BlindSelectScreen(self))  # noqa: E731
        self.goto(LoadingScreen(self, f"ANTE {run.ante} · {t('kb.' + run.kb.id)}", nxt, duration=0.8))


# ============================================================ language pick
class LangPickScreen(Screen):
    def __init__(self, app):
        super().__init__(app)
        self.menu = Menu(UI_LANGS)
        cur = detect_lang(os.environ.get("LANG"))
        self.menu.i = UI_LANGS.index(cur)

    def key(self, k, now):
        choice = self.menu.key(k, self.app.audio)
        if choice:
            set_lang(choice)
            self.app.save["ui_lang"] = choice
            self.app.save.write()
            self.app.goto(BootScreen(self.app))

    def draw(self, win, now):
        h, w = win.getmaxyx()
        ui.draw_logo(win, 3, now * 2)
        center(win, 7, "Elige tu idioma · Choose your language · Escolha · Choisis · Escolle", A("accent"))
        self.menu.draw(win, 10, {c: NATIVE_NAMES[c] for c in UI_LANGS}, 24)


# ================================================================ boot/loading
class LoadingScreen(Screen):
    """Loading screen with music, a progress bar and a tip. Calls ``after`` when done."""

    music = "loading"

    def __init__(self, app, title: str, after, duration: float = 1.2, wait_music: bool = False):
        super().__init__(app)
        self.title = title
        self.after = after
        self.duration = duration
        self.wait_music = wait_music
        self.tip = t(f"tip.{random.randint(1, 10)}")
        self.steps = [t("loading.tune"), t("loading.lube"), t("loading.shuffle"), t("loading.music")]
        self.done = False

    def progress(self, now):
        return min(1.0, (now - self.t0) / self.duration)

    def key(self, k, now):
        if now - self.t0 > 0.25:
            self.finish()

    def finish(self):
        if not self.done:
            self.done = True
            self.after()

    def update(self, now):
        if self.progress(now) >= 1.0:
            if not self.wait_music or self.app.audio.ready_music.is_set() or now - self.t0 > 6:
                self.finish()

    def draw(self, win, now):
        h, w = win.getmaxyx()
        ui.draw_logo(win, 2, now * 3)
        center(win, 5, t("tagline"), A("dim"))
        # spinning keycaps
        spin = "".join(SUITS[(i + int(now * 6)) % 4] + " " for i in range(9))
        center(win, 8, spin, A("title"))
        center(win, 10, self.title, A("bright"))
        p = self.progress(now)
        bw = min(50, w - 10)
        filled = int(bw * p)
        bar = "█" * filled + "░" * (bw - filled)
        center(win, 12, bar, A("chips_fg"))
        step = self.steps[min(len(self.steps) - 1, int(p * len(self.steps)))]
        center(win, 13, step, A("dim"))
        tw = min(64, w - 8)
        center(win, 16, f"◆ {t('loading.tip')} ◆", A("money"))
        for i, line in enumerate(wrap(self.tip, tw)):
            center(win, 17 + i, line, A("text"))
        if now - self.t0 > 0.25:
            center(win, h - 2, t("loading.skip"), A("faint"))


class BootScreen(LoadingScreen):
    def __init__(self, app):
        super().__init__(app, t("loading.title"), lambda: app.goto(MenuScreen(app)),
                         duration=1.2, wait_music=True)


# ====================================================================== menu
class MenuScreen(Screen):
    """Home: the four things you can do (play, learn, type freely, your keyboard) and a bottom row."""
    music = "menu"
    MAIN = ("play", "learn", "free", "kb")
    MORE = ("howto", "stats", "options", "quit")
    ICONS = {"continue": "↻", "play": "♠", "learn": "✎", "free": "≋", "kb": "⌨"}

    def __init__(self, app, select: str | None = None):
        super().__init__(app)
        self.saved = app.save.saved_run()
        self.main = (["continue"] if self.saved else []) + list(self.MAIN)
        self.items = self.main + list(self.MORE)
        self.i = self.items.index(select) if select in self.items else 0
        self.rain = [(random.randint(0, 200), random.random() * 30, random.choice(SUITS + "QWERTYASDF"))
                     for _ in range(28)]

    # ------------------------------------------------------------ input
    def key(self, k, now):
        audio = self.app.audio
        n_main = len(self.main)
        in_more = self.i >= n_main
        if k in ("UP", "k"):
            self.i = n_main - 1 if in_more else (self.i - 1) % n_main
            audio.play("select")
        elif k in ("DOWN", "j"):
            if in_more:
                self.i = 0
            elif self.i == n_main - 1:
                self.i = n_main + getattr(self, "more_i", 0)
            else:
                self.i += 1
            audio.play("select")
        elif k in ("LEFT", "RIGHT"):
            d = -1 if k == "LEFT" else 1
            if not in_more:
                self.i = n_main + getattr(self, "more_i", 0)
            else:
                self.i = n_main + (self.i - n_main + d) % len(self.MORE)
            self.more_i = self.i - n_main
            audio.play("select")
        elif k in ("ENTER", " "):
            audio.play("confirm")
            self.open(self.items[self.i])

    def open(self, choice: str) -> None:
        app = self.app
        if choice == "continue":
            app.resume_run()
        elif choice == "play":
            app.goto(KeyboardSelectScreen(app))
        elif choice == "learn":
            from .practice import CourseScreen
            app.goto(CourseScreen(app))
        elif choice == "free":
            from .practice import free_setup
            app.goto(free_setup(app))
        elif choice == "kb":
            from .workshop import WorkshopScreen
            app.goto(WorkshopScreen(app, lambda a: MenuScreen(a, "kb")))
        elif choice == "howto":
            app.goto(HowToScreen(app))
        elif choice == "stats":
            app.goto(StatsScreen(app))
        elif choice == "options":
            app.push(OptionsOverlay(app))
        elif choice == "quit":
            app.running = False

    # ------------------------------------------------------------- text
    def label(self, item: str) -> str:
        if item == "continue":
            return t("menu.continue")
        if item in ("howto", "stats", "options", "quit"):
            return t("menu." + item)
        return t("home." + item)

    def status(self, item: str) -> str:
        """A short line of progress next to each main item."""
        save = self.app.save
        if item == "continue":
            r = self.saved["run"]
            return f"Ante {r.get('ante', 1)} · {t('kb.' + r.get('keyboard', 'office'))} · ${r.get('money', 0)}"
        if item == "play":
            best = save["stats"].get("best_ante", 0)
            return t("home.best_ante", ante=best) if best else t("home.new_game")
        if item == "learn":
            from . import trainer as TR
            from .practice import lesson_unlocked
            recs = save["lessons"]
            for n, les in enumerate(TR.LESSONS):
                if not recs.get(les.id, {}).get("stars") and lesson_unlocked(self.app, n):
                    return t("home.next", n=n + 1)
            stars = sum(r.get("stars", 0) for r in recs.values())
            return t("home.course_done", stars=stars)
        if item == "free":
            best = max((pb.get("wpm", 0) for pb in save["pbs"].values()), default=0)
            return t("home.best_wpm", wpm=round(best)) if best else t("home.free_new")
        if item == "kb":
            from .workshop import keyboard_summary
            return keyboard_summary(self.app)
        return ""

    def is_new_player(self) -> bool:
        save = self.app.save
        return not (save["stats"].get("runs") or save["lessons"] or save["pbs"] or self.saved)

    # ------------------------------------------------------------- draw
    def draw(self, win, now):
        h, w = win.getmaxyx()
        for x0, y0, ch in self.rain:
            y = int((y0 + now * 3) % (h + 4)) - 2
            put(win, y, x0 % w, ch, A("faint"))
        ui.draw_logo(win, 2 if h < 30 else 3, now * 2)
        center(win, 5 if h < 30 else 6, t("tagline"), A("dim"))
        bw = min(70, w - 4)
        x = (w - bw) // 2
        gap = 2 if h >= 30 else 1
        top = 8 if h < 30 else 9
        # a calm panel behind the menu: the falling letters stay outside it
        for yy in range(top - 1, min(h - 2, top + len(self.main) * gap + 7)):
            put(win, yy, max(0, x - 2), " " * min(w, bw + 4), A("text"))
        for n, item in enumerate(self.main):
            y = top + n * gap
            sel = n == self.i
            icon = self.ICONS[item]
            label = self.label(item)
            st = ui.clip(self.status(item), bw - ui.width_of(label) - 10)
            if sel:
                put(win, y, x, " " * bw, A("sel"))
                put(win, y, x, f" ▶ {icon}  {label}", A("sel"))
                put(win, y, x + bw - ui.width_of(st) - 2, st, A("sel"))
            else:
                put(win, y, x + 3, icon, A("money") if item == "continue" else A("accent"))
                put(win, y, x + 6, label, A("bright") if item == "continue" else A("text"))
                put(win, y, x + bw - ui.width_of(st) - 2, st, A("faint"))
        # bottom row: smaller things
        y = top + len(self.main) * gap + (1 if gap == 2 else 0)
        put(win, y, x + 2, "─" * (bw - 4), A("faint"))
        cells = []
        for n, item in enumerate(self.MORE):
            sel = len(self.main) + n == self.i
            txt = f" {self.label(item)} "
            cells.append((txt, A("sel") if sel else A("dim")))
        total = sum(ui.width_of(c) for c, _a in cells) + 3 * (len(cells) - 1)
        cx = (w - total) // 2
        for txt, attr in cells:
            put(win, y + 1, cx, txt, attr)
            cx += ui.width_of(txt) + 3
        # what the selected item is
        sel = self.items[self.i]
        dkey = "home.continue.d" if sel == "continue" else f"home.{sel}.d"
        dy = y + 3
        for n, line in enumerate(wrap(t(dkey), min(76, w - 6))[:2]):
            center(win, dy + n, line, A("accent"))
        if self.is_new_player():
            tip = wrap(t("home.tip_new"), min(76, w - 4))[:2]
            ty = h - 2 - len(tip)
            if ty > dy + 2:
                for n, line in enumerate(tip):
                    center(win, ty + n, line, A("good"))
        center(win, h - 2, t("home.hint"), A("dim"))
        backend = self.app.audio.backend if self.app.audio.active else "—"
        put(win, h - 1, 1, f"v{__version__} · ♪ {backend}", A("faint"))


# =========================================================== keyboard select
class KeyboardSelectScreen(Screen):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.i = 0
        self.flash: dict = {}

    def kb(self):
        return C.KEYBOARDS[self.i]

    def key(self, k, now):
        audio = self.app.audio
        if k == "LEFT":
            self.i = (self.i - 1) % len(C.KEYBOARDS)
            audio.play("select")
        elif k == "RIGHT":
            self.i = (self.i + 1) % len(C.KEYBOARDS)
            audio.play("select")
        elif k == "ESC":
            audio.play("back")
            self.app.goto(MenuScreen(self.app, "play"))
        elif k == "ENTER":
            kb = self.kb()
            if not self.app.save.is_unlocked(kb.id):
                audio.play("error")
                return
            audio.play("confirm")
            app = self.app
            app.discard_saved_run()
            seed = app.args.seed if app.args.seed is not None else random.randrange(1 << 30)
            app.run = Run(kb.id, app.typing_lang, seed=seed)
            apply_debug(app.run, app.args)
            app.goto(LoadingScreen(app, f"ANTE 1 · {t('kb.' + kb.id)}",
                                   lambda: app.goto(BlindSelectScreen(app))))
        elif len(k) == 1:
            kb = self.kb()
            base = W.strip_accents(k)
            sid = kb.start_switches.get(base)
            prof = C.SWITCH_BY_ID[sid].sound if sid else kb.sound
            audio.play_switch(prof, space=(k == " "))
            self.flash[base if k != " " else " "] = now + 0.12

    def draw(self, win, now):
        h, w = win.getmaxyx()
        kb = self.kb()
        unlocked = self.app.save.is_unlocked(kb.id)
        center(win, 1, t("kb.title").upper(), A("title"))
        dots = " ".join("●" if i == self.i else "○" for i in range(len(C.KEYBOARDS)))
        center(win, 3, dots, A("dim"))
        name = t("kb." + kb.id)
        center(win, 5, f"◀   {name}   ▶", A("bright") if unlocked else A("dim"))
        kh, kw = ui.keyboard_size()
        bw = kw + 6
        bx = (w - bw) // 2
        color = "fg_" + kb.art_color
        box(win, 7, bx, kh + 4, bw, A(color) if unlocked else A("faint"), heavy=True)
        if unlocked:
            ui.draw_keyboard(win, 9, bx + 3, kb.start_switches, self.flash, now)
        else:
            center(win, 10, "✖ " + t("kb.locked") + " ✖", A("error"))
            un = kb.unlock
            msg = t("kb.unlock_win") if un and un[0] == "win" else t("kb.unlock_ante", n=un[1] if un else 0)
            center(win, 12, msg, A("dim"))
        y = 8 + kh + 5
        for i, line in enumerate(wrap(t("kbd." + kb.id), min(60, w - 6))):
            center(win, y + i, line, A("text"))
        if unlocked:
            center(win, y + 3, "♪ " + t("kb.try"), A("faint"))
        if self.app.save.saved_run():
            center(win, h - 3, t("kb.overwrite"), A("money"))
        center(win, h - 2, t("kb.hint"), A("dim"))


# ============================================================== blind select
def blind_label(idx: int) -> str:
    return t(("blind.small", "blind.big", "blind.boss")[idx])


class BlindSelectScreen(Screen):
    music = "menu"

    def enter(self):
        super().enter()
        self.app.checkpoint("blind")

    def save_point(self):
        self.app.checkpoint("blind")

    def key(self, k, now):
        if k in ("ENTER", " "):
            self.app.audio.play("confirm")
            self.app.goto(PlayScreen(self.app))
        elif k == "ESC":
            self.app.push(PauseOverlay(self.app))

    def draw(self, win, now):
        run = self.app.run
        h, w = win.getmaxyx()
        draw_header(win, run)
        center(win, 2, f"ANTE {run.ante}/{C.FINAL_ANTE}" if not run.endless else f"ANTE {run.ante} ∞",
               A("title"))
        cw = min(24, (w - 8) // 3)
        gap = 2
        total = cw * 3 + gap * 2
        x0 = (w - total) // 2
        boss = run.boss_for(run.ante)
        ch = 11
        for i in range(3):
            x = x0 + i * (cw + gap)
            cur = i == run.blind_idx
            done = i < run.blind_idx
            color = "boss" if i == 2 else ("chips_fg" if i == 0 else "mult_fg")
            lines = [(blind_label(i).upper(), A(color))]
            if i == 2:
                lines.append((run.boss_name(boss), A("boss")))
            else:
                lines.append(("", 0))
            lines.append(("", 0))
            lines.append((t("blind.target"), A("dim")))
            lines.append((f"{run.target(i):,}", A("bright")))
            lines.append(("", 0))
            lines.append((f"{t('blind.reward')}: " + "$" * run.reward(i), A("money")))
            lines.append(("", 0))
            status = t("blind.done") if done else (t("blind.current") if cur else t("blind.next"))
            lines.append((status, A("good") if done else (A("sel") if cur else A("dim"))))
            ui.draw_card(win, 4, x, ch, cw, color, lines, selected=cur, faded=done)
        y = 4 + ch + 1
        center(win, y, "☠  " + run.boss_name(boss) + "  ☠", A("boss"))
        for j, line in enumerate(run.boss_desc_lines(boss)):
            for k2, sub in enumerate(wrap(line, w - 10)):
                center(win, y + 1 + j + k2, sub, A("text"))
        center(win, h - 2, t("blind.hint"), A("dim"))


def draw_switch_legend(win, y: int, switches: dict, max_y: int) -> None:
    """Coloured legend of installed switches, wrapped to the screen width."""
    w = win.getmaxyx()[1]
    items = [(sid, t("sw." + sid)) for sid in sorted(set(switches.values()))]
    rows, cur, cw = [], [], 0
    for sid, name in items:
        iw = ui.width_of(name) + 4
        if cur and cw + iw > w - 4:
            rows.append((cur, cw))
            cur, cw = [], 0
        cur.append((sid, name))
        cw += iw
    if cur:
        rows.append((cur, cw))
    for r, (row, rw) in enumerate(rows):
        if y + r > max_y:
            break
        x = (w - rw) // 2
        for sid, name in row:
            put(win, y + r, x, "■ ", A(ui.switch_fg(sid)))
            put(win, y + r, x + 2, name, A("dim"))
            x += ui.width_of(name) + 4


def draw_header(win, run: Run) -> None:
    h, w = win.getmaxyx()
    fill(win, 0, 0, 1, w, A("key"))
    put(win, 0, 1, "♠ KEYCAP GAMBIT", A("key") | curses.A_BOLD)
    ante = f"Ante {run.ante} ∞" if run.endless else f"Ante {run.ante}/{C.FINAL_ANTE}"
    info = f"{ante} · {t('play.round')} {run.round} · {t('kb.' + run.kb.id)}"
    center(win, 0, info, A("key"))
    money = f" ${run.money} "
    put(win, 0, w - len(money) - 1, money, A("sel"))


# ====================================================================== play
class PlayScreen(Screen):
    music = "game"

    @property
    def key_sounds(self) -> bool:
        from .workshop import keys_of, real_sound_in_game
        if self.state in ("ready", "typing") and real_sound_in_game(self.app):
            keys_of(self.app)
            return True
        return False

    def click(self, k: str, profile: str, space: bool = False) -> None:
        from .workshop import classic_switch_key
        classic_switch_key(self.app, self.app.run, k, profile, space)

    def __init__(self, app, hand: dict | None = None):
        super().__init__(app)
        run = app.run
        if not run.in_blind:
            run.start_blind()
        self.boss = run.blind_kind == "boss"
        if self.boss:
            self.music = "boss"
        self.music_scale = app.music_scale_game()
        self.flash: dict = {}
        self.state = "ready"
        self.display_score = run.score
        self.score_from = run.score
        self.score_anim_t = 0.0
        self.breakdown = None
        self.step_i = 0
        self.next_step = 0.0
        self.fast = False
        self.chips_show = 0
        self.mult_show = 0.0
        self.hand_name = ""
        self.end_reason = None
        self.paused_at = None
        self.outcome = None
        self.resume_elapsed: float | None = None
        if not (hand and self.restore_hand(hand)):
            self.new_hand()

    def restore_hand(self, hand: dict) -> bool:
        """Put back the hand that was being typed when the run was saved."""
        try:
            self.session = TypingSession.from_dict(hand["session"])
            self.display = dict(hand.get("display") or {})
            self.app.run.restore_hand_tracking(hand.get("track") or {})
        except (KeyError, TypeError, ValueError):
            return False
        elapsed = hand["session"].get("elapsed")
        self.state = "ready"
        if elapsed is not None:
            # the clock stays stopped at the saved time and runs again with your next key
            self.state = "typing"
            self.resume_elapsed = float(elapsed)
            now = time.monotonic()
            self.session.start, self.session.end = now - self.resume_elapsed, now
        self.breakdown = None
        self.hand_name = ""
        self.end_reason = None
        self.save_point()
        return True

    def save_point(self):
        hand = None
        if self.state in ("ready", "typing") and not self.session.finished:
            now = time.monotonic()
            if self.paused_at is not None and self.session.started:
                now = self.paused_at          # the time in the pause menu doesn't count
            d = self.session.to_dict(now)
            if self.resume_elapsed is not None:
                d["elapsed"] = self.resume_elapsed
            hand = {"session": d, "display": self.display, "track": self.app.run.hand_tracking()}
        self.app.checkpoint("play", hand=hand)

    def enter(self):
        super().enter()
        if self.boss:
            self.app.audio.play("boss")

    def new_hand(self):
        self.session, self.display = self.app.run.make_session()
        self.state = "ready"
        self.resume_elapsed = None
        self.breakdown = None
        self.hand_name = ""
        self.chips_show = 0
        self.mult_show = 0.0
        self.end_reason = None
        self.save_point()

    def resumed(self):
        if self.paused_at is not None and self.session.started and not self.session.finished \
                and self.resume_elapsed is None:
            self.session.start += time.monotonic() - self.paused_at
        self.paused_at = None
        self.app.audio.music(self.music, self.app.music_scale_game())

    # --------------------------------------------------------------- input
    def key(self, k, now):
        app, run, audio = self.app, self.app.run, self.app.audio
        if k == "ESC":
            self.paused_at = now
            app.push(PauseOverlay(app))
            return
        if self.state == "ready" and k == "TAB":
            if run.discard():
                audio.play("discard")
                self.new_hand()
            else:
                audio.play("error")
                app.toast(t("play.no_discards"), "error")
            return
        if self.state in ("ready", "typing"):
            self.typing_key(k, now)
            return
        if self.state == "scoring":
            if k in ("ENTER", " "):
                self.fast = True
            return
        if self.state == "result" and k in ("ENTER", " ") and now - self.result_t > 0.35:
            if self.outcome == "won":
                app.goto(CashOutScreen(app))
            elif self.outcome == "lost":
                app.goto(GameOverScreen(app))
            else:
                self.new_hand()

    def typing_key(self, k, now):
        s, run, audio = self.session, self.app.run, self.app.audio
        if self.resume_elapsed is not None:
            s.start, s.end = now - self.resume_elapsed, None
            self.resume_elapsed = None
        if k in ("BACKSPACE", "CTRL_W"):
            if s.backspace(whole_word=(k == "CTRL_W")):
                self.click("BACKSPACE", run.kb.sound)
            elif s.no_backspace and s.started:
                audio.play("error", 0.5)
            return
        if len(k) != 1:
            return
        res = s.type_char(k, now)
        if res == "ignored":
            return
        self.state = "typing"
        if k == " ":
            self.click(" ", run.kb.sound, space=True)
            self.flash[" "] = now + 0.1
        else:
            base = W.strip_accents(k)
            self.flash[base] = now + 0.12
            if res == "correct":
                ev = run.press_key(k)
                self.click(k, ev["sound"])
                if ev.get("money"):
                    audio.play("money", 0.6)
                if ev.get("broke"):
                    audio.play("shatter")
                    self.app.toast(t("play.broke", name=t("sw.glass"), k=ev["broke"].upper()), "fg_cyan")
                if ev.get("forgive"):
                    s.forgive()
            else:
                self.click(k, run.sound_for(k))
                if self.app.save["error_sound"]:
                    audio.play("error", 0.45)
        if res == "space_bad" and self.app.save["error_sound"]:
            audio.play("error", 0.45)
        if res in ("wrong", "space_bad") and s.sudden_death and not s.finished:
            self.app.toast(t("play.slip", n=s.slips_left()), "error")
        if s.finished:
            self.end_hand(now)

    # ---------------------------------------------------------------- flow
    def update(self, now):
        if self.app.overlays:
            return
        if self.state == "typing" and self.resume_elapsed is None and self.session.tick(now):
            self.end_hand(now)
        if self.state == "scoring" and now >= self.next_step:
            self.advance_step(now)
        if self.score_anim_t:
            p = min(1.0, (now - self.score_anim_t) / 0.7)
            self.display_score = int(self.score_from + (self.app.run.score - self.score_from) * p)
            if p >= 1.0:
                self.score_anim_t = 0.0

    def end_hand(self, now):
        s, run = self.session, self.app.run
        self.end_reason = s.ended_by
        if s.ended_by == "sudden":
            self.app.audio.play("error")
            self.app.toast(t("play.sudden"), "error")
        elif s.ended_by == "timeout":
            self.app.audio.play("error")
            self.app.toast(t("play.timeout"), "error")
        if run.kb.id == "typewriter":
            self.app.audio.play("bell")
        result = s.result(now)
        self.result = result
        self.score_from = run.score
        self.breakdown = run.score_hand(result, forgiven=s.forgiven)
        self.app.save.record_hand(result.wpm, self.breakdown.total, len(result.correct_words))
        self.app.checkpoint("play")
        for msg in self.breakdown.messages:
            self.app.toast(msg, "money")
        self.state = "scoring"
        self.step_i = 0
        self.fast = False
        self.next_step = now + 0.45

    def advance_step(self, now):
        bd = self.breakdown
        audio = self.app.audio
        if self.step_i < len(bd.steps):
            st = bd.steps[self.step_i]
            self.chips_show = st.chips
            self.mult_show = st.mult
            if st.kind == "base":
                self.hand_name = st.label
                audio.play("select")
            elif st.kind == "chips":
                audio.play(f"tick{min(11, self.step_i)}")
            elif st.kind == "mult":
                audio.play("mult")
            elif st.kind == "xmult":
                audio.play("xmult")
            elif st.kind == "money":
                audio.play("money")
            elif st.kind == "acc":
                audio.play("select")
            # flash keys of the switch being scored
            for sid in C.SWITCH_BY_ID:
                if st.label.startswith(t("sw." + sid)):
                    for key, s2 in self.app.run.switches.items():
                        if s2 == sid:
                            self.flash[key] = now + 0.3
            self.step_i += 1
            self.next_step = now + (0.07 if self.fast else 0.42)
            return
        # all steps shown: total
        audio.play("score")
        self.score_anim_t = now
        self.state = "result"
        self.result_t = now
        run = self.app.run
        if run.blind_beaten():
            self.outcome = "won"
            audio.play("win")
        elif run.hands_left <= 0:
            self.outcome = "lost"
            audio.play("lose")
            audio.music(None)
        else:
            self.outcome = None

    # ---------------------------------------------------------------- draw
    def draw(self, win, now):
        run = self.app.run
        h, w = win.getmaxyx()
        draw_header(win, run)
        lw = 28 if w >= 96 else 26
        self.draw_left(win, now, lw)
        x0 = lw + 2
        rw = w - x0 - 1
        self.draw_gadgets(win, 1, x0, rw, now)
        y = 6
        if self.boss:
            spec = run.boss_for(run.ante)
            text = f"☠ {run.boss_name(spec)}: " + " · ".join(run.boss_desc_lines(spec))
            lines = wrap(text, rw)[:3]
            for i, line in enumerate(lines):
                put(win, y + i, x0, line, A("boss"))
            y += len(lines)
        kh, kw = ui.keyboard_size()
        text_top = y + 2
        spacing = 2 if h >= 28 else 1
        from .workshop import game_colors, game_keyboard, game_keyboard_height
        # the keyboard gets the rows the text leaves (the score breakdown scrolls if it must)
        room = h - 2 - (text_top + 3 * spacing + 3)
        dh = game_keyboard_height(self.app, room, rw) if room > kh else None
        kb_y = h - (dh or kh) - 2
        if self.state in ("ready", "typing"):
            self.draw_live_stats(win, y + 1, x0, rw, now)
            self.draw_text(win, text_top + 1, x0 + 2, rw - 4, spacing)
        else:
            self.draw_steps(win, y + 1, x0, rw, kb_y - 1, now)
        if dh:
            game_keyboard(self.app, win, kb_y, h - 3, x0, rw,
                          game_colors(self.app, run.switches, self.flash, now, not run.switches_active()))
        elif kb_y > text_top + 3 * spacing + 2:
            ui.draw_keyboard(win, kb_y, x0 + (rw - kw) // 2, run.switches, self.flash, now,
                             dim_switches=not run.switches_active())
        # hint
        if self.state == "ready":
            hint = t("play.hint_ready", n=run.discards_left)
        elif self.state == "typing":
            hint = t("play.hint_typing")
        elif self.state == "scoring":
            hint = t("play.hint_scoring")
        elif self.outcome == "won":
            hint = t("play.hint_won")
        elif self.outcome == "lost":
            hint = t("play.hint_lost")
        else:
            hint = t("play.hint_next")
        center(win, h - 1, hint, A("dim"))

    def draw_left(self, win, now, lw):
        run = self.app.run
        h, w = win.getmaxyx()
        kind_color = "boss" if self.boss else ("chips_fg" if run.blind_idx == 0 else "mult_fg")
        box(win, 1, 0, 5, lw, A(kind_color), blind_label(run.blind_idx).upper(), A(kind_color))
        if self.boss:
            put(win, 2, 2, run.boss_name(run.boss_for(run.ante))[: lw - 4], A("boss"))
        put(win, 3, 2, f"{t('blind.target')}:", A("dim"))
        put(win, 3, lw - 2 - len(f"{run.target():,}"), f"{run.target():,}", A("bright"))
        put(win, 4, 2, f"{t('blind.reward')}:", A("dim"))
        put(win, 4, lw - 2 - run.reward(), "$" * run.reward(), A("money"))
        # score
        box(win, 6, 0, 3, lw, A("panel"), t("play.score"), A("dim"))
        sc = f"{self.display_score:,}"
        pct = min(1.0, self.display_score / max(1, run.target()))
        attr = A("good") if pct >= 1 else A("bright")
        center(win, 7, sc, attr, x0=0, width=lw)
        # hand box
        box(win, 9, 0, 5, lw, A("panel"))
        name = self.hand_name or ("· · ·" if self.state != "typing" else "")
        center(win, 10, name, A("bright"), x0=0, width=lw)
        cw = (lw - 5) // 2
        chips = f"{self.chips_show:,}" if self.chips_show else "0"
        mult = fmt_mult(self.mult_show) if self.mult_show else "0"
        put(win, 11, 1, chips.center(cw)[:cw], A("chips"))
        put(win, 12, 1, " " * cw, A("chips"))
        put(win, 11, 1 + cw, " × ", A("bright"))
        put(win, 11, 4 + cw, mult.center(cw)[:cw], A("mult"))
        put(win, 12, 4 + cw, " " * cw, A("mult"))
        put(win, 12, 1, t("play.chips").center(cw)[:cw], A("chips"))
        put(win, 12, 4 + cw, t("play.mult").center(cw)[:cw], A("mult"))
        # counters
        y = 15
        put(win, y, 1, f"{t('play.hands')}", A("dim"))
        put(win, y, lw - 4, f"{run.hands_left:>2}", A("chips_fg"))
        put(win, y + 1, 1, f"{t('play.discards')}", A("dim"))
        put(win, y + 1, lw - 4, f"{run.discards_left:>2}", A("mult_fg"))
        put(win, y + 2, 1, "$", A("dim"))
        put(win, y + 2, lw - 2 - len(str(run.money)), str(run.money), A("money"))
        if h > 22:
            put(win, y + 4, 1, f"Ante {run.ante} ∞" if run.endless else f"Ante {run.ante}/{C.FINAL_ANTE}",
                A("dim"))
            put(win, y + 5, 1, f"{t('play.round')} {run.round}", A("dim"))

    def draw_gadgets(self, win, y, x0, rw, now):
        run = self.app.run
        n = C.MAX_GADGETS
        tw = max(6, min(20, (rw - (n - 1)) // n))
        active_label = None
        if self.state == "scoring" and self.breakdown and 0 < self.step_i <= len(self.breakdown.steps):
            active_label = self.breakdown.steps[self.step_i - 1].label
        for i in range(n):
            x = x0 + i * (tw + 1)
            if i < len(run.gadgets):
                g = run.gadgets[i]
                gd = C.GADGET_BY_ID[g["id"]]
                name = t("g." + g["id"])
                hot = active_label == name
                attr = A("sel") if hot else A("gadget")
                box(win, y, x, 4, tw, attr, heavy=hot)
                label = f"{gd.icon} {name}"
                if g["id"] in ("plant", "energy"):
                    label += f" ({g['n'] * (2 if g['id'] == 'plant' else 1)})"
                for j, part in enumerate(wrap(label, tw - 2)[:2]):
                    part = ui.clip(part, tw - 2)
                    part += " " * (tw - 2 - ui.width_of(part))
                    put(win, y + 1 + j, x + 1, part, A("text") if not hot else A("sel"))
            else:
                box(win, y, x, 4, tw, A("faint"))

    def draw_live_stats(self, win, y, x0, rw, now):
        s = self.session
        wpm = int(s.live_wpm(now))
        acc = int(round(s.accuracy() * 100)) if (s.correct_keys or s.wrong_keys) else 100
        el = s.elapsed(now)
        parts = [(f"{wpm}", A("money")), (f" {t('play.wpm')}   ", A("dim")),
                 (f"{acc}%", A("accent")), (f" {t('play.acc')}   ", A("dim"))]
        tl = s.time_left(now)
        if tl is not None:
            parts.append((f"◷ {tl:4.1f}s", A("error") if tl < 6 else A("fg_yellow")))
        else:
            parts.append((f"{el:4.1f}s", A("text")))
        parts.append((f"   {s.idx}/{len(s.words)}", A("dim")))
        x = x0 + 2
        for text, attr in parts:
            put(win, y, x, text, attr)
            x += ui.width_of(text)

    def layout_lines(self, width):
        s = self.session
        lines, cur, cw = [], [], 0
        for i, word in enumerate(s.words):
            ln = max(len(word), len(s.typed[i])) + 1
            if cur and cw + ln > width:
                lines.append(cur)
                cur, cw = [], 0
            cur.append(i)
            cw += ln
        if cur:
            lines.append(cur)
        return lines

    def draw_text(self, win, y, x, width, spacing):
        s = self.session
        lines = self.layout_lines(width)
        cur_line = next((n for n, ln in enumerate(lines) if s.idx in ln), 0)
        first = max(0, cur_line - 1)
        if first + 3 > len(lines):
            first = max(0, len(lines) - 3)
        mirror, fog, ghost = self.display["mirror"], self.display["fog"], self.display["ghost"]
        for row, ln in enumerate(lines[first:first + 3]):
            cx = x
            for i in ln:
                word, typed = s.words[i], s.typed[i]
                committed = s.committed[i]
                hidden = fog and i > s.idx + 1
                cells = []  # (char, attr)
                for j, ch in enumerate(word):
                    if j < len(typed):
                        attr = A("bright") if typed[j] == ch else A("error")
                    else:
                        attr = A("dim")
                        if hidden or (ghost and i == s.idx and typed and j > len(typed)):
                            ch = "·"
                            attr = A("faint")
                    cells.append([ch, attr])
                if mirror:
                    cells.reverse()
                for ch in typed[len(word):]:
                    cells.append([ch, A("extra")])
                if committed is False:
                    for c in cells:
                        c[1] |= curses.A_UNDERLINE
                if i == s.idx and not s.finished:
                    pos = len(typed)
                    if mirror and pos < len(word):
                        pos = len(word) - 1 - pos
                    if pos < len(cells):
                        cells[pos][1] = A("caret")
                    else:
                        cells.append([" ", A("caret")])
                for ch, attr in cells:
                    put(win, y + row * spacing, cx, ch, attr)
                    cx += 1
                cx += 1

    def draw_steps(self, win, y, x0, rw, bottom, now):
        bd = self.breakdown
        if not bd:
            return
        r = self.result
        head = (f"{int(round(r.wpm))} {t('play.wpm')} · {int(round(r.accuracy * 100))}% "
                f"· {r.elapsed:.1f}s · {len(r.correct_words)}/{r.total_words}")
        put(win, y, x0 + 2, head, A("accent"))
        shown = bd.steps[: self.step_i]
        room = max(1, bottom - y - 4)
        shown = shown[-room:]
        cw = min(rw - 4, 54)
        for n, st in enumerate(shown):
            yy = y + 2 + n
            put(win, yy, x0 + 2, st.label[: cw - 12], A("text"))
            if st.kind == "base":
                val, attr = f"{st.chips} × {fmt_mult(st.mult)}", A("bright")
            elif st.kind == "chips":
                val, attr = f"+{int(st.value)}", A("chips_fg")
            elif st.kind == "mult":
                val, attr = f"+{fmt_mult(st.value)}", A("mult_fg")
            elif st.kind == "xmult":
                val, attr = f"×{st.value:.2f}".rstrip("0").rstrip("."), A("mult_fg")
            elif st.kind == "money":
                val, attr = f"+${int(st.value)}", A("money")
            elif st.kind == "acc":
                val, attr = f"×{st.value:.2f}", A("accent")
            else:
                val, attr = "✓", A("good")
            put(win, yy, x0 + 2 + cw - len(val), val, attr)
        if self.state == "result":
            yy = y + 3 + len(shown)
            total = f"{t('play.total')}:  {bd.total:,}"
            put(win, yy, x0 + 2, "─" * cw, A("panel"))
            put(win, yy + 1, x0 + 2 + cw - ui.width_of(total), total, A("money"))
            if self.outcome == "won":
                center(win, yy + 1, f"★ {t('play.won')} ★", A("good"), x0=x0, width=cw // 2 + 4)
            elif self.outcome == "lost":
                center(win, yy + 1, t("play.lost"), A("error"), x0=x0, width=cw // 2 + 4)


# ================================================================== cash out
class CashOutScreen(Screen):
    music = "shop"

    def __init__(self, app):
        super().__init__(app)
        self.lines = app.run.cash_out()
        self.shown = 0
        self.next_t = time.monotonic() + 0.4
        for kb_id in app.save.record_progress(app.run):
            app.toast(t("over.unlocked", name=t("kb." + kb_id)), "money", 4)
        app.checkpoint("shop")

    def update(self, now):
        if self.shown <= len(self.lines) and now >= self.next_t:
            self.shown += 1
            self.next_t = now + 0.35
            if self.shown <= len(self.lines):
                self.app.audio.play("coin")

    def key(self, k, now):
        if k not in ("ENTER", " "):
            return
        if self.shown <= len(self.lines):
            self.shown = len(self.lines) + 1
            return
        self.app.audio.play("confirm")
        run = self.app.run
        if run.won and not run.endless:
            self.app.goto(VictoryScreen(self.app))
        else:
            self.app.goto(ShopScreen(self.app))

    def draw(self, win, now):
        run = self.app.run
        h, w = win.getmaxyx()
        draw_header(win, run)
        bw = 46
        bx = (w - bw) // 2
        box(win, 3, bx, len(self.lines) + 7, bw, A("money"), t("cash.title"), A("money"), heavy=True)
        for i, (label, amount) in enumerate(self.lines[: self.shown]):
            put(win, 5 + i, bx + 3, label, A("text"))
            val = "$" * min(amount, 10) if amount <= 10 else f"${amount}"
            put(win, 5 + i, bx + bw - 3 - len(val), val, A("money"))
        if self.shown > len(self.lines):
            total = sum(a for _, a in self.lines)
            y = 6 + len(self.lines)
            put(win, y, bx + 3, "─" * (bw - 6), A("panel"))
            put(win, y + 1, bx + 3, t("cash.total"), A("bright"))
            put(win, y + 1, bx + bw - 3 - len(f"+${total}"), f"+${total}", A("money"))
            center(win, h - 2, t("cash.continue"), A("dim"))


# ====================================================================== shop
class ShopScreen(Screen):
    music = "shop"

    def __init__(self, app, shop: Shop | None = None):
        super().__init__(app)
        self.shop = shop or Shop(app.run)
        app.checkpoint("shop", self.shop)
        self.row = 0
        self.col = 0
        self.installing: int | None = None
        self.flash: dict = {}

    def save_point(self):
        self.app.checkpoint("shop", self.shop)

    def n_cols(self):
        return len(self.shop.items) + 2 if self.row == 0 else max(1, len(self.app.run.gadgets))

    def key(self, k, now):
        self._key(k, now)
        if k == "ENTER" or self.installing is None and len(k) == 1:
            if self.app.screen is self and self.app.run:
                self.app.checkpoint("shop", self.shop)

    def _key(self, k, now):
        app, run, audio, shop = self.app, self.app.run, self.app.audio, self.shop
        if self.installing is not None:
            self.install_key(k, now)
            return
        if k == "ESC":
            app.push(PauseOverlay(app))
            return
        if k == "LEFT":
            self.col = (self.col - 1) % self.n_cols()
            audio.play("select")
        elif k == "RIGHT":
            self.col = (self.col + 1) % self.n_cols()
            audio.play("select")
        elif k in ("UP", "DOWN"):
            self.row = 1 - self.row if run.gadgets else 0
            self.col = min(self.col, self.n_cols() - 1)
            audio.play("select")
        elif k == "ENTER":
            if self.row == 1:
                if run.gadgets:
                    name = t("g." + run.gadgets[self.col]["id"])
                    price = shop.sell(self.col)
                    audio.play("coin")
                    app.toast(t("shop.sold", name=name, n=price), "money")
                    if not run.gadgets:
                        self.row, self.col = 0, 0
                    else:
                        self.col = min(self.col, len(run.gadgets) - 1)
                return
            n = len(shop.items)
            if self.col == n:
                if shop.reroll():
                    audio.play("discard")
                else:
                    audio.play("error")
                    app.toast(t("shop.cant_afford"), "error")
            elif self.col == n + 1:
                audio.play("confirm")
                self.leave()
            else:
                status = shop.buy(self.col)
                item = shop.items[self.col]
                if status == "ok":
                    audio.play("buy")
                    if item["kind"] == "manual":
                        hand = t("hand." + item["id"])
                        app.toast(t("shop.leveled", hand=hand, n=run.hand_levels[item["id"]]), "manual")
                    else:
                        app.toast(t("shop.bought", name=self.item_name(item)), "money")
                elif status == "install":
                    audio.play("confirm")
                    self.installing = self.col
                elif status == "money":
                    audio.play("error")
                    app.toast(t("shop.cant_afford"), "error")
                elif status == "full":
                    audio.play("error")
                    app.toast(t("shop.full"), "error")
                else:
                    audio.play("error")

    def install_key(self, k, now):
        audio = self.app.audio
        if k == "ESC":
            audio.play("back")
            self.installing = None
            return
        if len(k) != 1:
            return
        key = W.strip_accents(k)
        if key not in C.ALL_KEYS:
            audio.play("error")
            return
        item = self.shop.items[self.installing]
        if self.shop.buy(self.installing, key=key) == "ok":
            audio.play("install")
            audio.play_switch(C.SWITCH_BY_ID[item["id"]].sound)
            self.flash[key] = now + 0.6
            self.app.toast(t("shop.installed", name=t("sw." + item["id"]), k=key.upper()), "money")
        self.installing = None

    def leave(self):
        app = self.app
        run = app.run
        if run.blind_idx == 0:
            app.goto(LoadingScreen(app, f"ANTE {run.ante}", lambda: app.goto(BlindSelectScreen(app))))
        else:
            app.goto(BlindSelectScreen(app))

    def item_name(self, item):
        if item["kind"] == "gadget":
            return t("g." + item["id"])
        if item["kind"] == "switch":
            return t("sw." + item["id"])
        return t("shop.manual_name", hand=t("hand." + item["id"]))

    def item_desc(self, item):
        run = self.app.run
        if item["kind"] == "gadget":
            return run.gadget_desc(item["id"])
        if item["kind"] == "switch":
            return t("swd." + item["id"])
        hid = item["id"]
        lvl = run.hand_levels[hid] + 1
        c, m, dc, dm = C.HAND_TYPES[hid]
        return t("shop.manual_desc", hand=t("hand." + hid), n=lvl, c=dc, m=fmt_mult(dm)) + \
            "  ·  " + t("handd." + hid, w=run.fast_threshold())

    def draw(self, win, now):
        run = self.app.run
        shop = self.shop
        h, w = win.getmaxyx()
        draw_header(win, run)
        center(win, 1, f"♦ {t('shop.title')} ♦", A("title"))
        n = len(shop.items)
        cw = min(16, (w - 4) // n - 1)
        x0 = (w - (cw + 1) * n) // 2
        ch = 8
        for i, item in enumerate(shop.items):
            x = x0 + i * (cw + 1)
            sel = self.row == 0 and self.col == i and self.installing is None
            kind = item["kind"]
            color = {"gadget": "gadget", "switch": "switch", "manual": "manual"}[kind]
            cat = t("shop.cat_" + kind)
            if item["sold"]:
                lines = [(cat, A("faint")), ("", 0), (t("shop.sold_out"), A("faint"))]
                ui.draw_card(win, 3, x, ch, cw, color, lines, selected=sel, faded=True)
                continue
            name = self.item_name(item)
            nl = wrap(name, cw - 2)[:3]
            lines = [(cat, A(color)), ("", 0)]
            if kind == "gadget":
                lines[1] = (C.GADGET_BY_ID[item["id"]].icon, A("bright"))
            elif kind == "switch":
                lines[1] = ("▣", A(ui.switch_fg(item["id"])))
            else:
                lines[1] = ("✎", A("manual"))
            for l in nl:
                lines.append((l, A("bright")))
            while len(lines) < ch - 3:
                lines.append(("", 0))
            afford = run.money >= item["price"]
            lines.append((f"${item['price']}", A("money") if afford else A("error")))
            ui.draw_card(win, 3, x, ch, cw, color, lines, selected=sel)
        # buttons
        by = 3 + ch + 1
        reroll = f" {t('shop.reroll', n=shop.reroll_cost)} "
        nxt = f" {t('shop.next')} "
        bx = (w - ui.width_of(reroll) - ui.width_of(nxt) - 4) // 2
        sel_r = self.row == 0 and self.col == n
        sel_n = self.row == 0 and self.col == n + 1
        put(win, by, bx, reroll, A("sel") if sel_r else A("good") | curses.A_REVERSE)
        put(win, by, bx + ui.width_of(reroll) + 4, nxt, A("sel") if sel_n else A("mult") )
        # description
        dy = by + 2
        kh, kw = ui.keyboard_size()
        if self.installing is not None:
            item = shop.items[self.installing]
            center(win, dy, t("shop.install", name=t("sw." + item["id"])), A("money"))
            put(win, dy + 1, 3, t("swd." + item["id"]), A("dim"))
            from .workshop import game_colors, game_keyboard
            if game_keyboard(self.app, win, dy + 3, h - 3, 0, w,
                             game_colors(self.app, run.switches, self.flash, now)) is None:
                ui.draw_keyboard(win, dy + 3, (w - kw) // 2, run.switches, self.flash, now, pending=item["id"])
            center(win, h - 1, t("shop.hint"), A("dim"))
            return
        if self.row == 0 and self.col < n:
            item = shop.items[self.col]
            if not item["sold"]:
                put(win, dy, 3, self.item_name(item), A("bright"))
                for i, line in enumerate(wrap(self.item_desc(item), w - 8)[:2]):
                    put(win, dy + 1 + i, 3, line, A("text"))
                st = shop.can_buy(self.col)
                if st == "ok":
                    put(win, dy + 3, 3, t("shop.buy", n=item["price"]), A("money"))
                elif st == "money":
                    put(win, dy + 3, 3, t("shop.cant_afford"), A("error"))
                elif st == "full":
                    put(win, dy + 3, 3, t("shop.full"), A("error"))
        elif self.row == 1 and run.gadgets:
            g = run.gadgets[self.col]
            put(win, dy, 3, t("g." + g["id"]), A("bright"))
            for i, line in enumerate(wrap(run.gadget_desc(g), w - 8)[:2]):
                put(win, dy + 1 + i, 3, line, A("text"))
            put(win, dy + 3, 3, t("shop.sell", n=shop.sell_price(self.col)), A("money"))
        # owned gadgets row
        gy = dy + 5
        put(win, gy, 3, t("shop.owned", n=len(run.gadgets), m=C.MAX_GADGETS), A("gadget"))
        gx = 3 + ui.width_of(t("shop.owned", n=len(run.gadgets), m=C.MAX_GADGETS)) + 2
        if not run.gadgets:
            put(win, gy, gx, t("shop.none"), A("faint"))
        for i, g in enumerate(run.gadgets):
            label = f" {C.GADGET_BY_ID[g['id']].icon} {t('g.' + g['id'])} "
            sel = self.row == 1 and self.col == i
            put(win, gy, gx, label, A("sel") if sel else A("gadget") | curses.A_REVERSE)
            gx += ui.width_of(label) + 1
        # keyboard + boss info
        ky = gy + 2
        from .workshop import game_colors, game_keyboard, game_keyboard_height
        dh = game_keyboard_height(self.app, h - 4 - ky, w - 4)
        if dh:
            game_keyboard(self.app, win, ky, ky + dh - 1, 0, w, game_colors(self.app, run.switches, self.flash, now))
            draw_switch_legend(win, ky + dh, run.switches, h - 3)
        elif ky + kh < h - 2:
            ui.draw_keyboard(win, ky, (w - kw) // 2, run.switches, self.flash, now)
            draw_switch_legend(win, ky + kh, run.switches, h - 3)
        if run.blind_idx == 2:
            spec = run.boss_for(run.ante)
            msg = t("shop.next_boss", name=run.boss_name(spec), desc=" / ".join(run.boss_desc_lines(spec)))
            center(win, h - 2, msg[: w - 2], A("boss"))
        center(win, h - 1, t("shop.hint"), A("dim"))


# ================================================================= game over
class GameOverScreen(Screen):
    music = None

    def __init__(self, app):
        super().__init__(app)
        run = app.run
        self.killer = run.boss_name(run.boss_for(run.ante)) if run.blind_kind == "boss" else \
            blind_label(run.blind_idx)
        self.new = app.end_run()

    def key(self, k, now):
        if k in ("ENTER", "ESC") and now - self.t0 > 0.6:
            self.app.audio.play("confirm")
            self.app.run = None
            self.app.goto(MenuScreen(self.app))

    def draw(self, win, now):
        run = self.app.run
        h, w = win.getmaxyx()
        center(win, 3, "☠  " + t("over.title") + "  ☠", A("error"))
        center(win, 5, t("over.reached", a=run.ante, r=run.round), A("text"))
        center(win, 6, t("over.killer", name=self.killer), A("boss"))
        draw_run_stats(win, 8, run)
        y = 15
        for kb_id in self.new:
            center(win, y, "★ " + t("over.unlocked", name=t("kb." + kb_id)) + " ★", A("money"))
            y += 1
        center(win, h - 2, t("over.continue"), A("dim"))


def draw_run_stats(win, y, run):
    st = run.stats
    acc = st["acc_sum"] / st["hands"] * 100 if st["hands"] else 0
    rows = [(t("over.best_hand"), f"{st['best_hand']:,}"),
            (t("over.best_wpm"), f"{st['best_wpm']:.0f} {t('play.wpm')}"),
            (t("over.hands"), str(st["hands"])),
            (t("over.acc"), f"{acc:.1f}%"),
            (t("over.words"), str(st["words"]))]
    w = win.getmaxyx()[1]
    bw = 44
    x = (w - bw) // 2
    for i, (label, val) in enumerate(rows):
        put(win, y + i, x, label, A("dim"))
        put(win, y + i, x + bw - ui.width_of(val), val, A("bright"))


class VictoryScreen(Screen):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        app.audio.play("fanfare")
        self.new = app.record_win()

    def key(self, k, now):
        if now - self.t0 < 0.8:
            return
        app = self.app
        if k == "ENTER":
            app.run.endless = True
            app.audio.play("confirm")
            app.goto(ShopScreen(app))
        elif k == "ESC":
            app.end_run()
            app.run = None
            app.goto(MenuScreen(app))

    def draw(self, win, now):
        run = self.app.run
        h, w = win.getmaxyx()
        ui.draw_logo(win, 2, now * 6)
        center(win, 5, "★ ★ ★  " + t("win.title") + "  ★ ★ ★", A("money"))
        center(win, 7, t("win.sub"), A("text"))
        draw_run_stats(win, 9, run)
        for i, kb_id in enumerate(self.new):
            center(win, 15 + i, "★ " + t("over.unlocked", name=t("kb." + kb_id)) + " ★", A("money"))
        for i in range(12):
            x = int((i * 37 + now * 20) % w)
            y = int((i * 13 + now * 8) % (h - 2)) + 1
            put(win, y, x, SUITS[i % 4], A(ui.RAINBOW[i % 6]))
        center(win, h - 2, t("win.endless"), A("dim"))


# ================================================================== overlays
class Overlay(Screen):
    music = None

    def enter(self):
        pass

    def frame(self, win, h_box, w_box, title, color="accent"):
        h, w = win.getmaxyx()
        y = max(1, (h - h_box) // 2)
        x = (w - w_box) // 2
        fill(win, y, x, h_box, w_box, 0)
        box(win, y, x, h_box, w_box, A(color), title, A(color), heavy=True)
        return y, x


class PauseOverlay(Overlay):
    def __init__(self, app):
        super().__init__(app)
        self.menu = Menu(["resume", "hands", "keyboard", "options", "menu", "abandon"])
        self.confirm = False

    def key(self, k, now):
        app = self.app
        if k == "ESC":
            app.audio.play("back")
            app.pop()
            return
        choice = self.menu.key(k, app.audio)
        if choice == "resume":
            app.pop()
        elif choice == "hands":
            app.push(HandsOverlay(app))
        elif choice == "keyboard":
            app.push(KeyboardOverlay(app))
        elif choice == "options":
            app.push(OptionsOverlay(app))
        elif choice == "menu":
            app.audio.play("back")
            app.save_and_leave()
        elif choice == "abandon":
            app.end_run()
            app.run = None
            app.goto(MenuScreen(app))

    def draw(self, win, now):
        y, x = self.frame(win, 16, 34, t("pause.title"))
        labels = {"resume": t("pause.resume"), "hands": t("pause.hands"),
                  "keyboard": t("pause.keyboard"), "options": t("pause.options"),
                  "menu": t("pause.menu"), "abandon": t("pause.abandon")}
        for n, item in enumerate(self.menu.items):
            label = labels[item]
            attr = A("sel") if n == self.menu.i else (A("error") if item == "abandon" else A("text"))
            put(win, y + 2 + n * 2, x + 3, f" {'▶' if n == self.menu.i else ' '} {label}".ljust(28), attr)


class HandsOverlay(Overlay):
    def key(self, k, now):
        if k in ("ESC", "ENTER"):
            self.app.audio.play("back")
            self.app.pop()

    def draw(self, win, now):
        run = self.app.run
        h, w = win.getmaxyx()
        bw = min(76, w - 2)
        y, x = self.frame(win, 16, bw, t("hands.title"), "manual")
        for i, hid in enumerate(C.HAND_ORDER):
            lvl = run.hand_levels[hid] if run else 1
            c, m = C.hand_values(hid, lvl)
            yy = y + 2 + i * 2
            put(win, yy, x + 2, f"{t('hand.' + hid)}", A("bright"))
            put(win, yy, x + 24, t("play.lvl", n=lvl), A("dim"))
            put(win, yy, x + 32, f" {c} ", A("chips"))
            put(win, yy, x + 37, "×", A("text"))
            put(win, yy, x + 39, f" {fmt_mult(m)} ", A("mult"))
            desc = t("handd." + hid, w=run.fast_threshold() if run else 60)
            put(win, yy + 1, x + 4, desc[: bw - 6], A("dim"))
        center(win, y + 14, t("back"), A("faint"), x0=x, width=bw)


class KeyboardOverlay(Overlay):
    def __init__(self, app):
        super().__init__(app)
        self.flash = {}

    def key(self, k, now):
        if k in ("ESC", "ENTER"):
            self.app.audio.play("back")
            self.app.pop()
        elif len(k) == 1:
            run = self.app.run
            from .workshop import classic_switch_key
            classic_switch_key(self.app, run, k, run.sound_for(k), space=k == " ")
            self.flash[W.strip_accents(k) if k != " " else " "] = now + 0.12

    def draw(self, win, now):
        run = self.app.run
        kh, kw = ui.keyboard_size()
        used = sorted(set(run.switches.values()))
        from . import kbdesign as KD
        from .workshop import design_in_game, design_of, game_colors
        h, w = win.getmaxyx()
        got = KD.fit(design_of(self.app), h - 8 - len(used), w - 10) if design_in_game(self.app) else None
        if got:
            kh, kw = KD.size(*got)
        bw = kw + 8
        y, x = self.frame(win, kh + 6 + len(used), bw, t("kb." + run.kb.id), "accent")
        if got:
            KD.draw(win, y + 2, x + 4, *got, game_colors(self.app, run.switches, self.flash, now))
        else:
            ui.draw_keyboard(win, y + 2, x + 4, run.switches, self.flash, now)
        for i, sid in enumerate(used):
            keys = " ".join(k.upper() for k, s in sorted(run.switches.items()) if s == sid)
            put(win, y + kh + 3 + i, x + 3, "■ ", A(ui.switch_fg(sid)))
            put(win, y + kh + 3 + i, x + 5, f"{t('sw.' + sid)}: {keys}", A("text"))


class OptionsOverlay(Overlay):
    # how your keyboard looks and sounds lives in one place: 'My keyboard'
    ITEMS = ["ui_lang", "typing_lang", "sound", "sfx_vol", "music_vol", "music_in_game", "error_sound"]

    def __init__(self, app):
        super().__init__(app)
        self.i = 0

    def key(self, k, now):
        app, save, audio = self.app, self.app.save, self.app.audio
        if k in ("ESC", "ENTER"):
            save.write()
            audio.play("back")
            app.pop()
            return
        if k == "UP":
            self.i = (self.i - 1) % len(self.ITEMS)
            audio.play("select")
            return
        if k == "DOWN":
            self.i = (self.i + 1) % len(self.ITEMS)
            audio.play("select")
            return
        if k not in ("LEFT", "RIGHT", " "):
            return
        d = -1 if k == "LEFT" else 1
        item = self.ITEMS[self.i]
        if item == "ui_lang":
            cur = UI_LANGS.index(get_lang())
            lang = UI_LANGS[(cur + d) % len(UI_LANGS)]
            set_lang(lang)
            save["ui_lang"] = lang
        elif item == "typing_lang":
            opts = [None] + W.LANGS_TYPING
            cur = opts.index(save["typing_lang"]) if save["typing_lang"] in opts else 0
            save["typing_lang"] = opts[(cur + d) % len(opts)]
            if app.run:
                app.run.typing_lang = app.typing_lang
        elif item in ("sound", "music_in_game", "error_sound"):
            save[item] = not save[item]
            if item == "sound":
                audio.set_enabled(save["sound"] and not app.args.mute)
        elif item == "kb_game":
            p = save["practice"]
            p["kb_game"] = not p.get("kb_game", True)
        elif item == "game_sound":
            p = save["practice"]
            p["game_sound"] = "game" if p.get("game_sound") == "keyboard" else "keyboard"
        elif item in ("sfx_vol", "music_vol"):
            v = round(min(1.0, max(0.0, save[item] + 0.1 * d)), 1)
            save[item] = v
            audio.sfx_vol = save["sfx_vol"]
            audio.music_vol = save["music_vol"]
        audio.play_switch(app.run.kb.sound if app.run else "blue")

    def value(self, item):
        save = self.app.save
        if item == "ui_lang":
            return NATIVE_NAMES[get_lang()]
        if item == "typing_lang":
            lang = save["typing_lang"]
            return NATIVE_NAMES[lang] if lang else t("opt.type_lang_same", lang=NATIVE_NAMES[get_lang()])
        if item in ("sound", "music_in_game", "error_sound"):
            return t("yes") if save[item] else t("no")
        if item == "kb_game":
            return t("ws.yes_design") if save["practice"].get("kb_game", True) else t("ws.no_design")
        if item == "game_sound":
            return t("ws.snd_keyboard_s") if save["practice"].get("game_sound") == "keyboard" else t("ws.snd_game")
        v = save[item]
        return "▮" * int(round(v * 10)) + "▯" * (10 - int(round(v * 10)))

    def draw(self, win, now):
        h, w = win.getmaxyx()
        bw = min(70, w - 4)
        y, x = self.frame(win, len(self.ITEMS) * 2 + 6, bw, t("opt.title"))
        labels = {"ui_lang": t("opt.ui_lang"), "typing_lang": t("opt.type_lang"),
                  "sound": t("opt.sound"), "sfx_vol": t("opt.sfx_vol"),
                  "music_vol": t("opt.music_vol"), "music_in_game": t("opt.music_game"),
                  "error_sound": t("opt.error_sound"), "kb_game": t("ws.kb_game"),
                  "game_sound": t("ws.game_sound")}
        for n, item in enumerate(self.ITEMS):
            yy = y + 2 + n * 2
            sel = n == self.i
            put(win, yy, x + 3, ("▶ " if sel else "  ") + labels[item], A("sel") if sel else A("text"))
            val = f"◀ {self.value(item)} ▶" if sel else self.value(item)
            put(win, yy, x + bw - 4 - ui.width_of(val), val, A("money") if sel else A("dim"))
        audio = self.app.audio
        b = audio.backend if audio.backend else t("opt.no_audio")
        put(win, y + len(self.ITEMS) * 2 + 2, x + 3, t("opt.backend", b=b), A("faint"))
        center(win, y + len(self.ITEMS) * 2 + 4, t("opt.hint"), A("dim"), x0=x, width=bw)


# ============================================================== stats / help
class StatsScreen(Screen):
    music = "menu"

    def key(self, k, now):
        if k in ("ESC", "ENTER"):
            self.app.audio.play("back")
            self.app.goto(MenuScreen(self.app, "stats"))

    def draw(self, win, now):
        st = self.app.save["stats"]
        h, w = win.getmaxyx()
        ui.draw_logo(win, 2, now * 2)
        center(win, 5, t("stats.title"), A("title"))
        rows = [(t("stats.runs"), st["runs"]), (t("stats.wins"), st["wins"]),
                (t("stats.best_ante"), st["best_ante"]),
                (t("stats.best_wpm"), f"{st['best_wpm']:.0f} {t('play.wpm')}"),
                (t("stats.best_hand"), f"{st['best_hand']:,}"), (t("stats.hands"), st["hands"]),
                (t("stats.words"), st["words"]),
                (t("stats.unlocked"), f"{len(self.app.save['unlocked'])}/{len(C.KEYBOARDS)}")]
        bw = 44
        x = (w - bw) // 2
        for i, (label, val) in enumerate(rows):
            put(win, 8 + i * 2, x, label, A("dim"))
            put(win, 8 + i * 2, x + bw - ui.width_of(str(val)), str(val), A("bright"))
        center(win, h - 2, t("back"), A("dim"))


class HowToScreen(Screen):
    music = "menu"
    PAGES = 9

    def __init__(self, app):
        super().__init__(app)
        self.page = 0

    def key(self, k, now):
        if k in ("ESC",):
            self.app.audio.play("back")
            self.app.goto(MenuScreen(self.app, "howto"))
        elif k in ("RIGHT", "ENTER", " "):
            self.page = (self.page + 1) % self.PAGES
            self.app.audio.play("select")
        elif k == "LEFT":
            self.page = (self.page - 1) % self.PAGES
            self.app.audio.play("select")

    def draw(self, win, now):
        h, w = win.getmaxyx()
        center(win, 1, t("howto.title"), A("title"))
        center(win, 2, " ".join("●" if i == self.page else "○" for i in range(self.PAGES)), A("dim"))
        tw = min(70, w - 6)
        x = (w - tw) // 2
        if self.page < 6:
            for i, line in enumerate(wrap(t(f"howto.{self.page + 1}"), tw)):
                put(win, 5 + i, x, line, A("text"))
            if self.page == 1:
                y = 12
                put(win, y, x, " 85 ", A("chips"))
                put(win, y, x + 5, "×", A("bright"))
                put(win, y, x + 7, " 7.2 ", A("mult"))
                put(win, y, x + 13, "× 0.92  =  563", A("bright"))
            if self.page == 3:
                ui.draw_keyboard(win, 11, (w - 41) // 2, {"e": "red", "a": "blue", "o": "panda",
                                                          "s": "glass", "n": "brown", "r": "silent"})
        elif self.page == 6:
            put(win, 4, x, t("shop.cat_switch").upper(), A("switch"))
            for i, sw in enumerate(C.SWITCHES):
                put(win, 6 + i * 2, x, "■ ", A(ui.switch_fg(sw.id)))
                put(win, 6 + i * 2, x + 2, t("sw." + sw.id), A("bright"))
                put(win, 7 + i * 2, x + 4, t("swd." + sw.id)[: tw - 4], A("dim"))
        else:
            half = (len(C.GADGETS) + 1) // 2
            chunk = C.GADGETS[:half] if self.page == 7 else C.GADGETS[half:]
            put(win, 4, x, f"{t('shop.cat_gadget').upper()} ({self.page - 6}/2)", A("gadget"))
            for i, g in enumerate(chunk):
                put(win, 6 + i * 2, x, f"{g.icon} {t('g.' + g.id)}", A("bright"))
                put(win, 7 + i * 2, x + 2, ui.clip(gadget_desc(g.id), tw - 2), A("dim"))
        center(win, h - 2, t("howto.hint"), A("dim"))


# ====================================================================== main
def apply_debug(run: Run, args) -> None:
    """Hidden flags to jump straight into a given situation while testing."""
    if args.debug_ante:
        run.ante = args.debug_ante
        run.stats["max_ante"] = run.ante
    if args.debug_boss:
        ids = args.debug_boss.split("+")
        spec = {"id": "final" if len(ids) > 1 else ids[0], "effects": ids}
        run.bosses[run.ante] = spec
        run.blind_idx = 2
    if args.debug_money:
        run.money = args.debug_money
    if args.debug_easy:
        run.target_scale = 0.0001
    for gid in filter(None, (args.debug_gadgets or "").split(",")):
        run.add_gadget(gid)
    for pair in filter(None, (args.debug_switches or "").split(",")):
        key, sid = pair.split("=")
        run.switches[key] = sid


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="keycap-gambit",
                                description="A Balatro-like typing roguelike for your terminal.")
    p.add_argument("--mute", action="store_true", help="start without sound")
    p.add_argument("--no-kitty", action="store_true",
                   help="do not use the kitty keyboard protocol (real key up/down events)")
    p.add_argument("--lang", choices=UI_LANGS, help="interface language")
    p.add_argument("--unlock-all", action="store_true", help="unlock every keyboard")
    p.add_argument("--seed", type=int, help="fixed random seed for the run")
    p.add_argument("--practice", dest="debug_screen", action="store_const", const="practice",
                   help="open the typing school (course, speed test, texts) directly")
    p.add_argument("--version", action="version", version=f"keycap-gambit {__version__}")
    p.add_argument("--debug-screen", choices=["practice", "course", "test", "text", "sound", "workshop"],
                   help=argparse.SUPPRESS)
    p.add_argument("--debug-ante", type=int, help=argparse.SUPPRESS)
    p.add_argument("--debug-boss", help=argparse.SUPPRESS)
    p.add_argument("--debug-money", type=int, help=argparse.SUPPRESS)
    p.add_argument("--debug-easy", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--debug-gadgets", help=argparse.SUPPRESS)
    p.add_argument("--debug-switches", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    locale.setlocale(locale.LC_ALL, "")
    os.environ.setdefault("ESCDELAY", "25")
    if not sys.stdout.isatty():
        print("keycap-gambit needs an interactive terminal.", file=sys.stderr)
        return 1
    try:
        curses.wrapper(lambda scr: App(scr, args).loop())
    except KeyboardInterrupt:
        pass
    finally:
        if ui.palette_changed[0]:                # give the terminal its own colours back
            sys.stdout.write("\x1b]104\x07")
            sys.stdout.flush()
    return 0
