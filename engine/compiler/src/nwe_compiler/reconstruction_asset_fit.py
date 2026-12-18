"""Hybrid asset fitting: observed dimensions, illustrative model geometry.

Assets are normalized in metric ENU with root at (0,0,0).
A template is not a botanical identification. Never stretch a trunk
with the same XY scale as its crown.
"""
from __future__ import annotations
import math
import numpy as np
from .reconstruction_tree_contract import tree_geometry_reason

def tree_fit(profile, crown, *, allow_sparse=False):
    ident=profile["crown_id"]
    result={"crown_id":ident,"status":"unresolved","species":None}
    if profile.get("touches_tile_edge"):
        return {**result,"reason":"tile-edge-crown"}
    if profile.get("status")!="profiled" and not (allow_sparse and profile.get("horizontal_crown_support")):
        return {**result,"reason":"partial-or-insufficient-profile"}
    anchor=profile.get("anchor_ground_z_m")
    if anchor is None or not math.isfinite(anchor): return {**result,"reason":"missing-ground"}
    apex=np.asarray(profile["apex_xy"],float)
    height=float(profile["height_p98_m"])
    if apex.shape!=(2,) or not np.isfinite(apex).all() or not 2.5<=height<=60:
        return {**result,"reason":"invalid-dimensions"}
    sections=[]
    for s in profile["sections"]:
        if s.get("support_quadrants",0)<3 or s.get("radius_p90_m",0)<.25: continue
        h=float(s["absolute_z_median_m"])-anchor
        if not 0<h<=height*1.15: continue
        major,minor=s["principal_spread_m"]
        ratio=float(np.clip(minor/max(major,.01),.25,1))
        sections.append({"height_m":h,"center_xy":(apex+np.asarray(s["center_offset_m"])).tolist(),
                         "radius_major_m":float(s["radius_p90_m"]),
                         "radius_minor_m":float(s["radius_p90_m"]*ratio),
                         "azimuth_deg":float(s["major_axis_azimuth_deg"]),
                         "returns":int(s["returns"])})
    sections.sort(key=lambda s:s["height_m"])
    detailed=profile.get("status")=="profiled" and len(sections)>=3 and all(b["height_m"]-a["height_m"]>=.05 for a,b in zip(sections,sections[1:]))
    if not detailed:
        evidence=profile.get("horizontal_crown_support")
        if not allow_sparse or not evidence:
            return {**result,"reason":"insufficient-monotonic-crown-sections"}
        # Airborne LiDAR often sees only canopy top. A sparse fit may
        # size an existing asset, but its vertical profile is illustrative.
        # Use broad generic shape; do not infer a species or lower branches.
        center=np.asarray(evidence["center_xy"],float)
        radius=evidence["radius_major_m"]
        if np.linalg.norm(center-apex)>max(2.,radius) or radius>15:
            return {**result,"reason":"ambiguous-horizontal-crown"}
        base=max(.3,height*.35)
        sections=[{"height_m":float(base+(height-base)*t),
                   "center_xy":center.tolist(),
                   "radius_major_m":float(radius*scale),
                   "radius_minor_m":float(evidence["radius_minor_m"]*scale),
                   "azimuth_deg":evidence["azimuth_deg"],"returns":0}
                  for t,scale in ((0.,.45),(.55,1.),(1.,.22))]
    # A stem hypothesis is NOT a measured diameter; use an explicitly
    # illustrative allometric proxy, with the trunk scaled independently.
    stem=profile.get("stem_candidate")
    root=np.asarray(stem["xy"] if stem else apex,float)
    if root.shape!=(2,) or not np.isfinite(root).all(): return {**result,"reason":"invalid-root"}
    radius=max(s["radius_major_m"] for s in sections)
    first,last=sections[0],sections[-1]
    if radius<.25 or last["height_m"]-first["height_m"]<.5:
        return {**result,"reason":"insufficient-crown-extent"}
    crown_base=max(.3,first["height_m"])
    crown_top=max(last["height_m"],height)
    taper=profile.get("upper_to_middle_radius_ratio")
    aspect=height/(2*radius)
    # Shape groups only. No species label or calibrated classifier.
    group="unknown"
    if not detailed: group="unknown"
    elif taper is not None and aspect>=1.8 and taper<=.65: group="narrow-tapered"
    elif crown_base/height>=.4 and aspect>=1.2: group="raised-crown"
    elif aspect<=1.8: group="broad-crown"
    # Root elevation at a displaced stem is unresolved unless a caller
    # samples it; retain anchor XY explicitly instead of implying survey.
    fit={**result,"status":"fit-candidate","shape_group":group,
            "root_xy":root.tolist(),"anchor_xy":apex.tolist(),"anchor_ground_z_m":float(anchor),
            "ground_authority":"inferred" if profile.get("anchor_ground_inferred") else "candidate-ground",
            "root_authority":"lower-column-hypothesis" if stem else "apex-projection-hypothesis",
            "height_m":height,"canopy_return_authority":"geometric-hypothesis" if profile.get("inferred_canopy_returns",0)>0 else "source-classified",
            "classified_vegetation_returns":profile.get("classified_vegetation_returns",profile.get("raw_vegetation_returns",0)),
            "inferred_canopy_returns":profile.get("inferred_canopy_returns",0),"fit_mode":"measured-slices" if detailed else "sparse-envelope-proxy",
            "section_authority":"observed-return-sections" if detailed else "illustrative-profile-from-horizontal-upper-return-extent",
            "horizontal_crown_support":profile.get("horizontal_crown_support"),"crown_base_m":crown_base,"crown_top_m":crown_top,
            "crown_diameter_major_m":2*radius,"sections":sections,
            "trunk_radius_m":float(np.clip(.009*height+.018*radius,.035,.65)),
            "trunk_radius_authority":"illustrative-allometric-proxy-not-dbh",
            "crown_extent_m2":float(crown["area_m2"]),
            "authority":"measured-return-descriptors-illustrative-asset-fit"}
    reason=tree_geometry_reason(fit,require_root=False)
    if reason:fit.update(status="unresolved",reason=reason)
    return fit

