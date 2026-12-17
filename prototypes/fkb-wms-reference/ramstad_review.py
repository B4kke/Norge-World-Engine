"""Ramstad reference comparison of unmodified live WMS and existing FORGE evidence.

The WMS image is never saved, digitized, or consumed by the compiler.
The HTML shows remote map images as-is beside our own OSM outline/diagnostics.
Only request metadata, response hashes and own evidence are persisted.
"""
from __future__ import annotations
import argparse, hashlib, html, json, math, struct, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from probe import ENDPOINT, fetch, layer_inventory, ET

LAYERS=("fkb_bygning","bygning","bygningsavgrensning")
PINNED_RUN=49934374741
PINNED_HEAD="c2ff979af0517b8158123fca361373f7dacb9e21"

def square_bbox(coords,margin=5.,minimum=20.):
    if not coords or not all(math.isfinite(v) for xy in coords for v in xy):
        raise ValueError("invalid extent")
    w=min(x for x,y in coords);e=max(x for x,y in coords)
    s=min(y for x,y in coords);n=max(y for x,y in coords)
    size=max(e-w,n-s,minimum)+2*margin
    if size>500:raise ValueError("reference extent exceeds 500 m")
    cx=(w+e)/2;cy=(s+n)/2
    return [cx-size/2,cy-size/2,cx+size/2,cy+size/2]

def rings(feature):
    geom=feature["geometry"]
    if geom["type"]!="Polygon":raise ValueError("unexpected footprint type")
    return geom["coordinates"]

def xy_points(feature):
    return [xy for ring in rings(feature) for xy in ring]

def edge_locations(record):
    ev=record.get("native_local_evidence") or {}
    pts=[x["xy"] for x in ev.get("unsupported_boundary_samples",[])]
    for k in ("holdout_edge_diagnostics","final_edge_diagnostics"):
        edge=ev.get(k,{}).get("failed_edge",{})
        if "xy" in edge:pts.append(edge["xy"])
    return pts

def read_evidence(root):
    area=root/"ramstad-kartverket-1km"
    report=json.loads((area/"area-report.json").read_text())
    if report["execution_status"]!="complete" or report["archive"]!="ramstad-kartverket-1km.zip":
        raise ValueError("incorrect/incomplete prior run")
    if hashlib.sha256((area/"osm-source.json").read_bytes()).hexdigest()!=report["osm"]["raw_sha256"]:
        raise ValueError("OSM snapshot hash mismatch")
    samples=[s for s in report["samples"] if "O" in s.get("variants",{})]
    if len(samples)!=1:raise ValueError("expected one Ramstad sample")
    sample=samples[0];photo=sample["photo"]
    folder=area/photo
    raw=(folder/"footprints.json").read_bytes()
    manifest=json.loads((folder/"O-manifest.json").read_text())
    if hashlib.sha256(raw).hexdigest()!=manifest["sources"]["footprints"]["sha256"]:
        raise ValueError("footprint provenance mismatch")
    features=json.loads(raw)["features"]
    owned=set(sample["owned_ids"])
    by_id={f["id"]:f for f in features if f["id"] in owned}
    records={x["source_id"]:x for x in sample["variants"]["O"]["buildings"]}
    if set(by_id)!=owned or set(records)!=owned or len(owned)!=sample["owned_count"]:
        raise ValueError("ownership mismatch")
    if sample["variants"]["N"]["ground_grid_sha256"]!=sample["variants"]["O"]["ground_grid_sha256"]:
        raise ValueError("ground changed")
    return report,sample,by_id,records

def map_params(layer,bbox,size):
    if layer not in LAYERS:raise ValueError("unreviewed WMS layer")
    return {"SERVICE":"WMS","VERSION":"1.3.0","REQUEST":"GetMap","LAYERS":layer,
            "STYLES":"","CRS":"EPSG:25832","BBOX":",".join(f"{v:.6f}" for v in bbox),
            "WIDTH":size,"HEIGHT":size,"FORMAT":"image/png","TRANSPARENT":"TRUE"}

