"""Experimental multisource reconstruction, never a promotion authority.

Inputs are aligned projected-metre grids; NaN means absent, not zero.
Surface classes and source agreement remain separate from geometry.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Grid:
    west: float
    north: float
    cell: float
    width: int
    height: int

    def __post_init__(self):
        if not np.isfinite([self.west, self.north, self.cell]).all() or self.cell <= 0:
            raise ValueError("invalid grid")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("invalid shape")

    @property
    def shape(self):
        return self.height, self.width

    def xy(self):
        row, col = np.indices(self.shape)
        return self.west + (col + .5)*self.cell, self.north - (row + .5)*self.cell

def grid_points(grid, xyz, *, quantile=.5, min_count=1):
    """Robust cell estimates; no interpolation or invented coverage."""
    xyz = np.asarray(xyz, dtype=np.float64)
    if xyz.ndim != 2 or xyz.shape[1] != 3:
        raise ValueError("expected Nx3 XYZ")
    if not 0 <= quantile <= 1 or min_count < 1:
        raise ValueError("invalid quantile/count")
    xyz = xyz[np.isfinite(xyz).all(axis=1)]
    col = np.floor((xyz[:,0]-grid.west)/grid.cell).astype(np.int64)
    row = np.floor((grid.north-xyz[:,1])/grid.cell).astype(np.int64)
    keep = (col>=0)&(col<grid.width)&(row>=0)&(row<grid.height)
    ids = row[keep]*grid.width+col[keep]
    z = xyz[keep,2]
    order = np.lexsort((z,ids))
    ids,z = ids[order],z[order]
    out = np.full(grid.width*grid.height,np.nan)
    counts = np.zeros(out.shape,dtype=np.int64)
    if len(ids):
        unique, starts, n = np.unique(ids,return_index=True,return_counts=True)
        counts[unique] = n
        # Interpolated order statistic, vectorized for millions of cells.
        index = (n-1)*quantile
        low = np.floor(index).astype(int)
        frac = index-low
        value = z[starts+low]*(1-frac)+z[starts+np.minimum(low+1,n-1)]*frac
        out[unique[n>=min_count]] = value[n>=min_count]
    return out.reshape(grid.shape), counts.reshape(grid.shape)

def fuse_candidates(grid, sources, *, tolerance_m, priority):
    """Explicit diagnostic selection: conflicting cells remain unresolved.

    Selection is not an authoritative seam rule. Source code is 1-based in
    priority order, 0 missing, -1 conflict. No blending differing elevations.
    """
    if not np.isfinite(tolerance_m) or tolerance_m < 0:
        raise ValueError("invalid tolerance")
    if len(priority)!=len(set(priority)) or set(priority)!=set(sources):
        raise ValueError("priority must enumerate every source exactly once")
    result=np.full(grid.shape,np.nan)
    low=np.full(grid.shape,np.inf); high=np.full(grid.shape,-np.inf)
    selected=np.zeros(grid.shape,dtype=np.int16)
    count=np.zeros(grid.shape,dtype=np.uint16)
    for i,name in enumerate(priority,1):
        a=np.asarray(sources[name],dtype=np.float64)
        if a.shape!=grid.shape:
            raise ValueError(f"unaligned source: {name}")
        valid=np.isfinite(a)
        low=np.where(valid,np.minimum(low,a),low)
        high=np.where(valid,np.maximum(high,a),high)
        take=valid & (count==0)
        result[take]=a[take]; selected[take]=i
        count+=valid
    spread=np.full(grid.shape,np.nan)
    np.subtract(high,low,out=spread,where=count>0)
    conflict=(count>1)&(spread>tolerance_m)
    result[conflict]=np.nan; selected[conflict]=-1
    return {"height":result,"source":selected,"count":count,"spread":spread,
            "conflict":conflict,"priority":list(priority)}

def relative_height(ground,surface, *, negative_tolerance_m=.15):
    """Compute DOM-DTM only where both sources are valid; flag contradictions."""
    ground,surface=np.asarray(ground),np.asarray(surface)
    if ground.shape!=surface.shape:
        raise ValueError("unaligned ground and surface")
    delta=surface-ground
    conflict=np.isfinite(delta)&(delta < -negative_tolerance_m)
    valid=np.isfinite(delta)&~conflict
    return np.where(valid,np.maximum(0,delta),np.nan),conflict

def lidar_layers(grid, xyz, classification, *, min_count=2):
    """LAS class-aware gridding (2 ground, 3/4/5 vegetation, 6 building).
    Unknown classes are retained in generic surface evidence, not relabelled.
    Exclude noise (7,18), withheld points must be removed by caller.
    """
    xyz=np.asarray(xyz,dtype=np.float64); cls=np.asarray(classification)
    if xyz.ndim!=2 or xyz.shape[1]!=3 or cls.shape!=(len(xyz),):
        raise ValueError("invalid classified point cloud")
    out={}
    for name,mask,q in (
        ("ground",cls==2,.5),("roof",cls==6,.5),
        ("vegetation",np.isin(cls,[3,4,5]),.9),
        ("surface",~np.isin(cls,[7,18]),.9)):
        out[name],out[name+"_count"]=grid_points(grid,xyz[mask],quantile=q,min_count=min_count)
    return out
