import hashlib
import json
import pathlib
import tempfile
import unittest

from surface_inventory import file_verified, material, safe_path, verify


class SurfaceInventoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name).resolve()
        self.data = b"synthetic fixture"
        self.receipt = {"sha256": hashlib.sha256(self.data).hexdigest(),
                        "byte_size": len(self.data)}
        (self.root / "input.zip").write_bytes(self.data)
        (self.root / "diffuse.jpg").write_bytes(self.data)
        self.row = {"provider": "ambientCG", "asset_id": "Test001", "kind": "texture",
                    "license": "CC0-1.0", "status": "processed", "category": "wood",
                    "source_page": "https://ambientcg.com/a/Test001", "path": "input.zip",
                    "variant_files": {"diffuse.jpg": dict(self.receipt, pixels=[2, 2],
                                                         color_space="sRGB")}, **self.receipt}

    def test_exports_stable_id_and_missing_maps(self):
        row = material(self.root, self.row)
        self.assertEqual(row["id"], "surface:ambientcg:test001")
        self.assertEqual(row["missing_required_maps"], ["normal_gl", "roughness"])
        self.assertIsNone(row["declared_scale_cm"])
        self.assertFalse(row["runtime_ready"])

    def test_rejects_source_tampering(self):
        (self.root / "input.zip").write_bytes(b"x" * len(self.data))
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            file_verified(self.root, "input.zip", self.receipt)

    def test_rejects_outside_paths(self):
        (self.root / "link").symlink_to("/etc/passwd")
        for p in ("../bad", "/etc/passwd", "link"):
            with self.subTest(p=p), self.assertRaises(ValueError):
                safe_path(self.root, p)

    def test_shared_original_variant_requires_consistent_receipts(self):
        self.row.pop("path")
        self.row["files"] = {"diffuse.jpg": self.receipt}
        self.assertEqual(material(self.root, self.row)["variants"][0]["sha256"],
                         self.receipt["sha256"])
        for key, value in (("sha256", "0" * 64), ("byte_size", 999)):
            with self.subTest(field=key):
                self.row["variant_files"]["diffuse.jpg"].update(self.receipt)
                self.row["variant_files"]["diffuse.jpg"][key] = value
                with self.assertRaisesRegex(ValueError, "conflicting original/variant receipt"):
                    material(self.root, self.row)

    def test_rejects_color_space_mismatch(self):
        self.row["variant_files"]["diffuse.jpg"]["color_space"] = "linear"
        with self.assertRaisesRegex(ValueError, "color space"):
            material(self.root, self.row)

    def test_does_not_treat_blocked_as_verified(self):
        (self.root / "registry.json").write_text(json.dumps({"assets": {
            "a": self.row, "b": {"kind": "texture", "status": "blocked"}}}))
        result = verify(self.root)
        self.assertEqual(len(result["materials"]), 1)
        self.assertEqual(result["rejected"]["b"]["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
