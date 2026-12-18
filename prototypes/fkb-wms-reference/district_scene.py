"""One display candidate per complete outline. Never promote display geometry to measurements."""

import argparse
import itertools
import json
import subprocess
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rasterio
import trimesh
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_ingest import read_las_tile
from PIL import Image, ImageOps
from shapely import (
    STRtree,
    constrained_delaunay_triangles,
    contains_xy,
    orient_polygons,
)
from shapely.geometry import LineString, Polygon, shape
from shapely.ops import split

from district_materials import REPEATS, add_parts, choose, group_parts, library
from district_trial import (
    ARCHIVE,
    BOUNDS,
    digest,
    footprint_snapshot,
    osm_contract,
    replay_osm_snapshot,
    sha256_bytes,
)
from ramstad_native import CRS

ROOF_SHA = "d988fc8e8dcf3d817d15d84e1cb1d9131095184c74c5f7b18b6491103489c2bd"
WHITE = 0xEEE9DC
GLASS = 0x385262
DARK = 0x393939


def survey(poly, dom, dtm, bounds):
    west, _, _, north = bounds
    w, s, e, n = poly.bounds
    i, j = np.mgrid[
        int((north - n) * 4) : min(dtm.shape[0], int((north - s) * 4) + 1),
        int((w - west) * 4) : min(dtm.shape[1], int((e - west) * 4) + 1),
    ]
    x, y = west + (j + 0.5) / 4, north - (i + 0.5) / 4
    inside = contains_xy(poly, x, y)
    edge = inside & ~contains_xy(poly.buffer(-0.5), x, y)
    ground = dtm[i, j]
    base = float(np.median(ground[edge if edge.any() else inside]))
    z = dom[i, j]
    good = inside & (z > ground + 1.8) & (z < ground + 36)
    core = good & contains_xy(poly.buffer(-0.6), x, y)
    if core.sum() < 16:
        core = good
    samples = z[core]
    a, b, c = np.percentile(samples, [15, 90, 95]) if len(samples) else [base] * 3
    rect = np.array(poly.minimum_rotated_rectangle.exterior.coords)
    sides = np.diff(rect, axis=0)
    axis = sides[np.linalg.norm(sides, axis=1).argmax()]
    axis = axis / np.linalg.norm(axis)
    normal = np.array([-axis[1], axis[0]])
    center = rect[:4].mean(axis=0)

    # Choose the principal direction with the clearest ridge-to-eave fall.
    def fall(direction):
        width = np.ptp(rect @ direction)
        distance = abs((np.c_[x[core], y[core]] - center) @ direction) / width
        mid = samples[distance < 0.12]
        outer = samples[distance > 0.31]
        return float(np.median(mid) - np.median(outer)) if min(len(mid), len(outer)) >= 6 else 0.0

    drop, other = fall(normal), fall(axis)
    if other > max(drop + 0.35, 0.6):
        normal, drop = axis, other
    return {
        "base": base,
        "bottom": float(ground[inside].min()) - 0.4,
        "height": float(b - base),
        "samples": len(samples),
        "relief": float(c - a),
        "drop": drop,
        "normal": normal.tolist(),
        "center": center.tolist(),
        "width": float(np.ptp(rect @ normal)),
    }


def photo_height(xyz, poly, base, kind=None):
    """Accept a broad, level surface only when DOM supplied no usable height."""
    inner = poly.buffer(-0.35)
    if inner.is_empty:
        return None
    w, s, e, n = inner.bounds
    x, y = xyz[:, :2].T
    pts = xyz[(x > w) & (x < e) & (y > s) & (y < n)]
    pts = pts[contains_xy(inner, *pts[:, :2].T)]
    if len(pts) < max(30, inner.area):
        return None
    heights = pts[:, 2] - base
    low, middle, high = np.percentile(heights, [15, 50, 90])
    # A stepped apartment roof can have a lower wing. Require the upper
    # surface to extend across the building before using its top decile.
    if kind == "apartments" and low >= 3 and high - middle < 1.25:
        pts = pts[heights >= high - 1.25]
        low = middle
    if (
        2.35 <= low <= high <= 30
        and high - low < (1.25 if kind == "apartments" else 1)
        and (np.ptp(pts[:, :2], axis=0) > np.array([e - w, n - s]) * 0.7).all()
    ):
        return float(high)
    return None


