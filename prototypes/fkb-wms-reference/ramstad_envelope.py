"""Research-only, local photo height fits with a frozen spatial evaluation split."""

import numpy as np
from nwe_compiler.reconstruction_roof import fit_roof, height_at
from scipy.spatial import Delaunay, cKDTree
from shapely import contains_xy, covers, get_coordinates, polygons, segmentize
from shapely.geometry import Polygon

from photo_patch_closure import close_patch
from photo_surface_patches import terrain_at


def evaluation(xy):
    key = np.floor(xy / 0.4 + 1e-8).astype(np.int64)
    return (key[:, 0] + 2 * key[:, 1]) % 7 == 0


def local_planes(src, xy, *, neighbours=22):
    """Regularised robust moving planes. Only XY controls neighbourhoods."""
    dd, ii = cKDTree(src[:, :2]).query(xy, k=neighbours)
    x = src[ii, :2] - xy[:, None, :]
    a = np.concatenate([np.ones((*x.shape[:2], 1)), x], axis=-1)
    z = src[ii, 2]
    base = np.median(z, axis=1)
    w = 1 / (0.1 + dd**2)
    normal = np.zeros((len(xy), 3))
    normal[:, 0] = base
    for _ in range(5):
        err = abs((a * normal[:, None, :]).sum(axis=2) - z)
        wt = w * np.minimum(1, 0.09 / np.maximum(err, 1e-7))
        aw = a.swapaxes(1, 2) * wt[:, None, :]
        normal = np.linalg.solve(aw @ a + np.diag([0, 0.01, 0.01]), aw @ z[:, :, None])[:, :, 0]
    residual = abs((a * normal[:, None, :]).sum(axis=2) - z)
    support = (dd[:, 0] <= 0.45) & (dd[:, 7] <= 0.95) & (np.linalg.norm(normal[:, 1:], axis=1) <= 2.5)
    support &= (residual <= 0.35).sum(axis=1) >= max(8, int(np.ceil(0.54 * neighbours)))
    return normal[:, 0], support


