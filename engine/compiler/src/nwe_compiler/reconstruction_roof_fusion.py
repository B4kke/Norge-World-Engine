"""Experimental roof evidence fusion, separate from canonical source grids.

Unclassified returns are hypotheses, never re-labelled LAS points. Only
original anchor observations may authorize donor cells; no recursive filling.
Native-scale spatial bins avoid treating interpolated rasters as independent
observations. Same-campaign DOM and LiDAR are not independent corroboration.
"""
import numpy as np
from scipy.spatial import cKDTree
from shapely import contains_xy
from .reconstruction_roof import robust_fit
from .reconstruction_grid import Grid,grid_points
from datetime import date

def _bins(p,scale,origin):
    if not len(p):return np.empty((0,3))
    keys=np.floor((p[:,:2]-origin)/scale+1e-9).astype(np.int64)
    order=np.lexsort((p[:,2],keys[:,1],keys[:,0]))
    p,keys=p[order],keys[order]
    _,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
    return np.array([np.median(p[i:i+n],axis=0) for i,n in zip(starts,counts)])

def _local_plane(p,q,*,limit=.25):
    if len(p)<8:return None
    xy=p[:,:2]-q;z=p[:,2];z0=float(np.median(z))
    a=np.column_stack((np.ones(len(p)),xy))
    if np.linalg.cond(a)>30:return None
    if np.linalg.eigvalsh(np.cov(xy.T))[0]<.035:return None
    # Spatially distributed development and held-out bins.
    order=np.lexsort((xy[:,1],xy[:,0]));test=order[::4]
    keep=np.ones(len(p),bool);keep[test]=False
    c=robust_fit(a[keep],z[keep]-z0)
    if c is None:return None
    error=float(np.quantile(np.abs(a[test]@c+z0-z[test]),.9))
    if error>limit:return None
    c=robust_fit(a,z-z0)
    if c is None or np.linalg.norm(c[1:])>2.5:return None
    if np.quantile(np.abs(a@c+z0-z),.9)>limit:return None
    return np.r_[c[0]+z0,c[1:]]

def infer_roof_points(points,*,support_cell,origin):
    """Find independently planar elevated raw returns inside a footprint.
    Caller already filters classes 0/1 and valid ground-relative heights.
    """
    p=np.asarray(points,float)
    if len(p)>100000:return np.empty((0,3)),{"reason":"raw-roof-budget","input_returns":len(p)}
    b=_bins(p,support_cell,origin)
    if len(b)<8:return np.empty((0,3)),{"reason":"insufficient-support","input_returns":len(p)}
    tree=cKDTree(b[:,:2]);radius=min(3.,max(1.5,3*support_cell))
    accepted=np.zeros(len(b),bool);planes={}
    for i,q in enumerate(b):
        d,ids=tree.query(q[:2],k=min(32,len(b)),distance_upper_bound=radius)
        ids=ids[np.isfinite(d)]
        # Exclude the tested support bin from the geometric fit.
        ids=ids[ids!=i]
        c=_local_plane(b[ids],q[:2])
        if c is not None and abs(c[0]-q[2])<=.25:
            accepted[i]=True
            key=tuple(np.floor((q[:2]-origin)/support_cell+1e-9).astype(np.int64))
            planes[key]=(q[:2],c)
    # Preserve actual XYZ returns in accepted bins, not synthetic median XYZ.
    ids=np.floor((p[:,:2]-origin)/support_cell+1e-9).astype(np.int64)
    selected=np.zeros(len(p),bool)
    for i,key in enumerate(ids):
        model=planes.get(tuple(key))
        if model is not None:
            q,c=model
            selected[i]=abs(p[i,2]-(c[0]+(p[i,:2]-q)@c[1:]))<=.25
    chosen=p[selected]
    return chosen,{"input_returns":len(p),"support_bins":len(b),"accepted_bins":int(accepted.sum()),"accepted_raw_returns":len(chosen),
        "authority":"planar-elevated-unclassified-hypothesis-not-las-class-6"}

def _epoch_compatible(epochs,anchor,donor):
    # No guessed dates or reverse-time filling into a historical anchor.
    if anchor not in epochs or donor not in epochs:return False
    a,b=epochs[anchor],epochs[donor]
    return (a["start"],a["end"])==(b["start"],b["end"]) or date.fromisoformat(b["end"])<=date.fromisoformat(a["start"])

def donor_contract(extra_roles=None):
    """Stable numeric provenance, additional source names independent of geography."""
    out={"lidar":(2,4),"dom":(3,None)}
    next_code=5
    for name,role in sorted((extra_roles or {}).items()):
        if name in out or role not in ("lidar","dom"):raise ValueError("invalid supplemental roof role")
        out[name]=(next_code,next_code+1 if role=="lidar" else None)
        next_code+=2 if role=="lidar" else 1
    return out

