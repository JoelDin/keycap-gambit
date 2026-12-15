import array
import random
import unittest

from keycap_gambit import keysound as KS
from keycap_gambit import texts as T
from keycap_gambit import trainer as TR
from keycap_gambit import words as W


class LayoutTests(unittest.TestCase):
    def test_home_row_fingers(self):
        es = TR.LAYOUTS["es"]
        fingers = [es.finger(c) for c in "asdfjklñ"]
        self.assertEqual(fingers, [0, 1, 2, 3, 6, 7, 8, 9])
        self.assertEqual(es.finger(" "), TR.THUMB)

    def test_shift_uses_the_other_hand(self):
        es = TR.LAYOUTS["es"]
        self.assertEqual([s[0] for s in es.strokes("A")], ["⇧", "a"])
        self.assertEqual(es.strokes("A")[0][3], TR.PINKY_R)
        self.assertEqual(es.strokes("P")[0][3], TR.PINKY_L)

    def test_dead_keys_and_direct_accents(self):
        self.assertEqual([s[0] for s in TR.LAYOUTS["es"].strokes("á")], ["´", "a"])
        self.assertEqual([s[0] for s in TR.LAYOUTS["fr"].strokes("é")], ["é"])
        self.assertEqual([s[0] for s in TR.LAYOUTS["fr"].strokes("ê")], ["^", "e"])
        self.assertEqual([s[0] for s in TR.LAYOUTS["de"].strokes("ü")], ["ü"])

    def test_every_text_is_typeable_on_its_layout(self):
        for lang, paras in T.TEXTS.items():
            lay = TR.LAYOUTS[TR.default_layout(lang)]
            bad = {c for p in paras for c in p if not lay.strokes(c)}
            self.assertFalse(bad, f"{lang}: {bad}")


class LessonTests(unittest.TestCase):
    def test_all_lessons_generate_typeable_exercises(self):
        rng = random.Random(1)
        for lang in W.LANGS_TYPING:
            lay = TR.LAYOUTS[TR.default_layout(lang)]
            for i, les in enumerate(TR.LESSONS):
                exercises = TR.lesson_exercises(i, lay, lang, rng)
                self.assertTrue(exercises, les.id)
                for text in exercises:
                    self.assertTrue(text.strip(), (lang, les.id))
                    bad = {c for c in text if not lay.strokes(c)}
                    self.assertFalse(bad, (lang, les.id, bad))

    def test_letter_lessons_only_use_learned_keys(self):
        lay = TR.LAYOUTS["es"]
        for i, les in enumerate(TR.LESSONS):
            if les.kind != "keys":
                continue
            known = set(TR.learned_keys(i, lay)) | {" "}
            for text in TR.lesson_exercises(i, lay, "es", random.Random(i)):
                self.assertLessEqual(set(text), known, les.id)

    def test_stars(self):
        les = TR.LESSON_BY_ID["f_j"]
        self.assertEqual(TR.stars_for(les, 5, 0.85), 0)
        self.assertEqual(TR.stars_for(les, 5, 0.93), 1)
        self.assertEqual(TR.stars_for(les, les.goal2, 0.96), 2)
        self.assertEqual(TR.stars_for(les, les.goal3, 0.99), 3)
        exam = TR.LESSON_BY_ID["exam"]
        self.assertEqual(TR.stars_for(exam, exam.min_wpm - 1, 1.0), 0)

    def test_drill_only_advances_on_the_right_key(self):
        d = TR.Drill("ab")
        self.assertEqual(d.type("x", 0.0), "wrong")
        self.assertEqual(d.pos, 0)
        self.assertEqual(d.type("a", 0.5), "correct")
        self.assertEqual(d.type("b", 1.0), "done")
        self.assertTrue(d.done)
        self.assertAlmostEqual(d.accuracy(), 2 / 3)
        self.assertEqual(d.missed["a"], 1)
        res = TR.combine([d], TR.LESSONS[0])
        self.assertEqual(res.stars, 0)


