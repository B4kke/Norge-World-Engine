"""Bind SURFACE materials to FORGE reconstruction GLBs through a versioned adapter.

FORGE exports experimental, renderer-neutral GLBs with a semantic material
contract (``nwe.semantic-metric-uv/1``): one glTF material per semantic role
(``building.roof``, ``building.facade``, ``building.floor``), UV coordinates in
metres, EPSG:25832 horizontal coordinates, NN2000 heights, Y up and a scene
origin at the candidate grid's west/north. The export embeds no textures.

This adapter reads a verified FORGE artifact, checks it, resolves each role
through the SURFACE contract and writes material-bound GLB copies plus a
machine-readable report. Rules:

* the artifact GLB SHA-256 must be recorded in the FORGE area report;
* the GLB coordinate contract, origin, axes and material contract are checked
  against the candidate metadata;
* material-ready geometry must equal the base GLB geometry (vertex payload and
  triangle count), even when primitives are split by role;
* ``building.floor`` is the shell underside, not an observed interior floor: it
  stays unassigned and is reported as unknown;
* roof/facade have no observed material evidence in this artifact. The resolver
  therefore returns ``missing`` and the adapter may add a clearly labelled
  *illustrative presentation* material, never an observed one;
* metric UVs mean one texture repeat per metre, so a material patch of
  ``extent_m`` needs a UV scale of ``1/extent_m``; an unknown extent leaves the
  repeat unset and the binding is marked ``physical-scale-unknown``.

Outputs go outside the repository and are never promoted automatically.

Example::

    python3 tools/visual-data/forge_material_adapter.py \\
        --artifact /tmp/opencode/forge-evidence/extracted \\
        --contract /tmp/opencode/material-contract-v2.json \\
        --assets "$HOME/.cache/nwe92" \\
        --output /tmp/opencode/forge-bound \\
        --report /tmp/opencode/forge-binding-report.json
"""
import argparse
import hashlib
import io
import json
import pathlib
import struct
import sys

from PIL import Image

from surface_model_repair import encode_glb, parse_glb
from surface_resolver import REQUEST_SCHEMA, resolve

SCHEMA = "nwe.surface.forge-material-binding/1"
MATERIAL_CONTRACT = "nwe.semantic-metric-uv/1"
AXES = "X=east,Y=up,Z=-north"
MAX_SIDE = 1024
ROLE_POLICY = {
    "building.roof": {"family": ("roof",), "illustrative": True},
    "building.facade": {"family": ("facade", "wood", "metal"), "illustrative": True},
    "building.floor": {"family": (), "illustrative": False,
                       "reason": "shell underside, not an observed interior floor"},
}
MAP_ORDER = ("base_color", "normal_gl", "roughness", "ao")
COMPONENTS = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2),
              5125: ("I", 4), 5126: ("f", 4)}
COUNTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_accessor(doc, binary, index):
    accessor = doc["accessors"][index]
    if accessor.get("sparse"):
        raise ValueError("sparse accessor unsupported")
    view = doc["bufferViews"][accessor["bufferView"]]
    fmt, size = COMPONENTS[accessor["componentType"]]
    count = COUNTS[accessor["type"]]
    stride = view.get("byteStride") or size * count
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    return [struct.unpack_from("<" + fmt * count, binary, offset + i * stride)
            for i in range(accessor["count"])]


def position_summary(doc, binary):
    positions, triangles = [], 0
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            values = read_accessor(doc, binary, primitive["attributes"]["POSITION"])
            positions.extend(tuple(round(v, 6) for v in point) for point in values)
            if "indices" in primitive:
                triangles += len(read_accessor(doc, binary, primitive["indices"])) // 3
            else:
                triangles += len(values) // 3
    positions.sort()
    return positions, triangles


def bounding_box(doc, binary):
    low = [float("inf")] * 3
    high = [float("-inf")] * 3
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            for point in read_accessor(doc, binary, primitive["attributes"]["POSITION"]):
                for axis in range(3):
                    low[axis] = min(low[axis], point[axis])
                    high[axis] = max(high[axis], point[axis])
    return [round(v, 3) for v in low], [round(v, 3) for v in high]


def recorded_hashes(artifact):
    values = set()
    for path in list(artifact.rglob("report.json")) + list(artifact.rglob("area-report.json")):
        text = path.read_text(encoding="utf-8")
        for token in text.replace('"', " ").replace(",", " ").split():
            token = token.strip("{}[]: ")
            if len(token) == 64 and all(c in "0123456789abcdef" for c in token):
                values.add(token)
    return values


