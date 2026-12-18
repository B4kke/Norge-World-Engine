"""Compare unmodified live FKB maps with our PLY surfaces and held-out returns."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import STRtree, contains_xy, distance, points, polygons

from edge_profiles import profile, sources
from layer_audit import inventory
from local_relief import relief
from photo_surface_patches import read_ply, terrain_at
from probe import ENDPOINT, ET, fetch
from ramstad_envelope import evaluation
from ramstad_native import inventory as local_inventory
from ramstad_native import load, sites
from ramstad_review import square_bbox
from ramstad_trial import verify_export


def on_surface(v, t, q):
    """Sample actual retained triangles, including holes. Never retriangulate."""
    tri = v[t]
    pairs = STRtree(polygons(tri[:, :, :2])).query(points(q[:, :2]), predicate="intersects")
    i, idx = np.unique(pairs[0], return_index=True)
    a, b, c = tri[pairs[1, idx]].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    if np.any(abs(normal[:, 2]) < 1e-10):
        raise ValueError("degenerate roof triangle")
    z = np.full(len(q), np.nan)
    z[i] = a[:, 2] - np.sum((q[i, :2] - a[:, :2]) * normal[:, :2], axis=1) / normal[:, 2]
    return z


def metrics(err):
    valid = np.isfinite(err)
    return {
        "total": len(err),
        "miss": int((~valid).sum()),
        "within": int((abs(err) <= 0.35).sum()),
        "squared_m2": float(err[valid] @ err[valid]),
    }


def bands(poly, q, err, ground):
    edge = distance(points(q[:, :2]), poly.boundary) < 0.8
    high = q[:, 2] - ground > 1.8
    known = np.isfinite(ground)
    return {
        name: metrics(err[mask])
        for name, mask in (
            ("all", np.ones(len(q), bool)),
            ("edge", edge),
            ("core", ~edge),
            ("edge_high", edge & high & known),
            ("edge_low", edge & ~high & known),
            ("core_high", ~edge & high & known),
            ("core_low", ~edge & ~high & known),
            ("unknown", ~known),
        )
    }


def ridge_baseline(poly, raw, grid, ground):
    """Compare a single symmetric-axis direction with the retained R7 mesh."""
    from scipy.optimize import least_squares

    a = raw[contains_xy(poly, *raw[:, :2].T)]
    test = evaluation(a[:, :2])
    use = (distance(points(a[:, :2]), poly.boundary) >= 0.8) & ~test
    if use.sum() < 40:
        return None
    edges = np.diff(np.array(poly.minimum_rotated_rectangle.exterior.coords), axis=0)
    normal = edges[np.linalg.norm(edges, axis=1).argmin()]
    x = (a[:, :2] - poly.centroid.coords[0]) @ (normal / np.linalg.norm(normal))
    lo, mid, hi = np.quantile(x[use], [0.18, 0.5, 0.82])
    if hi <= lo:
        return None
    z = a[:, 2]

    def err(params):
        h, s, t, m = params
        return h - s * np.maximum(m - x, 0) - t * np.maximum(x - m, 0) - z

    model = least_squares(
        lambda p: err(p)[use],
        [np.median(z[use]), 0.5, 0.5, mid],
        bounds=([-np.inf, 0.08, 0.08, lo], [np.inf, 2, 2, hi]),
        loss="soft_l1",
        f_scale=0.12,
    )
    if not model.success:
        return None
    return bands(poly, a[test], err(model.x)[test], terrain_at(a[test], grid, ground))


def preview(path, bounds, poly, v, t, q, err, sections):
    w, _, e, n = bounds

    def project(a):
        return (a[:, :2] - [w, n]) * [768 / (e - w), -768 / (e - w)]

    image = Image.new("RGB", (768, 768), "#f4f6f8")
    draw = ImageDraw.Draw(image)
    if len(t):
        a, b, c = v[t].transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        normals *= np.sign(normals[:, 2:3])
        light = normals @ [-0.55, 0.55, 0.62] / np.linalg.norm(normals, axis=1)
        xy = project(v)
        for face, l in zip(t, light, strict=True):
            color = tuple(np.clip(np.array([83, 133, 146]) + l * 82, 0, 255).astype(int))
            draw.polygon([tuple(p) for p in xy[face]], fill=color)
    draw.line(list(map(tuple, project(np.asarray(poly.exterior.coords)))), fill="#102f44", width=2)
    for point, r in zip(project(q), err, strict=True):
        if not np.isfinite(r) or abs(r) > 0.35:
            draw.circle(
                tuple(point),
                3,
                fill="#aa19af" if not np.isfinite(r) else "#cd360c" if r > 0 else "#0646ce",
            )
    for sample in sections:
        if "xy" in sample:
            pos = project(np.array([sample["xy"]]))[0]
            draw.circle(tuple(pos), 5, fill="#00ff98", outline="#0b4233", width=2)
    image.save(path)


def map_inventory():
    raw, _ = fetch({"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetCapabilities"})
    layers, _ = inventory(ET.fromstring(raw))
    result = {
        "endpoint": ENDPOINT,
        "capabilities_sha256": hashlib.sha256(raw).hexdigest(),
        "layers": [r for r in layers if r["crs25832"]],
        "items": [],
        "areas": {},
        "themes": json.loads(Path(__file__).with_name("fkb-themes.json").read_text()),
    }
    available = {r["name"] for r in result["layers"] if r["queryable"]}
    for theme in result["themes"]:
        if not available.issuperset(theme["layers"]):
            raise ValueError(f"FKB theme no longer queryable: {theme['name']}")
    return result


def write_review(folder, result):
    rows = [r["metrics"] for r in result["items"] if "metrics" in r]
    if not rows:
        raise ValueError("no closed surfaces")
    result["summary"] = {
        band: {k: sum(row[band][k] for row in rows) for k in rows[0][band]} for band in rows[0]
    }
    encoded = json.dumps(result, allow_nan=False, ensure_ascii=False)
    (folder / "audit.json").write_text(encoded)
    page = Path(__file__).with_name("ramstad_edge_audit.html")
    if page.exists():
        (folder / "index.html").write_text(
            page.read_text().replace("/*DATA*/", encoded.replace("<", r"\u003c"))
        )


def run(args):
    folder = args.output
    folder.mkdir(exist_ok=True, parents=True)
    result = map_inventory()
    entries = list(local_inventory(args.root, args.archives))
    for site, bounds, buildings in sites(args):
        meta = json.loads((args.trial / (site + "-sources.json")).read_text())
        revision = meta.get("revision", "R8" if "Experimental R8" in meta.get("note", "") else "R7")
        if result.setdefault("revision", revision) != revision:
            raise ValueError("mixed trial revisions")
        report = json.loads((args.trial / (site + ".json")).read_text())
        grid, data, audit = load(args.root, entries, bounds)
        if json.loads(json.dumps(audit)) != meta["sources"]:
            raise ValueError("native sources differ from fitted trial")
        source = (
            args.address
            if site == "asvegen159"
            else args.evidence / "ramstad-kartverket-1km/photo-5679/footprints.json"
        )
        if hashlib.sha256(source.read_bytes()).hexdigest() != meta["source_sha256"] or set(
            buildings
        ) != set(report):
            raise ValueError("footprints differ from trial")
        result["areas"][site] = {
            "bounds": bounds,
            "sources": audit,
            "views": relief(folder, site, grid, data),
        }
        raw = data.get("photo-5679", np.empty((0, 3)))
        test = raw[evaluation(raw[:, :2])]
        clouds = sources(data, grid)
        for ident, poly in sorted(buildings.items()):
            r = report[ident]
            bbox = square_bbox(poly.exterior.coords, margin=4, minimum=12)
            item = {
                "id": ident.split(":")[-1],
                "site": site,
                "bounds": bbox,
                "area": round(poly.area, 1),
                "status": r["status"],
                "sections": profile(poly, clouds),
            }
            result["items"].append(item)
            q = test[contains_xy(poly, *test[:, :2].T)]
            v = np.empty((0, 3))
            t = np.empty((0, 3), int)
            err = np.array([])
            if "ply" in r:
                path = args.trial / r["ply"]
                origin = np.array(meta["origin_xyz_epsg25832_nn2000"])
                if verify_export(path, origin, r)["sha256"] != r["sha256"]:
                    raise ValueError("changed mesh")
                v, t = read_ply(path, origin)
                t = t[: r["top_faces"]]
                err = on_surface(v, t, q) - q[:, 2]
                item.update(
                    metrics=bands(poly, q, err, terrain_at(q, grid, data["dtm-416"])),
                    kind=r["model"]["kind"],
                    holes=r["interior_voids"],
                    domain_conflict=bool(r.get("domain_conflict")),
                    coverage_original=r.get("coverage_original", r["core_coverage"]),
                )
                if ident == "osm:way:1006506266":
                    item["ridge_baseline"] = {
                        k: ridge_baseline(poly, a, grid, data["dtm-416"])
                        for k, a in data.items()
                        if k.startswith(("photo-", "lidar-"))
                    }
                if len(q) != r["evaluation"]["photo-5679"]["all"]["total"]:
                    raise ValueError("changed evaluation set")
            else:
                q = q[:0]
                item.update(reason=r.get("reason", r["status"]), coverage=r.get("core_coverage"))
            preview(folder / (item["id"] + ".png"), bbox, poly, v, t, q, err, item["sections"])
    write_review(folder, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("root", "archives", "evidence", "address", "output", "trial"):
        parser.add_argument("--" + option, type=Path, required=True)
    run(parser.parse_args())
