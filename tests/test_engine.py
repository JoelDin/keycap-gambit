import random
import unittest

from keycap_gambit import content as C
from keycap_gambit import words as W
from keycap_gambit.engine import Run, Shop, TypingSession, acc_penalty, speed_mult
from keycap_gambit.i18n import S, UI_LANGS, set_lang, t


def type_text(session, text, start=0.0, cps=5.0):
    now = start
    for ch in text:
        session.type_char(ch, now)
        now += 1 / cps
    return now


class TypingSessionTests(unittest.TestCase):
    def test_perfect_text_finishes_automatically(self):
        s = TypingSession(["hola", "mundo"])
        end = type_text(s, "hola mundo")
        self.assertTrue(s.finished)
        r = s.result(end)
        self.assertEqual(r.correct_words, ["hola", "mundo"])
        self.assertEqual(r.accuracy, 1.0)
        self.assertTrue(r.all_correct)
        self.assertEqual(r.wrong_keys, 0)
        self.assertGreater(r.wpm, 0)

    def test_wrong_word_and_backspace_into_previous(self):
        s = TypingSession(["casa", "perro"])
        type_text(s, "cosa ")
        self.assertEqual(s.committed[0], False)
        self.assertEqual(s.idx, 1)
        self.assertTrue(s.backspace())  # back into the wrong word
        self.assertEqual(s.idx, 0)
        for _ in range(3):
            s.backspace()
        type_text(s, "asa perro", start=5)
        self.assertTrue(s.finished)
        r = s.result(10)
        self.assertEqual(r.correct_words, ["casa", "perro"])
        self.assertLess(r.accuracy, 1.0)
        self.assertEqual(r.perfect_words, 1)

    def test_no_backspace_rule(self):
        s = TypingSession(["abc"], no_backspace=True)
        s.type_char("x", 0)
        self.assertFalse(s.backspace())
        self.assertEqual(s.typed[0], "x")

    def test_sudden_death(self):
        s = TypingSession(["abc", "def"], sudden_death=True)
        type_text(s, "abc dx")
        self.assertTrue(s.finished)
        self.assertEqual(s.ended_by, "sudden")
        self.assertEqual(s.result(3).correct_words, ["abc"])

    def test_sudden_death_with_three_slips(self):
        s = TypingSession(["abc", "def", "ghi"], sudden_death=3)
        type_text(s, "abc dxf ")
        self.assertFalse(s.finished)
        self.assertEqual(s.slips_left(), 1)
        restored = TypingSession.from_dict(s.to_dict(2.0))
        self.assertEqual(restored.slips_left(), 1)
        type_text(s, "x", start=5)
        self.assertTrue(s.finished)
        self.assertEqual(s.ended_by, "sudden")

    def test_time_limit(self):
        s = TypingSession(["abc", "def"], time_limit=5)
        s.type_char("a", 0.0)
        self.assertFalse(s.tick(4.0))
        self.assertTrue(s.tick(5.5))
        self.assertEqual(s.ended_by, "timeout")
        self.assertAlmostEqual(s.elapsed(99), 5.0)

    def test_space_on_empty_word_is_ignored(self):
        s = TypingSession(["abc", "def"])
        self.assertEqual(s.type_char(" ", 0), "ignored")
        s.type_char("a", 0)
        s.backspace()
        self.assertEqual(s.type_char(" ", 0), "ignored")

    def test_forgive(self):
        s = TypingSession(["ab"])
        s.type_char("x", 0)
        s.backspace()
        s.type_char("a", 0.1)
        s.forgive()
        s.type_char("b", 0.2)
        self.assertEqual(s.accuracy(), 1.0)

    def test_extra_chars_capped(self):
        s = TypingSession(["a", "b"])
        for _ in range(30):
            s.type_char("z", 0)
        self.assertLessEqual(len(s.typed[0]), 9)


