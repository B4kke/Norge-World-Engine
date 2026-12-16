"""Check the decoded content of material maps, not just their storage mode.

For one largest variant per material and role it decodes a bounded copy and
reports role-specific statistics:

* normal GL/DX: channel means, mean encoded vector length, fraction of pixels
  with a low blue channel or a non-unit vector - a color image used as a normal
  map shows up here;
* scalar roles (roughness, metallic, AO, height): if stored as RGB, whether the
  channels agree (grayscale stored as RGB) or differ (possible channel packing);
* opacity: whether the map carries any variation at all.

Flags are review items, not automatic rejection: content heuristics cannot
prove a map is wrong without visual inspection. No image is written and the
library is read-only.

Example::

    python3 tools/visual-data/surface_map_content.py \\
        --source /tmp/nwe-surface-registry.json --assets "$HOME/.cache/nwe92" \\
        --output /tmp/nwe-map-content.json
"""
import argparse
import collections
import json
import math
import pathlib

from PIL import Image

SCHEMA = "nwe.surface.map-content/1"
NORMAL_ROLES = {"normal_gl", "normal_dx"}
SCALAR_ROLES = {"roughness", "metallic", "ao", "height"}
MAX_SIDE = 256


def safe_path(root, relative):
    try:
        path = (root / relative).resolve(strict=True)
    except OSError as exc:
        raise ValueError(f"variant is missing: {relative}") from exc
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"variant escapes the asset root: {relative}")
    return path


def load_pixels(root, variant, max_side=MAX_SIDE):
    with Image.open(safe_path(root, variant["path"])) as image:
        original = list(image.size)
        image.draft("RGB", (max_side, max_side))
        image = image.convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.BOX)
        width, height = image.size
        getter = getattr(image, "get_flattened_data", None)
        pixels = list(getter()) if getter else list(image.getdata())
    return pixels, original


def normal_stats(pixels):
    count = len(pixels)
    means = [sum(p[c] for p in pixels) / count for c in range(3)]
    lengths = []
    low_blue = 0
    for r, g, b in pixels:
        vector = (r / 127.5 - 1, g / 127.5 - 1, b / 127.5 - 1)
        lengths.append(math.sqrt(sum(v * v for v in vector)))
        low_blue += b < 100
    bad_length = sum(abs(length - 1) > 0.35 for length in lengths) / count
    stats = {"mean_rgb": [round(m, 1) for m in means],
             "mean_length": round(sum(lengths) / count, 3),
             "fraction_low_blue": round(low_blue / count, 3),
             "fraction_non_unit": round(bad_length, 3)}
    flags = []
    if means[2] < 140:
        flags.append({"level": "review", "reason": "normal map blue mean is low"})
    if stats["fraction_low_blue"] > 0.25:
        flags.append({"level": "review", "reason": "many pixels have a low blue channel"})
    if bad_length > 0.5:
        flags.append({"level": "review", "reason": "most encoded vectors are not unit length"})
    return stats, flags


def scalar_stats(pixels):
    count = len(pixels)
    means = [sum(p[c] for p in pixels) / count for c in range(3)]
    spread = [sum(abs(p[0] - p[c]) for p in pixels) / count for c in (1, 2)]
    stats = {"mean_rgb": [round(m, 1) for m in means],
             "mean_abs_r_minus_g": round(spread[0], 2),
             "mean_abs_r_minus_b": round(spread[1], 2)}
    flags = []
    if max(spread) > 8:
        flags.append({"level": "review",
                      "reason": "RGB channels differ; check the scalar channel packing"})
    return stats, flags


def opacity_stats(pixels):
    values = [p[0] for p in pixels]
    stats = {"min": min(values), "max": max(values),
             "mean": round(sum(values) / len(values), 1)}
    flags = []
    if stats["min"] == stats["max"]:
        flags.append({"level": "review", "reason": "opacity map has no variation"})
    return stats, flags


def analyze_variant(root, variant, max_side=MAX_SIDE):
    role = variant["role"]
    pixels, original = load_pixels(root, variant, max_side)
    if role in NORMAL_ROLES:
        stats, flags = normal_stats(pixels)
    elif role in SCALAR_ROLES:
        stats, flags = scalar_stats(pixels)
    elif role == "opacity":
        stats, flags = opacity_stats(pixels)
    else:
        return None
    return {"role": role, "path": variant["path"], "source_pixels": original,
            "decoded_pixels": [min(original[0], max_side), min(original[1], max_side)],
            "stats": stats, "flags": flags}


def analyze(registry, root, max_side=MAX_SIDE):
    rows, flags = [], []
    for material in sorted(registry["materials"].values(), key=lambda m: m["id"]):
        by_role = collections.defaultdict(list)
        for variant in material["variants"]:
            by_role[variant["role"]].append(variant)
        for role in sorted(by_role):
            variant = max(by_role[role], key=lambda v: (v["pixels"][0] * v["pixels"][1],
                                                       v["path"]))
            row = analyze_variant(root, variant, max_side)
            if row is None:
                continue
            row.update({"material_id": material["id"], "variant_role": role})
            rows.append(row)
            for flag in row["flags"]:
                flags.append({"material_id": material["id"], "role": role,
                              "path": row["path"], **flag})
    by_reason = collections.Counter(flag["reason"] for flag in flags)
    return {"schema": SCHEMA,
            "source_schema": registry.get("schema"),
            "max_side": max_side,
            "method": "bounded RGB decode of the largest variant per material and role; "
                      "normal-vector encoding and scalar channel agreement only",
            "materials": len(registry["materials"]),
            "variants_analyzed": len(rows),
            "reviews": sum(flag["level"] == "review" for flag in flags),
            "errors": 0,
            "reviews_by_reason": dict(by_reason.most_common()),
            "flags": flags,
            "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=pathlib.Path)
    parser.add_argument("--assets", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--max-side", type=int, default=MAX_SIDE)
    args = parser.parse_args()
    if not 32 <= args.max_side <= 1024:
        parser.error("max-side must be 32..1024")
    registry = json.loads(args.source.read_text(encoding="utf-8"))
    root = args.assets.resolve(strict=True)
    report = analyze(registry, root, args.max_side)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({"variants": report["variants_analyzed"],
                      "reviews": report["reviews"],
                      "reasons": report["reviews_by_reason"]}, sort_keys=True))


if __name__ == "__main__":
    main()
