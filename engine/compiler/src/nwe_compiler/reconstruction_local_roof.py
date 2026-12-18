"""Experimental native support-bin TIN, without global roof-family fitting.

Fixed spatial holdout validates the entire local interpolation procedure,
including boundary estimates. Never fills unsupported holes or treats a
photo-derived height mesh as independently surveyed construction geometry.
"""
import numpy as np
from scipy.spatial import Delaunay, cKDTree, QhullError
from shapely import contains_xy, polygons, covers, area, points, distance, intersects_xy
from shapely.affinity import translate
from shapely.geometry import Polygon
from .reconstruction_roof import closed_building_shell, robust_fit
from .reconstruction_completion import local_boundary_height


def adaptive_edge_height(q,p,h,tree,*,cell):
    """Fit a bounded local ridge/valley without inspecting the outer holdout.

    One geometry-selected neighbourhood, fixed train/validation/test bins.
    Candidate ridge positions come from training projections, not the
    residual of held-out points. All local observations must agree.
    """
    radius=min(1.5,max(1.2,4*cell))
    d,ids=tree.query(q,k=min(64,len(p)),distance_upper_bound=radius)
    keep=np.isfinite(d);d,ids=d[keep],ids[keep]
    xy=p[ids]-q;z=h[ids]
    report={"status":"unresolved","radius_m":radius,"support_bins":len(ids)}
    if len(ids)<16 or d[0]>.75:return None,{**report,"reason":"edge-fit-insufficient-support"}
    order=np.lexsort((xy[:,1],xy[:,0]))
    val=order[::5];test=order[2::5]
    train=np.ones(len(z),bool);train[val]=False;train[test]=False
    dev=np.ones(len(z),bool);dev[test]=False
    center=float(np.median(z[train]));v=z-center
    linear=np.column_stack((np.ones(len(z)),xy))
    # Each candidate has a continuous hinge, so both planes meet exactly.
    candidates=[(linear,None,0.)]
    for angle in np.arange(0,180,15):
        n=np.array([np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))])
        t=xy@n
        offsets=np.unique(np.r_[0.,np.quantile(t[train],[.2,.35,.5,.65,.8])])
        for offset in offsets:
            side=t>offset
            if min((train&side).sum(),(train&~side).sum())<4:continue
            if min(side[val].sum(),(~side[val]).sum(),side[test].sum(),(~side[test]).sum())<1:continue
            candidates.append((np.column_stack((linear,np.maximum(t-offset,0.))),n,float(offset)))
    def slope_ok(coef,n):
        return np.linalg.norm(coef[1:3])<=2.5 and (n is None or np.linalg.norm(coef[1:3]+coef[3]*n)<=2.5)
    def score(a,coef,mask):
        return _error(a[mask]@coef,v[mask])
    # Fast training-only screen; robust refit uses training+validation
    # for selection. The final test is read exactly once for one model.
    ranked=[]
    for i,(a,n,offset) in enumerate(candidates):
        if train.sum()<a.shape[1]+2 or np.linalg.matrix_rank(a[train])<a.shape[1] or np.linalg.cond(a[train])>200:continue
        coef=np.linalg.lstsq(a[train],v[train],rcond=None)[0]
        if slope_ok(coef,n):
            ranked.append((score(a,coef,train)["rmse_m"]+.025*(n is not None),i))
    choices=[]
    for _,i in sorted(ranked)[:12]:
        a,n,offset=candidates[i]
        coef=robust_fit(a[train],v[train])
        if coef is None or not slope_ok(coef,n):continue
        sv=score(a,coef,val)
        if _pass(sv):choices.append((sv["rmse_m"]+.025*(n is not None),i))
    if not choices:return None,{**report,"reason":"edge-fit-no-validation-model"}
    _,i=min(choices);a,n,offset=candidates[i]
    coef=robust_fit(a[dev],v[dev])
    if coef is None or not slope_ok(coef,n):return None,{**report,"reason":"edge-fit-development-gradient"}
    heldout=score(a,coef,test);report["holdout"]=heldout
    if not _pass(heldout):return None,{**report,"reason":"edge-fit-independent-holdout"}
    coef=robust_fit(a,v)
    if coef is None or not slope_ok(coef,n):return None,{**report,"reason":"edge-fit-final-gradient"}
    final=_error(a@coef,v);report["all_bins"]=final
    if not _pass(final):return None,{**report,"reason":"edge-fit-final-residual"}
    value=float(center+coef[0]+(coef[3]*max(-offset,0.) if n is not None else 0.))
    # Bound extrapolation by the nearest actual support bin, not by
    # the radius used to estimate the model.
    if not z[0]-2.5*d[0]-.05<=value<=z[0]+2.5*d[0]+.05:
        return None,{**report,"reason":"edge-fit-nearest-height-disagreement"}
    return value,{**report,"status":"validated","model":"plane" if n is None else "local-hinge",
                  "offset_m":offset,"normal":None if n is None else n.tolist(),"value_m":value}


