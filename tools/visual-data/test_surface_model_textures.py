import hashlib
import io
import json
import pathlib
import struct
import tempfile
import unittest

from PIL import Image

from surface_model_textures import KTX2, image_info, inventory_model, model_chunks, read_uri


class ModelTexturesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name).resolve()
        buf = io.BytesIO()
        Image.new("RGBA", (4, 2)).save(buf, "PNG")
        self.png = buf.getvalue()

    def model_doc(self):
        return {"asset": {"version":"2.0"},
                "images": [{"bufferView":0,"mimeType":"image/png"}],
                "buffers": [{"byteLength":len(self.png)}],
                "bufferViews": [{"buffer":0,"byteLength":len(self.png)}],
                "textures": [{"source":0}],
                "materials": [{"normalTexture":{"index":0}, "pbrMetallicRoughness":{
                    "baseColorTexture":{"index":0}, "metallicRoughnessTexture":{"index":0}}}]}

    def test_embedded_roles_channels_and_hash(self):
        def chunk(data, kind):
            data += (b" " if kind == b"JSON" else b"\0") * (-len(data) % 4)
            return struct.pack("<I4s", len(data), kind) + data
        body = chunk(json.dumps(self.model_doc()).encode(), b"JSON") + chunk(self.png, b"BIN\0")
        p = self.root / "model.glb"
        p.write_bytes(struct.pack("<4sII", b"glTF", 2, len(body)+12) + body)
        doc = inventory_model(p, self.root)
        self.assertFalse(doc["errors"])
        im = doc["images"][0]
        self.assertEqual(im["pixels"], [4, 2])
        self.assertEqual(im["sha256"], hashlib.sha256(self.png).hexdigest())
        self.assertEqual({(r["role"],r["expected_space"],r["channels"]) for r in im["roles"]},
                         {("base_color","sRGB","RGBA"), ("normal_gl","linear","RGB"),
                          ("roughness+metallic","linear","G+B")})

    def test_rejects_remote_and_escaping_uris(self):
        (self.root / "outside").symlink_to("/etc/passwd")
        for u in ("https://example.com/i.png", "%2fetc/passwd", "outside"):
            with self.subTest(uri=u), self.assertRaises(ValueError):
                read_uri(u, self.root, self.root, 1000)

    def test_reads_external_local_and_detects_wrong_mime(self):
        p = self.root / "model.gltf"
        (self.root / "img.png").write_bytes(self.png)
        data = self.model_doc()
        data["images"] = [{"uri":"img.png"}]
        p.write_text(json.dumps(data))
        self.assertEqual(inventory_model(p,self.root)["images"][0]["storage"], "external_local")
        data["images"][0]["mimeType"] = "image/jpeg"
        p.write_text(json.dumps(data))
        self.assertIn("MIME", inventory_model(p,self.root)["errors"][0]["detail"])

    def test_rejects_truncated_glb(self):
        with self.assertRaises(ValueError):
            model_chunks(b"glTF" + bytes(20))

    def test_identifies_ktx2_header(self):
        header = KTX2 + struct.pack("<4I",0,1,512,256) + bytes(52)
        self.assertEqual(image_info(header), ("image/ktx2",[512,256]))


if __name__ == "__main__":
    unittest.main()
