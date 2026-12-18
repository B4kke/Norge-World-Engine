"""Close exact phase-48 patches against DTM, preserving their observed top."""
import argparse,hashlib,json,zipfile,time
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from shapely.geometry import shape
from dataclasses import asdict
from photo_surface_patches import photo_grid
from nwe_compiler.reconstruction_ingest import align_raster
from nwe_compiler.reconstruction_release_layers import extract_release_layers
from nwe_compiler.reconstruction_release_building_probe import source_record
from ramstad_review import read_evidence
from photo_surface_patches import read_ply,terrain_at
from photo_first_surface import write_ply
from photo_patch_closure import close_patch

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser()
    for k in ("evidence","archive","photo-first","patches","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    report=json.loads((a.patches/"report.json").read_text())
    sha=digest(a.archive)
    if sha!=prior["archive_sha256"] or sha!=report["archive_sha256"] or report["osm_sha256"]!=prior["osm"]["raw_sha256"]:
        raise ValueError("source mismatch")
    if report["source_run"]!=50073897748 or report["canonical_geometry_modified"]:raise ValueError("unexpected patch lineage")
    origin=np.asarray(report["origin_xyz_epsg25832_nn2000"])
    # Pinned phase 48 predates ground_grid. Recover it from the same phase 47 input.
    photo=json.loads((a.photo_first/"report.json").read_text())
    if (photo["archive_sha256"]!=sha or photo["osm_sha256"]!=report["osm_sha256"]
            or not np.array_equal(photo["origin_xyz_epsg25832_nn2000"],origin)
            or digest(a.photo_first/"photo-2022-open-surface.ply")!=report["source_mesh_sha256"]):
        raise ValueError("photo source mismatch")
    grid=photo_grid(photo["bounds_epsg25832"])
    if "ground_grid" in report and report["ground_grid"]!=asdict(grid):
        raise ValueError("ground grid mismatch")
    patch_rows={x["source_id"]:x for x in report["buildings"]}
    if set(patch_rows)!=set(features):raise ValueError("ownership mismatch")
    patches={}
    for ident,row in patch_rows.items():
        path=a.patches/row["ply"]
        if digest(path)!=row["ply_sha256"]:raise ValueError("patch hash mismatch")
        v,t=read_ply(path,origin)
        if len(t)!=row["faces"]:raise ValueError("patch face count mismatch")
        patches[ident]=(v,t)
    with TemporaryDirectory() as tmp,zipfile.ZipFile(a.archive) as z:
        m,files=extract_release_layers(z,Path(tmp))
        src=source_record("dtm-2pkt",m["layers"]["dtm-2pkt"],files["dtm-2pkt"])
        ground,_=align_raster(files["dtm-2pkt"],grid,src)
    valid_cells=int(np.isfinite(ground).sum())
    if src!=report["ground_source"] or report.get("ground_valid_cells",valid_cells)!=valid_cells:
        raise ValueError("ground source or support mismatch")
    a.output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for ident,(v,t) in sorted(patches.items()):
        verts,faces,result=close_patch(v,t,terrain_at(v,grid,ground),shape(features[ident]["geometry"]))
        row={"source_id":ident,"previous_exported":records[ident]["exported"],**result}
        if verts is not None:
            path=a.output/(ident.rsplit(":",1)[-1]+"-diagnostic-volume.ply")
            write_ply(path,verts,faces,origin)
            row.update(ply=path.name,ply_sha256=digest(path))
        rows.append(row);print("PHOTO_CLOSURE",json.dumps(row,allow_nan=False),flush=True)
    out={"source_run":50087196569,"source_head":"12441ad7e06e19bf5f427092a414d391967b93d9",
         "archive_sha256":sha,"osm_sha256":report["osm_sha256"],"ground_source":src,
         "ground_grid":asdict(grid),"ground_valid_cells":valid_cells,
         "origin_xyz_epsg25832_nn2000":origin.tolist(),"canonical_geometry_modified":False,
         "buildings":rows,"seconds":time.perf_counter()-start}
    (a.output/"report.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    print("PHOTO_CLOSURE_SUMMARY",json.dumps({"seconds":out["seconds"],"closed":sum(r["status"]=="closed-diagnostic-volume" for r in rows),
        "previously_unresolved_closed":sum(r["status"]=="closed-diagnostic-volume" and not r["previous_exported"] for r in rows),
        "previously_unresolved_review_eligible":sum(r.get("building_review_eligible",False) and not r["previous_exported"] for r in rows)}),flush=True)
if __name__=="__main__":main()
