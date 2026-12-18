"""Emit the concrete scale-correction contract for LUMEN and model owners.

The Nannestad runtime audit measured three materials whose provider patch is
repeated at the wrong physical size. This tool writes the correction as a
machine-readable contract: current tile, recommended tile (the provider patch),
the UV multiplier, the expected feature size and the owner. It changes no
geometry, no renderer source and no model; it only states the correction that
LUMEN (UV/catalog) or the model owner (embedded maps) must apply.

Bindings are separated by who can fix them:

* ``uv`` and ``catalog_tile`` - LUMEN can apply the UV transform or tile size;
* ``embedded_glb`` - the texture is baked into a model; the model owner must
  re-export it. SURFACE does not edit those GLBs.

Example::

    python3 tools/visual-data/surface_scale_corrections.py \\
        --output /tmp/nwe-scale-corrections.json
    python3 tools/visual-data/surface_scale_corrections.py \\
        --check /tmp/nwe-scale-corrections.json
"""
import argparse
import json
import pathlib
import sys

SCHEMA = "nwe.surface.scale-correction-contract/1"
EVIDENCE_DATE = "2026-12-16"

CORRECTIONS = (
    {
        "asset_id": "polyhaven/grey_roof_01",
        "source_extent_m": 8.0,
        "source_evidence": "Poly Haven provider record, 8000 mm "
                           "(local API snapshot ~/.cache/nwe92/polyhaven.json)",
        "measured_feature": {"axis": "rows", "period_px": 38, "image_px": 1024,
                             "method": "autocorrelation of 1K luminance row profile; "
                                       "image measurement, not survey"},
        "bindings": (
            {"id": "rooflines.gabled_faces", "kind": "uv",
             "file": "apps/world-viewer/src/explore/roofLines.mjs", "line": 29,
             "current_tile_m": 2.4, "owner": "LUMEN",
             "operation": "divide world-metre UVs by 8.0 instead of 2.4"},
            {"id": "catalog.building_roofs", "kind": "catalog_tile",
             "file": "apps/world-viewer/public/assets/materials/polyhaven/manifest.json",
             "line": 104, "current_tile_m": 4.0, "owner": "SURFACE/LUMEN",
             "operation": "set the building_roofs tile_size_m to 8.0"},
            {"id": "smedstuvegen.roof_embedded", "kind": "embedded_glb",
             "file": "tools/visual-data/build_smedstuvegen_housing.py", "line": 197,
             "current_tile_m": 2.2, "owner": "model owner",
             "operation": "re-export the GLB with the provider-scale UVs or rebake "
                          "the embedded map at 8.0 m"},
        ),
    },
    {
        "asset_id": "polyhaven/weathered_plank_siding",
        "source_extent_m": 1.57,
        "source_evidence": "Poly Haven provider record, 1570 mm "
                           "(local API snapshot ~/.cache/nwe92/polyhaven.json)",
        "measured_feature": {"axis": "rows", "period_px": 147, "image_px": 1024,
                             "method": "autocorrelation of 1K luminance row profile; "
                                       "image measurement, not survey"},
        "bindings": (
            {"id": "catalog.building_walls", "kind": "catalog_tile",
             "file": "apps/world-viewer/public/assets/materials/polyhaven/manifest.json",
             "line": 73, "current_tile_m": 4.0, "owner": "SURFACE/LUMEN",
             "operation": "set the building_walls tile_size_m to 1.57"},
            {"id": "smedstuvegen.wall_embedded", "kind": "embedded_glb",
             "file": "tools/visual-data/build_smedstuvegen_housing.py", "line": 200,
             "current_tile_m": 1.1, "owner": "model owner",
             "operation": "re-export the GLB with the provider-scale UVs or rebake "
                          "the embedded map at 1.57 m"},
            {"id": "smedstuvegen.accent_embedded", "kind": "embedded_glb",
             "file": "tools/visual-data/build_smedstuvegen_housing.py", "line": 203,
             "current_tile_m": 1.1, "owner": "model owner",
             "operation": "re-export the GLB with the provider-scale UVs or rebake "
                          "the embedded map at 1.57 m"},
        ),
    },
    {
        "asset_id": "polyhaven/brick_wall_001",
        "source_extent_m": 3.0,
        "source_evidence": "Poly Haven provider record, 3000 mm "
                           "(local API snapshot ~/.cache/nwe92/polyhaven.json)",
        "measured_feature": {"axis": "columns", "period_px": 70, "image_px": 1024,
                             "method": "autocorrelation of 1K luminance column profile; "
                                       "image measurement, not survey"},
        "bindings": (
            {"id": "landmarks.generic_masonry", "kind": "uv",
             "file": "apps/world-viewer/src/explore/landmarks.mjs", "line": 16,
             "current_tile_m": 4 / 3, "owner": "LUMEN",
             "operation": "set texture.repeat to 1.0 instead of 4/3"},
            {"id": "architecture.school_pale_brick", "kind": "uv",
             "file": "apps/world-viewer/src/explore/architecture.mjs", "line": 115,
             "current_tile_m": 4 / 2.38, "owner": "LUMEN",
             "operation": "the Blender UVs span 4 m; multiply by 4/3.0 = 1.333 instead "
                          "of 2.38 so one scan covers 3.0 m"},
        ),
        "compliant_bindings": (
            {"id": "frontage.study_facade", "file": "apps/world-viewer/src/explore/frontage.mjs",
             "line": 160, "tile_m": 3.0,
             "note": "u/3 and y/3 already match the three-metre scan"},
        ),
    },
)


