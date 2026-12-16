"""Bounded public FKB WMS reference smoke probe; no vector extraction.

Fetch capabilities and one small map for display-service verification only.
Keep only metadata, not the image. No compiler or runtime dependency.
"""
import argparse,json,hashlib,urllib.request,urllib.parse,xml.etree.ElementTree as ET
from pathlib import Path

ENDPOINT="https://wms.geonorge.no/skwms1/wms.fkb"
MAX_BYTES=8_000_000
def fetch(params):
    url=ENDPOINT+"?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"NWE-FORGE-WMS-reference/1.0"})
    with urllib.request.urlopen(req,timeout=25) as response:
        raw=response.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("WMS response exceeds budget")
        return raw,response.headers.get_content_type()

def local(tag):return tag.rsplit("}",1)[-1]
def children(node,name):return [x for x in node if local(x.tag)==name]
def child(node,name):return next(iter(children(node,name)),None)
def value(node,name):
    x=child(node,name)
    return x.text.strip() if x is not None and x.text else ""
def layer_inventory(root):
    cap=child(root,"Capability")
    if cap is None:raise ValueError("not WMS capabilities")
    out=[]
    def visit(node,inherited):
        crs=set(inherited)
        for x in node:
            if local(x.tag) in ("CRS","SRS") and x.text:crs.update(x.text.split())
        name=value(node,"Name");title=value(node,"Title")
        if name:out.append({"name":name,"title":title,"crs":sorted(crs),"queryable":node.attrib.get("queryable","0")})
        for x in children(node,"Layer"):visit(x,crs)
    for x in children(cap,"Layer"):visit(x,set())
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--bbox",nargs=4,type=float,default=[610700,6671000,610800,6671100],help="EPSG:25832 east,north bbox")
    a=p.parse_args()
    w,s,e,n=a.bbox
    if not (0<e-w<=500 and 0<n-s<=500):raise ValueError("bounded reference area required")
    raw,ctype=fetch({"SERVICE":"WMS","REQUEST":"GetCapabilities","VERSION":"1.3.0"})
    root=ET.fromstring(raw)
    version=root.attrib.get("version")
    layers=layer_inventory(root)
    candidates=[x for x in layers if "EPSG:25832" in x["crs"] and any(k in (x["name"]+" "+x["title"]).lower() for k in ("bygning","takkant","møne","taksprang","fasadeliv","building"))]
    report={"status":"capabilities-verified","endpoint":ENDPOINT,"version":version,
            "capabilities_sha256":hashlib.sha256(raw).hexdigest(),"layers":layers,
            "building_candidates":candidates,"authority":"as-is-reference-only-no-geometry-extraction",
            "metadata":"https://kartkatalog.geonorge.no/no/metadata/84178e68-f40d-4bb4-b9f6-9bfdee2bcc7a",
            "terms":"https://www.kartverket.no/api-og-data/vilkar-for-bruk"}
    if candidates and version in ("1.3.0","1.1.1"):
        selected=candidates[0]
        params={"SERVICE":"WMS","VERSION":version,"REQUEST":"GetMap","LAYERS":selected["name"],"STYLES":"",
                "CRS" if version=="1.3.0" else "SRS":"EPSG:25832","BBOX":",".join(map(str,a.bbox)),
                "WIDTH":512,"HEIGHT":512,"FORMAT":"image/png","TRANSPARENT":"TRUE"}
        try:
            image,mime=fetch(params)
            if mime!="image/png" or not image.startswith(b"\x89PNG\r\n\x1a\n"):raise ValueError("not PNG")
            report.update(status="map-response-verified",map_layer=selected["name"],map_bytes=len(image),
                          bbox_epsg25832=a.bbox,map_size=[512,512],map_sha256=hashlib.sha256(image).hexdigest(),
                          map_url=ENDPOINT+"?"+urllib.parse.urlencode(params))
        except Exception as exc:report["map_error"]=str(exc)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="layers"},ensure_ascii=False))
    if report["status"]!="map-response-verified":raise SystemExit("reference map response not verified")
if __name__=="__main__":main()
