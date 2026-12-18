"""Bounded spatial partition of observed roof cores, no complete shell claim."""
import numpy as np
from shapely import contains_xy,points,distance,polygons,area,intersection
from roof_core import fit,metrics

def region_hypotheses(raw,poly,cell=.2,max_leaves=12):
    raw=np.asarray(raw,float)
    if raw.ndim!=2 or raw.shape[1]!=3 or not np.isfinite(raw).all():raise ValueError("invalid XYZ")
    if not .15<=cell<=.5 or not 1<=max_leaves<=12 or not poly.is_valid or poly.is_empty or poly.geom_type!="Polygon":raise ValueError("invalid domain")
    raw=raw[contains_xy(poly,raw[:,0],raw[:,1])]
    report={'status':'unresolved','geometry_admitted':False,'raw_count':len(raw)}
    if not 40<=len(raw)<=25000:return report,None
    origin=np.array(poly.centroid.coords[0]);xy=raw[:,:2]-origin
    core=distance(points(raw[:,:2]),poly.boundary)>=.8
    keys=np.floor(xy/cell+1e-8).astype(int);fold=(keys[:,0]+2*keys[:,1])%7
    train=core&(fold>1);val=core&(fold==1);test=core&(fold==0)
    if train.sum()<24 or min(val.sum(),test.sum())<8:return report,None
    z0=float(np.median(raw[train,2]));z=raw[:,2]-z0;a=np.column_stack((np.ones(len(xy)),xy))
    angles=np.arange(0,180,15);normals=np.column_stack((np.cos(np.deg2rad(angles)),np.sin(np.deg2rad(angles))))
    # Precompute projections. Bound candidates per region.
    projection=xy@normals.T
    def fit_region(mask,foldmask,robust=True):
        idx=mask&foldmask
        if idx.sum()<20:return None
        A=a[idx];Z=z[idx]
        if np.linalg.matrix_rank(A)<3:return None
        c=fit(A,Z) if robust else np.linalg.lstsq(A,Z,rcond=None)[0]
        if c is None or np.linalg.norm(c[1:])>2.5:return None
        return c
    def evaluate(mask,c):
        err=a[mask&val]@c-z[mask&val];return float(np.sum(err*err))
    def leaf(mask,path,depth):
        c=fit_region(mask,train)
        if c is None:return None
        return {'mask':mask,'path':path,'depth':depth,'c':c,'sse':evaluate(mask,c)}
    root=leaf(np.ones(len(raw),bool),[],0)
    if root is None:return report,None
    leaves=[root]
    while len(leaves)<max_leaves:
        best=None
        for li,l in enumerate(leaves):
            mask=l['mask'];depth=l['depth'];count=int((mask&val).sum())
            if depth>=5 or (mask&train).sum()<60 or count<16:continue
            if np.sqrt(l['sse']/count)<.12:continue
            shortlist=[]
            for ni,n in enumerate(normals):
                u=projection[:,ni]
                for o in np.quantile(u[mask&train],np.linspace(.2,.8,9)):
                    left=mask&(u<o);right=mask&~left
                    if min((left&train).sum(),(right&train).sum())<25 or min((left&val).sum(),(right&val).sum())<8 or min((left&test).sum(),(right&test).sum())<8:continue
                    ca=fit_region(left,train,False);cb=fit_region(right,train,False)
                    if ca is None or cb is None:continue
                    sse=evaluate(left,ca)+evaluate(right,cb)
                    shortlist.append((sse,ni,float(o),left,right))
            for _,ni,o,left,right in sorted(shortlist,key=lambda x:x[:3])[:12]:
                n=normals[ni]
                a1=leaf(left,l['path']+[(n.tolist(),o,True)],depth+1);b1=leaf(right,l['path']+[(n.tolist(),o,False)],depth+1)
                if a1 is None or b1 is None:continue
                sse=a1['sse']+b1['sse'];improvement=l['sse']-sse
                if improvement<=0 or np.sqrt(l['sse']/count)-np.sqrt(sse/count)<.045:continue
                rank=(improvement,-li,-ni,-o)
                if best is None or rank>best[0]:best=(rank,li,a1,b1)
        if best is None:break
        _,li,a1,b1=best;leaves[li:li+1]=[a1,b1]
    nodes=[];pred=np.full(len(raw),np.nan);labels=np.full(len(raw),-1,int)
    for i,l in enumerate(leaves):
        m=l['mask'];c=fit_region(m,core&~test)
        if c is None:continue
        tm=metrics(z[m&test]-a[m&test]@c);cm=metrics(z[m&core]-a[m&core]@c)
        ok=tm and tm['n']>=8 and tm['rmse_m']<=.35 and tm['p90_m']<=.35 and cm['p90_m']<=.35
        local=[]
        for key in np.unique(np.floor(xy[m&test]/2).astype(int),axis=0):
            bm=m&test&(np.floor(xy/2).astype(int)==key).all(axis=1)
            if bm.sum()>=3:local.append(metrics(z[bm]-a[bm]@c))
        if local and any(x['p90_m']>.35 for x in local):ok=False
        nodes.append({'id':i,'status':'validated-region' if ok else 'unresolved','path':l['path'],'coef':c.tolist(),'holdout':tm,'all_core':cm,'local_blocks':local,'core_count':int((m&core).sum())})
        if ok:pred[m]=a[m]@c+z0;labels[m]=i
    ok=labels>=0
    report.update(origin_xy=origin.tolist(),z_origin_m=z0,nodes=nodes,core_count=int(core.sum()),validated_regions=sum(n['status']=='validated-region' for n in nodes),core_validated_fraction=float(np.mean(ok[core])),holdout_validated_fraction=float(np.mean(ok[test])),holdout=metrics(raw[test&ok,2]-pred[test&ok]),all_raw_support_fraction=float(np.mean(ok&(abs(raw[:,2]-pred)<=.35))))
    report['status']='partial-validated-regions' if report['validated_regions'] else 'unresolved'
    return report,(raw,labels,pred)

def region_supported_faces(v,t,poly,report):
    if report['status']!='partial-validated-regions':return np.empty((0,3),int),{}
    xy=v[:,:2]-report['origin_xy'];a=np.c_[np.ones(len(v)),xy];labels=np.full(len(v),-1,int);pred=np.full(len(v),np.nan)
    for n in report['nodes']:
        if n['status']!='validated-region':continue
        mask=np.ones(len(v),bool)
        for normal,o,left in n['path']:
            q=xy@normal<o;mask &= q if left else ~q
        labels[mask]=n['id'];pred[mask]=a[mask]@n['coef']+report['z_origin_m']
    residual=v[:,2]-pred;lt=labels[t]
    # No face spanning model boundaries, to avoid false continuity.
    keep=(lt[:,0]>=0)&(lt==lt[:,:1]).all(axis=1)&(np.abs(residual[t])<=.35).all(axis=1)
    sel=t[keep];geoms=polygons(v[sel,:2]);return sel,{'faces':len(sel),'rejected_faces':int((~keep).sum()),'footprint_projected_coverage':float(area(intersection(geoms,poly)).sum()/poly.area)}
