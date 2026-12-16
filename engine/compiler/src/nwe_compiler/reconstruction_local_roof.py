"""Experimental native support-bin TIN, without global roof-family fitting.

Fixed spatial holdout validates the entire local interpolation procedure,
including boundary estimates. Never fills unsupported holes or treats a
photo-derived height mesh as independently surveyed construction geometry.
"""
import numpy as np
from scipy.spatial import Delaunay, cKDTree, QhullError
from shapely import contains_xy, polygons, covers, area, points, distance
from shapely.affinity import translate
from shapely.geometry import Polygon
from .reconstruction_roof import closed_building_shell, robust_fit
from .reconstruction_completion import local_boundary_height


def _mesh(poly,p,h,boundary,cell,*,raw_support=None):
    """Build a locally supported roof, or return a reason, without test data."""
    tree=cKDTree(p)
    support_tree=tree if raw_support is None else cKDTree(raw_support)
    if support_tree.query(boundary)[0].max()>.75:
        return None,"local-tin-boundary-gap"
    bh=[]
    # Independent local boundary estimates; radius only controls the fit,
    # not the allowable distance to actual observations.
    radius=min(1.5,max(.9,3*cell))
    for q in boundary:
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
            if alternative is None:return None,"local-tin-unstable-boundary"
            bh.append(alternative[1])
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


def local_native_roof_preview(grid,footprint,surface,ground,raw,*,support_cell,ground_at):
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
    if full_gap.max()>.75:return reject("local-tin-observed-boundary-gap")
    if test.sum()<8 or (~test).sum()<32:return reject("local-tin-insufficient-holdout")
    train_gap=cKDTree(p[~raw_test]).query(boundary)[0]
    report["holdout_raw_boundary_max_gap_m"]=float(train_gap.max())
    heldout,why=_mesh(poly,binned[~test],heights[~test],boundary,cell,raw_support=p[~raw_test])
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
    final,why=_mesh(poly,binned,heights,boundary,cell,raw_support=p)
    if final is None:return reject(why)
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
