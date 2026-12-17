"""Secondary 3D diagnostic for the actual serialized roof and exposed walls."""
import numpy as np
from scipy.spatial import cKDTree
from trimesh.triangles import closest_point


def exterior_distance(v, t, top_count, q):
    """Find the nearest triangle, excluding the artificial DTM bottom.

    A roof vertex or point on a vertical wall edge supplies an upper bound.
    Any closer triangle must have a projected centroid within that bound
    plus its projected radius. This also works for vertical triangles.
    """
    if not len(q):
        return np.empty(0), np.empty(0, bool)
    if top_count < 1 or len(t) <= 2 * top_count or len(v) % 2:
        raise ValueError("expected paired roof and foundation and exposed walls")
    half = len(v) // 2
    if not np.array_equal(v[:half, :2], v[half:, :2]):
        raise ValueError("unpaired foundation")
    faces = np.vstack((t[:top_count], t[2 * top_count:]))
    tri = v[faces]
    center = tri[:, :, :2].mean(axis=1)
    radius = np.linalg.norm(tri[:, :, :2] - center[:, None], axis=2).max()
    index = cKDTree(center)
    bound = cKDTree(v[:half]).query(q)[0]
    ids = np.unique(t[2 * top_count:] % half)
    d, j = cKDTree(v[ids, :2]).query(q[:, :2])
    u = ids[j]
    dz = q[:, 2] - np.clip(q[:, 2], v[half + u, 2], v[u, 2])
    limit = np.minimum(bound, np.hypot(d, dz)) + radius + 1e-8
    distance = np.empty(len(q))
    wall = np.empty(len(q), bool)
    for start in range(0, len(q), 64):
        sl = slice(start, start + 64)
        batch = q[sl]
        groups = index.query_ball_point(batch[:, :2], limit[sl], return_sorted=True)
        sizes = np.array([len(g) for g in groups])
        if not sizes.all():
            raise ValueError("missing nearest face")
        face = np.concatenate(groups)
        p = np.repeat(batch, sizes, axis=0)
        delta = np.linalg.norm(closest_point(tri[face], p) - p, axis=1)
        first = np.cumsum(sizes) - sizes
        best = np.minimum.reduceat(delta, first)
        distance[sl] = best
        roof = np.minimum.reduceat(np.where(face < top_count, delta, np.inf), first)
        wall[sl] = best + 1e-8 < roof
    return distance, wall


def summarize(v, t, top_count, q):
    distance, wall = exterior_distance(v, t, top_count, q)
    return {
        "total": len(q),
        "nearest_wall": int(wall.sum()),
        "within": int((distance <= 0.35).sum()),
        "rmse_m": float(np.sqrt(np.mean(distance**2))) if len(q) else None,
        "p90_m": float(np.quantile(distance, 0.9)) if len(q) else None,
    }