def supplement(archive, rows, styles, polys):
    missing = [
        (r, style, poly)
        for r, style, poly in zip(rows, styles, polys, strict=True)
        if (not style["height"] and r["samples"] == 0)
        or (r["kind"] == "apartments" and r["samples"] < poly.area)
    ]
    if not missing:
        return
    with TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
        path = Path(z.extract("nannestad-sentrum/photo-5997.laz", tmp))
        full = Grid(BOUNDS[0], BOUNDS[3], 0.25, 4000, 4000)
        xyz, cls, _ = read_las_tile(path, full, CRS, max_points=12000000)
        xyz = xyz[~np.isin(cls, [7, 18])]
    for r, style, poly in missing:
        height = photo_height(xyz, poly, r["base"], r["kind"])
        if height:
            style.update(height=height, policy="flat", source="photo-5997")


def profile(r, style):
    h = style["height"]
    garage = r["kind"] in ("garage", "garages", "shed")
    if not h:
        h = 3 if garage else 8 if r["area"] > 450 else 5.8
    flat = r["samples"] >= 8 and (
        r["relief"] < 0.65 or (r["drop"] < 0.45 and (style["policy"] == "flat" or r["area"] > 350))
    )
    # Multi-level commercial roofs can have substantial relief without a ridge.
    if r["area"] > 450 and r["drop"] < max(0.9, 0.45 * r["relief"]):
        flat = True
    if r["samples"] < 8 or style.get("source") == "photo-5997":
        flat = style["policy"] == "flat"
    rise = 0 if flat else min(max(0.75, r["relief"] * 1.15), 0.34 * r["width"], max(0, h - 2.35), 4.5)
    return float(h), float(rise), (0.18 if not rise else 0.42)


class Surface:
    def __init__(self):
        self.faces = []
        self.colors = []
        self.uv = []
        self.labels = []

    def add(self, points, color, uv=None, key="details"):
        for idx in ((0, 1, 2), (0, 2, 3)) if len(points) == 4 else ((0, 1, 2),):
            self.faces.append([points[i] for i in idx])
            self.colors.append(color)
            self.labels.append(key)
            self.uv.extend([uv[i] for i in idx] if uv is not None else [(0.5, 0.5)] * 3)

    def mesh(self, origin, material):
        p = np.array(self.faces).reshape(-1, 3) - origin
        v = p[:, [0, 2, 1]] * [1, 1, -1]
        mesh = trimesh.Trimesh(v, np.arange(len(v)).reshape(-1, 3), process=False)
        rgb = (np.array(self.colors)[:, None] >> [16, 8, 0]) & 255
        rgba = np.c_[np.round(255 * (rgb / 255) ** 2.2), np.full(len(rgb), 255)].astype("uint8")
        mesh.visual = trimesh.visual.TextureVisuals(uv=np.array(self.uv), material=material)
        mesh.visual.vertex_attributes["color"] = np.repeat(rgba, 3, axis=0)
        return mesh


def parts(poly, center, normal, rise):
    along = np.array([-normal[1], normal[0]])
    if not rise:
        return [orient_polygons(poly)]
    line = LineString([center - 2000 * along, center + 2000 * along])
    return [orient_polygons(p) for p in split(poly, line).geoms]


def loop(poly):
    a = np.array(poly.exterior.coords)
    return itertools.pairwise(a)


