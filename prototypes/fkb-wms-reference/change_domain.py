"""Detect a coherent low end in two photo projects contradicting historic laser."""
import numpy as np
from shapely import contains_xy
from shapely.geometry import Polygon

from photo_surface_patches import terrain_at
from ramstad_envelope import evaluation


def changed_domain(clouds, poly, grid, ground):
    """Propose a separate photo-era domain. Never edit the registered polygon."""
    observations = {}
    for name in ("photo-5679", "photo-5997", "lidar-416", "lidar-417"):
        if name not in clouds:
            continue
        a = clouds[name]
        inside = contains_xy(poly, *a[:, :2].T)
        if name == "photo-5679":
            inside &= ~evaluation(a[:, :2])
        a = a[inside]
        h = a[:, 2] - terrain_at(a, grid, ground)
        valid = np.isfinite(h)
        if valid.sum() < 60:
            return poly, None
        observations[name] = (a[valid, :2], h[valid])
    if not {"photo-5679", "photo-5997", "lidar-416"} <= observations.keys():
        return poly, None
    xy, h = observations["photo-5679"]
    if not 0.15 <= (h < 1.8).mean() <= 0.45:
        return poly, None
    ring = np.asarray(poly.exterior.coords)[:, :2]
    delta = np.diff(ring, axis=0)
    edge = delta[np.linalg.norm(delta, axis=1).argmax()]
    u = edge / np.linalg.norm(edge)
    v = np.array([-u[1], u[0]])
    center = np.asarray(poly.centroid.coords[0])
    best = None
    for axis in (u, -u, v, -v):
        along = (xy - center) @ axis
        low = h < 1.8
        order = np.argsort(along)
        errors = np.cumsum(low[order]) + np.cumsum((~low)[order][::-1])[::-1] - (~low)[order]
        index = int(errors.argmin())
        if index + 1 == len(order) or errors[index] > 0.13 * len(xy):
            continue
        cut = float(along[order[index:index + 2]].mean())
        if along.max() - cut < 2 or cut - along.min() < 3:
            continue
        counts = {}
        for name, (points, heights) in observations.items():
            x = (points - center) @ axis - cut
            photo = name.startswith("photo-")
            end = heights[x > 0.5]
            core = heights[x < -0.5]
            if len(end) < 20 or len(core) < 40:
                break
            fraction = float(np.mean(end < 1.8))
            if (fraction if photo else 1 - fraction) < 0.8 or np.mean(core > 1.8) < 0.8:
                break
            counts[name] = {"end_n": len(end), "low_fraction": fraction}
        else:
            if best is None or best[0] > errors[index]:
                best = errors[index], axis, cut, counts
    if best is None:
        return poly, None
    _, axis, cut, counts = best
    origin = center + cut * axis
    radius = poly.length
    side = radius * np.array([-axis[1], axis[0]])
    back = origin - radius * axis
    domain = poly.intersection(Polygon([origin + side, origin - side, back - side, back + side]))
    if not isinstance(domain, Polygon) or not 0.55 <= domain.area / poly.area <= 0.85:
        return poly, None
    return domain, {
        "status": "photo-laser-conflict",
        "evidence": counts,
        "original_m2": poly.area,
        "hypothesis_m2": domain.area,
        "xy": np.asarray(domain.exterior.coords).tolist(),
    }
