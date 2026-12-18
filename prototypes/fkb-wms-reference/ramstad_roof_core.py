"""Replay exact phase47/48 artifacts; use local coordinates to preserve precision."""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
from shapely.geometry import shape
from shapely.affinity import translate
from ramstad_review import read_evidence
from photo_surface_patches import read_ply,svg_preview
from photo_first_surface import write_ply
from roof_core import core_hypothesis,supported_faces
from roof_regions import region_hypotheses,region_supported_faces

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser()
    for k in ("evidence","photo-first","patches","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    photo=json.loads((a.photo_first/"report.json").read_text())
    patches=json.loads((a.patches/"report.json").read_text())
    if any(x["archive_sha256"]!=prior["archive_sha256"] or x["osm_sha256"]!=prior["osm"]["raw_sha256"] or x["canonical_geometry_modified"] for x in (photo,patches)):
        raise ValueError("source identity mismatch")
    origin=np.array(photo["origin_xyz_epsg25832_nn2000"])
    if not np.array_equal(origin,patches["origin_xyz_epsg25832_nn2000"]):raise ValueError("origin mismatch")
    source=a.photo_first/"photo-2022-original-returns.ply"
    raw,_=read_ply(source,np.zeros(3))
    if len(raw)!=photo["mesh"]["raw_returns"]:raise ValueError("point count mismatch")
    rows=[];a.output.mkdir(parents=True,exist_ok=True)
    patch_rows={r["source_id"]:r for r in patches["buildings"]}
    if set(patch_rows)!=set(features):raise ValueError("ownership mismatch")
    for ident,f in sorted(features.items()):
        poly=translate(shape(f["geometry"]),xoff=-origin[0],yoff=-origin[1])
        path=a.patches/patch_rows[ident]["ply"]
        if digest(path)!=patch_rows[ident]["ply_sha256"]:raise ValueError("patch hash mismatch")
        v,t=read_ply(path,np.zeros(3))
        model,_=core_hypothesis(raw,poly)
        sel,m=supported_faces(v,t,poly,model)
        row={"source_id":ident,"previous_exported":records[ident]["exported"],**model,"supported_faces":m}
        if len(sel):
            name=ident.rsplit(":",1)[-1];used=np.unique(sel.ravel());remap=np.full(len(v),-1,int);remap[used]=np.arange(len(used))
            out=a.output/(name+"-supported-open.ply")
            write_ply(out,v[used],remap[sel],np.zeros(3))
            (a.output/(name+"-before.svg")).write_text(svg_preview(v,t,poly,oblique=True))
            (a.output/(name+"-after.svg")).write_text(svg_preview(v,sel,poly,oblique=True))
            row["ply_sha256"]=digest(out)
        regions,_=region_hypotheses(raw,poly)
        region_sel,region_stats=region_supported_faces(v,t,poly,regions)
        row["region_analysis"]={**regions,"supported_faces":region_stats}
        if len(region_sel):
            name=ident.rsplit(":",1)[-1];used=np.unique(region_sel.ravel());remap=np.full(len(v),-1,int);remap[used]=np.arange(len(used))
            out=a.output/(name+"-region-supported-open.ply")
            write_ply(out,v[used],remap[region_sel],np.zeros(3))
            (a.output/(name+"-regions.svg")).write_text(svg_preview(v,region_sel,poly,oblique=True))
            row["region_analysis"]["ply_sha256"]=digest(out)
        rows.append(row);print("ROOF_CORE",json.dumps(row,allow_nan=False),flush=True)
    report={"authority":"local-coordinate-diagnostic-only","geometry_admitted":False,
            "origin_xyz_epsg25832_nn2000":origin.tolist(),"archive_sha256":prior["archive_sha256"],
            "photo_source_sha256":digest(source),"buildings":rows,"seconds":time.perf_counter()-start}
    (a.output/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("ROOF_CORE_SUMMARY",json.dumps({"seconds":report["seconds"],"validated":sum(r["status"]=="validated-core-hypothesis" for r in rows),
          "previously_unresolved_validated":sum(r["status"]=="validated-core-hypothesis" and not r["previous_exported"] for r in rows),
          "unresolved_with_validated_regions":sum(r["region_analysis"]["status"]=="partial-validated-regions" and not r["previous_exported"] for r in rows),
          "unresolved_validated_regions":sum(r["region_analysis"].get("validated_regions",0) for r in rows if not r["previous_exported"])}),flush=True)
if __name__=="__main__":main()
