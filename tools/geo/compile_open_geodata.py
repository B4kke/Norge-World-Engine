#!/usr/bin/env python3
"""Compile optional, source-bound environmental grids and extended NVDB data.
Run with PYTHONPATH=engine/compiler/src:tools/geo. No automatic publication.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlencode
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from pyproj import Transformer
from shapely import wkt, force_2d
from shapely.geometry import box, mapping, shape
from shapely.ops import transform
import compile_nvdb_street_detail as nv

BOUNDS = (610000, 6676000, 613000, 6679000)
CRS = "EPSG:25832"
SIZE = 300
OPEN_LICENSES = {"NLOD-1.0", "NLOD-2.0", "CC-BY-4.0", "CC0-1.0"}
# Stable identifiers verified against SVV Datakatalog; keep the existing
# accepted street-detail artifacts unchanged.
TYPES = {79:"Stikkrenne/Kulvert",83:"Kum",103:"Fartsdemper",105:"Fartsgrense",
         241:"Vegdekke",540:"Trafikkmengde",39:"Rasteplass",
         596:"Forkjørsveg",91:"Signalhode",573:"Svingerestriksjon",977:"Tillatt kjøreretning",856:"Trafikkreguleringer",487:"Holdeplassutrustning"}
USAGE = {
    79:"source_only_drainage",83:"own_point_visual",103:"matched_npc_advisory",
    105:"matched_npc_speed_cap",241:"matched_npc_surface_policy",540:"matched_two_way_population",
    39:"source_only_rest_area",596:"source_only_priority",91:"source_only_signal",
    573:"source_only_turn_restriction",977:"source_only_direction",856:"source_only_regulation",487:"source_only_stop_inventory",
}
DOMAINS = {"species": {"spruce":1,"pine":2,"broadleaf":3},
           "moisture":{"dry":1,"wet":2,"very_wet":3},
           "landcover":{"forest":1,"field":2,"wetland":3,"water":4,"bare":5,"developed":6},
           "geology":{"rock":1,"gravel":2,"clay":3,"peat":4}}
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def encode(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def compile_grid(spec, root):
    kind=spec["kind"]
    domain=DOMAINS[kind]
    path=(root/spec["path"]).resolve()
    if spec.get("license") not in OPEN_LICENSES or not all(
        isinstance(spec.get(k),str) and spec[k].strip() for k in ("source","source_url","attribution","edition")):
        raise ValueError("Open license and source evidence required")
    if not spec["source_url"].startswith("https://") or sha(path)!=spec["sha256"]:
        raise ValueError("Source URL or checksum mismatch")
    grid=np.zeros((SIZE,SIZE),dtype=np.uint8)
    affine=from_bounds(*BOUNDS,SIZE,SIZE)
    codes=spec["codes"]
    if not codes or any(v not in domain for v in codes.values()):
        raise ValueError("Explicit source code mapping required")
    if spec.get("format","raster")=="raster":
        with rasterio.open(path) as ds:
            if ds.crs is None or ds.count!=1 or ds.nodata is None:
                raise ValueError("Require single-band georeferenced raster with explicit nodata")
            src=np.full((SIZE,SIZE),np.nan,dtype=np.float64)
            reproject(source=rasterio.band(ds,1),destination=src,src_transform=ds.transform,
                      src_crs=ds.crs,src_nodata=ds.nodata,dst_transform=affine,dst_crs=CRS,
                      dst_nodata=np.nan,resampling=Resampling.nearest)
        for key,value in codes.items(): grid[src==float(key)]=domain[value]
    elif spec["format"]=="geojson":
        # GeoJSON source CRS must be declared by the operator from metadata.
        data=json.loads(path.read_text())
        if data.get("type")!="FeatureCollection": raise ValueError("Expected FeatureCollection")
        project=Transformer.from_crs(spec["crs"],CRS,always_xy=True).transform
        clip=box(*BOUNDS)
        shapes=[]
        for f in data["features"]:
            value=codes.get(str(f["properties"].get(spec["field"])))
            if value is None or not f.get("geometry"): continue
            geom=transform(project,force_2d(shape(f["geometry"])))
            if not geom.is_valid: raise ValueError("Invalid source polygon")
            if geom.geom_type not in ("Polygon","MultiPolygon"): continue
            geom=geom.intersection(clip)
            if not geom.is_empty: shapes.append((mapping(geom),domain[value]))
        if shapes:
            # Overlapping conflicting classes are unknown, not order-dependent.
            for code in sorted(set(domain.values())):
                mask=rasterize([(g,1) for g,c in shapes if c==code],out_shape=grid.shape,
                               transform=affine,fill=0,dtype="uint8") if any(c==code for _,c in shapes) else np.zeros_like(grid)
                conflict=(mask>0)&(grid!=0)&(grid!=code)
                grid[(mask>0)&(grid==0)]=code
                grid[conflict]=255
            grid[grid==255]=0
    else: raise ValueError("Unsupported source format")
    if not grid.any(): raise ValueError("No mapped coverage inside Nannestad: "+kind)
    return {"kind":kind,"values":grid.ravel().tolist(),"known_cells":int(np.count_nonzero(grid)),
            "source":{k:spec[k] for k in ("source","source_url","attribution","edition","license","sha256","codes")}}

def request_url(type_id):
    t=Transformer.from_crs(CRS,nv.SOURCE_CRS,always_xy=True)
    west,south,east,north=t.transform_bounds(*BOUNDS,densify_pts=21)
    return f"{nv.BASE}/{type_id}?"+urlencode({"kartutsnitt":",".join(str(x) for x in
        (west-2,south-2,east+2,north+2)),"srid":str(nv.SOURCE_SRID),"antall":"1000",
        "inkluderAntall":"false","inkluder":"metadata,egenskaper,lokasjon,geometri"},safe=",")

def speed_rules(obj):
    """Preserve restrictions and unknown values, including without geometry."""
    raw = obj.get("egenskaper")
    values = [p.get("verdi") for p in raw if isinstance(p,dict) and p.get("id")==2021] if isinstance(raw,list) else []
    value = values[0] if len(values)==1 else None
    if isinstance(value,str) and value.isascii() and value.isdecimal(): value=int(value)
    kmh = value if type(value) is int and 10<=value<=130 else None
    locations = (obj.get("lokasjon") or {}).get("stedfestinger") or []
    for loc in locations:
        if not isinstance(loc,dict): continue
        seq,start,end = (loc.get(k) for k in ("veglenkesekvensid","startposisjon","sluttposisjon"))
        if type(seq) is not int or seq<=0 or type(start) not in (int,float) or type(end) not in (int,float) or not 0<=start<end<=1:
            continue
        yield {"source_object_id":obj["id"],"sequence_id":seq,"start":start,"end":end,
               "kmh":kmh,"unrestricted":loc.get("retning") in (None,"BEGGE") and not loc.get("kjørefelt"),
               "direction":loc.get("retning"),"lanes":loc.get("kjørefelt")}

def volume_rules(obj):
    props=obj.get("egenskaper") or []
    if not isinstance(props,list): return
    def integer(pid,lo,hi):
        matches=[p.get("verdi") for p in props if isinstance(p,dict) and p.get("id")==pid]
        v=matches[0] if len(matches)==1 else None
        if isinstance(v,str) and v.isascii() and v.isdecimal(): v=int(v)
        return v if type(v) is int and lo<=v<=hi else None
    aadt=integer(4623,0,1000000)
    year=integer(4621,1900,2100)
    both=[p for p in props if isinstance(p,dict) and p.get("id")==12083]
    # Require explicitly two-way traffic, never halve a one-way count.
    two_way=len(both)==1 and (both[0].get("enum_id")==21001 or both[0].get("verdi")=="Ja")
    for loc in (obj.get("lokasjon") or {}).get("stedfestinger") or []:
        if not isinstance(loc,dict): continue
        seq,start,end=(loc.get(k) for k in ("veglenkesekvensid","startposisjon","sluttposisjon"))
        if type(seq) is not int or seq<=0 or type(start) not in (int,float) or type(end) not in (int,float) or not 0<=start<end<=1: continue
        yield {"source_object_id":obj["id"],"sequence_id":seq,"start":start,"end":end,
               "aadt":aadt,"year":year,"long_vehicle_percent":integer(4624,0,100),
               "unrestricted":two_way and loc.get("retning") in (None,"BEGGE") and not loc.get("kjørefelt")}

def surface_rules(obj):
    """Only documented wearing-layer categories are mapped to physics presets."""
    props=obj.get("egenskaper") or []
    if not isinstance(props,list): return
    def one(pid):
        found=[p for p in props if isinstance(p,dict) and p.get("id")==pid]
        return found[0] if len(found)==1 else {}
    layer=one(8741)
    if layer.get("enum_id")==11570 or layer.get("verdi")=="Bindlag": return
    mass=one(1216)
    enum=mass.get("enum_id")
    name=mass.get("verdi")
    asphalt_ids={3616,3624,3629,3636,3626,3628,3627,3625,3621,5282}
    asphalt_names={"Asfalt (historisk)","Asfalt","Asfaltert grus (historisk)","Støpeasfalt","Topeka","Skjelettasfalt","Asfaltbetong","Drensasfalt","Asfaltgrusbetong","Mykasfalt","Asfaltert finpukk"}
    wearing=layer.get("enum_id")==11569 or layer.get("verdi")=="Slitelag"
    material=("gravel" if enum==3615 or name=="Grus" else "asphalt" if (type(enum) is int and enum in asphalt_ids) or (isinstance(name,str) and name in asphalt_names) else None) if wearing else None
    for loc in (obj.get("lokasjon") or {}).get("stedfestinger") or []:
        if not isinstance(loc,dict): continue
        seq,start,end=(loc.get(k) for k in ("veglenkesekvensid","startposisjon","sluttposisjon"))
        if type(seq) is not int or seq<=0 or type(start) not in (int,float) or type(end) not in (int,float) or not 0<=start<end<=1: continue
        yield {"source_object_id":obj["id"],"sequence_id":seq,"start":start,"end":end,"surface":material,
               "unrestricted":loc.get("retning") in (None,"BEGGE") and not loc.get("kjørefelt")}

def compile_nvdb(fetch=nv.fetch_bytes):
    t=Transformer.from_crs(nv.SOURCE_CRS,CRS,always_xy=True).transform
    clip=box(*BOUNDS)
    features=[]; snapshots=[]; rules=[]; volumes=[]; surfaces=[]; unresolved=[]
    for type_id,name in sorted(TYPES.items()):
        objects,pages=nv.fetch_collection_pages(request_url(type_id),fetch=fetch)
        unplaced=0; count=0
        for obj in objects:
            if type_id==105: rules.extend(speed_rules(obj))
            if type_id==540: volumes.extend(volume_rules(obj))
            if type_id==241: surfaces.extend(surface_rules(obj))
            geom=obj.get("geometri") or {}
            if geom.get("srid")!=nv.SOURCE_SRID or not geom.get("wkt"):
                unplaced+=1
                unresolved.append({"type_id":type_id,"id":obj["id"],"reason":"missing_or_unaccepted_geometry","location":nv.location_snapshot(obj),"properties":nv.property_map(obj)})
                continue
            original=force_2d(wkt.loads(geom["wkt"]))
            if not original.is_valid: raise ValueError("Invalid NVDB geometry")
            clipped=transform(t,original).intersection(clip)
            if clipped.is_empty: continue
            if not all(math.isfinite(x) for x in clipped.bounds): raise ValueError("Nonfinite geometry")
            features.append({"type_id":type_id,"type_name":name,"id":obj["id"],
                "geometry":mapping(clipped),"own_geometry":geom.get("egengeometri") is True,
                "properties":nv.property_map(obj),"location":nv.location_snapshot(obj),
                "source_geometry_metadata":{k:v for k,v in geom.items() if k!="wkt"}})
            count+=1
        snapshots.append({"type_id":type_id,"objects":len(objects),"emitted":count,
                          "unplaced":unplaced,"outside_clip":len(objects)-count-unplaced,"runtime_usage":USAGE[type_id],**pages})
    features.sort(key=lambda f:(f["type_id"],f["id"]))
    return {"features":features,"snapshots":snapshots,"unresolved":unresolved,"surface_rules":sorted(surfaces,key=lambda r:(r["sequence_id"],r["start"],r["end"],r["source_object_id"])),"volume_rules":sorted(volumes,key=lambda r:(r["sequence_id"],r["start"],r["end"],r["source_object_id"])),"speed_rules":sorted(rules,key=lambda r:(r["sequence_id"],r["start"],r["end"],r["source_object_id"])),"license":"NLOD-1.0",
            "attribution":"Inneholder data under norsk lisens for offentlige data (NLOD) tilgjengeliggjort av Statens vegvesen."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs",type=Path,help="JSON array of source specifications")
    p.add_argument("--nvdb",action="store_true",help="Explicitly acquire extended NVDB")
    p.add_argument("--output",type=Path,default=Path("engine/world/nannestad/open-geodata"))
    args=p.parse_args()
    if not (args.inputs or args.nvdb): p.error("Select --inputs and/or --nvdb")
    layers=[compile_grid(s,args.inputs.parent) for s in json.loads(args.inputs.read_text())] if args.inputs else []
    if len({l["kind"] for l in layers})!=len(layers): raise ValueError("Duplicate layer kind")
    payload={"schema":"nwe.open-geodata/1","crs":CRS,"bounds":BOUNDS,"size":SIZE,
             "layers":layers,"nvdb":compile_nvdb() if args.nvdb else None}
    raw=encode(payload)
    manifest=encode({"schema":"nwe.open-geodata-manifest/1","sha256":hashlib.sha256(raw).hexdigest(),
                     "bytes":len(raw)})
    args.output.mkdir(parents=True,exist_ok=True)
    for name,data in [("payload.json",raw),("manifest.json",manifest)]:
        temp=args.output/(name+".tmp"); temp.write_bytes(data); temp.replace(args.output/name)
    print("Compiled",len(layers),"environment layers; NVDB",len(payload["nvdb"]["features"]) if payload["nvdb"] else "not requested")
if __name__=="__main__": main()
