"""Run the isolated envelope experiment on every complete way of a verified 1 km release."""

import argparse
import json
import math
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rasterio
from nwe_compiler.acquisition import osm_contract, sha256_bytes
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_ingest import check_crs, read_las_tile
from nwe_compiler.reconstruction_release_building_probe import (
    digest,
    footprint_snapshot,
    replay_osm_snapshot,
)
from nwe_compiler.reconstruction_release_layers import extract_release_layers
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import shape

from photo_first_surface import write_ply
from photo_surface_patches import read_ply
from ramstad_envelope import candidate, evaluation
from ramstad_native import CRS
from ramstad_review import request_map
from ramstad_support import measure, secondary_photo, support
from ramstad_trial import verify_export
from shell_residual import summarize

PRIMARY = "photo-5997"
BOUNDS = (611155, 6677120, 612155, 6678120)
ARCHIVE = "f9b6584141f5f606416137556d97dacd4a994511bcce8f201408f1e73955b0f0"
ORIGIN = np.array([BOUNDS[0], BOUNDS[3], 180.0])


def crop(bounds):
    w, s, e, n = bounds
    left, bottom = math.floor(w - 3), math.floor(s - 3)
    right, top = math.ceil(e + 3), math.ceil(n + 3)
    return Grid(left, top, 0.25, (right - left) * 4, (top - bottom) * 4)


def prepare(archive, replay, temp):
    if digest(archive) != ARCHIVE:
        raise ValueError("incorrect district archive")
    with zipfile.ZipFile(archive) as z:
        m, files = extract_release_layers(z, temp)
    if tuple(m["bounds_epsg25832"]) != BOUNDS or m["vertical_datum"] != "NN2000":
        raise ValueError("unexpected district bounds or vertical datum")
    raw = replay_osm_snapshot(replay, ARCHIVE, osm_contract(BOUNDS).request_url)
    features, skipped = footprint_snapshot(raw, BOUNDS)
    polys = {f["id"]: shape(f["geometry"]) for f in features}
    if not polys or len(polys) != len(features):
        raise ValueError("expected distinct complete outlines")
    grids = {k: crop(p.bounds) for k, p in polys.items()}
    samples = {k: {} for k in polys}
    counts = {}
    for name in ("lidar-416", "lidar-417", "photo-5679", PRIMARY):
        # Explicit 1 km budget. No decimation or duplicates at building boundaries.
        full = Grid(BOUNDS[0], BOUNDS[3], 0.25, 4000, 4000)
        xyz, cls, audit = read_las_tile(files[name], full, CRS, max_points=12_000_000)
        xyz = xyz[~np.isin(cls, [7, 18])]
        counts[name] = dict(audit, retained=len(xyz))
        index = cKDTree(xyz[:, :2])
        for k, p in polys.items():
            w, s, e, n = p.bounds
            center = ((w + e) / 2, (s + n) / 2)
            ids = index.query_ball_point(center, max(e - w, n - s) / 2 + 3, p=np.inf, return_sorted=True)
            a = xyz[ids]
            use = (a[:, 0] >= w - 3) & (a[:, 0] <= e + 3) & (a[:, 1] >= s - 3) & (a[:, 1] <= n + 3)
            samples[k][name] = a[use]
        del index, xyz, cls
    for kind in ("dtm", "dom"):
        for suffix, project in (("2pkt", "416"), ("5pkt", "417")):
            key = f"{kind}-{project}"
            with rasterio.open(files[f"{kind}-{suffix}"]) as src:
                check_crs(src.crs, CRS)
                if src.count != 1 or src.transform != rasterio.transform.from_origin(
                    *ORIGIN[:2], 0.25, 0.25
                ):
                    raise ValueError("unexpected native lattice")
                raster = src.read(1, masked=True).astype("float32").filled(np.nan)
                if raster.shape != (4000, 4000):
                    raise ValueError("unexpected native extent")
                raster[raster <= 0] = np.nan
                counts[key] = {"valid": int(np.isfinite(raster).sum())}
                for k, g in grids.items():
                    i, j = int((ORIGIN[1] - g.north) * 4), int((g.west - ORIGIN[0]) * 4)
                    a = np.full(g.shape, np.nan, dtype="float32")
                    r, c = max(0, -i), max(0, -j)
                    subset = raster[i + r : i + g.height, j + c : j + g.width]
                    a[r : r + len(subset), c : c + subset.shape[1]] = subset
                    samples[k][key] = a
    meta = {
        "archive_sha256": ARCHIVE,
        "layers": m["layers"],
        "counts": counts,
        "osm_sha256": sha256_bytes(raw),
        "osm_url": osm_contract(BOUNDS).request_url,
        "skipped": skipped,
        "bounds": BOUNDS,
        "primary": PRIMARY,
        "origin_xyz_epsg25832_nn2000": ORIGIN.tolist(),
        "axes": "east north up metres",
        "attribution": "Kartverket / Geovekst, OpenStreetMap contributors ODbL",
        "wms": request_map("bygningsavgrensning", BOUNDS, 1500),
        "geometry_admitted": False,
    }
    return polys, grids, samples, meta