class TestSessionTests(unittest.TestCase):
    def type(self, s, text, t0=0.0, dt=0.1):
        t = t0
        for ch in text:
            s.type_char(ch, t)
            t += dt
        return t

    def test_words_mode_perfect(self):
        s = TR.TestSession(["hola", "mundo"], "words")
        end = self.type(s, "hola mundo", dt=0.1)
        self.assertTrue(s.finished)
        st = s.summary(end)
        self.assertEqual(st["acc"], 100.0)
        self.assertEqual((st["correct"], st["incorrect"], st["extra"], st["missed"]), (9, 0, 0, 0))
        # 10 characters (9 letters + the space) in 0.9 s
        self.assertAlmostEqual(s.wpm(end), 10 / 5 / (0.9 / 60), places=3)

    def test_errors_extra_and_missed(self):
        s = TR.TestSession(["casa", "sol", "perro", "fin"], "words")
        self.type(s, "cosa soles perr fin")
        st = s.char_stats()
        self.assertEqual(st["incorrect"], 1)
        self.assertEqual(st["missed"], 1)
        self.assertEqual(st["extra"], 2)
        self.assertLess(s.accuracy(), 1.0)

    def test_backspace_into_wrong_word_only(self):
        s = TR.TestSession(["uno", "dos", "tres"], "words")
        self.type(s, "uno ")
        self.assertFalse(s.backspace())          # previous word was right
        self.type(s, "dis ")
        self.assertTrue(s.backspace())           # previous word was wrong: go back
        self.assertEqual(s.idx, 1)
        self.assertTrue(s.backspace(whole_word=True))
        self.assertEqual(s.typed[1], "")

    def test_time_mode_grows_and_ends(self):
        rng = random.Random(2)
        s = TR.TestSession(TR.test_words("en", 40, rng), "time", 2.0,
                           more=lambda n: TR.test_words("en", n, rng))
        t = 0.0
        while not s.finished and t < 5:
            word = s.words[s.idx]
            for ch in word + " ":
                s.type_char(ch, t)
                t += 0.02
                if s.tick(t):
                    break
        self.assertTrue(s.finished)
        self.assertEqual(s.elapsed(10), 2.0)
        self.assertGreater(len(s.words), 40)
        wpm, raw, err = s.per_second(10)
        self.assertEqual(len(wpm), 2)
        self.assertGreater(s.consistency(10), 0)

    def test_stop_ignores_idle_time(self):
        s = TR.TestSession(["a", "b", "c"], "zen")
        self.type(s, "a b", t0=1.0, dt=0.5)
        s.stop(30.0)
        self.assertAlmostEqual(s.elapsed(30.0), 1.0)


class TextTests(unittest.TestCase):
    def test_transform_plain_letters(self):
        out = TR.transform("¿Qué tal, Señor? L'eau está bien.".split(), caps=False, punct=False,
                           accents=False)
        self.assertEqual(out, ["que", "tal", "señor", "l", "eau", "esta", "bien"])

    def test_stream_is_endless(self):
        s = TR.TextStream("gl", random.Random(3))
        self.assertEqual(len(s.take(2000)), 2000)

    def test_punctuated_test_words(self):
        words = TR.test_words("es", 60, random.Random(4), punct=True)
        self.assertTrue(words[0][0].isupper() or words[0][0] in "¿¡")
        self.assertTrue(any(w[-1] in ".?!" for w in words))