def exterior_roof_observations(index,grid,ground,footprint,neighbours):
    """Only a bounded exterior search, not a new footprint or roof outline."""
    outer=Polygon(footprint.exterior).buffer(1.)
    for ring in footprint.interiors:outer=outer.difference(Polygon(ring))
    from shapely.geometry import box
    extent=box(grid.west,grid.north-grid.height*grid.cell,grid.west+grid.width*grid.cell,grid.north)
    if not extent.covers(outer):return np.empty((0,3))
    raw=index.query(outer,grid,ground)
    keep=~intersects_xy(footprint,raw[:,0],raw[:,1])
    for neighbour in neighbours:
        keep &= ~intersects_xy(neighbour.buffer(.25),raw[:,0],raw[:,1])
    return raw[keep]


def two_sided_edge_height(q,p,h,exterior,*,cell,conflict_xy=None):
    """A plane independently supported by both sides of the outline.

    Fixed geometry neighbourhood, no residual-based point selection.
    Every local bin is audited, including contradictory exterior returns.
    """
    radius=min(1.5,max(1.2,4*cell))
    report={"status":"unresolved","radius_m":radius}
    # Mixed-height cells are not evidence for either surface. Veto the
    # local fit if any of their original observations lie in its radius.
    if conflict_xy is not None and len(conflict_xy):
        near=np.linalg.norm(conflict_xy-q,axis=1)<=radius
        if near.any():return None,{**report,"reason":"two-sided-local-mixed-height","conflict_returns":int(near.sum())}
    di=np.linalg.norm(p-q,axis=1);de=np.linalg.norm(exterior[:,:2]-q,axis=1)
    ii=np.flatnonzero(di<=radius);ei=np.flatnonzero(de<=radius)
    report.update(interior_bins=len(ii),exterior_bins=len(ei))
    if len(ii)<8 or len(ei)<8 or de[ei].min()>.75:
        return None,{**report,"reason":"two-sided-insufficient-support"}
    xy=np.vstack((p[ii]-q,exterior[ei,:2]-q))
    z=np.r_[h[ii],exterior[ei,2]]
    train=np.ones(len(z),bool)
    test=np.zeros(len(z),bool)
    # Hold out each side independently; no bin is split between folds.
    for start,end in ((0,len(ii)),(len(ii),len(z))):
        order=np.lexsort((xy[start:end,1],xy[start:end,0]))+start
        test[order[::4]]=True
    train[test]=False
    a=np.column_stack((np.ones(len(z)),xy))
    def fit(mask):
        if np.linalg.matrix_rank(a[mask])<3 or np.linalg.cond(a[mask])>100:return None
        # robust_fit expects unweighted residuals; equal-area bins already
        # control density. Use ordinary robust fit then audit both sides.
        return robust_fit(a[mask],z[mask])
    c=fit(train)
    if c is None or np.linalg.norm(c[1:])>2.5:return None,{**report,"reason":"two-sided-unsupported-plane"}
    for name,sl in (("interior",slice(0,len(ii))),("exterior",slice(len(ii),len(z)))):
        ids=np.arange(len(z))[sl];ids=ids[test[ids]]
        score=_error(a[ids]@c,z[ids]);report[name+"_holdout"]=score
        if not _pass(score):return None,{**report,"reason":"two-sided-"+name+"-holdout"}
    c=fit(np.ones(len(z),bool))
    if c is None or np.linalg.norm(c[1:])>2.5:return None,{**report,"reason":"two-sided-final-gradient"}
    for name,sl in (("interior",slice(0,len(ii))),("exterior",slice(len(ii),len(z)))):
        score=_error(a[sl]@c,z[sl]);report[name+"_all"]=score
        if not _pass(score):return None,{**report,"reason":"two-sided-"+name+"-residual"}
    value=float(c[0])
    # The closest actual bin on BOTH sides must agree with the height
    # and the existing maximum plausible roof gradient.
    for ids,ds,heights in ((ii,di,h),(ei,de,exterior[:,2])):
        k=ids[np.argmin(ds[ids])]
        if abs(value-heights[k])>2.5*ds[k]+.05:
            return None,{**report,"reason":"two-sided-nearest-height-disagreement"}
    return value,{**report,"status":"validated","value_m":value}


