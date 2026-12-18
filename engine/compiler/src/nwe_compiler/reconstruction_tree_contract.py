"""Shared per-tree fit and export geometry contract.

Limits are current runtime representation limits, not biological limits.
Never clamp or split a giant crown to pretend it is one measured tree.
"""
import math

SHAPE_GROUPS=("narrow-tapered","raised-crown","broad-crown","unknown")
FIT_MODES=("measured-slices","sparse-envelope-proxy")
def finite(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def pair(v):return isinstance(v,(list,tuple)) and len(v)==2 and all(finite(x) for x in v)
def tree_geometry_reason(fit,*,require_root=True):
    keys=("height_m","crown_base_m","crown_top_m","crown_diameter_major_m","trunk_radius_m","anchor_ground_z_m")
    if not all(finite(fit.get(k)) for k in keys):return "nonfinite-or-missing-dimensions"
    if not .5<=fit["crown_diameter_major_m"]<=45:return "crown-diameter-outside-runtime-contract"
    if not 2.5<=fit["height_m"]<=60 or not 0<fit["trunk_radius_m"]<=1 or not 0<fit["crown_base_m"]<fit["crown_top_m"]<=70:
        return "invalid-tree-dimensions"
    if not pair(fit.get("root_xy")) or not pair(fit.get("anchor_xy")):return "invalid-tree-position"
    if fit.get("shape_group") not in SHAPE_GROUPS or fit.get("fit_mode","measured-slices") not in FIT_MODES:return "invalid-tree-shape"
    if require_root and (not finite(fit.get("root_ground_z_m")) or fit["anchor_ground_z_m"]+fit["crown_base_m"]<=fit["root_ground_z_m"]):
        return "invalid-crown-root-relationship"
    sections=fit.get("sections")
    if not isinstance(sections,list) or not 3<=len(sections)<=10:return "invalid-section-count"
    previous=0.
    for s in sections:
        if not isinstance(s,dict) or not pair(s.get("center_xy")) or not all(finite(s.get(k)) for k in ("height_m","radius_major_m","radius_minor_m","azimuth_deg")):
            return "invalid-tree-section"
        if not previous<s["height_m"]<=fit["crown_top_m"] or not 0<s["radius_minor_m"]<=s["radius_major_m"]<=22.5:
            return "invalid-tree-section"
        if math.dist(s["center_xy"],fit["anchor_xy"])>30:return "section-center-outside-runtime-contract"
        previous=s["height_m"]
    return None
