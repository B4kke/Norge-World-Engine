"""Experimental compact roof-upstand hypotheses; no chimney classification.

Train-only positive residual components propose bounded rectangular top
surfaces. A disjoint spatial holdout evaluates the entire compound surface,
including both the primary roof and each upstand. Original samples are not
deleted from evidence, and no source grid is changed.
"""
from __future__ import annotations
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import box, Polygon
from .reconstruction_roof import fit_roof, height_at
from .reconstruction_structural_roof import structural_roof_preview

def spatial_bins(raw,origin,cell):
    keys=np.floor((raw[:,:2]-origin)/cell+1e-9).astype(np.int64)
    if not len(raw):return keys,np.empty((0,3)),keys
    order=np.lexsort((raw[:,2],keys[:,1],keys[:,0]))
    _,starts,counts=np.unique(keys[order],axis=0,return_index=True,return_counts=True)
    return keys,np.array([np.median(raw[order[i:i+n]],axis=0) for i,n in zip(starts,counts)]),keys[order[starts]]

def detail_membership(xy,details):
    ids=np.full(len(xy),-1,dtype=int)
    for i,d in enumerate(details):
        if "local_bounds_m" in d:
            q=(xy-np.asarray(d["frame_origin_xy_m"]))@np.asarray(d["frame_basis"])
            w,s,e,n=d["local_bounds_m"]
        else:
            q=xy;w,s,e,n=d["bounds_xy_m"]
        take=(q[:,0]>=w)&(q[:,0]<e)&(q[:,1]>=s)&(q[:,1]<n)
        if np.any(take&(ids>=0)):raise ValueError("overlapping detail hypotheses")
        ids[take]=i
    return ids

def compound_heights(base,xy,details):
    z=np.array([base(x,y) for x,y in xy],float)
    ids=detail_membership(xy,details)
    for i,d in enumerate(details):z[ids==i]=d["top_z_m"]
    return z

def propose_details(train,footprint,base,origin,cell,*,diagnostics=None):
    raw_keys,samples,keys=spatial_bins(train,origin,cell)
    diag=diagnostics if diagnostics is not None else {}
    diag.update(training_points=len(train),training_bins=len(samples),rejected_components={})
    def rejected(reason):
        counts=diag['rejected_components'];counts[reason]=counts.get(reason,0)+1
    if len(samples)<16:
        diag['proposal_stop']='insufficient-training-bins';return []
    z=np.array([base(x,y) for x,y in samples[:,:2]],float)
    high=np.isfinite(z)&(samples[:,2]-z>=.55)&(samples[:,2]-z<=4.)
    # Compare native positive returns with median-bin evidence, without
    # changing proposals or letting training observations enter the holdout.
    if diagnostics is not None:
        # Singleton bins and identical XY already have an exact base
        # evaluation. Only differing XY need extra shell/plane queries.
        _,inverse=np.unique(raw_keys,axis=0,return_inverse=True)
        raw_z=z[inverse].copy()
        different=np.any(train[:,:2]!=samples[inverse,:2],axis=1)
        if different.any():
            raw_z[different]=np.array([base(x,y) for x,y in train[different,:2]],float)
        raw_high=np.isfinite(raw_z)&(train[:,2]-raw_z>=.55)&(train[:,2]-raw_z<=4.)
        positive_keys={tuple(k) for k in raw_keys[raw_high]}
        median_keys={tuple(k) for k in keys[high]}
        diag.update(raw_positive_points=int(raw_high.sum()),raw_positive_bins=len(positive_keys),
                    median_positive_bins=len(median_keys),positive_bins_lost_to_median=len(positive_keys-median_keys))
    points={tuple(k):p for k,p in zip(keys[high],samples[high])}
    remaining=set(points);details=[]
    if len(remaining)>2000:
        diag['proposal_stop']='positive-bin-budget';return []
    while remaining:
        root=min(remaining);remaining.remove(root);stack=[root];group=[root]
        while stack:
            x,y=stack.pop()
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    k=(x+dx,y+dy)
                    if k in remaining:
                        remaining.remove(k);stack.append(k);group.append(k)
        if len(group)<4:rejected('too-few-component-bins');continue
        k=np.array(group);lo=k.min(axis=0);hi=k.max(axis=0)+1
        span=(hi-lo)*cell;area=float(np.prod(span))
        if np.min(span)<.3 or np.max(span)>2. or area>4. or area>.08*footprint.area:rejected('component-size');continue
        if len(group)/np.prod(hi-lo)<.55:rejected('component-fill');continue
        bounds=[*(origin+lo*cell),*(origin+hi*cell)]
        poly=box(*bounds)
        if not footprint.buffer(-.15).covers(poly):rejected('footprint-margin');continue
        top=float(np.median([points[a][2] for a in group]))
        p90=float(np.quantile([abs(points[a][2]-top) for a in group],.9))
        if p90>.25:rejected('top-nonplanar');continue
        corners=list(poly.exterior.coords)[:-1]
        bases=np.array([base(x,y) for x,y in corners],float)
        if not np.isfinite(bases).all() or np.min(top-bases)<.5 or np.max(top-bases)>4.:rejected('base-clearance');continue
        # Surrounding main-roof observations must exist on each side.
        w,s,e,n=bounds
        side=np.array([[(w+e)/2,s-cell],[(w+e)/2,n+cell],[w-cell,(s+n)/2],[e+cell,(s+n)/2]])
        low=samples[np.isfinite(z)&(np.abs(samples[:,2]-z)<=.35)]
        if len(low)<12 or np.any(cKDTree(low[:,:2]).query(side)[0]>max(.5,1.5*cell)):rejected('surrounding-roof-support');continue
        if any(poly.intersects(box(*d["bounds_xy_m"])) for d in details):rejected('overlapping-component');continue
        details.append({"bounds_xy_m":[float(v) for v in bounds],"top_z_m":top,
                        "training_support_bins":len(group),"training_top_p90_m":p90,
                        "class":"unknown-compact-roof-upstand"})
        if len(details)>8:
            diag['proposal_stop']='component-count-budget';return []
    if sum(box(*d["bounds_xy_m"]).area for d in details)>.12*footprint.area:
        diag['proposal_stop']='total-component-area-budget';return []
    diag['proposed_components']=len(details)
    return details


