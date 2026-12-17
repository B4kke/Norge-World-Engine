"""Rebuild the isolated Ramstad diagnostic envelopes from verified local inputs."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from photo_first_surface import write_ply
from photo_patch_closure import edge_audit
from photo_surface_patches import read_ply
from ramstad_envelope import candidate
from ramstad_native import inventory, load, request_map, sites
from ramstad_support import measure, regional, support


def verify_export(path, origin, report):
    v, t = read_ply(path, origin)
    if len(v) != report["vertices"] or len(t) != report["faces"]:
        raise ValueError("export size")
    _, counts, balance, _ = edge_audit(t)
    if np.any(counts != 2) or np.any(balance):
        raise ValueError("export incidence")
    a, b, c = (v - v.mean(axis=0))[t].transpose(1, 0, 2)
    if np.any(np.linalg.norm(np.cross(b - a, c - a), axis=1) < 1e-8):
        raise ValueError("collapsed triangle after quantization")
    volume = float(np.sum(a * np.cross(b, c)) / 6)
    if volume <= 0 or not np.isclose(volume, report["integral_volume_m3"], rtol=1e-5):
        raise ValueError("export volume mismatch")
    return {
        "ply": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "roundtrip_volume_m3": volume,
    }


def run(args):
    folder = args.output
    folder.mkdir(exist_ok=False, parents=True)
    entries = list(inventory(args.root, args.archives))
    for site, bounds, buildings in sites(args):
        grid, data, audit = load(args.root, entries, bounds)
        origin = np.array([grid.west, grid.north, 180.0])
        rows = {}
        for key, poly in sorted(buildings.items()):
            others = [b for i, b in buildings.items() if i != key and b.distance(poly) < 1.8]
            clouds = regional(data, poly)
            v, t, r = candidate(clouds, poly, others, grid, data["dtm-416"])
            if args.reconcile and (v is None or r["interior_voids"]):
                from change_domain import changed_domain

                domain, conflict = changed_domain(clouds, poly, grid, data["dtm-416"])
                if conflict or v is not None:
                    alt_v, alt_t, alt = candidate(
                        clouds, poly, others, grid, data["dtm-416"], transitions=True, domain=domain
                    )
                    # Select only by topology and support, never evaluation residual.
                    if alt_v is not None and not alt["interior_voids"]:
                        alt["previous_voids"] = r.get("interior_voids")
                        alt["domain_conflict"] = conflict
                        alt["coverage_original"] = alt["projected_area_m2"] / poly.area
                        v, t, r = alt_v, alt_t, alt
            rows[key] = r
            if v is not None:
                path = folder / (key.split(":")[-1] + ".ply")
                write_ply(path, v, t, origin)
                r.update(verify_export(path, origin, r))
                if args.reconcile:
                    from shapely import contains_xy
                    from ramstad_envelope import evaluation
                    from shell_residual import summarize

                    test = clouds["photo-5679"]
                    test = test[evaluation(test[:, :2]) & contains_xy(poly, *test[:, :2].T)]
                    actual_v, actual_t = read_ply(path, origin)
                    if not r["interior_voids"]:
                        r["exterior_3d"] = summarize(actual_v, actual_t, r["top_faces"], test)
                q = v[t[: r["top_faces"]]].mean(axis=1)
                r["cross_source"] = {
                    name: support(z, q) for name, z in measure(grid, data, clouds, q).items()
                }
            print(site, key, r.get("reason", r["status"]), flush=True)
        source = (
            args.address
            if site == "asvegen159"
            else args.evidence / "ramstad-kartverket-1km/photo-5679/footprints.json"
        )
        meta = {
            "origin_xyz_epsg25832_nn2000": origin.tolist(),
            "axes": "east north up metres",
            "bounds": bounds,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "sources": audit,
            "wms": request_map("fkb_bygning", bounds, 1024),
            "geometry_admitted": False,
            "attribution": "Kartverket / Geovekst CC BY 4.0, OpenStreetMap contributors ODbL",
            "note": "Fit from 5679, ground 416. 416 LiDAR tests ridge proposals. Other sources are diagnostics. WMS visual only.",
        }
        if args.reconcile:
            meta["note"] += (
                " Experimental R8. Paired photo/laser disagreement may define a separate domain. "
                "All evaluation queries retain the original outline. Exterior 3D is diagnostic only."
            )
        for suffix, obj in [("", rows), ("-sources", meta)]:
            (folder / (site + suffix + ".json")).write_text(
                json.dumps(obj, indent=2, allow_nan=False) + "\n"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("root", "archives", "evidence", "address", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--reconcile", action="store_true")
    run(parser.parse_args())