def vertical_metrics(e):
    good = e[np.isfinite(e)]
    return {
        "total": len(e),
        "predicted": len(good),
        "within": int((abs(good) <= 0.35).sum()),
        "p90_m": float(np.quantile(abs(good), 0.9)) if len(good) else None,
        "rmse_m": float(np.sqrt(np.mean(good**2))) if len(good) else None,
    }


def score_export(report, primary, v, t, q, grid, ground):
    from photo_surface_patches import terrain_at
    from ramstad_edge_audit import on_surface

    err = on_surface(v, t[: report["top_faces"]], q) - q[:, 2]
    high = q[:, 2] - terrain_at(q, grid, ground) > 1.8
    report.setdefault("before_export", report["evaluation"][primary])
    report["evaluation"][primary] = {
        "all": vertical_metrics(err),
        "elevated": vertical_metrics(err[high]),
    }


def process_building(task):
    folder, ident, poly, neighbours, grid, samples, adaptive, primary = task
    clouds = {k: a for k, a in samples.items() if k.startswith(("photo-", "lidar-"))}
    ground = samples["dtm-416"]
    row = {
        "id": ident,
        "area": poly.area,
        "outline": list(poly.exterior.coords),
        "counts": {k: int(contains_xy(poly, *a[:, :2].T).sum()) for k, a in clouds.items()},
    }
    raw = clouds[primary]
    q = raw[evaluation(raw[:, :2]) & contains_xy(poly, *raw[:, :2].T)]
    row["held_out"] = len(q)
    fitted = candidate(clouds, poly, neighbours, grid, ground, primary=primary, adaptive=adaptive)
    v, t, report = fitted
    if v is not None and report["interior_voids"]:
        alt = candidate(
            clouds, poly, neighbours, grid, ground, primary=primary, transitions=True, adaptive=adaptive
        )
        if alt[0] is not None and not alt[2]["interior_voids"]:
            v, t, report = alt
    if v is not None:
        path = folder / (ident.split(":")[-1] + ".ply")
        write_ply(path, v, t, ORIGIN)
        report.update(verify_export(path, ORIGIN, report))
        if report["evaluation"][primary]["all"]["total"] != len(q):
            raise ValueError("changed control set")
        actual_v, actual_t = read_ply(path, ORIGIN)
        score_export(report, primary, actual_v, actual_t, q, grid, ground)
        if not report["interior_voids"]:
            report["exterior_3d"] = summarize(actual_v, actual_t, report["top_faces"], q)
        centers = v[t[: report["top_faces"]]].mean(axis=1)
        # Keep other campaigns separate. The training source cannot corroborate itself.
        values = measure(grid, samples, clouds, centers, secondary="photo-5679")
        if primary == "lidar-416":
            values.pop(primary, None)
            values.pop("dom-416", None)
            values[PRIMARY] = secondary_photo(clouds, centers, PRIMARY)
        report["cross_source"] = {k: support(z, centers) for k, z in values.items()}
    if primary == "lidar-416":
        report["authority"] = "historical-laser-diagnostic"
        report["laser_416_role"] = "training-and-spatial-evaluation"
    row["report"] = report
    (folder / (ident.split(":")[-1] + ".json")).write_text(json.dumps(row, allow_nan=False))
    print(ident, report.get("reason", report["status"]), flush=True)
    return row


def run_buildings(folder, polys, grids, samples, workers, *, adaptive=False, primary=PRIMARY):
    folder.mkdir(parents=True, exist_ok=False)
    ids = sorted(polys, key=lambda k: (-polys[k].area, k))
    tasks = [
        (
            folder,
            k,
            polys[k],
            [p for j, p in polys.items() if j != k and polys[k].distance(p) < 1.8],
            grids[k],
            samples[k],
            adaptive,
            primary,
        )
        for k in ids
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(process_building, tasks))
    return sorted(rows, key=lambda r: r["id"])


