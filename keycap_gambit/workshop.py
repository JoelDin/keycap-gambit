"""Keyboard workshop: pick a famous keyboard or build your own (size, colours, drawing, legends),
and draw the chosen keyboard in the game and the typing school."""

from __future__ import annotations

from . import content as C
from . import kbdesign as KD
from . import keysound as KS
from . import trainer as TR
from . import ui
from .app import Screen
from .i18n import t
from .practice import _cycle, keys_of, layout_of, pack_label, prefs
from .ui import A, center, put


def design_of(app) -> KD.Design:
    return KD.design_for(prefs(app), layout_of(app))


def design_in_game(app) -> bool:
    return bool(prefs(app).get("kb_game", True))


def real_sound_in_game(app) -> bool:
    return prefs(app).get("game_sound") == "keyboard"


def game_colors(app, switches: dict, flash: dict, now: float, dim: bool = False,
                pending: bool = False) -> dict:
    """Keycap colours for the game: keys with a switch show its colour, typed keys flash."""
    layout = layout_of(app)
    out = {}
    for ch, sid in switches.items():
        code = KS.code_for(ch, layout)
        rgb = KD.SWITCH_RGB.get(C.SWITCH_BY_ID[sid].color)
        if code and rgb:
            out[code] = ("#3a3a3a", rgb[0]) if dim else rgb
    for ch, until in flash.items():
        if until > now:
            out[KS.code_for(ch, layout)] = KD.FLASH
    return out


