"""Propose physical scale for materials that lack a provider-declared size.

This is a bounded, offline estimate - never a calibration. For each registry
material with no declared scale it decodes the largest base-color variant to at
most ``--max-side`` pixels, measures the dominant period of the row and column
luminance profiles by autocorrelation, and converts a period to metres only
when a documented structure prior exists for that material family (brick
course, roof-tile pitch, plank width, paving unit, metal seam, concrete
element). The prior is a range, so the result is an extent range with low
confidence.

Rules:

* a material with a provider-declared size is never re-estimated;
* no prior, weak periodicity, fewer than three repetitions or an implausible
  extent leaves the axis unknown;
* a full ``[x, y]`` estimate requires both axes and agreement between them;
* estimates are labelled ``estimated`` with their prior and uncertainty, and
  are never written back into the provider registry.

Example::

    python3 tools/visual-data/surface_scale.py \\
        --source /tmp/nwe-surface-registry.json --assets "$HOME/.cache/nwe92" \\
        --output /tmp/nwe-surface-scale.json
"""
import argparse
import json
import math
import pathlib

from PIL import Image

MIN_LAG = 6
MIN_REPETITIONS = 3
MIN_ACF = 0.30
MIN_PROMINENCE = 0.10
MIN_EXTENT = 0.10
MAX_EXTENT = 20.0
AGREEMENT = 0.35

# A prior is a physical size range for one repeating structure, keyed by
# generic material-family words. It is not a measurement and does not assert
# that the family is correct.
PRIORS = (
    {"id": "brick.course", "needles": ("brick", "tegl"), "axis": "y",
     "size_m": (0.065, 0.10), "label": "brick course height including mortar"},
    {"id": "brick.length", "needles": ("brick", "tegl"), "axis": "x",
     "size_m": (0.17, 0.25), "label": "brick length including mortar"},
    {"id": "roof.tile_pitch", "needles": ("roofingtile", "roofing", "roof"),
     "axis": "y", "size_m": (0.25, 0.45), "label": "roof tile pitch"},
    {"id": "wood.board", "needles": ("plank", "wood", "board"), "axis": "y",
     "size_m": (0.08, 0.30), "label": "board width"},
    {"id": "paving.unit", "needles": ("paving", "pavement", "pavingstone"),
     "axis": "x", "size_m": (0.10, 0.40), "label": "paving unit"},
    {"id": "metal.seam", "needles": ("metal", "corrugated"), "axis": "x",
     "size_m": (0.15, 0.60), "label": "sheet seam"},
    {"id": "concrete.element", "needles": ("concrete",), "axis": "x",
     "size_m": (0.20, 0.80), "label": "concrete element"},
)


def safe_path(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"variant escapes the asset root: {relative}")
    return path


def load_profile(path, max_side):
    """Return (luminance rows, columns, original size) bounded by max_side."""
    with Image.open(path) as image:
        original = list(image.size)
        image.draft("L", (max_side, max_side))
        gray = image.convert("L")
        gray.thumbnail((max_side, max_side), Image.Resampling.BOX)
        width, height = gray.size
        getter = getattr(gray, "get_flattened_data", None)
        pixels = list(getter()) if getter else list(gray.getdata())
    rows = [sum(pixels[y * width:(y + 1) * width]) / width for y in range(height)]
    columns = [sum(pixels[y * width + x] for y in range(height)) / height for x in range(width)]
    return rows, columns, original


def autocorrelation(profile):
    n = len(profile)
    mean = sum(profile) / n
    centered = [value - mean for value in profile]
    result = [0.0] * n
    for lag in range(n):
        left, right = centered[:n - lag], centered[lag:]
        energy_left = sum(value * value for value in left)
        energy_right = sum(value * value for value in right)
        if energy_left > 0 and energy_right > 0:
            result[lag] = (sum(a * b for a, b in zip(left, right))
                           / math.sqrt(energy_left * energy_right))
    return result


