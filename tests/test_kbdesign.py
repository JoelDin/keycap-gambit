import unittest
from unittest import mock

from keycap_gambit import kbdesign as KD
from keycap_gambit import trainer as TR
from keycap_gambit import ui


class FakeWin:
    def __init__(self, h=60, w=160):
        self.h, self.w = h, w
        self.cells = {}

    def getmaxyx(self):
        return self.h, self.w

    def addstr(self, y, x, text, attr=0):
        for i, ch in enumerate(text):
            self.cells[(y, x + i)] = ch

    def addnstr(self, y, x, text, n, attr=0):
        self.addstr(y, x, text[:n], attr)

    def text(self):
        rows = {}
        for (y, x), ch in self.cells.items():
            rows.setdefault(y, {})[x] = ch
        return "\n".join("".join(r.get(x, " ") for x in range(self.w)).rstrip() for y, r in sorted(rows.items()))


def designs():
    for lid, layout in TR.LAYOUTS.items():
        for size in KD.SIZES:
            yield lid, KD.design_for({"kb_model": "custom", "kb_size": size, "kb_theme": "gambit"}, layout)
        for m in KD.FAMOUS:
            yield lid, KD.design_for({"kb_model": m.id}, layout)


class ShapeTests(unittest.TestCase):
    def test_keys_never_overlap_and_fit_the_board(self):
        for lid, d in designs():
            b = d.board
            rows = {}
            for k in b.keys:
                rows.setdefault(k.row, []).append(k)
                self.assertLessEqual(k.x + k.w, b.width + 1e-9, (lid, d.name, k.code))
            for keys in rows.values():
                keys.sort(key=lambda k: k.x)
                for a, c in zip(keys, keys[1:]):
                    self.assertLessEqual(a.x + a.w, c.x + 1e-9, (lid, d.name, a.code, c.code))

    def test_every_key_has_a_legend(self):
        for lid, d in designs():
            for k in d.board.keys:
                if k.code and k.code != "Space":
                    self.assertTrue(k.label, (lid, d.name, k.code))

    def test_legends_follow_the_language(self):
        es = KD.design_for({"kb_size": "75"}, TR.LAYOUTS["es"]).board
        fr = KD.design_for({"kb_size": "75"}, TR.LAYOUTS["fr"]).board
        us = KD.design_for({"kb_size": "75"}, TR.LAYOUTS["us"]).board
        lab = {id(b): {k.code: k.label for k in b.keys} for b in (es, fr, us)}
        self.assertEqual(lab[id(es)]["Semicolon"], "Ñ")
        self.assertEqual(lab[id(es)]["Backslash"], "Ç")
        self.assertEqual(lab[id(es)]["IntlBackslash"], "<")
        self.assertEqual(lab[id(fr)]["KeyQ"], "A")             # AZERTY
        self.assertNotIn("IntlBackslash", us.codes())       # ANSI: no extra key
        self.assertEqual(lab[id(us)]["Backslash"], "\\")

    def test_iso_enter_spans_two_rows(self):
        b = KD.design_for({"kb_size": "60"}, TR.LAYOUTS["es"]).board
        enters = [k for k in b.keys if k.code == "Enter"]
        self.assertEqual(len(enters), 2)
        self.assertTrue(enters[0].join)

    def test_victus_is_iso_spanish_with_numpad(self):
        b = KD.design_for({"kb_model": "victus16"}, TR.LAYOUTS["es"]).board
        codes = b.codes()
        for c in ("Numpad5", "NumpadEnter", "IntlBackslash", "Fn", "ArrowUp", "ArrowDown", "Semicolon"):
            self.assertIn(c, codes)
        iso = next(k for k in b.keys if k.code == "IntlBackslash")
        alt_gr = next(k for k in b.keys if k.code == "AltRight")
        self.assertEqual(iso.row, alt_gr.row)               # "<" sits next to AltGr

    def test_typing_school_keys_exist(self):
        for lid, layout in TR.LAYOUTS.items():
            codes = KD.design_for({"kb_size": "60"}, layout).board.codes()
            for r, row in enumerate(layout.rows):
                for c in range(len(row)):
                    self.assertIn(KD.code_at(r, c), codes, (lid, r, c))
            for code in KD.finger_colors(layout):
                self.assertIn(code, codes, (lid, code))


class DrawTests(unittest.TestCase):
    def test_draws_inside_its_size(self):
        with mock.patch.object(ui, "rgb", lambda *a, **k: 0):
            for lid, d in designs():
                for unit, tall, art in ((4, True, True), (3, False, False)):
                    win = FakeWin()
                    h, w = KD.size(d, unit, tall, art)
                    KD.draw(win, 0, 0, d, unit, tall, art, {"KeyA": KD.FLASH})
                    ys = [y for y, _ in win.cells]
                    xs = [x for _, x in win.cells]
                    self.assertLess(max(ys), h, (lid, d.name, unit, tall))
                    self.assertLess(max(xs), w, (lid, d.name, unit, tall))

    def test_legends_are_drawn(self):
        with mock.patch.object(ui, "rgb", lambda *a, **k: 0):
            win = FakeWin()
            d = KD.design_for({"kb_size": "75"}, TR.LAYOUTS["es"])
            KD.draw(win, 0, 0, d, 4, False, False)
            text = win.text()
            for s in ("Q", "Ñ", "Ç", "F12"):
                self.assertIn(s, text)

    def test_blank_keycaps_have_no_legends(self):
        with mock.patch.object(ui, "rgb", lambda *a, **k: 0):
            for prefs in ({"kb_size": "75", "kb_blank": True}, {"kb_model": KD.FAMOUS[0].id, "kb_blank": True}):
                d = KD.design_for(prefs, TR.LAYOUTS["es"])
                self.assertFalse([k.label for k in d.board.keys if k.label and not
                                  (k.code == "Escape" and d.theme.esc)], prefs)
                win = FakeWin()
                KD.draw(win, 0, 0, d, 4, False, False, {"KeyA": KD.FLASH})
                text = win.text()
                for s in ("Q", "Ñ", "F12", "ctrl"):
                    self.assertNotIn(s, text, prefs)

    def test_fit_shrinks_to_the_room(self):
        d = KD.design_for({"kb_size": "100", "kb_theme": "retro"}, TR.LAYOUTS["es"])
        big = KD.fit(d, 40, 200)
        self.assertEqual(big[1:], (4, True, True))
        small = KD.fit(d, 8, 75)
        self.assertIsNotNone(small)
        h, w = KD.size(*small)
        self.assertLessEqual(h, 8)
        self.assertLessEqual(w, 75)
        self.assertIsNone(KD.fit(d, 3, 30))


class ColourTests(unittest.TestCase):
    def test_nearest_terminal_colour(self):
        with mock.patch.object(ui.curses, "COLORS", 256, create=True):
            ui._xterm_cache.clear()
            self.assertEqual(ui.xterm_color("#ff0000"), 196)
            self.assertEqual(ui.xterm_color("#ffffff"), 231)
            self.assertEqual(ui.xterm_color(None), -1)
            self.assertIn(ui.xterm_color("#808080"), range(232, 256))
            ui._xterm_cache.clear()

    def test_every_art_uses_its_palette(self):
        for name, art in KD.ARTS.items():
            if art is None:
                continue
            for row in art.pixels:
                for ch in row:
                    self.assertTrue(ch == "." or ch in art.palette, (name, ch))
            self.assertLessEqual(len(art.pixels), 8, name)


if __name__ == "__main__":
    unittest.main()