def construct(raw, poly, neighbours, grid, ground, laser, *, transitions=False, adaptive=False, primary="photo-5679"):
    domain = poly.buffer(0.8)
    for other in neighbours:
        domain = domain.difference(other.buffer(0.8).difference(poly)).difference(other.buffer(0.15))
    h = raw[:, 2] - terrain_at(raw, grid, ground)
    keep = contains_xy(domain, *raw[:, :2].T) & (h > 1.8) & (h < 100)
    p = raw[keep]
    if len(p) < 22:
        return None
    # Do not pull eave observations down to terrain as walls. The mapped
    # outline remains a proxy, independent of the external evidence band.
    w, s, e, n = poly.bounds
    x, y = np.meshgrid(
        np.arange(np.floor(w * 5), np.ceil(e * 5) + 1) / 5,
        np.arange(np.floor(s * 5), np.ceil(n * 5) + 1) / 5,
    )
    xy = np.c_[x.ravel(), y.ravel()]
    xy = xy[contains_xy(poly.buffer(-0.09), *xy.T)]
    perimeter = get_coordinates(segmentize(poly.boundary, 0.2))
    xy = np.unique(np.vstack((xy, perimeter)), axis=0)
    if len(xy) < 4:
        return None
    # Choose between fixed interior proposals on training returns only.
    inside = p[contains_xy(poly, *p[:, :2].T)]
    # Coarser statistical bins for sparse surveys. Keep the 20 cm mesh
    # lattice, withheld cells, slope limits and coverage thresholds fixed.
    cell = float(np.clip(np.sqrt(poly.area / max(len(inside), 1)), 0.2, 0.65)) if adaptive else 0.2
    model = {}
    best = 0.8
    for inset in (0.8, 0.5):
        core = poly.buffer(-inset, join_style="mitre")
        if not isinstance(core, Polygon) or core.is_empty:
            continue
        proposal = fit_roof(inside, core, cell=cell)
        if proposal.get("status") != "inferred":
            continue
        predicted = np.array([height_at(proposal, *a) for a in inside[:, :2]])
        match = inside[abs(predicted - inside[:, 2]) <= 0.35]
        score = len(match) / len(inside)
        if score < best:
            continue
        dist = cKDTree(match[:, :2]).query(xy)[0]
        if np.quantile(dist, 0.95) > 0.8:
            continue
        model = dict(proposal, inset_m=inset, training_fraction=score)
        best = score
        z = np.array([height_at(model, *a) for a in xy])
        valid = dist <= 1.25
    from ramstad_ridge import predict, proposals

    for proposal in proposals(poly, inside, laser, primary=primary):
        predicted = predict(proposal, inside[:, :2])
        match = inside[abs(predicted - inside[:, 2]) <= 0.35]
        score = len(match) / len(inside)
        if score <= max(best, 0.9):
            continue
        dist = cKDTree(match[:, :2]).query(xy)[0]
        if np.quantile(dist, 0.95) > 0.8:
            continue
        model = dict(proposal, status="inferred", training_fraction=score)
        best = score
        z = predict(model, xy)
        valid = dist <= 1.25
    if model.get("status") != "inferred":
        stable = p[contains_xy(poly.buffer(-0.35), *p[:, :2].T)]
        if len(stable) < 22:
            return None
        z, valid = local_planes(stable, xy, neighbours=12 if cell > .4 else 22)
        # Permit a short inferred continuation only from measured, low-slope patches.
        # Invalid gaps larger than the support radius remain barriers.
        if not valid.any():
            return None
        anchors = xy[valid]
        d, i = cKDTree(anchors).query(xy, k=min(12, len(anchors)))
        if len(anchors) < 12:
            return None
        weights = 1 / (0.04 + d**2)
        weights /= weights.sum(axis=1, keepdims=True)
        z = np.sum(z[valid][i] * weights, axis=1)
        valid = d[:, 0] <= 1.0
        # Bound changes between adjacent 20 cm samples. Retain the extent of
        # the original support mask and never use evaluation heights here.
        from scipy.sparse import csr_matrix

        pairs = cKDTree(xy).query_pairs(0.32, output_type="ndarray")
        pairs = pairs[valid[pairs].all(axis=1)]
        a, b = pairs.T
        links = csr_matrix((np.ones(len(a)), (a, b)), shape=(len(xy), len(xy)))
        links = links + links.T
        mass = np.asarray(links.sum(axis=1)).ravel()
        original = z.copy()
        for _ in range(10):
            z = (2 * original + links @ z) / (2 + mass)
        # Limit steep local oscillations only within a 35 cm displacement
        # budget. Larger discontinuities still fail the triangle slope test.
        before = z.copy()
        limit = 1.6 * np.linalg.norm(xy[a] - xy[b], axis=1)
        for _ in range(24):
            delta = z[a] - z[b]
            excess = delta - np.clip(delta, -limit, limit)
            if not np.any(excess):
                break
            change = np.bincount(b, weights=excess, minlength=len(z)) - np.bincount(
                a, weights=excess, minlength=len(z)
            )
            z = before + np.clip(z - before + change / np.maximum(2, mass), -0.35, 0.35)
        if transitions:
            from step_support import transition

            z, detail = transition(xy, z, a, b, stable, before)
        model = {
            "max_adjustment_m": float(abs(before - z).max()),
            "kind": "regularised-local-planes",
            "extrapolated_vertices": int((valid & (d[:, 0] > 0)).sum()),
        }
        if transitions:
            model["transition"] = detail
    if adaptive:
        model["support_cell_m"] = cell
    v = np.c_[xy, z]
    g = terrain_at(v, grid, ground)
    valid &= z - g > 1.8
    # Keep invalid vertices in the triangulation to block bridging unsupported areas.
    tin = Delaunay(xy - xy[0])
    t = tin.simplices
    edges = v[t] - v[np.roll(t, 1, axis=1)]
    ok = valid[t].all(axis=1) & (np.linalg.norm(edges[:, :, :2], axis=2) <= 0.42).all(axis=1)
    ok &= (abs(edges[:, :, 2]) <= 2.5 * np.linalg.norm(edges[:, :, :2], axis=2) + 0.05).all(axis=1)
    ok &= np.abs(edges[:, 0, 0] * edges[:, 1, 1] - edges[:, 0, 1] * edges[:, 1, 0]) > 1e-6
    ids = np.flatnonzero(ok)
    ok[ids] &= covers(poly.buffer(1e-8), polygons(xy[t[ids]]))
    if not ok.any():
        return None
    return v, tin, ok, g, model


