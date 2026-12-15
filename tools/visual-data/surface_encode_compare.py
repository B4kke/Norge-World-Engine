"""Offline JPEG/WebP encode comparison for representative SURFACE materials.

This measures file size and CPU decode time only. It does not measure GPU
upload, VRAM, frame time, streaming or visual quality: those need a matched
renderer backend and the LUMEN/STRØM harness. No format is promoted here.

One deterministic representative is chosen per semantic class (lowest stable
material ID with a base-color variant). For each requested resolution the base
color is resized from the largest verified variant, encoded as JPEG and WebP at
the same nominal quality, and both payloads are decoded repeatedly to report a
median CPU decode time.

Example::

    python3 tools/visual-data/surface_encode_compare.py \\
        --source /tmp/nwe-surface-registry.json --assets "$HOME/.cache/nwe92" \\
        --output /tmp/nwe-encode-compare.json
"""
import argparse
import io
import json
import pathlib
import statistics
import time

from PIL import Image

DEFAULT_CLASSES = ("road", "wood", "facade", "roof", "grass", "rock", "metal")
DEFAULT_SIZES = (512, 1024, 2048)


def safe_path(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"variant escapes the asset root: {relative}")
    return path


def select_representatives(registry, classes):
    chosen = {}
    for material in sorted(registry["materials"].values(), key=lambda m: m["id"]):
        category = material.get("category")
        if category not in classes or category in chosen:
            continue
        base = [v for v in material["variants"] if v["role"] == "base_color"]
        if base:
            chosen[category] = {"material": material, "variant": max(
                base, key=lambda v: (v["pixels"][0] * v["pixels"][1], v["path"]))}
    return chosen


def decode_ms(payload, runs=5):
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        with Image.open(io.BytesIO(payload)) as image:
            image.convert("RGB").load()
        samples.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(samples), 3)


def encode(image, fmt):
    buffer = io.BytesIO()
    if fmt == "jpeg":
        image.save(buffer, format="JPEG", quality=90, optimize=True)
    elif fmt == "webp":
        image.save(buffer, format="WEBP", quality=90, method=6)
    else:
        raise ValueError(f"unsupported format: {fmt}")
    return buffer.getvalue()


def compare_material(material, variant, assets, sizes):
    path = safe_path(assets, variant["path"])
    with Image.open(path) as source:
        source = source.convert("RGB")
        rows = []
        for size in sorted(sizes):
            if size > max(source.size):
                continue
            image = source.copy()
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            jpeg = encode(image, "jpeg")
            webp = encode(image, "webp")
            rows.append({
                "long_edge_px": max(image.size),
                "pixels": list(image.size),
                "jpeg_bytes": len(jpeg),
                "webp_bytes": len(webp),
                "webp_ratio": round(len(webp) / len(jpeg), 4),
                "jpeg_decode_ms": decode_ms(jpeg),
                "webp_decode_ms": decode_ms(webp),
            })
    return {"id": material["id"], "source_id": material["source_id"],
            "category": material["category"], "variant": variant["path"],
            "source_pixels": variant["pixels"], "encodes": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=pathlib.Path)
    parser.add_argument("--assets", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--classes", default=",".join(DEFAULT_CLASSES))
    parser.add_argument("--sizes", default=",".join(str(s) for s in DEFAULT_SIZES))
    args = parser.parse_args()
    classes = tuple(part for part in args.classes.split(",") if part)
    sizes = tuple(int(part) for part in args.sizes.split(",") if part)
    if not all(64 <= size <= 8192 for size in sizes):
        parser.error("sizes must be 64..8192")
    registry = json.loads(args.source.read_text(encoding="utf-8"))
    root = args.assets.resolve(strict=True)
    chosen = select_representatives(registry, classes)
    rows = [compare_material(entry["material"], entry["variant"], root, sizes)
            for entry in chosen.values()]
    gaps = sorted(set(classes) - set(chosen))
    report = {
        "schema": "nwe.surface.encode-comparison/1",
        "source_schema": registry.get("schema"),
        "nominal_quality": 90,
        "method": "PIL LANCZOS resize, JPEG q90 optimize and WebP q90 method 6, "
                  "median CPU decode of five runs",
        "classes_requested": list(classes),
        "classes_without_material": gaps,
        "gpu": {"measured": False,
                "reason": "no matched renderer backend, GPU timing or VRAM measurement "
                          "in this environment; LUMEN/STRØM own that harness"},
        "limits": ["Same nominal quality is not a perceptual match; no visual review.",
                   "CPU decode time is not GPU upload or frame time.",
                   "WebP size alone does not justify promotion."],
        "materials": rows,
    }
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    summary = {row["category"]: {entry["long_edge_px"]: entry["webp_ratio"]
                                 for entry in row["encodes"]} for row in rows}
    print(json.dumps({"materials": len(rows), "gaps": gaps, "webp_ratio": summary},
                     sort_keys=True))


if __name__ == "__main__":
    main()
