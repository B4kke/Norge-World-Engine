"""Audit an exported SURFACE registry for scale metadata, seams and lookalikes.

Read-only with respect to the material source root. The input is the portable
JSON produced by ``surface_inventory.py``; source bytes are never re-hashed here.
The output is local metadata. A contact sheet is optional and must stay outside
Git together with the other generated evidence.

The audit does not admit, merge or relabel materials. It reports:

* whether a declared physical scale agrees with the local provider record;
* where a provider record exists but the registry has no scale;
* texel density for materials that declare a scale;
* periodic edge discontinuity of base-color maps;
* exact and perceptual base-color duplicates, plus normal-map structural
  families that may deserve a variant link rather than duplicated bytes.
"""
import argparse
import glob
import json
import math
import pathlib
import statistics
import sys

from PIL import Image, ImageDraw

from surface_inventory import safe_path, variant_role


def _pixels(image):
    getter = getattr(image, "get_flattened_data", None)
    return list(getter()) if getter else list(image.getdata())


def _open_image(root, name, max_side, mode="RGB"):
    path = safe_path(root, name)
    try:
        image = Image.open(path)
        if max_side:
            image.draft(mode, (max_side, max_side))
        image = image.convert(mode)
        if max_side:
            image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot decode {name}: {exc}") from exc
    return image


def variant_for_role(material, role, prefer_original=True):
    """Pick one declared variant for a role; prefer the non-web original."""
    candidates = [v for v in material.get("variants", []) if v.get("role") == role]
    if not candidates:
        return None
    if prefer_original:
        originals = [v for v in candidates
                     if not pathlib.PurePosixPath(v["path"]).stem.startswith("web-")]
        if originals:
            candidates = originals
    return max(candidates, key=lambda v: v["pixels"][0] * v["pixels"][1])


_DCT = [[math.cos((2 * x + 1) * u * math.pi / 64) for x in range(32)]
        for u in range(32)]


def perceptual_hash(image):
    """64-bit DCT hash (63 bits used); stable under recompression/resize."""
    gray = image.convert("L").resize((32, 32), Image.Resampling.LANCZOS)
    pixels = _pixels(gray)
    rows = [[sum(_DCT[u][x] * pixels[y * 32 + x] for x in range(32))
             for u in range(8)] for y in range(32)]
    values = [sum(_DCT[v][y] * rows[y][u] for y in range(32))
              for v in range(8) for u in range(8)][1:]
    median = statistics.median(values)
    return sum(1 << i for i, value in enumerate(values) if value > median)


def color_histogram(image):
    """4x4x4 sRGB histogram; each bin counts 64x64 pixels."""
    small = image.resize((64, 64), Image.Resampling.LANCZOS)
    bins = [0] * 64
    for red, green, blue in _pixels(small):
        bins[(red >> 6) * 16 + (green >> 6) * 4 + (blue >> 6)] += 1
    return bins


def gray_grid(image):
    """16x16 grayscale grid and its standard deviation (0-255 scale)."""
    small = image.convert("L").resize((16, 16), Image.Resampling.LANCZOS)
    grid = _pixels(small)
    mean = sum(grid) / len(grid)
    deviation = (sum((value - mean) ** 2 for value in grid) / len(grid)) ** 0.5
    return grid, deviation


def grid_correlation(left, right):
    mean_left, mean_right = sum(left) / len(left), sum(right) / len(right)
    dl = [value - mean_left for value in left]
    dr = [value - mean_right for value in right]
    norm_left = sum(value * value for value in dl) ** 0.5
    norm_right = sum(value * value for value in dr) ** 0.5
    if norm_left < 1e-9 or norm_right < 1e-9:
        return 0.0
    return sum(a * b for a, b in zip(dl, dr)) / (norm_left * norm_right)


_LINEAR = [((value / 255) / 12.92 if value <= 10
            else (((value / 255) + 0.055) / 1.055) ** 2.4) for value in range(256)]


def _mean_abs_difference(left, right):
    return sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
               for a, b in zip(left, right)) / (3 * len(left))