def game_keyboard(app, win, top: int, bottom: int, x0: int, width: int, colors: dict) -> int | None:
    """Draw the player's keyboard between rows ``top`` and ``bottom`` (inclusive), bottom aligned.

    Returns the row it starts on, or None if it does not fit (the caller draws the classic one)."""
    if not design_in_game(app):
        return None
    d = design_of(app)
    got = KD.fit(d, bottom - top + 1, width, prefer_tall=True)
    if got is None:
        return None
    dd, unit, tall, art = got
    h, w = KD.size(dd, unit, tall, art)
    y = bottom - h + 1
    KD.draw(win, y, x0 + (width - w) // 2, dd, unit, tall, art, colors)
    return y


def game_keyboard_height(app, room: int, width: int) -> int | None:
    if not design_in_game(app):
        return None
    got = KD.fit(design_of(app), room, width, prefer_tall=True)
    if got is None:
        return None
    return KD.size(*got)[0]


def model_name(mid: str) -> str:
    if mid == "custom":
        return t("ws.custom")
    m = KD.FAMOUS_BY_ID[mid]
    return f"{m.name} ({m.year})" if m.year else m.name


SIZE_NAMES = {"60": "60 %", "65": "65 %", "75": "75 %", "tkl": "TKL · 80 %", "100": "100 %"}


class WorkshopScreen(Screen):
    music = "menu"
    key_sounds = True

    def __init__(self, app, back):
        super().__init__(app)
        self.back = back
        self.focus = 0
        self.flash: dict = {}
        self.held: dict = {}       # real key down (kitty) -> when
        self.keys = keys_of(app)
        p = prefs(app)
        p.setdefault("kb_model", "custom")

    def rows(self) -> list:
        p = prefs(self.app)
        out = ["kb_model"]
        if (p.get("kb_model") or "custom") == "custom":
            out += ["kb_size", "kb_theme", "kb_art"]
        return out + ["sound", "layout", "kb_game", "game_sound"]

    def value(self, row: str) -> str:
        p = prefs(self.app)
        if row == "kb_model":
            return model_name(p.get("kb_model") or "custom")
        if row == "kb_size":
            return SIZE_NAMES[p.get("kb_size") or "75"]
        if row == "kb_theme":
            return t("wst." + (p.get("kb_theme") or "gambit"))
        if row == "kb_art":
            return t("wsa." + self._art())
        if row == "layout":
            return layout_of(self.app).name
        if row == "sound":
            i = KS.info(p.get("sound"))
            return f"{pack_label(i)} · {t('sdk.' + (i.kind or 'other'))}" if i else "—"
        if row == "kb_game":
            return t("ws.yes_design") if p.get("kb_game", True) else t("ws.no_design")
        if row == "game_sound":
            if p.get("game_sound") == "keyboard":
                info = KS.info(p.get("sound"))
                return t("ws.snd_keyboard", name=info.name)
            return t("ws.snd_game")
        return ""

    def _art(self) -> str:
        p = prefs(self.app)
        theme = p.get("kb_theme") or "gambit"
        art = p.get("kb_art", KD.THEME_ART.get(theme, "none"))
        return art if art in KD.ARTS else "none"

    def change(self, row: str, d: int) -> None:
        p = prefs(self.app)
        if row == "kb_model":
            p[row] = _cycle(KD.MODEL_IDS, p.get(row) or "custom", d)
        elif row == "kb_size":
            p[row] = _cycle(KD.SIZES, p.get(row) or "75", d)
        elif row == "kb_theme":
            old = p.get(row) or "gambit"
            new = _cycle(KD.THEME_IDS, old, d)
            p[row] = new
            if self._art_was_default(old):          # the drawing follows the colours until you pick one
                p["kb_art"] = KD.THEME_ART.get(new, "none")
        elif row == "kb_art":
            p[row] = _cycle(KD.ART_IDS, self._art(), d)
        elif row == "layout":
            p["layout"] = _cycle(TR.LAYOUT_IDS, layout_of(self.app).id, d)
            keys_of(self.app)
        elif row == "sound":
            ids = [i.id for i in KS.catalogue()]
            cur = KS.info(p.get("sound"))
            if ids:
                p["sound"] = _cycle(ids, cur.id if cur else ids[0], d)
                keys_of(self.app)
                self.demo()
        elif row == "kb_game":
            p[row] = not p.get(row, True)
        elif row == "game_sound":
            p[row] = "game" if p.get(row) == "keyboard" else "keyboard"

    def demo(self) -> None:
        if self.keys.wait(0.6):
            if self.keys.live:
                self.keys.down("KeyF")
                self.keys.up("KeyF")
            else:
                self.keys.press("f")

    def _art_was_default(self, theme: str) -> bool:
        p = prefs(self.app)
        return "kb_art" not in p or p.get("kb_art") == KD.THEME_ART.get(theme)

    # ---------------------------------------------------------------- input
    def key(self, k, now):
        app = self.app
        rows = self.rows()
        self.focus = min(self.focus, len(rows) - 1)
        if k == "ESC":
            app.save.write()
            app.audio.play("back")
            app.goto(self.back(app))
            return
        if k in ("UP", "DOWN", "TAB", "BTAB"):
            d = -1 if k in ("UP", "BTAB") else 1
            self.focus = (self.focus + d) % len(rows)
            app.audio.play("select")
            return
        if k in ("LEFT", "RIGHT"):
            self.change(rows[self.focus], -1 if k == "LEFT" else 1)
            app.audio.play("select")
            return
        if k == "ENTER" and rows[self.focus] in ("kb_game", "game_sound"):
            self.change(rows[self.focus], 1)
            app.audio.play("select")
            return
        code = KS.code_for(k, layout_of(app)) if k else None
        if k == "BACKSPACE" or k == "ENTER" or (k and len(k) == 1):
            self.keys.press(k)
        if code:
            self.flash[code] = now + 0.15

    def key_event(self, ev) -> None:
        """Real key down / up (kitty): the key stays lit while it is held."""
        import time

        from . import kbproto
        if ev.kind in (kbproto.PRESS, kbproto.REPEAT):
            self.held[ev.code] = time.monotonic()
        elif ev.kind == kbproto.RELEASE:
            self.held.pop(ev.code, None)

    # ----------------------------------------------------------------- draw
    def draw(self, win, now):
        h, w = win.getmaxyx()
        center(win, 1, t("ws.title"), A("title"))
        rows = self.rows()
        self.focus = min(self.focus, len(rows) - 1)
        lw = min(78, w - 4)
        x = (w - lw) // 2
        for n, row in enumerate(rows):
            sel = n == self.focus
            yy = 3 + n
            label = t("ws." + row)
            val = self.value(row)
            put(win, yy, x, ("▶ " if sel else "  ") + label, A("sel") if sel else A("text"))
            val = f"◀ {val} ▶" if sel else val
            put(win, yy, x + lw - ui.width_of(val), ui.clip(val, lw - 24), A("money") if sel else A("dim"))
        top = 4 + len(rows)
        d = design_of(self.app)
        colors = {c: KD.FLASH for c, until in self.flash.items() if until > now}
        for c, since in list(self.held.items()):
            if now - since > 3.0:          # its release never came (focus moved away): let it go
                self.held.pop(c, None)
            else:
                colors[c] = KD.FLASH
        room = h - 2 - top
        got = KD.fit(d, room, w - 2)
        if got is None:
            center(win, top + 1, t("ws.small"), A("faint"))
        else:
            dd, unit, tall, art = got
            kh, kw = KD.size(dd, unit, tall, art)
            y = top + max(0, (room - kh) // 2)
            KD.draw(win, y, (w - kw) // 2, dd, unit, tall, art, colors)
        center(win, h - 1, ui.clip(t("ws.hint"), w - 2), A("dim"))


def classic_switch_key(app, run, k: str, profile: str, space: bool = False) -> None:
    """Typing sound in a run: the game's switch sounds, or the chosen keyboard recording."""
    if real_sound_in_game(app):
        kp = keys_of(app)
        if not kp.live:
            kp.press(" " if space else k)
        return
    app.audio.play_switch(profile, space=space)