def deform_tree(vertices,part,fit):
    """Deform a normalized template: trunk radius 1, height 0..1;
    crown unit circle at each normalized height 0..1. Parts 0 trunk,
    1 crown. Template mesh topology/UVs remain the caller's property.
    Output ENU metres. Interpolate shape, not invented observations.
    """
    v=np.asarray(vertices,float);part=np.asarray(part)
    if v.ndim!=2 or v.shape[1]!=3 or part.shape!=(len(v),) or not np.isfinite(v).all() or not np.isin(part,[0,1]).all():
        raise ValueError("invalid tree template")
    if np.any((v[:,2]<0)|(v[:,2]>1)) or fit.get("status")!="fit-candidate":
        raise ValueError("invalid normalized heights or fit")
    if not np.isfinite(fit.get("root_ground_z_m",np.nan)):
        raise ValueError("root elevation must be sampled separately")
    if np.any(np.linalg.norm(v[:,:2],axis=1)>1.000001): raise ValueError("template outside unit radius")
    root=np.asarray(fit["root_xy"],float);z0=fit["root_ground_z_m"]
    out=np.empty_like(v);trunk=part==0
    s=fit["sections"];hs=np.array([q["height_m"] for q in s])
    centers=np.array([q["center_xy"] for q in s])
    # Stem centreline bends toward the lowest supported crown centre.
    t=v[trunk,2];center=root+(centers[0]-root)*t[:,None]
    out[trunk,:2]=center+v[trunk,:2]*fit["trunk_radius_m"]*(1-.55*t[:,None])
    join_z=fit["anchor_ground_z_m"]+fit["crown_base_m"]
    if join_z<=z0: raise ValueError("crown below root")
    out[trunk,2]=z0+t*(join_z-z0)
    t=v[~trunk,2]
    h=fit["crown_base_m"]+t*(fit["crown_top_m"]-fit["crown_base_m"])
    # Slice heights were relative to apex ground, not root ground.
    # Preserve their absolute vertical reference on sloping land.
    cx=np.interp(h,hs,centers[:,0]);cy=np.interp(h,hs,centers[:,1])
    rx=np.interp(h,hs,[q["radius_major_m"] for q in s]);ry=np.interp(h,hs,[q["radius_minor_m"] for q in s])
    # Interpolate unoriented major axes via doubled angle to avoid flips.
    angle=np.deg2rad([q["azimuth_deg"] for q in s])
    # Keep azimuth branch continuous for asymmetric template geometry.
    # Unwrap the ordered slice axes, not arbitrary vertex order.
    axis=np.unwrap(2*angle)/2
    theta=np.interp(h,hs,axis)
    a=v[~trunk,0]*rx;b=v[~trunk,1]*ry
    out[~trunk,0]=cx+a*np.sin(theta)-b*np.cos(theta)
    out[~trunk,1]=cy+a*np.cos(theta)+b*np.sin(theta)
    out[~trunk,2]=fit["anchor_ground_z_m"]+h
    return out


def fit_tree_assets(profiles,crowns,ground_at,*,ground_is_inferred=None,allow_sparse=False):
    """Stable per-crown fit records. No asset library or species assumption."""
    by_id={c["crown_id"]:c for c in crowns}
    result=[]
    for p in sorted(profiles,key=lambda p:p["crown_id"]):
        if p["crown_id"] not in by_id: raise ValueError("profile without crown")
        fit=tree_fit(p,by_id[p["crown_id"]],allow_sparse=allow_sparse)
        if fit["status"]=="fit-candidate":
            z=ground_at(*fit["root_xy"])
            if z is None or not np.isfinite(z) or z>=fit["anchor_ground_z_m"]+fit["crown_base_m"]:
                fit.update(status="unresolved",reason="missing-or-inconsistent-root-ground")
            else:
                fit["root_ground_z_m"]=float(z)
                fit["root_ground_inferred"]=bool(ground_is_inferred(*fit["root_xy"])) if ground_is_inferred else None
        if fit["status"]=="fit-candidate":
            reason=tree_geometry_reason(fit)
            if reason:fit.update(status="unresolved",reason=reason)
        result.append(fit)
    return result
