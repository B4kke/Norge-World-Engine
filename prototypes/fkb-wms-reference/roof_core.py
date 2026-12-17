"""Photo-first roof-core hypotheses, not surveyed outlines or walls."""
import numpy as np
from shapely import contains_xy, distance, points

def fit(a,z):
    if len(z)<a.shape[1]+4 or np.linalg.matrix_rank(a)!=a.shape[1]:return None
    w=np.ones(len(z))
    for _ in range(6):
        c=np.linalg.lstsq(a*w[:,None],z*w,rcond=None)[0]
        w=np.sqrt(np.minimum(1.,.15/np.maximum(abs(z-a@c),1e-9)))
    return c

def metrics(r):
    if not len(r):return None
    return {'n':len(r),'rmse_m':float(np.sqrt(np.mean(r*r))),'p90_m':float(np.quantile(abs(r),.9)),'inlier_fraction':float(np.mean(abs(r)<=.35))}

def design(x,n=None,o=0.):
    if n is None:return np.column_stack((np.ones(len(x)),x))
    u=x@n-o;v=x@np.array([-n[1],n[0]])
    return np.column_stack((np.ones(len(x)),np.maximum(u,0),np.maximum(-u,0),v))

def core_hypothesis(raw,poly,cell=.2):
    raw=np.asarray(raw,float)
    if raw.ndim!=2 or raw.shape[1]!=3 or not np.isfinite(raw).all():raise ValueError('invalid XYZ')
    if not .15<=cell<=.5 or not poly.is_valid or poly.is_empty or poly.geom_type!='Polygon':raise ValueError('invalid domain')
    raw=raw[contains_xy(poly,raw[:,0],raw[:,1])]
    report={'status':'unresolved','authority':'roof-core-hypothesis-only','raw_count':len(raw),'geometry_admitted':False}
    if not 40<=len(raw)<=25000:return report,None
    origin=np.array(poly.centroid.coords[0]);xy=raw[:,:2]-origin
    dist=distance(points(raw[:,:2]),poly.boundary)
    # Core membership is XY-only and fixed before fitting; no removal of high/low residuals from validation.
    inset=.8;core=dist>=inset
    keys=np.floor(xy/cell+1e-8).astype(int);fold=(keys[:,0]+2*keys[:,1])%7
    train=core&(fold>1);val=core&(fold==1);test=core&(fold==0)
    report.update(inset_m=inset,core_count=int(core.sum()))
    if train.sum()<24 or min(val.sum(),test.sum())<8:return {**report,'reason':'insufficient-core-folds'},None
    z0=float(np.median(raw[train,2]));z=raw[:,2]-z0
    best=None
    def consider(n,o):
        nonlocal best
        a=design(xy,n,o)
        if n is not None:
            u=xy@n-o
            if min((train&(u<0)).sum(),(train&(u>=0)).sum())<12:return
        c=fit(a[train],z[train])
        if c is None:return
        if n is None:
            if np.linalg.norm(c[1:])>2.5:return
        elif max(c[1],c[2])>-.05 or max(np.hypot(c[1],c[3]),np.hypot(c[2],c[3]))>2.5:return
        m=metrics(a[val]@c-z[val]);s=m['rmse_m']+(.035 if n is not None else 0.)
        if best is None or s<best[0]:best=(s,n,o,a)
    consider(None,0.)
    for deg in range(0,180,5):
        n=np.array([np.cos(np.deg2rad(deg)),np.sin(np.deg2rad(deg))]);u=xy@n
        for o in np.quantile(u[train],np.linspace(.25,.75,11)):consider(n,float(o))
    if best is None:return {**report,'reason':'no-supported-model'},None
    _,n,o,a=best;c=fit(a[core&~test],z[core&~test])
    if c is None:return {**report,'reason':'unsupported-final-fit'},None
    if (n is None and np.linalg.norm(c[1:])>2.5) or (n is not None and (max(c[1],c[2])>-.05 or max(np.hypot(c[1],c[3]),np.hypot(c[2],c[3]))>2.5)):
        return {**report,'reason':'unsupported-final-gradient'},None
    res=z-a@c
    m=metrics(res[test]);overall=metrics(res[core]);boundary=~core
    report.update(kind='plane' if n is None else 'gable',holdout=m,all_core=overall,
        boundary=metrics(res[boundary]),all_raw=metrics(res),
        edge_below_fraction=float(np.mean(boundary&(res<-.35))),edge_above_fraction=float(np.mean(boundary&(res>.35))),
        interior_unexplained_fraction=float(np.mean(core&(abs(res)>.35))),
        normal=None if n is None else n.tolist(),ridge_offset_m=float(o),coefficients=c.tolist(),origin_xy=origin.tolist(),z_origin_m=z0)
    # Audit each side separately, not only pooled. A hypothesis is never a complete roof.
    parts=[np.ones(len(raw),bool)] if n is None else [xy@n<o,xy@n>=o]
    sides=[metrics(res[test&p]) for p in parts]
    report['holdout_regions']=sides
    if m['rmse_m']<=.35 and m['p90_m']<=.35 and overall['p90_m']<=.35 and all(s and s['n']>=5 and s['rmse_m']<=.35 and s['p90_m']<=.35 for s in sides):report['status']='validated-core-hypothesis'
    else:report['reason']='core-holdout-or-region-disagreement'
    return report,(raw,res)

def supported_faces(v,t,poly,model):
    """Keep exact observed triangles supported by a frozen core hypothesis.

    This is a diagnostic residual mask, not independent roof classification.
    No new triangle, vertex, roof outline or facade is created.
    """
    from shapely import polygons,area,intersection
    if model['status']!='validated-core-hypothesis':return np.empty((0,3),int),{'status':'no-validated-core'}
    n=model['normal'];n=None if n is None else np.asarray(n)
    xy=v[:,:2]-model['origin_xy'];z=design(xy,n,model['ridge_offset_m'])@model['coefficients']+model['z_origin_m']
    residual=v[:,2]-z
    keep=(np.abs(residual[t])<=.35).all(axis=1)
    # Require the same observed patch to be inside the original or bounded
    # attributed margin. Input already comes from exact patch extraction.
    sel=t[keep];geoms=polygons(v[sel,:2])
    return sel,{'status':'model-supported-observed-faces','faces':len(sel),'rejected_faces':int((~keep).sum()),
                'footprint_projected_coverage':float(area(intersection(geoms,poly)).sum()/poly.area),
                'retained_vertex_p90_m':float(np.quantile(abs(residual[np.unique(sel)]),.9)) if len(sel) else None}
