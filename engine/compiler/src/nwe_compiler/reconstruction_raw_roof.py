"""Index raw metric samples for independent roof fits at native support scales."""
from __future__ import annotations
import numpy as np
from scipy.spatial import cKDTree
from shapely import contains_xy

class RoofPointIndex:
    def __init__(self, xyz, *, max_points=8_000_000):
        a=np.asarray(xyz,dtype=float)
        if a.ndim!=2 or a.shape[1]!=3 or len(a)>max_points: raise ValueError("invalid roof samples/budget")
        self.xyz=a[np.isfinite(a).all(axis=1)]
        self.tree=cKDTree(self.xyz[:,:2])
    def query(self,footprint,grid,ground):
        x0,y0,x1,y1=footprint.bounds
        center=np.array([(x0+x1)/2,(y0+y1)/2])
        indices=self.tree.query_ball_point(center,np.hypot(x1-x0,y1-y0)/2,return_sorted=True)
        p=self.xyz[indices]
        p=p[contains_xy(footprint,p[:,0],p[:,1])]
        c=np.floor((p[:,0]-grid.west)/grid.cell).astype(int)
        r=np.floor((grid.north-p[:,1])/grid.cell).astype(int)
        ok=(r>=0)&(r<grid.height)&(c>=0)&(c<grid.width)
        p,r,c=p[ok],r[ok],c[ok]
        h=p[:,2]-ground[r,c]
        return p[np.isfinite(h)&(h>1.8)&(h<100)]
