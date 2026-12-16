"""Opt-in structural roof preview from a separately held-out parametric fit.

A fitted surface can span ordinary point spacing without interpolating every
fine cell. Never treat the resulting roof, walls or floor as observed truth.
"""
from __future__ import annotations
import numpy as np
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import Polygon
from shapely.ops import unary_union
from .reconstruction_roof import fit_roof, height_at, roof_facets, closed_building_shell


def structural_roof_preview(x, y, inside, surface, ground, footprint, model, *,
                            support_cell, ground_at, native_xyz=None, detail_boxes=None):
    report = {"status": "unresolved", "method": "supported-structural-roof",
              "authority": "single-source-structural-hypothesis-not-surveyed"}
    def reject(reason):
        return {**report, "reason": reason}
    if not np.isfinite(support_cell) or support_cell <= 0:
        raise ValueError("invalid support scale")
    if (model.get("status") != "inferred" or
        model.get("holdout_rmse_m", float("inf")) > .35 or
        model.get("inlier_fraction", 0.) < .8 or
        model.get("holdout_cells", 0) < 5):
        return reject("no-validated-structural-model")
    x, y, inside, surface, ground = map(np.asarray, (x, y, inside, surface, ground))
    if not (x.shape == y.shape == inside.shape == surface.shape == ground.shape):
        raise ValueError("unaligned structural roof inputs")
    if inside.dtype != np.bool_ or not isinstance(footprint, Polygon) or not footprint.is_valid:
        raise ValueError("invalid structural roof domain")
    n = int(inside.sum())
    if n < 20 or n > 250_000:
        return reject("structural-domain-budget")
    observed = inside & np.isfinite(surface) & np.isfinite(ground)
    rel = surface - ground
    elevated = observed & (rel > 1.8) & (rel < 100.)
    count = int(elevated.sum())
    report.update(fine_occupancy=count/n, observed_cells=int(observed.sum()),
                  elevated_cells=count, support_cell_m=float(support_cell),
                  observed_nonroof_fraction=float((observed & ~elevated).sum()/max(1, observed.sum())))
    if count < 20 or report["observed_nonroof_fraction"] > .10:
        return reject("insufficient-or-incompatible-roof-observations")
    if not np.isfinite(ground[inside]).all():
        return reject("incomplete-ground-support")
    points = np.column_stack((x[elevated], y[elevated]))
    observations = surface[elevated]
    if native_xyz is not None:
        raw = np.asarray(native_xyz, dtype=float)
        if raw.ndim != 2 or raw.shape[1] != 3 or not np.isfinite(raw).all():
            raise ValueError("invalid native roof points")
        if len(raw) < 20 or len(raw) > 50_000:
            return reject("native-photo-point-budget")
        if not contains_xy(footprint, raw[:,0], raw[:,1]).all():
            raise ValueError("native roof points outside footprint")
        points, observations = raw[:,:2], raw[:,2]
        report["support_basis"] = "native-photo-xyz-not-classified-roof"
        report["native_elevated_samples"] = len(raw)
    query = np.column_stack((x[inside], y[inside]))
    support_points=points
    if detail_boxes:
        if native_xyz is None:raise ValueError("compound roof requires native observations")
        from .reconstruction_roof_upstands import detail_membership,compound_heights
        support_points=points[detail_membership(points,detail_boxes)<0]
        if len(support_points)<20:return reject("insufficient-main-roof-support")
        report["compound_detail_count"]=len(detail_boxes)
    tree = cKDTree(support_points)
    distances = tree.query(query, k=1)[0]
    # A bounded structural model may bridge ordinary native spacing, never
    # arbitrary holes. Require 95% of the domain within one support cell
    # (minimum 0.5m), and cap the worst gap at 1.5m.
    near = max(.5, min(1., float(support_cell)))
    cap = min(1.5, max(.75, 2.*float(support_cell)))
    report.update(near_radius_m=near, gap_cap_m=cap,
                  near_fraction=float(np.mean(distances <= near)),
                  interior_distance_p95_m=float(np.quantile(distances, .95)),
                  interior_distance_max_m=float(distances.max()))
    if report["near_fraction"] < .95 or report["interior_distance_max_m"] > cap:
        return reject("structural-interior-gap")
    boundary = []
    for ring in (footprint.exterior, *footprint.interiors):
        coords = np.asarray(ring.coords)
        for a,b in zip(coords[:-1], coords[1:]):
            count = max(1, int(np.ceil(np.linalg.norm(b-a)/.25)))
            if len(boundary)+count > 50_000:
                return reject("structural-boundary-budget")
            boundary.extend(a+(b-a)*i/count for i in range(count))
    bd = tree.query(np.asarray(boundary), k=1)[0]
    report["boundary_distance_max_m"] = float(bd.max())
    if bd.max() > cap:
        return reject("structural-boundary-gap")
    # The fit's untouched spatial holdout remains the out-of-sample gate.
    # This additional residual audit is explicitly in-sample, against all
    # original occupied cells, not independent truth.
    predicted = compound_heights(lambda a,b:height_at(model,a,b),points,detail_boxes) if detail_boxes else np.array([height_at(model, a, b) for a,b in points])
    residual = np.abs(predicted - observations)
    if not np.isfinite(residual).all():
        return reject("structural-observation-disagreement")
    if native_xyz is not None:
        # Equal spatial-bin influence: dense strips cannot mask a bad region.
        origin = np.asarray(model["origin"])
        keys = np.floor((points-origin)/support_cell).astype(np.int64)
        order = np.lexsort((keys[:,1],keys[:,0]))
        _, starts, counts = np.unique(keys[order],axis=0,return_index=True,return_counts=True)
        values = residual[order]
        bin_error = [float(np.quantile(values[i:i+n],.9)) for i,n in zip(starts,counts)]
        report["residual_bins"] = len(bin_error)
        report["observed_residual_p90_m"] = float(np.quantile(bin_error,.9))
        # Preserve the original raster veto even when fitting native XYZ.
        cell_xy=np.column_stack((x[elevated],y[elevated]))
        cell_pred = compound_heights(lambda a,b:height_at(model,a,b),cell_xy,detail_boxes) if detail_boxes else np.array([height_at(model,a,b) for a,b in cell_xy])
        cell_error = np.abs(cell_pred-surface[elevated])
        if not np.isfinite(cell_error).all():
            return reject("structural-observation-disagreement")
        report["raster_residual_p90_m"] = float(np.quantile(cell_error,.9))
        if report["raster_residual_p90_m"] > .45:
            return reject("native-photo-raster-disagreement")
    else:
        report["observed_residual_p90_m"] = float(np.quantile(residual,.9))
    if report["observed_residual_p90_m"] > .45:
        return reject("structural-observation-disagreement")
    heights = np.array([height_at(model, a,b) for a,b in query])
    if not np.isfinite(heights).all() or np.any(heights-ground[inside] < 1.):
        return reject("structural-ground-intersection")
    triangles = roof_facets(model, footprint)
    if not triangles:
        return reject("structural-no-facets")
    polygons = [Polygon([(a,b) for a,b,_ in tri]) for tri in triangles]
    union = unary_union(polygons)
    if (union.symmetric_difference(footprint).area > 1e-6*footprint.area or
        abs(sum(p.area for p in polygons)-footprint.area) > 1e-6*footprint.area):
        return reject("structural-footprint-mismatch")
    shell = closed_building_shell(triangles, ground_at)
    if shell["status"] != "candidate":
        return reject("structural-shell-"+shell["status"])
    return {**report, "status":"preview-candidate", "source":"photogeometry",
            "fit_kind":model["kind"], "fit_holdout_rmse_m":model["holdout_rmse_m"],
            "shell":shell}


