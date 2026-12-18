"""Audit the five local Kartverket orders independently of the clipped release."""

import argparse
import hashlib
import json
import zipfile
import zlib
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import rasterio
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_ingest import NoTileCoverage, check_crs, read_las_tile
from rasterio.windows import from_bounds
from shapely.geometry import Polygon, box, shape

from ramstad_comparison import review
from ramstad_review import read_evidence, request_map
from ramstad_support import diagnose

ORDERS = {1874875, 1874876, 1874877, 1876031, 1876049}
CRS = {"horizontal_crs": "EPSG:25832", "vertical_datum": "NN2000"}


def inventory(root, archives):
    manifest = json.loads((root / "manifest.json").read_text())
    if manifest["crs"] != "EPSG:25832" or {a["id"] for a in manifest["archives"]} != ORDERS:
        raise ValueError("unexpected local inventory")
    indexed = {unquote(t["rawUrl"]): t for t in manifest["tiles"]}
    for order in sorted(ORDERS):
        (archive,) = archives.glob(f"*-{order}-*.zip")
        with zipfile.ZipFile(archive) as z:
            for f in z.infolist():
                if "/data/" not in f.filename or not f.filename.lower().endswith((".tif", ".laz")):
                    continue
                key = f"order-{order}/raw/{f.filename}"
                tile = indexed.pop(key)
                if tile["archiveId"] != order or ".." in Path(key).parts:
                    raise ValueError("untrusted member")
                yield key, tile, f
    if any("/data/" in k for k in indexed):
        raise ValueError("unmatched indexed tile")


def verified(path, member):
    crc = 0
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024**2), b""):
            crc = zlib.crc32(chunk, crc)
            digest.update(chunk)
    if crc != member.CRC or path.stat().st_size != member.file_size:
        raise ValueError(f"archive mismatch {path}")
    return digest.hexdigest()


def layer(tile, path):
    if tile["kind"] == "raster":
        density = {"NDH Akershus 2pkt 2015": "416", "NDH Akershus 5pkt 2015": "417"}[tile["projectId"]]
        return path.parent.name + "-" + density
    return tile["kind"] + "-" + tile["projectId"]


def load(root, entries, bounds):
    w, s, e, n = bounds
    grid = Grid(w, n, 0.25, round((e - w) * 4), round((n - s) * 4))
    data = {}
    audit = {}
    for key, tile, member in entries:
        if not box(*bounds).intersects(box(*tile["bounds"]).buffer(0.25)):
            continue
        path = root / key
        name = layer(tile, path)
        if name in audit:
            raise ValueError("multiple tiles per source require a seam policy")
        meta = audit[name] = {"member": key, "sha256": verified(path, member)}
        if path.suffix == ".laz":
            try:
                xyz, cls, info = read_las_tile(path, grid, CRS)
            except NoTileCoverage:
                meta["valid"] = 0
                continue
            good = ~np.isin(cls, [7, 18])
            data[name] = xyz[good]
            meta.update(valid=int(good.sum()), scanned=info["raw_points_scanned"])
        else:
            with rasterio.open(path) as src:
                check_crs(src.crs, CRS)
                win = from_bounds(*bounds, src.transform)
                if (
                    src.res != (0.25, 0.25)
                    or src.count != 1
                    or not np.allclose(win.flatten(), np.round(win.flatten()), rtol=0)
                ):
                    raise ValueError("unexpected native lattice")
                a = src.read(1, window=win, masked=True, boundless=True).astype(float).filled(np.nan)
                # Local NDH clips have zero padding with no declared nodata.
                a[(a <= 0) | ~np.isfinite(a)] = np.nan
                if a.shape != grid.shape:
                    raise ValueError("unexpected raster window")
                data[name] = a
                meta.update(valid=int(np.isfinite(a).sum()), resolution_m=src.res, nodata=src.nodata)
    return grid, data, audit


def sites(args):
    _, _, features, _ = read_evidence(args.evidence)
    yield (
        "pr91",
        (610698, 6670989, 610859, 6671150),
        {k: shape(f["geometry"]) for k, f in features.items()},
    )
    doc = json.loads(args.address.read_text())
    if doc["crs"] != "EPSG:25832":
        raise ValueError("incorrect address CRS")
    bounds = (610900, 6671401, 611115, 6671616)
    buildings = {}
    for b in doc["buildings"]:
        p = Polygon(
            [(v["x"] + doc["origin_easting"], v["y"] + doc["origin_northing"]) for v in b["footprint"]]
        )
        if box(*bounds).covers(p):
            if not p.is_valid:
                raise ValueError("invalid footprint")
            buildings["osm:way:" + b["osm_way_id"]] = p
    yield "asvegen159", bounds, buildings


def main():
    parser = argparse.ArgumentParser()
    for option in ("root", "archives", "evidence", "address", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    entries = list(inventory(args.root, args.archives))
    print("indexed", len(entries))
    for site, bounds, buildings in sites(args):
        grid, data, audit = load(args.root, entries, bounds)
        print(site, len(buildings), {k: r["valid"] for k, r in audit.items()}, flush=True)
        rows = {}
        for ident, poly in sorted(buildings.items()):
            others = [p for k, p in buildings.items() if k != ident and poly.distance(p) < 3.2]
            path = args.output / (site + "-" + ident.split(":")[-1] + ".ply")
            row = diagnose(poly, others, grid, data, path)
            if row.get("supported_faces"):
                row.update(ply=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            rows[ident] = row
            print(
                ident,
                row.get("closure", {}).get("status"),
                round(row.get("supported_core_fraction", 0), 3),
                flush=True,
            )
        source = (
            args.address
            if site == "asvegen159"
            else args.evidence / "ramstad-kartverket-1km/photo-5679/footprints.json"
        )
        report = dict(
            footprints_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            site=site,
            bounds=bounds,
            inventory=len(entries),
            sources=audit,
            buildings=rows,
            geometry_admitted=False,
            origin_enu_m=[grid.west, grid.north, 0.0],
            attribution="Kartverket / Geovekst CC BY 4.0, OpenStreetMap contributors ODbL",
            role="cross-project agreement only, FKB WMS for live visual comparison",
            wms=request_map("fkb_bygning", bounds, 1024),
            **CRS,
        )
        review(args.output, report, buildings)
        (args.output / (site + ".json")).write_text(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
