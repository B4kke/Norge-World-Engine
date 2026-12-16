"""Classify why FORGE reconstruction buildings were not exported.

Read-only analysis of a FORGE area report. It derives failure categories from
the recorded statuses, preview reasons, fit quality and coverage; it never
re-runs FORGE, lowers a threshold or edits FORGE's branch. The output is a
machine-readable diagnosis for the FORGE owner.

The classification separates:

* data-limited cases (missing or sparse observations);
* algorithmic or complexity cases (data exists but the model is unsupported);
* conflicting sources (temporal or geometric disagreement);
* boundary/foundation and unstable-fit cases.

Example::

    python3 tools/visual-data/forge_failure_analysis.py \\
        --artifact /tmp/opencode/forge-evidence/extracted \\
        --output /tmp/opencode/forge-failure-analysis.json
"""
import argparse
import json
import pathlib
import sys

SCHEMA = "nwe.surface.forge-failure-analysis/1"

CATEGORY_ORDER = (
    "boundary-support",
    "unstable-fit",
    "complex-roof-or-algorithm",
    "insufficient-roof-coverage",
    "source-conflict",
    "photogeometry-coverage",
    "photogeometry-density",
    "lidar-density",
    "dom-density",
    "unresolved-other",
)

RECOMMENDATIONS = {
    "boundary-support": "Inspect footprint offset, wall/roof outline mismatch and foundation "
                         "support before accepting a shell.",
    "unstable-fit": "Stabilize boundary height estimation across train/validation/test cells; "
                    "do not accept an unstable shell.",
    "complex-roof-or-algorithm": "Extend piecewise planar hypotheses (ridges, hips, dormers) or "
                                 "leave unresolved; never flatten a complex roof.",
    "insufficient-roof-coverage": "Combine DOM and photogeometry roof support and check canopy "
                                  "occlusion; do not lower the coverage gate blindly.",
    "source-conflict": "Apply temporal fusion with capture years and per-source residuals; do "
                       "not average correlated sources.",
    "photogeometry-coverage": "Prefer another verified vintage or source where available; keep "
                              "the coverage gate.",
    "photogeometry-density": "Use a denser campaign or DOM support; do not interpolate points.",
    "lidar-density": "Use photogeometry/DOM for roof support where LiDAR is sparse; keep the "
                     "LiDAR threshold.",
    "dom-density": "Check DOM validity masks and raster alignment; do not fill nodata.",
    "unresolved-other": "Inspect the candidate manually; no single recorded cause dominates.",
}

ASSESSMENT = {
    "boundary-support": "geometry-or-topology",
    "unstable-fit": "algorithmic",
    "complex-roof-or-algorithm": "algorithmic-or-complexity",
    "insufficient-roof-coverage": "mixed",
    "source-conflict": "conflicting-sources",
    "photogeometry-coverage": "data-limited",
    "photogeometry-density": "data-limited",
    "lidar-density": "data-limited",
    "dom-density": "data-limited",
    "unresolved-other": "unknown",
}


def fit(building, key):
    return (building.get("fit_quality") or {}).get(key) or {}


def coverage(building, key):
    value = fit(building, key).get("coverage")
    return value if isinstance(value, (int, float)) else None


def classify(building):
    """Return the recorded causes for one building, in deterministic order."""
    causes = set()
    dom, lidar, photo = fit(building, "dom"), fit(building, "lidar"), fit(building, "photogeometry")
    if lidar.get("status") == "insufficient-points":
        causes.add("lidar-density")
    if dom.get("status") == "insufficient-points":
        causes.add("dom-density")
    if photo.get("status") == "insufficient-points":
        causes.add("photogeometry-density")
    if photo.get("status") == "insufficient-coverage":
        causes.add("photogeometry-coverage")
    if dom.get("status") == "complex-or-unsupported" and photo.get("status") == "complex-or-unsupported":
        causes.add("complex-roof-or-algorithm")
    reason = building.get("preview_reason")
    if reason == "insufficient-roof-coverage":
        causes.add("insufficient-roof-coverage")
    elif reason == "unstable-boundary-height":
        causes.add("unstable-fit")
    elif reason in ("roof-boundary-gap", "insufficient-local-boundary-support"):
        causes.add("boundary-support")
    if building.get("status") == "source-conflict":
        causes.add("source-conflict")
    if not causes:
        causes.add("unresolved-other")
    ordered = [category for category in CATEGORY_ORDER if category in causes]
    return ordered, ordered[0]


def evidence_quality(building):
    """Heuristic fit coverage, not proof of physical data availability."""
    values = [value for value in (coverage(building, "dom"),
                                 coverage(building, "photogeometry")) if value is not None]
    if not values:
        return "data-missing"
    best = max(values)
    if best >= 0.75:
        return "data-present"
    if best >= 0.35:
        return "partial-data"
    return "data-limited"