def verify_coordinate_contract(doc, candidate):
    extras = doc.get("extras", {})
    problems = []
    if extras.get("horizontal_crs") != "EPSG:25832":
        problems.append("horizontal CRS is not EPSG:25832")
    if extras.get("vertical_datum") != "NN2000":
        problems.append("vertical datum is not NN2000")
    if extras.get("axes") != AXES:
        problems.append("axes are not " + AXES)
    origin = extras.get("origin_enu_m")
    grid = candidate.get("grid", {})
    if not (isinstance(origin, list) and len(origin) == 3):
        problems.append("invalid origin_enu_m")
    else:
        if abs(origin[0] - grid.get("west", 0)) > 1e-6 or abs(origin[1] - grid.get("north", 0)) > 1e-6:
            problems.append("origin does not match the candidate grid west/north")
        if origin[2] != 0:
            problems.append("origin height is not zero")
    if any("matrix" in node or "translation" in node or "rotation" in node or "scale" in node
           for node in doc.get("nodes", [])):
        problems.append("scene nodes carry transforms")
    return problems


def load_contract(path):
    document = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if document.get("schema") != "nwe.surface.material-contract/2":
        raise ValueError("expected nwe.surface.material-contract/2")
    return document


def role_family(contract, family):
    rows = [entry for entry in contract["materials"].values()
            if entry["semantics"]["class"] in family]
    return sorted(rows, key=lambda entry: (
        0 if entry["physical"]["basis"] == "provider-declared" else 1, entry["id"]))


def illustrative_choice(contract, role):
    policy = ROLE_POLICY[role]
    rows = role_family(contract, policy["family"])
    if not rows:
        return None
    chosen = rows[0]
    return {"material_id": chosen["id"],
            "rule": "lowest id with a provider-declared extent in the role family, "
                    "else lowest id",
            "extent_m": chosen["physical"]["extent_m"],
            "extent_basis": chosen["physical"]["basis"]}


def resolver_view(contract, role, object_id):
    request = {"schema": REQUEST_SCHEMA, "request_id": object_id + ":" + role,
               "object": {"id": object_id, "class": "building", "role": role},
               "evidence": []}
    selection = resolve(contract, request)
    return {"level": selection["level"], "material_id": selection["material_id"],
            "gap": selection.get("gap"), "reason_codes": selection.get("reason_codes")}


def pick_variant(map_record, max_side=MAX_SIDE):
    variants = map_record.get("variants") or []
    if not variants:
        return None
    eligible = [v for v in variants if max(v["pixels"]) <= max_side]
    if eligible:
        return max(eligible, key=lambda v: (v["pixels"][0] * v["pixels"][1], v["path"]))
    return min(variants, key=lambda v: (max(v["pixels"]), v["path"]))


def read_variant(variant, assets):
    path = (assets / variant["path"]).resolve(strict=True)
    if not path.is_relative_to(assets):
        raise ValueError("variant escapes the asset root")
    data = path.read_bytes()
    if sha256(data) != variant["sha256"]:
        raise ValueError("variant digest mismatch: " + variant["path"])
    with Image.open(io.BytesIO(data)) as image:
        mime = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}[image.format]
        pixels = list(image.size)
    return {"role": None, "path": variant["path"], "sha256": variant["sha256"],
            "bytes": len(data), "pixels": pixels, "mime": mime, "payload": data}


def pack_metallic_roughness(entry, assets):
    roughness = pick_variant(entry["maps"].get("roughness") or {})
    metallic = pick_variant(entry["maps"].get("metallic") or {})
    if roughness is None and metallic is None:
        return None
    rough = read_variant(roughness, assets) if roughness else None
    metal = read_variant(metallic, assets) if metallic else None
    size = rough["pixels"] if rough else metal["pixels"]
    rough_image = Image.open(io.BytesIO(rough["payload"])).convert("L")
    if rough_image.size != tuple(size):
        rough_image = rough_image.resize(tuple(size), Image.Resampling.BOX)
    if metal:
        metal_image = Image.open(io.BytesIO(metal["payload"])).convert("L")
        if metal_image.size != tuple(size):
            metal_image = metal_image.resize(tuple(size), Image.Resampling.BOX)
    else:
        metal_image = Image.new("L", tuple(size), 0)
    packed = Image.merge("RGB", (Image.new("L", tuple(size), 255), rough_image, metal_image))
    buffer = io.BytesIO()
    packed.save(buffer, format="PNG", optimize=True)
    payload = buffer.getvalue()
    return {"role": "metallic_roughness", "path": (rough or metal)["path"] + " (packed G/B)",
            "sha256": sha256(payload), "bytes": len(payload), "pixels": size,
            "mime": "image/png", "payload": payload}


