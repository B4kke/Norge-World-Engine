"""Attach compact transverse roof profiles to an existing diagnostic bundle."""

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from shapely import contains_xy
from shapely.geometry import Polygon

from district_trial import crop, digest

BINS = 17


def profile(r, samples):
    poly = Polygon(r["outline"])
    grid = crop(poly.bounds)
    x, y = grid.xy()
    normal = np.asarray(r["normal"])
    center = np.asarray(r["center"])
    width = r["width"]
    base = r["base"]
    along = np.array([-normal[1], normal[0]])
    strip = min(2.0, max(0.75, np.ptp(np.array(r["outline"]) @ along) * 0.1))
    values = {}
    for name, src in samples.items():
        if name.startswith(("dom-", "dtm-")):
            if src.shape != grid.shape:
                raise ValueError("grid mismatch")
            xyz = np.c_[x.ravel(), y.ravel(), src.ravel()]
        elif name.startswith(("lidar-", "photo-")):
            xyz = src
        else:
            continue
        keep = np.isfinite(xyz[:, 2]) & (abs((xyz[:, :2] - center) @ along) <= strip)
        xyz = xyz[keep]
        xyz = xyz[contains_xy(poly, *xyz[:, :2].T)]
        if not len(xyz):
            continue
        bins = np.floor(((xyz[:, :2] - center) @ normal / width + 0.5) * BINS).astype(int)
        z = xyz[:, 2] - base
        values[name] = [
            round(float(np.median(z[bins == i])), 2) if (bins == i).any() else None for i in range(BINS)
        ]
    display = r["display"]
    offsets = ((np.arange(BINS) + 0.5) / BINS - 0.5) * width
    valid = contains_xy(poly, *(center + offsets[:, None] * normal).T)
    values["model"] = [
        round(float(display["height"] - display["rise"] * 2 * abs(t) / width), 2) if ok else None
        for t, ok in zip(offsets, valid, strict=True)
    ]
    return {
        "width": round(width, 2),
        "base": round(base, 2),
        "strip": round(strip * 2, 2),
        "series": values,
    }


def attach(scene, cache, output):
    manifest = json.loads((scene / "manifest.json").read_text())
    evidence = json.loads((scene / "evidence.json").read_text())
    sources = json.loads((cache / "sources.json").read_text())
    if sources["archive_sha256"] != evidence["archive"] or sources["osm_sha256"] != evidence["osm"]:
        raise ValueError("different archive or footprint inventory")
    rows = {r["id"]: r for r in evidence["rows"]}
    if len(rows) != len(manifest["buildings"]) or set(rows) != {b["id"] for b in manifest["buildings"]}:
        raise ValueError("building IDs differ")
    for b in manifest["buildings"]:
        r = rows[b["id"]]
        if b["inspection"]["center"] != r["center"]:
            raise ValueError("anchor mismatch")
        ident = b["id"].split(":")[-1]
        if not ident.isdigit():
            raise ValueError("expected a numeric way ID")
        with np.load(cache / (ident + ".npz"), allow_pickle=False) as samples:
            b["inspection"]["profile"] = profile(r, samples)
    if (
        digest(scene / "buildings.glb") != manifest["buildingsSha"]
        or digest(scene / "terrain.bin") != manifest["terrainSha"]
    ):
        raise ValueError("bundle integrity")
    output.mkdir(exist_ok=False)
    for path in [
        scene / "buildings.glb",
        scene / "terrain.bin",
        scene / "evidence.json",
        *scene.glob("*.ply"),
    ]:
        shutil.copyfile(path, output / path.name)
    (output / "manifest.json").write_text(json.dumps(manifest, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("scene", "cache", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    attach(args.scene, args.cache, args.output)
