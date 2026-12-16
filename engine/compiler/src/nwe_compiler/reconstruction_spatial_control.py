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
        if photo is None or lidar_ground is None:
            self.report["reason"]="missing-photo-or-classified-ground";return
        a=np.asarray(photo,float);b=np.asarray(lidar_ground,float)
        if a.shape!=grid.shape or b.shape!=grid.shape:raise ValueError("unaligned control")
        geoms=[]
        for f in footprints["features"]:
            p=shape(f["geometry"])
            if p.is_valid and not p.is_empty and p.geom_type in ("Polygon","MultiPolygon"):geoms.append((p.buffer(2.),1))
        excluded=rasterize(geoms,out_shape=grid.shape,transform=from_origin(grid.west,grid.north,grid.cell,grid.cell),
                           fill=0,dtype="uint8").astype(bool) if geoms else np.zeros(grid.shape,bool)
        finite_pairs=np.isfinite(a)&np.isfinite(b)
        paired=finite_pairs&~excluded
        self.report.update(finite_pairs=int(finite_pairs.sum()),
                           footprint_excluded_pairs=int((finite_pairs&excluded).sum()))
        if lidar_surface is not None:
            top=np.asarray(lidar_surface,float)
            if top.shape!=grid.shape:raise ValueError("unaligned historical surface")
            # Historical elevated return on the same cell is independent
            # of newer photo-minus-ground residual.
            from scipy.ndimage import maximum_filter
            elevated=np.isfinite(top)&np.isfinite(b)&(top-b>.5)
            radius=int(np.ceil(.5/grid.cell))
            historical_exclusion=maximum_filter(elevated,size=2*radius+1)
            self.report["historical_elevated_excluded_pairs"]=int((paired&historical_exclusion).sum())
            paired &= ~historical_exclusion
        rr,cc=np.nonzero(paired)
        self.report["eligible_cells"]=len(rr)
        if not len(rr):
            self.report["reason"]="no-eligible-paired-cells";return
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
        else:self.report["reason"]="no-accepted-planar-blocks"

    def at(self,x,y):
        rec={"status":"insufficient-control","authority":self.report["authority"],
             "radius_m":35.,"support_m":self.support_m}
        if self.tree is None:return {**rec,"reason":self.report.get("reason","no-control-tree"),
                                     "spatial_blocks":0}
        q=np.asarray([x,y],float)
        if not np.isfinite(q).all():return {**rec,"reason":"invalid-control-query"}
        ids=self.tree.query_ball_point(q,35.,return_sorted=True)
        if not ids:return {**rec,"spatial_blocks":0,"reason":"no-blocks-within-radius",
                           "nearest_control_m":float(self.tree.query(q)[0])}
        points=np.asarray([self.blocks[i][0] for i in ids]);values=[self.blocks[i][1] for i in ids]
        delta=points-q;dist=np.linalg.norm(delta,axis=1)
        quadrants=len(np.unique((delta[:,0]>=0).astype(int)+2*(delta[:,1]>=0)))
        rec.update(spatial_blocks=len(ids),control_bins=sum(map(len,values)),
                   quadrants=quadrants,nearest_control_m=float(dist.min()))
        support_failures=[]
        if len(ids)<4:support_failures.append("too-few-spatial-blocks")
        if rec["control_bins"]<20:support_failures.append("too-few-control-bins")
        if quadrants<3:support_failures.append("too-few-quadrants")
        if dist.min()>15:support_failures.append("nearest-control-too-far")
        if support_failures:return {**rec,"reason":"insufficient-local-spatial-support","failed_checks":support_failures}
        stats=_stats(np.concatenate(values));rec.update(stats)
        # Withhold each spatial quadrant in turn. Require the nearest block to
        # pass, preventing a large consistent area masking nearby bias.
        nearest=int(np.argmin(dist));near=_stats(values[nearest])
        groups=(delta[:,0]>=0).astype(int)+2*(delta[:,1]>=0)
        loo=[_stats(np.concatenate([d for j,d in enumerate(values) if groups[j]!=i])) for i in np.unique(groups)]
        rec.update(nearest_block=near,holdout_median_abs_max_m=max(abs(v["median_delta_m"]) for v in loo),
                   holdout_absolute_p90_max_m=max(v["absolute_p90_m"] for v in loo))
        failed=[]
        if not _consistent(stats):failed.append("pooled-residual")
        if not _consistent(near):failed.append("nearest-block-residual")
        if not all(_consistent(v) for v in loo):failed.append("quadrant-holdout-residual")
        rec["status"]="inconsistent" if failed else "consistent"
        if failed:rec.update(reason="cross-source-residual-failed",failed_checks=failed)
        return rec

    def vertical_calibration_at(self,x,y):
        """Ground-only translation, fitted and tested on disjoint spatial blocks."""
        original=self.at(x,y)
        report={"status":"unresolved","authority":"ground-only-local-translation-hypothesis","uncorrected":original}
        if original["status"]!="inconsistent":
            return {**report,"reason":"not-an-inconsistent-supported-control"}
        q=np.array([x,y],float)
        ids=self.tree.query_ball_point(q,35.,return_sorted=True)
        points=np.asarray([self.blocks[i][0] for i in ids])
        values=[self.blocks[i][1] for i in ids]
        delta=points-q
        quadrants=(delta[:,0]>=0).astype(int)+2*(delta[:,1]>=0)
        train=(np.floor(points/self.block_m).astype(np.int64).sum(axis=1)%2)==0
        test=~train
        def pooled(mask):
            return np.concatenate([v for v,k in zip(values,mask) if k])
        groups=np.unique(quadrants)
        if min(train.sum(),test.sum())<8 or len(groups)<3 or any(min((train&(quadrants==g)).sum(),(test&(quadrants==g)).sum())<2 for g in groups):
            return {**report,"reason":"insufficient-independent-control-blocks"}
        offset=float(np.median([np.median(v) for v,k in zip(values,train) if k]))
        report.update(proposed_photo_minus_ground_m=offset,train_blocks=int(train.sum()),test_blocks=int(test.sum()))
        if not .05<=abs(offset)<=.5:
            return {**report,"reason":"translation-outside-experiment-budget"}
        before=_stats(pooled(test));after=_stats(pooled(test)-offset)
        training=_stats(pooled(train)-offset)
        near=_stats(values[int(np.argmin(np.linalg.norm(delta,axis=1)))]-offset)
        heldout={str(int(g)):_stats(pooled(test&(quadrants==g))-offset) for g in groups}
        block_medians=np.array([np.median(v)-offset for v,k in zip(values,test) if k])
        report.update(heldout_before=before,heldout_after=after,training_after=training,
                      nearest_after=near,heldout_quadrants=heldout,
                      heldout_block_median_p90_m=float(np.quantile(np.abs(block_medians),.9)))
        if (not all(_consistent(s) for s in (after,training,near,*heldout.values()))
            or report["heldout_block_median_p90_m"]>.15
            or before["absolute_p90_m"]-after["absolute_p90_m"]<.05):
            return {**report,"reason":"independent-translation-validation-failed"}
        return {**report,"status":"validated-offset","photo_minus_ground_m":offset}
