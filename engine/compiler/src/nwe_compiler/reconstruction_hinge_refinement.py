"""Bounded development-only refinement of continuous roof hinge hypotheses.

Experimental, not a shell acceptance policy. No final-test observations are
accepted by this API. Coordinates are local metres; normals are unit vectors.
"""
import numpy as np


def design(xy, hinges):
    return np.column_stack([np.ones(len(xy)), xy, *[
        np.maximum(xy @ n - offset, 0.) for n, offset in hinges]])


def refine(train_xy, train_z, val_xy, val_z, hinges, *, cell, fit):
    """Return refined hinges, train coefficients and development diagnostics.

    The caller must pass an independent spatial final-test set only to its
    downstream acceptance gate, never call this based on final-test results.
    """
    tx, tz, vx, vz = map(lambda a: np.asarray(a, float),
                         (train_xy, train_z, val_xy, val_z))
    if (tx.shape != (len(tz), 2) or vx.shape != (len(vz), 2) or
        tz.ndim != 1 or vz.ndim != 1 or not all(np.isfinite(a).all() for a in (tx,tz,vx,vz)) or
        not np.isfinite(cell) or cell <= 0 or len(hinges) > 3 or
        not 24 <= len(tx) <= 3000 or not 8 <= len(vx) <= 3000):
        raise ValueError("invalid development arrays or budget")
    current = [(np.asarray(n, float).copy(), float(o)) for n,o in hinges]
    if any(n.shape != (2,) or not np.isfinite(n).all() or
           not np.isclose(np.linalg.norm(n),1.) or not np.isfinite(o) for n,o in current):
        raise ValueError("invalid hinge")
    evaluations = 0

    def evaluate(hs):
        nonlocal evaluations
        evaluations += 1
        for n,o in hs:
            u = tx @ n - o
            if min((u < 0).sum(), (u > 0).sum()) < 12:
                return None
        a = design(tx, hs)
        if np.linalg.matrix_rank(a) != a.shape[1] or np.linalg.cond(a) > 1e5:
            return None
        c = fit(a, tz)
        if c is None or not np.isfinite(c).all():
            return None
        rmse = float(np.sqrt(np.mean((design(vx, hs) @ c - vz)**2)))
        return (rmse, c) if np.isfinite(rmse) else None

    best = evaluate(current)
    if best is None:
        return None
    initial = best[0]
    # Fixed local coordinate descent: no extra hinge, no test-driven retry.
    # Rotate about the closest point of the old line to the local origin.
    for degrees, step in ((7.5, cell), (3.75, cell/2), (1.875, cell/4)):
        for i in range(len(current)):
            n,o = current[i]
            winner = current
            for angle in (-degrees, 0., degrees):
                a = np.deg2rad(angle)
                normal = np.array([np.cos(a)*n[0]-np.sin(a)*n[1],
                                   np.sin(a)*n[0]+np.cos(a)*n[1]])
                for shift in (-step,0.,step):
                    if angle == 0. and shift == 0.:
                        continue
                    trial = list(current)
                    trial[i] = (normal, float(o*(normal@n)+shift))
                    result = evaluate(trial)
                    if result is not None and result[0] < best[0] - .002:
                        best, winner = result, trial
            current = winner
    return current, best[1], {"initial_val_rmse_m":initial,
        "refined_val_rmse_m":best[0], "evaluations":evaluations,
        "authority":"development-only-not-final-holdout"}