def district_report(folder, rows, grids, samples, meta):
    from shapely.geometry import Polygon

    from photo_surface_patches import terrain_at
    from ramstad_edge_audit import (
        bands,
        map_inventory,
        on_surface,
        preview,
        write_review,
    )
    from ramstad_review import square_bbox
    from ramstad_trial_report import result

    primary = meta["primary"]
    label = "LiDAR 416" if primary == "lidar-416" else "fotogeometri 5997"
    groups = {
        "all": {"label": "Bestått med alle punkter", "color": "#00754a", "n": 0},
        "high": {"label": "Bestått bare over 1,8 m", "color": "#2671ae", "n": 0},
        "check": {"label": "Avvik i høyde eller dekning", "color": "#cd651c", "n": 0},
        "hole": {"label": "Hull i takflaten", "color": "#803e91", "n": 0},
        "open": {"label": "Ingen lukket modell", "color": "#485368", "n": 0},
    }
    review = map_inventory()
    experiment = "Tilpasset punktavstand" if meta.get("adaptive") else "Fast rutenett"
    review.update(control=label, revision=experiment + " · " + label)
    for row in rows:
        k = row["id"]
        ident = k.split(":")[-1]
        r = row["report"]
        poly = Polygon(row["outline"])
        bbox = square_bbox(row["outline"], margin=4, minimum=12)
        verdict = result(r, "all", primary)
        group = "open"
        item = {
            "id": ident,
            "area": round(poly.area, 1),
            "bounds": bbox,
            "site": "sentrum",
            "sections": [],
            "verdict": verdict,
            "coverage": r.get("core_coverage"),
            "reason": r.get("reason"),
            "points": " ".join(f"{x - BOUNDS[0]:.2f},{BOUNDS[3] - y:.2f}" for x, y in row["outline"]),
        }
        v, t, q, err = np.empty((0, 3)), np.empty((0, 3), int), np.empty((0, 3)), np.empty(0)
        if "ply" in r:
            group = (
                "hole"
                if r["interior_voids"]
                else "all"
                if verdict == "Bestått"
                else "high"
                if result(r, "elevated", primary) == "Bestått"
                else "check"
            )
            path = folder / r["ply"]
            if verify_export(path, ORIGIN, r)["sha256"] != r["sha256"]:
                raise ValueError("changed district geometry")
            v, t = read_ply(path, ORIGIN)
            t = t[: r["top_faces"]]
            raw = samples[k][primary]
            q = raw[evaluation(raw[:, :2]) & contains_xy(poly, *raw[:, :2].T)]
            if row["held_out"] != len(q):
                raise ValueError("inconsistent control sample")
            err = on_surface(v, t, q) - q[:, 2]
            item.update(
                holes=r["interior_voids"],
                metrics=bands(poly, q, err, terrain_at(q, grids[k], samples[k]["dtm-416"])),
            )
        preview(folder / (ident + ".png"), bbox, poly, v, t, q, err, [])
        item["group"] = group
        groups[group]["n"] += 1
        review["items"].append(item)
    skipped = meta["skipped"]
    closed = len(rows) - groups["open"]["n"]
    review["district"] = {
        "groups": groups,
        "title": "Nannestad sentrum · 1 × 1 km",
        "totals": f"{closed} av {len(rows)} hele omriss ga lukkede volum. "
        f"{skipped.get('source-boundary-clipped', 0)} omriss krysser grensen og "
        f"{skipped.get('building-relations-not-supported', 0)} relasjon er utelatt. "
        f"Alle hele omriss inngår i opptellingen. Hovedkilden er {label}.",
    }
    write_review(folder, review)


def main():
    parser = argparse.ArgumentParser()
    for option in ("archive", "replay", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--recover-from", type=Path)
    parser.add_argument("--cache-only", action="store_true", help="Write per-way arrays for district_profiles")
    parser.add_argument("--primary", choices=(PRIMARY, "lidar-416"), default=PRIMARY)
    parser.add_argument("--adaptive", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= 16:
        parser.error("expected 1 to 16 workers")
    if args.recover_from and (args.primary != PRIMARY or args.adaptive):
        parser.error("recovery requires the fixed photo baseline")
    with TemporaryDirectory() as tmp:
        polys, grids, samples, meta = prepare(args.archive, args.replay, Path(tmp))
    if args.cache_only:
        args.output.mkdir(parents=True, exist_ok=False)
        for ident, arrays in samples.items():
            way = ident.split(":")[-1]
            if not way.isdigit():
                raise ValueError("expected numeric way IDs")
            np.savez(args.output / (way + ".npz"), **arrays)
        (args.output / "sources.json").write_text(json.dumps(meta, indent=2, allow_nan=False))
        return
    meta.update(adaptive=args.adaptive, primary=args.primary)
    if args.recover_from:
        from district_recovery import recover

        rows = recover(args.recover_from, args.output, polys, grids, samples, meta, args.workers)
        meta["recovery"] = "independent laser proposal with photo training support"
    else:
        rows = run_buildings(
            args.output,
            polys,
            grids,
            samples,
            args.workers,
            adaptive=args.adaptive,
            primary=args.primary,
        )
    (args.output / "sources.json").write_text(json.dumps(meta, indent=2, allow_nan=False))
    (args.output / "buildings.json").write_text(json.dumps(rows, allow_nan=False))
    district_report(args.output, rows, grids, samples, meta)


if __name__ == "__main__":
    main()