def seam_metrics(image):
    """Compare opposite texture edges with adjacent interior strips.

    Distances are mean absolute differences in linear RGB. A seamless texture
    has a seam difference comparable to its interior adjacent-pixel differences.
    Resizing bounds the measurement to visible, low-frequency discontinuity; it
    can hide a one-pixel crack in a 4K source.
    """
    width, height = image.size
    pixels = _pixels(image)
    linear = [(_LINEAR[r], _LINEAR[g], _LINEAR[b]) for r, g, b in pixels]

    def column(x):
        return [linear[y * width + x] for y in range(height)]

    def row(y):
        return [linear[y * width + x] for x in range(width)]

    horizontal_seam = _mean_abs_difference(column(0), column(width - 1))
    vertical_seam = _mean_abs_difference(row(0), row(height - 1))
    horizontal_interior = [_mean_abs_difference(column(x), column(x + 1))
                           for x in range(width - 1)]
    vertical_interior = [_mean_abs_difference(row(y), row(y + 1))
                         for y in range(height - 1)]

    def summary(seam, interior):
        median = statistics.median(interior) if interior else 0.0
        percentile = (statistics.quantiles(interior, n=20)[18]
                      if len(interior) > 1 else (interior[0] if interior else 0.0))
        threshold = max(0.01, 3.0 * percentile)
        return {
            "seam": round(seam, 6),
            "interior_median": round(median, 6),
            "interior_p95": round(percentile, 6),
            "excess_ratio": round(seam / median, 3) if median > 1e-9 else None,
            "threshold": round(threshold, 6),
            "flagged": seam >= threshold,
        }

    return {"loaded_size": [width, height],
            "horizontal": summary(horizontal_seam, horizontal_interior),
            "vertical": summary(vertical_seam, vertical_interior)}


def load_provider_dimensions(patterns):
    """Read ambientCG detail pages; return declared dimensions in centimetres."""
    dimensions, files = {}, []
    for pattern in patterns:
        for name in sorted(glob.glob(str(pathlib.Path(pattern).expanduser()))):
            document = json.loads(pathlib.Path(name).read_text(encoding="utf-8"))
            files.append(pathlib.Path(name).name)
            for asset in document.get("assets", []):
                size = asset.get("dimensions") or {}
                width, height = size.get("width"), size.get("height")
                if not (isinstance(width, (int, float)) and isinstance(height, (int, float))
                        and width > 0 and height > 0):
                    continue
                previous = dimensions.get(asset.get("id"))
                value = [float(width), float(height)]
                if previous is not None and previous != value:
                    raise ValueError(f"conflicting provider dimensions for {asset.get('id')}")
                dimensions[asset.get("id")] = value
    return dimensions, files


