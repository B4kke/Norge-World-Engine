"""Finite support for steep measured transitions in experimental photo roofs."""
import numpy as np
from scipy.spatial import cKDTree


def transition(xy, z, a, b, raw, baseline):
    # Only regularise slope violations on existing links. Require measured
    # heights near the revised profile or on both sides of the transition.
    distance = np.linalg.norm(xy[a] - xy[b], axis=1)
    limit = 2.5 * distance + 0.04
    degree = np.bincount(np.r_[a, b], minlength=len(z)).clip(min=1)
    original = z.copy()
    for _ in range(96):
        delta = z[a] - z[b]
        bad = np.flatnonzero(abs(delta) > limit)
        if not len(bad):
            break
        i, j = a[bad], b[bad]
        diff = delta[bad] - np.sign(delta[bad]) * limit[bad]
        change = np.bincount(j, weights=diff, minlength=len(z)) - np.bincount(
            i, weights=diff, minlength=len(z)
        )
        z = baseline + np.clip(z - baseline + change / degree, -0.65, 0.65)
    moved = np.flatnonzero(abs(z - original) > 1e-6)
    if len(moved):
        # Anisotropic support, <= 45 cm horizontal and <= 35 cm vertical.
        scale = np.array([0.45, 0.45, 0.35])
        tree = cKDTree(raw / scale)
        d = tree.query(np.c_[xy[moved], z[moved]] / scale)[0]
        tree_xy = cKDTree(raw[:, :2])
        for i in moved[d > 1]:
            points = raw[tree_xy.query_ball_point(xy[i], 0.8)]
            offsets = points[:, :2] - xy[i]
            low = offsets[points[:, 2] < z[i]]
            high = offsets[points[:, 2] > z[i]]
            if min(len(low), len(high)) < 2 or (low @ high.T < 0).sum() < 4:
                z[i] = original[i]
    return z, {
        "changed_vertices": int((abs(z - original) > 1e-6).sum()),
        "max_delta_m": float(abs(z - original).max()),
        "role": "inferred-transition-not-measured-breakline",
    }
