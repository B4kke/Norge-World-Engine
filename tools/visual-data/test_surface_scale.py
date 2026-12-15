import pathlib
import random
import tempfile
import unittest

from PIL import Image

import surface_scale as ss


def stripes(size=256, period=32, vertical=True):
    image = Image.new("L", (size, size))
    pixels = image.load()
    for y in range(size):
        for x in range(size):
            value = 255 if ((x if vertical else y) % period) < period // 2 else 0
            pixels[x, y] = value
    return image


def checker(size=256, x_period=64, y_period=8):
    image = Image.new("L", (size, size))
    pixels = image.load()
    for y in range(size):
        for x in range(size):
            on = (x % x_period) < x_period // 2 and (y % y_period) < y_period // 2
            pixels[x, y] = 255 if on else 0
    return image


def material(source_id="Brick_Synthetic", scale=None, path="tex/brick_synthetic.jpg"):
    return {"id": "surface:ambientcg:" + source_id.lower(), "source_id": source_id,
            "declared_scale_cm": scale,
            "variants": [{"role": "base_color", "path": path, "sha256": "a" * 64,
                          "pixels": [256, 256], "bytes": 10, "color_space": "sRGB"}]}


class ScaleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()

    def save(self, image, name="tex/brick_synthetic.jpg"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)
        return path

    def test_dominant_period_of_a_stripe_profile(self):
        profile = [1.0 if i % 32 < 16 else 0.0 for i in range(256)]
        period = ss.dominant_period(profile)
        self.assertEqual(period["period_px"], 32)
        self.assertGreater(period["acf"], 0.9)

    def test_flat_profile_has_no_period(self):
        self.assertIsNone(ss.dominant_period([5.0] * 256))

    def test_declared_scale_is_never_reestimated(self):
        row = ss.analyze(material(scale=[240, 120]), self.root, 256)
        self.assertEqual(row["status"], "provider-declared")
        self.assertEqual(row["extent_m"], [2.4, 1.2])

    def test_single_axis_estimate_is_partial(self):
        self.save(stripes(vertical=True))
        row = ss.analyze(material(), self.root, 256)
        self.assertEqual(row["status"], "partial")
        self.assertIn("x", row["axes"])
        self.assertNotIn("y", row["axes"])
        axis = row["axes"]["x"]
        self.assertEqual(axis["period_px"], 32)
        self.assertEqual(axis["prior"], "brick.length")
        self.assertAlmostEqual(axis["extent_m_range"][0], 0.17 * 256 / 32, places=3)

    def test_noise_stays_unknown(self):
        generator = random.Random(3)
        image = Image.new("L", (256, 256))
        image.putdata([generator.randrange(256) for _ in range(256 * 256)])
        self.save(image)
        row = ss.analyze(material(source_id="Noise_Synthetic"), self.root, 256)
        self.assertEqual(row["status"], "unknown")
        self.assertEqual(row["axes"], {})

    def test_two_axes_that_disagree_are_not_reported_as_an_extent(self):
        self.save(checker())
        row = ss.analyze(material(), self.root, 256)
        self.assertEqual(row["status"], "partial")
        self.assertEqual(row["reason"], "x and y estimates disagree")
        self.assertNotIn("extent_m_range", row)


if __name__ == "__main__":
    unittest.main()