def scale_audit(materials, provider_dimensions):
    rows, status_counts, missing_by_category = {}, {}, {}
    densities = {"source": {"x": [], "y": []}, "web": {"x": [], "y": []}}
    conflicts, missing_scales = [], []
    for identity, material in sorted(materials.items()):
        declared = material.get("declared_scale_cm")
        provider = (provider_dimensions.get(material["source_id"])
                    if material.get("provider") == "ambientCG" else None)
        if declared and provider:
            status = ("declared_matches_provider"
                      if all(abs(a - b) <= 0.01 for a, b in zip(declared, provider))
                      else "declared_conflicts_with_provider")
            if status.endswith("conflicts_with_provider"):
                conflicts.append({"id": identity, "declared": declared, "provider": provider})
        elif declared:
            status = "declared_without_provider_record"
        elif provider:
            status = "provider_record_not_in_registry"
            missing_scales.append({"id": identity, "provider": provider})
        else:
            status = "undeclared"
        status_counts[status] = status_counts.get(status, 0) + 1
        if not declared:
            category = material.get("category", "unknown")
            missing_by_category[category] = missing_by_category.get(category, 0) + 1
        entry = {"status": status, "declared_scale_cm": declared,
                 "provider_scale_cm": provider, "densities": []}
        if declared:
            for variant in material.get("variants", []):
                if variant.get("role") != "base_color":
                    continue
                width_px, height_px = variant["pixels"]
                density = [width_px / declared[0], height_px / declared[1]]
                nonuniform = abs(density[0] / density[1] - 1.0) > 0.05
                entry["densities"].append({"path": variant["path"],
                                           "pixels": variant["pixels"],
                                           "px_per_cm": [round(value, 3) for value in density],
                                           "nonuniform": nonuniform})
                bucket = ("web" if pathlib.PurePosixPath(variant["path"]).stem.startswith("web-")
                          else "source")
                densities[bucket]["x"].append(density[0])
                densities[bucket]["y"].append(density[1])
        rows[identity] = entry

    def density_summary(values):
        if not values:
            return None
        return {"count": len(values), "min": round(min(values), 3),
                "median": round(statistics.median(values), 3),
                "max": round(max(values), 3)}

    return {
        "provider_record_files": [],
        "status_counts": status_counts,
        "missing_scale_by_category": dict(sorted(missing_by_category.items())),
        "texel_density_px_per_cm": {bucket: {"x": density_summary(values["x"]),
                                             "y": density_summary(values["y"])}
                                    for bucket, values in densities.items()},
        "conflicts": conflicts,
        "provider_scales_missing_from_registry": missing_scales,
        "materials": rows,
    }


def header_audit(root, material):
    """Read image headers only; compare recorded pixels and format with bytes."""
    checked, mismatches = 0, []
    expected_formats = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}
    for variant in material.get("variants", []):
        try:
            path = safe_path(root, variant["path"])
            with Image.open(path) as image:
                size = list(image.size)
                fmt = image.format
        except (OSError, ValueError) as exc:
            mismatches.append({"path": variant["path"], "reason": f"cannot read header: {exc}"})
            continue
        checked += 1
        expected = variant.get("pixels")
        if size != expected:
            mismatches.append({"path": variant["path"], "recorded": expected, "actual": size})
        suffix = path.suffix.lower()
        if suffix in expected_formats and fmt != expected_formats[suffix]:
            mismatches.append({"path": variant["path"], "recorded_format": suffix,
                               "actual_format": fmt})
    return {"checked": checked, "mismatches": mismatches}


def analyze_material(root, material, max_side, analysis_side):
    base = variant_for_role(material, "base_color")
    normal = variant_for_role(material, "normal_gl")
    result = {"id": material["id"], "source_id": material["source_id"],
              "provider": material["provider"], "category": material["category"],
              "declared_scale_cm": material.get("declared_scale_cm"),
              "base_color": None, "normal_gl": None, "seams": None,
              "phash_base": None, "phash_normal": None, "hist64": None,
              "grid16": None, "grid_std": None,
              "headers_checked": 0, "header_mismatches": []}
    audit = header_audit(root, material)
    result["headers_checked"] = audit["checked"]
    result["header_mismatches"] = audit["mismatches"]
    if base:
        image = _open_image(root, base["path"], max_side)
        result["base_color"] = {"path": base["path"], "sha256": base["sha256"],
                                "pixels": base["pixels"]}
        result["seams"] = seam_metrics(image)
        small = _open_image(root, base["path"], analysis_side)
        result["phash_base"] = f"{perceptual_hash(small):016x}"
        result["hist64"] = color_histogram(small)
        grid, deviation = gray_grid(small)
        result["grid16"] = grid
        result["grid_std"] = round(deviation, 3)
    if normal:
        small = _open_image(root, normal["path"], analysis_side)
        result["normal_gl"] = {"path": normal["path"], "sha256": normal["sha256"],
                               "pixels": normal["pixels"]}
        result["phash_normal"] = f"{perceptual_hash(small):016x}"
    return result


