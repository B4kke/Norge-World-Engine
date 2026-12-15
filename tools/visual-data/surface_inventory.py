"""Verify and export a local material catalog; no network and no source writes."""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import sys

PROVIDERS = {"Poly Haven": "polyhaven", "ambientCG": "ambientcg"}
REQUIRED = {"base_color", "normal_gl", "roughness"}
ROLES = {
    "diffuse": "base_color", "normal_gl": "normal_gl", "normal_dx": "normal_dx",
    "roughness": "roughness", "ao": "ao", "displacement": "height",
    "metalness": "metallic", "metallic": "metallic", "opacity": "opacity",
}
EVIDENCE_GAPS = {
    "Tactile paving": ("TactilePaving",),
    "Roof felt / bitumen": ("roof_felt", "bitumen"),
    "Glass": ("glass",),
    "Water surface": ("water",),
    "Foundation concrete / masonry": ("Concrete", "Bricks"),
    "Cultivated earth / farm field": ("cultivat", "plow", "furrow"),
    "Natural gravel": ("gravel",),
    "Forest floor": ("forest_ground",),
    "Snow / seasonal surface": ("Snow", "withered_grass"),
}


def safe_path(root, name):
    p = pathlib.PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name:
        raise ValueError("unsafe relative file reference")
    path = (root / p).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("file is outside the material source or not regular")
    return path


def file_verified(root, name, receipt):
    digest = receipt.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError(f"missing SHA-256 receipt: {name}")
    p = safe_path(root, name)
    if p.stat().st_size != receipt.get("byte_size"):
        raise ValueError(f"size mismatch: {name}")
    with p.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch: {name}")
    return digest


def variant_role(name):
    """Map a catalog variant path to a declared material role, or None."""
    stem = pathlib.PurePosixPath(name).stem
    role = ROLES.get(stem.removeprefix("web-"))
    if not role:
        role = next((ROLES[k] for k in ("normal_gl", "normal_dx", "roughness", "ao", "opacity")
                     if f"_{k}_" in stem), None)
    if not role:
        role = next((v for k, v in {"diff": "base_color", "nor_gl": "normal_gl",
                                   "nor_dx": "normal_dx", "rough": "roughness", "disp": "height"}.items()
                     if f"_{k}_" in stem), None)
    return role


def material(root, row):
    provider = row["provider"]
    asset = row["asset_id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", asset):
        raise ValueError("invalid asset ID")
    stable = f"surface:{PROVIDERS[provider]}:{asset.lower()}"
    if row.get("license") != "CC0-1.0":
        raise ValueError("unsupported license in this import")
    originals = {row["path"]: row} if "path" in row else row.get("files", {})
    if not originals:
        raise ValueError("no source receipts")
    verified = [file_verified(root, p, receipt) for p, receipt in sorted(originals.items())]
    variants = []
    for name, rec in sorted(row.get("variant_files", {}).items()):
        # Existing catalog records decoded dimensions; do not infer fidelity from the variant label.
        role = variant_role(name)
        if role is None:
            continue
        pixels = rec.get("pixels")
        space = "sRGB" if role == "base_color" else "linear"
        if (not isinstance(pixels, list) or len(pixels) != 2
                or not all(type(x) is int and x > 0 for x in pixels)):
            raise ValueError(f"invalid dimensions in receipt: {name}")
        if rec.get("color_space") != space:
            raise ValueError(f"unexpected color space in receipt: {name}")
        if name in originals:
            original = originals[name]
            if any(rec.get(field) != original[field] for field in ("sha256", "byte_size")):
                raise ValueError(f"conflicting original/variant receipt: {name}")
            digest = original["sha256"]
        else:
            digest = file_verified(root, name, rec)
        variants.append({"role": role, "path": name, "sha256": digest, "pixels": pixels,
                         "color_space": space, "bytes": rec["byte_size"]})
    missing = sorted(REQUIRED - {v["role"] for v in variants})
    scale = row.get("physical_size_cm")
    if not (isinstance(scale, list) and len(scale) == 2 and
            all(type(x) in (int, float) and x > 0 for x in scale)):
        scale = None
    return {"id": stable, "source_id": asset, "provider": provider, "license": row["license"],
            "source_page": row["source_page"], "category": row["category"],
            "declared_scale_cm": scale, "verified_source_bytes": sum(x["byte_size"] for x in originals.values()),
            "source_sha256": verified, "variants": variants, "missing_required_maps": missing,
            "runtime_ready": False}


def verify(root):
    rows = json.loads((root / "registry.json").read_bytes())["assets"]
    materials, rejected = {}, {}
    for key, row in sorted(rows.items()):
        if row.get("kind") != "texture":
            continue
        if row.get("status") != "processed":
            rejected[key] = {"status": row.get("status"), "reason": row.get("reason", "not processed")}
            continue
        try:
            entry = material(root, row)
            if entry["id"] in materials:
                raise ValueError("duplicated stable material ID")
            materials[entry["id"]] = entry
        except (ValueError, OSError, KeyError, TypeError) as ex:
            rejected[key] = {"status": "verification_failed", "reason": str(ex)}
    hashes = collections.defaultdict(set)
    for identity, row in materials.items():
        for variant in row["variants"]:
            if variant["role"] == "base_color":
                hashes[variant["sha256"]].add(identity)
    coverage = {topic: sorted(row["id"] for row in materials.values()
                              if any(p.lower() in row["source_id"].lower() for p in patterns))
                for topic, patterns in EVIDENCE_GAPS.items()}
    return {"schema": "nwe.surface.registry.v1", "materials": materials, "rejected": rejected,
            "semantic_counts": dict(collections.Counter(x["category"] for x in materials.values())),
            "candidate_coverage_by_name": coverage,
            "identical_base_color": [sorted(v) for v in hashes.values() if len(v)>1]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path, help="new JSON path outside source")
    args = parser.parse_args()
    root = args.source.resolve(strict=True)
    if args.output.resolve().is_relative_to(root):
        parser.error("output must be outside source")
    report = verify(root)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, sort_keys=True, indent=2, ensure_ascii=False)
        f.write("\n")
    failed = sum(v["status"] == "verification_failed" for v in report["rejected"].values())
    print(f"{len(report['materials'])} verified; {failed} failed; {len(report['rejected'])-failed} pre-blocked")
    return int(failed > 0)


if __name__ == "__main__":
    sys.exit(main())