def native_photo_roof_preview(x,y,inside,surface,ground,footprint,raw,*,support_cell,ground_at):
    """Fit real XYZ rather than quantized raster centroids; fallback only.

    Raw input is an elevated footprint-local subset of generic photo classes
    0/1/6, not an assertion of roof classification. Original low-surface and
    raster residual vetoes remain in force. No synthetic points are created.
    """
    raw = np.asarray(raw,dtype=float)
    if raw.ndim != 2 or raw.shape[1] != 3 or not np.isfinite(raw).all():
        raise ValueError("invalid native photo points")
    if not np.isfinite(support_cell) or support_cell <= 0:
        raise ValueError("invalid support scale")
    method = "native-photo-structural-roof"
    if len(raw) < 20 or len(raw) > 50_000:
        return {"status":"unresolved","method":method,"reason":"native-photo-point-budget",
                "native_elevated_samples":len(raw)}
    if not contains_xy(footprint,raw[:,0],raw[:,1]).all():
        raise ValueError("native roof points outside footprint")
    model = fit_roof(raw,footprint,cell=support_cell)
    result = structural_roof_preview(x,y,inside,surface,ground,footprint,model,
        support_cell=support_cell,ground_at=ground_at,native_xyz=raw)
    result["method"] = method
    result["native_elevated_samples"] = len(raw)
    result["native_fit"] = {k:model[k] for k in
        ("status","kind","coverage","cells","holdout_cells","holdout_rmse_m",
         "selection_rmse_m","inlier_fraction") if k in model}
    return result