def _mesh(poly,p,h,boundary,cell,*,raw_support=None,diagnostics=None,exterior=None,exterior_conflicts=None):
    """Build a locally supported roof, or return a reason, without test data."""
    tree=cKDTree(p)
    support_tree=tree if raw_support is None else cKDTree(raw_support)
    boundary_gaps=support_tree.query(boundary)[0]
    if boundary_gaps.max()>.75 and exterior is None:
        return None,"local-tin-boundary-gap"
    bh=[]
    adaptive_count=0
    if diagnostics is None:diagnostics={}
    # Independent local boundary estimates; radius only controls the fit,
    # not the allowable distance to actual observations.
    radius=min(1.5,max(.9,3*cell))
    exterior_count=0
    for qi,q in enumerate(boundary):
        if boundary_gaps[qi]>.75:
            value,evidence=two_sided_edge_height(q,p,h,exterior,cell=cell,conflict_xy=exterior_conflicts)
            if value is None:
                diagnostics["failed_exterior_edge"]={"local_xy_m":q.tolist(),"fit":evidence}
                return None,"local-tin-exterior-boundary-gap"
            bh.append(value);exterior_count+=1
            continue
        d,ids=tree.query(q,k=min(24,len(p)),distance_upper_bound=radius)
        ok=np.isfinite(d);ids=ids[ok]
        xy=p[ids]-q;z=h[ids]
        a=np.column_stack((np.ones(len(z)),xy))
        # Independently validate the local perimeter plane before using all
        # its spatial bins. No candidate uses the outer/interior test fold.
        order=np.lexsort((xy[:,1],xy[:,0]))
        val=order[::4];train=np.ones(len(z),bool);train[val]=False
        checked=None
        if train.sum()>=6 and len(val)>=2 and np.linalg.matrix_rank(a[train])==3 and np.linalg.cond(a[train])<100:
            proposal=robust_fit(a[train],z[train])
            if proposal is not None and np.linalg.norm(proposal[1:])<=2.5 and np.quantile(np.abs(a[val]@proposal-z[val]),.9)<=.35:
                checked=robust_fit(a,z)
        fit=checked
        if (fit is not None and np.linalg.norm(fit[1:])<=2.5
                and np.quantile(np.abs(a@fit-z),.9)<=.35
                and z.min()-2.5*d[0]-.05<=fit[0]<=z.max()+2.5*d[0]+.05):
            bh.append(float(fit[0]))
        else:
            alternative=local_boundary_height(q,p,h,tree,radius=radius,
                gradient_limit=2.5,residual_limit=.35,piecewise=True)
            if alternative is not None:
                bh.append(alternative[1])
            else:
                value,evidence=adaptive_edge_height(q,p,h,tree,cell=cell)
                if value is None and exterior is not None:
                    value,ext_evidence=two_sided_edge_height(q,p,h,exterior,cell=cell,conflict_xy=exterior_conflicts)
                    if value is not None:exterior_count+=1
                    else:diagnostics["failed_exterior_edge"]={"local_xy_m":q.tolist(),"fit":ext_evidence}
                if value is None:
                    diagnostics["failed_edge"]={"local_xy_m":q.tolist(),"nearby_bins":len(ids),
                        "nearest_bin_m":float(tree.query(q)[0]),"adaptive_fit":evidence}
                    diagnostics["adaptive_edges"]=adaptive_count
                    return None,"local-tin-unstable-boundary"
                bh.append(value);adaptive_count+=1
    diagnostics["adaptive_edges"]=adaptive_count
    diagnostics["exterior_edges"]=exterior_count
    xy=np.vstack((p,boundary));z=np.r_[h,bh]
    _,keep=np.unique(np.round(xy,8),axis=0,return_index=True)
    keep=np.sort(keep);xy=xy[keep];z=z[keep]
    try:tin=Delaunay(xy)
    except QhullError:return None,"local-tin-triangulation-failed"
    t=tin.simplices;pts=xy[t];tri=polygons(pts)
    valid=covers(poly.buffer(1e-8),tri)&(area(tri)>1e-10)
    # No gaps, long bridging edges, or unsupported step walls.
    edges=np.linalg.norm(pts-np.roll(pts,1,axis=1),axis=2)
    dz=np.abs(z[t]-np.roll(z[t],1,axis=1))
    valid &= (edges<=1.5+1e-8).all(axis=1)&(dz<=2.5*edges+.2).all(axis=1)
    valid &= support_tree.query(pts.mean(axis=1))[0]<=.75
    signed=(pts[:,1,0]-pts[:,0,0])*(pts[:,2,1]-pts[:,0,1])-(pts[:,1,1]-pts[:,0,1])*(pts[:,2,0]-pts[:,0,0])
    coverage=float(np.abs(signed[valid]).sum()/2/poly.area)
    if abs(coverage-1)>1e-6:return None,"local-tin-incomplete-supported-domain"
    # A short edge alone does not establish a physically plausible plane:
    # reject near-vertical sliver triangles by their actual 3D normal.
    xyz=np.column_stack((xy,z))
    v=xyz[t[valid]]
    normals=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    if np.any(np.linalg.norm(normals[:,:2],axis=1)>2.5*np.abs(normals[:,2])+1e-9):
        return None,"local-tin-unsupported-gradient"
    return (tin,z,valid,signed),None


