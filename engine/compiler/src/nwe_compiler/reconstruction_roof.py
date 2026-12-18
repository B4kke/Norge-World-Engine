"""Robust roof inference from classified/aligned absolute-height observations.

Model selection is spatially held out; geometry is explicitly inferred.
No source-backed claim for walls, ridge or roof type.
"""
from __future__ import annotations
import numpy as np
from shapely.geometry import Polygon, LineString
from shapely.ops import split
from shapely import constrained_delaunay_triangles

def robust_fit(a,z,iterations=8):
    if len(z)<a.shape[1]+2 or np.linalg.matrix_rank(a)<a.shape[1]:
        return None
    w=np.ones(len(z))
    for _ in range(iterations):
        coef=np.linalg.lstsq(a*w[:,None],z*w,rcond=None)[0]
        residual=z-a@coef
        scale=max(.06,1.4826*np.median(np.abs(residual-np.median(residual))))
        w=np.sqrt(np.minimum(1,1.5*scale/np.maximum(np.abs(residual),1e-9)))
    return coef

def fit_roof(xyz, footprint, *, max_rmse=.35, min_coverage=.55, cell=.5):
    xyz=np.asarray(xyz,dtype=float)
    if xyz.ndim!=2 or xyz.shape[1]!=3 or not isinstance(footprint,Polygon) or not footprint.is_valid or footprint.is_empty:
        raise ValueError("invalid roof inputs")
    if cell<=0: raise ValueError("cell must be positive")
    from shapely import contains_xy
    xyz=xyz[np.isfinite(xyz).all(axis=1)]
    xyz=xyz[contains_xy(footprint,xyz[:,0],xyz[:,1])]
    # Equal-area bins stop dense strips from dominating the fit.
    if len(xyz)<20: return {"status":"insufficient-points"}
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    bins=np.floor((xyz[:,:2]-origin)/cell).astype(np.int64)
    order=np.lexsort((xyz[:,2],bins[:,1],bins[:,0]))
    xyz,bins=xyz[order],bins[order]
    _,starts,counts=np.unique(bins,axis=0,return_index=True,return_counts=True)
    samples=np.array([np.median(xyz[i:i+n],axis=0) for i,n in zip(starts,counts)])
    coverage=min(1,len(samples)*cell*cell/footprint.area)
    if len(samples)>100_000: return {'status':'roof-cell-budget-exceeded','cells':len(samples),'coverage':float(coverage)}
    if len(samples)<20 or coverage<min_coverage:
        return {"status":"insufficient-coverage","coverage":float(coverage),"cells":len(samples)}
    xy=samples[:,:2]-origin
    z=samples[:,2]; z0=float(np.median(z)); z=z-z0
    # Hold out spatially distributed cells, not duplicate raw points.
    tile=np.floor(xy/cell).astype(int)
    # Model search and final evaluation use distinct spatial cells.
    fold=(tile[:,0]+2*tile[:,1])%7
    test=fold==0
    validation=fold==1
    train=~(test|validation)
    if min(test.sum(),validation.sum())<5 or train.sum()<12: return {"status":"insufficient-holdout"}
    def evaluate(kind,a,params,penalty):
        c=robust_fit(a[train],z[train])
        if c is None: return None
        residual=z[validation]-a[validation]@c
        rmse=float(np.sqrt(np.mean(residual**2)))
        if kind=="gable" and not (.08<=-c[1]<=2 and .08<=-c[2]<=2): return None
        if kind=="plane" and np.hypot(c[1],c[2])>2: return None
        if kind in ('hip','pyramid') and not .08<=c[1]<=2: return None
        return (rmse+penalty,rmse,kind,a,params)
    # Keep only the best design matrix. Strict comparison preserves the
    # original min() first-winner tie break without retaining all matrices.
    best=None
    def consider(candidate):
        nonlocal best
        if candidate is not None and (best is None or candidate[0]<best[0]):
            best=candidate
    plane=np.column_stack((np.ones(len(xy)),xy))
    for kind,a,penalty in [("flat",plane[:,:1],0),("plane",plane,.035)]:
        v=evaluate(kind,a,{},penalty)
        consider(v)
    # Search a continuous two-slope hinge; allows offset/asymmetric ridges.
    for angle in range(0,180,5):
        theta=np.deg2rad(angle); normal=np.array([np.cos(theta),np.sin(theta)])
        u=xy@normal
        for ridge in np.quantile(u[train],[.30,.40,.50,.60,.70]):
            t=u-ridge
            if min(np.sum(t[train]<0),np.sum(t[train]>0))<7: continue
            a=np.column_stack((np.ones(len(t)),np.maximum(t,0),np.maximum(-t,0)))
            v=evaluate("gable",a,{"normal":normal.tolist(),"ridge_offset":float(ridge)},.075)
            consider(v)
    # Hip and pyramid: lower envelope of four roof planes derived from
    # an oriented rectangular footprint. Vary end-vs-side pitch ratio.
    rect=footprint.minimum_rotated_rectangle
    if footprint.area/rect.area>=.88:
        ring=np.asarray(rect.exterior.coords)[:4]-origin
        ab=ring[1]-ring[0]; bc=ring[2]-ring[1]
        if np.linalg.norm(bc)>np.linalg.norm(ab): ab,bc=bc,ab
        u=ab/np.linalg.norm(ab); v=np.array([-u[1],u[0]])
        uu=ring@u; vv=ring@v
        # inward edge-distance planes in local coordinates
        for ratio in [.6,.8,1.,1.25,1.6,2.]:
            planes=np.array([[-uu.min()*ratio,*(u*ratio)],
                             [uu.max()*ratio,*(-u*ratio)],
                             [-vv.min(),*v],[vv.max(),*(-v)]])
            d=plane@planes.T
            active=np.argmin(d,axis=1)
            if min(np.bincount(active[train],minlength=4))<5: continue
            a=np.column_stack((np.ones(len(xy)),np.min(d,axis=1)))
            ridge_length=(uu.max()-uu.min())-(vv.max()-vv.min())/ratio
            kind="pyramid" if abs(ridge_length)<cell else "hip"
            vfit=evaluate(kind,a,{"planes":planes.tolist()},.09)
            consider(vfit)
    if best is None: return {"status":"unresolved"}
    _,selection_rmse,kind,a,params=best
    validation_coef=robust_fit(a[~test],z[~test])
    if validation_coef is None: return {'status':'unresolved'}
    rmse=float(np.sqrt(np.mean((z[test]-a[test]@validation_coef)**2)))
    coef=robust_fit(a,z)
    if coef is None: return {'status':'unresolved'}
    residual=z-a@coef
    inlier=float(np.mean(np.abs(residual)<=max(.2,max_rmse*1.5)))
    # Try richer continuous envelopes only when a simple model is poor.
    # Decide whether to use the richer model from validation, not test error.
    if selection_rmse>max_rmse*.65:
        from .reconstruction_composite import fit_composite
        composite=fit_composite(xy,z,train,validation,test,max_rmse=max_rmse)
        if composite and composite["selection_rmse_m"]+.10<selection_rmse:
            if not composite["holdout_accepted"]:
                return {"status":"complex-or-unsupported","coverage":float(coverage),
                        "holdout_rmse_m":composite["holdout_rmse_m"],"inlier_fraction":composite["inlier_fraction"]}
            return {"status":"inferred","origin":origin.tolist(),"z_origin":z0,
                    "coverage":float(coverage),"cells":len(samples),"holdout_cells":int(test.sum()),
                    "authority":"inferred-not-surveyed",**composite}
    if rmse>max_rmse or inlier<.8:
        return {"status":"complex-or-unsupported","holdout_rmse_m":rmse,"coverage":coverage,"inlier_fraction":inlier}
    return {"status":"inferred","kind":kind,"origin":origin.tolist(),"z_origin":z0,
            "coefficients":coef.tolist(),**params,"holdout_rmse_m":rmse,"selection_rmse_m":selection_rmse,"holdout_cells":int(test.sum()),
            "coverage":float(coverage),"inlier_fraction":inlier,"cells":len(samples),
            "authority":"inferred-not-surveyed"}

