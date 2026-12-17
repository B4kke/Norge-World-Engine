"""Bounded point-cloud footprint sensitivity; no WMS-derived geometry.

Photo elevated returns are a proxy, not roof labels. Independently dated
classified LiDAR is a cross-source check, not contemporary ground truth.
All candidate footprints remain diagnostic and original geometry is immutable.
"""
import argparse,hashlib,json,math,zipfile,time
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from shapely import contains_xy,intersects_xy,points,distance
from shapely.affinity import translate
from shapely.geometry import shape
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_ingest import read_las_tile,align_raster
from nwe_compiler.reconstruction_release_layers import extract_release_layers
from nwe_compiler.reconstruction_release_building_probe import source_record
from ramstad_review import read_evidence

def bins(xyz,labels,cell):
    """One vote per spatial cell; mixed observations are explicitly excluded."""
    keys=np.floor(xyz[:,:2]/cell).astype(np.int64)
    order=np.lexsort((xyz[:,2],xyz[:,1],xyz[:,0],keys[:,1],keys[:,0]))
    xyz,labels,keys=xyz[order],labels[order],keys[order]
    _,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
    out=[];mixed=0
    for i,n in zip(starts,counts):
        l=labels[i:i+n]
        if np.any(l!=l[0]):mixed+=1;continue
        out.append([*np.median(xyz[i:i+n,:2],axis=0),int(l[0])])
    return np.asarray(out,float).reshape(-1,3),mixed

def boundary_bins(poly,xyz,cls,grid,ground,*,photo,cell,neighbours,unclassified_proxy=False):
    w,s,e,n=poly.bounds
    mask=(xyz[:,0]>=w-3)&(xyz[:,0]<=e+3)&(xyz[:,1]>=s-3)&(xyz[:,1]<=n+3)
    a=xyz[mask];k=cls[mask]
    if not len(a):return np.empty((0,3)),{"raw":0,"mixed_bins":0}
    # Fixed domain includes both sides for every tested hypothesis.
    d=distance(points(a[:,:2]),poly.boundary)
    mask=d<=2.5
    for other in neighbours:mask &= ~intersects_xy(other.buffer(.25),a[:,0],a[:,1])
    a,k=a[mask],k[mask]
    c=np.floor((a[:,0]-grid.west)/grid.cell).astype(int)
    r=np.floor((grid.north-a[:,1])/grid.cell).astype(int)
    valid=(c>=0)&(c<grid.width)&(r>=0)&(r<grid.height)
    a,k,c,r=a[valid],k[valid],c[valid],r[valid]
    h=a[:,2]-ground[r,c]
    if photo or unclassified_proxy:
        high=np.isin(k,[0,1,6])&(h>1.8)&(h<100.)
        low=np.isin(k,[0,1,2])&(h>=-.35)&(h<=.8)
    else:
        high=(k==6)&(h>1.8)&(h<100.)
        low=(k==2)&(h>=-.35)&(h<=.8)
    use=np.isfinite(h)&(high|low)
    b,m=bins(a[use],high[use],cell)
    return b,{"raw":int(len(a)),"eligible":int(use.sum()),"mixed_bins":m,"bins":len(b),
              "high_bins":int(b[:,2].sum()),"low_bins":int((b[:,2]==0).sum()),"cell_m":cell}

def dom_boundary_bins(poly,grid,dom,dtm,*,neighbours,cell=1.):
    """Sample at >= conservative native scale; never count upsampled pixels as independent."""
    w,s,e,n=poly.bounds
    stride=max(1,int(math.ceil(cell/grid.cell)))
    r=np.arange(0,grid.height,stride);c=np.arange(0,grid.width,stride)
    x=grid.west+(c+.5)*grid.cell;y=grid.north-(r+.5)*grid.cell
    c=c[(x>=w-3)&(x<=e+3)];r=r[(y>=s-3)&(y<=n+3)]
    rr,cc=np.meshgrid(r,c,indexing="ij")
    xy=np.column_stack((grid.west+(cc.ravel()+.5)*grid.cell,grid.north-(rr.ravel()+.5)*grid.cell))
    h=dom[rr,cc].ravel()-dtm[rr,cc].ravel()
    keep=distance(points(xy),poly.boundary)<=2.5
    for other in neighbours:keep &= ~intersects_xy(other.buffer(.25),xy[:,0],xy[:,1])
    high=(h>1.8)&(h<100.);low=(h>=-.35)&(h<=.8)
    valid=keep&np.isfinite(h)&(high|low)
    b=np.column_stack((xy[valid],high[valid].astype(float)))
    return b,{"bins":len(b),"high_bins":int(high[valid].sum()),"low_bins":int(low[valid].sum()),
              "cell_m":stride*grid.cell,"authority":"elevated-surface-proxy-not-building-label"}

