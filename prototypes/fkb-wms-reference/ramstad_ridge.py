"""A historical ridge may propose direction, but cannot supply a missing roof."""

import numpy as np
from scipy.optimize import least_squares
from shapely import contains_xy


def predict(model, xy):
    x = (xy - np.asarray(model["origin"])) @ model["normal"] - model["ridge_offset"]
    ridge, plus, minus = model["coefficients"]
    return ridge + model["z_origin"] + np.maximum(x, 0) * plus + np.maximum(-x, 0) * minus


def proposals(poly, training, laser, *, primary="photo-5679"):
    # Only an inset, fixed before reading heights. Both principal axes compete.
    inner = poly.buffer(-0.45)
    if inner.is_empty:
        return
    a = training[contains_xy(inner, *training[:, :2].T)]
    b = laser[contains_xy(inner, *laser[:, :2].T)]
    if min(len(a), len(b)) < 40:
        return
    origin = np.array(poly.centroid.coords[0])
    z0 = float(np.median(a[:, 2]))
    sides = np.diff(np.array(poly.minimum_rotated_rectangle.exterior.coords), axis=0)
    for axis in sides[:2]:
        normal = axis / np.linalg.norm(axis)
        u = (a[:, :2] - origin) @ normal
        v = (b[:, :2] - origin) @ normal

        if np.quantile(u, 0.18) >= np.quantile(u, 0.82):
            continue

        def fit(x, z, initial, u=u):
            def res(params):
                r, p, m, offset = params
                t = x - offset
                return r + p * np.maximum(t, 0) + m * np.maximum(-t, 0) - (z - z0)

            return least_squares(
                res,
                initial,
                loss="soft_l1",
                f_scale=0.12,
                max_nfev=35,
                bounds=(
                    [-np.inf, -2.0, -2.0, np.quantile(u, 0.18)],
                    [np.inf, -0.08, -0.08, np.quantile(u, 0.82)],
                ),
            ).x

        seed = fit(v, b[:, 2], [0.0, -0.5, -0.5, np.median(u)])
        r, p, m, offset = fit(u, a[:, 2], seed)
        model = {
            "kind": "gable",
            "origin": origin.tolist(),
            "normal": normal.tolist(),
            "z_origin": z0,
            "ridge_offset": float(offset),
            "coefficients": [float(r), float(p), float(m)],
            "source": ("lidar-416-seed-and-refit" if primary == "lidar-416"
                       else f"lidar-416-seed-{primary}-refit"),
        }
        # Agreement must span both sides in each survey, not only the ridge.
        for src, x in ((a, u), (b, v)):
            err = abs(predict(model, src[:, :2]) - src[:, 2])
            if any(mask.sum() < 15 or np.median(err[mask]) > 0.35 for mask in (x < offset, x >= offset)):
                break
        else:
            yield model