def height_at(model,x,y):
    xy=np.array([x,y])-model["origin"]; c=model["coefficients"]
    if model["kind"]=="flat": v=c[0]
    elif model["kind"]=="plane": v=c[0]+c[1]*xy[0]+c[2]*xy[1]
    elif model["kind"] in ("cross-gable","cross-valley"):
        from .reconstruction_composite import envelope_values
        v=envelope_values(np.array([[1,*xy]]),model["planes"],model["kind"])[0]
    elif model["kind"] in ("hip","pyramid"):
        v=c[0]+c[1]*min(np.array([1,*xy])@np.asarray(model["planes"]).T)
    else:
        u=xy@model["normal"]-model["ridge_offset"]
        v=c[0]+c[1]*max(u,0)+c[2]*max(-u,0)
    return float(model["z_origin"]+v)

def roof_facets(model, footprint):
    """Constrained triangulation, split at the fitted ridge; preserves holes."""
    if model["status"]!="inferred": return []
    # Perform topology operations in local metric coordinates, not large UTM values.
    from shapely.affinity import translate
    origin=np.asarray(model['origin'])
    footprint=translate(footprint,xoff=-origin[0],yoff=-origin[1])
    parts=[footprint]
    if model["kind"]=="gable":
        normal=np.array(model["normal"]); tangent=np.array([-normal[1],normal[0]])
        center=normal*model["ridge_offset"]
        extent=4*np.hypot(footprint.bounds[2]-footprint.bounds[0],footprint.bounds[3]-footprint.bounds[1])
        parts=list(split(footprint,LineString([center-tangent*extent,center+tangent*extent])).geoms)
    if model["kind"] in ("hip","pyramid","cross-gable","cross-valley"):
        # Split by every pairwise plane intersection so no triangle crosses
        # a ridge or hip. Extra subdivisions are geometrically harmless.
        planes=np.asarray(model["planes"])
        extent=8*np.hypot(footprint.bounds[2]-footprint.bounds[0],footprint.bounds[3]-footprint.bounds[1])
        for i in range(len(planes)):
            for j in range(i+1,len(planes)):
                diff=planes[i]-planes[j]; normal=diff[1:]; norm=np.linalg.norm(normal)
                if norm<1e-9: continue
                center=-normal*diff[0]/norm**2
                tangent=np.array([-normal[1],normal[0]])/norm
                line=LineString([center-tangent*extent,center+tangent*extent])
                parts=[p for part in parts for p in split(part,line).geoms if p.area>1e-9]
    triangles=[]
    for part in parts:
        for tri in constrained_delaunay_triangles(part).geoms:
            if tri.area<=1e-9: continue
            ring=list(tri.exterior.coords)[:3]
            # CCW from above, independent of Shapely ring convention.
            a,b=np.subtract(ring[1],ring[0]),np.subtract(ring[2],ring[0])
            if a[0]*b[1]-a[1]*b[0]<0:
                ring.reverse()
            triangles.append([[float(x+origin[0]),float(y+origin[1]),height_at(model,x+origin[0],y+origin[1])] for x,y in ring])
    return triangles