def roof_source_codes(extra_roles=None):
    codes={"0":"absent-or-overlap","1":"photogeometry"}
    for name,(code,inferred) in donor_contract(extra_roles).items():
        codes[str(code)]=name+":classified" if inferred is not None else name
        if inferred is not None:codes[str(inferred)]=name+":inferred-unclassified"
    return codes

def fuse_roof_evidence(grid,footprint,ground,surfaces,scales,epochs,*,raw_index=None,extra_roles=None,extra_raw_indices=None,anchor="photogeometry"):
    """Return footprint-local candidate raster and provenance codes.
    Donors supply measured cells only, constrained by nearby independent
    anchor and donor planes. Known younger/unknown donors are not admitted.
    Existing anchor pixels, including groundlike returns, are never replaced.
    """
    w,s,e,n=footprint.bounds;pad=int(np.ceil(2/grid.cell))
    c0=max(0,int(np.floor((w-grid.west)/grid.cell))-pad);c1=min(grid.width,int(np.ceil((e-grid.west)/grid.cell))+pad)
    r0=max(0,int(np.floor((grid.north-n)/grid.cell))-pad);r1=min(grid.height,int(np.ceil((grid.north-s)/grid.cell))+pad)
    sl=np.s_[r0:r1,c0:c1]
    local=Grid(grid.west+c0*grid.cell,grid.north-r0*grid.cell,grid.cell,c1-c0,r1-r0)
    x,y=local.xy();g=ground[sl];inside=contains_xy(footprint,x,y)
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    codes=np.zeros(local.shape,np.uint8)
    contracts=donor_contract(extra_roles)
    indices={**(extra_raw_indices or {})}
    if raw_index is not None:indices["lidar"]=raw_index
    report={"anchor":anchor,"authority":"compatible-local-roof-hypothesis-not-source-promotion",
            "source_codes":roof_source_codes(extra_roles),"donors":{},"unclassified_by_source":{}}
    if anchor not in surfaces:return local,None,g,codes,{**report,"reason":"missing-anchor"},sl
    a=np.asarray(surfaces[anchor][sl],float)
    out=np.where(inside,a,np.nan)
    roof=inside&np.isfinite(a)&np.isfinite(g)&(a-g>1.8)&(a-g<100)
    codes[roof]=1
    primary=_bins(np.column_stack((x[roof],y[roof],a[roof])),scales[anchor],origin)
    report["anchor_support_bins"]=len(primary)
    raw_grids={}
    for name,index in sorted(indices.items()):
        if name not in scales:continue
        p=index.query(footprint,grid,ground)
        selected,qa=infer_roof_points(p,support_cell=scales[name],origin=origin)
        raw_grids[name],_=grid_points(local,selected,min_count=1)
        report["unclassified_by_source"][name]=qa
        if name=="lidar":report["unclassified_lidar"]=qa
    if len(primary)<20:return local,out,g,codes,{**report,"reason":"insufficient-anchor-support"},sl
    ptree=cKDTree(primary[:,:2])
    donor_conflict=np.zeros(local.shape,bool)
    donor_low=np.full(local.shape,np.inf);donor_high=np.full(local.shape,-np.inf)
    # Select the finest eligible donor first, but reject the entire cell
    # if any independently admissible donor disagrees with another.
    order=sorted(contracts,key=lambda name:(scales.get(name,float("inf")),name))
    for donor in order:
        code,inferred_code=contracts[donor]
        if donor==anchor:continue
        d=surfaces.get(donor);raw=raw_grids.get(donor)
        if d is None and raw is None:continue
        qa={"admitted_cells":0,"status":"not-selected"};report["donors"][donor]=qa
        if not _epoch_compatible(epochs,anchor,donor):
            qa["reason"]="unknown-or-newer-donor-epoch";continue
        z=np.full(local.shape,np.nan) if d is None else np.asarray(d[sl],float).copy()
        raw_take=np.zeros(local.shape,bool)
        if inferred_code is not None and raw is not None:
            take=~np.isfinite(z)&np.isfinite(raw);z[take]=raw[take];raw_take=take
            qa["inferred_lidar_cells"]=int(take.sum())
        eligible=inside&np.isfinite(z)&np.isfinite(g)&(z-g>1.8)&(z-g<100)
        support=_bins(np.column_stack((x[eligible],y[eligible],z[eligible])),scales[donor],origin)
        qa["support_bins"]=len(support)
        if len(support)<8:
            qa["reason"]="insufficient-donor-support";continue
        dtree=cKDTree(support[:,:2])
        missing=eligible&~np.isfinite(a)
        rr,cc=np.nonzero(missing)
        qa["eligible_missing_cells"]=len(rr)
        if len(rr)>50000:
            qa["reason"]="candidate-cell-budget";continue
        radius=min(3.,max(2.,3*scales[anchor],3*scales[donor]))
        distance=min(1.5,max(.75,2*scales[anchor],2*scales[donor]))
        for r,c in zip(rr,cc):
            q=np.array([x[r,c],y[r,c]])
            dd,ids=ptree.query(q,k=min(40,len(primary)),distance_upper_bound=radius)
            if dd[0]>distance:continue
            pa=primary[ids[np.isfinite(dd)]]
            dd,ids=dtree.query(q,k=min(40,len(support)),distance_upper_bound=radius)
            pb=support[ids[np.isfinite(dd)]]
            ca,cb=_local_plane(pa,q),_local_plane(pb,q)
            if ca is None or cb is None:continue
            # Same local plane: compare offset AND slope and cross-predict
            # both sensors at their actual support coordinates.
            if abs(ca[0]-cb[0])>.35 or np.linalg.norm(ca[1:]-cb[1:])>.20:continue
            if abs(z[r,c]-ca[0])>.35 or abs(z[r,c]-cb[0])>.25:continue
            if np.quantile(np.abs(pa[:,2]-(cb[0]+(pa[:,:2]-q)@cb[1:])),.9)>.35:continue
            if np.quantile(np.abs(pb[:,2]-(ca[0]+(pb[:,:2]-q)@ca[1:])),.9)>.35:continue
            donor_low[r,c]=min(donor_low[r,c],z[r,c]);donor_high[r,c]=max(donor_high[r,c],z[r,c])
            if donor_conflict[r,c] or donor_high[r,c]-donor_low[r,c]>.35:
                out[r,c]=np.nan;codes[r,c]=0;donor_conflict[r,c]=True;continue
            if codes[r,c]>1:continue
            out[r,c]=z[r,c];codes[r,c]=inferred_code if raw_take[r,c] else code
        qa["admitted_cells"]=int(((codes==code)|((codes==inferred_code) if inferred_code is not None else False)).sum())
        qa["status"]="compatible-local-support" if qa["admitted_cells"] else "no-compatible-cells"
    for donor,(code,inferred_code) in contracts.items():
        if donor in report["donors"]:
            qa=report["donors"][donor]
            qa["admitted_cells"]=int(((codes==code)|((codes==inferred_code) if inferred_code is not None else False)).sum())
            if inferred_code is not None:qa["admitted_inferred_cells"]=int((codes==inferred_code).sum())
            if qa["status"]=="compatible-local-support" and not qa["admitted_cells"]:qa["status"]="no-compatible-cells"
    report["donor_conflict_cells"]=int(donor_conflict.sum())
    report["admitted_donor_cells"]=int((codes>1).sum())
    report["anchor_roof_cells"]=int(roof.sum())
    return local,out,g,codes,report,sl


