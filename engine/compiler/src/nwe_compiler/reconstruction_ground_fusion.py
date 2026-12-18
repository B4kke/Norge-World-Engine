"""Experimental multi-campaign ground candidate; no datum or epoch correction.

Use classified ground and DTM only, retain conflicts, avoid averaging
different campaigns. Supplemental measurements cannot silently resurrect
a primary conflict. Resolution is a selection heuristic, not accuracy.
"""
import numpy as np
from .reconstruction_grid import fuse_candidates

def ground_fusion(grid,primary,supplemental,scales,roles):
    sources={**primary,**supplemental}
    if set(primary)&set(supplemental):raise ValueError("duplicate ground source")
    if not sources:raise ValueError("no ground evidence")
    if set(sources)-set(scales) or set(sources)-set(roles):raise ValueError("missing ground source metadata")
    for name in sources:
        if roles[name] not in ("lidar","dtm") or not np.isfinite(scales[name]) or scales[name]<=0:
            raise ValueError("invalid ground source support")
    # Raw class-2 observations have direct measurement authority over
    # raster estimates when both agree. Within each role, prefer finer
    # documented support; deterministic ties are not a claim of accuracy.
    priority=sorted(sources,key=lambda k:(roles[k]!="lidar",scales[k],k not in primary,k))
    result=fuse_candidates(grid,sources,tolerance_m=.35,priority=priority)
    old=fuse_candidates(grid,primary,tolerance_m=.35,priority=[k for k in ("lidar","dtm") if k in primary])
    new_valid=np.isfinite(result["height"])
    old_valid=np.isfinite(old["height"])
    by_source={}
    for i,name in enumerate(priority,1):
        valid=np.isfinite(sources[name]);chosen=result["source"]==i
        by_source[name]={"role":roles[name],"support_m":float(scales[name]),
                         "available_cells":int(valid.sum()),"selected_cells":int(chosen.sum()),
                         "conflict_cells":int((valid&result["conflict"]).sum()),
                         "new_coverage_cells":int((chosen&~old_valid).sum())}
    report={"authority":"experimental-ground-candidate-not-survey-or-promotion",
            "priority":priority,"sources":by_source,"primary_valid_cells":int(old_valid.sum()),
            "combined_valid_cells":int(new_valid.sum()),
            "added_coverage_cells":int((new_valid&~old_valid).sum()),
            "lost_coverage_cells":int((old_valid&~new_valid).sum()),
            "primary_conflicts":int(old["conflict"].sum()),
            "combined_conflicts":int(result["conflict"].sum()),
            "new_conflicts":int((result["conflict"]&~old["conflict"]).sum())}
    return result,old,report
