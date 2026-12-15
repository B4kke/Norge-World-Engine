"""Local cross-epoch surface consistency, independent of the measured residual.

Selection uses per-source planarity, footprint exclusion and historical
non-ground evidence, NOT the size/sign of the cross-source height difference.
No registration correction or claim of independently surveyed stable ground.
Coordinates remain projected metres; block IDs are independent of tile origin.
"""
import numpy as np
from scipy.spatial import cKDTree
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import shape

def _stats(values):
    return {"median_delta_m":float(np.median(values)),
            "absolute_p90_m":float(np.quantile(np.abs(values),.9))}

def _consistent(stats):
    return abs(stats["median_delta_m"])<=.15 and stats["absolute_p90_m"]<=.35

def _plane(xy,z):
    xy=xy-xy.mean(axis=0);z=z-np.median(z)
    a=np.column_stack((np.ones(len(xy)),xy))
    if np.linalg.matrix_rank(a)<3 or np.linalg.cond(a)>20:return False
    coef=np.linalg.lstsq(a,z,rcond=None)[0]
    return np.linalg.norm(coef[1:])<=.35 and np.quantile(np.abs(z-a@coef),.9)<=.15

class SpatialGroundControl:
    """Precompute spatial support once; query around an arbitrary object.

    No fitted offset is applied. Local held-out block checks verify that
    the decision does not depend on a single spatial cluster.
    """
    def __init__(self,grid,photo,lidar_ground,footprints,*,lidar_surface=None,support_m=1.):
        self.grid=grid
        if not np.isfinite(support_m) or support_m<=0:raise ValueError("invalid control support scale")
        self.support_m=max(1.,grid.cell,float(support_m))
        self.block_m=max(5.,5*self.support_m)
        self.blocks=[];self.tree=None
        self.residual=np.full(grid.shape,np.nan,np.float32)
        self.mask=np.zeros(grid.shape,np.uint8)
        self.report={"authority":"local-planar-consistency-hypothesis-not-survey-control",
                     "support_m":self.support_m,"block_m":self.block_m,"accepted_blocks":0,
                     "status":"insufficient-control","selection":"independent-source-planarity"}
        if photo is None or lidar_ground is None:return
        a=np.asarray(photo,float);b=np.asarray(lidar_ground,float)
        if a.shape!=grid.shape or b.shape!=grid.shape:raise ValueError("unaligned control")
        geoms=[]
        for f in footprints["features"]:
            p=shape(f["geometry"])
            if p.is_valid and not p.is_empty and p.geom_type in ("Polygon","MultiPolygon"):geoms.append((p.buffer(2.),1))
        excluded=rasterize(geoms,out_shape=grid.shape,transform=from_origin(grid.west,grid.north,grid.cell,grid.cell),
                           fill=0,dtype="uint8").astype(bool) if geoms else np.zeros(grid.shape,bool)
        paired=np.isfinite(a)&np.isfinite(b)&~excluded
        if lidar_surface is not None:
            top=np.asarray(lidar_surface,float)
            if top.shape!=grid.shape:raise ValueError("unaligned historical surface")
            # Historical elevated return on the same cell is independent
            # of newer photo-minus-ground residual.
            from scipy.ndimage import maximum_filter
            elevated=np.isfinite(top)&np.isfinite(b)&(top-b>.5)
            radius=int(np.ceil(.5/grid.cell))
            paired &= ~maximum_filter(elevated,size=2*radius+1)
        rr,cc=np.nonzero(paired)
        self.report["eligible_cells"]=len(rr)
        if not len(rr):return
        xy=np.column_stack((grid.west+(cc+.5)*grid.cell,grid.north-(rr+.5)*grid.cell))
        # Fixed global block grid. Within each block, aggregate paired
        # measurements by globally aligned support cells.
        block=np.floor(xy/self.block_m).astype(np.int64)
        order=np.lexsort((block[:,1],block[:,0]));block=block[order];xy=xy[order];rr=rr[order];cc=cc[order]
        _,starts,counts=np.unique(block,axis=0,return_index=True,return_counts=True)
        if len(starts)>200_000:raise ValueError("control block budget exceeded; partition tile")
        rejected={"insufficient-support":0,"nonplanar-or-steep":0}
        for start,count in zip(starts,counts):
            sl=slice(start,start+count);q=xy[sl];r=rr[sl];c=cc[sl]
            bins=np.floor(q/self.support_m).astype(np.int64)
            _,inv=np.unique(bins,axis=0,return_inverse=True)
            n=int(inv.max())+1
            if n<6:rejected["insufficient-support"]+=1;continue
            # Preserve per-source medians separately for independent shape
            # tests; residual medians are computed only after selection.
            p=[];pa=[];pb=[];d=[]
            for k in range(n):
                m=inv==k;p.append(q[m].mean(axis=0))
                av=a[r[m],c[m]];bv=b[r[m],c[m]]
                pa.append(np.median(av));pb.append(np.median(bv));d.append(np.median(av-bv))
            p=np.asarray(p);pa=np.asarray(pa);pb=np.asarray(pb);d=np.asarray(d)
            if not (_plane(p,pa) and _plane(p,pb)):
                rejected["nonplanar-or-steep"]+=1;continue
            self.blocks.append((p.mean(axis=0),d))
            self.residual[r,c]=d[inv]
            self.mask[r,c]=1
        self.report.update(accepted_blocks=len(self.blocks),rejected_blocks=rejected,
                           control_bins=sum(len(d) for _,d in self.blocks))
        if self.blocks:
            self.tree=cKDTree(np.asarray([p for p,_ in self.blocks]))
            self.report.update(_stats(np.concatenate([d for _,d in self.blocks])))
            self.report["status"]="available"

    def at(self,x,y):
        rec={"status":"insufficient-control","authority":self.report["authority"],
             "radius_m":35.,"support_m":self.support_m}
        if self.tree is None:return rec
        q=np.asarray([x,y],float)
        if not np.isfinite(q).all():return rec
        ids=self.tree.query_ball_point(q,35.,return_sorted=True)
        if len(ids)<4:return {**rec,"spatial_blocks":len(ids)}
        points=np.asarray([self.blocks[i][0] for i in ids]);values=[self.blocks[i][1] for i in ids]
        delta=points-q;dist=np.linalg.norm(delta,axis=1)
        quadrants=len(np.unique((delta[:,0]>=0).astype(int)+2*(delta[:,1]>=0)))
        rec.update(spatial_blocks=len(ids),control_bins=sum(map(len,values)),
                   quadrants=quadrants,nearest_control_m=float(dist.min()))
        if rec["control_bins"]<20 or quadrants<3 or dist.min()>15:return rec
        stats=_stats(np.concatenate(values));rec.update(stats)
        # Withhold each spatial quadrant in turn. Require the nearest block to
        # pass, preventing a large consistent area masking nearby bias.
        nearest=int(np.argmin(dist));near=_stats(values[nearest])
        groups=(delta[:,0]>=0).astype(int)+2*(delta[:,1]>=0)
        loo=[_stats(np.concatenate([d for j,d in enumerate(values) if groups[j]!=i])) for i in np.unique(groups)]
        rec.update(nearest_block=near,holdout_median_abs_max_m=max(abs(v["median_delta_m"]) for v in loo),
                   holdout_absolute_p90_max_m=max(v["absolute_p90_m"] for v in loo))
        rec["status"]="consistent" if _consistent(stats) and _consistent(near) and all(_consistent(v) for v in loo) else "inconsistent"
        return rec