def closed_building_shell(triangles, ground_at):
    """Derive a watertight triangular shell or reject it.

    Roof vertices are inferred, wall and floor construction is illustrative.
    Ground sampler must return valid absolute heights at every vertex.
    """
    if not triangles: return {"status":"no-roof"}
    vertices=[]; keys={}; faces=[]; edges={}
    def index(p):
        key=tuple(round(float(v),7) for v in p)
        if key not in keys: keys[key]=len(vertices);vertices.append(list(key))
        return keys[key]
    for tri in triangles:
        ids=[index(p) for p in tri]
        if len(set(ids))!=3: return {"status":"degenerate-roof"}
        faces.append(ids)
        for a,b in zip(ids,ids[1:]+ids[:1]):
            key=tuple(sorted((a,b)));edges.setdefault(key,[]).append((a,b))
    if any(len(e)>2 or (len(e)==2 and e[0]!=e[1][::-1]) for e in edges.values()):
        return {"status":"non-manifold-roof"}
    roof_count=len(vertices); roof_faces=list(faces)
    for x,y,z in list(vertices):
        g=ground_at(x,y)
        if g is None or not np.isfinite(g) or z-g<1:
            return {"status":"unresolved-ground-at-shell"}
        vertices.append([x,y,round(float(g),7)])
    for face in roof_faces:
        faces.append([i+roof_count for i in reversed(face)])
    for e in edges.values():
        if len(e)==1:
            a,b=e[0];faces.extend([[b,a,a+roof_count],[b,a+roof_count,b+roof_count]])
    # Every edge must occur exactly twice, in opposite directions.
    check={}
    for face in faces:
        for a,b in zip(face,face[1:]+face[:1]):
            check.setdefault(tuple(sorted((a,b))),[]).append((a,b))
    if any(len(e)!=2 or e[0]!=e[1][::-1] for e in check.values()):
        return {"status":"non-manifold-shell"}
    return {"status":"candidate","vertices":vertices,"triangles":faces,
            "roof_triangle_count":len(roof_faces),"authority":"inferred-roof-illustrative-wall-and-floor"}