def dominant_period(profile, min_lag=MIN_LAG):
    """Strongest periodic lag with at least MIN_REPETITIONS and its prominence."""
    n = len(profile)
    if n < min_lag * MIN_REPETITIONS:
        return None
    acf = autocorrelation(profile)
    best = None
    for lag in range(min_lag, n // MIN_REPETITIONS + 1):
        if not (acf[lag] >= acf[lag - 1] and acf[lag] >= acf[lag + 1]):
            continue
        if acf[lag] < MIN_ACF:
            continue
        low, high = max(min_lag, int(lag * 0.7)), min(n - 1, int(lag * 1.3))
        neighbours = [acf[k] for k in range(low, high + 1) if abs(k - lag) > 2]
        baseline = sum(neighbours) / len(neighbours) if neighbours else 0.0
        prominence = acf[lag] - baseline
        if prominence < MIN_PROMINENCE:
            continue
        if best is None or acf[lag] > best[1]:
            best = (lag, acf[lag], prominence)
    return None if best is None else {"period_px": best[0], "acf": round(best[1], 4),
                                      "prominence": round(best[2], 4)}


def prior_for(material, axis):
    name = (material.get("source_id") or "").lower()
    for prior in PRIORS:
        if prior["axis"] != axis:
            continue
        if any(needle in name for needle in prior["needles"]):
            return prior
    return None


def axis_estimate(period, axis_pixels, prior):
    if not period or not prior:
        return None
    low, high = prior["size_m"]
    scale = axis_pixels / period["period_px"]
    extent = (low * scale, high * scale)
    if extent[1] < MIN_EXTENT or extent[0] > MAX_EXTENT:
        return None
    return {"prior": prior["id"], "prior_label": prior["label"],
            "prior_size_m": [low, high], "period_px": period["period_px"],
            "acf": period["acf"], "prominence": period["prominence"],
            "extent_m_range": [round(extent[0], 3), round(extent[1], 3)],
            "image_axis_px": axis_pixels}


def analyze(material, assets, max_side):
    if material.get("declared_scale_cm"):
        return {"id": material["id"], "status": "provider-declared",
                "extent_m": [material["declared_scale_cm"][0] / 100,
                             material["declared_scale_cm"][1] / 100]}
    base = [v for v in material["variants"] if v["role"] == "base_color"]
    if not base:
        return {"id": material["id"], "status": "unknown", "reason": "no base color"}
    variant = max(base, key=lambda v: v["pixels"][0] * v["pixels"][1])
    try:
        rows, columns, original = load_profile(safe_path(assets, variant["path"]), max_side)
    except (OSError, ValueError) as exc:
        return {"id": material["id"], "status": "unknown", "reason": type(exc).__name__}
    y_period = dominant_period(rows)
    x_period = dominant_period(columns)
    x = axis_estimate(x_period, original[0], prior_for(material, "x"))
    y = axis_estimate(y_period, original[1], prior_for(material, "y"))
    result = {"id": material["id"], "source_id": material["source_id"],
              "variant": variant["path"], "image_px": original, "axes": {}}
    if x:
        result["axes"]["x"] = x
    if y:
        result["axes"]["y"] = y
    if x and y:
        centre_x = sum(x["extent_m_range"]) / 2
        centre_y = sum(y["extent_m_range"]) / 2
        if abs(centre_x - centre_y) / max(centre_x, centre_y) <= AGREEMENT:
            result["status"] = "estimated"
            result["extent_m_range"] = {"x": [round(v, 3) for v in x["extent_m_range"]],
                                        "y": [round(v, 3) for v in y["extent_m_range"]]}
            result["uncertainty_m"] = {
                "x": round((x["extent_m_range"][1] - x["extent_m_range"][0]) / 2, 3),
                "y": round((y["extent_m_range"][1] - y["extent_m_range"][0]) / 2, 3)}
            result["confidence"] = "low"
        else:
            result["status"] = "partial"
            result["reason"] = "x and y estimates disagree"
    elif x or y:
        result["status"] = "partial"
        result["reason"] = "only one axis has a documented structure prior"
    else:
        result["status"] = "unknown"
        result["reason"] = "no credible periodic structure with a prior"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=pathlib.Path)
    parser.add_argument("--assets", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--max-side", type=int, default=512)
    args = parser.parse_args()
    if not 64 <= args.max_side <= 2048:
        parser.error("max-side must be 64..2048")
    registry = json.loads(args.source.read_text(encoding="utf-8"))
    root = args.assets.resolve(strict=True)
    rows = [analyze(material, root, args.max_side)
            for material in registry["materials"].values()]
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    report = {"schema": "nwe.surface.scale-estimates/1",
              "source_schema": registry.get("schema"),
              "method": "bounded base-color decode, luminance autocorrelation, "
                        "documented structure prior range",
              "limits": ["Estimates are not measurements and are never written to the "
                         "provider registry.",
                         "A prior describes a material family, not the actual asset; the "
                         "extent range includes prior and period uncertainty.",
                         "Only two axes with independent priors can produce a full extent."],
              "counts": counts, "materials": rows}
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
