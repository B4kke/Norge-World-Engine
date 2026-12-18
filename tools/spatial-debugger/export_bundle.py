"""Write a standalone diagnostic bundle from a square DTM GeoTIFF and FORGE R8 reports."""
import argparse
import hashlib
import json
import math
import shutil
from pathlib import Path

import numpy as np
import rasterio
import trimesh


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def export(args):
    with rasterio.open(args.dtm) as raster:
        t = raster.transform
        if (raster.crs is None or raster.crs.to_epsg() not in (25832, 5972)
                or not 2 <= raster.width == raster.height <= 4096
                or t.a <= 0 or t.e != -t.a or t.b or t.d):
            raise ValueError("Expected a square, north-up EPSG:25832/5972 DTM, 2–4096 cells wide")
        a = raster.read(1, masked=True).astype("float32").filled(np.nan)
        a[~np.isfinite(a)] = np.nan
        w, s, e, n = raster.bounds
    if not np.isfinite(a).any():
        raise ValueError("No valid elevation samples")
    width = a.shape[0]
    origin = [round((e + w) / 2, 3), round((n + s) / 2, 3), math.floor(np.nanmin(a))]
    scene, buildings, seen = trimesh.Scene(), [], set()
    for report in args.reports:
        parent = report.resolve().parent
        source = report.with_name(report.stem + "-sources.json")
        oe, on, oh = json.loads(source.read_text())["origin_xyz_epsg25832_nn2000"]
        if not all(math.isfinite(i) for i in (oe, on, oh)):
            raise ValueError("Invalid FORGE origin")
        for uid, obj in json.loads(report.read_text()).items():
            if not obj.get("ply"):
                continue
            mesh_file = (parent / obj["ply"]).resolve()
            if not mesh_file.is_relative_to(parent) or mesh_file.suffix.lower() != ".ply":
                raise ValueError("PLY path outside report directory or unsupported extension")
            if uid in seen or digest(mesh_file) != obj["sha256"]:
                raise ValueError(f"Duplicate building or SHA-256 mismatch: {uid}")
            mesh = trimesh.load_mesh(mesh_file, process=False)
            if len(mesh.faces) != obj["faces"] or not np.isfinite(mesh.vertices).all():
                raise ValueError(f"Invalid mesh or face count: {uid}")
            # FORGE +X east/+Y north/+Z up -> GLB +X east/+Y up/+Z south.
            mesh.vertices = mesh.vertices[:, [0, 2, 1]] * [1, 1, -1] + [
                oe - origin[0], oh - origin[2], origin[1] - on
            ]
            mesh.visual.vertex_colors = [197, 155, 102, 255]
            scene.add_geometry(mesh, node_name=uid, geom_name=uid)
            seen.add(uid)
            buildings.append(dict(id=uid, site=report.stem, faces=len(mesh.faces),
                                  voids=obj.get("interior_voids"), plySha=obj["sha256"]))
    if not buildings:
        raise ValueError("No diagnostic PLY geometry in reports")
    # Never overwrite an existing export; remove only our incomplete directory on failure.
    args.output.mkdir(exist_ok=False)
    try:
        terrain = args.output / "terrain.bin"
        a.astype("<f4").tofile(terrain)
        glb = args.output / "buildings.glb"
        glb.write_bytes(scene.export(file_type="glb"))
        manifest = dict(version=args.version, origin=origin, bounds=[w, s, e, n],
                        width=width, stride=t.a, coverage=float(np.isfinite(a).mean()),
                        buildings=buildings, terrainSha=digest(terrain), buildingsSha=digest(glb))
        (args.output / "manifest.json").write_text(json.dumps(manifest, allow_nan=False) + "\n")
    except BaseException:
        shutil.rmtree(args.output)
        raise
    print(f"{len(buildings)} diagnostic buildings; {width}² DTM samples; output {args.output}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dtm", required=True, type=Path, help="Single-band GeoTIFF; elevations must be NN2000")
    p.add_argument("--version", required=True, help="Provenance label, including the producing revision")
    p.add_argument("--output", required=True, type=Path, help="New export directory")
    p.add_argument("reports", nargs="+", type=Path, help="FORGE report JSON files, with adjacent SOURCE JSON and PLY")
    export(p.parse_args())


if __name__ == "__main__":
    main()
