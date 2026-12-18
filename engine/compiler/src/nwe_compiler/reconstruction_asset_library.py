"""Offline material-preserving mesh deformation for a supplied tree library.

Catalog assets are user-provided licensed NPZ templates, not generated
photorealistic assets. Keep topology, per-vertex UV and material IDs.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import numpy as np
from .reconstruction_asset_fit import deform_tree

def _sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def load_templates(catalog,root):
    if catalog.get("schema")!="nwe.tree-template-library/0.1": raise ValueError("invalid catalog")
    assets={};root=Path(root).resolve()
    for a in catalog["assets"]:
        ident=a["asset_id"]
        if not isinstance(ident,str) or not ident or ident in assets: raise ValueError("unique asset ID required")
        if a["shape_group"] not in ("narrow-tapered","raised-crown","broad-crown","unknown"): raise ValueError("invalid shape group")
        if not all(isinstance(a.get(k),str) and a[k].strip() for k in ("license","attribution","sha256")): raise ValueError("missing asset provenance")
        path=(root/a["path"]).resolve()
        if not path.is_relative_to(root) or _sha(path)!=a["sha256"]: raise ValueError("asset path or digest mismatch")
        with np.load(path,allow_pickle=False) as z:
            v=z["vertices"];t=z["triangles"];part=z["part"];uv=z["uv"];materials=z["face_material"]
        if v.ndim!=2 or v.shape[1]!=3 or not 3<=len(v)<=500_000 or not np.isfinite(v).all() or part.shape!=(len(v),) or not np.isin(part,[0,1]).all():
            raise ValueError("invalid vertex/part data")
        if t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in "iu" or not 1<=len(t)<=1_000_000 or t.min()<0 or t.max()>=len(v):
            raise ValueError("invalid face data")
        if uv.shape!=(len(v),2) or not np.isfinite(uv).all() or materials.shape!=(len(t),) or materials.dtype.kind not in "iu" or materials.min()<0:
            raise ValueError("invalid UV/material data")
        # A single face must not bridge separately deformed parts.
        if np.any(part[t]!=part[t[:,0]][:,None]): raise ValueError("mixed-part face")
        if np.any(np.linalg.norm(v[:,:2],axis=1)>1.000001) or np.any((v[:,2]<0)|(v[:,2]>1)):
            raise ValueError("template not normalized")
        if not (part==0).any() or not (part==1).any(): raise ValueError("template requires trunk and crown")
        assets[ident]=(a,v,t,part,uv,materials)
    return assets

def fit_library(candidate,catalog,root,*,max_triangles=2_000_000):
    if candidate.get("status")!="EXPERIMENT_ONLY" or candidate.get("horizontal_crs")!="EPSG:25832" or candidate.get("vertical_datum")!="NN2000":
        raise ValueError("invalid reconstruction candidate")
    assets=load_templates(catalog,root)
    results=[];total=0
    for fit in sorted(candidate.get("hybrid_assets",{}).get("tree_fits",[]),key=lambda f:f["crown_id"]):
        if fit["status"]!="fit-candidate": continue
        matching=sorted(k for k,a in assets.items() if a[0]["shape_group"]==fit["shape_group"])
        if not matching: continue
        # Stable variation, not a claim of species matching.
        key=str(fit["crown_id"])+":"+str(fit["root_xy"])
        i=int.from_bytes(hashlib.sha256(key.encode()).digest()[:8],"little")%len(matching)
        ident=matching[i];a,v,t,part,uv,materials=assets[ident]
        total+=len(t)
        if total>max_triangles: raise ValueError("asset triangle budget exceeded; partition tile")
        world=deform_tree(v,part,fit)
        triangles=world[t]
        area=np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]),axis=1)
        if not np.isfinite(world).all() or np.any(area<1e-10): raise ValueError("degenerate fitted asset")
        results.append({"crown_id":fit["crown_id"],"asset_id":ident,"asset_sha256":a["sha256"],
                        "license":a["license"],"attribution":a["attribution"],
                        "vertices":world,"triangles":t,"uv":uv,"face_material":materials,
                        "authority":"deformed-template-not-observed-leaves-or-species"})
    return results

def main():
    import argparse
    from tempfile import TemporaryDirectory
    from .canonical import canonical_bytes
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate",type=Path);p.add_argument("catalog",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args()
    if args.output.exists(): raise ValueError("refusing to overwrite")
    candidate=json.loads(args.candidate.read_text());catalog=json.loads(args.catalog.read_text())
    fitted=fit_library(candidate,catalog,args.catalog.parent)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as temp:
        stage=Path(temp)/"fitted";stage.mkdir();report=[]
        for record in fitted:
            path=stage/("tree-"+str(int(record["crown_id"]))+".npz")
            np.savez_compressed(path,**{k:record[k] for k in ("vertices","triangles","uv","face_material")})
            report.append({**{k:v for k,v in record.items() if k not in ("vertices","triangles","uv","face_material")},
                           "file":path.name,"sha256":_sha(path),"triangle_count":len(record["triangles"])})
        fits=candidate.get("hybrid_assets",{}).get("tree_fits",[])
        done={r["crown_id"] for r in report}
        (stage/"report.json").write_bytes(canonical_bytes({"status":"EXPERIMENT_ONLY","trees":report,
            "candidate_sha256":_sha(args.candidate),"catalog_sha256":_sha(args.catalog),
            "unexported_crown_ids":[f["crown_id"] for f in fits if f["crown_id"] not in done],
            "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000"}))
        stage.rename(args.output)

if __name__=="__main__": main()
