"""Photo-first reset: observed open surface, never a closed building.

No OSM clipping, no old DOM/LiDAR veto, no extrapolation, no FKB extraction.
All original observations remain in separate point-cloud evidence.
"""
import numpy as np
from scipy.spatial import Delaunay,QhullError
from scipy.spatial import cKDTree

def native_mesh(raw,*,cell=.20,max_edge=.65,max_slope=3.):
    raw=np.asarray(raw,float)
    if raw.ndim!=2 or raw.shape[1]!=3 or not np.isfinite(raw).all():raise ValueError("invalid XYZ")
    if not 3<=len(raw)<=1_500_000:raise ValueError("point budget")
    if not np.isfinite([cell,max_edge,max_slope]).all() or min(cell,max_edge,max_slope)<=0:raise ValueError("invalid mesh limits")
    origin=np.r_[np.floor(raw[:,:2].min(axis=0)),0.]
    q=raw-origin
    keys=np.floor(q[:,:2]/cell+1e-9).astype(np.int64)
    order=np.lexsort((q[:,2],q[:,1],q[:,0],keys[:,1],keys[:,0]))
    q,keys=q[order],keys[order]
    keys,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
    # Select an actual return closest to each bin median, rather than
    # invent a median XYZ. Mixed heights are retained in the raw cloud,
    # but not triangulated as a single-valued surface.
    pts=[];valid=[];mixed=0
    for i,n in zip(starts,counts):
        a=q[i:i+n]
        if np.ptp(a[:,2])>max_slope*cell*np.sqrt(2)+.1:
            pts.append(a[0]);valid.append(False);mixed+=1;continue
        med=np.median(a,axis=0)
        pts.append(a[int(np.argmin(np.sum((a-med)**2,axis=1)))]);valid.append(True)
    pts=np.asarray(pts);valid=np.asarray(valid)
    # Keep mixed bins as barriers in the XY triangulation; do not bridge
    # through them by deleting them before triangulating.
    def triangulate(mask):
        ids=np.flatnonzero(mask)
        if len(ids)<3:return None,np.empty((0,3),int),np.zeros(0,bool)
        try:tin=Delaunay(pts[ids,:2])
        except QhullError:return None,np.empty((0,3),int),np.zeros(0,bool)
        tri=ids[tin.simplices]
        xy=pts[tri,:2];z=pts[tri,2]
        edge=np.linalg.norm(xy-np.roll(xy,1,axis=1),axis=2)
        dz=np.abs(z-np.roll(z,1,axis=1))
        ok=valid[tri].all(axis=1)&(edge.max(axis=1)<=max_edge)&(dz<=max_slope*edge+.05).all(axis=1)
        return tin,tri,ok
    test=((keys[:,0]+2*keys[:,1])%5==0)&valid
    # Keep mixed bins as barriers even in the training triangulation.
    tin,tri,ok=triangulate(~test)
    hp=pts[test];err=np.full(len(hp),np.nan)
    if tin is not None and len(hp):
        simp=tin.find_simplex(hp[:,:2],tol=1e-10);ii=np.flatnonzero(simp>=0)
        ii=ii[ok[simp[ii]]]
        if len(ii):
            si=simp[ii];t=tin.transform[si]
            bary=np.einsum("nij,nj->ni",t[:,:2,:],hp[ii,:2]-t[:,2,:])
            weights=np.column_stack((bary,1-bary.sum(axis=1)))
            err[ii]=np.abs(np.sum(pts[tri[si],2]*weights,axis=1)-hp[ii,2])
    tin,tri,ok=triangulate(np.ones(len(pts),bool))
    triangles=tri[ok]
    used=np.unique(triangles.ravel())
    remap=np.full(len(pts),-1,int);remap[used]=np.arange(len(used))
    errors=err[np.isfinite(err)]
    report={"authority":"open-photo-surface-inferred-between-original-returns-not-classified-roof",
            "raw_returns":len(raw),"support_bins":len(pts),"mixed_bins":mixed,
            "vertices":len(used),"triangles":len(triangles),"unused_bins":len(pts)-len(used),
            "holdout_bins":len(hp),"holdout_predicted":len(errors),
            "holdout_fraction":len(errors)/max(1,len(hp)),
            "holdout_rmse_m":float(np.sqrt(np.mean(errors**2))) if len(errors) else None,
            "holdout_p90_m":float(np.quantile(errors,.9)) if len(errors) else None,
            "cell_m":cell,"max_edge_m":max_edge,"max_slope":max_slope,
            "closed_shell":False,"geometry_authority":"experimental-preview-only"}
    return pts[used]+origin,remap[triangles],report

def write_ply(path,xyz,tri,origin):
    """Local metric XYZ, binary little-endian, exact origin in companion JSON."""
    import struct
    v=np.asarray(xyz-origin,dtype="<f4");t=np.asarray(tri,dtype="<i4")
    with path.open("wb") as f:
        f.write(("ply\nformat binary_little_endian 1.0\n"
                 "comment NWE local east north up metres; see report.json origin\n"
                 f"element vertex {len(v)}\nproperty float x\nproperty float y\nproperty float z\n"
                 f"element face {len(t)}\nproperty list uchar int vertex_indices\nend_header\n").encode())
        f.write(v.tobytes())
        faces=np.empty(len(t),dtype=[("n","u1"),("ids","<i4",(3,))]);faces["n"]=3;faces["ids"]=t
        f.write(faces.tobytes())