class RunTests(unittest.TestCase):
    def setUp(self):
        set_lang("es")

    def play_hand(self, run, perfect=True, cps=7.0):
        session, _ = run.make_session()
        now = 0.0
        for wi, word in enumerate(session.words):
            text = word if perfect or wi % 3 else "x" + word[1:]
            for ch in text:
                res = session.type_char(ch, now)
                if res == "correct":
                    ev = run.press_key(ch)
                    if ev.get("forgive"):
                        session.forgive()
                now += 1 / cps
            if not session.finished:
                session.type_char(" ", now)
                now += 1 / cps
        self.assertTrue(session.finished)
        return run.score_hand(session.result(now), session.forgiven)

    def test_full_hand_scores_and_classifies(self):
        run = Run("redmech", "es", seed=1)
        run.start_blind()
        bd = self.play_hand(run)
        self.assertIn(bd.hand, ("flawless", "divine"))
        self.assertGreater(bd.total, 0)
        self.assertEqual(run.score, bd.total)
        self.assertEqual(run.hands_left, 3)
        self.assertTrue(any("Switch Rojo" in s.label for s in bd.steps))

    def test_sloppy_hand_scores_less(self):
        a = Run("office", "es", seed=2)
        a.start_blind()
        b = Run("office", "es", seed=2)
        b.start_blind()
        good = self.play_hand(a).total
        bad = self.play_hand(b, perfect=False).total
        self.assertLess(bad, good)

    def test_speed_pays_more_than_a_few_slips_cost(self):
        self.assertEqual(speed_mult(40), 1.0)
        self.assertEqual(speed_mult(70), 1.5)
        self.assertEqual(acc_penalty(0.98), 0.0)
        self.assertAlmostEqual(acc_penalty(0.90), 0.14)
        self.assertAlmostEqual(acc_penalty(0.0), 0.75)
        careful = speed_mult(45) * (1 - acc_penalty(0.99))
        bolder = speed_mult(60) * (1 - acc_penalty(0.93))
        self.assertGreater(bolder, careful * 1.1)

    def test_final_boss_never_pairs_the_harshest_rules(self):
        for seed in range(60):
            run = Run("office", "es", seed=seed)
            spec = run.boss_for(C.FINAL_ANTE)
            self.assertNotIn("perfectionist", spec["effects"])
            self.assertNotIn("mirror", spec["effects"])

    def test_ante_one_small_blind_is_beatable_by_average_typist(self):
        run = Run("office", "es", seed=3)
        run.start_blind()
        total = sum(self.play_hand(run, cps=3.5).total for _ in range(4))  # ~40 wpm
        self.assertGreaterEqual(total, run.target())

    def test_cash_out_and_advance(self):
        run = Run("office", "es", seed=4)
        run.start_blind()
        run.score = run.target()
        run.hands_left = 2
        money = run.money
        lines = run.cash_out()
        self.assertEqual(run.money, money + sum(v for _, v in lines))
        self.assertEqual(run.blind_idx, 1)
        run.blind_idx = 2
        run.cash_out()
        self.assertEqual(run.ante, 2)
        self.assertEqual(run.blind_idx, 0)

    def test_win_after_final_ante(self):
        run = Run("office", "es", seed=5)
        run.ante = C.FINAL_ANTE
        run.blind_idx = 2
        run.cash_out()
        self.assertTrue(run.won)

    def test_every_boss_generates_valid_text(self):
        for b in C.BOSSES + [None]:
            run = Run("office", "es", seed=6)
            run.ante = 8 if b is None else max(b.min_ante, 3)
            run.blind_idx = 2
            if b is not None:
                run.bosses[run.ante] = {"id": b.id, "effects": [b.id]}
            run.start_blind()
            session, display = run.make_session()
            self.assertEqual(len(session.words), 15)
            self.assertTrue(all(w and " " not in w for w in session.words), (b, session.words))
            for line in run.boss_desc_lines(run.boss_for(run.ante)):
                self.assertNotIn("{", line)

    def test_academy_contains_accents(self):
        run = Run("office", "es", seed=7)
        run.blind_idx = 2
        run.bosses[1] = {"id": "academy", "effects": ["academy"]}
        session, _ = run.make_session()
        self.assertTrue(any(W.strip_accents(c) != c for w in session.words for c in w))

    def test_thief_disables_switches(self):
        run = Run("redmech", "es", seed=8)
        run.blind_idx = 2
        run.bosses[1] = {"id": "thief", "effects": ["thief"]}
        run.press_key("e")
        self.assertEqual(run.hand_switch_counts, {})

    def test_glass_can_break(self):
        run = Run("office", "es", seed=9)
        run.switches["e"] = "glass"
        for _ in range(500):
            run.press_key("e")
            if "e" not in run.switches:
                break
        self.assertNotIn("e", run.switches)
        self.assertEqual(run.hand_broken, ["e"])

    def test_gadgets_affect_score(self):
        for gid in [g.id for g in C.GADGETS]:
            run = Run("office", "es", seed=10)
            run.add_gadget(gid)
            run.start_blind()
            bd = self.play_hand(run)
            self.assertGreaterEqual(bd.total, 0, gid)

    def test_targets_increase(self):
        prev_small = 0
        for ante in range(1, 12):
            vals = [C.target_for(ante, k) for k in ("small", "big", "boss")]
            self.assertEqual(vals, sorted(vals))
            self.assertGreater(vals[0], prev_small)
            prev_small = vals[0]


class ShopTests(unittest.TestCase):
    def test_buy_install_sell_reroll(self):
        run = Run("office", "es", seed=11)
        run.money = 100
        shop = Shop(run)
        kinds = [i["kind"] for i in shop.items]
        self.assertEqual(kinds, ["gadget", "gadget", "switch", "switch", "manual"])
        self.assertEqual(shop.buy(0), "ok")
        self.assertEqual(len(run.gadgets), 1)
        self.assertEqual(shop.buy(0), "sold")
        self.assertEqual(shop.buy(2), "install")
        self.assertEqual(shop.buy(2, key="e"), "ok")
        self.assertIn("e", run.switches)
        hid = shop.items[4]["id"]
        shop.buy(4)
        self.assertEqual(run.hand_levels[hid], 2)
        money = run.money
        price = shop.sell(0)
        self.assertEqual(run.money, money + price)
        self.assertTrue(shop.reroll())
        self.assertEqual(shop.reroll_cost, 4)

    def test_cannot_afford(self):
        run = Run("office", "es", seed=12)
        run.money = 0
        shop = Shop(run)
        self.assertEqual(shop.buy(0), "money")
        self.assertFalse(shop.reroll())