def request_map(layer,bbox,size):
    params=map_params(layer,bbox,size)
    result={"layer":layer,"bbox_epsg25832":bbox,"image_size":[size,size],
            "pixel_m":(bbox[2]-bbox[0])/size,"url":ENDPOINT+"?"+urllib.parse.urlencode(params)}
    try:
        raw,mime=fetch(params)
        if mime!="image/png" or not raw.startswith(b"\x89PNG\r\n\x1a\n") or raw[12:16]!=b"IHDR":
            raise ValueError("not a PNG map response")
        if struct.unpack(">II",raw[16:24])!=(size,size):raise ValueError("unexpected image dimensions")
        result.update(status="png-response-verified",bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    except Exception as exc:result.update(status="unavailable",error=str(exc))
    return result

def own_svg(bbox,features,records,selected=None):
    w,s,e,n=bbox
    def p(xy):return ((xy[0]-w)*512/(e-w),(n-xy[1])*512/(n-s))
    output=['<svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="OSM outlines and FORGE failures"><rect width="512" height="512" fill="#f3f5f6"/>']
    for ident,f in sorted(features.items()):
        path=" ".join("M"+" L".join("%.2f %.2f"%p(xy) for xy in ring)+" Z" for ring in rings(f))
        color="#257759" if records[ident]["exported"] else "#b86028"
        width=2 if selected is None or selected==ident else 1
        output.append(f'<path d="{path}" fill="{color}" fill-opacity=".16" stroke="{color}" stroke-width="{width}" fill-rule="evenodd"><title>{html.escape(ident)}</title></path>')
        for xy in edge_locations(records[ident]):
            x,y=p(xy)
            output.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="#b22222" stroke="white" stroke-width="1"><title>FORGE edge rejection</title></circle>')
    return "".join(output)+"</svg>"

def map_panel(m):
    u=html.escape(m["url"],quote=True)
    title=html.escape(m["layer"])
    status=html.escape(m["status"])
    return f'<figure><figcaption>{title} · {status}</figcaption><a href="{u}" target="_blank" rel="noopener"><img src="{u}" loading="lazy" alt="{title} – live WMS"></a><small>© Kartverket / Geovekst · live, unmodified</small></figure>'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    prior,sample,features,records=read_evidence(a.evidence)
    raw,_=fetch({"SERVICE":"WMS","VERSION":"1.3.0","REQUEST":"GetCapabilities"})
    root=ET.fromstring(raw)
    if root.attrib.get("version")!="1.3.0":raise ValueError("unexpected WMS version")
    available={x["name"]:x for x in layer_inventory(root)}
    if any(k not in available or "EPSG:25832" not in available[k]["crs"] for k in LAYERS):
        raise ValueError("required WMS layer unavailable")
    overview=square_bbox([xy for f in features.values() for xy in xy_points(f)],margin=8.,minimum=100.)
    unresolved=[ident for ident,r in sorted(records.items()) if not r["exported"]]
    tasks=[("overview",layer,overview,1024) for layer in LAYERS]
    for ident in unresolved:
        bbox=square_bbox(xy_points(features[ident]),margin=5.)
        tasks.append((ident,"fkb_bygning",bbox,512))
        tasks.append((ident,"bygningsavgrensning",bbox,512))
    if len(tasks)>32:raise ValueError("too many bounded reference requests")
    with ThreadPoolExecutor(max_workers=3) as pool:
        maps=list(pool.map(lambda t:{"target":t[0],**request_map(*t[1:])},tasks))
    output=a.output;output.mkdir(parents=True,exist_ok=True)
    rows=[]
    for ident in unresolved:
        r=records[ident]
        ev=r.get("native_exterior_evidence") or r.get("native_local_evidence") or {}
        rows.append({"source_id":ident,"reason":ev.get("reason") or r.get("preview_reason"),
                     "edge_locations_epsg25832":edge_locations(r),"native_local_evidence":r.get("native_local_evidence"),
                     "native_exterior_evidence":r.get("native_exterior_evidence")})
    result={"status":"reference-only","source_run":PINNED_RUN,"source_head":PINNED_HEAD,
            "archive_sha256":prior["archive_sha256"],"osm_sha256":prior["osm"]["raw_sha256"],
            "capabilities_sha256":hashlib.sha256(raw).hexdigest(),"owned":len(records),
            "exported":sum(r["exported"] for r in records.values()),"unresolved":rows,
            "maps":maps,"successful_responses":sum(m["status"]=="png-response-verified" for m in maps),
            "geometry_modified":False,"wms_image_content_inspected":False,
            "authority":"unmodified-reference-display-not-vector-data-or-survey",
            "terms":"https://www.kartverket.no/api-og-data/vilkar-for-bruk"}
    (output/"report.json").write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    page=['<!doctype html><html lang="nb"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ramstad · FORGE / FKB reference</title><style>body{font:16px system-ui;max-width:1440px;margin:auto;padding:24px;color:#18252e}h1,h2{letter-spacing:-.03em}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}figure{margin:0}img,svg{display:block;width:100%;height:auto;background:#f3f5f6;border:1px solid #cdd3d8}figcaption{font-weight:600;margin-bottom:8px}small{display:block;color:#52616b}section{margin-top:28px;padding-top:16px;border-top:1px solid #d2d9dd}code{overflow-wrap:anywhere}</style><h1>Ramstad – FKB / FORGE</h1>']
    page.append(f'<p>Run {PINNED_RUN} · {result["exported"]}/{result["owned"]} closed previews. Green = exported OSM outline; orange = unresolved; red = recorded native TIN edge failure. WMS panels are original live maps at the identical extent; no extraction or inferred height.</p><p>© <a href="https://www.kartverket.no/">Kartverket</a> / Geovekst · © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · <a href="{result["terms"]}">Terms</a>. Internet access required to display WMS. Live maps can change after the probe.</p>')
    page.append('<section><h2>Overview</h2><div class="grid"><figure><figcaption>FORGE / OSM</figcaption>'+own_svg(overview,features,records)+'</figure>'+''.join(map_panel(m) for m in maps if m["target"]=="overview")+'</div></section>')
    for r in rows:
        ident=r["source_id"];ms=[m for m in maps if m["target"]==ident];bbox=ms[0]["bbox_epsg25832"]
        page.append('<section><h2>'+html.escape(ident)+'</h2><p>'+html.escape(str(r["reason"]))+'</p><div class="grid"><figure><figcaption>FORGE / OSM</figcaption>'+own_svg(bbox,features,records,ident)+'</figure>'+''.join(map_panel(m) for m in ms)+'</div></section>')
    page.append('</html>')
    (output/"index.html").write_text("".join(page))
    print("RAMSTAD_FKB_REFERENCE",json.dumps({k:result[k] for k in ("owned","exported","successful_responses","geometry_modified","wms_image_content_inspected")}))
    for m in maps:print("RAMSTAD_WMS_MAP",json.dumps(m,ensure_ascii=False))
    if result["successful_responses"]!=len(maps):raise SystemExit("one or more map responses unavailable")

if __name__=="__main__":main()