def _predict(mesh,q):
    tin,z,valid,_=mesh
    ids=tin.find_simplex(q,tol=1e-10)
    good=ids>=0
    good[good] &= valid[ids[good]]
    result=np.full(len(q),np.nan)
    if good.any():
        ix=ids[good]
        transform=tin.transform[ix]
        b=np.einsum("nij,nj->ni",transform[:,:2,:],q[good]-transform[:,2,:])
        w=np.column_stack((b,1-b.sum(axis=1)))
        result[good]=np.sum(w*z[tin.simplices[ix]],axis=1)
    return result


def _error(pred,truth):
    if not np.isfinite(pred).all():return None
    residual=np.abs(pred-truth)
    return {"rmse_m":float(np.sqrt(np.mean(residual**2))),
            "p90_m":float(np.quantile(residual,.9))}


def _pass(score):
    return score is not None and score["rmse_m"]<=.35 and score["p90_m"]<=.35


def local_native_roof_preview(grid,footprint,surface,ground,raw,*,support_cell,ground_at,exterior_raw=None,localize_exterior_conflicts=False):
    report={"status":"unresolved","method":"native-local-support-tin",
            "authority":"locally-interpolated-native-photo-hypothesis-inferred-walls-floor"}
    def reject(reason):return {**report,"reason":reason}
    raw=np.asarray(raw,float);z=np.asarray(surface);g=np.asarray(ground)
    if raw.ndim!=2 or raw.shape[1]!=3 or not np.isfinite(raw).all():raise ValueError("invalid local native points")
    if z.shape!=grid.shape or g.shape!=grid.shape:raise ValueError("unaligned local roof")
    if not isinstance(footprint,Polygon) or not footprint.is_valid or footprint.is_empty:return reject("local-tin-invalid-footprint")
    if not np.isfinite(support_cell) or support_cell<=0:raise ValueError("invalid local support cell")
    if not 40<=len(raw)<=250_000:return reject("local-tin-point-budget")
    if not contains_xy(footprint,raw[:,0],raw[:,1]).all():raise ValueError("local raw outside footprint")
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    poly=translate(footprint,xoff=-origin[0],yoff=-origin[1])
    cell=max(grid.cell,float(support_cell))
    w,s,e,n=footprint.bounds
    c0=max(0,int(np.floor((w-grid.west)/grid.cell))-4);c1=min(grid.width,int(np.ceil((e-grid.west)/grid.cell))+4)
    r0=max(0,int(np.floor((grid.north-n)/grid.cell))-4);r1=min(grid.height,int(np.ceil((grid.north-s)/grid.cell))+4)
    if c1<=c0 or r1<=r0:return reject("local-tin-outside-grid")
    rr,cc=np.mgrid[r0:r1,c0:c1]
    x=grid.west+(cc+.5)*grid.cell-origin[0];y=grid.north-(rr+.5)*grid.cell-origin[1]
    zz=z[r0:r1,c0:c1];gg=g[r0:r1,c0:c1]
    inside=contains_xy(poly,x,y);observed=inside&np.isfinite(zz)&np.isfinite(gg)
    elevated=observed&(zz-gg>1.8)&(zz-gg<100.)
    if inside.sum()>250_000:return reject("local-tin-domain-budget")
    if elevated.sum()<40 or (observed&~elevated).sum()/max(1,observed.sum())>.10:
        return reject("local-tin-nonroof-or-insufficient-observations")
    if not np.isfinite(gg[inside]).all():return reject("local-tin-ground-gap")
    p=raw[:,:2]-origin;h=raw[:,2]
    keys=np.floor(p/cell).astype(np.int64)
    order=np.lexsort((h,p[:,1],p[:,0],keys[:,1],keys[:,0]))
    p,h,keys=p[order],h[order],keys[order]
    keys,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
    interior=np.column_stack((x[inside],y[inside]))
    full=np.unique(np.floor(interior/cell).astype(np.int64),axis=0)
    occupied=set(map(tuple,keys))
    coverage=sum(tuple(k) in occupied for k in full)/max(1,len(full))
    report.update(native_samples=len(raw),support_bins=len(keys),support_coverage=float(coverage),support_cell_m=cell)
    if coverage<.75 or not 40<=len(keys)<=12_000:return reject("local-tin-support-or-cell-budget")
    binned=np.array([np.median(p[i:i+k],axis=0) for i,k in zip(starts,counts)])
    heights=np.array([np.median(h[i:i+k]) for i,k in zip(starts,counts)])
    # Concave outlines can put a componentwise median outside the polygon.
    # Replace only such bins with their nearest actual XY return; use its
    # matching observed Z, never an invented/clipped point.
    outside=~contains_xy(poly,binned[:,0],binned[:,1])
    report["outside_median_bins_replaced"]=int(outside.sum())
    for idx in np.flatnonzero(outside):
        i,k=starts[idx],counts[idx]
        chosen=i+int(np.argmin(np.linalg.norm(p[i:i+k]-binned[idx],axis=1)))
        binned[idx]=p[chosen];heights[idx]=h[chosen]
    if not contains_xy(poly,binned[:,0],binned[:,1]).all():return reject("local-tin-bin-outside-domain")
    boundary=[]
    for ring in (poly.exterior,*poly.interiors):
        for a,b in zip(np.asarray(ring.coords)[:-1],np.asarray(ring.coords)[1:]):
            count=max(1,int(np.ceil(np.linalg.norm(b-a)/min(.5,cell))))
            if len(boundary)+count>4000:return reject("local-tin-boundary-budget")
            boundary.extend(a+(b-a)*i/count for i in range(count))
    boundary=np.asarray(boundary)
    exterior=None;exterior_conflicts=None
    if localize_exterior_conflicts:report["method"]="native-local-exterior-scoped-tin"
    if exterior_raw is not None:
        ext=np.asarray(exterior_raw,float)
        if ext.ndim!=2 or ext.shape[1]!=3 or not np.isfinite(ext).all():raise ValueError("invalid exterior observations")
        if not 8<=len(ext)<=50_000:return reject("local-tin-exterior-point-budget")
        if intersects_xy(footprint,ext[:,0],ext[:,1]).any():raise ValueError("exterior overlaps footprint")
        ext=ext.copy();ext[:,:2]-=origin
        if np.any(distance(points(ext[:,:2]),poly.exterior)>1.000001):
            raise ValueError("exterior beyond search margin")
        ek=np.floor(ext[:,:2]/cell).astype(np.int64)
        eo=np.lexsort((ext[:,2],ext[:,1],ext[:,0],ek[:,1],ek[:,0]))
        ext,ek=ext[eo],ek[eo]
        ekeys,es,ec=np.unique(ek,axis=0,return_index=True,return_counts=True)
        # No exterior bin may share an interior bin, including held-out
        # interior bins; do not leak same-cell data across the split.
        eb=[];mixed=[]
        for key,i,k in zip(ekeys,es,ec):
            if tuple(key) in occupied:continue
            group=ext[i:i+k]
            # Reject a mixed-height cell; do not hide it behind a median.
            if np.ptp(group[:,2])>2.5*np.hypot(cell,cell)+.1:
                if not localize_exterior_conflicts:return reject("local-tin-exterior-mixed-height-bin")
                mixed.append(group[:,:2].copy())
                continue
            eb.append(np.median(group,axis=0))
        exterior=np.asarray(eb,float).reshape(-1,3)
        report["exterior_support"]={"authority":"same-photo-campaign-unclassified","raw":len(ext),"disjoint_bins":len(exterior)}
        if len(exterior)<8:return reject("local-tin-exterior-insufficient-bins")
        if localize_exterior_conflicts:
            exterior_conflicts=np.concatenate(mixed) if mixed else np.empty((0,2))
            report["exterior_support"].update(mixed_bins=len(mixed),mixed_returns=len(exterior_conflicts),
                                              conflict_policy="veto-used-edge-neighbourhood")
        else:report["method"]="native-local-exterior-tin"
    # Preserve perimeter bins in the interior holdout; withholding them
    # would introduce artificial gaps and test a different roof domain.
    # Perimeter plane estimates have their own local withheld-bin checks.
    # Fixed geometry-only split, not selected by measured residuals.
    boundary_distance=distance(points(binned),poly.boundary)
    test=((2*keys[:,0]+3*keys[:,1])%7==2)&(boundary_distance>max(cell,.75))
    raw_test=np.repeat(test,counts)
    full_gap=cKDTree(p).query(boundary)[0]
    report.update(boundary_raw_max_gap_m=float(full_gap.max()),
                  boundary_raw_unsupported=int((full_gap>.75).sum()),
                  boundary_bin_max_gap_m=float(cKDTree(binned).query(boundary)[0].max()),
                  interior_holdout_bins=int(test.sum()),perimeter_training_bins=int((boundary_distance<=max(cell,.75)).sum()))
    if full_gap.max()>.75:
        # World XY for direct source/footprint inspection, bounded evidence.
        failures=np.flatnonzero(full_gap>.75)
        report["unsupported_boundary_samples"]=[{"xy":(boundary[i]+origin).tolist(),"nearest_raw_m":float(full_gap[i])}
            for i in failures[np.argsort(-full_gap[failures],kind="stable")[:16]]]
        if exterior is None:return reject("local-tin-observed-boundary-gap")
    if test.sum()<8 or (~test).sum()<32:return reject("local-tin-insufficient-holdout")
    train_gap=cKDTree(p[~raw_test]).query(boundary)[0]
    report["holdout_raw_boundary_max_gap_m"]=float(train_gap.max())
    edge_diagnostics={}
    heldout,why=_mesh(poly,binned[~test],heights[~test],boundary,cell,raw_support=p[~raw_test],diagnostics=edge_diagnostics,exterior=exterior,exterior_conflicts=exterior_conflicts)
    report["holdout_edge_diagnostics"]=edge_diagnostics
    if "failed_edge" in edge_diagnostics:
        edge_diagnostics["failed_edge"]["xy"]=(np.asarray(edge_diagnostics["failed_edge"]["local_xy_m"])+origin).tolist()
    if heldout is None:return reject("holdout-"+why)
    prediction=_predict(heldout,binned[test])
    score=_error(prediction,heights[test])
    report["holdout"]=score
    if not _pass(score):return reject("local-tin-holdout-disagreement")
    # A localized error cannot be hidden by good fit over the rest of the roof.
    blocks=np.floor(binned[test]/3.).astype(np.int64)
    for k in np.unique(blocks,axis=0):
        m=(blocks==k).all(axis=1)
        if m.sum()>=3 and not _pass(_error(prediction[m],heights[test][m])):
            return reject("local-tin-local-holdout-disagreement")
    edge_diagnostics={}
    final,why=_mesh(poly,binned,heights,boundary,cell,raw_support=p,diagnostics=edge_diagnostics,exterior=exterior,exterior_conflicts=exterior_conflicts)
    report["final_edge_diagnostics"]=edge_diagnostics
    if "failed_edge" in edge_diagnostics:
        edge_diagnostics["failed_edge"]["xy"]=(np.asarray(edge_diagnostics["failed_edge"]["local_xy_m"])+origin).tolist()
    if final is None:return reject(why)
    if exterior is not None and not edge_diagnostics.get("exterior_edges"):
        return reject("local-tin-exterior-no-used-edges")
    # Validate the whole final mesh against unaggregated returns and raster.
    rp=_predict(final,p)
    raster_xy=np.column_stack((x[elevated],y[elevated]))
    raster_score=_error(_predict(final,raster_xy),zz[elevated])
    native_score=_error(rp,h)
    if not _pass(native_score) or not _pass(raster_score):
        return reject("local-tin-native-or-raster-disagreement")
    errors=np.abs(rp-h)
    bin_p90=np.array([np.quantile(errors[i:i+k],.9) for i,k in zip(starts,counts)])
    report.update(native_validation=native_score,raster_validation=raster_score,
                  native_bin_p90_m=float(np.quantile(bin_p90,.9)))
    if report["native_bin_p90_m"]>.35:return reject("local-tin-native-bin-disagreement")
    for k in np.unique(np.floor(binned/3.).astype(np.int64),axis=0):
        m=(np.floor(binned/3.).astype(np.int64)==k).all(axis=1)
        if m.sum()>=3 and np.quantile(bin_p90[m],.9)>.35:return reject("local-tin-local-native-disagreement")
    predicted=_predict(final,interior)
    if not np.isfinite(predicted).all() or np.any(predicted-gg[inside]<1.):
        return reject("local-tin-ground-intersection")
    # Use a perimeter-supported floor plane as in existing completion;
    # do not take photo heights as the foundation.
    ring=contains_xy(poly.buffer(max(.6,2*grid.cell)).difference(poly),x,y)&np.isfinite(gg)
    ground_xy=np.column_stack((x[ring],y[ring]));ground_z=gg[ring]
    if len(ground_xy)<12 or cKDTree(ground_xy).query(boundary)[0].max()>max(1.,3*grid.cell):
        return reject("local-tin-perimeter-ground-gap")
    design=np.column_stack((np.ones(len(ground_xy)),ground_xy))
    coef=robust_fit(design,ground_z)
    if coef is None or np.linalg.norm(coef[1:])>.6 or np.quantile(np.abs(design@coef-ground_z),.95)>.35:
        return reject("local-tin-unsupported-foundation")
    def floor(a,b):
        return float(coef[0]+(np.array([a,b])-origin)@coef[1:])
    tin,hh,valid,signed=final
    t=tin.simplices[valid].copy();t[signed[valid]<0]=t[signed[valid]<0][:,[0,2,1]]
    roof=np.column_stack((tin.points+origin,hh))[t].tolist()
    shell=closed_building_shell(roof,floor)
    if shell["status"]!="candidate":return reject("local-tin-shell-"+shell["status"])
    shell["authority"]=report["authority"]
    return {**report,"status":"preview-candidate","source":"photogeometry","shell":shell,
            "roof_triangles":len(t),"holdout_cells":int(test.sum())}
