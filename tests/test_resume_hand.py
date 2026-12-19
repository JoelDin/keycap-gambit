import unittest

from keycap_gambit.engine import Run, TypingSession


class ResumeHandTest(unittest.TestCase):
    def test_session_round_trip(self):
        s = TypingSession(["hola", "mundo", "tres"])
        for ch in "hola mun":
            s.type_char(ch, 10.0)
        d = s.to_dict(14.0)
        self.assertAlmostEqual(d["elapsed"], 4.0)
        r = TypingSession.from_dict(d)
        self.assertEqual(r.words, s.words)
        self.assertEqual(r.typed, ["hola", "mun", ""])
        self.assertEqual(r.idx, 1)
        self.assertEqual(r.committed, [True, None, None])
        self.assertEqual(r.correct_keys, s.correct_keys)
        self.assertFalse(r.started)
        r.start = 20.0 - d["elapsed"]
        for ch in "do tres":
            r.type_char(ch, 21.0)
        self.assertTrue(r.finished)
        self.assertEqual(r.result(21.0).total_words, 3)

    def test_unstarted_hand(self):
        s = TypingSession(["a", "b"], no_backspace=True, time_limit=9)
        d = s.to_dict(5.0)
        self.assertIsNone(d["elapsed"])
        r = TypingSession.from_dict(d)
        self.assertTrue(r.no_backspace)
        self.assertEqual(r.time_limit, 9)

    def test_bad_lists_are_ignored(self):
        r = TypingSession.from_dict({"words": ["x", "y"], "typed": ["x"], "idx": 7})
        self.assertEqual(r.typed, ["", ""])
        self.assertEqual(r.idx, 1)

    def test_hand_tracking(self):
        run = Run("office", "es")
        run.hand_switch_counts = {"red": 3}
        run.hand_brown_money = 2
        run.hand_broken = ["e"]
        d = run.hand_tracking()
        run2 = Run("office", "es")
        run2.restore_hand_tracking(d)
        self.assertEqual(run2.hand_switch_counts, {"red": 3})
        self.assertEqual(run2.hand_brown_money, 2)
        self.assertEqual(run2.hand_broken, ["e"])


if __name__ == "__main__":
    unittest.main()
