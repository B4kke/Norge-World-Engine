"""Replay pinned photo and prior support artifacts. Export union without refit."""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
from shapely.geometry import shape
from shapely.affinity import translate
from shapely import polygons,area,intersection
from ramstad_review import read_evidence
from photo_surface_patches import read_ply,svg_preview
from photo_first_surface import write_ply
from roof_local_support import local_support,previous_face_mask

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser()
    for k in ("evidence","photo-first","patches","regions","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    photo=json.loads((a.photo_first/"report.json").read_text())
    patches=json.loads((a.patches/"report.json").read_text())
    regions=json.loads((a.regions/"report.json").read_text())
    if any(x["archive_sha256"]!=prior["archive_sha256"] for x in (photo,patches,regions)):
        raise ValueError("archive identity mismatch")
    if any(x["osm_sha256"]!=prior["osm"]["raw_sha256"] or x["canonical_geometry_modified"] for x in (photo,patches)):
        raise ValueError("source identity mismatch")
    origin=np.array(photo["origin_xyz_epsg25832_nn2000"])
    if any(not np.array_equal(origin,x["origin_xyz_epsg25832_nn2000"]) for x in (patches,regions)):raise ValueError("origin mismatch")
    source=a.photo_first/"photo-2022-original-returns.ply"
    if digest(source)!=regions["photo_source_sha256"]:raise ValueError("point identity mismatch")
    raw,_=read_ply(source,np.zeros(3))
    patch_rows={r["source_id"]:r for r in patches["buildings"]};old_rows={r["source_id"]:r for r in regions["buildings"]}
    if set(patch_rows)!=set(features) or set(old_rows)!=set(features):raise ValueError("ownership mismatch")
    a.output.mkdir(parents=True,exist_ok=True);rows=[]
    for ident,f in sorted(features.items()):
        if records[ident]["exported"]:continue
        poly=translate(shape(f["geometry"]),xoff=-origin[0],yoff=-origin[1])
        name=ident.rsplit(":",1)[-1];path=a.patches/patch_rows[ident]["ply"]
        if digest(path)!=patch_rows[ident]["ply_sha256"]:raise ValueError("patch hash mismatch")
        v,t=read_ply(path,np.zeros(3))
        old_stats=old_rows[ident]["region_analysis"]
        old_path=a.regions/(name+"-region-supported-open.ply")
        if digest(old_path)!=old_stats["ply_sha256"]:raise ValueError("region hash mismatch")
        ov,ot=read_ply(old_path,np.zeros(3));old=previous_face_mask(v,t,ov,ot)
        new,stats=local_support(raw,v,t,poly);combined=old|new
        sel=t[combined];used=np.unique(sel.ravel());remap=np.full(len(v),-1,int);remap[used]=np.arange(len(used))
        out=a.output/(name+"-combined-open.ply");write_ply(out,v[used],remap[sel],np.zeros(3))
        (a.output/(name+"-before.svg")).write_text(svg_preview(v,t[old],poly,oblique=True))
        (a.output/(name+"-after.svg")).write_text(svg_preview(v,sel,poly,oblique=True))
        coverage=float(area(intersection(polygons(v[sel,:2]),poly)).sum()/poly.area)
        row={"source_id":ident,"prior_faces":int(old.sum()),"added_faces":int((new&~old).sum()),
             "combined_faces":int(combined.sum()),"no_prior_faces_lost":bool(np.all(combined[old])),
             "combined_projected_coverage":coverage,"local_support":stats,"ply_sha256":digest(out)}
        rows.append(row);print("LOCAL_ROOF_SUPPORT",json.dumps(row,allow_nan=False),flush=True)
    report={"geometry_admitted":False,"origin_xyz_epsg25832_nn2000":origin.tolist(),
        "archive_sha256":prior["archive_sha256"],"buildings":rows,"seconds":time.perf_counter()-start}
    (a.output/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("LOCAL_ROOF_SUMMARY",json.dumps({"seconds":report["seconds"],"prior_faces":sum(r["prior_faces"] for r in rows),"added_faces":sum(r["added_faces"] for r in rows),"combined_faces":sum(r["combined_faces"] for r in rows),"no_loss":all(r["no_prior_faces_lost"] for r in rows)}),flush=True)
if __name__=="__main__":main()
