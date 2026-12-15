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
