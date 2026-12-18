"""Isolated simplified saltak for the mapped barn. Never replaces survey evidence."""

import argparse
import json
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles, contains_xy
from shapely.geometry import LineString
from shapely.ops import split

from photo_first_surface import write_ply
from photo_patch_closure import close_patch
from photo_surface_patches import terrain_at
from ramstad_envelope import evaluation
from ramstad_native import inventory, load, sites
from ramstad_trial import verify_export

BARN = "osm:way:1006506266"


def barn(poly, raw, grid, ground):
    # The first short side spans the nave, excluding the south-facing extension.
    a, b = np.asarray(poly.exterior.coords)[:2]
    width = np.linalg.norm(b - a)
    if not 16 < width < 17:
        raise ValueError("changed barn outline")
    normal = (b - a) / width
    mid = (a + b) / 2
    along = np.array([-normal[1], normal[0]])
    halves = split(poly, LineString([mid - 100 * along, mid + 100 * along]))
    if len(halves.geoms) != 2:
        raise ValueError("ridge split failed")
    faces = np.array(
        [
            list(t.exterior.coords)[:3]
            for part in halves.geoms
            for t in constrained_delaunay_triangles(part).geoms
        ]
    )
    xy, ids = np.unique(faces.reshape(-1, 2), axis=0, return_inverse=True)
    samples = raw[contains_xy(poly, *raw[:, :2].T) & ~evaluation(raw[:, :2])]
    across = abs((samples[:, :2] - mid) @ normal)
    crown = samples[across < 0.6, 2]
    eaves = samples[(across > width / 2 - 0.8) & (across < width / 2), 2]
    if min(len(crown), len(eaves)) < 20:
        raise ValueError("missing ridge or eave evidence")
    peak, edge = float(np.median(crown)), float(np.median(eaves))
    if peak <= edge:
        raise ValueError("no positive ridge")
    slope = (peak - edge) / (width / 2)
    v = np.c_[xy, peak - slope * abs((xy - mid) @ normal)]
    vertices, triangles, result = close_patch(v, ids.reshape(-1, 3), terrain_at(v, grid, ground), poly)
    if vertices is None:
        raise ValueError(result["reason"])
    result.update(
        source_id=BARN,
        authority="simplified-barn",
        geometry_admitted=False,
        roof_vertices_unchanged=False,
        building_review_eligible=False,
        review_reason="user-requested-visual-approximation",
        ridge_nn2000=peak,
        eaves_nn2000=edge,
        pitch_deg=float(np.degrees(np.arctan(slope))),
    )
    return vertices, triangles, result


def main():
    parser = argparse.ArgumentParser()
    for option in ("root", "archives", "evidence", "address", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    _, bounds, polys = next(site for site in sites(args) if BARN in site[2])
    grid, data, audit = load(args.root, inventory(args.root, args.archives), bounds)
    v, t, row = barn(polys[BARN], data["photo-5679"], grid, data["dtm-416"])
    origin = np.array([grid.west, grid.north, 180.0])
    args.output.mkdir(parents=True, exist_ok=False)
    path = args.output / "1006506266.ply"
    write_ply(path, v, t, origin)
    row.update(verify_export(path, origin, row))
    row.update(
        origin_xyz_epsg25832_nn2000=origin.tolist(),
        axes="east north up metres",
        sources=audit,
        attribution="Kartverket / Geovekst, OpenStreetMap contributors ODbL",
    )
    (args.output / "barn.json").write_text(json.dumps({BARN: row}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