def pair_metrics(left, right):
    base_distance = (int(left["phash_base"], 16) ^ int(right["phash_base"], 16)).bit_count()
    normal_distance = (int(left["phash_normal"], 16) ^ int(right["phash_normal"], 16)).bit_count() \
        if left["phash_normal"] and right["phash_normal"] else None
    histogram = sum(min(a, b) for a, b in zip(left["hist64"], right["hist64"])) / 4096.0
    correlation = (grid_correlation(left["grid16"], right["grid16"])
                   if min(left["grid_std"], right["grid_std"]) >= 2.0 else 0.0)
    reasons = []
    if (base_distance <= 6 and histogram >= 0.80 and correlation >= 0.90
            and min(left["grid_std"], right["grid_std"]) >= 2.0):
        reasons.append("near_duplicate")
    elif (base_distance <= 10 and histogram >= 0.50 and correlation >= 0.85
          and min(left["grid_std"], right["grid_std"]) >= 2.0):
        reasons.append("lookalike")
    if (normal_distance is not None and normal_distance <= 6
            and min(left["grid_std"], right["grid_std"]) >= 2.0
            and (base_distance <= 20 or correlation >= 0.70)):
        reasons.append("structural_family")
    return {"base_hamming": base_distance, "normal_hamming": normal_distance,
            "histogram_intersection": round(histogram, 4),
            "grid_correlation": round(correlation, 4), "reasons": reasons}


def pair_audit(materials, top):
    entries = [value for value in materials.values() if value.get("base_color")]
    exact = {}
    for entry in entries:
        exact.setdefault(entry["base_color"]["sha256"], []).append(entry["id"])
    exact_groups = sorted((sorted(group) for group in exact.values() if len(group) > 1),
                          key=lambda group: (-len(group), group))
    pairs = []
    for index, left in enumerate(entries):
        for right in entries[index + 1:]:
            metrics = pair_metrics(left, right)
            if metrics["reasons"]:
                pairs.append({"a": left["id"], "b": right["id"],
                              "categories": [left["category"], right["category"]],
                              **metrics})
    priority = {"near_duplicate": 0, "lookalike": 1, "structural_family": 2}
    pairs.sort(key=lambda pair: (min(priority[reason] for reason in pair["reasons"]),
                                 pair["base_hamming"],
                                 pair["normal_hamming"]
                                 if pair["normal_hamming"] is not None else 99))
    closest = []
    for index, left in enumerate(entries):
        for right in entries[index + 1:]:
            metrics = pair_metrics(left, right)
            closest.append({"a": left["id"], "b": right["id"], **metrics})
    closest.sort(key=lambda pair: (pair["base_hamming"],
                                   -pair["histogram_intersection"],
                                   -pair["grid_correlation"]))
    return {"exact_base_color_groups": exact_groups,
            "candidates": pairs, "closest": closest[:max(1, top)]}


