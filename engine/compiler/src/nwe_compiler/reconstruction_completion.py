"""Experimental complete building volume from a single supported roof surface.

Keep source conflict status unchanged. The result is an alternative preview
hypothesis, not an approved building, measured wall, or source reconciliation.
"""
from __future__ import annotations
import numpy as np
from scipy.spatial import Delaunay,cKDTree,QhullError
from scipy.interpolate import LinearNDInterpolator
from shapely import contains_xy, polygons, covers, area
from shapely.affinity import translate
from .reconstruction_roof import closed_building_shell, robust_fit

def local_boundary_height(q,points,heights,tree,*,radius,gradient_limit,residual_limit,piecewise=False):
    """Validated local linear/quadratic estimate. No tolerance relaxation."""
    d,ids=tree.query(q,k=min(48,len(points)),distance_upper_bound=radius)
    ok=np.isfinite(d);d,ids=d[ok],ids[ok]
    if len(ids)<8:return None
    xy=points[ids]-q;z=heights[ids];center=float(np.median(z))
    # Fit on independent spatial cells and evaluate withheld points.
    # Holdout groups use a stable interleaving of sorted local coordinates.
    order=np.lexsort((xy[:,1],xy[:,0]))
    # New multi-hypothesis path reserves an additional, untouched test set.
    # Do not use test residuals to select ridge orientation or position.
    independent=piecewise and len(z)>=16
    hold=order[::5] if independent else order[::4]
    test=order[2::5] if independent else np.empty(0,dtype=int)
    train=np.ones(len(z),bool);train[hold]=False;train[test]=False
    linear=np.column_stack((np.ones(len(z)),xy))
    quadratic=np.column_stack((linear,xy[:,0]**2,xy[:,0]*xy[:,1],xy[:,1]**2))
    designs=[(linear,None),(quadratic,None)]
    if independent:
        for theta in np.arange(12)*np.pi/12:
            normal=np.array([np.cos(theta),np.sin(theta)])
            t=xy@normal
            for offset in (0.,-.2,.2):
                if min((t[train]<offset).sum(),(t[train]>offset).sum())<5:continue
                designs.append((np.column_stack((linear,np.maximum(t-offset,0.))), (normal,offset)))
    candidates=[]
    for design,hinge in designs:
        if train.sum()<design.shape[1]+2:continue
        if np.linalg.cond(design[train])>200:continue
        coef=robust_fit(design[train],z[train]-center)
        if coef is None:continue
        err=float(np.quantile(np.abs(design[hold]@coef+center-z[hold]),.9))
        if err>residual_limit:continue
        if np.linalg.norm(coef[1:3])>gradient_limit:continue
        if hinge is not None and np.linalg.norm(coef[1:3]+coef[3]*hinge[0])>gradient_limit:continue
        candidates.append((err+.025*(design.shape[1]-3),len(candidates),design,hinge,err))
    if not candidates:return None
    if independent:
        candidates=[min(candidates,key=lambda c:(c[0],c[1]))]
    results=[]
    for score,_,design,hinge,err in candidates:
        if independent:
            # Refit training+validation, then evaluate the independently
            # reserved samples exactly once. A failure rejects the estimate.
            development=np.ones(len(z),bool);development[test]=False
            coef=robust_fit(design[development],z[development]-center)
            if coef is None:return None
            err=max(err,float(np.quantile(np.abs(design[test]@coef+center-z[test]),.9)))
            if err>residual_limit:return None
        full=robust_fit(design,z-center)
        if full is None or np.linalg.norm(full[1:3])>gradient_limit:continue
        if hinge is not None and np.linalg.norm(full[1:3]+full[3]*hinge[0])>gradient_limit:continue
        value=float(full[0]+center+(full[3]*max(-hinge[1],0.) if hinge is not None else 0.))
        if not z.min()-gradient_limit*d[0]-.05<=value<=z.max()+gradient_limit*d[0]+.05:continue
        if np.quantile(np.abs(design@full+center-z),.9)>residual_limit:continue
        results.append((score,value,design.shape[1],err))
    return min(results) if results else None