class KeySoundTests(unittest.TestCase):
    def test_every_builtin_pack_loads(self):
        cat = [i for i in KS.catalogue(refresh=True) if i.source != "user"]
        self.assertGreaterEqual(len(cat), 45)
        self.assertEqual(len({i.id for i in cat}), len(cat))
        for i in cat:
            self.assertIn(i.source, KS.SOURCES)
            pack = KS.load(i)
            for code in KS.CODES:
                press, release, at = pack.keys[code]
                self.assertGreater(len(press), KS.RATE // 100, (i.id, code))
                self.assertLessEqual(len(press), KS.RATE * 0.17, (i.id, code))
                self.assertTrue(release is None or at > 0)
            # the hit is at the very start of the clip: no silence before it
            press = pack.keys["KeyF"][0]
            peak = max(map(abs, press))
            onset = next(n for n, v in enumerate(press) if abs(v) > peak * 0.2)
            self.assertLess(onset, KS.RATE * 0.004, i.id)

    def test_default_pack_exists(self):
        self.assertEqual(KS.info(None).id, KS.DEFAULT)
        self.assertEqual(KS.info("nope").id, KS.DEFAULT)

    def test_modes_variants_and_tone(self):
        pack = KS.load(KS.info("mv-mx-brown-pbt"))
        p, r, at = pack.clip("KeyA", "full")
        self.assertTrue(r is not None and at > 0)
        self.assertIsNone(pack.clip("KeyA", "press")[1])
        self.assertIs(pack.clip("KeyA", "release")[0], r)
        hi, lo = pack.part("KeyA", 0, 2), pack.part("KeyA", 0, 1)
        self.assertLess(len(hi), len(p))          # higher pitch = shorter
        self.assertGreater(len(lo), len(p))
        deep = pack.toned("deep")
        self.assertEqual(len(deep.keys["KeyA"][0]), len(p))
        self.assertNotEqual(list(deep.keys["KeyA"][0][:200]), list(p[:200]))

    def test_codes_follow_the_layout(self):
        es, fr = TR.LAYOUTS["es"], TR.LAYOUTS["fr"]
        self.assertEqual(KS.code_for(" ", es), "Space")
        self.assertEqual(KS.code_for("\n"), "Enter")
        self.assertEqual(KS.code_for("BACKSPACE", es), "Backspace")
        self.assertEqual(KS.code_for("Q", es), "KeyQ")
        self.assertEqual(KS.code_for("ñ", es), "Semicolon")
        self.assertEqual(KS.code_for("a", fr), "KeyQ")      # AZERTY
        self.assertEqual(KS.code_for("á", es), "KeyA")      # dead key + a: the last stroke

    def test_stereo_position(self):
        self.assertLess(KS.key_x("KeyQ"), KS.key_x("KeyP"))
        self.assertLess(KS.key_x("KeyA"), 0.3)
        self.assertGreater(KS.key_x("Enter"), 0.8)

    def test_mechvibes_v1_pack(self):
        import json
        import os
        import tempfile
        import wave
        d = tempfile.mkdtemp()
        with wave.open(os.path.join(d, "sound.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            frames = array.array("h", [0] * 22050)
            for k in range(0, 22050, 2205):
                for j in range(300):
                    frames[k + j] = int(12000 * (1 - j / 300)) * (1 if j % 2 else -1)
            w.writeframes(frames.tobytes())
        cfg = {"id": "t", "name": "Test pack", "key_define_type": "single", "sound": "sound.wav",
               "defines": {"30": [100, 60], "57": [200, 60], "16": [300, 60]}}
        with open(os.path.join(d, "config.json"), "w") as f:
            json.dump(cfg, f)
        pack = KS.Pack(KS.convert_mechvibes(d)["keys"])
        self.assertTrue(len(pack.keys["KeyA"][0]) > 100)
        self.assertIs(pack.keys["KeyS"], pack.keys["KeyA"])      # missing key borrows a neighbour


class _FakeAudio:
    enabled = True
    sfx_vol = 0.8


class KeyPlayerTests(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        os.environ["KG_KEYS_DUMP"] = os.path.join(tempfile.mkdtemp(), "k.wav")
        self.kp = KS.KeyPlayer(_FakeAudio())
        self.kp.select("mv-eg-oreo", "full", TR.LAYOUTS["es"])
        self.assertTrue(self.kp.wait(3))
        self.kp.mixer._running = False             # we look at the voices ourselves
        self.kp.mixer._thread.join(1)

    def tearDown(self):
        import os
        self.kp.close()
        os.environ.pop("KG_KEYS_DUMP", None)

    def voices(self):
        return [v for v in self.kp.mixer._voices if v.pos < (1 << 39)]

    def test_typing_plays_press_and_release(self):
        self.kp.press("a")
        tags = [v.tag[0] for v in self.voices()]
        self.assertEqual(sorted(tags), ["p", "r"])

    def test_auto_repeat_is_quiet(self):
        import time
        self.kp.press("a")
        for _ in range(30):                         # holding the key: 30 repeats, 33 ms apart
            self.kp._last_t = time.monotonic() - 0.033
            self.kp.press("a")
        presses = [v for v in self.voices() if v.tag[0] in ("p", "maybe")]
        releases = [v for v in self.voices() if v.tag[0] == "r" and not v.fade]
        self.assertEqual(len(presses), 1)
        self.assertLessEqual(len(releases), 2)

    def test_live_events(self):
        self.kp.live = True
        self.kp.press("a")                          # typed text makes no sound in live mode
        self.assertEqual(self.voices(), [])
        self.kp.down("KeyA")
        self.assertEqual([v.tag for v in self.voices()], [("p", "KeyA")])
        self.kp.up("KeyA")
        self.assertIn(("r", "KeyA"), [v.tag for v in self.voices()])
        self.assertEqual(self.kp.held, {})

    def test_mixer_never_clips_and_pans(self):
        from keycap_gambit.audio import Mixer
        m = Mixer(KS.RATE, start=False, channels=2)
        m.backend = "test"
        loud = array.array("h", [30000, -30000] * 2000)
        for _ in range(12):
            m.play_pcm(loud, 1.0, pan=-1.0)
        data = array.array("h")
        data.frombytes(m._mix(256))
        self.assertLessEqual(max(map(abs, data)), 29500)
        self.assertGreater(max(map(abs, data[0::2])), max(map(abs, data[1::2])) * 5)  # left only
        m.stop(None)
        for _ in range(4):
            m._mix(256)
        self.assertEqual(m._voices, [])


class KittyProtocolTests(unittest.TestCase):
    def test_events(self):
        from keycap_gambit import kbproto as K
        p = K.Parser()
        seq = ("\x1b[97;;97u\x1b[97;1:3u\x1b[241::59;;241u\x1b[97;1:2;97u\x1b[180::39u"
               "\x1b[97;;225u\x1b[13u\x1b[27u\x1b[1;1:3A\x1b[99;5u\x1b[57441;2u\x1b[?31u\x1b[?62;22c")
        ev = p.feed(list(seq), 0)
        got = [(e.name, e.code, e.kind) for e in ev]
        self.assertEqual(got, [
            ("a", "KeyA", 1), (None, "KeyA", 3), ("ñ", "Semicolon", 1), ("a", "KeyA", 2),
            (None, "Quote", 1), ("á", "KeyA", 1), ("ENTER", "Enter", 1), ("ESC", "Escape", 1),
            ("UP", "ArrowUp", 3), ("CTRL_C", "KeyC", 1), (None, "ShiftLeft", 1)])

    def test_split_sequences_and_lone_escape(self):
        from keycap_gambit import kbproto as K
        p = K.Parser()
        self.assertEqual(p.feed(list("\x1b[97"), 1.0), [])
        self.assertEqual([e.name for e in p.feed(list(";;97u"), 1.01)], ["a"])
        self.assertEqual(p.feed(["\x1b"], 2.0), [])
        self.assertEqual([e.name for e in p.feed([], 2.3)], ["ESC"])

    def test_only_known_terminals(self):
        from keycap_gambit import kbproto as K
        self.assertTrue(K.likely_supported({"TERM": "xterm-kitty"}))
        self.assertFalse(K.likely_supported({"TERM": "xterm-kitty", "TMUX": "1"}))
        self.assertFalse(K.likely_supported({"TERM": "xterm-256color"}))


if __name__ == "__main__":
    unittest.main()
