"""Verify the Nannestad runtime material provenance table against this branch.

Read-only with respect to the runtime tree. The table
(``nannestad-materials.json``) records which textures the 1:1 Nannestad scene
actually samples, where each pin or loader is, and the measured scale and
realism limits. This tool checks the table's claims against the bytes and the
source on the branch:

* file rows: existence, SHA-256, byte size and decoded pixel dimensions;
* digest declarations: manifest.json, verge.json, surfaceMaps.mjs and the
  frontage literals must agree with the table, and every declared pin must be
  audited (no unaudited texture enters through a literal);
* runtime use: referenced files are marked runtime, declared-but-unreferenced
  and staged-but-unbound files are marked as such;
* engine/world/nannestad/studies.json: file names and SHA-256;
* study GLBs: same-image base/normal pairs and area-weighted texel density
  against the recorded threshold;
* unreferenced landmark models and the stale asphalt_02 smoke assertion.

No network access, no provider call and no file write inside the repository.
The optional JSON report must be written outside the checkout.
"""
import argparse
import hashlib
import json
import math
import pathlib
import re
import struct
import sys

from PIL import Image

from surface_model_textures import inventory_model, model_chunks

SCHEMA = "nwe.surface.nannestad-material-provenance/1"
POLYHAVEN = "apps/world-viewer/public/assets/materials/polyhaven"
NANNESTAD_MAPS = "apps/world-viewer/public/assets/materials/nannestad"
LANDMARKS = "apps/world-viewer/public/assets/landmarks"
FRONTAGE = "apps/world-viewer/public/assets/frontage"
NATURE = "apps/world-viewer/public/assets/nature"
SRC = "apps/world-viewer/src"
STUDIES = "engine/world/nannestad/studies.json"
GUARD = SRC + "/explore/architecture.mjs"
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")

COMPONENTS = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2),
              5125: ("I", 4), 5126: ("f", 4)}
COUNTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def hex64(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def load_table(root, table_path):
    table = json.loads(table_path.read_text(encoding="utf-8"))
    if table.get("schema") != SCHEMA:
        raise ValueError(f"unexpected schema: {table.get('schema')!r}")
    paths = [row["path"] for row in table["files"]]
    if len(paths) != len(set(paths)):
        raise ValueError("duplicate file row")
    ids = [row["id"] for row in table["assets"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate asset id")
    for row in table["files"]:
        if not hex64(row["sha256"]):
            raise ValueError(f"invalid digest in row: {row['path']}")
        if row["role"] not in {"base_color", "normal_gl", "normal_dx", "roughness", "interior_atlas"}:
            raise ValueError(f"unknown role in row: {row['path']}")
    return table


def source_texts(root):
    texts = {}
    for path in sorted((root / SRC).rglob("*")):
        if path.suffix in (".mjs", ".js") and path.is_file():
            texts[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8", errors="replace")
    return texts


def declared_digests(root):
    """Every texture digest literal that a runtime source or catalog declares."""
    entries = []
    for name in ("manifest.json", "verge.json"):
        path = root / POLYHAVEN / name
        document = json.loads(path.read_text(encoding="utf-8"))
        if name == "manifest.json":
            groups = document["assets"].values()
        else:
            groups = document.values()
        for group in groups:
            maps = group["maps"] if name == "manifest.json" else group
            for role, entry in maps.items():
                entries.append({"source": (pathlib.Path(POLYHAVEN) / name).as_posix(),
                                "path": (pathlib.Path(POLYHAVEN) / entry["path"]).as_posix(),
                                "sha256": entry["sha256"], "role": role})
    surface_maps = (root / SRC / "explore/surfaceMaps.mjs").read_text(encoding="utf-8")
    for name, digest in re.findall(r'"([^"]+\.(?:jpg|jpeg|png|webp))":\s*"([a-f0-9]{64})"', surface_maps):
        entries.append({"source": SRC + "/explore/surfaceMaps.mjs",
                        "path": (pathlib.Path(NANNESTAD_MAPS) / name).as_posix(),
                        "sha256": digest, "role": None})
    frontage = (root / SRC / "explore/frontage.mjs").read_text(encoding="utf-8")
    for name, digest in re.findall(r"'(/assets/[^']+\.(?:jpg|jpeg|png|webp))',\s*'([a-f0-9]{64})'", frontage):
        entries.append({"source": SRC + "/explore/frontage.mjs",
                        "path": "apps/world-viewer/public" + name,
                        "sha256": digest, "role": None})
    return entries


def verify_files(root, table):
    errors = []
    for row in table["files"]:
        path = root / row["path"]
        if not path.is_file():
            errors.append({"check": "file", "path": row["path"], "reason": "missing"})
            continue
        if path.stat().st_size != row["bytes"]:
            errors.append({"check": "file", "path": row["path"],
                           "reason": f"size {path.stat().st_size} != {row['bytes']}"})
        digest = sha256_file(path)
        if digest != row["sha256"]:
            errors.append({"check": "file", "path": row["path"],
                           "reason": f"sha256 {digest} != {row['sha256']}"})
        try:
            with Image.open(path) as image:
                pixels = list(image.size)
        except (OSError, ValueError) as exc:
            errors.append({"check": "file", "path": row["path"], "reason": f"undecodable: {exc}"})
            continue
        if pixels != row["pixels"]:
            errors.append({"check": "file", "path": row["path"],
                           "reason": f"pixels {pixels} != {row['pixels']}"})
    return errors


def verify_declarations(root, table):
    errors = []
    rows = {row["path"]: row for row in table["files"]}
    entries = declared_digests(root)
    seen = set()
    for entry in entries:
        seen.add(entry["path"])
        row = rows.get(entry["path"])
        if row is None:
            errors.append({"check": "declaration", "source": entry["source"], "path": entry["path"],
                           "reason": "declared texture has no audited row"})
            continue
        if row["sha256"] != entry["sha256"]:
            errors.append({"check": "declaration", "source": entry["source"], "path": entry["path"],
                           "reason": f"declared {entry['sha256']} != table {row['sha256']}"})
        if not row["digest_pinned"]:
            errors.append({"check": "declaration", "source": entry["source"], "path": entry["path"],
                           "reason": "table says unpinned but a digest is declared"})
    for row in table["files"]:
        if row["digest_pinned"] and row["path"] not in seen:
            errors.append({"check": "declaration", "path": row["path"],
                           "reason": "table says pinned but no runtime source declares it"})
        if not row["digest_pinned"] and row["path"] in seen:
            errors.append({"check": "declaration", "path": row["path"],
                           "reason": "table says unpinned but a runtime source declares it"})
    return errors


def asset_key(asset_id):
    return asset_id.rsplit("/", 1)[-1]


def verify_usage(root, table, texts):
    errors, warnings = [], []
    runtime_text = "\n".join(text for name, text in texts.items())
    for row in table["files"]:
        name = pathlib.PurePosixPath(row["path"]).name
        for user in row["used_by"]:
            path = root / user
            if not path.is_file():
                errors.append({"check": "usage", "path": row["path"], "reason": f"missing loader {user}"})
                continue
            text = texts.get(user, path.read_text(encoding="utf-8", errors="replace"))
            if any(d.endswith("manifest.json") for d in row["declared_by"]):
                ok = "manifest" in text
            elif any(d.endswith("verge.json") for d in row["declared_by"]):
                ok = asset_key(row["asset"]) in text
            else:
                ok = name in text or asset_key(row["asset"]) in text
            if not ok:
                errors.append({"check": "usage", "path": row["path"],
                               "reason": f"{user} does not reference it"})
        if row["status"] == "runtime" and not row["used_by"]:
            errors.append({"check": "usage", "path": row["path"],
                           "reason": "runtime row without a loader"})
        if row["status"] != "runtime" and row["used_by"]:
            errors.append({"check": "usage", "path": row["path"],
                           "reason": f"{row['status']} row claims a loader"})
    verge = json.loads((root / POLYHAVEN / "verge.json").read_text(encoding="utf-8"))
    for key in verge:
        referenced = key in runtime_text
        rows = [row for row in table["files"] if row["asset"] == f"polyhaven/{key}"]
        if not rows:
            errors.append({"check": "usage", "asset": key, "reason": "verge entry has no audited row"})
            continue
        expected = "runtime" if referenced else "declared-unused"
        for row in rows:
            if row["status"] != expected:
                errors.append({"check": "usage", "path": row["path"],
                               "reason": f"status {row['status']} but source reference says {expected}"})
    for folder, asset in (("polyhaven/asphalt_02", "asphalt_02"),
                          ("materials/local", "patches")):
        base = root / "apps/world-viewer/public/assets" / folder
        for path in sorted(base.glob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            row = next((r for r in table["files"] if r["path"] == rel), None)
            if row is None:
                errors.append({"check": "usage", "path": rel, "reason": "unbound texture has no audited row"})
            elif row["status"] != "staged-unbound":
                errors.append({"check": "usage", "path": rel, "reason": f"unexpected status {row['status']}"})
            if path.name in runtime_text:
                errors.append({"check": "usage", "path": rel,
                               "reason": "staged texture is now referenced by runtime source"})
    smoke = root / "apps/world-viewer/run_preview1_browser_smoke.mjs"
    if smoke.is_file() and "asphalt_02" in smoke.read_text(encoding="utf-8") and "asphalt_02" not in runtime_text:
        warnings.append({"check": "smoke", "path": smoke.relative_to(root).as_posix(),
                         "reason": "asserts asphalt_02 but the runtime library does not expose it"})
    asset_md = root / POLYHAVEN / "ASSET.md"
    if asset_md.is_file():
        claims = asset_md.read_text(encoding="utf-8")
        for key in verge:
            unused = all(row["status"] == "declared-unused"
                         for row in table["files"] if row["asset"] == f"polyhaven/{key}")
            if unused and key.replace("_", " ").title() in claims:
                warnings.append({"check": "docs", "path": asset_md.relative_to(root).as_posix(),
                                 "reason": f"describes unused {key}"})
    return errors, warnings


def verify_studies(root, table):
    errors = []
    studies = json.loads((root / STUDIES).read_text(encoding="utf-8"))
    recorded = table["embedded"]["studies"]
    if len(studies) != recorded["entries"]:
        errors.append({"check": "studies", "reason": f"{len(studies)} entries != {recorded['entries']}"})
    verified = 0
    for key, entry in sorted(studies.items()):
        path = root / LANDMARKS / entry["file"]
        if not path.is_file():
            errors.append({"check": "studies", "id": key, "reason": f"missing {entry['file']}"})
            continue
        if sha256_file(path) != entry["sha256"]:
            errors.append({"check": "studies", "id": key, "reason": "sha256 mismatch"})
        else:
            verified += 1
    if verified != recorded["digest_verified"]:
        errors.append({"check": "studies", "reason":
                       f"{verified} verified != {recorded['digest_verified']}"})
    return errors, sorted({entry["file"] for entry in studies.values()})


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


def uv_density(doc, binary, image_pixels):
    """Area-weighted texels per metre for every base-color-textured material."""
    textures = doc.get("textures", [])
    totals = {}
    for material_index, material in enumerate(doc.get("materials", [])):
        pbr = material.get("pbrMetallicRoughness", {})
        binding = pbr.get("baseColorTexture")
        if not binding:
            continue
        texture = textures[binding["index"]]
        source = texture.get("source")
        pixels = image_pixels.get(source)
        if not pixels:
            continue
        uv_area = world_area = 0.0
        triangles = 0
        for mesh in doc.get("meshes", []):
            for primitive in mesh.get("primitives", []):
                if primitive.get("material") != material_index:
                    continue
                attributes = primitive.get("attributes", {})
                if "POSITION" not in attributes or "TEXCOORD_0" not in attributes:
                    continue
                positions = read_accessor(doc, binary, attributes["POSITION"])
                uvs = read_accessor(doc, binary, attributes["TEXCOORD_0"])
                if "indices" in primitive:
                    indices = [value[0] for value in read_accessor(doc, binary, primitive["indices"])]
                else:
                    indices = list(range(len(positions)))
                for k in range(0, len(indices) - 2, 3):
                    a, b, c = indices[k], indices[k + 1], indices[k + 2]
                    pa, pb, pc = positions[a], positions[b], positions[c]
                    ua, ub, uc = uvs[a], uvs[b], uvs[c]
                    ux1, uy1 = ub[0] - ua[0], ub[1] - ua[1]
                    ux2, uy2 = uc[0] - ua[0], uc[1] - ua[1]
                    texel_area = abs(ux1 * uy2 - ux2 * uy1) * 0.5 * pixels[0] * pixels[1]
                    ax, ay, az = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
                    bx, by, bz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
                    cx, cy, cz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
                    surface = 0.5 * math.sqrt(cx * cx + cy * cy + cz * cz)
                    if surface > 1e-9 and texel_area > 0:
                        uv_area += texel_area
                        world_area += surface
                        triangles += 1
        if triangles:
            totals[material.get("name") or f"material_{material_index}"] = {
                "material": material.get("name") or f"material_{material_index}",
                "image": source, "pixels": pixels, "tris": triangles,
                "texels_per_m": round(math.sqrt(uv_area / world_area), 1)}
    return [totals[key] for key in sorted(totals)]


def verify_glb(root, table, studies_files):
    errors = []
    recorded = table["embedded"]
    landmark = root / LANDMARKS
    same_images = same_instances = 0
    affected = set()
    study_images = study_instances = 0
    study_set = set(studies_files)
    densities = []
    for path in sorted(landmark.glob("*.glb")):
        try:
            inventory = inventory_model(path, landmark)
        except (OSError, ValueError, KeyError, TypeError, struct.error) as exc:
            errors.append({"check": "glb", "path": path.name, "reason": f"{type(exc).__name__}: {exc}"})
            continue
        pixels = {image["index"]: image["pixels"] for image in inventory["images"]}
        doc, binary = model_chunks(path.read_bytes())
        for image in inventory["images"]:
            roles = {role["role"] for role in image["roles"]}
            if "base_color" in roles and "normal_gl" in roles:
                same_images += 1
                count = len({role["material"] for role in image["roles"]
                             if role["role"] in ("base_color", "normal_gl")})
                same_instances += count
                affected.add(path.name)
                if path.name in study_set:
                    study_images += 1
                    study_instances += count
        if path.name in study_set:
            densities.extend(dict(row, model=path.name)
                             for row in uv_density(doc, binary, pixels))
    expected = recorded["same_image_normals"]
    checks = {
        "images_in_all_models": same_images,
        "material_instances_in_all_models": same_instances,
        "models_affected": len(affected),
        "study_images": study_images,
        "study_material_instances": study_instances,
    }
    for key, value in checks.items():
        if value != expected[key]:
            errors.append({"check": "same-image-normals", "field": key,
                           "reason": f"measured {value} != recorded {expected[key]}"})
    threshold = recorded["studies"]["min_texels_per_m"]
    below = sorted((row["model"], row["material"]) for row in densities if row["texels_per_m"] < threshold)
    wanted = sorted((row["model"], row["material"]) for row in recorded["studies"]["below_texel_threshold"])
    if below != wanted:
        errors.append({"check": "texel-density", "reason": f"below threshold {below} != recorded {wanted}"})
    if len(densities) != recorded["studies"]["textured_materials"]:
        errors.append({"check": "texel-density",
                       "reason": f"{len(densities)} materials != {recorded['studies']['textured_materials']}"})
    recorded_min = min((row["texels_per_m"] for row in densities), default=None)
    if len({row["model"] for row in densities}) != recorded["studies"]["models_with_base_color"]:
        errors.append({"check": "texel-density",
                       "reason": "textured model count does not match the table"})
    guard = (root / GUARD).read_text(encoding="utf-8")
    expression = recorded["guard"]["expression"]
    if expression not in guard:
        errors.append({"check": "guard", "path": GUARD, "reason": f"missing {expression}"})
    return errors, {"textured_materials": len(densities), "min_texels_per_m": recorded_min,
                    "same_image_instances": same_instances}


def verify_unreferenced_models(root, table, texts):
    errors = []
    landmarks = root / LANDMARKS
    all_text = "\n".join(texts.values())
    for extra in (STUDIES,):
        all_text += (root / extra).read_text(encoding="utf-8")
    found = sorted(
        ({"file": path.name, "bytes": path.stat().st_size} for path in landmarks.glob("*.glb")
         if path.name not in all_text), key=lambda row: row["file"])
    recorded = sorted(table["embedded"]["unreferenced_models"], key=lambda row: row["file"])
    if found != recorded:
        errors.append({"check": "models", "reason": "unreferenced model set changed"})
    if sum(row["bytes"] for row in found) != table["embedded"]["unreferenced_model_bytes"]:
        errors.append({"check": "models", "reason": "unreferenced model bytes changed"})
    return errors


def verify_registry(root, table, registry_path):
    errors = []
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    ids = set(registry.get("materials", {}))
    for asset in table["assets"]:
        present = [entry for entry in asset["registry_ids"] if entry in ids]
        if asset["in_verified_registry"] and not present:
            errors.append({"check": "registry", "asset": asset["id"],
                           "reason": "claimed verified but not in the registry export"})
        if not asset["in_verified_registry"] and present:
            errors.append({"check": "registry", "asset": asset["id"],
                           "reason": "claimed unverified but the registry export has it"})
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path("."))
    parser.add_argument("--table", type=pathlib.Path,
                        default=pathlib.Path("tools/visual-data/nannestad-materials.json"))
    parser.add_argument("--registry", type=pathlib.Path,
                        help="optional portable SURFACE registry export")
    parser.add_argument("--skip-glb", action="store_true", help="skip the slower model audit")
    parser.add_argument("--output", type=pathlib.Path, help="optional JSON report outside the checkout")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    table_path = (root / args.table).resolve(strict=True)
    if args.output and args.output.resolve().is_relative_to(root):
        parser.error("output must be outside the checkout")
    table = load_table(root, table_path)
    texts = source_texts(root)
    errors = verify_files(root, table)
    errors += verify_declarations(root, table)
    usage_errors, warnings = verify_usage(root, table, texts)
    errors += usage_errors
    studies_errors, studies_files = verify_studies(root, table)
    errors += studies_errors
    glb = {}
    if not args.skip_glb:
        glb_errors, glb = verify_glb(root, table, studies_files)
        errors += glb_errors
    errors += verify_unreferenced_models(root, table, texts)
    if args.registry:
        errors += verify_registry(root, table, args.registry.resolve(strict=True))
    report = {
        "schema": "nwe.surface.nannestad-materials-report/1",
        "table": table_path.relative_to(root).as_posix(),
        "table_sha256": sha256_file(table_path),
        "files": len(table["files"]),
        "assets": len(table["assets"]),
        "errors": errors,
        "warnings": warnings,
        "glb": glb,
        "passed": not errors,
    }
    if args.output:
        with args.output.open("w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
    print(json.dumps({"passed": report["passed"], "errors": len(errors),
                      "warnings": len(warnings), "files": report["files"],
                      "assets": report["assets"], "glb": glb}, sort_keys=True))
    for error in errors[:20]:
        print("ERROR", json.dumps(error, sort_keys=True))
    for warning in warnings[:10]:
        print("WARN", json.dumps(warning, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
