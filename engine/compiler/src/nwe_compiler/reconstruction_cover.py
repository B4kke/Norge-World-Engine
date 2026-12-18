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


def ground_presentation_masks(grid,footprints,crowns,relative_height,source_codes,*,rgb=None,rgb_valid=None,fade_m=.6):
    """Renderer-neutral replacement weights, not a reconstructed photograph.

    Keep measured imagery untouched. Mask known occluders, elevated surfaces
    and possible adjacent shadows for a PBR presentation overlay.
    """
    from scipy import ndimage as ndi
    h=np.asarray(relative_height,dtype=float);codes=np.asarray(source_codes)
    if h.shape!=grid.shape or codes.shape!=grid.shape or not np.isfinite(fade_m) or fade_m<=0:
        raise ValueError("invalid ground presentation input")
    transform=from_origin(grid.west,grid.north,grid.cell,grid.cell)
    def mask(records):
        geoms=[]
        for record in records:
            g=shape(record["geometry"])
            if g.geom_type in ("Polygon","MultiPolygon") and g.is_valid and not g.is_empty:
                geoms.append((g,1))
        return rasterize(geoms,out_shape=grid.shape,transform=transform,fill=0,dtype="uint8").astype(bool) if geoms else np.zeros(grid.shape,bool)
    buildings=mask(footprints["features"]);canopy=mask(crowns)
    high=np.isfinite(h)&(h>=2.)&(h<=100.)
    flags=buildings.astype(np.uint8)|canopy.astype(np.uint8)*2|high.astype(np.uint8)*4
    occluded=flags!=0
    if rgb is not None:
        a=np.asarray(rgb,dtype=float);valid=np.asarray(rgb_valid,dtype=bool)
        if a.shape!=(3,*grid.shape) or valid.shape!=grid.shape:raise ValueError("invalid RGB")
        lum=np.einsum("i,ijk->jk",[.2126,.7152,.0722],a)
        # Only compare local pixels of the same known cover class. Water,
        # building and conflicting/unknown labels never become shadow guesses.
        sigma=max(1.,1./grid.cell)
        adjacent=ndi.distance_transform_edt(~occluded)*grid.cell<=3 if occluded.any() else np.zeros(grid.shape,bool)
        for code in (1,2,3,4,5,7,8,10):
            clean=valid&~occluded&(codes==code)
            if not clean.any():continue
            weight=ndi.gaussian_filter(clean.astype(float),sigma)
            mean=np.divide(ndi.gaussian_filter(np.where(clean,lum,0.),sigma),weight,out=np.zeros_like(lum),where=weight>.1)
            dark=clean&adjacent&(weight>.3)&(mean>45)&(lum<.55*mean)&(mean-lum>25)
            flags[dark]|=8
    replacement=flags!=0
    blend=np.zeros(grid.shape,np.float32)
    if replacement.any():
        distance=ndi.distance_transform_edt(~replacement)*grid.cell
        blend=np.clip(1-distance/fade_m,0,1).astype(np.float32)
    # Preserve unknown/conflict roles. No colour-only material classification.
    roles=np.where((codes>0)&(codes<=10),codes,0).astype(np.uint8)
    report={"authority":"presentation-mask-not-recovered-ground-albedo",
            "flag_codes":{"1":"building footprint","2":"canopy candidate","4":"elevated surface","8":"possible adjacent shadow"},
            "flag_counts":{str(i):int(((flags&i)!=0).sum()) for i in (1,2,4,8)},
            "material_role_codes":COVER_CODES,"unknown_or_conflict_cells":int((roles==0).sum()),
            "fade_m":fade_m,"rgb_available":rgb is not None}
    return {"ground_pbr_mask_flags":flags,"ground_pbr_replace_weight":blend,"ground_material_role":roles},report
