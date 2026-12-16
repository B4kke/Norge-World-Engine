"""Diagnostic only: quantify roof support discarded by the footprint boundary.

The expanded search is not an observed roof outline, a wall footprint or a
geometry change. A positive residual is not a classified chimney.
"""
from __future__ import annotations
import numpy as np
from shapely import contains_xy, intersects_xy
from shapely.geometry import Polygon, box
from shapely.strtree import STRtree
from .reconstruction_roof import fit_roof, height_at


class RoofBoundaryContext:
    def __init__(self, features):
        from shapely.geometry import shape
        self.ids=[];self.geometries=[]
        for f in features:
            p=shape(f["geometry"])
            if p.is_valid and not p.is_empty and p.geom_type in ("Polygon","MultiPolygon"):
                self.ids.append(str(f.get("id") or f.get("properties",{}).get("source_id") or ""))
                self.geometries.append(p)
        self.tree=STRtree(self.geometries)

    def neighbours(self,domain,identity):
        return [self.geometries[i] for i in sorted(self.tree.query(domain,predicate="intersects"))
                if self.ids[i]!=identity]


def boundary_diagnostic(index,grid,ground,footprint,*,support_cell,neighbours=(),
                        existing_model=None,compare_fit=False,include_expanded_model=False):
    """One-metre bounded search; no threshold change or geometry mutation."""
    outer=Polygon(footprint.exterior).buffer(1.)
    # Preserve courtyard holes rather than treating them as roof eaves.
    for ring in footprint.interiors:
        outer=outer.difference(Polygon(ring))
    report={"status":"diagnostic-only","authority":"unclassified-elevated-photo-return-support-not-roof-outline",
            "search_margin_m":1.,"footprint_area_m2":float(footprint.area)}
    extent=box(grid.west,grid.north-grid.height*grid.cell,
               grid.west+grid.width*grid.cell,grid.north)
    if not extent.covers(outer):
        return {**report,"status":"unresolved","reason":"incomplete-search-halo"}
    raw=index.query(outer,grid,ground)
    if len(raw)>50_000:
        return {**report,"status":"unresolved","reason":"diagnostic-point-budget"}
    inside=contains_xy(footprint,raw[:,0],raw[:,1])
    excluded=np.zeros(len(raw),bool)
    for neighbour in neighbours:
        excluded|=(~inside)&intersects_xy(neighbour,raw[:,0],raw[:,1])
    interior=raw[inside];ring=raw[~inside&~excluded]
    combined=np.concatenate((interior,ring))
    report.update(interior_elevated_points=len(interior),
                  exterior_elevated_points=len(ring),
                  exterior_points_in_other_footprints=int(excluded.sum()),
                  expanded_area_m2=float(outer.area))
    model=existing_model if existing_model and existing_model.get("status")=="inferred" else None
    if compare_fit and len(ring)>=8 and len(combined)>=20 and isinstance(outer,Polygon):
        # Same fit routine and thresholds. The domain and samples are the
        # only deliberate change; these are different holdouts, not a survey.
        original=fit_roof(interior,footprint,cell=support_cell)
        expanded=fit_roof(combined,outer,cell=support_cell)
        def compact(f):
            return {k:f[k] for k in ("status","kind","coverage","cells",
                    "holdout_cells","holdout_rmse_m","inlier_fraction") if k in f}
        report["fit_comparison"]={"original":compact(original),"expanded":compact(expanded),
                                  "authority":"same-campaign-model-sensitivity-not-independent-validation"}
        if include_expanded_model and original.get("status")!="inferred" and expanded.get("status")=="inferred":
            report["expanded_model"]=expanded
        model=original if original.get("status")=="inferred" else expanded if expanded.get("status")=="inferred" else model
    if model is not None:
        def residual(points):
            return points[:,2]-np.array([height_at(model,x,y) for x,y in points[:,:2]])
        exterior_error=residual(ring)
        interior_error=residual(interior)
        # Extrapolated plane agreement is only a candidate for further work.
        report["exterior_model_consistent_points"]=int((np.abs(exterior_error)<=.35).sum())
        report["interior_positive_residual_over_0_5m"]=int((interior_error>.5).sum())
        report["interior_residual_p90_m"]=float(np.quantile(np.abs(interior_error),.9)) if len(interior_error) else None
        report["residual_authority"]="descriptive-not-independent-holdout-or-chimney-classification"
    return report
