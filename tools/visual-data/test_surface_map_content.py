import hashlib
import pathlib
import tempfile
import unittest

from PIL import Image

import surface_map_content as mc


class MapContentTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        (self.root / "tex").mkdir()

    def save(self, name, color, size=(16, 16)):
        path = self.root / "tex" / name
        Image.new("RGB", size, color).save(path)
        return {"path": "tex/" + name, "pixels": list(size),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size, "color_space": "linear"}

    def variant(self, role, name, color, size=(16, 16)):
        return dict(self.save(name, color, size), role=role)

    def registry(self, variants):
        return {"schema": "nwe.surface.registry.v1", "materials": {
            "surface:test:a": {"id": "surface:test:a", "variants": variants}}}

    def test_normal_like_image_is_clean(self):
        report = mc.analyze(self.registry([self.variant("normal_gl", "n.png", (128, 128, 255))]), self.root)
        self.assertEqual(report["reviews"], 0)
        self.assertEqual(report["rows"][0]["stats"]["mean_rgb"], [128, 128, 255])

    def test_color_image_used_as_normal_is_reviewed(self):
        report = mc.analyze(self.registry([self.variant("normal_gl", "n.png", (200, 40, 30))]), self.root)
        self.assertGreaterEqual(report["reviews"], 1)
        self.assertIn("normal map blue mean is low",
                      {flag["reason"] for flag in report["flags"]})

    def test_scalar_rgb_with_equal_channels_is_clean(self):
        report = mc.analyze(self.registry([self.variant("roughness", "r.png", (90, 90, 90))]), self.root)
        self.assertEqual(report["reviews"], 0)

    def test_scalar_rgb_with_different_channels_is_reviewed(self):
        report = mc.analyze(self.registry([self.variant("roughness", "r.png", (90, 20, 30))]), self.root)
        self.assertEqual(report["reviews"], 1)
        self.assertIn("channels differ", report["flags"][0]["reason"])

    def test_constant_opacity_is_reviewed(self):
        report = mc.analyze(self.registry([self.variant("opacity", "o.png", (255, 255, 255))]), self.root)
        self.assertEqual(report["reviews"], 1)
        self.assertIn("no variation", report["flags"][0]["reason"])

    def test_largest_variant_is_analyzed_once(self):
        small = self.variant("roughness", "small.png", (10, 10, 10), size=(8, 8))
        large = self.variant("roughness", "large.png", (200, 200, 200), size=(32, 32))
        report = mc.analyze(self.registry([small, large]), self.root)
        self.assertEqual(report["variants_analyzed"], 1)
        self.assertEqual(report["rows"][0]["path"], "tex/large.png")

    def test_base_color_is_not_content_analyzed(self):
        report = mc.analyze(self.registry([self.variant("base_color", "b.png", (10, 20, 30))]), self.root)
        self.assertEqual(report["variants_analyzed"], 0)


if __name__ == "__main__":
    unittest.main()