def compare(mesh, raw):
    v, tin, ok, _ = mesh
    xy = raw[:, :2] - v[0, :2]
    si = tin.find_simplex(xy, tol=1e-9)
    ids = np.flatnonzero((si >= 0) & ok[si])
    T = tin.transform[si[ids]]
    b = np.einsum("nij,nj->ni", T[:, :2], xy[ids] - T[:, 2])
    z = np.sum(v[tin.simplices[si[ids]], 2] * np.c_[b, 1 - b.sum(axis=1)], axis=1)
    err = z - raw[ids, 2]
    return {
        "total": len(raw),
        "predicted": len(ids),
        "within": int((abs(err) <= 0.35).sum()),
        "p90_m": float(np.quantile(abs(err), 0.9)) if len(err) else None,
        "rmse_m": float(np.sqrt(np.mean(err**2))) if len(err) else None,
    }


def candidate(clouds, poly, others, grid, ground, *, transitions=False, domain=None, primary="photo-5679", adaptive=False):
    raw = clouds.get(primary)
    if raw is None or not len(raw):
        return None, None, {"status": "no-fit", "reason": "no-primary", "geometry_admitted": False}
    laser = clouds.get("lidar-416", np.empty((0, 3)))
    mask = evaluation(raw[:, :2])
    if primary == "lidar-416":
        laser = raw[~mask]
    domain = poly if domain is None else domain
    mesh = construct(
        raw[~mask], domain, others, grid, ground, laser, transitions=transitions, adaptive=adaptive, primary=primary
    )
    if mesh is None:
        return None, None, {"status": "no-fit", "reason": "no-supported-roof", "geometry_admitted": False}
    *mesh, model = mesh
    v, tin, ok, g = mesh
    t = tin.simplices[ok]
    verts, faces, report = close_patch(v, t, g, domain)
    if verts is not None:
        # Reconstruct the exact mask from the surviving source triangle IDs.
        dist, idx = cKDTree(v[:, :2]).query(verts[: len(verts) // 2, :2])
        if np.any(dist != 0):
            raise ValueError("vertex lineage")
        selected = set(map(tuple, np.sort(idx[faces[: report["top_faces"]]], axis=1)))
        ok[:] = [tuple(tri) in selected for tri in np.sort(tin.simplices, axis=1)]
        if int(ok.sum()) != report["top_faces"]:
            raise ValueError("face lineage")
    # No refit after scoring. All inputs inside the footprint count, even low returns.
    audit = {}
    for name, a in clouds.items():
        if name == primary:
            a = a[mask]
        inside = contains_xy(poly, *a[:, :2].T)
        h = a[:, 2] - terrain_at(a, grid, ground)
        audit[name] = {"all": compare(mesh, a[inside]), "elevated": compare(mesh, a[inside & (h > 1.8)])}
    report.update(
        model=model,
        evaluation=audit,
        evaluated_surface="closed-top" if verts is not None else "open-proposal",
        geometry_admitted=False,
        building_review_eligible=False,
        roof_vertices_unchanged=False,
        review_reason="inferred-roof-and-map-wall-proxy",
        authority="inferred-local-photo-planes",
        laser_416_role="model-selection-only" if len(laser) else "no-coverage",
    )
    return verts, faces, report
