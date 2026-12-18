"""Conservative canopy components from classified LiDAR, not generic DOM blobs."""
from __future__ import annotations
import numpy as np
from rasterio.features import shapes, geometry_mask
from rasterio.transform import from_origin
from rasterio.windows import from_bounds
from shapely.geometry import shape

def canopy_candidates(grid, vegetation, ground, *, min_height=2.0, min_area=2.0):
    v=np.asarray(vegetation,dtype=float); g=np.asarray(ground,dtype=float)
    if v.shape!=grid.shape or g.shape!=grid.shape:
        raise ValueError("unaligned vegetation grid")
    h=v-g
    mask=np.isfinite(h)&(h>=min_height)&(h<=60)
    transform=from_origin(grid.west,grid.north,grid.cell,grid.cell)
    results=[]
    for geom,value in shapes(mask.astype(np.uint8),mask=mask,connectivity=8,transform=transform):
        poly=shape(geom)
        if not poly.is_valid or poly.area<min_area: continue
        w=from_bounds(*poly.bounds,transform=transform)
        c0=max(0,int(np.floor(w.col_off)));r0=max(0,int(np.floor(w.row_off)))
        c1=min(grid.width,int(np.ceil(w.col_off+w.width)));r1=min(grid.height,int(np.ceil(w.row_off+w.height)))
        if c1<=c0 or r1<=r0: continue
        local=geometry_mask([geom],out_shape=(r1-r0,c1-c0),transform=transform*transform.translation(c0,r0),invert=True)
        a=h[r0:r1,c0:c1]; valid=local&np.isfinite(a)&(a>=min_height)
        if not valid.any(): continue
        values=a[valid]
        # Report measured canopy extent and robust height, never infer
        # a tree count or species from a connected cluster.
        peak=np.unravel_index(np.argmax(np.where(valid,a,-np.inf)),a.shape)
        x=grid.west+(c0+peak[1]+.5)*grid.cell
        y=grid.north-(r0+peak[0]+.5)*grid.cell
        results.append({"peak_xy":[float(x),float(y)],"height_p95_m":float(np.quantile(values,.95)),
                        "area_m2":float(poly.area),"equivalent_diameter_m":float(2*np.sqrt(poly.area/np.pi)),
                        "cells":int(valid.sum()),"geometry":geom,"authority":"classified-lidar-canopy-component-not-individual-tree"})
    return sorted(results,key=lambda x:tuple(x["peak_xy"]))


def individual_crowns(grid, vegetation, ground, *, min_height=2.5,
                      min_peak_separation_m=2., prominence_m=1.2, return_labels=False):
    """Marker-controlled watershed on a measured canopy-height mask.
    No hole filling or inferred species; isolated crowns remain hypotheses.
    """
    from scipy import ndimage as ndi
    from skimage.morphology import h_maxima
    from skimage.segmentation import watershed
    from shapely.geometry import mapping
    from shapely.ops import unary_union
    v,g=np.asarray(vegetation),np.asarray(ground)
    if v.shape!=grid.shape or g.shape!=grid.shape:
        raise ValueError("unaligned canopy grid")
    if min_peak_separation_m<=0 or prominence_m<=0:
        raise ValueError("invalid crown parameters")
    h=v-g
    mask=np.isfinite(h)&(h>=min_height)&(h<=60)
    if not mask.any(): return ([],np.zeros(grid.shape,np.int32)) if return_labels else []
    filled=np.where(mask,h,0.)
    sigma=max(.5,.45/grid.cell)
    weight=ndi.gaussian_filter(mask.astype(float),sigma)
    smooth=np.divide(ndi.gaussian_filter(filled,sigma),weight,out=np.zeros_like(filled),where=weight>1e-8)
    smooth[~mask]=0
    maxima=h_maxima(smooth,prominence_m)&mask
    labels,n=ndi.label(maxima,structure=np.ones((3,3),int))
    seeds=[]
    for i,sl in enumerate(ndi.find_objects(labels),1):
        if sl is None: continue
        local=labels[sl]==i
        rr,cc=np.unravel_index(np.argmax(np.where(local,smooth[sl],-np.inf)),local.shape)
        seeds.append((float(smooth[rr+sl[0].start,cc+sl[1].start]),rr+sl[0].start,cc+sl[1].start))
    # Deterministic non-maximum suppression in a spatial hash.
    distance=min_peak_separation_m/grid.cell
    accepted=[]; bins={}
    for height,r,c in sorted(seeds,key=lambda p:(-p[0],p[1],p[2])):
        key=(int(r/distance),int(c/distance))
        if any((r-a)**2+(c-b)**2<distance**2 for i in range(key[0]-1,key[0]+2)
               for j in range(key[1]-1,key[1]+2) for a,b in bins.get((i,j),())): continue
        bins.setdefault(key,[]).append((r,c));accepted.append((r,c))
    markers=np.zeros(grid.shape,np.int32)
    for i,(r,c) in enumerate(accepted,1): markers[r,c]=i
    if not accepted: return ([],np.zeros(grid.shape,np.int32)) if return_labels else []
    regions=watershed(-smooth,markers,mask=mask,connectivity=1)
    transform=from_origin(grid.west,grid.north,grid.cell,grid.cell)
    polygons={}
    for geom,value in shapes(regions,mask=regions>0,transform=transform):
        polygons.setdefault(int(value),[]).append(shape(geom))
    results=[]
    for i,sl in enumerate(ndi.find_objects(regions),1):
        if sl is None: continue
        local=regions[sl]==i; count=int(local.sum())
        area=count*grid.cell**2
        if area<2: continue
        vals=h[sl][local]
        r,c=accepted[i-1]
        poly=unary_union(polygons.get(i,[]))
        if poly.is_empty or not poly.is_valid: continue
        results.append({"crown_id":i,"apex_xy":[grid.west+(c+.5)*grid.cell,grid.north-(r+.5)*grid.cell],
                        "height_p95_m":float(np.quantile(vals,.95)),"peak_height_m":float(vals.max()),
                        "area_m2":area,"equivalent_diameter_m":float(2*np.sqrt(area/np.pi)),
                        "geometry":mapping(poly),"authority":"inferred-crown-not-surveyed-stem-or-species",
                        "touches_tile_edge":bool(sl[0].start==0 or sl[1].start==0 or sl[0].stop==grid.height or sl[1].stop==grid.width)})
    if return_labels:
        kept=np.zeros(len(accepted)+1,dtype=bool)
        kept[[r["crown_id"] for r in results]]=True
        return results,np.where(kept[regions],regions,0).astype(np.int32)
    return results
