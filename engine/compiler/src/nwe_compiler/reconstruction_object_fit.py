"""Source-aware object and building fidelity policies, offline experiment.

Do not substitute a generic shell for a reviewed landmark asset.
Do not generate road furniture solely from height or colour.
"""
from __future__ import annotations
import math
import numpy as np
from shapely.geometry import shape

OBJECT_TYPES={"traffic_sign","light_pole","bench","bus_shelter","bollard","waste_bin","utility_cabinet"}
ORIENTED={"traffic_sign","bench","bus_shelter","utility_cabinet"}

def object_candidates(collection,grid,ground_at,*,blocked=None):
    if collection.get("type")!="FeatureCollection": raise ValueError("object FeatureCollection required")
    result=[];seen=set()
    for f in collection["features"]:
        props=f.get("properties",{})
        ident=str(f.get("id") or props.get("source_id") or "")
        if not ident or ident in seen: raise ValueError("unique object ID required")
        seen.add(ident)
        kind=props.get("object_type")
        rec={"source_id":ident,"object_type":kind,"status":"unresolved"}
        geom=shape(f["geometry"])
        if kind not in OBJECT_TYPES or geom.geom_type!="Point" or geom.is_empty:
            result.append({**rec,"reason":"unsupported-object-type-or-geometry"});continue
        x,y=geom.x,geom.y
        rec["xy"]=[x,y]
        if not (grid.west<=x<grid.west+grid.width*grid.cell and grid.north-grid.height*grid.cell<y<=grid.north):
            result.append({**rec,"reason":"outside-tile"});continue
        dims={}
        for key in ("height_m","width_m","depth_m"):
            value=props.get(key)
            if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and 0<value<=60:
                dims[key]=float(value)
        yaw=props.get("azimuth_deg")
        yaw=float(yaw)%360 if isinstance(yaw,(int,float)) and not isinstance(yaw,bool) and math.isfinite(yaw) else None
        rec.update(dimensions_m=dims,azimuth_deg=yaw,
                   dimensions_authority="source-declared-not-independent-survey",
                   location_authority="source-point-not-verified-placement")
        if len(dims)!=3 or (kind in ORIENTED and yaw is None):
            result.append({**rec,"reason":"missing-dimensions-or-orientation"});continue
        z=ground_at(x,y)
        if z is None or not np.isfinite(z):
            result.append({**rec,"reason":"missing-ground"});continue
        rec["position_enu_m"]=[x,y,float(z)]
        # No road furniture may be moved to make an invented fit.
        # The caller must supply actual clearance evidence to admit it.
        if blocked is None:
            result.append({**rec,"status":"needs-clearance","reason":"clearance-not-evaluated"});continue
        clearance=blocked(x,y,math.hypot(dims["width_m"],dims["depth_m"])/2)
        if clearance is None:
            result.append({**rec,"status":"needs-clearance","reason":"outside-clearance-coverage"});continue
        if clearance:
            result.append({**rec,"reason":"source-position-conflicts-with-clearance"});continue
        result.append({**rec,"status":"fit-candidate","authority":"source-dimensions-and-position-with-candidate-clearance"})
    return sorted(result,key=lambda r:r["source_id"])

def building_fidelity(building,*,landmark=False):
    """Conservative routing. Even a strong shell is not a textured building."""
    rec={"source_id":building["source_id"],"landmark":bool(landmark),
         "status":"needs-reconstruction","render_policy":"diagnostic-only"}
    if landmark:
        return {**rec,"status":"needs-specific-asset","reason":"landmark-requires-validated-model"}
    shell=building.get("shell",{})
    if building.get("status")!="inferred" or shell.get("status")!="candidate":
        return {**rec,"reason":"unresolved-roof-or-shell"}
    facade=building.get("facade_support",[])
    total=sum(float(s.get("expected_area_m2",0)) for s in facade)
    supported=sum(float(s.get("supported_area_m2",0)) for s in facade)
    coverage=supported/total if total>0 else None
    missing=sum(s.get("status")!="observed-wall-support" for s in facade)
    rec.update(roof_rmse_m=building.get("model",{}).get("holdout_rmse_m"),
               facade_area_coverage=coverage,unresolved_facade_edges=missing)
    if coverage is None or coverage<.8 or missing:
        return {**rec,"status":"needs-facade-evidence","reason":"incomplete-vertical-support"}
    return {**rec,"status":"geometry-candidate","reason":"shell-and-facade-evidence-present",
            "render_policy":"diagnostic-only-until-material-and-opening-validation"}

def deform_object(vertices,record):
    """Normalized unit-box template, x/y centered, z 0..1. Preserve topology."""
    v=np.asarray(vertices,dtype=float)
    if v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all() or np.any(np.abs(v[:,:2])>.500001) or np.any((v[:,2]<0)|(v[:,2]>1)):
        raise ValueError("invalid normalized object template")
    if record.get("status")!="fit-candidate": raise ValueError("object has not passed placement checks")
    d=record["dimensions_m"];yaw=math.radians(record["azimuth_deg"] or 0.)
    # Template forward +Y points north at zero azimuth (clockwise).
    a=v[:,0]*d["width_m"];b=v[:,1]*d["depth_m"]
    x=a*math.cos(yaw)+b*math.sin(yaw);y=-a*math.sin(yaw)+b*math.cos(yaw)
    return np.column_stack((x,y,v[:,2]*d["height_m"]))+np.asarray(record["position_enu_m"])


def clearance_checker(collection):
    """Explicit surveyed/mapped coverage and exclusion polygons.

    Unknown outside coverage is not clear. Exclusions may describe road
    pavement, buildings or other forbidden space; their authority is external.
    """
    from shapely.geometry import Point
    from shapely.ops import unary_union
    if collection.get("type")!="FeatureCollection": raise ValueError("invalid clearance collection")
    coverage=[];exclusion=[]
    for f in collection["features"]:
        g=shape(f["geometry"]);role=f.get("properties",{}).get("role")
        if not g.is_valid or g.is_empty or g.geom_type not in ("Polygon","MultiPolygon") or role not in ("coverage","exclusion"):
            raise ValueError("invalid clearance feature")
        (coverage if role=="coverage" else exclusion).append(g)
    domain=unary_union(coverage);blocked=unary_union(exclusion)
    def check(x,y,r):
        # Circumscribed polygon, rather than an inscribed approximation of
        # the circle; conservatively includes the object's bounding disk.
        disk=Point(x,y).buffer(r/math.cos(math.pi/64),quad_segs=16)
        if not domain.covers(disk): return None
        return bool(blocked.intersects(disk))
    return check
