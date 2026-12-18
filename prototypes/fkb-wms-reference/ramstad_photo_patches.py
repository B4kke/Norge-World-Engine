"""Reuse exact successful photo-first mesh; export individual open 3D patches."""
import argparse,hashlib,json,zipfile,time,html,urllib.parse
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from shapely.geometry import shape
from dataclasses import asdict
from photo_surface_patches import photo_grid,missing_support
from nwe_compiler.reconstruction_ingest import align_raster
from nwe_compiler.reconstruction_release_layers import extract_release_layers
from nwe_compiler.reconstruction_release_building_probe import source_record
from ramstad_review import read_evidence,square_bbox,map_params
from probe import ENDPOINT
from photo_first_surface import write_ply
from photo_surface_patches import read_ply,terrain_at,extract_patch,svg_preview

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    p=argparse.ArgumentParser()
    for k in ("evidence","archive","photo-first","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    baseline=json.loads((a.photo_first/"report.json").read_text())
    sha=digest(a.archive)
    if sha!=prior["archive_sha256"] or sha!=baseline["archive_sha256"] or baseline["osm_sha256"]!=prior["osm"]["raw_sha256"]:
        raise ValueError("source identity mismatch")
    if baseline["source_run"]!=49934374741 or baseline["canonical_geometry_modified"] or baseline["mesh"]["closed_shell"]:
        raise ValueError("not the expected baseline")
    origin=np.asarray(baseline["origin_xyz_epsg25832_nn2000"])
    meshpath=a.photo_first/"photo-2022-open-surface.ply"
    v,t=read_ply(meshpath,origin)
    if len(v)!=baseline["mesh"]["vertices"] or len(t)!=baseline["mesh"]["triangles"]:raise ValueError("mesh counts differ")
    grid=photo_grid(baseline["bounds_epsg25832"])
    folder=a.evidence/"ramstad-kartverket-1km"/sample["photo"]
    context=[(f["id"],shape(f["geometry"])) for f in json.loads((folder/"footprints.json").read_text())["features"]]
    with TemporaryDirectory() as tmp,zipfile.ZipFile(a.archive) as z:
        m,files=extract_release_layers(z,Path(tmp))
        src=source_record("dtm-2pkt",m["layers"]["dtm-2pkt"],files["dtm-2pkt"])
        ground,_=align_raster(files["dtm-2pkt"],grid,src)
    raw_path=a.photo_first/"photo-2022-original-returns.ply"
    raw,_=read_ply(raw_path,origin)
    if len(raw)!=baseline["mesh"]["raw_returns"]:raise ValueError("raw return count mismatch")
    raw_height=raw[:,2]-terrain_at(raw,grid,ground)
    relative=v[:,2]-terrain_at(v,grid,ground)
    output=a.output;output.mkdir(parents=True,exist_ok=True)
    page=['<!doctype html><html lang="nb"><meta charset="utf-8"><title>Ramstad – observed building surfaces</title><style>body{font:16px system-ui;margin:24px;max-width:1500px}section{border-top:1px solid #ccc;margin:24px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}img,svg{width:100%;background:#f2f5f7}figure{margin:0}small{color:#555}</style><h1>Ramstad – observed 2022 building-area surfaces</h1><p>Open elevated photo surfaces, not classified roofs or finished houses. Dashed orange = OSM attribution outline. FKB shown as original live map, not used for geometry. © Kartverket / Geovekst, © OpenStreetMap contributors. PLY coordinates are local east/north/up, common origin in report.json.</p>']
    rows=[];ownership=set()
    for ident,f in sorted(features.items(),key=lambda x:(records[x[0]]["exported"],x[0])):
        poly=shape(f["geometry"])
        near=[g for k,g in context if k!=ident and poly.buffer(1.8).intersects(g)]
        pv,pt,stats,face_ids=extract_patch(v,t,relative,poly,near)
        stats["uncovered_footprint"]=missing_support(raw,raw_height,poly,pv,pt)
        overlap=ownership.intersection(face_ids.tolist())
        if overlap:raise ValueError("source face assigned to multiple buildings")
        ownership.update(face_ids.tolist())
        slug=ident.rsplit(":",1)[-1]
        path=output/(slug+".ply");write_ply(path,pv,pt,origin)
        bbox=square_bbox(list(poly.exterior.coords),margin=3.,minimum=12.)
        top=svg_preview(pv,pt,poly,bounds=bbox);oblique=svg_preview(pv,pt,poly,oblique=True)
        (output/(slug+"-top.svg")).write_text(top);(output/(slug+"-oblique.svg")).write_text(oblique)
        url=ENDPOINT+"?"+urllib.parse.urlencode(map_params("fkb_bygning",bbox,512))
        row={"source_id":ident,"previous_exported":records[ident]["exported"],**stats,"ply":path.name,
             "ply_sha256":digest(path),"reference_url":url}
        rows.append(row)
        page.append(f'<section><h2>{html.escape(ident)} {"(unresolved)" if not records[ident]["exported"] else "(existing shell)"}</h2><p>{stats.get("faces",0)} faces; {stats.get("core_coverage",0):.1%} footprint coverage; {stats.get("components",0)} connected components. <a href="{path.name}">PLY</a></p><div class="grid"><figure><figcaption>Photo surface · oblique</figcaption><img src="{slug}-oblique.svg"></figure><figure><figcaption>Photo surface · top / OSM</figcaption><img src="{slug}-top.svg"></figure><figure><figcaption>FKB · live reference, same extent</figcaption><img loading="lazy" src="{html.escape(url,quote=True)}"><small>© Kartverket / Geovekst</small></figure></div></section>')
        print("PHOTO_PATCH",json.dumps(row,allow_nan=False),flush=True)
    report={"source_run":50073897748,"source_head":"b71b668d322999ac4a6b1ac6609cf04267f81dfa","archive_sha256":sha,
            "osm_sha256":prior["osm"]["raw_sha256"],"source_mesh_sha256":digest(meshpath),"raw_sha256":digest(raw_path),
            "origin_xyz_epsg25832_nn2000":origin.tolist(),"ground_source":src,"ground_grid":asdict(grid),
            "ground_valid_cells":int(np.isfinite(ground).sum()),
            "canonical_geometry_modified":False,"buildings":rows,"seconds":time.perf_counter()-start}
    (output/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    (output/"index.html").write_text("".join(page)+"</html>")
    print("PHOTO_PATCH_SUMMARY",json.dumps({"seconds":report["seconds"],"buildings":len(rows),
          "with_patches":sum(r["faces"]>0 for r in rows),"unresolved_with_patches":sum(r["faces"]>0 and not r["previous_exported"] for r in rows),
          "unresolved_faces":sum(r["faces"] for r in rows if not r["previous_exported"])}),flush=True)
if __name__=="__main__":main()
