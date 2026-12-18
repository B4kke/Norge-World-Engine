"""Experimental globally supported continuous piecewise planar roof.

Use training/validation/test spatial bins; infer unmeasured perimeter
only when artificial edge withholding validates extrapolation. No
replacement of source observations, conflict resolution or surveyed walls.
"""
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon
from shapely.affinity import translate
from shapely.ops import split
from shapely import constrained_delaunay_triangles, contains_xy
from .reconstruction_roof import robust_fit, closed_building_shell

def _design(xy,hinges):
    return np.column_stack([np.ones(len(xy)),xy,*[np.maximum(xy@n-offset,0.) for n,offset in hinges]])

def _error(a,z,c):
    d=np.abs(a@c-z)
    return float(np.sqrt(np.mean(d*d))),float(np.quantile(d,.9))

def _facets(poly,hinges,origin,coef,z0):
    parts=[poly];extent=8*np.hypot(poly.bounds[2]-poly.bounds[0],poly.bounds[3]-poly.bounds[1])
    for n,offset in hinges:
        tangent=np.array([-n[1],n[0]])
        line=LineString([n*offset-tangent*extent,n*offset+tangent*extent])
        parts=[p for part in parts for p in split(part,line).geoms if p.area>1e-9]
        if len(parts)>32:return []
    roof=[]
    for part in parts:
        for t in constrained_delaunay_triangles(part).geoms:
            if t.area<=1e-9:continue
            xy=np.asarray(t.exterior.coords)[:3]
            a,b=xy[1]-xy[0],xy[2]-xy[0]
            if a[0]*b[1]-a[1]*b[0]<0:xy=xy[::-1]
            roof.append(np.column_stack((xy+origin,_design(xy,hinges)@coef+z0)).tolist())
    return roof