def footprint_frame(footprint):
    """One deterministic direction from the footprint, not from holdout Z."""
    rect=footprint.minimum_rotated_rectangle
    if not isinstance(rect,Polygon) or rect.area<=0:return None
    ring=np.asarray(rect.exterior.coords)[:4]
    edges=np.roll(ring,-1,axis=0)-ring
    lengths=np.linalg.norm(edges,axis=1)
    if np.min(lengths)<1e-8:return None
    # The rectangle axes are equivalent modulo 90 degrees. Canonicalize
    # sign and axis order; no choosing orientation from test residuals.
    angles=np.mod(np.arctan2(edges[:,1],edges[:,0]),np.pi/2)
    angle=float(angles[np.argmax(lengths)])
    if min(angle,np.pi/2-angle)<np.deg2rad(5):return None
    u=np.array([np.cos(angle),np.sin(angle)])
    basis=np.column_stack((u,[-u[1],u[0]]))
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    return origin,basis


def propose_oriented_details(train,footprint,base,cell,*,diagnostics=None):
    """Use the footprint-aligned frame only for proposal geometry.

    The original world-coordinate outer spatial split remains untouched.
    No transformation or mutation of source data, CRS or output coordinates.
    """
    from shapely.affinity import affine_transform
    frame=footprint_frame(footprint)
    if frame is None:
        if diagnostics is not None:diagnostics['proposal_stop']='no-distinct-footprint-frame'
        return []
    origin,basis=frame
    shift=-origin@basis
    local_footprint=affine_transform(footprint,[basis[0,0],basis[1,0],
        basis[0,1],basis[1,1],shift[0],shift[1]])
    local_train=np.column_stack(((train[:,:2]-origin)@basis,train[:,2]))
    def local_base(x,y):
        q=np.array([x,y])@basis.T+origin
        return base(*q)
    proposals=propose_details(local_train,local_footprint,local_base,np.zeros(2),cell,diagnostics=diagnostics)
    details=[]
    for d in proposals:
        w,s,e,n=d["bounds_xy_m"]
        corners=np.array([[w,s],[e,s],[e,n],[w,n]])@basis.T+origin
        poly=Polygon(corners)
        if not footprint.buffer(-.15).covers(poly):
            if diagnostics is not None:diagnostics['proposal_stop']='world-footprint-margin'
            return []
        detail={k:v for k,v in d.items() if k!="bounds_xy_m"}
        detail.update(local_bounds_m=[w,s,e,n],frame_origin_xy_m=origin.tolist(),
            frame_basis=basis.tolist(),corners_xy_m=corners.tolist(),
            proposal_frame="footprint-aligned",bounds_xy_m=list(poly.bounds))
        details.append(detail)
    return details

