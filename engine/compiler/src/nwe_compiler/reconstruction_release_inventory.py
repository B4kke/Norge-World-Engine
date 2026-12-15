"""Inventory release ZIPs without treating filenames as geospatial authority.
Extract into an isolated temporary directory, reject unsafe archive entries,
record SHA-256 and actual file headers. Do not assume acquisition/datum.
"""
from __future__ import annotations
import argparse, hashlib, json, stat, zipfile
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import laspy
import numpy as np
import rasterio

MAX_UNPACKED=8_000_000_000
MAX_MEMBERS=10000

def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def inspect_file(p):
    suffix=p.suffix.lower()
    if suffix in (".las",".laz"):
        with laspy.open(p) as f:
            h=f.header;crs=h.parse_crs()
            counts=np.zeros(256,np.int64);withheld=0;scanned=0
            for points in f.chunk_iterator(500_000):
                scanned+=len(points)
                counts+=np.bincount(np.asarray(points.classification,dtype=np.uint8),minlength=256)
                withheld+=int(np.asarray(points.withheld,dtype=bool).sum())
            if scanned!=h.point_count:raise ValueError("point count differs from header")
            return {"type":"point-cloud","point_count":int(h.point_count),
                    "class_counts":{str(k):int(v) for k,v in enumerate(counts) if v},"withheld_count":withheld,
                    "bounds_xyz":[h.mins.tolist(),h.maxs.tolist()],
                    "scale_xyz":h.scales.tolist(),"point_format":h.point_format.id,
                    "dimensions":list(h.point_format.dimension_names),
                    "crs":crs.to_string() if crs else None,
                    "creation_date":str(h.creation_date),"creation_date_is_not_acquisition":True}
    if suffix in (".tif",".tiff"):
        with rasterio.open(p) as ds:
            valid_count=0;minimum=float("inf");maximum=-float("inf")
            for _,window in ds.block_windows(1):
                a=ds.read(1,window=window,masked=True).compressed()
                a=a[np.isfinite(a)];valid_count+=len(a)
                if len(a):minimum=min(minimum,float(a.min()));maximum=max(maximum,float(a.max()))
            return {"type":"raster","width":ds.width,"height":ds.height,"bands":ds.count,
                    "band1_valid_cells":valid_count,"band1_min":minimum if valid_count else None,"band1_max":maximum if valid_count else None,
                    "resolution":list(ds.res),"crs":ds.crs.to_string() if ds.crs else None,
                    "bounds":list(ds.bounds),"dtypes":list(ds.dtypes),
                    "nodata":str(ds.nodata),"tags":{k:v[:1000] for k,v in ds.tags().items()}}
    if suffix in (".json",".geojson",".xml",".txt",".md",".csv",".prj",".yaml",".yml") and p.stat().st_size<=1_000_000:
        return {"type":"metadata-text","excerpt":p.read_text(encoding="utf-8",errors="replace")[:16000]}
    return {"type":"uninspected"}

def inspect_zip(path):
    with TemporaryDirectory() as tmp,zipfile.ZipFile(path) as z:
        root=Path(tmp);infos=z.infolist()
        if len(infos)>MAX_MEMBERS or sum(i.file_size for i in infos)>MAX_UNPACKED:
            raise ValueError("archive budget exceeded")
        seen=set();records=[]
        for i in infos:
            name=PurePosixPath(i.filename)
            if (name.is_absolute() or ".." in name.parts or "\\" in i.filename
                or ":" in i.filename or stat.S_ISLNK(i.external_attr>>16)
                or str(name) in seen):raise ValueError("unsafe or duplicate archive member")
            seen.add(str(name))
            if i.is_dir():continue
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as src,p.open("xb") as dst:
                while chunk:=src.read(1024*1024):dst.write(chunk)
            records.append({"path":str(name),"bytes":p.stat().st_size,"sha256":digest(p),**inspect_file(p)})
        return {"archive":path.name,"bytes":path.stat().st_size,"sha256":digest(path),
                "members":records,"uncompressed_bytes":sum(i.file_size for i in infos)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives",nargs="+",type=Path);p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    report={"schema":"nwe.release-source-inventory/1","status":"SOURCE_INVENTORY_ONLY",
            "archives":[inspect_zip(z) for z in a.archives],
            "limitations":["Acquisition dates and vertical datum require verified metadata.",
                           "Header bounds and whole-file counts do not establish valid tile coverage.",
                           "No geometry has been reconstructed."]}
    a.output.write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    # Keep full metadata in artifact; logs show concise inventory and headers.
    for z in report["archives"]:
        print("ARCHIVE",z["archive"],z["bytes"],z["sha256"])
        for m in z["members"]:
            print("MEMBER",json.dumps({k:v for k,v in m.items() if k!="excerpt" and k!="tags"},ensure_ascii=False))
            if m.get("type")=="metadata-text" and len(m["excerpt"])<16000:
                print("METADATA",json.dumps({"path":m["path"],"excerpt":m["excerpt"]},ensure_ascii=False))
if __name__=="__main__":main()
