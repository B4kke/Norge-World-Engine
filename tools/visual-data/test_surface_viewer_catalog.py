import hashlib
import tempfile
import unittest
from pathlib import Path

from surface_viewer_catalog import entry_for


class OverlayTests(unittest.TestCase):
    def test_registry_is_authoritative_even_when_file_size_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "roadlines001"
            folder.mkdir()
            item = {
                "provider": "ambientCG",
                "asset_id": "RoadLines001",
                "license": "CC0-1.0",
                "status": "processed",
                "authority": "presentation-only",
                "source_page": "https://ambientcg.com/a/RoadLines001",
                "variant_files": {},
            }
            for role in ("diffuse", "normal_gl", "normal_dx", "roughness", "displacement"):
                data = role.encode()
                (folder / (role + ".jpg")).write_bytes(data)
                item["variant_files"][f"bundle/{role}.jpg"] = {
                    "byte_size": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            maps = entry_for(root, item, 1)["maps"]
            self.assertEqual(maps["height"]["path"], "roadlines001/displacement.jpg")
            self.assertEqual(len(maps), 5)
            (folder / "diffuse.jpg").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "registry mismatch"):
                entry_for(root, item, 1)
