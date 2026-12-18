"""Cross-project support of measured faces. Agreement is not surveyed accuracy."""

import numpy as np
from scipy.spatial import cKDTree
from shapely import area, contains_xy, intersection, polygons, union_all

from photo_first_surface import native_mesh, write_ply
from photo_patch_closure import close_patch
from photo_surface_patches import extract_patch, terrain_at


def regional(data, poly):
    w, s, e, n = poly.bounds
    return {
        k: a[(a[:, 0] >= w - 3) & (a[:, 0] <= e + 3) & (a[:, 1] >= s - 3) & (a[:, 1] <= n + 3)]
        for k, a in data.items()
        if k.startswith(("photo-", "lidar-"))
    }


def nearest(raw, q, radius):
    d, i = cKDTree(raw[:, :2]).query(q[:, :2], distance_upper_bound=radius)
    z = np.full(len(q), np.nan)
    ok = np.isfinite(d)
    z[ok] = raw[i[ok], 2]
    return z


def secondary_photo(clouds, q, name="photo-5997"):
    raw = clouds.get(name)
    if raw is None or not len(raw):
        return np.full(len(q), np.nan)
    return nearest(raw, q, 0.45)


def measure(grid, data, clouds, q, *, secondary="photo-5997"):
    """At most one observation per project per query. Never choose nearest Z."""
    result = {}
    for project in ("416", "417"):
        dtm = "dtm-" + project
        dom = "dom-" + project
        if dtm not in data or dom not in data:
            continue
        g = terrain_at(q, grid, data[dtm])
        surface = terrain_at(q, grid, data[dom])
        result[dom] = np.where(surface - g > 1.8, surface, np.nan)
        laser = "lidar-" + project
        if laser in clouds:
            z = nearest(clouds[laser], q, 0.45)
            result[laser] = np.where(z - g > 1.8, z, np.nan)
    result[secondary] = secondary_photo(clouds, q, secondary)
    return result


def support(z, query):
    good = np.isfinite(z)
    residual = np.abs(z[good] - query[good, 2])
    return {
        "observed": int(good.sum()),
        "within_35cm": int((residual <= 0.35).sum()),
        "median_abs_m": float(np.median(residual)) if len(residual) else None,
    }


def project_agreement(values, q):
    agreement = {name: support(z, q) for name, z in values.items()}
    # DOM and LiDAR have height masks, so zero accepted samples there
    # need not mean the campaign is absent.
    if not agreement["photo-5997"]["observed"]:
        agreement["photo-5997"]["status"] = "no-coverage"
    return agreement


def diagnose(poly, others, grid, data, path):
    clouds = regional(data, poly)
    counts = {k: int(contains_xy(poly, *a[:, :2].T).sum()) for k, a in clouds.items()}
    x, y = grid.xy()
    inside = contains_xy(poly, x, y)
    counts.update({k: int(np.isfinite(a[inside]).sum()) for k, a in data.items() if k not in clouds})
    report = {"samples_inside": counts, "geometry_admitted": False}
    primary = clouds.get("photo-5679")
    if primary is None or len(primary) < 3:
        return dict(report, status="no-primary")
    from nwe_compiler.reconstruction_grid import grid_points

    surface, _ = grid_points(grid, primary)
    model, upstands = roof_checks(poly, primary, grid, data["dtm-416"], x, y, inside, surface)
    report.update(
        roof=model,
        interior=interior_check(poly, clouds),
        upstands=upstands,
        low_platform_candidates=platforms(poly, others, grid, data, clouds),
    )
    v, t, _ = native_mesh(primary)
    g = terrain_at(v, grid, data["dtm-416"])
    v, t, patch, _ = extract_patch(v, t, v[:, 2] - g, poly, others)
    if not len(t):
        return dict(report, status="no-elevated-faces")
    ground = terrain_at(v, grid, data["dtm-416"])
    _, _, closure = close_patch(v, t, ground, poly)
    q = v[t].mean(axis=1)
    values = measure(grid, data, clouds, q)
    masks = {k: np.abs(z - q[:, 2]) <= 0.35 for k, z in values.items()}
    # A DOM and the LAS from which it was derived are one campaign.
    historical = np.zeros(len(t), bool)
    for p in ("416", "417"):
        historical |= masks.get("dom-" + p, False) & masks.get("lidar-" + p, False)
    keep = historical & masks["photo-5997"]
    geom = polygons(v[t, :2])
    core = area(intersection(geom, poly))
    external = area(geom) - core
    if model.get("status") == "inferred":
        from nwe_compiler.reconstruction_roof import height_at

        candidates = np.flatnonzero(keep & (external > 1e-8))
        matches = [
            i for i in candidates if all(abs(height_at(model, a, b) - z) <= 0.35 for a, b, z in v[t[i]])
        ]
        report["exterior_roof_continuation_m2"] = float(external[matches].sum())
    if keep.any():
        selected = t[keep]
        used, ids = np.unique(selected, return_inverse=True)
        write_ply(path, v[used], ids.reshape(-1, 3), np.array([grid.west, grid.north, 0.0]))
    report.update(
        status="diagnostic",
        closure=closure,
        faces=len(t),
        supported_faces=int(keep.sum()),
        core_coverage=patch["core_coverage"],
        supported_core_fraction=float(core[keep].sum() / poly.area),
        supported_outside_m2=float(external[keep].sum()),
        project_agreement=project_agreement(values, q),
    )
    gap = poly.difference(union_all(geom))
    report["uncovered_m2"] = float(gap.area)
    report["gap_support"] = {}
    for name, raw in clouds.items():
        a = raw[contains_xy(gap, *raw[:, :2].T)]
        dtm = "dtm-417" if name == "lidar-417" else "dtm-416"
        h = a[:, 2] - terrain_at(a, grid, data[dtm])
        report["gap_support"][name] = {
            "valid": int(np.isfinite(h).sum()),
            "above_1_8m": int((h > 1.8).sum()),
        }
    return report


