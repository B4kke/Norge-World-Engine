"""Run native component graph on exact prior Ramstad inputs, without WMS extraction."""
import argparse,json,hashlib,zipfile,time,html
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from shapely.geometry import shape
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_ingest import read_las_tile,align_raster
from nwe_compiler.reconstruction_release_layers import extract_release_layers
from nwe_compiler.reconstruction_release_building_probe import source_record
from nwe_compiler.reconstruction_raw_roof import RoofPointIndex
from ramstad_review import read_evidence,square_bbox
from roof_component_graph import component_graph

def svg(poly,rows):
    bbox=square_bbox(list(poly.exterior.coords),margin=1.,minimum=5.)
    w,s,e,n=bbox
    def point(x,y):return (512*(x-w)/(e-w),512*(n-y)/(n-s))
    colors=("#3178b9","#e08b32","#299c79","#9b59b6","#c44d58","#7b8d35","#4a9da8","#9c7352")
    out=['<svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg"><rect width="512" height="512" fill="#f3f5f6"/>']
    for ring in (poly.exterior,*poly.interiors):
        d="M"+" L".join("%.2f %.2f"%point(x,y) for x,y in ring.coords)+" Z"
        out.append(f'<path d="{d}" fill="none" stroke="#222" stroke-width="2"/>')
    for x,y,i,t in rows:
        px,py=point(x,y);color=colors[i%len(colors)] if i>=0 else "#999"
        out.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{3.1 if t else 2.1}" fill="{color}" stroke="{"#111" if t else "none"}" stroke-width=".7"/>')
    return "".join(out)+"</svg>"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True);p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    with a.archive.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
    if sha!=prior["archive_sha256"]:raise ValueError("release mismatch")
    grid=Grid(**sample["grid"]);rows=[]
    page=['<!doctype html><html lang="nb"><meta charset="utf-8"><title>Ramstad roof components</title><style>body{font:16px system-ui;margin:24px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}svg{width:100%;height:auto}article{border:1px solid #ccc;padding:12px}small{color:#555}</style><h1>Ramstad – native roof component hypotheses</h1><p>Own-source support bins, not reconstructed roof outlines. Colours are plane assignments. Grey = unassigned. Black ring = holdout. No FKB geometry used.</p><div class="grid">']
    with TemporaryDirectory() as tmp,zipfile.ZipFile(a.archive) as z:
        m,files=extract_release_layers(z,Path(tmp))
        def src(k):return source_record(k,m["layers"][k],files[k])
        ground,_=align_raster(files["dtm-2pkt"],grid,src("dtm-2pkt"))
        photo=sample["photo"];xyz,cls,_=read_las_tile(files[photo],grid,src(photo))
        index=RoofPointIndex(xyz[np.isin(cls,[0,1,6])])
        for ident,f in sorted(features.items()):
            poly=shape(f["geometry"]);raw=index.query(poly,grid,ground)
            row={"source_id":ident,"previous_exported":records[ident]["exported"],**component_graph(raw,cell=.24)}
            page.append(f'<article><h2>{html.escape(ident)}</h2><small>{html.escape(row["status"])}</small>'+svg(poly,row.get("support_xy_labels",[]))+f'<p>Planes: {len(row.get("nodes",[]))}; contacts: {len(row.get("edges",[]))}; unclassified details: {len(row.get("detail_hypotheses",[]))}</p></article>')
            rows.append(row)
            print("ROOF_COMPONENT_GRAPH",json.dumps({k:v for k,v in row.items() if k!="support_xy_labels"},allow_nan=False),flush=True)
    report={"source_run":49934374741,"archive_sha256":sha,"osm_sha256":prior["osm"]["raw_sha256"],
            "photo":sample["photo"],"geometry_modified":False,"seconds":time.perf_counter()-start,"buildings":rows}
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"report.json").write_text(json.dumps(report,allow_nan=False,indent=2)+"\n")
    (a.output/"index.html").write_text("".join(page)+"</div></html>")
    from collections import Counter
    print("ROOF_COMPONENT_SUMMARY",json.dumps({"seconds":report["seconds"],"outcomes":dict(Counter(r["status"] for r in rows)),
          "unresolved_outcomes":dict(Counter(r["status"] for r in rows if not r["previous_exported"])),
          "planes":sum(len(r.get("nodes",[])) for r in rows),"contacts":sum(len(r.get("edges",[])) for r in rows),
          "unclassified_details":sum(len(r.get("detail_hypotheses",[])) for r in rows)}),flush=True)
if __name__=="__main__":main()
