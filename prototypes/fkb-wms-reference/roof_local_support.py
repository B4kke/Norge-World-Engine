"""Fixed local support cells. No inferred mesh, no roof or facade semantics."""
import numpy as np
from scipy.spatial import cKDTree
from shapely import contains_xy, distance, points, polygons, area, intersection

def fit(a,z):
    if len(z)<12 or np.linalg.matrix_rank(a)<3 or np.linalg.cond(a)>100:return None
    w=np.ones(len(z))
    for _ in range(6):
        c=np.linalg.lstsq(a*w[:,None],z*w,rcond=None)[0]
        w=np.sqrt(np.minimum(1.,.15/np.maximum(abs(z-a@c),1e-9)))
    return c if np.linalg.norm(c[1:])<=2.5 else None

def metric(r):
    if not len(r):return None
    return {'n':len(r),'rmse_m':float(np.sqrt(np.mean(r*r))),'p90_m':float(np.quantile(abs(r),.9))}

def passes(m,n):return m is not None and m['n']>=n and m['rmse_m']<=.35 and m['p90_m']<=.35

def local_support(raw,v,t,poly,*,cell=.2,block=1.6):
    if not .15<=cell<=.5 or not 1.2<=block<=2.:raise ValueError('invalid scale')
    if not np.isfinite(raw).all() or not np.isfinite(v).all():raise ValueError('invalid XYZ')
    raw=raw[contains_xy(poly,raw[:,0],raw[:,1])]
    if not 40<=len(raw)<=25000:return np.zeros(len(t),bool),{'status':'point-budget'}
    origin=np.array(poly.centroid.coords[0]);xy=raw[:,:2]-origin
    core=distance(points(raw[:,:2]),poly.boundary)>=.8
    keys=np.floor(xy/cell+1e-8).astype(int);fold=(keys[:,0]+2*keys[:,1])%7
    # Both non-training folds participate in acceptance.
    train=core&(fold>1);val=core&(fold==1);accept=core&(fold==0)
    bkeys=np.floor(xy/block).astype(int);nodes={};reports=[]
    for key in np.unique(bkeys[core],axis=0):
        center=(key+.5)*block
        region=(bkeys==key).all(axis=1)
        # Fixed square support, extending half a block outside the cell.
        near=(np.abs(xy-center)<=block).all(axis=1)&train
        attempt=dict(block=key.tolist(),center_xy=center.tolist(),training_points=int(near.sum()))
        reports.append(attempt)
        if near.sum()<16:
            attempt['status']='insufficient-training'
            continue
        a=np.c_[np.ones(len(raw)),xy-center]
        c=fit(a[near],raw[near,2])
        if c is None:
            attempt['status']='fit-failed'
            continue
        res=raw[:,2]-a@c
        vm=metric(res[region&val])
        am=metric(res[region&accept])
        cm=metric(res[region&core])
        attempt.update(coefficients=c.tolist(),validation=vm,acceptance=am,core=cm)
        if not passes(vm,4) or not passes(am,4) or not passes(cm,12):
            attempt['status']='core-rejected'
            continue
        # Edge residuals gate edge vertices even when the core passes.
        em=metric(res[region&~core]);edge_ok=passes(em,8)
        trxy=xy[near];tree=cKDTree(trxy)
        key=tuple(map(int,key));nodes[key]=(center,c,tree,edge_ok)
        attempt.update(status='accepted',edge_acceptance=em,edge_supported=edge_ok)
    # Assign by XY only, require each vertex to agree with its own block and
    # any other block touched by the triangle. Never bridge a height step.
    vx=v[:,:2]-origin;vk=np.floor(vx/block).astype(int)
    vd=distance(points(v[:,:2]),poly.boundary);inside=contains_xy(poly,v[:,0],v[:,1])
    vc=inside&(vd>=.8);pred=np.full(len(v),np.nan);valid=np.zeros(len(v),bool)
    for key,(center,c,tree,edge_ok) in nodes.items():
        idx=np.flatnonzero((vk==key).all(axis=1));q=vx[idx]
        z=np.c_[np.ones(len(q)),q-center]@c;pred[idx]=z
        support=tree.query(q)[0]<=.65
        valid[idx]=support&(vc[idx]|(edge_ok&inside[idx]))&(abs(v[idx,2]-z)<=.35)
    keep=valid[t].all(axis=1)
    for i in np.flatnonzero(keep):
        ids=t[i];ks=set(map(tuple,vk[ids]))
        if len(ks)<2:continue
        predictions=[]
        for k in ks:
            center,c,tree,_=nodes[k];q=vx[ids]
            z=np.c_[np.ones(3),q-center]@c
            if np.max(abs(v[ids,2]-z))>.35 or tree.query(q)[0].max()>.65:
                keep[i]=False;break
            predictions.append(z)
        if keep[i] and np.max(np.ptp(predictions,axis=0))>.2:keep[i]=False
    sel=t[keep];coverage=float(area(intersection(polygons(v[sel,:2]),poly)).sum()/poly.area)
    return keep,{'status':'partial-local-support','geometry_admitted':False,'evidence':'same-source-selection','blocks':reports,'validated_blocks':len(nodes),'faces':int(keep.sum()),'coverage':coverage,'block_m':block,'cell_m':cell}

def previous_face_mask(v,t,old_v,old_t):
    """Exact old face lineage; reject any unrecognized previous face."""
    if not len(old_t):return np.zeros(len(t),bool)
    d,ids=cKDTree(v).query(old_v)
    if np.any(d!=0):raise ValueError('previous vertex differs from source')
    old=set(map(tuple,np.sort(ids[old_t],axis=1)))
    mask=np.array([tuple(x) in old for x in np.sort(t,axis=1)],bool)
    if len(old)!=len(old_t) or mask.sum()!=len(old_t):raise ValueError('previous face lineage mismatch')
    return mask
