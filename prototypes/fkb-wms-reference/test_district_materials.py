import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

from district_materials import add_parts, choose, group_parts, material, read_variant
from district_scene import Surface


class MaterialTests(unittest.TestCase):
    def test_registry_verification_and_color_space(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "sample/web-diffuse.jpg"
            path.parent.mkdir()
            Image.new("RGB", (8, 8)).save(path)
            raw = path.read_bytes()
            record = {
                "sha256": hashlib.sha256(raw).hexdigest(),
                "pixels": [8, 8],
                "byte_size": len(raw),
                "color_space": "sRGB",
            }
            entry = {
                "license": "CC0-1.0",
                "status": "processed",
                "asset_id": "sample",
                "authority": "presentation-only",
                "variant_files": {"sample/web-diffuse.jpg": record},
            }
            self.assertEqual(read_variant(root, entry, "diffuse")[0].size, (8, 8))
            record["color_space"] = "linear"
            with self.assertRaisesRegex(ValueError, "color space"):
                read_variant(root, entry, "diffuse")
            record["color_space"] = "sRGB"
            path.write_bytes(raw[::-1])
            with self.assertRaisesRegex(ValueError, "integrity"):
                read_variant(root, entry, "diffuse")
            entry["license"] = "unknown"
            with self.assertRaisesRegex(ValueError, "unapproved"):
                read_variant(root, entry, "diffuse")

    def test_flat_roofs_and_material_slots(self):
        style = {
            "palette": {"family": "residential"},
            "slots": {"wall": 0, "roof": 1},
            "surface": {"variant": 0},
        }
        self.assertEqual(choose(style, "house", 0), ("WoodSiding005", "bitumen"))
        self.assertEqual(choose(style, "apartments", 2), ("Bricks104", "standing-seam"))

    def test_glb_has_one_node_and_independently_switchable_parts(self):
        s = Surface()
        maps = {}
        for z, key in enumerate(["bitumen", "plaster", "details"]):
            s.add([(0, 0, z), (1, 0, z), (0, 1, z)], 0xAAAAAA, [(0, 0), (1, 0), (0, 1)], key)
            maps[key] = material(
                key,
                Image.new("RGB", (4, 4)),
                Image.new("RGB", (4, 4), (128, 128, 255)),
                Image.new("RGB", (4, 4), (120, 120, 120)),
            )
        self.assertEqual(maps["bitumen"].metallicRoughnessTexture.getpixel((0, 0)), (255, 120, 255))
        mesh = s.mesh(np.zeros(3), maps["details"])
        scene = trimesh.Scene()
        add_parts(scene, "osm:way:12", mesh, s.labels, maps)
        glb = scene.export(file_type="glb", include_normals=True, tree_postprocessor=group_parts)
        n = struct.unpack_from("<I", glb, 12)[0]
        tree = json.loads(glb[20 : 20 + n])
        self.assertEqual(tree["nodes"], [{"name": "osm:way:12", "mesh": 0}])
        parts = tree["meshes"][0]["primitives"]
        self.assertEqual([p["extras"]["nweLayer"] for p in parts], [0, 1, 2])
        for p in parts:
            self.assertIn("TEXCOORD_0", p["attributes"])
            self.assertIn("NORMAL", p["attributes"])
            self.assertIn("normalTexture", tree["materials"][p["material"]])
