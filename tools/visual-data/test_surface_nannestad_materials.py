import io
import json
import pathlib
import struct
import tempfile
import unittest

from PIL import Image

import nannestad_materials as nm
from surface_model_textures import inventory_model, model_chunks

POLYHAVEN = pathlib.Path(nm.POLYHAVEN)
SRC = pathlib.Path(nm.SRC)


def png_bytes(size=(64, 64), color=(120, 90, 60)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def glb_bytes(image, normal_same_image=False):
    positions = [0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0, 1]
    uvs = [0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1]
    position_data = struct.pack("<18f", *positions)
    uv_data = struct.pack("<12f", *uvs)
    binary = position_data + uv_data + image
    padding = (4 - len(binary) % 4) % 4
    binary += b"\0" * padding
    material = {"name": "test_material",
                "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}
    if normal_same_image:
        material["normalTexture"] = {"index": 0}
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
        "materials": [material],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1},
                                   "material": 0}]}],
    }
    encoded = json.dumps(doc).encode()
    encoded += b" " * ((4 - len(encoded) % 4) % 4)
    total = 12 + 8 + len(encoded) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(encoded), b"JSON") + encoded
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


class NannestadMaterialsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()

    def write(self, relative, data):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        elif isinstance(data, (dict, list)):
            path.write_text(json.dumps(data), encoding="utf-8")
        else:
            path.write_text(data, encoding="utf-8")
        return path

    def row(self, relative, digest="a" * 64, status="runtime", pinned=True,
            declared_by=(), used_by=(), asset="polyhaven/clean_asphalt", role="base_color",
            pixels=(64, 64), size=None):
        path = self.root / relative
        relative = pathlib.PurePosixPath(relative).as_posix()
        return {"path": relative, "asset": asset, "role": role, "sha256": digest,
                "bytes": size if size is not None else path.stat().st_size,
                "pixels": list(pixels), "status": status, "digest_pinned": pinned,
                "declared_by": [pathlib.PurePosixPath(d).as_posix() for d in declared_by],
                "used_by": [pathlib.PurePosixPath(u).as_posix() for u in used_by]}

    def test_file_row_digest_and_pixels_are_checked(self):
        image = self.write("textures/a.png", png_bytes())
        row = self.row("textures/a.png", digest=nm.sha256_file(image))
        self.assertEqual(nm.verify_files(self.root, {"files": [row]}), [])
        wrong = dict(row, sha256="b" * 64)
        errors = nm.verify_files(self.root, {"files": [wrong]})
        self.assertEqual(len(errors), 1)
        self.assertIn("sha256", errors[0]["reason"])
        wrong_pixels = dict(row, pixels=[32, 32])
        errors = nm.verify_files(self.root, {"files": [wrong_pixels]})
        self.assertEqual(len(errors), 1)
        self.assertIn("pixels", errors[0]["reason"])

    def test_declared_digest_must_match_the_table(self):
        image = self.write(POLYHAVEN / "a/x.jpg", png_bytes())
        digest = nm.sha256_file(image)
        self.write(POLYHAVEN / "manifest.json",
                   {"assets": {"terrain": {"maps": {"diffuse": {
                       "path": "a/x.jpg", "sha256": digest}}}}})
        self.write(POLYHAVEN / "verge.json", {})
        self.write(SRC / "explore/surfaceMaps.mjs", "export const surfaceMaps={};\n")
        self.write(SRC / "explore/frontage.mjs", "export function frontage(){}\n")
        table = {"files": [self.row(POLYHAVEN / "a/x.jpg", digest=digest,
                                    declared_by=[POLYHAVEN / "manifest.json"])]}
        self.assertEqual(nm.verify_declarations(self.root, table), [])
        table["files"][0]["sha256"] = "c" * 64
        errors = nm.verify_declarations(self.root, table)
        self.assertEqual(len(errors), 1)
        self.assertIn("declared", errors[0]["reason"])

    def test_unaudited_pin_is_rejected(self):
        image = self.write("materials/nannestad/y.jpg", png_bytes())
        digest = nm.sha256_file(image)
        self.write(POLYHAVEN / "manifest.json", {"assets": {}})
        self.write(POLYHAVEN / "verge.json", {})
        self.write(SRC / "explore/surfaceMaps.mjs",
                   f'export const surfaceMaps={{"y.jpg":"{digest}"}};\n')
        self.write(SRC / "explore/frontage.mjs", "")
        errors = nm.verify_declarations(self.root, {"files": []})
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["reason"], "declared texture has no audited row")

    def test_declared_but_unused_asset_is_reported(self):
        image = self.write(POLYHAVEN / "clean_asphalt/diff.jpg", png_bytes())
        digest = nm.sha256_file(image)
        self.write(POLYHAVEN / "verge.json", {"clean_asphalt": {
            "Diffuse": {"path": "clean_asphalt/diff.jpg", "sha256": digest}}})
        self.write(SRC / "explore/groundCover.mjs", "export const ground=1;\n")
        row = self.row(POLYHAVEN / "clean_asphalt/diff.jpg", digest=digest,
                       asset="polyhaven/clean_asphalt", status="declared-unused",
                       declared_by=[POLYHAVEN / "verge.json"])
        texts = nm.source_texts(self.root)
        errors, warnings = nm.verify_usage(self.root, {"files": [row]}, texts)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.write(SRC / "explore/groundCover.mjs", "const x=catalog.clean_asphalt;\n")
        texts = nm.source_texts(self.root)
        errors, _ = nm.verify_usage(self.root, {"files": [row]}, texts)
        self.assertEqual(len(errors), 1)
        self.assertIn("runtime", errors[0]["reason"])
        row["status"] = "runtime"
        row["used_by"] = [(SRC / "explore/groundCover.mjs").as_posix()]
        errors, _ = nm.verify_usage(self.root, {"files": [row]}, texts)
        self.assertEqual(errors, [])

    def test_staged_texture_must_stay_unreferenced(self):
        staged = self.write("apps/world-viewer/public/assets/materials/local/patches_a.png",
                            png_bytes())
        self.write(POLYHAVEN / "verge.json", {})
        self.write(SRC / "explore/groundCover.mjs", "export const ground=1;\n")
        row = self.row(staged.relative_to(self.root).as_posix(), status="staged-unbound",
                       pinned=False, asset="local/patches")
        texts = nm.source_texts(self.root)
        errors, _ = nm.verify_usage(self.root, {"files": [row]}, texts)
        self.assertEqual(errors, [])
        self.write(SRC / "explore/groundCover.mjs", "load('patches_a.png');\n")
        texts = nm.source_texts(self.root)
        errors, _ = nm.verify_usage(self.root, {"files": [row]}, texts)
        self.assertEqual(len(errors), 1)
        self.assertIn("referenced", errors[0]["reason"])

    def test_uv_density_of_a_unit_quad(self):
        path = self.write("models/quad.glb", glb_bytes(png_bytes((64, 64))))
        doc, binary = model_chunks(path.read_bytes())
        pixels = {image["index"]: image["pixels"]
                  for image in inventory_model(path, self.root)["images"]}
        rows = nm.uv_density(doc, binary, pixels)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["texels_per_m"], 64.0)
        self.assertEqual(rows[0]["tris"], 2)

    def test_same_image_normal_is_detected(self):
        path = self.write("models/quad.glb", glb_bytes(png_bytes(), normal_same_image=True))
        inventory = inventory_model(path, self.root)
        roles = {role["role"] for image in inventory["images"] for role in image["roles"]}
        self.assertIn("base_color", roles)
        self.assertIn("normal_gl", roles)

    def test_studies_digest_is_verified(self):
        model = self.write(nm.LANDMARKS + "/a.glb", b"not-a-real-glb")
        self.write(nm.STUDIES, {"osm:way:1": {"file": "a.glb", "sha256": nm.sha256_file(model)}})
        table = {"embedded": {"studies": {"entries": 1, "digest_verified": 1}}}
        errors, files = nm.verify_studies(self.root, table)
        self.assertEqual(errors, [])
        self.assertEqual(files, ["a.glb"])
        self.write(nm.STUDIES, {"osm:way:1": {"file": "a.glb", "sha256": "d" * 64}})
        errors, _ = nm.verify_studies(self.root, table)
        self.assertTrue(any("sha256" in error["reason"] for error in errors))


if __name__ == "__main__":
    unittest.main()