def audit_frozen_hypothesis(poly,result,controls):
    if "offset_m" not in result:return {}
    dx,dy=result["offset_m"];b=result["buffer_m"]
    q=translate(poly,xoff=dx,yoff=dy)
    if b:q=q.buffer(b,join_style=2)
    out={}
    for key,data in controls.items():
        mask=np.ones(len(data),bool)
        base,alt=score(poly,data,mask),score(q,data,mask)
        out[key]={"baseline":base,"candidate":alt,
                  "gain":None if base is None or alt is None else alt["balanced_accuracy"]-base["balanced_accuracy"]}
    return out

def fold(data):
    key=np.floor(data[:,:2]/2.).astype(np.int64)
    return (key[:,0]+key[:,1])%2==0

def score(poly,data,mask):
    a=data[mask];positive=a[:,2]==1;negative=~positive
    if min(positive.sum(),negative.sum())<6:return None
    pred=contains_xy(poly,a[:,0],a[:,1])
    tpr=float(pred[positive].mean());tnr=float((~pred[negative]).mean())
    return {"balanced_accuracy":(tpr+tnr)/2,"high_inside":tpr,"low_outside":tnr,
            "high_bins":int(positive.sum()),"low_bins":int(negative.sum())}

def compare(poly,photo,lidars,neighbours):
    """Select on photo training only, evaluate one frozen hypothesis."""
    train=fold(photo)
    base_train=score(poly,photo,train);base_test=score(poly,photo,~train)
    if base_train is None or base_test is None:
        return {"status":"insufficient-photo-class-support","photo_baseline_train":base_train,"photo_baseline_test":base_test}
    candidates=[]
    for dx in (-1.,-.5,0.,.5,1.):
        for dy in (-1.,-.5,0.,.5,1.):
            if math.hypot(dx,dy)>1.000001:continue
            for b in (-.5,0.,.5):
                q=translate(poly,xoff=dx,yoff=dy).buffer(b,join_style=2) if b else translate(poly,xoff=dx,yoff=dy)
                if q.is_empty or not q.is_valid or q.geom_type!="Polygon" or len(q.interiors)!=len(poly.interiors):continue
                if not .6<=q.area/poly.area<=1.5:continue
                if any(q.intersection(other).area>poly.intersection(other).area+1e-6 for other in neighbours):continue
                s=score(q,photo,train)
                if s is None:continue
                candidates.append((s["balanced_accuracy"],-(math.hypot(dx,dy)+abs(b)),dx,dy,b,q,s))
    if not candidates:return {"status":"no-candidate"}
    _,_,dx,dy,b,q,st=max(candidates,key=lambda x:x[:5])
    test=score(q,photo,~train)
    out={"status":"diagnostic-only","offset_m":[dx,dy],"buffer_m":b,"candidate_count":len(candidates),
         "photo_baseline_train":base_train,"photo_candidate_train":st,"photo_baseline_test":base_test,"photo_candidate_test":test,
         "lidar":{},"original_area_m2":poly.area,"hypothesis_area_m2":q.area}
    def delta(a,b):return None if a is None or b is None else b["balanced_accuracy"]-a["balanced_accuracy"]
    out["photo_train_gain"]=delta(base_train,st);out["photo_holdout_gain"]=delta(base_test,test)
    for key,data in lidars.items():
        base=score(poly,data,np.ones(len(data),bool));alt=score(q,data,np.ones(len(data),bool))
        out["lidar"][key]={"baseline":base,"candidate":alt,"gain":delta(base,alt)}
    supported=[v["gain"] for v in out["lidar"].values() if v["gain"] is not None]
    if dx==dy==b==0:out["status"]="baseline-selected"
    elif out["photo_train_gain"]<.05 or out["photo_holdout_gain"]<.05:out["status"]="photo-shape-hypothesis-not-validated"
    elif not supported:out["status"]="photo-hypothesis-no-classified-lidar-control"
    elif min(supported)<-.02 or max(supported)<.05:out["status"]="photo-hypothesis-not-corroborated-by-lidar"
    else:out["status"]="cross-source-shape-hypothesis-only"
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",required=True,type=Path);p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args();start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    with a.archive.open("rb") as file:sha=hashlib.file_digest(file,"sha256").hexdigest()
    if sha!=prior["archive_sha256"]:raise ValueError("archive differs from pinned run")
    grid=Grid(**sample["grid"])
    area=a.evidence/"ramstad-kartverket-1km"/sample["photo"]
    context=[(f["id"],shape(f["geometry"])) for f in json.loads((area/"footprints.json").read_text())["features"]]
    with TemporaryDirectory() as temp,zipfile.ZipFile(a.archive) as z:
        m,files=extract_release_layers(z,Path(temp))
        if m["vertical_datum"]!="NN2000":raise ValueError("height datum mismatch")
        def src(k):return source_record(k,m["layers"][k],files[k])
        ground,_=align_raster(files["dtm-2pkt"],grid,src("dtm-2pkt"))
        sources={}
        for key in (sample["photo"],"lidar-416","lidar-417"):
            if key not in files:continue
            xyz,cls,info=read_las_tile(files[key],grid,src(key))
            sources[key]=(xyz,cls)
            print("FOOTPRINT_SOURCE",json.dumps({"key":key,"sha256":src(key)["sha256"],**info}),flush=True)
        rasters={}
        for label,dom_key,dtm_key in (("416","dom-2pkt","dtm-2pkt"),("417","dom-5pkt","dtm-5pkt")):
            if dom_key not in files or dtm_key not in files:continue
            dom,info=align_raster(files[dom_key],grid,src(dom_key))
            dtm,ginfo=align_raster(files[dtm_key],grid,src(dtm_key))
            scale=max(1.,*info["native_pixel_size_m"],*ginfo["native_pixel_size_m"])
            rasters[label]=(dom,dtm,scale)
            print("FOOTPRINT_DOM_SOURCE",json.dumps({"project":label,"dom_sha256":src(dom_key)["sha256"],
                "dtm_sha256":src(dtm_key)["sha256"],"analysis_cell_m":scale}),flush=True)
        rows=[]
        for ident,f in sorted(features.items()):
            poly=shape(f["geometry"])
            near=[g for k,g in context if k!=ident and poly.buffer(3.).intersects(g)]
            datasets={};metadata={}
            for key,(xyz,cls) in sources.items():
                isphoto=key==sample["photo"]
                datasets[key],metadata[key]=boundary_bins(poly,xyz,cls,grid,ground,photo=isphoto,cell=.5 if isphoto else 1.,neighbours=near)
            result=compare(poly,datasets[sample["photo"]],{k:v for k,v in datasets.items() if k.startswith("lidar-")},near)
            proxies={};proxy_metadata={}
            for key,(xyz,cls) in sources.items():
                if key.startswith("lidar-"):
                    label=key+"-unclassified-proxy"
                    proxies[label],proxy_metadata[label]=boundary_bins(poly,xyz,cls,grid,ground,photo=False,
                        unclassified_proxy=True,cell=1.,neighbours=near)
            for label,(dom,dtm,scale) in rasters.items():
                key="dom-"+label+"-surface-proxy"
                proxies[key],proxy_metadata[key]=dom_boundary_bins(poly,grid,dom,dtm,neighbours=near,cell=scale)
            proxy_audit=audit_frozen_hypothesis(poly,result,proxies)
            row={"source_id":ident,"previous_exported":records[ident]["exported"],"support":metadata,
                 "proxy_support":proxy_metadata,"frozen_hypothesis_proxy_audit":proxy_audit,
                 "proxy_authority":"unclassified-elevated-or-dom-surface-not-roof-label; same-project DOM and LiDAR not independent",**result}
            rows.append(row)
            print("FOOTPRINT_SENSITIVITY",json.dumps(row,allow_nan=False),flush=True)
    report={"status":"diagnostic-only","geometry_modified":False,"source_run":49934374741,
            "osm_sha256":prior["osm"]["raw_sha256"],"archive_sha256":sha,"ground_source":"dtm-2pkt",
            "authority":"photo-elevated-proxy-and-older-classified-lidar-not-surveyed-footprint",
            "seconds":time.perf_counter()-start,"buildings":rows}
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    from collections import Counter
    print("FOOTPRINT_SUMMARY",json.dumps({"seconds":report["seconds"],"outcomes":dict(Counter(r["status"] for r in rows)),
             "unresolved_outcomes":dict(Counter(r["status"] for r in rows if not r["previous_exported"]))}),flush=True)
if __name__=="__main__":main()
