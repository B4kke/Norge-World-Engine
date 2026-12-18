"""Experimental geometric canopy hypotheses for unclassified LAS returns.

Never modify LAS classes. Elevated objects are not automatically vegetation.
Require nonplanar, spatially distributed local return support outside known
building footprints. No calibrated semantic accuracy or species inference.
"""
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import shape
from shapely.ops import unary_union
from shapely import intersects_xy

def infer_canopy_returns(grid,xyz,classification,ground,footprints,*,radius_m=2.,building_buffer_m=.75):
    p=np.asarray(xyz,dtype=float);cls=np.asarray(classification);g=np.asarray(ground,dtype=float)
    if p.ndim!=2 or p.shape[1]!=3 or cls.shape!=(len(p),) or g.shape!=grid.shape:
        raise ValueError("invalid canopy inputs")
    if not np.isfinite([radius_m,building_buffer_m]).all() or radius_m<=0 or building_buffer_m<0:
        raise ValueError("invalid canopy settings")
    if len(p)>8_000_000: raise ValueError("canopy point budget exceeded")
    result=np.zeros(len(p),bool)
    ids=np.flatnonzero(np.isin(cls,[0,1])&np.isfinite(p).all(axis=1))
    q=p[ids]
    c=np.floor((q[:,0]-grid.west)/grid.cell).astype(int);r=np.floor((grid.north-q[:,1])/grid.cell).astype(int)
    ok=(c>=0)&(c<grid.width)&(r>=0)&(r<grid.height)
    ids,r,c=ids[ok],r[ok],c[ok]
    h=p[ids,2]-g[r,c]
    ok=np.isfinite(h)&(h>=2.)&(h<=60.)
    ids=ids[ok]; h=h[ok]
    report={"unclassified_in_tile":int(len(r)),"elevated_with_ground":len(ids),
            "excluded_building":0,"supported_returns":0,"evaluated_neighborhoods":0,
            "authority":"geometric-hypothesis-not-las-classification"}
    polygons=[]
    for feature in footprints.get("features",[]):
        poly=shape(feature["geometry"])
        if poly.geom_type in ("Polygon","MultiPolygon") and poly.is_valid and not poly.is_empty:
            polygons.append(poly)
    if polygons and len(ids):
        excluded=intersects_xy(unary_union(polygons).buffer(building_buffer_m),p[ids,0],p[ids,1])
        report["excluded_building"]=int(excluded.sum());ids,h=ids[~excluded],h[~excluded]
    if len(ids)<8:return result,report
    # Evaluate one neighbourhood per occupied metre cell to bound work.
    xy=p[ids,:2]-[grid.west,grid.north]
    tree=cKDTree(xy)
    cells=np.floor(xy).astype(np.int64)
    unique,inv=np.unique(cells,axis=0,return_inverse=True)
    if len(unique)>250_000: raise ValueError("canopy neighbourhood budget exceeded; partition tile")
    accepted=np.zeros(len(unique),bool)
    report["evaluated_neighborhoods"]=len(unique)
    for i,cell in enumerate(unique):
        center=cell+.5
        near=tree.query_ball_point(center,radius_m,return_sorted=True)
        if len(near)<8:continue
        # Deterministic bounded sample for very dense areas, not source thinning.
        if len(near)>256:near=np.asarray(near)[np.linspace(0,len(near)-1,256,dtype=int)]
        a=xy[near];z=p[ids[near],2];hh=h[near]
        delta=a-a.mean(axis=0);cov=delta.T@delta/len(a)
        eig=np.linalg.eigvalsh(cov)
        if eig[0]<.10 or eig[0]/max(eig[1],1e-9)<.12:continue
        if np.quantile(hh,.9)<2.5:continue
        # Fit a plane in local coordinates. Flat/sloped roofs and wires
        # should not be accepted simply because they are above ground.
        design=np.column_stack((np.ones(len(a)),delta))
        coef=np.linalg.lstsq(design,z-z.mean(),rcond=None)[0]
        residual=z-z.mean()-design@coef
        relief=float(np.quantile(residual,.9)-np.quantile(residual,.1))
        if relief<.45 or np.quantile(np.abs(residual),.75)<.15:continue
        accepted[i]=True
    result[ids[accepted[inv]]]=True
    report["supported_returns"]=int(result.sum())
    return result,report