def material_payloads(entry, assets):
    payloads = {}
    for role in ("base_color", "normal_gl", "ao"):
        variant = pick_variant(entry["maps"].get(role) or {})
        if variant:
            record = read_variant(variant, assets)
            record["role"] = role
            payloads[role] = record
    packed = pack_metallic_roughness(entry, assets)
    if packed:
        payloads["metallic_roughness"] = packed
    return payloads


def texture_info(index, extent):
    info = {"index": index}
    if extent:
        info["extensions"] = {"KHR_texture_transform": {
            "scale": [round(1 / extent[0], 6), round(1 / extent[1], 6)]}}
    return info


def bind_glb(doc, binary, extras, contract, assets, model_id):
    report = {"model_id": model_id, "materials": [], "embedded_maps": []}
    payloads = {}
    material_payloads_by_index = {}
    for index, material in enumerate(doc.get("materials", [])):
        material_extras = material.get("extras", {})
        role = material_extras.get("material_role")
        if role not in ROLE_POLICY:
            raise ValueError(f"unsupported FORGE material role: {role!r}")
        if material_extras.get("material_assignment") != "unassigned-semantic-role":
            raise ValueError("FORGE material is not unassigned")
        if material_extras.get("uv_unit_m") != 1:
            raise ValueError("FORGE UV is not metric")
        resolver = resolver_view(contract, role, model_id)
        policy = ROLE_POLICY[role]
        record = {"index": index, "name": material.get("name"), "role": role,
                  "resolver": resolver, "binding": None}
        if policy["illustrative"]:
            choice = illustrative_choice(contract, role)
            if choice:
                entry = contract["materials"][choice["material_id"]]
                maps = material_payloads(entry, assets)
                for key, value in maps.items():
                    payloads[(choice["material_id"], key)] = value
                extent = choice["extent_m"]
                record["binding"] = {
                    "kind": "illustrative-presentation",
                    "material_id": choice["material_id"],
                    "selection_rule": choice["rule"],
                    "physical_extent_m": extent,
                    "physical_scale_basis": choice["extent_basis"],
                    "uv_scale": [round(1 / extent[0], 6), round(1 / extent[1], 6)] if extent else None,
                    "repeat_per_metre": [round(1 / extent[0], 6), round(1 / extent[1], 6)]
                                        if extent else None,
                    "evidence": "none in the FORGE artifact; presentation choice only",
                    "maps": {key: {"role": value["role"], "path": value["path"],
                                   "sha256": value["sha256"], "pixels": value["pixels"],
                                   "bytes": value["bytes"]}
                             for key, value in sorted(maps.items())},
                }
                material_payloads_by_index[index] = (choice["material_id"], maps)
        else:
            record["binding"] = {"kind": "unknown", "material_id": None,
                                 "reason": policy["reason"]}
        report["materials"].append(record)

    # Append image buffer views, samplers, textures and texture infos.
    keys = sorted(payloads)
    texture_index = {}
    for key in keys:
        value = payloads[key]
        while len(binary) % 4:
            binary += b"\0"
        offset = len(binary)
        binary += value["payload"]
        doc.setdefault("bufferViews", []).append(
            {"buffer": 0, "byteOffset": offset, "byteLength": len(value["payload"])})
        doc.setdefault("images", []).append(
            {"bufferView": len(doc["bufferViews"]) - 1, "mimeType": value["mime"]})
        doc.setdefault("textures", []).append({"sampler": 0, "source": len(doc["images"]) - 1})
        texture_index[key] = len(doc["textures"]) - 1
        report["embedded_maps"].append({"material_id": key[0], "map": key[1],
                                        "texture": texture_index[key],
                                        "image_sha256": value["sha256"],
                                        "pixels": value["pixels"], "bytes": value["bytes"]})
    doc.setdefault("samplers", [{"magFilter": 9729, "minFilter": 9987,
                                 "wrapS": 10497, "wrapT": 10497}])
    doc.setdefault("extensionsUsed", [])
    if "KHR_texture_transform" not in doc["extensionsUsed"]:
        doc["extensionsUsed"].append("KHR_texture_transform")
    for index, (material_id, maps) in sorted(material_payloads_by_index.items()):
        material = doc["materials"][index]
        pbr = material.setdefault("pbrMetallicRoughness", {})
        pbr["baseColorFactor"] = [1, 1, 1, 1]
        extent = next(row["binding"]["physical_extent_m"] for row in report["materials"]
                      if row["index"] == index)
        if "base_color" in maps:
            pbr["baseColorTexture"] = texture_info(
                texture_index[(material_id, "base_color")], extent)
        if "metallic_roughness" in maps:
            pbr["metallicRoughnessTexture"] = texture_info(
                texture_index[(material_id, "metallic_roughness")], extent)
        if "normal_gl" in maps:
            material["normalTexture"] = dict(
                texture_info(texture_index[(material_id, "normal_gl")], extent), scale=1.0)
        if "ao" in maps:
            material["occlusionTexture"] = texture_info(
                texture_index[(material_id, "ao")], extent)
        material["extras"]["material_assignment"] = "illustrative-presentation"
        material["extras"]["evidence_authority"] = "none"
    extras["textures_embedded"] = True
    extras["surface_binding"] = {
        "schema": SCHEMA,
        "illustrative_only": True,
        "observed_material_evidence": False,
        "physical_scale": "per bound material; unknown where no provider extent",
    }
    if doc.get("buffers"):
        doc["buffers"][0]["byteLength"] = len(binary)
    validate_binding(doc, binary)
    return report, binary


