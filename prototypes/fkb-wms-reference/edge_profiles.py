"""Exploratory cross-sections. An OSM boundary need not represent a wall."""
import numpy as np
from scipy.spatial import cKDTree

from photo_surface_patches import terrain_at
from ramstad_envelope import evaluation


def sources(data, grid):
    result = {}
    for key, xyz in data.items():
        if not key.startswith(("photo-", "lidar-")):
            continue
        if key == "photo-5679":
            xyz = xyz[~evaluation(xyz[:, :2])]
        ground = data["dtm-417" if key.endswith("-417") else "dtm-416"]
        height = xyz[:, 2] - terrain_at(xyz, grid, ground)
        ok = np.isfinite(height)
        result[key] = cKDTree(xyz[ok, :2]), height[ok]
    return result


def step(offset, height):
    """Locate a persistent drop. Reject sparse, oscillating and gradual profiles."""
    if len(height) < 10:
        return None
    order = np.argsort(offset)
    d, h = offset[order], height[order]
    left, right = h[d < -1], h[d > 1]
    if min(len(left), len(right)) < 3:
        return None
    high, low = np.median(left), np.median(right)
    if high < 2 or high - low < 1.8:
        return None
    upper = h > (high + low) / 2
    # Count inconsistent observations on each side of every possible split.
    errors = np.cumsum(~upper)[:-1] + np.cumsum(upper[::-1])[::-1][1:]
    valid = np.flatnonzero(errors == errors.min())
    if len(valid) != 1 or errors.min() > 0.12 * len(d):
        return None
    i = valid[0]
    x = (d[i] + d[i + 1]) / 2
    if abs(x) > 1 or d[i + 1] - d[i] > 0.45 or h[i] - h[i + 1] < 1:
        return None
    return float(x)


def profile(poly, clouds):
    ring = poly.exterior
    xy = np.asarray(ring.coords)[:, :2]
    samples = []
    for edge, (a, b) in enumerate(zip(xy[:-1], xy[1:], strict=True)):
        length = np.linalg.norm(b - a)
        if length < 2:
            continue
        along = (b - a) / length
        out = np.array([along[1], -along[0]]) * (1 if ring.is_ccw else -1)
        for dist in np.arange(1, length - 0.99, 1):
            center = a + dist * along
            offsets = {}
            for key, (tree, height) in clouds.items():
                idx = tree.query_ball_point(center, 2.1)
                delta = tree.data[idx] - center
                across = delta @ out
                keep = (abs(delta @ along) <= 0.6) & (abs(across) <= 2)
                pos = step(across[keep], height[idx][keep])
                if pos is not None:
                    offsets[key] = round(pos, 3)
            row = dict(edge=edge, along_m=float(dist), offsets_m=offsets)
            samples.append(row)
            families = {k.split("-")[0] for k in offsets}
            if len(families) == 2 and np.ptp(list(offsets.values())) <= 0.35:
                x = float(np.median(list(offsets.values())))
                row.update(offset_m=x, xy=(center + x * out).tolist())
    return samples
