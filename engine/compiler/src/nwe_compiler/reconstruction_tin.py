"""Native classified ground TIN with explicit unsupported regions.

Delaunay in local metric XY, exact original XYZ at accepted vertices.
No raster quantization, extrapolation, synthetic Steiner points or claim
of constrained breakline triangulation. Source observations remain immutable.
"""
from __future__ import annotations
import numpy as np
from scipy.spatial import Delaunay, cKDTree, QhullError

class GroundTIN:
    def __init__(self,xyz,classification,*,max_edge_m=3.,spacing_factor=3.,
                 max_radius_m=2.,duplicate_tolerance_m=.15,max_points=500_000):
        p=np.asarray(xyz,dtype=np.float64);cls=np.asarray(classification)
        if p.ndim!=2 or p.shape[1]!=3 or cls.shape!=(len(p),):
            raise ValueError("invalid ground points")
        if not np.isfinite([max_edge_m,spacing_factor,max_radius_m,duplicate_tolerance_m]).all() or min(max_edge_m,spacing_factor,max_radius_m)<=0 or duplicate_tolerance_m<0:
            raise ValueError("invalid TIN parameters")
        p=p[(cls==2)&np.isfinite(p).all(axis=1)]
        if len(p)>max_points: raise ValueError("ground TIN point budget exceeded; partition without decimation")
        if len(p)<3: raise ValueError("insufficient ground points")
        p=p[np.lexsort((p[:,2],p[:,1],p[:,0]))]
        xy,starts,counts=np.unique(p[:,:2],axis=0,return_index=True,return_counts=True)
        # Retain an actual lower-median return, never fabricate its elevation.
        self.vertices=p[starts+(counts-1)//2].copy()
        conflict=(p[starts+counts-1,2]-p[starts,2])>duplicate_tolerance_m
        self.conflict=conflict
        self.origin=xy.min(axis=0)
        local=xy-self.origin
        if len(xy)<3 or np.linalg.matrix_rank(local-local.mean(axis=0))<2:
            raise ValueError("ground observations are collinear")
        try: self.delaunay=Delaunay(local)
        except QhullError as e: raise ValueError("ground triangulation failed") from e
        t=self.delaunay.simplices
        q=local[t]
        ab=q[:,1]-q[:,0];ac=q[:,2]-q[:,0]
        twice=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
        edges=np.linalg.norm(q-np.roll(q,1,axis=1),axis=2)
        longest=edges.max(axis=1)
        radius=np.divide(np.prod(edges,axis=1),2*np.abs(twice),out=np.full(len(t),np.inf),where=np.abs(twice)>1e-12)
        # Four-neighbour median local spacing, not a nominal global density.
        # Use the smallest vertex spacing to avoid bridging dense/sparse seams.
        k=min(5,len(xy))
        dist,_=cKDTree(local).query(local,k=k,workers=1)
        spacing=np.median(dist[:,1:],axis=1)
        local_limit=spacing_factor*np.min(spacing[t],axis=1)
        bad_conflict=conflict[t].any(axis=1)
        bad_edge=(longest>max_edge_m)|(longest>local_limit)
        bad_radius=radius>max_radius_m
        bad_transform=~np.isfinite(self.delaunay.transform).all(axis=(1,2))
        self.accepted=~(bad_conflict|bad_edge|bad_radius|bad_transform|(np.abs(twice)<=1e-12))
        self.longest=longest;self.radius=radius
        faces=t[self.accepted].copy()
        reverse=twice[self.accepted]<0
        faces[reverse]=faces[reverse][:,[0,2,1]]
        # Canonical oriented faces: rotate smallest index to first, then sort.
        faces=np.take_along_axis(faces,(np.argmin(faces,axis=1)[:,None]+np.arange(3))%3,axis=1) if len(faces) else faces
        self.triangles=faces[np.lexsort((faces[:,2],faces[:,1],faces[:,0]))].astype(np.int32)
        self.report={"ground_returns":len(p),"unique_xy":len(xy),"duplicate_returns":len(p)-len(xy),
                     "conflicting_xy":int(conflict.sum()),"candidate_triangles":len(t),
                     "accepted_triangles":len(faces),"rejected_edge":int(bad_edge.sum()),
                     "rejected_radius":int(bad_radius.sum()),"rejected_conflict":int(bad_conflict.sum()),
                     "rejected_invalid_transform":int(bad_transform.sum()),
                     "unused_vertices":int(len(xy)-len(np.unique(faces))),
                     "covered_area_m2":float(np.abs(twice[self.accepted]).sum()/2),
                     "max_edge_m":max_edge_m,"spacing_factor":spacing_factor,"max_radius_m":max_radius_m,
                     "duplicate_tolerance_m":duplicate_tolerance_m,
                     "authority":"classified-ground-linear-interpolation-not-survey-accuracy"}

    def sample(self,xy):
        xy=np.asarray(xy,dtype=np.float64)
        if xy.ndim!=2 or xy.shape[1]!=2: raise ValueError("expected Nx2 query")
        z=np.full(len(xy),np.nan);edge=z.copy();radius=z.copy()
        valid=np.flatnonzero(np.isfinite(xy).all(axis=1))
        for start in range(0,len(valid),100_000):
            ids=valid[start:start+100_000]
            local=xy[ids]-self.origin
            simplex=self.delaunay.find_simplex(local)
            keep=(simplex>=0)&self.accepted[np.maximum(simplex,0)]
            ids,local,simplex=ids[keep],local[keep],simplex[keep]
            if not len(ids): continue
            trans=self.delaunay.transform[simplex]
            uv=np.einsum("nij,nj->ni",trans[:,:2],local-trans[:,2])
            weights=np.column_stack((uv,1-uv.sum(axis=1)))
            ok=(weights>=-1e-10).all(axis=1)&(weights<=1+1e-10).all(axis=1)
            ids,simplex,weights=ids[ok],simplex[ok],weights[ok]
            z[ids]=np.sum(self.vertices[self.delaunay.simplices[simplex],2]*weights,axis=1)
            edge[ids]=self.longest[simplex];radius[ids]=self.radius[simplex]
        return z,edge,radius

def spatial_holdout(xyz,classification,*,block_m=2.,**settings):
    """Same-source spatial holdout, not an independent surveyed checkpoint."""
    p=np.asarray(xyz,dtype=float);cls=np.asarray(classification)
    if p.ndim!=2 or p.shape[1]!=3 or cls.shape!=(len(p),) or not np.isfinite(block_m) or block_m<=0:
        raise ValueError("invalid holdout input")
    p=p[(cls==2)&np.isfinite(p).all(axis=1)]
    if not len(p): return {"status":"insufficient-ground"}
    block=np.floor((p[:,:2]-p[:,:2].min(axis=0))/block_m).astype(np.int64)
    test=(block[:,0]+2*block[:,1])%5==0
    if test.sum()<5 or (~test).sum()<3: return {"status":"insufficient-holdout","test_returns":int(test.sum())}
    try: tin=GroundTIN(p[~test],np.full((~test).sum(),2),**settings)
    except ValueError as e: return {"status":"unresolved-training-tin","reason":str(e)}
    pred,_,_=tin.sample(p[test,:2])
    ok=np.isfinite(pred);n=int(ok.sum())
    report={"status":"evaluated" if n else "no-supported-checkpoints","test_returns":int(test.sum()),
            "supported":n,"coverage":float(ok.mean()),"block_m":block_m,
            "authority":"same-source-spatial-holdout-not-survey-checkpoints"}
    if n:
        err=pred[ok]-p[test,2][ok]
        report.update(rmse_m=float(np.sqrt(np.mean(err**2))),bias_m=float(np.mean(err)),
                      absolute_p95_m=float(np.quantile(np.abs(err),.95)),max_absolute_m=float(np.max(np.abs(err))))
    return report