def complete_from_surface(grid,footprint,surface,ground,*,max_points=50_000,
                          min_coverage=.75,max_gap_m=.75,max_step_slope=2.5,
                          adaptive_foundation=False,adaptive_roof_edges=False,native_support_cell=None):
    z=np.asarray(surface,dtype=float);g=np.asarray(ground,dtype=float)
    if z.shape!=grid.shape or g.shape!=grid.shape:raise ValueError("unaligned completion arrays")
    if not np.isfinite([min_coverage,max_gap_m,max_step_slope]).all() or not 0<min_coverage<=1 or min(max_gap_m,max_step_slope)<=0:
        raise ValueError("invalid completion parameters")
    report={"status":"unresolved","authority":"single-source-roof-inferred-walls-preview-only",
            "max_gap_m":max_gap_m,"min_coverage":min_coverage}
    def reject(reason,**extra):return {**report,"reason":reason,**extra}
    # Work in building-local metres for topology and plane fits.
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    poly=translate(footprint,xoff=-origin[0],yoff=-origin[1])
    west,south,east,north=footprint.bounds
    c0=max(0,int(np.floor((west-grid.west)/grid.cell))-6);c1=min(grid.width,int(np.ceil((east-grid.west)/grid.cell))+6)
    r0=max(0,int(np.floor((grid.north-north)/grid.cell))-6);r1=min(grid.height,int(np.ceil((grid.north-south)/grid.cell))+6)
    if c1<=c0 or r1<=r0:return reject("outside-grid")
    rr,cc=np.mgrid[r0:r1,c0:c1]
    x=grid.west+(cc+.5)*grid.cell-origin[0];y=grid.north-(rr+.5)*grid.cell-origin[1]
    zg=g[r0:r1,c0:c1];zs=z[r0:r1,c0:c1]
    inside=contains_xy(poly,x,y)
    # Ground immediately outside the building only: do not use roof or
    # arbitrary ground points below the interior. Reject steep/nonplanar
    # foundations rather than pretending a flat base is observed.
    ring=poly.buffer(max(.6,2*grid.cell)).difference(poly)
    base_mask=contains_xy(ring,x,y)&np.isfinite(zg)
    bx=x[base_mask];by=y[base_mask];bz=zg[base_mask]
    if len(bz)<12:return reject("insufficient-perimeter-ground")
    a=np.column_stack((np.ones(len(bz)),bx,by));coef=robust_fit(a,bz)
    if coef is None:return reject("unresolved-ground-plane")
    error=np.abs(a@coef-bz);p95=float(np.quantile(error,.95))
    local_foundation=p95>.35 or np.linalg.norm(coef[1:])>.6
    if local_foundation and not adaptive_foundation:return reject("nonplanar-or-steep-ground",ground_p95_m=p95)
    # Require ground evidence distributed along the perimeter.
    bxy=np.column_stack((bx,by));btree=cKDTree(bxy)
    boundary=[]
    for ring in [poly.exterior,*poly.interiors]:
        p=np.asarray(ring.coords)
        for a,b in zip(p[:-1],p[1:]):
            n=max(1,int(np.ceil(np.linalg.norm(b-a)/grid.cell)))
            boundary.extend(a+(b-a)*t/n for t in range(n))
    boundary=np.asarray(boundary)
    if len(boundary)>max_points:return reject("boundary-budget")
    if np.max(btree.query(boundary,k=1)[0])>max(1.,3*grid.cell):
        return reject("perimeter-ground-gap")
    base=coef[0]+coef[1]*x+coef[2]*y
    ground_authority="robust-perimeter-plane-not-surveyed-foundation"
    if local_foundation:
        estimates=[local_boundary_height(q,bxy,bz,btree,radius=max(1.,3*grid.cell),gradient_limit=1.5,residual_limit=.35) for q in boundary]
        if any(v is None for v in estimates):return reject("unsupported-local-foundation",ground_p95_m=p95)
        heights=np.asarray([v[1] for v in estimates])
        try: foundation=LinearNDInterpolator(boundary,heights)
        except QhullError:return reject("foundation-triangulation-failed")
        base=foundation(x,y)
        if not np.isfinite(base[inside]).all():return reject("incomplete-local-foundation")
        ground_authority="locally-estimated-perimeter-interpolated-floor-not-surveyed"
        report.update(foundation_boundary_samples=len(boundary),foundation_height_range_m=float(np.ptp(heights)),
                      foundation_holdout_p90_max_m=max(v[3] for v in estimates))
    mask=inside&np.isfinite(zs)&(zs-base>1.8)&(zs-base<100)
    coverage=float(mask.sum()/max(1,inside.sum()))
    report.update(coverage=coverage,ground_p95_m=p95,ground_samples=len(bz),
                  ground_authority=ground_authority)
    if native_support_cell is not None:
        from .reconstruction_native_roof import native_roof_support
        support=native_roof_support(x,y,inside,mask,zs,max(grid.cell,float(native_support_cell)),
                                    footprint=poly,min_coverage=min_coverage,max_gap_m=max_gap_m)
        report["native_support"]=support
        if support["status"]!="validated":return reject(support["reason"])
        # Groundlike measured cells cannot be silently reinterpreted as
        # missing roof. Assess them separately from absent fine cells.
        observed=inside&np.isfinite(zs)&np.isfinite(base)
        low=observed&((zs-base)<=1.8)
        low_fraction=float(low.sum()/max(1,observed.sum()))
        report["observed_low_fraction"]=low_fraction
        if low_fraction>.10:return reject("incompatible-low-surface-evidence")
        report["authority"]="native-support-validated-roof-tin-inferred-walls-preview-only"
    elif coverage<min_coverage or mask.sum()<20:return reject("insufficient-roof-coverage")
    p=np.column_stack((x[mask],y[mask]));h=zs[mask]
    if len(p)+len(boundary)>max_points:return reject("roof-point-budget")
    tree=cKDTree(p)
    d,idx=tree.query(boundary,k=min(12,len(p)))
    gap=d[:,0]>max_gap_m
    report["roof_boundary_diagnostics"]={"samples":len(boundary),"unsupported_samples":int(gap.sum()),
        "distance_p50_m":float(np.median(d[:,0])),"distance_p90_m":float(np.quantile(d[:,0],.9)),
        "max_distance_m":float(np.max(d[:,0])),
        "unsupported_locations":[{"xy":(boundary[i]+origin).tolist(),"nearest_observation_m":float(d[i,0])} for i in np.flatnonzero(gap)[::max(1,int(np.ceil(gap.sum()/256)))]]}
    if gap.any():return reject("roof-boundary-gap",max_boundary_gap_m=float(np.max(d[:,0])))
    # Local plane at each boundary point, evaluated only within the bounded
    # nearest-source distance. Reject unstable extrapolation, e.g. eaves
    # with mixed ground/roof points. Interior samples retain their exact Z.
    bh=[];adaptive_edge_count=0
    for q,dist,ids in zip(boundary,d,idx):
        keep=dist<=max(max_gap_m,grid.cell*3)
        pp=p[ids[keep]]-q;hh=h[ids[keep]]
        a=np.column_stack((np.ones(len(hh)),pp));fit=robust_fit(a,hh) if len(hh)>=5 else None
        if fit is None or np.linalg.norm(fit[1:])>max_step_slope or np.quantile(np.abs(a@fit-hh),.9)>.35:
            alt=local_boundary_height(q,p,h,tree,radius=max_gap_m,gradient_limit=max_step_slope,residual_limit=.35,piecewise=True) if adaptive_roof_edges else None
            if alt is None:return reject("unstable-boundary-height" if len(hh)>=4 else "insufficient-local-boundary-support",
                failed_boundary_xy=(q+origin).tolist(),nearest_observation_m=float(dist[0]),local_roof_samples=len(hh))
            bh.append(alt[1]);adaptive_edge_count+=1
        else:bh.append(float(fit[0]))
    xy=np.vstack((p,boundary));zz=np.r_[h,bh]
    # Boundary and cell-centre coordinates can coincide to machine epsilon.
    # Prefer actual source sample; only round for deduplication key.
    _,keep=np.unique(np.round(xy,8),axis=0,return_index=True)
    keep=np.sort(keep);xy=xy[keep];zz=zz[keep]
    try:t=Delaunay(xy).simplices
    except QhullError:return reject("triangulation-failed")
    pts=xy[t];tri=polygons(pts)
    # Delaunay is unconstrained; enforce the footprint and reject if its
    # concavities/holes cannot be covered exactly by this triangulation.
    valid=covers(poly.buffer(1e-8),tri)&(area(tri)>1e-10)
    t=t[valid];pts=xy[t]
    if not len(t):return reject("no-interior-triangles")
    edges=np.linalg.norm(pts-np.roll(pts,1,axis=1),axis=2)
    dz=np.abs(zz[t]-np.roll(zz[t],1,axis=1))
    if np.any(edges>2*max_gap_m+1e-8):return reject("unsupported-interior-gap")
    if np.any(dz>max_step_slope*edges+.2):return reject("unresolved-roof-discontinuity")
    # A long thin triangle can hide a gap despite all vertices supported.
    centers=pts.mean(axis=1)
    if np.max(tree.query(centers,k=1)[0])>max_gap_m:return reject("unsupported-interior-center")
    signed=(pts[:,1,0]-pts[:,0,0])*(pts[:,2,1]-pts[:,0,1])-(pts[:,1,1]-pts[:,0,1])*(pts[:,2,0]-pts[:,0,0])
    footprint_coverage=float(np.abs(signed).sum()/2/poly.area)
    if abs(footprint_coverage-1)>1e-6:return reject("incomplete-footprint-triangulation",footprint_coverage=footprint_coverage)
    t[signed<0]=t[signed<0][:,[0,2,1]]
    xyz=np.column_stack((xy+origin,zz))
    roof=xyz[t].tolist()
    def ground_at(x,y):
        q=np.array([x-origin[0],y-origin[1]])
        if not local_foundation:return float(coef[0]+coef[1]*q[0]+coef[2]*q[1])
        value=float(foundation(q)[0])
        if not np.isfinite(value):
            # Rounding in shell indexing can move exact perimeter vertices
            # by sub-micrometres. Only recover a matching perimeter sample.
            delta=np.linalg.norm(boundary-q,axis=1);idx=int(np.argmin(delta))
            if delta[idx]<=1e-6:return float(heights[idx])
        return value
    shell=closed_building_shell(roof,ground_at)
    if shell["status"]!="candidate":return reject("shell-"+shell["status"])
    shell["authority"]="single-source-roof-surface-interpolated-boundary-inferred-wall-floor" if native_support_cell is None else "native-support-validated-roof-tin-inferred-boundary-wall-floor"
    return {**report,"status":"preview-candidate","source_samples":len(p),"boundary_samples":len(boundary),
            "footprint_coverage":footprint_coverage,"roof_triangles":len(t),"adaptive_roof_edge_samples":adaptive_edge_count,"shell":shell}