def box(surface, center, u, width, depth, low, high, color):
    v = np.array([-u[1], u[0]])
    p = [center + u * i * width / 2 + v * j * depth / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    surface.add([(*x, high) for x in p], color)
    surface.add([(*x, low) for x in reversed(p)], color)
    for a, b in zip(p, p[1:] + p[:1]):
        surface.add([(*a, low), (*b, low), (*b, high), (*a, high)], color)


def build(r, style, poly, tree, terrain, *, textured=False):
    surface = Surface()
    h, rise, overhang = profile(r, style)
    g = r["base"] + 0.22
    center = np.array(r["center"])
    normal = np.array(r["normal"])
    along = np.array([-normal[1], normal[0]])

    def roof(x):
        return r["base"] + h - rise * abs((x - center) @ normal) * 2 / r["width"]

    pal = style["palette"]
    wall = pal["wall_hex"]
    tile = rise > 0 and pal["family"] == "residential"
    wall_key, roof_key = choose(style, r["kind"], rise) if textured else ("foundation", "trim")
    if textured:
        tile = roof_key in ("RoofingTiles009", "grey_roof_01")
    color = pal["roof_hex"] if rise else 0x65696C
    cap = poly.buffer(overhang, join_style="mitre", mitre_limit=1.6)
    for piece in parts(cap, center, normal, rise):
        for tri in constrained_delaunay_triangles(piece).geoms:
            xy = np.array(orient_polygons(tri).exterior.coords)[:3]
            uv = (xy - center) @ np.stack([along, normal], axis=1) / 4 if tile else None
            if textured:
                # V follows the actual sloping length, with the tile tops toward the ridge.
                uv = (xy - center) @ np.stack([along, normal], axis=1)
                if rise:
                    sign = 1 if uv[:, 1].mean() < 0 else -1
                    uv[:, 0] *= sign
                    uv[:, 1] *= sign * np.hypot(1, 2 * rise / r["width"])
                uv = uv / REPEATS[roof_key] + style["surface"]["offset"]
            surface.add([(*x, roof(x)) for x in xy], color, uv, roof_key)
            surface.add([(*x, roof(x) - 0.16) for x in xy[::-1]], WHITE, key="trim")
        for a, b in loop(piece):
            if rise and max(abs((a - center) @ normal), abs((b - center) @ normal)) < 1e-6:
                continue
            surface.add(
                [(*a, roof(a) - 0.16), (*b, roof(b) - 0.16), (*b, roof(b)), (*a, roof(a))],
                DARK,
                key="trim",
            )
    roof_end = len(surface.faces)
    for piece in parts(poly, center, normal, rise):
        for a, b in loop(piece):
            if (
                rise
                and max(abs((a - center) @ normal), abs((b - center) @ normal)) < 1e-6
                and not poly.boundary.covers(LineString([a, b]))
            ):
                continue
            pts = [(*a, r["bottom"]), (*b, r["bottom"]), (*b, roof(b) - 0.14), (*a, roof(a) - 0.14)]
            uv = None
            if textured:
                line = b - a
                axis = line / np.linalg.norm(line)
                uv = np.array([[(np.array(pt[:2]) - center) @ axis, pt[2] - r["base"]] for pt in pts])
                if wall_key == "WoodSiding005":
                    uv = uv[:, ::-1] * [-1, 1]
                uv = uv / REPEATS[wall_key] + style["surface"]["offset"]
            surface.add(pts, wall, uv, wall_key)
    for tri in constrained_delaunay_triangles(poly).geoms:
        surface.add(
            [(*x, r["bottom"]) for x in list(orient_polygons(tri).exterior.coords)[2::-1]],
            wall,
            key="foundation",
        )
    wall_end = len(surface.faces)
    garage = pal["family"] == "auxiliary"
    floors = max(1, min(8, int((h - rise) / 2.65)))
    windows = doors = 0
    deck = False
    edges = sorted(loop(poly), key=lambda ab: -np.linalg.norm(ab[1] - ab[0]))
    for a, b in edges:
        length = np.linalg.norm(b - a)
        if length < 1.4:
            continue
        u = (b - a) / length
        out = np.array([u[1], -u[0]])

        def clear(mid, w, depth, u=u, out=out):
            area = Polygon(
                [
                    mid + u * i * w / 2 + out * j
                    for i, j in ((-1, 0.02), (1, 0.02), (1, depth), (-1, depth))
                ]
            )
            return not len(tree.query(area, predicate="intersects"))

        terrace = (
            not deck
            and r["kind"] in ("house", "semidetached_house")
            and length > 5
            and out[1] < -0.35
            and clear((a + b) / 2, 4, 2.4)
        )
        landing = g
        if terrace:
            m = (a + b) / 2
            landing = max(
                g, max(terrain(m + u * x + out * y) for x in (-2, 0, 2) for y in (0, 1, 2.2)) + 0.21
            )
            terrace = landing - g < 0.58
        if not textured and pal["family"] == "residential":
            # Thin recessed seams suggest timber boards at close range.
            for dist in np.arange(0.23, length - 0.06, 0.23):
                edge = a + dist * u + 0.007 * out
                top = roof(edge) - 0.2
                surface.add(
                    [
                        (*edge, g - 0.32),
                        (*(edge + 0.009 * u), g - 0.32),
                        (*(edge + 0.009 * u), top),
                        (*edge, top),
                    ],
                    (wall >> 1) & 0x7F7F7F,
                )
        slots = max(1, int(length / (3.1 if garage else 2.85)))
        if terrace and slots % 2 == 0:
            slots += 1
        for j in range(slots):
            mid = a + u * length * (j + 0.5) / slots
            if not clear(mid, 1.2, 0.25):
                continue
            for level in range(floors):
                patio = terrace and level == 0 and j == slots // 2
                door = level == 0 and (patio or not doors)
                if garage and not door:
                    continue
                w = min(length / slots - 0.27, 2.55 if garage else 1.04 if door else 1.32)
                z = g + level * 2.65
                low = (
                    landing + 0.04
                    if patio
                    else max(z + 0.04, terrain(mid + out * 0.25) + 0.12)
                    if door
                    else z + 0.83
                )
                high = min(z + 2.13, roof(mid) - 0.29)
                if high - low < 0.6:
                    continue

                def panel(offset, width, lo, hi, tint, mid=mid, u=u, out=out):
                    l = mid + out * offset - u * width / 2
                    right = l + u * width
                    surface.add([(*l, lo), (*right, lo), (*right, hi), (*l, hi)], tint)

                panel(0.028, w + 0.13, low - 0.06, high + 0.06, WHITE)
                panel(0.045, w, low, high, DARK if door else GLASS)
                if door:
                    doors += 1
                    if not garage:
                        panel(0.055, w * 0.65, high - 0.83, high - 0.18, GLASS)
                    if not patio:
                        box(
                            surface,
                            mid + out * 0.23,
                            u,
                            w + 0.24,
                            0.46,
                            min(r["bottom"], low - 0.35),
                            low - 0.02,
                            0x979690,
                        )
                else:
                    windows += 1
                    panel(0.055, 0.052, low, high, WHITE)
                    panel(0.055, w, high - 0.36, high - 0.31, WHITE)
        if terrace:
            box(
                surface,
                m + out * 1.1,
                u,
                4,
                2.2,
                min(r["bottom"], landing - 0.3),
                landing + 0.03,
                0x977351,
            )
            for offset in np.linspace(-1.94, 1.94, 13):
                box(surface, m + out * 2.1 + u * offset, u, 0.07, 0.07, landing, landing + 0.89, WHITE)
            box(surface, m + out * 2.1, u, 4, 0.11, landing + 0.89, landing + 0.97, WHITE)
            deck = True
    chimney = bool(
        rise
        and r["kind"] in ("house", "terrace", "semidetached_house")
        and poly.buffer(-0.65).contains(poly.centroid)
    )
    if chimney:
        m = np.array(poly.centroid.coords[0])
        z = roof(m)
        box(surface, m, along, 0.53, 0.58, z - 0.65, z + 0.95, 0x6C5146)
        box(surface, m, along, 0.66, 0.71, z + 0.95, z + 1.06, DARK)
    return surface, {
        "height": h,
        "height_source": style.get("source", "dom-416" if style["height"] else "estimate"),
        "face_ends": [roof_end, wall_end, len(surface.faces)],
        "height_fallback": not style["height"],
        "rise": rise,
        "overhang": overhang,
        "roof": "tile" if tile else "sheet" if rise else "membrane",
        "windows": windows,
        "doors": doors,
        "terrace": deck,
        "chimney": chimney,
        **({"wall_material": wall_key, "roof_material": roof_key} if textured else {}),
        "wall_hex": wall,
        "roof_hex": color,
    }


def main():
    p = argparse.ArgumentParser()
    for key in ("archive", "replay", "policy", "palette", "output"):
        p.add_argument("--" + key, type=Path, required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--texture", type=Path)
    group.add_argument("--registry", type=Path)
    p.add_argument("--maps", type=Path)
    a = p.parse_args()
    if bool(a.registry) != bool(a.maps):
        p.error("use --registry and --maps together")
    if digest(a.archive) != ARCHIVE or (a.texture and digest(a.texture) != ROOF_SHA):
        raise ValueError("unverified source")
    raw = replay_osm_snapshot(a.replay, ARCHIVE, osm_contract(BOUNDS).request_url)
    features, skipped = footprint_snapshot(raw, BOUNDS)
    polys = [orient_polygons(shape(f["geometry"])) for f in features]
    tree = STRtree(polys)
    with zipfile.ZipFile(a.archive) as z:

        def read(name):
            with (
                rasterio.MemoryFile(z.read("nannestad-sentrum/" + name + "-2pkt.tif")) as mem,
                mem.open() as src,
            ):
                if tuple(src.bounds) != BOUNDS or src.shape != (4000, 4000):
                    raise ValueError("wrong native grid")
                return src.read(1, masked=True).astype("float32").filled(np.nan)

        dom, dtm = read("dom"), read("dtm")
    rows = [
        dict(
            id=f["id"],
            kind=f["properties"]["building"],
            area=poly.area,
            outline=list(poly.exterior.coords),
            **survey(poly, dom, dtm, BOUNDS),
        )
        for f, poly in zip(features, polys)
    ]
    styles = json.loads(
        subprocess.check_output(
            ["node", Path(__file__).with_name("district_style.mjs"), a.policy, a.palette],
            input=json.dumps(rows, allow_nan=False).encode(),
        )
    )
    supplement(a.archive, rows, styles, polys)
    if a.registry:
        materials, provenance = library(a.registry, a.maps)
        material = materials["details"]
    else:
        tex = (
            ImageOps.autocontrast(Image.open(a.texture).convert("L"))
            .point(lambda c: 120 + c * 0.53)
            .convert("RGB")
        )
        tex.paste("white", (508, 508, 516, 516))
        material = trimesh.visual.material.PBRMaterial(
            baseColorTexture=tex, baseColorFactor=[255] * 4, metallicFactor=0.0, roughnessFactor=0.86
        )
    origin = [BOUNDS[0] + 500, BOUNDS[1] + 500, float(np.floor(np.nanmin(dtm)))]
    scene = trimesh.Scene()
    out = a.output
    out.mkdir(exist_ok=False)
    buildings = []

    def terrain(point):
        x, y = point
        return float(
            dtm[min(3999, max(0, int((BOUNDS[3] - y) * 4))), min(3999, max(0, int((x - BOUNDS[0]) * 4)))]
        )

    for r, style, poly in zip(rows, styles, polys, strict=True):
        uid = r["id"]
        if style["id"] != uid:
            raise ValueError("feature order changed")
        surface, display = build(r, style, poly, tree, terrain, textured=bool(a.registry))
        mesh = surface.mesh(origin, material)
        if not np.isfinite(mesh.vertices).all():
            raise ValueError(uid)
        path = out / (uid.split(":")[-1] + ".ply")
        path.write_bytes(mesh.export(file_type="ply"))
        if a.registry:
            add_parts(scene, uid, mesh, surface.labels, materials)
        else:
            scene.add_geometry(mesh, node_name=uid, geom_name=uid)
        r.update(display=display, geometry_admitted=False)
        buildings.append(
            {
                "id": uid,
                "site": "Nannestad",
                "faces": len(mesh.faces),
                "plySha": digest(path),
                "inspection": {
                    **display,
                    "kind": r["kind"],
                    "center": r["center"],
                    "area": round(poly.area, 1),
                    "dom_samples": r["samples"],
                },
            }
        )
    scene.export(
        out / "buildings.glb",
        include_normals=True,
        tree_postprocessor=group_parts if a.registry else None,
    )
    dtm.astype("<f4").tofile(out / "terrain.bin")
    manifest = {
        "version": "PR91 Nannestad display candidate v6"
        if a.registry
        else "PR91 Nannestad display candidate v5",
        "origin": origin,
        "bounds": BOUNDS,
        "width": 4000,
        "stride": 0.25,
        "coverage": float(np.isfinite(dtm).mean()),
        "buildings": buildings,
        "terrainSha": digest(out / "terrain.bin"),
        "buildingsSha": digest(out / "buildings.glb"),
    }
    evidence = {
        "archive": ARCHIVE,
        "osm": sha256_bytes(raw),
        "policy": digest(a.policy),
        "palette": digest(a.palette),
        "texture": provenance if a.registry else ROOF_SHA,
        "skipped": skipped,
        "rows": rows,
        "crs": "EPSG:25832 NN2000",
        "axes": "east up south",
        "attribution": "Kartverket / Geovekst, OpenStreetMap contributors ODbL, Poly Haven CC0"
        + (", ambientCG CC0" if a.registry else ""),
        "semantics": "Original OSM outlines. DOM and DTM estimates. Display materials and details simulated.",
    }
    for key, data in (("manifest", manifest), ("evidence", evidence)):
        (out / (key + ".json")).write_text(json.dumps(data, allow_nan=False))
    print(len(rows), sum(b["faces"] for b in buildings))


if __name__ == "__main__":
    main()
