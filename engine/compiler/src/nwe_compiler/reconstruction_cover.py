"""Source-preserving ground cover and vegetation appearance evidence.

A source polygon can assert its declared surface label; RGB alone cannot
distinguish asphalt/gravel/soil reliably. Never silently resolve overlaps.
"""
from __future__ import annotations
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import shape

COVER_CODES={"asphalt":1,"gravel":2,"grass":3,"soil":4,"rock":5,
             "water":6,"forest":7,"paved":8,"building":9,"wetland":10}

def source_cover(grid, collection):
    if collection.get("type")!="FeatureCollection": raise ValueError("cover must be a FeatureCollection")
    transform=from_origin(grid.west,grid.north,grid.cell,grid.cell)
    groups={};seen=set();ignored=[]
    for feature in collection["features"]:
        ident=str(feature.get("id") or feature.get("properties",{}).get("source_id") or "")
        if not ident or ident in seen: raise ValueError("unique cover feature id required")
        seen.add(ident)
        label=feature.get("properties",{}).get("surface")
        if label not in COVER_CODES:
            ignored.append(ident);continue
        geom=shape(feature["geometry"])
        if geom.geom_type not in ("Polygon","MultiPolygon") or not geom.is_valid or geom.is_empty:
            raise ValueError("invalid cover polygon: "+ident)
        groups.setdefault(label,[]).append(geom)
    cover=np.zeros(grid.shape,dtype=np.int16)
    count=np.zeros(grid.shape,dtype=np.uint8)
    # Identical overlapping labels do not create a semantic conflict.
    for label,code in COVER_CODES.items():
        if label not in groups: continue
        mask=rasterize(((g,1) for g in groups[label]),out_shape=grid.shape,transform=transform,
                       fill=0,dtype="uint8",all_touched=False).astype(bool)
        cover[mask&(count==0)]=code
        count+=mask
    cover[count>1]=-1
    return cover,count,{"labels":COVER_CODES,"unknown":0,"conflict":-1,
                       "ignored_feature_ids":sorted(ignored),"features":len(seen)}

def surface_evidence(relative_height, source_codes, *, rgb=None, rgb_valid=None,
                     vegetation_height=None):
    """Independent evidence bits, not a material prediction or probability."""
    h=np.asarray(relative_height,dtype=float); codes=np.asarray(source_codes)
    if h.shape!=codes.shape: raise ValueError("unaligned cover evidence")
    valid=np.isfinite(h)
    result=np.zeros(h.shape,dtype=np.uint8)
    # 1 low surface, 2 tall surface, 4 green appearance, 8 classified
    # elevated vegetation, 16 source geometry/height contradiction.
    result[valid&(h<=.35)]|=1
    result[valid&(h>=2.)]|=2
    if rgb is not None:
        rgb=np.asarray(rgb,dtype=float)
        if rgb.shape!=(3,*h.shape): raise ValueError("unaligned RGB")
        mask=np.asarray(rgb_valid,dtype=bool)
        if mask.shape!=h.shape: raise ValueError("unaligned RGB validity")
        r,g,b=rgb
        green=mask&(g>=40)&(g-r>=12)&(g-b>=12)&(2*g-r-b>=35)
        result[green]|=4
    if vegetation_height is not None:
        veg=np.asarray(vegetation_height,dtype=float)
        if veg.shape!=h.shape: raise ValueError("unaligned classified vegetation")
        result[np.isfinite(veg)&(veg>=2)]|=8
    # Contradictions are diagnostic; a mapped road may legitimately have
    # canopy above it or an overpass. Do not rewrite its source class.
    low_labels=np.isin(codes,[1,2,3,4,5,6,8])
    result[low_labels&valid&(h>=2.)]|=16
    return result
