"""Enumerate all FKB WMS building-related layers and styles at Ramstad.

Reference display only. Do not digitize, retain map bytes, or import feature
geometry. One standard GetFeatureInfo query per selected public layer checks
the public inspection interface; only format/status/field names are recorded.
"""
import argparse,json,hashlib,urllib.parse,struct
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from probe import ENDPOINT,fetch,ET,child,children,value,local
from ramstad_review import read_evidence,square_bbox,xy_points

TOKENS=("bygn","takk","takr","takover","møne","mone","fasade","grunnmur","veranda","terrass","balkong","pipe","skorstein","trapp","låvebru","lavebru","building","roof","hjelpelinje")
def inventory(root):
    cap=child(root,"Capability")
    if cap is None:raise ValueError("missing Capability")
    rows=[]
    def visit(node,ancestors,crs,styles,queryable):
        name=value(node,"Name");title=value(node,"Title")
        path=ancestors+[name or title]
        crs=set(crs)
        for item in children(node,"CRS")+children(node,"SRS"):
            if item.text:crs.update(item.text.split())
        styles=dict(styles)
        for item in children(node,"Style"):
            k=value(item,"Name")
            if k:styles[k]={"name":k,"title":value(item,"Title")}
        queryable=node.attrib.get("queryable",queryable)
        if name:
            rows.append({"name":name,"title":title,"path":path,"crs25832":"EPSG:25832" in crs,
                         "queryable":queryable=="1","styles":list(styles.values()),
                         "child_count":len(children(node,"Layer"))})
        for item in children(node,"Layer"):visit(item,path,crs,styles,queryable)
    for item in children(cap,"Layer"):visit(item,[],set(),{}, "0")
    req=child(cap,"Request")
    fi=child(req,"GetFeatureInfo") if req is not None else None
    formats=[x.text for x in children(fi,"Format")] if fi is not None else []
    return rows,formats

def relevant(row):
    # Includes descendants of the FKB Bygning group even when the leaf's
    # spelling doesn't contain any known building token.
    return row["crs25832"] and any(t in " ".join(row["path"]+[row["title"]]).lower() for t in TOKENS)

def params(layer,bbox,size=1024):
    return {"SERVICE":"WMS","VERSION":"1.3.0","REQUEST":"GetMap","LAYERS":layer,"STYLES":"",
            "CRS":"EPSG:25832","BBOX":",".join(f"{v:.6f}" for v in bbox),"WIDTH":size,"HEIGHT":size,
            "FORMAT":"image/png","TRANSPARENT":"TRUE"}

def map_probe(row,bbox):
    p=params(row["name"],bbox)
    result={"name":row["name"],"title":row["title"],"status":"unavailable","url":ENDPOINT+"?"+urllib.parse.urlencode(p)}
    try:
        image,mime=fetch(p)
        if mime!="image/png" or image[:8]!=b"\x89PNG\r\n\x1a\n" or image[12:16]!=b"IHDR":
            raise ValueError("invalid map response")
        if struct.unpack(">II",image[16:24])!=(1024,1024):raise ValueError("size mismatch")
        result.update(status="png-response-verified",bytes=len(image),sha256=hashlib.sha256(image).hexdigest())
    except Exception as exc:result["error"]=str(exc)
    return result

