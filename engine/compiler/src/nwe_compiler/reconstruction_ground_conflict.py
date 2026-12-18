"""Raw-support terrain conflict preview, strictly separate from source truth.

Each campaign is fitted independently at original XY. Only a uniquely
supported existing raster value can be selected. No offset correction,
source averaging or recursive fill; the original conflict mask survives.
"""
from collections import Counter
import numpy as np
from scipy.spatial import cKDTree, ConvexHull, QhullError
from .reconstruction_roof import robust_fit

def _support_bins(points, scale):
    p=np.asarray(points,dtype=float)
    if p.ndim!=2 or p.shape[1]!=3:raise ValueError("expected classified ground Nx3")
    p=p[np.isfinite(p).all(axis=1)]
    keys=np.floor(p[:,:2]/scale).astype(np.int64)
    order=np.lexsort((p[:,2],keys[:,1],keys[:,0]))
    p=p[order];keys=keys[order]
    _,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
    return np.array([np.median(p[i:i+n],axis=0) for i,n in zip(starts,counts)]).reshape(-1,3)

def _model(points, center):
    if len(points)<16:return None,"insufficient-spatial-bins"
    # Globally anchored 0.5m support bins, spatially distributed holdout.
    order=np.lexsort((points[:,1],points[:,0]))
    test=order[::4];train=np.ones(len(points),bool);train[test]=False
    xy=points[:,:2]-center;z0=float(np.median(points[train,2]))
    design=np.column_stack((np.ones(len(xy)),xy));z=points[:,2]-z0
    if np.linalg.cond(design[train])>25:return None,"ill-conditioned-support"
    c=robust_fit(design[train],z[train])
    if c is None:return None,"fit-failed"
    if np.linalg.norm(c[1:])>1.:return None,"steep-plane"
    p90=float(np.quantile(np.abs(design[test]@c-z[test]),.9))
    if p90>.12:return None,"holdout-residual"
    try:hull=ConvexHull(xy[train])
    except QhullError:return None,"invalid-support-hull"
    # Use the development fit unchanged, rather than refit on holdout.
    if np.quantile(np.abs(design@c-z),.9)>.12:return None,"all-support-residual"
    return (c,z0,hull.equations,p90),"model-accepted"

def conflict_ground_preview(grid,combined,rasters,raw_ground):
    """Evaluate disputed cells using two or more separately declared campaigns.

    No claim of independent survey control: campaigns may share control
    points. Only original class-2 support provided by the caller is used.
    A candidate is a diagnostic preview and is never written into combined.
    """
    mask=np.asarray(combined["conflict"],bool)
    if mask.shape!=grid.shape or any(np.shape(a)!=grid.shape for a in rasters.values()):
        raise ValueError("unaligned conflict preview")
    if len(rasters)>16 or len(raw_ground)>8:raise ValueError("source budget exceeded")
    names=sorted(rasters);raw_names=sorted(raw_ground)
    candidate=np.full(grid.shape,np.nan);codes=np.zeros(grid.shape,np.uint16)
    reason=np.zeros(grid.shape,np.uint8)
    report={"authority":"experimental-raw-supported-raster-choice-not-survey-control",
            "source_codes":{str(i+1):n for i,n in enumerate(names)},
            "raw_campaigns":raw_names,"conflict_cells":int(mask.sum()),
            "selected_cells":0,"patch_size_m":1.,"search_radius_m":2.5,
            "holdout_p90_limit_m":.12,"cross_campaign_limit_m":.15,
            "raster_agreement_limit_m":.12}
    if len(raw_names)<2 or len(names)<2:
        reason[mask]=1;report["reason"]="insufficient-distinct-campaigns-or-rasters"
        return candidate,codes,reason,report
    if not mask.any():
        report["reason"]="no-conflicts"
        return candidate,codes,reason,report
    bins={n:_support_bins(raw_ground[n],.5) for n in raw_names}
    trees={n:cKDTree(p[:,:2]) for n,p in bins.items() if len(p)}
    if len(trees)<2:
        reason[mask]=1;report["reason"]="insufficient-ground-returns"
        return candidate,codes,reason,report
    rr,cc=np.nonzero(mask)
    if not len(rr):return candidate,codes,reason,report
    q=np.column_stack((grid.west+(cc+.5)*grid.cell,grid.north-(rr+.5)*grid.cell))
    keys=np.floor(q).astype(np.int64)
    order=np.lexsort((keys[:,1],keys[:,0]));keys,q,rr,cc=keys[order],q[order],rr[order],cc[order]
    unique,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
    if len(unique)>100_000:raise ValueError("conflict patch budget exceeded: partition tile")
    patch_qa={n:Counter() for n in trees}
    cell_qa={n:Counter() for n in trees}
    for key,start,count in zip(unique,starts,counts):
        sl=slice(start,start+count);r,c=rr[sl],cc[sl];xy=q[sl];center=key+.5
        estimates=[]
        for n,tree in trees.items():
            ids=tree.query_ball_point(center,2.5,return_sorted=True)
            model,status=_model(bins[n][ids],center)
            patch_qa[n][status]+=1
            if model is None:
                cell_qa[n][status]+=int(count)
                continue
            coef,z0,hull,_=model;rel=xy-center
            enclosed=(rel@hull[:,:2].T+hull[:,2]<=1e-8).all(axis=1)
            nearby=tree.query(xy)[0]<=.85
            supported=enclosed&nearby
            cell_qa[n]["outside-training-hull"]+=int((~enclosed).sum())
            cell_qa[n]["nearest-support-too-far"]+=int((enclosed&~nearby).sum())
            cell_qa[n]["locally-supported"]+=int(supported.sum())
            estimates.append(np.where(supported,z0+coef[0]+rel@coef[1:],np.nan))
        if len(estimates)<2:
            reason[r,c]=1;continue
        est=np.stack(estimates);valid=np.isfinite(est)
        support=valid.sum(axis=0)>=2
        low=np.min(np.where(valid,est,np.inf),axis=0)
        high=np.max(np.where(valid,est,-np.inf),axis=0)
        spread=np.full(low.shape,np.inf)
        np.subtract(high,low,out=spread,where=support)
        agreement=support&(spread<=.15)
        reason[r,c]=np.where(~support,1,np.where(~agreement,2,3))
        # A unique original raster must agree with every supported campaign.
        values=np.stack([rasters[n][r,c] for n in names])
        matches=np.isfinite(values)&(np.abs(values-low)<=.12)&(np.abs(values-high)<=.12)&agreement
        unique_match=matches.sum(axis=0)==1
        reason[r[agreement&(matches.sum(axis=0)>1)],c[agreement&(matches.sum(axis=0)>1)]]=4
        for i,n in enumerate(names):
            ok=unique_match&matches[i]
            candidate[r[ok],c[ok]]=values[i,ok];codes[r[ok],c[ok]]=i+1;reason[r[ok],c[ok]]=5
    report["campaign_patch_diagnostics"]={n:{k:int(c) for k,c in v.items()} for n,v in patch_qa.items()}
    report["campaign_cell_diagnostics"]={n:{k:int(c) for k,c in v.items()} for n,v in cell_qa.items()}
    report["selected_cells"]=int((codes>0).sum())
    report["selected_by_source"]={n:int((codes==i+1).sum()) for i,n in enumerate(names)}
    report["reasons"]={label:int((reason==i).sum()) for i,label in enumerate(
        ("not-conflict","insufficient-local-support","campaign-disagreement","no-supported-raster","ambiguous-raster-choice","unique-supported-raster")) if i}
    return candidate,codes,reason,report
