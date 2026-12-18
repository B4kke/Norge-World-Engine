"""Build renderer-independent surface triangles, roof candidates and canopy peaks.

Inputs are the staged preview directory, a matching 1m NHM DOM raster and an
OSM /map.json extract covering the tile. All measurements are in metres.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize, shapes
from scipy import ndimage as nd
from pyproj import Transformer
import shapely as geo


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_district(snapshot, dom, osm, output):
    manifest = json.loads((snapshot / "manifest.json").read_text())
    tile = manifest["tile"]
    bounds = tile["bounds"]
    west, south, east, north = bounds
    clip = geo.box(*bounds)
    sources = {"dom": digest(dom), "osm": digest(osm)}

    def layer(key):
        desc = manifest.get(key) or manifest["realism_layers"][key]
        path = snapshot / (desc.get("compiled_path") or desc["path"])
        sources[key] = digest(path)
        if sources[key] != desc["artifact_sha256"]:
            raise ValueError(f"{key} source hash mismatch")
        return path if key == "terrain" else json.loads(path.read_text())

    buildings = [geo.Polygon(f["polygon"]) for f in layer("buildings")["features"]]
    heights = layer("terrain").read_bytes()
    if heights[:8] != b"NWEHGT01":
        raise ValueError("Expected an NWE terrain grid")
    offset = 12 + int.from_bytes(heights[8:12], "little")
    header = json.loads(heights[12:offset])
    with rasterio.open(dom) as ds:
        transform = ds.transform
        if (ds.crs.to_string() != tile["horizontal_crs"] or list(ds.bounds) != bounds
                or header["bounds"] != bounds or transform != rasterio.Affine(1, 0, west, 0, -1, north)
                or header["pixel_size_m"] != 1 or ds.shape != (header["height"], header["width"])):
            raise ValueError("DOM/terrain alignment mismatch")
        dtm = np.frombuffer(heights, "<f4", offset=offset).reshape(ds.shape)
        relief = ds.read(1) - dtm
    if not np.isfinite(relief).all() or (dtm == header["nodata"]).any() or relief.min() < -10:
        raise ValueError("Incomplete or misaligned surface model")

    def mask(geometries):
        return rasterize(geometries, out_shape=dtm.shape, transform=transform).astype(bool)

    # NVDB observations take precedence over indicative road-class widths.
    # Union before triangulation so junctions have no coincident asphalt faces.
    widths = {"Enkel bilveg": 4.6, "Kanalisert veg": 3.6, "Rundkjøring": 6,
              "Gang- og sykkelveg": 2.8, "Fortau": 1.8, "Gangveg": 1.9}
    paths = layer("roads")["paths"]
    observed = layer("road_realism")["width_features"]
    strips = [geo.LineString([p[:2] for p in f["points"]]).buffer(f["width_m"]/2, quad_segs=5) for f in observed]
    for path in paths:
        if path["road_type"] in widths:
            strips.append(geo.LineString([p[:2] for p in path["points"]]).buffer(widths[path["road_type"]]/2, quad_segs=4))
    streets = geo.union_all(strips).intersection(clip).simplify(.065)

    project = Transformer.from_crs("EPSG:4326", tile["horizontal_crs"], always_xy=True)
    elements = json.loads(osm.read_text())["elements"]
    nodes = {e["id"]: project.transform(e["lon"], e["lat"]) for e in elements if e["type"] == "node"}
    parking = {}
    pitches = {}
    for way in elements:
        if way["type"] != "way" or way["nodes"][0] != way["nodes"][-1]:
            continue
        tags = way.get("tags", {})
        if tags.get("amenity") in {"parking", "parking_space"}:
            target = parking
        elif tags.get("leisure") == "pitch":
            target = pitches
        else:
            continue
        area = geo.Polygon([nodes[index] for index in way["nodes"]]).buffer(0).intersection(clip)
        if area.area > 2:
            target[way["id"]] = area
    lots = geo.union_all(list(parking.values())).difference(streets)
    paved = geo.union_all([streets, lots])
    shoulders = paved.buffer(.48, quad_segs=3).intersection(clip).difference(paved)

    # Coherent, elevated planes outside mapped structures. These are volumes,
    # not cadastral footprints. Reject foliage, tiny fragments and overlaps.
    occupied = mapped = geo.union_all(buildings)
    roughness = nd.maximum_filter(relief, 3) - nd.minimum_filter(relief, 3)
    flat = (roughness < 1.65) & (relief > 3.2) & ~mask(buildings)
    inferred = []
    for shape, _ in shapes(flat.astype("uint8"), flat, transform=transform):
        patch = geo.geometry.shape(shape)
        if patch.area < 115 or patch.distance(mapped) < 3:
            continue
        poly = patch.simplify(1.4).buffer(1.2, join_style="mitre").simplify(1.1)
        if poly.geom_type != "Polygon" or sum(geo.Polygon(ring).area for ring in poly.interiors) > 0.08 * poly.area:
            continue
        poly = geo.Polygon(poly.exterior)
        poly = poly.difference(occupied.buffer(.1)).difference(streets).simplify(.1)
        if poly.geom_type != "Polygon" or poly.interiors or poly.area < patch.area * .95 or not clip.covers(poly):
            continue
        samples = relief[mask([patch])]
        if np.ptp(np.percentile(samples, [5, 95])) > 3:
            continue
        inferred.append(dict(source_id=f"dom:plane:{len(inferred)}", building="yes",
                             height_m=round(float(np.median(samples)), 2),
                             polygon=np.round(poly.exterior.coords, 2).tolist()))
        occupied = occupied.union(poly)

    # Nonmaximum suppression on a smoothed height difference. Exclude roads,
    # sports fields and roofs including their overhangs before finding peaks.
    blocked = mask([occupied.buffer(2.7), paved.buffer(1.1), *pitches.values()])
    canopy = np.where(blocked, 0, np.clip(relief, 0, 45))
    smooth = nd.gaussian_filter(canopy, 1.15)
    peaks = (smooth == nd.maximum_filter(smooth, 7)) & (smooth > 2.8) & (canopy > 3)
    crowns = []
    for r, c in np.argwhere(peaks):
        h = float(canopy[r, c])
        if h <= 40 and not blocked[r, c]:
            crowns.append([west + c + .5, north - r - .5, round(h, 2)])

    # Three spatial channels, north at the top. R is near-ground occlusion,
    # G is grass eligibility, B is managed playing field coverage.
    shade = nd.gaussian_filter(np.clip(relief/6, 0, 1), 2.5)
    ground = np.stack([(255 - 166*shade), ~blocked * 255, mask(list(pitches.values()))*255]).astype("uint8")
    output.mkdir(exist_ok=True, parents=True)
    cover = output / "cover.png"
    with rasterio.open(cover, "w", driver="PNG", width=dtm.shape[1], height=dtm.shape[0],
                       count=3, dtype="uint8") as dst:
        dst.write(ground)

    def triangles(poly):
        # Centimetre offsets east and south from the NW corner.
        mesh = geo.constrained_delaunay_triangles(geo.set_precision(poly, .01))
        coords = geo.get_coordinates(mesh).reshape(-1, 4, 2)[:, :3]
        return np.rint((coords - [west, north]) * [100, -100]).astype(int).ravel().tolist()

    data = dict(schema="nwe.district/1", tile=tile, sources=sources,
                attribution="Kartverket NHM DOM/DTM, Statens vegvesen NVDB, © OpenStreetMap contributors (ODbL)",
                crown_semantics="Estimated NHM DOM-DTM maxima [easting, northing, relative height], metres",
                crowns=crowns, roof_candidates=inferred, osm_parking=list(parking), osm_pitches=list(pitches),
                fallback_widths_m=widths, cover_sha256=digest(cover),
                surfaces_cm_from_nw={k: triangles(v) for k, v in
                                     [("street", streets), ("parking", lots), ("shoulder", shoulders)]})
    out = output / "district.json"
    out.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(f"{len(crowns)} canopy peaks, {len(inferred)} roof candidates, {len(parking)} parking areas")
    print(digest(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot", "dom", "osm", "output"):
        parser.add_argument(name, type=Path)
    compile_district(**vars(parser.parse_args()))