def validate_compound(test,base,details,origin,cell):
    _,samples,keys=spatial_bins(test,origin,cell)
    if len(samples)<7:return None
    ids=detail_membership(samples[:,:2],details)
    error=samples[:,2]-compound_heights(base,samples[:,:2],details)
    if not np.isfinite(error).all():return None
    def score(mask):
        return {"bins":int(mask.sum()),"rmse_m":float(np.sqrt(np.mean(error[mask]**2)))} if mask.any() else {"bins":0,"rmse_m":None}
    roof=score(ids<0);parts=[score(ids==i) for i in range(len(details))]
    if roof["bins"]<5 or roof["rmse_m"]>.35:return None
    if any(p["bins"]<2 or p["rmse_m"]>.35 for p in parts):return None
    if np.sqrt(np.mean(error**2))>.35:return None
    return {"roof":roof,"details":parts,"all_rmse_m":float(np.sqrt(np.mean(error**2))),
            "split":"spatial-bin-mod5-held-out-before-proposal"}

def detail_geometry(shell,details):
    """Top and vertical sides, with base attached to one planar roof patch.

    Refuse a box crossing a nonplanar roof junction. No bottom faces,
    thickness, or collision admission. Geometry is an inferred envelope.
    """
    from .reconstruction_completed_facade import ShellHeightSampler
    try:sampler=ShellHeightSampler(shell)
    except (ValueError,np.linalg.LinAlgError):return None
    vertices=[];triangles=[]
    for d in details:
        w,s,e,n=d["bounds_xy_m"]
        corners=np.asarray(d.get("corners_xy_m",[[w,s],[e,s],[e,n],[w,n]]),float)
        poly=Polygon(corners)
        if not poly.is_valid or poly.area<=1e-8:return None
        z=np.array([sampler.roof_at(x,y) for x,y in corners],float)
        if not np.isfinite(z).all() or np.min(d["top_z_m"]-z)<.5:return None
        if "corners_xy_m" in d:
            matrix=np.stack((corners[1]-corners[0],corners[3]-corners[0]))
            if abs(np.linalg.det(matrix))<1e-8:return None
            slope=np.linalg.solve(matrix,[z[1]-z[0],z[3]-z[0]])
        else:slope=np.array([(z[1]-z[0])/(e-w),(z[3]-z[0])/(n-s)])
        # Inspect intersections with every roof triangle in local coordinates.
        from shapely.affinity import translate
        local=translate(poly,xoff=-sampler.origin[0],yoff=-sampler.origin[1])
        covered=0.
        for i in sampler.tree.query(local):
            part=local.intersection(sampler.polygons[i])
            if part.area<=1e-10:continue
            if not isinstance(part,Polygon):return None
            covered+=part.area
            for a,b in part.exterior.coords:
                q=np.array([a,b])+sampler.origin
                height=sampler.roof_at(*q)
                if height is None or abs(height-(z[0]+(q-corners[0])@slope))>1e-4:return None
        if abs(covered-poly.area)>1e-5*max(1.,poly.area):return None
        j=len(vertices)
        vertices.extend(np.column_stack((corners,z)).tolist())
        vertices.extend(np.column_stack((corners,np.full(4,d["top_z_m"]))).tolist())
        triangles.extend([[j+4,j+5,j+6],[j+4,j+6,j+7]])
        for a in range(4):
            b=(a+1)%4
            triangles.extend([[j+a,j+b,j+b+4],[j+a,j+b+4,j+a+4]])
    return {"vertices":vertices,"triangles":triangles}