def analyze_building(area, building):
    categories, primary = classify(building)
    quality = evidence_quality(building)
    if primary == "source-conflict":
        assessment = "conflicting-sources"
    elif quality == "data-missing":
        assessment = "data-missing"
    elif quality == "data-limited" and primary not in ("complex-roof-or-algorithm",
                                                      "unstable-fit", "boundary-support"):
        assessment = "data-limited"
    elif primary == "complex-roof-or-algorithm":
        assessment = "algorithmic-or-complexity" if quality == "data-present" else "mixed"
    else:
        assessment = ASSESSMENT[primary]
    return {
        "area": area,
        "source_id": building.get("source_id"),
        "status": building.get("status"),
        "exported": bool(building.get("exported")),
        "preview_reason": building.get("preview_reason"),
        "primary": primary,
        "categories": categories,
        "assessment": assessment,
        "evidence_quality": quality,
        "fit": {key: {"status": fit(building, key).get("status"),
                      "coverage": coverage(building, key),
                      "holdout_rmse_m": fit(building, key).get("holdout_rmse_m"),
                      "inlier_fraction": fit(building, key).get("inlier_fraction")}
                for key in ("dom", "lidar", "photogeometry")},
        "recommendation": RECOMMENDATIONS[primary],
    }


def analyze_report(report, area=None, variant="F"):
    area = area or report.get("archive", "unknown")
    samples = [sample for sample in report.get("samples", []) if "variants" in sample]
    if not samples:
        raise ValueError("area report has no reconstructed variant")
    if any(variant not in sample["variants"] for sample in samples):
        raise ValueError(f"variant {variant} not present in every reconstructed sample")
    rows = [{**analyze_building(area, building),"photo":sample.get("photo")}
            for sample in samples for building in sample["variants"][variant]["buildings"]]
    exported = [row for row in rows if row["exported"]]
    not_exported = [row for row in rows if not row["exported"]]
    categories, assessments = {}, {}
    for row in not_exported:
        for category in row["categories"]:
            categories[category] = categories.get(category, 0) + 1
        assessments[row["assessment"]] = assessments.get(row["assessment"], 0) + 1
    return {
        "area": area,
        "archive_sha256": report.get("archive_sha256"),
        "variant": variant,
        "count_basis": "object-campaign observations, not unique buildings across campaigns",
        "buildings": len(rows),
        "exported": len(exported),
        "not_exported": len(not_exported),
        "categories": dict(sorted(categories.items(), key=lambda item: -item[1])),
        "assessments": dict(sorted(assessments.items(), key=lambda item: -item[1])),
        "rows": rows,
    }


def find_area_reports(artifact):
    return sorted(artifact.rglob("area-report.json"))


def aggregate(areas):
    categories, assessments = {}, {}
    for area in areas:
        for key, value in area["categories"].items():
            categories[key] = categories.get(key, 0) + value
        for key, value in area["assessments"].items():
            assessments[key] = assessments.get(key, 0) + value
    return {
        "schema": SCHEMA,
        "authority": "recorded diagnostic flags and heuristic priorities, not established root causes",
        "count_basis": "object-campaign observations, not unique buildings across campaigns",
        "areas": [{key: area[key] for key in
                   ("area", "archive_sha256", "variant", "buildings", "exported",
                    "not_exported", "categories", "assessments")} for area in areas],
        "totals": {
            "areas": len(areas),
            "buildings": sum(area["buildings"] for area in areas),
            "exported": sum(area["exported"] for area in areas),
            "not_exported": sum(area["not_exported"] for area in areas),
            "categories": dict(sorted(categories.items(), key=lambda item: -item[1])),
            "assessments": dict(sorted(assessments.items(), key=lambda item: -item[1])),
        },
        "recommendations": {key: RECOMMENDATIONS[key] for key in categories},
        "details": areas,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=pathlib.Path)
    parser.add_argument("--variant", default="F")
    parser.add_argument("--output", required=True, type=pathlib.Path)
    args = parser.parse_args()
    artifact = args.artifact.resolve(strict=True)
    output = args.output.resolve()
    if output.is_relative_to(artifact):
        parser.error("output must be outside the artifact")
    reports = find_area_reports(artifact)
    if not reports:
        parser.error("no area-report.json found")
    areas = [analyze_report(json.loads(path.read_text(encoding="utf-8")), path.parent.name,
                            args.variant) for path in reports]
    document = aggregate(areas)
    with output.open("x", encoding="utf-8") as f:
        json.dump(document, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps(document["totals"], sort_keys=True))


if __name__ == "__main__":
    sys.exit(main())
