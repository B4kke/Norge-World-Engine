import hashlib
import pathlib
import tempfile
import unittest

from PIL import Image

import surface_map_semantics as ms


class MapSemanticsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        (self.root / "tex").mkdir()

    def save(self, name, mode="RGB", size=(8, 8)):
        path = self.root / "tex" / name
        seed = sum(map(ord, name))
        if mode in ("L", "1", "I"):
            color = seed % 256
        else:
            color = tuple((seed * (index + 3)) % 256 for index in range(len(mode)))
        Image.new(mode, size, color).save(path)
        return {"path": "tex/" + name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "pixels": list(size), "bytes": path.stat().st_size}

    def variant(self, role, name, mode="RGB", size=(8, 8), space=None):
        record = self.save(name, mode, size)
        record.update({"role": role,
                       "color_space": space or ("sRGB" if role == "base_color" else "linear")})
        return record

    def registry(self, variants):
        return {"schema": "nwe.surface.registry.v1", "materials": {
            "surface:test:a": {"id": "surface:test:a", "variants": variants}}}

    def analyze(self, variants):
        return ms.analyze(self.registry(variants), self.root)

    def test_clean_material(self):
        report = self.analyze([self.variant("base_color", "base.jpg"),
                               self.variant("normal_gl", "normal.jpg"),
                               self.variant("roughness", "rough.png", "L")])
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["reviews"], 0)
        self.assertEqual(report["variants"], 3)
        self.assertEqual(report["by_role_mode"]["roughness:L"], 1)

    def test_single_channel_normal_is_an_error(self):
        report = self.analyze([self.variant("normal_gl", "normal.png", "L")])
        self.assertEqual(report["errors"], 1)
        self.assertIn("requires RGB/RGBA", report["flags"][0]["reason"])

    def test_cmyk_normal_is_rejected_and_rgb_rgba_pass(self):
        report=self.analyze([self.variant("normal_gl","cmyk.jpg","CMYK"),
                             self.variant("normal_gl","rgb.png","RGB"),
                             self.variant("normal_dx","rgba.png","RGBA")])
        self.assertEqual(report["errors"],1)
        self.assertIn("CMYK",report["flags"][0]["reason"])

    def test_single_channel_base_color_is_reviewed(self):
        report = self.analyze([self.variant("base_color", "base.png", "L")])
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["reviews"], 1)
        self.assertEqual(report["flags"][0]["reason"], "single-channel base color")

    def test_alpha_on_scalar_map_is_reviewed(self):
        report = self.analyze([self.variant("roughness", "rough.png", "RGBA")])
        self.assertEqual(report["reviews"], 1)
        self.assertIn("alpha channel", report["flags"][0]["reason"])

    def test_color_space_mismatch_is_an_error(self):
        report = self.analyze([self.variant("base_color", "base.jpg", space="linear")])
        self.assertEqual(report["errors"], 1)
        self.assertIn("color space", report["flags"][0]["reason"])

    def test_shared_base_and_normal_payload_is_an_error(self):
        record = self.save("shared.png")
        shared = dict(record, role="base_color", color_space="sRGB")
        normal = dict(record, role="normal_gl", color_space="linear")
        report = self.analyze([shared, normal])
        self.assertEqual(report["errors"], 1)
        self.assertIn("share one payload", report["flags"][0]["reason"])

    def test_recorded_pixels_must_match(self):
        record = self.save("base.jpg")
        record.update({"role": "base_color", "color_space": "sRGB", "pixels": [16, 16]})
        report = self.analyze([record])
        self.assertEqual(report["errors"], 1)
        self.assertIn("recorded pixels", report["flags"][0]["reason"])

    def test_path_escape_is_rejected(self):
        with self.assertRaises(ValueError):
            ms.check_variant(self.root, {"path": "../outside.jpg", "role": "base_color",
                                         "pixels": [8, 8], "color_space": "sRGB"})


if __name__ == "__main__":
    unittest.main()