def compact_upstand_preview(x,y,inside,surface,ground,footprint,raw,*,support_cell,ground_at,oriented=False,piecewise=False):
    report={"status":"unresolved","method":"compound-roof-upstand",
            "authority":"single-campaign-inferred-main-roof-and-unclassified-upstand"}
    def reject(reason):return {**report,"reason":reason}
    raw=np.asarray(raw,float)
    if raw.ndim!=2 or raw.shape[1]!=3 or not np.isfinite(raw).all():raise ValueError("invalid roof detail points")
    if len(raw)<50 or len(raw)>50_000:return reject("detail-point-budget")
    if not np.isfinite(support_cell) or support_cell<=0:raise ValueError("invalid detail support scale")
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    keys=np.floor((raw[:,:2]-origin)/support_cell+1e-9).astype(np.int64)
    holdout=(keys[:,0]+3*keys[:,1])%5==0
    train,test=raw[~holdout],raw[holdout]
    if len(train)<20 or len(test)<7:return reject("insufficient-compound-holdout")
    # Relaxed seed is a proposal ONLY. It is never exported or used as
    # the acceptance metric. Final base refit uses original thresholds.
    seed=fit_roof(train,footprint,cell=support_cell,max_rmse=.9,min_coverage=.4)
    if seed.get("status")!="inferred":return reject("no-detail-seed")
    seed_base=lambda a,b:height_at(seed,a,b)
    diag={};report['proposal_diagnostics']=diag
    details=(propose_oriented_details(train,footprint,seed_base,support_cell,diagnostics=diag) if oriented else
             propose_details(train,footprint,seed_base,origin,support_cell,diagnostics=diag))
    if not details:return reject("no-compact-positive-component")
    main=train[detail_membership(train[:,:2],details)<0]
    model=fit_roof(main,footprint,cell=support_cell)
    if model.get("status")!="inferred":return reject("detail-separated-main-fit-failed")
    base=lambda a,b:height_at(model,a,b)
    validation=validate_compound(test,base,details,origin,support_cell)
    if validation is None:return reject("compound-spatial-holdout-failed")
    report.update(detail_holdout=validation,detail_count=len(details))
    if oriented:report["proposal_frame"]="footprint-aligned"
    result=structural_roof_preview(x,y,inside,surface,ground,footprint,model,
        support_cell=support_cell,ground_at=ground_at,native_xyz=raw,detail_boxes=details)
    if result["status"]!="preview-candidate":return {**result,**report,"reason":result.get("reason")}
    geo=detail_geometry(result["shell"],details)
    attachment="planar"
    if geo is None and piecewise:
        from .reconstruction_roof_attachment import piecewise_upstand_geometry
        geo=piecewise_upstand_geometry(result["shell"],details)
        attachment="piecewise-roof"
    if geo is None:return reject("detail-base-not-planar-or-supported")
    return {**result,**report,"status":"preview-candidate","details":{
        "status":"candidate","authority":"inferred-compact-upstand-not-classified-chimney",
        "collision_policy":"presentation-only","components":details,"geometry":geo,
        "validation":validation,"proposal_diagnostics":diag,**({"attachment":attachment} if piecewise else {})}}

def existing_shell_upstands(shell,footprint,raw,*,support_cell,oriented=False,piecewise=False):
    """Do not change an already exported shell. Detail-only holdout."""
    from .reconstruction_completed_facade import ShellHeightSampler
    raw=np.asarray(raw,float)
    if len(raw)<50 or len(raw)>50_000:return {"status":"unresolved","reason":"detail-point-budget"}
    try:sampler=ShellHeightSampler(shell)
    except (ValueError,np.linalg.LinAlgError):return {"status":"unresolved","reason":"invalid-detail-shell"}
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    keys=np.floor((raw[:,:2]-origin)/support_cell+1e-9).astype(np.int64)
    holdout=(keys[:,0]+3*keys[:,1])%5==0
    diag={}
    def reject(reason):return {"status":"unresolved","reason":reason,"proposal_diagnostics":diag}
    details=(propose_oriented_details(raw[~holdout],footprint,sampler.roof_at,support_cell,diagnostics=diag) if oriented else
             propose_details(raw[~holdout],footprint,sampler.roof_at,origin,support_cell,diagnostics=diag))
    if not details:return reject("no-compact-positive-component")
    validation=validate_compound(raw[holdout],sampler.roof_at,details,origin,support_cell)
    if validation is None:return reject("compound-spatial-holdout-failed")
    geo=detail_geometry(shell,details)
    attachment="planar"
    if geo is None and piecewise:
        from .reconstruction_roof_attachment import piecewise_upstand_geometry
        geo=piecewise_upstand_geometry(shell,details)
        attachment="piecewise-roof"
    if geo is None:return reject("detail-base-not-planar-or-supported")
    return {"status":"candidate","authority":"inferred-compact-upstand-not-classified-chimney",
            "collision_policy":"presentation-only","components":details,"geometry":geo,
            "validation":validation,"proposal_diagnostics":diag,"validation_limit":"existing-base-shell-fit-not-independent-of-holdout",
            **({"attachment":attachment} if piecewise else {})}
