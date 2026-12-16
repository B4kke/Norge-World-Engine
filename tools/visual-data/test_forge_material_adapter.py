import io
import json
import pathlib
import struct
import tempfile
import unittest
from unittest import mock

from PIL import Image
import rfc8785

import forge_material_adapter as fma


def image_bytes(fmt, size=(8, 8), color=(120, 90, 60)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


def variant(path, payload, pixels, space):
    import hashlib
    return {"path": path, "sha256": hashlib.sha256(payload).hexdigest(),
            "pixels": list(pixels), "bytes": len(payload), "color_space": space}


def contract_entry(identity, category, extent):
    return {"id": identity, "source_id": identity.rsplit(":", 1)[-1],
            "semantics": {"class": category, "subclass": None},
            "physical": {"extent_m": extent, "basis": "provider-declared",
                         "uncertainty_m": [0.005, 0.005]},
            "maps": {"base_color": {"variants": [variant(
                        "tex/base.jpg", image_bytes("JPEG"), (8, 8), "sRGB")]},
                     "normal_gl": {"variants": [variant(
                        "tex/normal.jpg", image_bytes("JPEG", color=(128, 128, 255)),
                        (8, 8), "linear")]},
                     "roughness": {"variants": [variant(
                        "tex/rough.png", image_bytes("PNG", color=(160, 160, 160)),
                        (8, 8), "linear")]}}}


def glb_bytes(roles, with_uv):
    """A tiny GLB; roles is a list of (role, triangles) with shared positions."""
    corners = [(0, 0, 0), (2, 0, 0), (2, 0, 3), (0, 0, 3)]
    triangles = [(0, 1, 2), (1, 2, 3), (0, 1, 3), (0, 2, 3)]
    binary = bytearray()
    views, accessors, primitives, materials = [], [], [], []
    for role, tri_indices in roles:
        points = []
        for tri in tri_indices:
            for corner in triangles[tri]:
                points.append(corners[corner])
        position = struct.pack("<" + "f" * (len(points) * 3), *[c for p in points for c in p])
        normals = struct.pack("<" + "f" * (len(points) * 3), *([0, 1, 0] * len(points)))
        while len(binary) % 4:
            binary += b"\0"
        offset = len(binary)
        binary += position + normals
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(position) + len(normals)})
        accessors.append({"bufferView": len(views) - 1, "componentType": 5126,
                          "count": len(points), "type": "VEC3"})
        accessors.append({"bufferView": len(views) - 1, "componentType": 5126,
                          "count": len(points), "type": "VEC3",
                          "byteOffset": len(position)})
        attributes = {"POSITION": len(accessors) - 2, "NORMAL": len(accessors) - 1}
        if with_uv:
            uv = struct.pack("<" + "f" * (len(points) * 2),
                             *[value for p in points for value in (p[0], -p[2])])
            while len(binary) % 4:
                binary += b"\0"
            offset = len(binary)
            binary += uv
            views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(uv)})
            accessors.append({"bufferView": len(views) - 1, "componentType": 5126,
                              "count": len(points), "type": "VEC2"})
            attributes["TEXCOORD_0"] = len(accessors) - 1
        extras = {"material_role": role, "uv_unit_m": 1,
                  "material_assignment": "unassigned-semantic-role"}
        materials.append({"name": "illustrative-neutral-" + role.split(".")[-1],
                          "pbrMetallicRoughness": {"baseColorFactor": [0.3, 0.3, 0.3, 1],
                                                   "metallicFactor": 0, "roughnessFactor": 0.9},
                          "extras": extras})
        primitives.append({"attributes": attributes, "material": len(materials) - 1, "mode": 4})
    doc = {"asset": {"version": "2.0"}, "scene": 0,
           "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
           "meshes": [{"primitives": primitives}], "materials": materials,
           "accessors": accessors, "bufferViews": views,
           "buffers": [{"byteLength": len(binary)}]}
    if True:
        doc["extras"] = {"status": "EXPERIMENT_ONLY", "horizontal_crs": "EPSG:25832",
                         "vertical_datum": "NN2000", "axes": fma.AXES,
                         "origin_enu_m": [1000.0, 2000.0, 0],
                         "material_contract": fma.MATERIAL_CONTRACT,
                         "uv_projection": "building-local-horizontal-roof-floor-and-vertical-facade",
                         "textures_embedded": False,
                         "candidate_canonical_sha256": "a" * 64,
                         "triangle_count": 4}
    encoded = json.dumps(doc).encode()
    encoded += b" " * ((4 - len(encoded) % 4) % 4)
    total = 12 + 8 + len(encoded) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(encoded), b"JSON") + encoded
            + struct.pack("<I4s", len(binary), b"BIN\0") + bytes(binary))


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        self.artifact = self.root / "artifact"
        self.area = self.artifact / "area"
        self.photo = self.area / "photo-1"
        self.photo.mkdir(parents=True)
        self.assets = self.root / "assets"
        (self.assets / "tex").mkdir(parents=True)
        for name, fmt, color in (("base.jpg", "JPEG", (120, 90, 60)),
                                ("normal.jpg", "JPEG", (128, 128, 255)),
                                ("rough.png", "PNG", (160, 160, 160))):
            path = self.assets / "tex" / name
            path.write_bytes(image_bytes(fmt, color=color))
        self.contract = {"schema": "nwe.surface.material-contract/2", "materials": {
            "surface:test:roof": contract_entry("surface:test:roof", "roof", [2.0, 2.0]),
            "surface:test:facade": contract_entry("surface:test:facade", "facade", [3.0, 3.0]),
        }}
        self.contract_path = self.root / "contract.json"
        self.contract_path.write_text(json.dumps(self.contract))
        self.candidate = {"status":"EXPERIMENT_ONLY","horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid": {"west": 1000.0, "north": 2000.0, "cell": 0.2,
                                   "width": 10, "height": 10}}
        (self.photo / "F-candidate.json").write_text(json.dumps(self.candidate))
        self.base=glb_bytes([("building.roof",[0,1]),("building.facade",[2,3])],with_uv=False)
        self.ready=glb_bytes([("building.roof",[0,1]),("building.floor",[2]),("building.facade",[3])],with_uv=True)
        self.write_inputs(self.base,self.ready)

    def write_inputs(self,base,ready):
        def fix(data):
            doc,binary,extra=fma.parse_glb(data)
            doc["extras"]["candidate_canonical_sha256"]=fma.sha256(rfc8785.dumps(self.candidate))
            return fma.encode_glb(doc,binary,extra)
        base,ready=fix(base),fix(ready)
        (self.photo/"F.glb").write_bytes(base)
        (self.photo/"F-material-ready.glb").write_bytes(ready)
        self.ready_hash=fma.sha256(ready)
        (self.area/"area-report.json").write_text(json.dumps({
            "archive_sha256":"b"*64,"status":"EXPERIMENT_ONLY","execution_status":"complete",
            "samples":[{"photo":"photo-1","variants":{"F":{
                "glb_sha256":fma.sha256(base),"glb_bytes":len(base),
                "material_ready_glb_sha256":self.ready_hash,"material_ready_glb_bytes":len(ready)}}}]}))

    def run_adapter(self, name="out"):
        output = self.root / name
        report = self.root / (name + "-report.json")
        code = fma.process_artifact(self.artifact, self.contract, self.assets, output, report)
        return code, json.loads(report.read_text()), output

    def test_binding_report_and_output(self):
        code, report, output = self.run_adapter()
        self.assertEqual(code, 0)
        self.assertEqual(report["summary"]["material_ready_models"], 1)
        self.assertEqual(report["summary"]["bound_models"], 1)
        self.assertEqual(report["summary"]["materials"], 3)
        self.assertEqual(report["summary"]["bound_materials"], 2)
        self.assertEqual(report["summary"]["unknown_materials"], 1)
        self.assertEqual(report["summary"]["errors"], 0)
        model = report["models"][0]
        self.assertEqual(model["coordinate_contract"], "PASS")
        self.assertTrue(model["geometry"]["vertex_payload_matches"])
        self.assertTrue(model["geometry"]["triangle_count_matches"])
        floor = next(m for m in model["materials"] if m["role"] == "building.floor")
        self.assertEqual(floor["binding"]["kind"], "unknown")
        self.assertIsNone(floor["binding"]["material_id"])
        roof = next(m for m in model["materials"] if m["role"] == "building.roof")
        self.assertEqual(roof["binding"]["material_id"], "surface:test:roof")
        self.assertEqual(roof["binding"]["uv_scale"], [0.5, 0.5])
        self.assertEqual(roof["resolver"]["level"], "missing")
        bound = (output / "area/photo-1/F-material-ready.glb").read_bytes()
        self.assertGreater(len(bound), len((self.photo / "F-material-ready.glb").read_bytes()))
        doc, binary, _ = fma.parse_glb(bound)
        self.assertEqual(doc["buffers"][0]["byteLength"], len(binary))
        self.assertTrue(doc["extras"]["textures_embedded"])
        hashes = {entry["image_sha256"] for entry in model["embedded_maps"]}
        for image in doc["images"]:
            view = doc["bufferViews"][image["bufferView"]]
            start = view.get("byteOffset", 0)
            payload = binary[start:start + view["byteLength"]]
            self.assertIn(fma.sha256(payload), hashes)
        roof_material = next(m for m in doc["materials"] if m["extras"]["material_role"] == "building.roof")
        self.assertEqual(roof_material["extras"]["material_assignment"], "illustrative-presentation")
        transform = roof_material["pbrMetallicRoughness"]["baseColorTexture"]["extensions"]["KHR_texture_transform"]
        self.assertEqual(transform["scale"], [0.5, 0.5])
        self.assertIn("KHR_texture_transform", doc["extensionsUsed"])
        self.assertIn("KHR_texture_transform", doc["extensionsRequired"])
        self.assertEqual(roof_material["pbrMetallicRoughness"]["metallicFactor"],1.)
        self.assertEqual(roof_material["pbrMetallicRoughness"]["roughnessFactor"],1.)

    def test_output_is_deterministic(self):
        _, _, first = self.run_adapter("one")
        _, _, second = self.run_adapter("two")
        a = (first / "area/photo-1/F-material-ready.glb").read_bytes()
        b = (second / "area/photo-1/F-material-ready.glb").read_bytes()
        self.assertEqual(a, b)

    def test_unrecorded_hash_is_rejected(self):
        target = self.photo / "F-material-ready.glb"
        target.write_bytes(target.read_bytes() + b"\0")
        code, report, _ = self.run_adapter()
        self.assertEqual(code, 1)
        self.assertTrue(any("not recorded" in error["reason"] for error in report["errors"]))

    def test_geometry_change_is_rejected(self):
        # Same vertex multiset and face count, but one face reversed.
        doc,binary,extra=fma.parse_glb(self.ready)
        primitive=doc["meshes"][0]["primitives"][0]
        acc=doc["accessors"][primitive["attributes"]["POSITION"]]
        offset=doc["bufferViews"][acc["bufferView"]].get("byteOffset",0)
        binary=bytearray(binary)
        binary[offset:offset+24]=binary[offset+12:offset+24]+binary[offset:offset+12]
        changed=fma.encode_glb(doc,bytes(binary),extra)
        self.write_inputs(self.base,changed)
        code,report,output=self.run_adapter()
        self.assertEqual(code,1)
        self.assertTrue(any("geometry changed" in e["reason"] for e in report["errors"]))
        self.assertFalse(output.exists())

    def test_candidate_tampering_is_rejected_before_output(self):
        self.candidate["grid"]["cell"]=.4
        (self.photo/"F-candidate.json").write_text(json.dumps(self.candidate))
        code,report,output=self.run_adapter()
        self.assertEqual(code,1)
        self.assertIn("candidate canonical hash mismatch",report["errors"][0]["reason"])
        self.assertFalse(output.exists())

    def test_base_hash_is_required(self):
        path=self.photo/"F.glb"
        path.write_bytes(path.read_bytes()+b"\\0")
        code,report,output=self.run_adapter()
        self.assertEqual(code,1)
        self.assertFalse(output.exists())

    def test_missing_ready_model_is_rejected(self):
        (self.photo/"F-material-ready.glb").unlink()
        code,report,output=self.run_adapter()
        self.assertEqual(code,1)
        self.assertFalse(output.exists())

    def test_ineligible_first_material_skipped_not_integrity_failure(self):
        import copy
        roof=self.contract["materials"]["surface:test:roof"]
        first=copy.deepcopy(roof)
        first["id"]="surface:test:aaa"
        first["maps"]["normal_gl"]["variants"][0]["pixels"]=[2048,2048]
        self.contract["materials"][first["id"]]=first
        code,report,_=self.run_adapter("skip")
        self.assertEqual(code,0)
        bound=next(m for m in report["models"][0]["materials"] if m["role"]=="building.roof")
        self.assertEqual(bound["binding"]["material_id"],roof["id"])
        roof["maps"]["normal_gl"]["variants"][0]["pixels"]=[2048,2048]
        code,report,_=self.run_adapter("none")
        self.assertEqual(code,0)
        bound=next(m for m in report["models"][0]["materials"] if m["role"]=="building.roof")
        self.assertEqual(bound["binding"]["kind"],"unknown")

    def test_selected_integrity_error_is_not_silently_skipped(self):
        self.contract["materials"]["surface:test:roof"]["maps"]["normal_gl"]["variants"][0]["sha256"]="0"*64
        code,report,output=self.run_adapter("bad-digest")
        self.assertEqual(code,1)
        self.assertFalse(output.exists())

    def test_unknown_extent_is_unassigned(self):
        self.contract["materials"]["surface:test:roof"]["physical"]={"basis":"unknown","extent_m":None}
        code,report,_=self.run_adapter()
        self.assertEqual(code,0)
        roof=next(m for m in report["models"][0]["materials"] if m["role"]=="building.roof")
        self.assertEqual(roof["binding"]["kind"],"unknown")


    def test_output_inside_artifact_is_refused(self):
        argv = ["forge_material_adapter.py", "--artifact", str(self.artifact),
                "--contract", str(self.contract_path), "--assets", str(self.assets),
                "--output", str(self.artifact / "bound"),
                "--report", str(self.root / "report.json")]
        with mock.patch("sys.argv", argv):
            with self.assertRaises(SystemExit):
                fma.main()


if __name__ == "__main__":
    unittest.main()
