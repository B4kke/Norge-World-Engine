"""Laser-only rescue proposals, screened against non-test photo samples."""

import json
import shutil
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from shapely import contains_xy

from district_trial import ORIGIN, PRIMARY
from photo_first_surface import write_ply
from photo_surface_patches import read_ply, terrain_at
from ramstad_edge_audit import on_surface
from ramstad_envelope import candidate, evaluation
from ramstad_support import measure, support
from ramstad_trial import verify_export
from shell_residual import summarize


def vertical_metrics(e):
    good = e[np.isfinite(e)]
    return {
        "total": len(e),
        "predicted": len(good),
        "within": int((abs(good) <= 0.35).sum()),
        "p90_m": float(np.quantile(abs(good), 0.9)) if len(good) else None,
        "rmse_m": float(np.sqrt(np.mean(good**2))) if len(good) else None,
    }


def rescue(task):
    folder, row, poly, others, grid, data = task
    ground = data["dtm-416"]
    clouds = {k: a for k, a in data.items() if k.startswith(("photo-", "lidar-"))}
    photo = clouds[PRIMARY]
    photo = photo[contains_xy(poly, *photo[:, :2].T)]
    reserved = evaluation(photo[:, :2])
    high = photo[:, 2] - terrain_at(photo, grid, ground) > 1.8
    check = photo[~reserved & high]
    trials = row["rescue"] = []
    for key in ("lidar-416", "lidar-417"):
        if row["counts"][key] < 40:
            continue
        # Do not mix dates or feed the primary photo holdout into proposals.
        src = {key: clouds[key]}
        v, t, r = candidate(
            src, poly, others, grid, data["dtm-" + key[-3:]], primary=key, transitions=True
        )
        trial = {"source": key, "reason": r.get("reason", r["status"])}
        trials.append(trial)
        if v is None or r["interior_voids"]:
            if v is not None:
                trial["reason"] = "roof-void"
            continue
        err = on_surface(v, t[: r["top_faces"]], check) - check[:, 2]
        trial["photo_training"] = vertical_metrics(err)
        if (
            len(err) < 20
            or (abs(err) <= 0.5).sum() < 0.75 * len(err)
            or len(check) < 0.6 * (~reserved).sum()
        ):
            trial["reason"] = "insufficient-photo-agreement"
            continue
        trial["reason"] = "diagnostic-only"
        path = folder / (row["id"].split(":")[-1] + ".ply")
        write_ply(path, v, t, ORIGIN)
        r.update(verify_export(path, ORIGIN, r))
        v, t = read_ply(path, ORIGIN)
        top = t[: r["top_faces"]]
        q = photo[reserved]
        err = on_surface(v, top, q) - q[:, 2]
        r["evaluation"][PRIMARY] = {
            "all": vertical_metrics(err),
            "elevated": vertical_metrics(err[high[reserved]]),
        }
        r["exterior_3d"] = summarize(v, t, r["top_faces"], q)
        r["authority"] = "inferred-historical-laser"
        r["fit_source"] = key
        r["laser_416_role"] = "training" if key == "lidar-416" else "cross-check"
        r["review_reason"] = "historical-source-requires-date-review"
        centers = v[top].mean(axis=1)
        measurements = measure(grid, data, clouds, centers, secondary="photo-5679")
        r["cross_source"] = {n: support(z, centers) for n, z in measurements.items() if n != key}
        row["report"] = r
        break
    print(row["id"], row["report"].get("fit_source", "unchanged"), flush=True)
    return row


def recover(baseline, folder, polys, grids, samples, meta, workers):
    rows = json.loads((baseline / "buildings.json").read_text())
    old = json.loads((baseline / "sources.json").read_text())
    if old.get("adaptive") or old.get("recovery") or old["primary"] != PRIMARY:
        raise ValueError("expected the original photo-only trial")
    for field in ("archive_sha256", "osm_sha256", "bounds", "primary", "layers"):
        if old[field] != json.loads(json.dumps(meta[field])):
            raise ValueError("mismatched district " + field)
    if len(rows) != len(polys) or {r["id"] for r in rows} != polys.keys():
        raise ValueError("changed district ownership")
    folder.mkdir(exist_ok=False)
    tasks = []
    for row in rows:
        k = row["id"]
        if row["outline"] != [list(point) for point in polys[k].exterior.coords]:
            raise ValueError("changed baseline outline")
        r = row["report"]
        if "ply" in r:
            path = baseline / (k.split(":")[-1] + ".ply")
            if r["ply"] != path.name or verify_export(path, ORIGIN, r)["sha256"] != r["sha256"]:
                raise ValueError("changed baseline shell")
            shutil.copyfile(path, folder / path.name)
            if not r["interior_voids"]:
                continue
        neighbours = [p for j, p in polys.items() if j != k and polys[k].distance(p) < 1.8]
        tasks.append((folder, row, polys[k], neighbours, grids[k], samples[k]))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        changed = {r["id"]: r for r in pool.map(rescue, tasks)}
    return [changed.get(r["id"], r) for r in rows]
