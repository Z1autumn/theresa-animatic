import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

import composite as c
import demo
import subtitles as s


class ProductionTests(unittest.TestCase):
    def test_bundled_art(self):
        root = Path(__file__).resolve().parent / "assets"
        c.configure(root)
        self.addCleanup(c.configure, "assets")
        for name in (*c.ASSETS, "jacket"):
            with self.subTest(sheet=name):
                self.assertEqual(c.native(name).shape[2], 3)
        # The new try-on pose should fill the right side without clipping either end.
        right = c.art(265)[:, 1030:]
        ink = np.where(right.min(axis=(1, 2)) < 160)[0]
        self.assertGreater(ink[0], 0)
        self.assertLess(ink[-1], c.H - 1)
        self.assertGreater(ink[-1] - ink[0], 1000)

    def test_timing(self):
        self.assertEqual(c.TOTAL, 888)
        self.assertEqual(len(c.BOARDS), 14)
        self.assertEqual(len(s.CUES), 16)
        self.assertTrue(all(0 <= a < b <= c.TOTAL for a, b in s.CUES))
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(s.CUES, s.CUES[1:])))
        self.assertEqual(s.CUES[2:4], [(135, 171), (171, 202)])
        self.assertEqual(s.CUES[5][0] - 234, 19)
        self.assertEqual(
            tuple(c.CUTS),
            (0, 72, 135, 171, 202, 234, 279, 499, 602, 642, 684, 745, 826),
        )
        self.assertTrue(set(c.CUTS) <= c.CHANGES)
        self.assertTrue(set(range(804, 818)) <= c.CHANGES)
        self.assertTrue(set(range(851, 877)) <= c.CHANGES)

    def test_single_pass(self):
        a = np.full((5, 9, 3), 100, np.uint8)
        b = np.full_like(a, 200)
        self.assertTrue((c.mix(a, b) == 165).all())
        with self.assertRaises(ValueError):
            c.mix(a, b[:4])

    def test_srt_roundtrip(self):
        with TemporaryDirectory() as folder:
            p = Path(folder) / "bilingual.srt"
            s.write_template(p)
            self.assertEqual(len(s._read(p)), 16)
            with self.assertRaises(FileExistsError):
                s.write_template(p)
            p.write_text("bad", encoding="utf8")
            with self.assertRaises(ValueError):
                s._read(p)

    def test_caption_preserves_ink(self):
        # A single opaque dot stands in for a label, so no fonts are needed.
        sub = s.Captions.__new__(s.Captions)
        dot = np.zeros((157, 11, 4), np.uint8)
        dot[80, 5] = 255
        sub.labels = [dot] * len(s.CUES)
        frame = np.zeros((1080, 1920, 3), np.uint8)
        sub.paint(frame, 203)  # Gap between the reminder and the dress.
        self.assertFalse(frame.any())
        sub.paint(frame, 220)
        self.assertEqual(np.count_nonzero(frame), 3)

    def test_demo(self):
        a, b = demo.frame(0), demo.frame(100)
        self.assertEqual(a.shape, (540, 960, 3))
        self.assertGreater(cv2.absdiff(a, b).sum(), 100000)
        self.assertEqual(demo.ease(851, 851, 876), 0)
        self.assertEqual(demo.ease(876, 851, 876), 1)

    def test_missing_thread(self):
        with TemporaryDirectory() as folder:
            raw = Path(folder) / "raw"
            raw.mkdir()
            for name, h, w in [("end", 1024, 1536), ("glove", 1448, 1086)]:
                a = np.full((h, w, 3), 255, np.uint8)
                # A red mark on the other pose must not count as the thread.
                a[400:405, 100:300] = (0, 0, 255)
                cv2.imencode(".png", a)[1].tofile(str(raw / (name + ".png")))
            c.configure(folder, 0)
            try:
                with self.assertRaises(ValueError):
                    c.art(826)
            finally:
                c.configure("assets")

    def test_composite_synthetic(self):
        # The two gray values distinguish the poses on each sheet.
        cuts = {
            "intro": 710,
            "wink": 768,
            "dress": 811,
            "menu": 768,
            "pat": 768,
            "end": 738,
        }
        with TemporaryDirectory() as folder:
            raw = Path(folder) / "raw"
            raw.mkdir()
            for name in c.ASSETS:
                w, h = (1536, 1024)
                if name in ("dishes", "glove"):
                    w, h = 1086, 1448
                if name == "tug":
                    w, h = 1672, 941
                a = np.full((h, w, 3), 55, np.uint8)
                if name in cuts:
                    a[:, cuts[name] :] = 155
                if name == "end":
                    a[350:356, 910:1120] = (0, 0, 255)
                cv2.imencode(".png", a)[1].tofile(str(raw / (name + ".png")))
            c.configure(folder, 0)
            try:
                for name, cut in cuts.items():
                    with self.subTest(sheet=name):
                        self.assertEqual(c.part(name, 0).shape[1], cut)
                        self.assertEqual(c.part(name, 1).shape[1], 1536 - cut)
                for n, _ in c.BOARDS:
                    self.assertEqual(c.art(n).shape, (1080, 1920, 3))
                # Each new pose appears to the right of the faded earlier one.
                for n, x, ink in [(234, 500, 0.42), (499, 650, 0.22), (642, 500, 0.49)]:
                    with self.subTest(frame=n):
                        before, after = c.art(n - 1), c.art(n)
                        self.assertEqual(before[300, x, 0], 55)
                        self.assertEqual(before[300, 1400, 0], 255)
                        self.assertEqual(after[300, x, 0], round(255 - 200 * ink))
                        self.assertEqual(after[300, 1400, 0], 155)
                # The connector reaches the synthetic thread, above the usual endpoint.
                stripe = c.art(826)[450:495, 1080]
                self.assertTrue(((stripe[:, 2] > 200) & (stripe[:, 1] < 80)).any())
                # The held ending acquires only the heart stroke.
                self.assertFalse(np.array_equal(c.art(851), c.art(876)))
                self.assertTrue(np.array_equal(c.art(876), c.art(887)))
                self.assertTrue(np.array_equal(c.art(135), c.art(170)))
            finally:
                c.configure("assets")


if __name__ == "__main__":
    unittest.main()