def audit_fused_roof(grid,heights,codes,completion):
    """Final descriptive residual check per actual contributing cell source.

    Not an independent survey or independent holdout; complements the
    model's existing spatial holdout and prevents the mixed objective
    hiding a poorly represented sensor.
    """
    model=completion["model_parameters"]
    hinges=completion["model_hinges"];origin=np.asarray(model["origin_xy"]);coef=np.asarray(model["coefficients"])
    results={}
    for code in sorted(np.unique(codes)):
        if code==0:continue
        r,c=np.nonzero(codes==code)
        xy=np.column_stack((grid.west+(c+.5)*grid.cell,grid.north-(r+.5)*grid.cell))-origin
        prediction=model["z_origin"]+coef[0]+xy@coef[1:3]
        for i,h in enumerate(hinges):
            prediction+=coef[i+3]*np.maximum(xy@np.asarray(h["normal"])-h["offset_m"],0)
        residual=np.abs(prediction-heights[r,c])
        if not np.isfinite(residual).all():raise ValueError("invalid fused roof support")
        results[str(int(code))]={"cells":len(r),"rmse_m":float(np.sqrt(np.mean(residual**2))),
            "absolute_p90_m":float(np.quantile(residual,.9))}
    return {"status":"consistent" if results and all(v["absolute_p90_m"]<=.35 for v in results.values()) else "inconsistent",
            "authority":"final-model-per-source-residual-not-independent-holdout","source_residuals":results}