class I18nTests(unittest.TestCase):
    def test_every_string_has_all_languages(self):
        for key, vals in S.items():
            self.assertEqual(len(vals), len(UI_LANGS), key)
            self.assertTrue(all(vals), key)

    def test_content_has_translations(self):
        keys = [f"kb.{k.id}" for k in C.KEYBOARDS] + [f"kbd.{k.id}" for k in C.KEYBOARDS]
        keys += [f"sw.{s.id}" for s in C.SWITCHES] + [f"swd.{s.id}" for s in C.SWITCHES]
        keys += [f"g.{g.id}" for g in C.GADGETS] + [f"gd.{g.id}" for g in C.GADGETS]
        keys += [f"b.{b.id}" for b in C.BOSSES] + [f"bd.{b.id}" for b in C.BOSSES] + ["b.final"]
        keys += [f"hand.{h}" for h in C.HAND_TYPES] + [f"handd.{h}" for h in C.HAND_TYPES]
        keys += [f"tip.{i}" for i in range(1, 11)] + [f"howto.{i}" for i in range(1, 7)]
        keys += [f"langname.{lang}" for lang in W.LANGS_TYPING]
        for k in keys:
            self.assertIn(k, S, k)

    def test_galician_is_complete(self):
        from keycap_gambit.i18n_gl import GL
        from keycap_gambit.i18n_practice import P
        for key in S:
            self.assertTrue(key in GL or key in P, key)
        set_lang("gl")
        self.assertEqual(t("menu.new"), "Partida nova")
        set_lang("es")

    def test_format(self):
        set_lang("en")
        self.assertEqual(t("shop.reroll", n=3), "Reroll $3")
        set_lang("es")


class WordsTests(unittest.TestCase):
    def test_generators(self):
        rng = random.Random(1)
        for kind in ["normal", "tourist", "polyglot", "academy", "lefty", "coder",
                     "accountant", "grammar"]:
            for lang in W.LANGS_TYPING:
                out = W.generate(kind, lang, 15, 3, rng)
                self.assertEqual(len(out), 15)

    def test_left_hand_words(self):
        for w in W.left_hand_words():
            self.assertTrue(set(w) <= W.LEFT_HAND, w)

    def test_strip_accents(self):
        self.assertEqual(W.strip_accents("á"), "a")
        self.assertEqual(W.strip_accents("Ü"), "u")
        self.assertEqual(W.strip_accents("ñ"), "ñ")


if __name__ == "__main__":
    unittest.main()


class SaveResumeTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.path = self.tmp.name + "/save.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_and_shop_round_trip_through_save_file(self):
        from keycap_gambit.save import Save
        run = Run("bluemech", "gl", seed=21)
        run.add_gadget("energy")
        run.ante, run.blind_idx = 4, 1
        run.start_blind()
        run.score = 999
        shop = Shop(run)
        save = Save(self.path)
        save.store_run({"phase": "shop", "run": run.to_dict(), "shop": shop.to_dict()})
        snap = Save(self.path).saved_run()
        run2 = Run.from_dict(snap["run"])
        shop2 = Shop.from_dict(run2, snap["shop"])
        self.assertEqual((run2.ante, run2.blind_idx, run2.score, run2.kb.id), (4, 1, 999, "bluemech"))
        self.assertEqual(run2.gadgets, run.gadgets)
        self.assertEqual(shop2.items, shop.items)
        self.assertTrue(run2.in_blind)
        self.assertEqual(run.make_session()[0].words, run2.make_session()[0].words)

    def test_stats_are_saved_per_hand_and_runs_counted_once(self):
        from keycap_gambit.save import Save
        save = Save(self.path)
        save.record_hand(72.5, 1234, 15)
        save.write()
        st = Save(self.path)["stats"]
        self.assertEqual((st["hands"], st["words"], st["best_wpm"], st["best_hand"]), (1, 15, 72.5, 1234))
        run = Run("office", "es", seed=1)
        run.stats["max_ante"] = 5
        new = save.record_run(run, won=False)
        self.assertEqual(set(new), {"laptop", "sixty"})
        save.record_run(run, won=False, count=False)
        self.assertEqual(Save(self.path)["stats"]["runs"], 1)

    def test_clearing_saved_run(self):
        from keycap_gambit.save import Save
        save = Save(self.path)
        save.store_run({"phase": "blind", "run": Run("office", "es").to_dict(), "shop": None})
        self.assertIsNotNone(Save(self.path).saved_run())
        save.store_run(None)
        self.assertIsNone(Save(self.path).saved_run())
