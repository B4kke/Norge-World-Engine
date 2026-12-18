import io
import json
import pathlib
import struct
import tempfile
import unittest

from PIL import Image

import surface_model_repair as repair


def png_bytes(size=(8, 8)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (90, 120, 60)).save(buffer, format="PNG")
    return buffer.getvalue()


def glb_bytes(same_image_normal=True, extra_material=False, textured=True):
    positions = [0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0, 1]
    uvs = [0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1]
    position_data = struct.pack("<18f", *positions)
    uv_data = struct.pack("<12f", *uvs)
    image = png_bytes()
    binary = position_data + uv_data + image
    binary += b"\0" * ((4 - len(binary) % 4) % 4)
    material = {"name": "wall", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}
    if same_image_normal:
        material["normalTexture"] = {"index": 0}
    materials = [material]
    if extra_material:
        materials.append({"name": "unused", "pbrMetallicRoughness": {}})
    primitive = {"attributes": {"POSITION": 0}, "material": 0}
    if textured:
        primitive["attributes"]["TEXCOORD_0"] = 1
    doc = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(position_data)},
            {"buffer": 0, "byteOffset": len(position_data), "byteLength": len(uv_data)},
            {"buffer": 0, "byteOffset": len(position_data) + len(uv_data),
             "byteLength": len(image)},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 6, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 6, "type": "VEC2"},
        ],
        "images": [{"bufferView": 2, "mimeType": "image/png"}],
        "textures": [{"source": 0}],
        "materials": materials,
        "meshes": [{"primitives": [primitive]}],
    }
    encoded = json.dumps(doc).encode()
    encoded += b" " * ((4 - len(encoded) % 4) % 4)
    total = 12 + 8 + len(encoded) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(encoded), b"JSON") + encoded
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


class RepairTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        self.models = self.root / "models"
        self.models.mkdir()
        self.output = self.root / "out"

    def test_same_image_normal_is_the_only_automatic_repair(self):
        path = self.models / "a.glb"
        path.write_bytes(glb_bytes(extra_material=True, textured=False))
        entry = repair.repair_model(path, self.models, self.output, apply=False)
        self.assertEqual(len(entry["repairs"]), 1)
        self.assertEqual(entry["repairs"][0]["action"], "drop_same_image_normal")
        findings = {review["finding"] for review in entry["reviews"]}
        self.assertIn("material is not referenced by any primitive", findings)
        self.assertIn("textured primitive without TEXCOORD_0", findings)
        self.assertFalse(self.output.exists())

    def test_apply_writes_a_copy_and_preserves_the_source(self):
        path = self.models / "nested" / "a.glb"
        path.parent.mkdir()
        original = glb_bytes()
        path.write_bytes(original)
        entry = repair.repair_model(path, self.models, self.output, apply=True)
        self.assertEqual(path.read_bytes(), original)
        target = self.output / "nested" / "a.glb"
        self.assertEqual(entry["output"], str(target))
        doc, binary, _ = repair.parse_glb(target.read_bytes())
        self.assertNotIn("normalTexture", doc["materials"][0])
        self.assertIn("baseColorTexture", doc["materials"][0]["pbrMetallicRoughness"])
        self.assertEqual(binary, repair.parse_glb(original)[1])
        self.assertEqual(entry["source_sha256"], repair.sha256(original))
        self.assertNotEqual(entry["output_sha256"], entry["source_sha256"])

    def test_clean_model_is_not_rewritten(self):
        path = self.models / "clean.glb"
        path.write_bytes(glb_bytes(same_image_normal=False))
        entry = repair.repair_model(path, self.models, self.output, apply=True)
        self.assertEqual(entry["repairs"], [])
        self.assertNotIn("output", entry)
        self.assertFalse(self.output.exists())

    def test_invalid_glb_is_reported_not_raised(self):
        path = self.models / "bad.glb"
        path.write_bytes(b"glTF" + b"\0" * 8)
        entry = repair.repair_model(path, self.models, self.output, apply=False)
        self.assertIn("error", entry)

    def test_manifest_summary(self):
        (self.models / "a.glb").write_bytes(glb_bytes())
        (self.models / "b.glb").write_bytes(glb_bytes(same_image_normal=False))
        entries = [repair.repair_model(path, self.models, self.output, False)
                   for path in sorted(self.models.glob("*.glb"))]
        self.assertEqual(sum(len(entry["repairs"]) for entry in entries), 1)


if __name__ == "__main__":
    unittest.main()
