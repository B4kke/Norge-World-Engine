"""Experimental connected planar components from native XYZ only.

A component graph is not a watertight roof. Do not fill gaps or infer walls
from region membership. Select geometry on training bins; held-out XYZ never
selects its own plane by height. All residuals and unassigned bins are reported.
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from nwe_compiler.reconstruction_roof import robust_fit

def spatial_support(raw,cell):
    keys=np.floor(raw[:,:2]/cell+1e-9).astype(np.int64)
    order=np.lexsort((raw[:,2],raw[:,1],raw[:,0],keys[:,1],keys[:,0]))
    keys=keys[order];raw=raw[order]
    keys,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
    b=np.array([np.median(raw[i:i+n],axis=0) for i,n in zip(starts,counts)])
    return b,keys,raw,starts,counts

def error(pred,truth):
    if len(truth)==0:return None
    d=np.abs(pred-truth)
    return {"count":len(d),"rmse_m":float(np.sqrt(np.mean(d*d))),"p90_m":float(np.quantile(d,.9))}

def passes(s):
    return s is not None and s["rmse_m"]<=.35 and s["p90_m"]<=.35

def plane(a,z):
    if len(z)<6 or np.linalg.matrix_rank(a)<3 or np.linalg.cond(a)>200:return None
    c=robust_fit(a,z)
    if c is None or not np.isfinite(c).all() or np.linalg.norm(c[1:])>2.5:return None
    return c

def component_graph(raw,cell=.24,max_planes=16):
    raw=np.asarray(raw,float)
    report={"status":"unresolved","authority":"native-photo-planar-component-hypotheses-not-surveyed-roof",
            "geometry_exported":False}
    def reject(reason):return {**report,"reason":reason}
    if raw.ndim!=2 or raw.shape[1]!=3 or not np.isfinite(raw).all():raise ValueError("invalid XYZ")
    if not np.isfinite(cell) or not .15<=cell<=1.:raise ValueError("invalid support scale")
    if not 60<=len(raw)<=50_000:return reject("point-budget")
    # local coordinates for numerically stable fits, deterministic bin assignment
    origin=np.median(raw,axis=0)
    # Derive frame from XY extent and a fixed Z reference, not test heights.
    origin[:2]=(raw[:,:2].min(axis=0)+raw[:,:2].max(axis=0))/2
    origin[2]=0.
    b,keys,ordered,starts,counts=spatial_support(raw-origin,cell)
    if not 40<=len(b)<=8000:return reject("bin-budget")
    test=(keys[:,0]+2*keys[:,1])%5==0
    if test.sum()<8 or (~test).sum()<32:return reject("insufficient-holdout")
    train=b[~test];train_indices=np.flatnonzero(~test)
    center=float(np.median(train[:,2]));z=train[:,2]-center
    xy=train[:,:2];a=np.column_stack((np.ones(len(train)),xy))
    tree=cKDTree(xy)
    # Neighbour edges bridge at most one missing cell. A separate XY
    # distance cap applies to held-out assignment. No arbitrary gap fill.
    pair=tree.query_pairs(min(.75,2.1*cell),output_type="ndarray")
    rows=np.r_[pair[:,0],pair[:,1]];cols=np.r_[pair[:,1],pair[:,0]]
    graph=coo_matrix((np.ones(len(rows),dtype=bool),(rows,cols)),shape=(len(train),len(train))).tocsr()
    assigned=np.full(len(train),-1,int);planes=[]
    radius=min(1.5,max(.9,4*cell))
    # Seed candidates only from training neighbours. Bounded deterministic
    # sampling of seeds keeps runtime linear-ish in roof size.
    seed_ids=np.unique(np.linspace(0,len(train)-1,min(384,len(train)),dtype=int))
    proposals=[]
    for i in seed_ids:
        ids=np.array(tree.query_ball_point(xy[i],radius),int)
        if len(ids)<8:continue
        c=plane(a[ids],z[ids])
        if c is not None and np.quantile(np.abs(a[ids]@c-z[ids]),.9)<=.25:
            proposals.append(c)
    report.update(native_samples=len(raw),support_bins=len(b),training_bins=len(train),holdout_bins=int(test.sum()),
                  support_cell_m=cell,seed_planes=len(proposals),origin_xyz_m=origin.tolist())
    if not proposals:return reject("no-local-plane-seed")
    # Candidate plane support requires connectedness in XY, not merely
    # agreement with an infinite plane across disconnected roof patches.
    for _ in range(max_planes):
        remain=assigned<0
        if remain.sum()<8:break
        best=None
        for i,c in enumerate(proposals):
            ids=np.flatnonzero(remain&(np.abs(a@c-z)<=.20))
            if len(ids)<8:continue
            n,labels=connected_components(graph[ids][:,ids],directed=False)
            sizes=np.bincount(labels,minlength=n)
            k=int(np.argmax(sizes));ids=ids[labels==k]
            if len(ids)<8:continue
            candidate=(len(ids),-float(np.mean(np.abs(a[ids]@c-z[ids]))),-i)
            if best is None or candidate>best[0]:best=(candidate,ids)
        if best is None:break
        ids=best[1];c=plane(a[ids],z[ids])
        if c is None:break
        residual=np.abs(a[ids]@c-z[ids])
        if np.quantile(residual,.9)>.20:break
        label=len(planes);assigned[ids]=label
        planes.append(c)
    if not planes:return reject("no-connected-plane")
    coef=np.asarray(planes)
    # Assign by XY nearest training bin, including UNASSIGNED bins;
    # never choose a plane using the query Z.
    def predict(q):
        d,i=tree.query(q)
        ids=assigned[i].copy();ids[d>.75]=-1
        pred=np.full(len(q),np.nan);ok=ids>=0
        pred[ok]=np.einsum("ij,ij->i",np.column_stack((np.ones(ok.sum()),q[ok])),coef[ids[ok]])+center
        return pred,ids
    all_pred,all_ids=predict(b[:,:2])
    tp,ti=all_pred[test],all_ids[test];ok=ti>=0
    heldout=error(tp[ok],b[test,2][ok])
    # Preserve every held-out native return, not only median cells.
    raw_test=np.repeat(test,counts)
    rp,ri=predict(ordered[raw_test,:2]);raw_ok=ri>=0
    native_error=error(rp[raw_ok],ordered[raw_test,2][raw_ok])
    raw_all,raw_ids=predict(ordered[:,:2]);all_ok=raw_ids>=0
    final_error=error(raw_all[all_ok],ordered[all_ok,2])
    nodes=[]
    for i,c in enumerate(coef):
        tr=assigned==i;te=ti==i;rr=ri==i;aa=raw_ids==i
        nodes.append({"id":i,"training_bins":int(tr.sum()),"support_area_proxy_m2":float(tr.sum()*cell*cell),
                      "plane_local":[float(c[0]+center),float(c[1]),float(c[2])],
                      "holdout":error(tp[te],b[test,2][te]),"native_holdout":error(rp[rr],ordered[raw_test,2][rr]),
                      "native_all":error(raw_all[aa],ordered[aa,2]),
                      "bounds_local_xy_m":[*xy[tr].min(axis=0).tolist(),*xy[tr].max(axis=0).tolist()]})
    # Contact pairs from training only. Distinguish possible slope breaks
    # from vertical steps; neither is a surveyed breakline or pipe.
    contact={}
    for i,j in pair:
        u,v=assigned[i],assigned[j]
        if u<0 or v<0 or u==v:continue
        if u>v:u,v=v,u
        q=(xy[i]+xy[j])/2
        dz=float((coef[u]-coef[v])@np.r_[1.,q])
        contact.setdefault((int(u),int(v)),[]).append((q,dz))
    edges=[]
    for (u,v),samples in sorted(contact.items()):
        if len(samples)<3:continue
        q=np.array([s[0] for s in samples]);dz=np.array([s[1] for s in samples])
        slope=float(np.linalg.norm(coef[u,1:]-coef[v,1:]))
        p90=float(np.quantile(np.abs(dz),.9));median=float(np.median(dz))
        # Contact pairs span finite support bins and need not lie exactly
        # on the mathematical intersection. Test the analytic intersection
        # against XY contact support, rather than interpreting the vertical
        # difference between two extrapolated planes as a step.
        intersection=None
        if slope>.15:
            normal=(coef[u,1:]-coef[v,1:])/slope
            offset=-(coef[u,0]-coef[v,0])/slope
            tangent=np.array([-normal[1],normal[0]])
            gap=np.abs(q@normal-offset)
            span=q@tangent
            lo,hi=float(span.min()),float(span.max())
            distance_p90=float(np.quantile(gap,.9))
            intersection={"distance_p90_m":distance_p90,"support_span_m":hi-lo,
                          "line_xy_m":[(normal*offset+tangent*t+origin[:2]).tolist() for t in (lo,hi)],
                          "xy_budget_m":min(.5,2*cell)}
        continuous=(intersection is not None and intersection["distance_p90_m"]<=intersection["xy_budget_m"]
                    and intersection["support_span_m"]>=2*cell)
        typ="possible-continuous-break" if continuous else "possible-height-step" if abs(median)>.5 and np.quantile(np.abs(dz-median),.9)<=.35 else "ambiguous-contact"
        edges.append({"nodes":[u,v],"kind":typ,"contact_pairs":len(samples),"height_difference_median_m":median,
                      "height_difference_abs_p90_m":p90,"gradient_difference":slope,
                      "analytic_intersection":intersection,
                      "contact_center_xy_m":(q.mean(axis=0)+origin[:2]).tolist()})
    details=[]
    for node in nodes:
        i=node["id"];w,s,e,n=node["bounds_local_xy_m"]
        links=[edge for edge in edges if i in edge["nodes"]]
        if 0.15<=node["support_area_proxy_m2"]<=4. and max(e-w,n-s)<=2.:
            higher=[edge for edge in links if edge["kind"]=="possible-height-step"
                    and (edge["height_difference_median_m"] if edge["nodes"][0]==i else -edge["height_difference_median_m"])>.5]
            if higher and all(edge["kind"]=="possible-height-step" for edge in links):
                details.append({"node":i,"kind":"unclassified-compact-elevated-component","higher_contacts":len(higher)})
    # Complete observation-level audit; coverage is sample support,
    # not polygon coverage. Fail closed on unknown components.
    trcov=float(np.mean(assigned>=0));tcov=float(np.mean(ok));rcov=float(np.mean(raw_ok));acov=float(np.mean(all_ok))
    node_ok=all(n["holdout"] and n["holdout"]["count"]>=3 and passes(n["holdout"]) and passes(n["native_holdout"]) and passes(n["native_all"]) for n in nodes)
    report.update(nodes=nodes,edges=edges,detail_hypotheses=details,
                  training_assigned_fraction=trcov,holdout_assigned_fraction=tcov,
                  raw_holdout_assigned_fraction=rcov,raw_all_assigned_fraction=acov,
                  holdout=heldout,native_holdout=native_error,native_all=final_error,
                  unassigned_training_bins=int((assigned<0).sum()),
                  mixed_height_bins=int(sum(np.ptp(ordered[i:i+n,2])>.35 for i,n in zip(starts,counts))))
    if min(trcov,tcov,rcov,acov)>=.95 and passes(heldout) and passes(native_error) and passes(final_error) and node_ok:
        report["status"]="supported-component-hypothesis"
    else:report["reason"]="component-coverage-or-residual"
    # Diagnostic sample points for own-source visual inspection only.
    report["support_xy_labels"]=[[float(x+origin[0]),float(y+origin[1]),int(i),bool(t)] for (x,y,_),i,t in zip(b,all_ids,test)]
    return report
