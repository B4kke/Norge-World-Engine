"""Measured-face continuation along locally validated planes; no generated triangles."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely import contains_xy, points, distance, polygons, area, intersection

def face_mask(v,t,ov,ot):
    d,i=cKDTree(v).query(ov)
    if np.any(d!=0):raise ValueError('nonidentical vertex')
    old=set(map(tuple,np.sort(i[ot],axis=1)))
    mask=np.array([tuple(x) in old for x in np.sort(t,axis=1)])
    if len(old)!=len(ot) or mask.sum()!=len(ot):raise ValueError('face lineage')
    return mask

def adjacency(t):
    edges=np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1)
    ids=np.tile(np.arange(len(t)),3);order=np.lexsort((edges[:,1],edges[:,0]));edges,ids=edges[order],ids[order]
    _,starts,counts=np.unique(edges,axis=0,return_index=True,return_counts=True)
    if np.any(counts>2):raise ValueError('nonmanifold source')
    p=starts[counts==2];a,b=ids[p],ids[p+1]
    return coo_matrix((np.ones(2*len(a),bool),(np.r_[a,b],np.r_[b,a])),shape=(len(t),len(t))).tocsr()

def fit(a,z):
    if len(z)<16 or np.linalg.matrix_rank(a)<3 or np.linalg.cond(a)>100:return None
    w=np.ones(len(z))
    for _ in range(6):
        c=np.linalg.lstsq(a*w[:,None],z*w,rcond=None)[0];w=np.sqrt(np.minimum(1.,.15/np.maximum(abs(z-a@c),1e-9)))
    return c if np.linalg.norm(c[1:])<=2.5 else None

def metric(r):
    return dict(n=len(r),rmse_m=float(np.sqrt(np.mean(r*r))),p90_m=float(np.quantile(abs(r),.9))) if len(r) else None

def passes(m,n):return m is not None and m['n']>=n and m['rmse_m']<=.35 and m['p90_m']<=.35

def anchored_components(graph, cand, old, source_tri, slope):
    """Each edge-connected patch needs its own original, slope-compatible anchors."""
    count, labels = connected_components(graph[cand][:, cand], directed=False)
    accepted = np.zeros(len(cand), dtype=bool)
    outcomes = []
    order = labels.argsort(kind="stable")
    groups = np.split(order, np.cumsum(np.bincount(labels, minlength=count))[:-1])
    for group in groups:
        faces = cand[group]
        anchors = faces[old[faces]]
        result = {"faces": len(faces), "anchor_faces": len(anchors)}
        outcomes.append(result)
        if len(anchors) < 3:
            result["status"] = "insufficient-anchors"
            continue
        p = source_tri[anchors]
        normals = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        normals *= np.where(normals[:, 2:3] < 0, -1, 1)
        normal = normals.sum(axis=0)
        if normal[2] <= 1e-10:
            result["status"] = "degenerate-normal"
            continue
        if np.linalg.norm(-normal[:2] / normal[2] - slope) > 0.35:
            result["status"] = "slope-conflict"
            continue
        result["status"] = "supported"
        accepted[group] = True
    return cand[accepted], outcomes


def grow(raw,v,t,poly,old,*,cell=.2,spacing=.8,radius=1.2):
    """Fixed overlapping windows, measured face continuity, no semantic roof claim.

    New windows use all raw in the footprint including boundary band. Acceptance
    values are never used to fit or define candidate windows, only admission.
    Same-source folds have been used in earlier development, so these are
    not a blind survey test.
    """
    raw=np.asarray(raw,float);v=np.asarray(v,float);t=np.asarray(t,int);old=np.asarray(old,bool)
    if raw.ndim!=2 or raw.shape[1]!=3 or v.ndim!=2 or v.shape[1]!=3 or t.ndim!=2 or t.shape[1]!=3 or old.shape!=(len(t),):raise ValueError('invalid arrays')
    if not np.isfinite(raw).all() or not np.isfinite(v).all() or np.any(t<0) or np.any(t>=len(v)):raise ValueError('invalid geometry')
    if not (.15<=cell<=.5 and .6<=spacing<=1.2 and .9<=radius<=1.5):raise ValueError('invalid scale')
    raw=raw[contains_xy(poly,raw[:,0],raw[:,1])]
    if not 40<=len(raw)<=25000 or not len(t):return old.copy(),{'status':'budget-or-empty','windows':[],'added_faces':0,'edge_added_faces':0}
    origin=np.array(poly.centroid.coords[0]);xy=raw[:,:2]-origin;vx=v[:,:2]-origin
    key=np.floor(xy/cell+1e-8).astype(int);fold=(key[:,0]+2*key[:,1])%7
    train=fold>1;val=fold==1;accept=fold==0
    edge=distance(points(raw[:,:2]),poly.boundary)<.8
    tr=cKDTree(xy);ft=cKDTree(vx[t].mean(axis=1));graph=adjacency(t)
    # Anchors always come from the original prior mask, not newly added faces.
    # One local planar candidate cannot propagate unsupported geometry indefinitely.
    out=old.copy();windows=[];source_tri=v[t]
    centers=np.unique(np.floor(xy/spacing).astype(int),axis=0)*spacing+spacing/2
    inside_v=contains_xy(poly,v[:,0],v[:,1]);edge_v=distance(points(v[:,:2]),poly.boundary)<.8
    for center in centers:
        ii=np.asarray(tr.query_ball_point(center,radius),int)
        attempt=dict(center_local_xy_m=center.tolist(),points=len(ii),added_faces=0,edge_added_faces=0)
        windows.append(attempt)
        if len(ii)<28:
            attempt['status']='insufficient-points'
            continue
        a=np.c_[np.ones(len(ii)),xy[ii]-center];z=raw[ii,2]
        c=fit(a[train[ii]],z[train[ii]])
        if c is None:
            attempt['status']='fit-failed'
            continue
        res=z-a@c
        vm=metric(res[val[ii]])
        am=metric(res[accept[ii]])
        cm=metric(res)
        attempt.update(coef=c.tolist(),validation=vm,acceptance=am,all=cm)
        if not passes(vm,4) or not passes(am,4) or not passes(cm,28):
            attempt['status']='residual-rejected'
            continue
        edge_metric=metric(res[accept[ii]&edge[ii]])
        edge_ok=passes(edge_metric,4)
        attempt.update(edge_acceptance=edge_metric,edge_supported=edge_ok)
        cand=np.asarray(ft.query_ball_point(center,radius),int)
        if not len(cand):
            attempt['status']='no-faces'
            continue
        ids=t[cand];q=vx[ids];dist=np.linalg.norm(q-center,axis=2)
        pred=c[0]+(q-center)@c[1:]
        tree=cKDTree(xy[ii[train[ii]]]);support=tree.query(q.reshape(-1,2))[0].reshape(-1,3)
        ok=(dist<=radius).all(axis=1)&(abs(v[ids,2]-pred)<=.35).all(axis=1)&(support<=.5).all(axis=1)&inside_v[ids].all(axis=1)
        if not edge_ok:ok &= ~edge_v[ids].any(axis=1)
        cand=cand[ok]
        if len(cand)<3:
            attempt['status']='insufficient-candidates'
            continue
        accepted, outcomes = anchored_components(graph, cand, old, source_tri, c[1:])
        attempt["components"] = outcomes
        if not len(accepted):
            reasons = {entry["status"] for entry in outcomes}
            attempt["status"] = reasons.pop() if len(reasons) == 1 else "unsupported-components"
            continue
        new=accepted[~out[accepted]]
        if not len(new):
            attempt['status']='no-new-faces'
            continue
        out[accepted]=True
        attempt.update(status='added',anchor_faces=int(old[accepted].sum()),added_faces=len(new),
                       edge_added_faces=int(edge_v[t[new]].any(axis=1).sum()))
    return out,{'status':'partial-observed-continuation','geometry_admitted':False,'evidence':'same-source-selection','windows':windows,'added_faces':int((out&~old).sum()),'edge_added_faces':int((edge_v[t].any(axis=1)&out&~old).sum())}
