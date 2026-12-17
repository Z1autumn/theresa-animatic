import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

import composite as c
import demo
import subtitles as s


class ProductionTests(unittest.TestCase):
    def test_timing(self):
        self.assertEqual(c.TOTAL, 888)
        self.assertEqual(len(c.BOARDS), 14)
        self.assertEqual(len(s.CUES), 16)
        self.assertTrue(all(0 <= a < b <= c.TOTAL for a, b in s.CUES))
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(s.CUES, s.CUES[1:])))
        self.assertEqual(s.CUES[2:4], [(135, 171), (171, 202)])
        self.assertEqual(s.CUES[5][0] - 234, 19)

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

    def test_demo(self):
        a, b = demo.frame(0), demo.frame(100)
        self.assertEqual(a.shape, (540, 960, 3))
        self.assertGreater(cv2.absdiff(a, b).sum(), 100000)
        self.assertEqual(demo.ease(851, 851, 876), 0)
        self.assertEqual(demo.ease(876, 851, 876), 1)

    def test_composite_synthetic(self):
        # Neutral test sheets cover every source dimension, no artwork required.
        with TemporaryDirectory() as folder:
            raw = Path(folder) / "raw"
            raw.mkdir()
            for name in c.ASSETS:
                w, h = (1536, 1024)
                if name in ("wait", "order", "dishes", "pat", "glove", "turn"):
                    w, h = 1086, 1448
                if name == "tug":
                    w, h = 1672, 941
                a = np.full((h, w, 3), 255, np.uint8)
                if name != "chef":
                    cv2.rectangle(a, (20, 20), (w - 20, h - 20), (32, 45, 51), 4)
                cv2.imencode(".png", a)[1].tofile(str(raw / (name + ".png")))
            c.configure(folder, 0)
            try:
                for n, _ in c.BOARDS:
                    self.assertEqual(c.art(n).shape, (1080, 1920, 3))
                # The held ending acquires only the heart stroke.
                self.assertFalse(np.array_equal(c.art(851), c.art(876)))
                self.assertTrue(np.array_equal(c.art(876), c.art(887)))
                self.assertTrue(np.array_equal(c.art(135), c.art(170)))
            finally:
                c.configure("assets")


if __name__ == "__main__":
    unittest.main()
