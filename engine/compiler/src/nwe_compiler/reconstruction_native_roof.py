"""Native support validation for sparse measured roof surface previews.

Do not confuse fine-grid occupancy with coverage at a coarser measurement
scale. Test interpolation against withheld original occupied cells in
whole spatial bins, never against resampled synthetic points.
"""
import numpy as np
from scipy.spatial import Delaunay,QhullError
from shapely import polygons,covers

def native_roof_support(x,y,inside,mask,z,cell,*,footprint,min_coverage=.75,max_gap_m=.75):
    if not np.isfinite(cell) or cell<=0:raise ValueError("invalid native roof support")
    all_xy=np.column_stack((x[inside],y[inside]))
    points=np.column_stack((x[mask],y[mask]))
    h=z[mask]
    full_keys,full_counts=np.unique(np.floor(all_xy/cell).astype(np.int64),axis=0,return_counts=True)
    keys=np.floor(points/cell).astype(np.int64)
    occupied=np.unique(keys,axis=0)
    occupied_set=set(map(tuple,occupied))
    coverage=sum(int(c) for k,c in zip(full_keys,full_counts) if tuple(k) in occupied_set)/max(1,len(all_xy))
    report={"support_cell_m":float(cell),"support_coverage":float(coverage),
            "support_bins":len(occupied),"authority":"occupied-native-support-bins-not-measured-area"}
    def reject(reason):return {**report,"status":"unresolved","reason":reason}
    if coverage<min_coverage or len(occupied)<24:return reject("insufficient-native-roof-support")
    # Hold out an entire spatial bin (not points from the same bin).
    fold=(keys[:,0]+2*keys[:,1])%5
    test=fold==0;train=~test
    if len(np.unique(keys[test],axis=0))<5 or train.sum()<20:return reject("insufficient-native-holdout")
    if len(points)>50000:return reject("native-roof-support-budget")
    try:tri=Delaunay(points[train])
    except QhullError:return reject("native-roof-holdout-triangulation")
    q=points[test];truth=h[test];simp=tri.find_simplex(q)
    valid=simp>=0;ids=np.flatnonzero(valid)
    error=np.full(len(q),np.nan)
    if len(ids):
        simplex=simp[ids];vertices=tri.simplices[simplex]
        xy=tri.points[vertices]
        edge=np.linalg.norm(xy-np.roll(xy,1,axis=1),axis=2).max(axis=1)
        nearest=np.linalg.norm(xy-q[ids,None,:],axis=2).min(axis=1)
        supported=(edge<=2*max_gap_m+1e-8)&(nearest<=max_gap_m+1e-8)&covers(footprint.buffer(1e-8),polygons(xy))
        ids=ids[supported];simplex=simp[ids];vertices=tri.simplices[simplex]
        if len(ids):
            t=tri.transform[simplex]
            bary=np.einsum("nij,nj->ni",t[:,:2,:],q[ids]-t[:,2,:])
            weights=np.column_stack((bary,1-bary.sum(axis=1)))
            pred=np.sum(h[train][vertices]*weights,axis=1)
            error[ids]=np.abs(pred-truth[ids])
    # Equal bin weighting prevents dense clusters masking bad regions.
    errors=[]
    test_keys=keys[test];order=np.lexsort((test_keys[:,1],test_keys[:,0]))
    sorted_error=error[order]
    _,starts,counts=np.unique(test_keys[order],axis=0,return_index=True,return_counts=True)
    for start,count in zip(starts,counts):
        v=sorted_error[start:start+count];finite=np.isfinite(v)
        if finite.mean()>=.8:errors.append(float(np.quantile(v[finite],.9)))
    tested_bins=len(starts)
    report.update(holdout_bins=tested_bins,validated_bins=len(errors),
                  holdout_bin_fraction=len(errors)/max(1,tested_bins),
                  holdout_point_fraction=float(np.isfinite(error).mean()))
    if len(errors)<5 or report["holdout_bin_fraction"]<.8 or report["holdout_point_fraction"]<.8:
        return reject("insufficient-native-holdout-support")
    report.update(holdout_bin_p90_m=float(np.quantile(errors,.9)),holdout_bin_rmse_m=float(np.sqrt(np.mean(np.square(errors)))))
    if max(report["holdout_bin_p90_m"],report["holdout_bin_rmse_m"])>.35:
        return reject("native-roof-holdout-failed")
    return {**report,"status":"validated"}