def roof_checks(poly, raw, grid, ground, x, y, inside, surface):
    from nwe_compiler.reconstruction_roof import fit_roof
    from nwe_compiler.reconstruction_roof_upstands import compact_upstand_preview

    src = raw[contains_xy(poly, *raw[:, :2].T)]
    model = fit_roof(src, poly, cell=0.20)

    def ground_at(e, n):
        return float(terrain_at(np.array([[e, n]]), grid, ground)[0])

    trial = compact_upstand_preview(
        x,
        y,
        inside,
        surface,
        ground,
        poly,
        src,
        support_cell=0.20,
        ground_at=ground_at,
        oriented=True,
        piecewise=True,
    )
    return model, {k: trial[k] for k in ("status", "reason", "detail_count") if k in trial}


def platforms(poly, others, grid, data, clouds):
    """Low, approximately level surfaces near a footprint. No terrace classification."""
    from nwe_compiler.reconstruction_grid import grid_points
    from scipy.ndimage import label

    z, _ = grid_points(grid, clouds["photo-5679"])
    h = z - data["dtm-416"]
    band = poly.buffer(3).difference(poly)
    for other in others:
        band = band.difference(other.buffer(0.15))
    x, y = grid.xy()
    i, j = np.where((h > 0.35) & (h < 1.8) & contains_xy(band, x, y))
    if not len(i):
        return []
    q = np.c_[x[i, j], y[i, j], z[i, j]]
    good = np.abs(secondary_photo(clouds, q) - q[:, 2]) <= 0.35
    mask = np.zeros(grid.shape, bool)
    mask[i[good], j[good]] = True
    groups, _count = label(mask)
    result = []
    for k in np.flatnonzero(np.bincount(groups.ravel()) >= 16):
        if not k:
            continue
        area_mask = groups == k
        heights = z[area_mask]
        if np.ptp(heights) > 0.25:
            continue
        result.append(
            {
                "occupied_m2": len(heights) * grid.cell**2,
                "center_xy": [float(x[area_mask].mean()), float(y[area_mask].mean())],
                "median_agl_m": float(np.median(h[area_mask])),
            }
        )
    return result


def interior_check(poly, clouds):
    """Report a fixed, inset fit separately from the full-footprint result."""
    from nwe_compiler.reconstruction_roof import fit_roof, height_at

    core = poly.buffer(-0.8, join_style="mitre")
    if core.is_empty or core.geom_type != "Polygon":
        return {"status": "no-single-core"}
    model = fit_roof(clouds["photo-5679"], core, cell=0.2)
    report = {"model": model, "inset_m": 0.8, "area_fraction": float(core.area / poly.area)}
    if model["status"] != "inferred":
        return report
    residuals = {}
    for name, raw in clouds.items():
        if name == "photo-5679":
            continue
        a = raw[contains_xy(core, *raw[:, :2].T)]
        z = np.array([height_at(model, x, y) for x, y in a[:, :2]])
        residuals[name] = support(z, a)
    report["other_projects"] = residuals
    return report
