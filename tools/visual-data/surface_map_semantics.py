"""Verify decoded image mode and channel semantics for every registry variant.

The v1 registry records a role, a color space and pixel dimensions per variant.
This check opens each file header and compares the actual storage mode with the
role's semantics:

* normal maps require RGB or RGBA vector storage;
* base color is normally RGB/RGBA (a single-channel image is a review item);
* roughness/metallic/AO/height are scalar maps (alpha is a review item);
* opacity needs a single channel or alpha;
* base color must be sRGB and every other role linear;
* a base-color and normal map that share the exact payload are an error;
* recorded pixel dimensions must match the file.

It reads headers only, never writes to the library, and reports counts plus
per-variant findings.

Example::

    python3 tools/visual-data/surface_map_semantics.py \\
        --source /tmp/nwe-surface-registry.json --assets "$HOME/.cache/nwe92" \\
        --output /tmp/nwe-map-semantics.json
"""
import argparse
import collections
import json
import pathlib

from PIL import Image

SCHEMA = "nwe.surface.map-semantics/1"
SCALAR_ROLES = {"roughness", "metallic", "ao", "height"}
NORMAL_ROLES = {"normal_gl", "normal_dx"}
CHANNELS = {"1": 1, "L": 1, "P": 1, "I": 1, "I;16": 1, "LA": 2, "RGB": 3, "RGBA": 4,
            "CMYK": 4}


def safe_path(root, relative):
    try:
        path = (root / relative).resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"variant is missing: {relative}") from exc
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"variant escapes the asset root: {relative}")
    return path


def channels(mode):
    return CHANNELS.get(mode, len(mode))


def check_variant(root, variant):
    flags = []
    path = safe_path(root, variant["path"])
    with Image.open(path) as image:
        mode, pixels = image.mode, list(image.size)
    count = channels(mode)
    role = variant["role"]
    if pixels != list(variant["pixels"]):
        flags.append({"level": "error", "reason": f"recorded pixels {variant['pixels']} != {pixels}"})
    expected = "sRGB" if role == "base_color" else "linear"
    if variant["color_space"] != expected:
        flags.append({"level": "error",
                      "reason": f"color space {variant['color_space']} != {expected}"})
    if role in NORMAL_ROLES and mode not in ("RGB","RGBA"):
        flags.append({"level":"error","reason":f"normal map requires RGB/RGBA vector storage, got {mode}"})
    if role == "base_color" and count < 3:
        flags.append({"level": "review", "reason": "single-channel base color"})
    if role in SCALAR_ROLES and count >= 4:
        flags.append({"level": "review", "reason": "alpha channel on a scalar map"})
    if role == "opacity" and mode not in ("L", "LA", "RGBA"):
        flags.append({"level": "review", "reason": f"opacity stored as {mode}"})
    return {"path": variant["path"], "role": role, "mode": mode, "channels": count,
            "pixels": pixels, "color_space": variant["color_space"], "flags": flags}


def analyze(registry, root):
    rows, flags = [], []
    by_role_mode = collections.Counter()
    for material in sorted(registry["materials"].values(), key=lambda m: m["id"]):
        payloads = collections.defaultdict(set)
        for variant in material["variants"]:
            row = check_variant(root, variant)
            row["material_id"] = material["id"]
            rows.append(row)
            by_role_mode[(row["role"], row["mode"])] += 1
            for flag in row["flags"]:
                flags.append({"material_id": material["id"], "path": row["path"],
                              "role": row["role"], **flag})
            payloads[variant["sha256"]].add(variant["role"])
        for digest, roles in payloads.items():
            if "base_color" in roles and roles & NORMAL_ROLES:
                flags.append({"material_id": material["id"], "sha256": digest,
                              "level": "error",
                              "reason": "base color and normal map share one payload"})
    errors = sum(flag["level"] == "error" for flag in flags)
    reviews = sum(flag["level"] == "review" for flag in flags)
    return {"schema": SCHEMA,
            "source_schema": registry.get("schema"),
            "method": "image header mode and dimensions per variant; role semantics and "
                      "recorded color space compared",
            "variants": len(rows),
            "materials": len(registry["materials"]),
            "by_role_mode": {f"{role}:{mode}": count
                             for (role, mode), count in sorted(by_role_mode.items())},
            "errors": errors, "reviews": reviews,
            "flags": flags,
            "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=pathlib.Path)
    parser.add_argument("--assets", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    args = parser.parse_args()
    registry = json.loads(args.source.read_text(encoding="utf-8"))
    root = args.assets.resolve(strict=True)
    report = analyze(registry, root)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({"variants": report["variants"], "errors": report["errors"],
                      "reviews": report["reviews"]}, sort_keys=True))


if __name__ == "__main__":
    main()