def validate_binding(doc, binary):
    """Every image view and texture reference must fit the emitted BIN chunk."""
    declared = doc.get("buffers", [{}])[0].get("byteLength")
    if declared != len(binary):
        raise ValueError("buffer byteLength does not match the emitted payload")
    for index, view in enumerate(doc.get("bufferViews", [])):
        end = view.get("byteOffset", 0) + view["byteLength"]
        if view.get("buffer") != 0 or end > len(binary):
            raise ValueError(f"bufferView {index} exceeds the binary payload")
    for index, image in enumerate(doc.get("images", [])):
        if "bufferView" not in image or image["bufferView"] >= len(doc["bufferViews"]):
            raise ValueError(f"image {index} has no valid bufferView")
    for index, texture in enumerate(doc.get("textures", [])):
        if texture.get("source") is None or texture["source"] >= len(doc.get("images", [])):
            raise ValueError(f"texture {index} has no valid source")
    for material in doc.get("materials", []):
        for key, value in material.items():
            if key.endswith("Texture") and isinstance(value, dict):
                if value.get("index", -1) >= len(doc.get("textures", [])):
                    raise ValueError("material texture index out of range")


def process_artifact(artifact, contract, assets, output, report_path):
    recorded = recorded_hashes(artifact)
    areas = sorted({path.parent.parent for path in artifact.rglob("*-material-ready.glb")})
    report = {"schema": SCHEMA, "artifact": str(artifact), "status": "EXPERIMENT_ONLY",
              "coordinate_contract": {"horizontal_crs": "EPSG:25832",
                                      "vertical_datum": "NN2000", "axes": AXES,
                                      "unit": "metre"},
              "material_contract": MATERIAL_CONTRACT,
              "policy": {role: {key: value for key, value in policy.items()
                                 if key != "family"} for role, policy in ROLE_POLICY.items()},
              "areas": [], "models": [], "errors": []}
    for area in areas:
        area_report = json.loads((area / "area-report.json").read_text(encoding="utf-8"))
        report["areas"].append({"area": area.name,
                                "archive_sha256": area_report.get("archive_sha256"),
                                "status": area_report.get("status"),
                                "execution_status": area_report.get("execution_status")})
        for ready in sorted(area.rglob("*-material-ready.glb")):
            entry = {"path": str(ready.relative_to(artifact)), "sha256": sha256(ready.read_bytes())}
            if entry["sha256"] not in recorded:
                report["errors"].append({"path": entry["path"], "reason": "GLB hash not recorded"})
                report["models"].append(entry)
                continue
            entry["recorded"] = True
            doc, binary, extra_chunks = parse_glb(ready.read_bytes())
            base_path = ready.with_name(ready.name.replace("-material-ready", ""))
            if not base_path.is_file():
                report["errors"].append({"path": entry["path"], "reason": "base GLB missing"})
                continue
            base_doc, base_binary, _ = parse_glb(base_path.read_bytes())
            candidate_path = ready.with_name(
                ready.name.split("-")[0] + "-candidate.json")
            candidate = json.loads(candidate_path.read_text(encoding="utf-8"))
            entry.update({
                "candidate": candidate_path.name,
                "candidate_canonical_sha256": doc.get("extras", {}).get(
                    "candidate_canonical_sha256"),
                "canonical_hash_check": "recorded-only; RFC 8785 recomputation needs the "
                                        "pinned rfc8785/canonicalize dependency",
                "extras": {key: doc.get("extras", {}).get(key) for key in
                           ("horizontal_crs", "vertical_datum", "axes", "origin_enu_m",
                            "material_contract", "uv_projection", "textures_embedded",
                            "status", "triangle_count")},
                "bbox_m": bounding_box(doc, binary),
            })
            problems = verify_coordinate_contract(doc, candidate)
            entry["coordinate_contract"] = "PASS" if not problems else "FAIL"
            if problems:
                report["errors"].append({"path": entry["path"], "reason": "; ".join(problems)})
            if doc.get("extras", {}).get("material_contract") != MATERIAL_CONTRACT:
                report["errors"].append({"path": entry["path"], "reason": "material contract mismatch"})
            if doc.get("extras", {}).get("textures_embedded") is not False:
                report["errors"].append({"path": entry["path"], "reason": "input already has textures"})
            base_positions, base_triangles = position_summary(base_doc, base_binary)
            ready_positions, ready_triangles = position_summary(doc, binary)
            entry["geometry"] = {"base_triangles": base_triangles,
                                 "material_ready_triangles": ready_triangles,
                                 "triangle_count_matches": base_triangles == ready_triangles,
                                 "vertex_payload_matches": base_positions == ready_positions,
                                 "vertex_count": len(ready_positions)}
            if base_positions != ready_positions or base_triangles != ready_triangles:
                report["errors"].append({"path": entry["path"], "reason": "geometry changed"})
            model_id = ready.relative_to(artifact).as_posix()
            binding, binary = bind_glb(doc, binary, doc["extras"], contract, assets, model_id)
            entry["materials"] = binding["materials"]
            entry["embedded_maps"] = binding["embedded_maps"]
            payload = encode_glb(doc, binary, extra_chunks)
            target = output / ready.relative_to(artifact)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            entry["output"] = str(target)
            entry["output_sha256"] = sha256(payload)
            entry["textures_embedded"] = True
            report["models"].append(entry)
    report["summary"] = {
        "areas": len(report["areas"]),
        "material_ready_models": sum(1 for model in report["models"] if model.get("recorded")),
        "bound_models": sum(1 for model in report["models"] if model.get("output")),
        "materials": sum(len(model.get("materials", [])) for model in report["models"]),
        "bound_materials": sum(1 for model in report["models"]
                               for material in model.get("materials", [])
                               if material.get("binding", {}).get("kind")
                               == "illustrative-presentation"),
        "unknown_materials": sum(1 for model in report["models"]
                                 for material in model.get("materials", [])
                                 if material.get("binding", {}).get("kind") == "unknown"),
        "embedded_maps": sum(len(model.get("embedded_maps", [])) for model in report["models"]),
        "errors": len(report["errors"]),
    }
    with report_path.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps(report["summary"], sort_keys=True))
    return 1 if report["errors"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=pathlib.Path)
    parser.add_argument("--contract", required=True, type=pathlib.Path)
    parser.add_argument("--assets", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--report", required=True, type=pathlib.Path)
    args = parser.parse_args()
    artifact = args.artifact.resolve(strict=True)
    assets = args.assets.resolve(strict=True)
    output = args.output.resolve()
    report_path = args.report.resolve()
    if output.is_relative_to(artifact) or report_path.is_relative_to(artifact):
        parser.error("output and report must be outside the artifact")
    if output.exists():
        parser.error("refusing to overwrite the output directory")
    contract = load_contract(args.contract)
    return process_artifact(artifact, contract, assets, output, report_path)


if __name__ == "__main__":
    sys.exit(main())