def write_contact_sheet(root, materials, pairs, path, thumb=128):
    """Write a local-only side-by-side sheet for the strongest candidates."""
    rows = []
    for pair in pairs[:12]:
        left = materials.get(pair["a"])
        right = materials.get(pair["b"])
        if not left or not right or not left.get("base_color") or not right.get("base_color"):
            continue
        left_image = _open_image(root, left["base_color"]["path"], thumb)
        right_image = _open_image(root, right["base_color"]["path"], thumb)
        rows.append((pair, left_image, right_image))
    if not rows:
        return False
    label_height = 34
    sheet_width = max(thumb * 2 + 18, 620)
    sheet = Image.new("RGB", (sheet_width, len(rows) * (thumb + label_height) + 8),
                      (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    for index, (pair, left_image, right_image) in enumerate(rows):
        top = 8 + index * (thumb + label_height)
        sheet.paste(left_image, (6, top + label_height))
        sheet.paste(right_image, (thumb + 12, top + label_height))
        reasons = ",".join(pair["reasons"])
        draw.text((6, top + 4),
                  f"{pair['a']} | {pair['b']} | {reasons} base={pair['base_hamming']} "
                  f"normal={pair['normal_hamming']} corr={pair['grid_correlation']}",
                  fill=(230, 230, 230))
    sheet.save(path)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, type=pathlib.Path,
                        help="JSON exported by surface_inventory.py")
    parser.add_argument("--source", required=True, type=pathlib.Path,
                        help="local asset root containing the relative variant paths")
    parser.add_argument("--output", required=True, type=pathlib.Path,
                        help="new JSON report outside the source root")
    parser.add_argument("--provider-details", nargs="*", default=[],
                        help="ambientCG detail JSON files or globs (optional)")
    parser.add_argument("--contact-sheet", type=pathlib.Path,
                        help="optional local PNG with the strongest lookalike pairs")
    parser.add_argument("--max-side", type=int, default=256,
                        help="maximum edge for seam analysis (default: 256)")
    parser.add_argument("--analysis-side", type=int, default=128,
                        help="maximum edge for perceptual hashes (default: 128)")
    parser.add_argument("--top", type=int, default=20,
                        help="number of closest pairs to keep (default: 20)")
    args = parser.parse_args()

    root = args.source.resolve(strict=True)
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    if registry.get("schema") != "nwe.surface.registry.v1":
        parser.error("--registry must be exported by surface_inventory.py")
    materials_in = registry.get("materials", {})
    if not isinstance(materials_in, dict) or not materials_in:
        parser.error("registry contains no verified materials")
    if args.output.resolve().is_relative_to(root):
        parser.error("output must be outside the source root")
    if args.contact_sheet and args.contact_sheet.resolve().is_relative_to(root):
        parser.error("contact sheet must be outside the source root")

    provider_dimensions, provider_files = load_provider_dimensions(args.provider_details)
    materials = {}
    for identity, material in sorted(materials_in.items()):
        materials[identity] = analyze_material(root, material, args.max_side,
                                               args.analysis_side)
    scale = scale_audit(materials_in, provider_dimensions)
    scale["provider_record_files"] = provider_files
    seams = {"max_side": args.max_side, "flagged": [], "worst": []}
    for entry in materials.values():
        if not entry["seams"]:
            continue
        horizontal = entry["seams"]["horizontal"]
        vertical = entry["seams"]["vertical"]
        if horizontal["flagged"] or vertical["flagged"]:
            seams["flagged"].append({"id": entry["id"], "horizontal": horizontal,
                                     "vertical": vertical})
    ranked = sorted(
        (entry for entry in materials.values() if entry["seams"]),
        key=lambda entry: max(entry["seams"]["horizontal"]["seam"],
                              entry["seams"]["vertical"]["seam"]), reverse=True)
    seams["worst"] = [{"id": entry["id"], "category": entry["category"],
                       "horizontal": entry["seams"]["horizontal"],
                       "vertical": entry["seams"]["vertical"]} for entry in ranked[:args.top]]
    pairs = pair_audit(materials, args.top)
    headers = {"checked": sum(entry["headers_checked"] for entry in materials.values()),
               "mismatches": [mismatch for entry in materials.values()
                              for mismatch in entry["header_mismatches"]]}

    report = {"schema": "nwe.surface.quality.v1",
              "material_count": len(materials),
              "scale": scale,
              "seams": seams,
              "headers": headers,
              "duplicates": pairs}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, sort_keys=True, indent=2, ensure_ascii=False)
        handle.write("\n")
    if args.contact_sheet and write_contact_sheet(root, materials,
                                                   pairs["candidates"],
                                                   args.contact_sheet):
        print(f"contact sheet: {args.contact_sheet}")

    conflicts = len(scale["conflicts"])
    missing_scales = len(scale["provider_scales_missing_from_registry"])
    header_failures = len(headers["mismatches"])
    print(f"{len(materials)} materials; {headers['checked']} headers; "
          f"{header_failures} header mismatches; {len(seams['flagged'])} seam flags; "
          f"{len(pairs['candidates'])} lookalike candidates; "
          f"{conflicts} scale conflicts; {missing_scales} provider scales missing")
    return int(bool(conflicts or missing_scales or header_failures))


if __name__ == "__main__":
    sys.exit(main())