def feature_probe(row,bbox,xy,fmt):
    # Normal single-point map-identify request, not a coverage scan.
    # Do not store any returned object coordinates or attribute values.
    w,s,e,n=bbox
    i=int((xy[0]-w)/(e-w)*1024);j=int((n-xy[1])/(n-s)*1024)
    if not 0<=i<1024 or not 0<=j<1024:raise ValueError("identify outside map")
    p=params(row["name"],bbox)
    p.update(REQUEST="GetFeatureInfo",QUERY_LAYERS=row["name"],I=i,J=j,INFO_FORMAT=fmt,FEATURE_COUNT=1)
    out={"name":row["name"],"format_requested":fmt,"status":"unavailable"}
    try:
        raw,mime=fetch(p)
        out.update(mime=mime,bytes=len(raw),status="response-received")
        if "json" in mime or fmt=="application/json":
            doc=json.loads(raw)
            features=doc.get("features",[]) if isinstance(doc,dict) else []
            out["feature_count"]=len(features)
            out["property_names"]=sorted({k for f in features for k in (f.get("properties") or {})})
            out["geometry_types"]=sorted({f["geometry"]["type"] for f in features if isinstance(f.get("geometry"),dict) and "type" in f["geometry"]})
        elif "xml" in mime or "gml" in mime or "xml" in fmt or "gml" in fmt:
            doc=ET.fromstring(raw)
            out["xml_root"]=local(doc.tag)
            out["element_names"]=sorted({local(e.tag) for e in doc.iter()})[:100]
            if "exception" in local(doc.tag).lower():out["status"]="service-exception"
    except Exception as exc:out.update(status="unavailable",error=type(exc).__name__)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    _,sample,features,records=read_evidence(a.evidence)
    bbox=square_bbox([xy for f in features.values() for xy in xy_points(f)],margin=8.,minimum=100.)
    raw,_=fetch({"SERVICE":"WMS","VERSION":"1.3.0","REQUEST":"GetCapabilities"})
    root=ET.fromstring(raw)
    if root.attrib.get("version")!="1.3.0":raise ValueError("unsupported WMS version")
    all_rows,formats=inventory(root)
    selected=[r for r in all_rows if relevant(r)]
    if not selected or len(selected)>40:raise ValueError("missing or excessive building layer count")
    with ThreadPoolExecutor(max_workers=3) as pool:maps=list(pool.map(lambda r:map_probe(r,bbox),selected))
    # Standard identify only on one unresolved footprint at a known
    # point from our own OSM geometry. No returned values retained.
    ident=next(i for i in sorted(records) if not records[i]["exported"])
    coords=features[ident]["geometry"]["coordinates"][0][:-1]
    xy=[sum(c[k] for c in coords)/len(coords) for k in (0,1)]
    fmt=next((f for f in formats if f in ("application/json","application/vnd.ogc.gml","text/xml")),None)
    query_layers=[r for r in selected if r["queryable"] and r["name"] in ("bygning","bygningsavgrensning","fkb_bygning","beskrivendebygningslinje","bygningslinje","bygningsvedheng")]
    identifies=[feature_probe(r,bbox,xy,fmt) for r in query_layers] if fmt else []
    report={"authority":"live-wms-reference-only-no-geometry-extraction","all_layer_count":len(all_rows),
            "all_layers":all_rows,"selected_layers":selected,"map_responses":maps,
            "featureinfo_formats":formats,"featureinfo_metadata":identifies,
            "bbox_epsg25832":bbox,"capabilities_sha256":hashlib.sha256(raw).hexdigest(),
            "geometry_modified":False,"map_content_visually_inspected":False}
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    import html
    page=['<!doctype html><html lang="nb"><meta charset="utf-8"><title>Ramstad FKB lag</title><style>body{font:16px system-ui;margin:24px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px}figure{margin:0}img{width:100%;background:#f4f5f6;border:1px solid #ccc}</style><h1>Ramstad – alle relevante FKB-kartlag</h1><p>Originale kartbilder. © Kartverket / Geovekst. Samme kartutsnitt i alle paneler. Ingen vektorisering.</p><div class="grid">']
    for m in maps:
        url=html.escape(m["url"],quote=True)
        page.append('<figure><figcaption>'+html.escape(m["name"]+" – "+m["title"])+'</figcaption><a href="'+url+'"><img loading="lazy" src="'+url+'"></a></figure>')
    page.append("</div></html>")
    (a.output/"index.html").write_text("".join(page))
    print("FKB_LAYER_INVENTORY",json.dumps({"total":len(all_rows),"selected":selected,"formats":formats},ensure_ascii=False),flush=True)
    for m in maps:print("FKB_LAYER_MAP",json.dumps(m,ensure_ascii=False),flush=True)
    for r in identifies:print("FKB_IDENTIFY_METADATA",json.dumps(r,ensure_ascii=False),flush=True)
    print("FKB_LAYER_SUMMARY",json.dumps({"selected":len(selected),"png_verified":sum(m["status"]=="png-response-verified" for m in maps),"identify_requests":len(identifies)}),flush=True)
if __name__=="__main__":main()
