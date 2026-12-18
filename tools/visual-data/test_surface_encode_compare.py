import pathlib
import tempfile
import unittest

from PIL import Image

import surface_encode_compare as ec


def material(identity, category, path, pixels=(128, 128)):
    return {"id": identity, "source_id": identity.rsplit(":", 1)[-1], "category": category,
            "variants": [{"role": "base_color", "path": path, "pixels": list(pixels),
                          "sha256": "a" * 64, "bytes": 10, "color_space": "sRGB"}]}


class EncodeCompareTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        (self.root / "tex").mkdir()
        image = Image.new("RGB", (128, 128))
        pixels = image.load()
        for y in range(128):
            for x in range(128):
                pixels[x, y] = ((x * 7) % 256, (y * 11) % 256, ((x + y) * 3) % 256)
        image.save(self.root / "tex" / "a.jpg")

    def registry(self):
        return {"schema": "nwe.surface.registry.v1", "materials": {
            "surface:ambientcg:b": material("surface:ambientcg:b", "road", "tex/a.jpg"),
            "surface:ambientcg:a": material("surface:ambientcg:a", "road", "tex/a.jpg"),
            "surface:ambientcg:c": material("surface:ambientcg:c", "wood", "tex/a.jpg"),
        }}

    def test_representatives_are_deterministic_and_class_unique(self):
        chosen = ec.select_representatives(self.registry(), ("road",))
        self.assertEqual(list(chosen), ["road"])
        self.assertEqual(chosen["road"]["material"]["id"], "surface:ambientcg:a")

    def test_encodes_are_bounded_by_the_source(self):
        chosen = ec.select_representatives(self.registry(), ("road",))["road"]
        row = ec.compare_material(chosen["material"], chosen["variant"], self.root, (64, 256))
        self.assertEqual([entry["long_edge_px"] for entry in row["encodes"]], [64])
        entry = row["encodes"][0]
        self.assertGreater(entry["jpeg_bytes"], 0)
        self.assertGreater(entry["webp_bytes"], 0)
        self.assertGreater(entry["webp_ratio"], 0)
        self.assertGreater(entry["jpeg_decode_ms"], 0)
        self.assertNotIn("gpu", row)


if __name__ == "__main__":
    unittest.main()