def segmented_roof_preview(grid,footprint,surface,ground,*,support_cell=None,max_samples=3000,max_hinges=3,native_xyz=None):
    report={"status":"unresolved","authority":"validated-piecewise-roof-hypothesis-inferred-walls-not-surveyed"}
    def reject(reason,**extra):return {**report,"reason":reason,**extra}
    z=np.asarray(surface,float);g=np.asarray(ground,float)
    if z.shape!=grid.shape or g.shape!=grid.shape:raise ValueError("unaligned roof input")
    if not isinstance(footprint,Polygon) or not footprint.is_valid or footprint.is_empty:return reject("invalid-footprint")
    cell=max(grid.cell,float(support_cell or grid.cell))
    if not np.isfinite(cell) or cell<=0:raise ValueError("invalid support scale")
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    poly=translate(footprint,xoff=-origin[0],yoff=-origin[1])
    w,s,e,n=footprint.bounds;pad=int(np.ceil(2/grid.cell))
    c0=max(0,int(np.floor((w-grid.west)/grid.cell))-pad);c1=min(grid.width,int(np.ceil((e-grid.west)/grid.cell))+pad)
    r0=max(0,int(np.floor((grid.north-n)/grid.cell))-pad);r1=min(grid.height,int(np.ceil((grid.north-s)/grid.cell))+pad)
    rr,cc=np.mgrid[r0:r1,c0:c1];x=grid.west+(cc+.5)*grid.cell-origin[0];y=grid.north-(rr+.5)*grid.cell-origin[1]
    zz=z[r0:r1,c0:c1];gg=g[r0:r1,c0:c1]
    inside=contains_xy(poly,x,y)
    valid=inside&np.isfinite(zz)&np.isfinite(gg)&(zz-gg>1.8)&(zz-gg<100)
    if valid.sum()<40:return reject("insufficient-roof-observations")
    p=np.column_stack((x[valid],y[valid]));h=zz[valid]
    native=None
    if native_xyz is not None:
        native=np.asarray(native_xyz,float)
        if native.ndim!=2 or native.shape[1]!=3 or not np.isfinite(native).all():
            raise ValueError("invalid native segmented observations")
        if not 40<=len(native)<=250_000:return reject("native-segmented-point-budget")
        if not contains_xy(footprint,native[:,0],native[:,1]).all():
            raise ValueError("native segmented points outside footprint")
        observed=inside&np.isfinite(zz)&np.isfinite(gg)
        if not observed.any() or (observed&~valid).sum()/observed.sum()>.10:
            return reject("native-segmented-nonroof-veto")
        if not np.isfinite(gg[inside]).all():return reject("native-segmented-ground-gap")
        p=native[:,:2]-origin;h=native[:,2]
        report.update(native_samples=len(native),native_support="original-xyz-not-classified-roof")
    # Equal-area source support; keep separate from raw fine-cell coverage.
    bins=np.floor(p/cell).astype(np.int64);order=np.lexsort((bins[:,1],bins[:,0]));p,h,bins=p[order],h[order],bins[order]
    keys,starts,counts=np.unique(bins,axis=0,return_index=True,return_counts=True)
    full_bins=np.unique(np.floor(np.column_stack((x[inside],y[inside]))/cell).astype(np.int64),axis=0)
    coverage=len(keys)/max(1,len(full_bins))
    if native is not None:
        coverage=min(1.,coverage)
        if len(keys)>100_000:return reject("native-segmented-cell-budget")
        raw_starts=starts.copy();raw_counts=counts.copy()
        native_p,native_h=p.copy(),h.copy()
    report.update(raw_coverage=float(valid.sum()/max(1,inside.sum())),support_coverage=float(coverage),support_cell_m=cell,support_bins=len(keys))
    if coverage<.75 or len(keys)<40:return reject("insufficient-roof-support")
    p=np.array([np.median(p[i:i+k],axis=0) for i,k in zip(starts,counts)])
    h=np.array([np.median(h[i:i+k]) for i,k in zip(starts,counts)])
    all_p,all_h=p,h
    # Stable spatial fold assignment before bounded deterministic sampling.
    fold=(keys[:,0]+2*keys[:,1])%7
    if len(p)>max_samples:
        ids=np.linspace(0,len(p)-1,max_samples,dtype=int);p,h,fold=p[ids],h[ids],fold[ids]
    test=fold==0;val=fold==1;train=~(test|val)
    if min(test.sum(),val.sum())<8 or train.sum()<24:return reject("insufficient-independent-folds")
    z0=float(np.median(h[train]));v=h-z0
    hinges=[];design=_design(p,hinges);coef=robust_fit(design[train],v[train])
    if coef is None:return reject("unsupported-plane")
    score=_error(design[val],v[val],coef)[0]
    # Search continuous hinge directions from generic angular hypotheses
    # plus actual footprint edge orientations. All offsets from training.
    angles=set(np.arange(0,180,15,dtype=float).tolist())
    ring=np.asarray(poly.exterior.coords);edges=np.diff(ring,axis=0)
    angles.update(float(np.degrees(np.arctan2(d[0],-d[1]))%180) for d in edges if np.linalg.norm(d)>cell)
    angles=sorted(angles)[:64]
    candidates=[]
    for angle in angles:
        n=np.array([np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))])
        u=p@n
        for offset in np.quantile(u[train],np.linspace(.15,.85,15)):
            if min((u[train]<offset).sum(),(u[train]>offset).sum())<12:continue
            candidates.append((n,float(offset),np.maximum(u-offset,0.)))
    # Cheap training-only least squares screen, robust refit of best
    # development candidates, final test untouched until model selected.
    for _ in range(max_hinges):
        ranked=[]
        for i,(n,o,col) in enumerate(candidates):
            if any(np.allclose(n,nn) and abs(o-oo)<cell*.5 for nn,oo in hinges):continue
            a=np.column_stack((design,col))
            if np.linalg.matrix_rank(a[train])!=a.shape[1]:continue
            c=np.linalg.lstsq(a[train],v[train],rcond=None)[0]
            ranked.append((_error(a[val],v[val],c)[0],i))
        best=None
        for _,i in sorted(ranked)[:12]:
            n,o,col=candidates[i];a=np.column_stack((design,col))
            c=robust_fit(a[train],v[train])
            if c is None:continue
            err=_error(a[val],v[val],c)[0]
            if best is None or err<best[0]:best=(err,n,o,a,c)
        if best is None or score-best[0]<.035:break
        score,n,o,design,coef=best;hinges.append((n,o))
        if score<=.08:break
    development=~test;coef=robust_fit(design[development],v[development])
    if coef is None:return reject("unsupported-selected-model")
    rmse,p90=_error(design[test],v[test],coef)
    report.update(holdout_rmse_m=rmse,holdout_p90_m=p90,hinges=len(hinges),selection_rmse_m=score)
    if rmse>.35 or p90>.35:return reject("segmented-roof-holdout-failed")
    # Check every modeled region, not merely aggregate global residual.
    regions=np.zeros(len(p),int)
    for i,(n,o) in enumerate(hinges):regions|=((p@n)>o).astype(int)<<i
    for region in np.unique(regions):
        m=regions==region
        if (m&train).sum()<8 or (m&test).sum()<2:return reject("unsupported-roof-region")
        if _error(design[m&test],v[m&test],coef)[1]>.35:return reject("local-roof-holdout-failed")
    # Keep measured roof surface patches separate. The closed hypothesis
    # must not extend beyond a metric budget justified by withheld strips.
    # Sample the full perimeter; interior gaps also need local support.
    boundary=[]
    for ring in (poly.exterior,*poly.interiors):
        q=np.asarray(ring.coords)
        for a,b in zip(q[:-1],q[1:]):
            count=max(1,int(np.ceil(np.linalg.norm(b-a)/cell)))
            boundary.extend(a+(b-a)*t/count for t in range(count))
    boundary=np.asarray(boundary)
    tree=cKDTree(all_p if native is None else native_p);gap=tree.query(boundary)[0]
    interior=np.column_stack((x[inside],y[inside]))
    # Check every interior grid centre in bounded batches, not a subset.
    worst=float(gap.max())
    for start in range(0,len(interior),100000):
        worst=max(worst,float(tree.query(interior[start:start+100000])[0].max()))
    budget=min(1.5,.15*min(poly.bounds[2]-poly.bounds[0],poly.bounds[3]-poly.bounds[1]))
    report.update(max_unsupported_distance_m=worst,extrapolation_budget_m=budget)
    if worst>budget:return reject("unsupported-roof-gap")
    # Edge withholding tests the same extrapolation distance, independently
    # of model search. No automatic claim that actual absent data is correct.
    if worst>.75:
        for axis in range(2):
            for sign in (-1,1):
                t=p[:,axis]*sign
                edge=(t>=t.max()-worst)&test
                keep=(t<t.max()-worst)&~test
                if edge.sum()<4 or keep.sum()<24:return reject("insufficient-edge-holdout")
                c=robust_fit(design[keep],v[keep])
                if c is None or _error(design[edge],v[edge],c)[1]>.35:return reject("edge-extrapolation-holdout-failed")
    coef=robust_fit(design,v)
    if coef is None:return reject("unresolved-final-model")
    all_residuals=[]
    for start in range(0,len(all_p),100000):
        sl=slice(start,start+100000)
        all_residuals.append(np.abs(_design(all_p[sl],hinges)@coef-(all_h[sl]-z0)))
    residual=np.concatenate(all_residuals)
    report["all_support_p90_m"]=float(np.quantile(residual,.9))
    report["all_support_outlier_fraction"]=float(np.mean(residual>.35))
    if report["all_support_p90_m"]>.35:return reject("final-fit-residual")
    if native is not None:
        # All original returns audited; raster is same-source corroboration.
        raw_error=np.concatenate([np.abs(_design(native_p[i:i+20000],hinges)@coef+z0-native_h[i:i+20000])
                                  for i in range(0,len(native_p),20000)])
        by_bin=np.array([np.quantile(raw_error[i:i+k],.9) for i,k in zip(raw_starts,raw_counts)])
        raster_p=np.column_stack((x[valid],y[valid]))
        raster_error=np.abs(_design(raster_p,hinges)@coef+z0-zz[valid])
        report.update(native_bin_residual_p90_m=float(np.quantile(by_bin,.9)),
                      native_return_residual_p90_m=float(np.quantile(raw_error,.9)),
                      raster_residual_p90_m=float(np.quantile(raster_error,.9)))
        if max(report[k] for k in ("native_bin_residual_p90_m","native_return_residual_p90_m","raster_residual_p90_m"))>.35:
            return reject("native-segmented-observation-disagreement")
        interior_p=np.column_stack((x[inside],y[inside]))
        predicted=_design(interior_p,hinges)@coef+z0
        if not np.isfinite(predicted).all() or np.any(predicted-gg[inside]<1.):
            return reject("native-segmented-ground-intersection")
        def region_ids(q):
            ids=np.zeros(len(q),int)
            for i,(normal,offset) in enumerate(hinges):ids|=((q@normal)>offset).astype(int)<<i
            return ids
        bin_regions=region_ids(all_p);raster_regions=region_ids(raster_p)
        raw_regions=region_ids(native_p)
        for region in np.unique(region_ids(interior_p)):
            bm=bin_regions==region;rm=raster_regions==region;nm=raw_regions==region
            if bm.sum()<8 or rm.sum()<3 or nm.sum()<8:
                return reject("native-segmented-unobserved-region")
            if max(np.quantile(raw_error[nm],.9),np.quantile(raster_error[rm],.9))>.35:
                return reject("native-segmented-local-disagreement")
    # Bound gradients on every possible active-plane combination.
    for region in range(1<<len(hinges)):
        gradient=coef[1:3].copy()
        for i,(n,_) in enumerate(hinges):
            if region&(1<<i):gradient+=coef[3+i]*n
        if np.linalg.norm(gradient)>2.5:return reject("unsupported-roof-gradient")
    roof=_facets(poly,hinges,origin,coef,z0)
    if not roof:return reject("empty-roof-topology")
    for tri in roof:
        q=np.asarray(tri)[:,:2].mean(axis=0)-origin
        region=sum((1<<i) for i,(n,o) in enumerate(hinges) if q@n>o)
        if not np.any(regions==region):return reject("unobserved-roof-region")
    # Ground evidence at the footprint perimeter, not an invented flat base.
    ring=contains_xy(poly.buffer(max(.6,2*grid.cell)).difference(poly),x,y)&np.isfinite(gg)
    ground_xy=np.column_stack((x[ring],y[ring]));ground_z=gg[ring]
    if len(ground_xy)<12:return reject("insufficient-perimeter-ground")
    gt=cKDTree(ground_xy)
    if gt.query(boundary)[0].max()>max(1.,3*grid.cell):return reject("perimeter-ground-gap")
    from .reconstruction_completion import local_boundary_height
    # Interior ridge intersections also need a floor elevation. A perimeter
    # sampler alone cannot supply that. Use a validated plane or interpolate
    # supported boundary heights, explicitly an inferred underside.
    base_design=np.column_stack((np.ones(len(ground_xy)),ground_xy))
    base=robust_fit(base_design,ground_z)
    if base is None:return reject("unsupported-ground-plane")
    ground_p95=float(np.quantile(np.abs(base_design@base-ground_z),.95))
    report["ground_p95_m"]=ground_p95
    if ground_p95<=.35 and np.linalg.norm(base[1:])<=.6:
        def ground_at(e,n):
            q=np.array([e,n])-origin
            return float(base[0]+q@base[1:])
        report["ground_authority"]="perimeter-supported-plane-inferred-floor"
    else:
        from scipy.interpolate import LinearNDInterpolator
        from scipy.spatial import QhullError
        estimates=[local_boundary_height(q,ground_xy,ground_z,gt,radius=max(1.,3*grid.cell),gradient_limit=1.5,residual_limit=.35) for q in boundary]
        if any(v is None for v in estimates):return reject("unsupported-perimeter-ground")
        heights=np.asarray([v[1] for v in estimates])
        try:interp=LinearNDInterpolator(boundary,heights)
        except QhullError:return reject("unsupported-foundation-interpolation")
        def ground_at(e,n):
            q=np.array([e,n])-origin
            value=float(interp(q)[0])
            if np.isfinite(value):return value
            d=np.linalg.norm(boundary-q,axis=1);i=int(np.argmin(d))
            return float(heights[i]) if d[i]<=1e-6 else None
        report["ground_authority"]="perimeter-interpolated-inferred-floor"
    shell=closed_building_shell(roof,ground_at)
    if shell["status"]!="candidate":return reject("shell-"+shell["status"])
    # Validate exact projected coverage of the constrained roof.
    area=sum(abs(np.linalg.det(np.asarray(t)[1:,:2]-np.asarray(t)[0,:2]))*.5 for t in roof)
    if abs(area-footprint.area)>max(1e-6,footprint.area*1e-6):return reject("incomplete-roof-topology")
    shell["authority"]="piecewise-planar-roof-hypothesis-inferred-wall-and-floor"
    return {**report,"status":"preview-candidate","roof_triangles":len(roof),"shell":shell,
            "model_hinges":[{"normal":n.tolist(),"offset_m":o} for n,o in hinges],
            "model_parameters":{"origin_xy":origin.tolist(),"z_origin":z0,"coefficients":coef.tolist()},
            "source_samples":len(p)}