def rounded(value, digits=4):
    return round(value, digits)


def binding_record(correction, binding):
    source = correction["source_extent_m"]
    current = binding["current_tile_m"]
    period_px = correction["measured_feature"]["period_px"]
    image_px = correction["measured_feature"]["image_px"]
    source_period_m = period_px / image_px * source
    record = {key: binding[key] for key in
              ("id", "kind", "file", "line", "current_tile_m", "owner", "operation")}
    record.update({
        "asset_id": correction["asset_id"],
        "source_extent_m": source,
        "recommended_tile_m": source,
        "correction_factor": rounded(source / current),
        "uv_multiplier": rounded(current / source),
        "current_feature_m": rounded(source_period_m * current / source),
        "recommended_feature_m": rounded(source_period_m),
        "lumen_fixable": binding["kind"] in ("uv", "catalog_tile"),
        "preserve_geometry": True,
    })
    return record


def build_contract():
    corrections = []
    bindings = []
    for correction in CORRECTIONS:
        record = {key: correction[key] for key in
                  ("asset_id", "source_extent_m", "source_evidence", "measured_feature")}
        record["source_period_m"] = rounded(
            correction["measured_feature"]["period_px"]
            / correction["measured_feature"]["image_px"] * correction["source_extent_m"])
        record["bindings"] = [binding_record(correction, binding)
                              for binding in correction["bindings"]]
        bindings.extend(record["bindings"])
        if "compliant_bindings" in correction:
            record["compliant_bindings"] = list(correction["compliant_bindings"])
        corrections.append(record)
    return {
        "schema": SCHEMA,
        "evidence_date": EVIDENCE_DATE,
        "purpose": "Correct the physical material scale without changing building "
                   "geometry: UV transforms, catalog tile sizes and model re-exports only.",
        "geometry_policy": {"changed": False,
                            "statement": "No footprint, height, position or mesh is "
                                         "changed; only texture UV scale or embedded map "
                                         "scale."},
        "bindings": bindings,
        "corrections": corrections,
        "summary": {
            "assets": len(corrections),
            "bindings": len(bindings),
            "lumen_fixable": sum(1 for row in bindings if row["lumen_fixable"]),
            "model_owner": sum(1 for row in bindings if not row["lumen_fixable"]),
            "preserve_geometry": all(row["preserve_geometry"] for row in bindings),
        },
        "limits": [
            "Tile sizes come from provider records and image measurements, not from a survey.",
            "The embedded-GLB entries can only be fixed by the model owner; SURFACE does not "
            "rewrite those models.",
            "The contract states a correction; it does not prove that LUMEN applied it.",
        ],
    }


def validate(document):
    errors = []
    if document.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA}")
    rows = document.get("bindings")
    if not isinstance(rows, list) or not rows:
        errors.append("bindings must be a non-empty list")
        rows = []
    if document.get("geometry_policy", {}).get("changed") is not False:
        errors.append("geometry_policy.changed must be false")
    seen = set()
    for row in rows:
        identity = row.get("id")
        if identity in seen:
            errors.append(f"duplicate binding id {identity}")
        seen.add(identity)
        if row.get("recommended_tile_m") != row.get("source_extent_m"):
            errors.append(f"{identity}: recommended tile must equal the source extent")
        if not row.get("preserve_geometry"):
            errors.append(f"{identity}: preserve_geometry must be true")
        current, source = row.get("current_tile_m"), row.get("source_extent_m")
        if not (isinstance(current, (int, float)) and current > 0
                and isinstance(source, (int, float)) and source > 0):
            errors.append(f"{identity}: tile sizes must be positive")
            continue
        if abs(row.get("correction_factor", 0) - source / current) > 1e-3:
            errors.append(f"{identity}: correction_factor mismatch")
        if abs(row.get("uv_multiplier", 0) - current / source) > 1e-3:
            errors.append(f"{identity}: uv_multiplier mismatch")
        if row.get("lumen_fixable") and "LUMEN" not in row.get("owner", ""):
            errors.append(f"{identity}: LUMEN-fixable binding needs a LUMEN owner")
        if not row.get("lumen_fixable") and "LUMEN" in row.get("owner", ""):
            errors.append(f"{identity}: non-LUMEN binding cannot be owned by LUMEN")
        for key in ("file", "operation", "kind"):
            if not row.get(key):
                errors.append(f"{identity}: missing {key}")
    text = json.dumps(document).lower()
    for denied in ("meshstandardmaterial", "nodematerial", "wgsl", "glsl", "tsl"):
        if denied in text:
            errors.append(f"renderer-specific value {denied!r}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=pathlib.Path)
    parser.add_argument("--check", type=pathlib.Path)
    args = parser.parse_args()
    if args.output:
        contract = build_contract()
        errors = validate(contract)
        if errors:
            for error in errors:
                print("ERROR", error)
            return 1
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(contract, f, indent=2, sort_keys=True)
            f.write("\n")
        print(json.dumps(contract["summary"], sort_keys=True))
        return 0
    if args.check:
        errors = validate(json.loads(args.check.read_text(encoding="utf-8")))
        for error in errors[:20]:
            print("ERROR", error)
        print("corrections", "PASS" if not errors else "FAIL", len(errors), "errors")
        return 0 if not errors else 1
    parser.error("nothing to do")


if __name__ == "__main__":
    sys.exit(main())
