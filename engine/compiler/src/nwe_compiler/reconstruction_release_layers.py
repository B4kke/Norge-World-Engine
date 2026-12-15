"""Shared bounded release layer extraction with actual binary digest checks."""
from pathlib import Path,PurePosixPath
import json,hashlib

def extract_release_layers(z,root):
    manifests=[i for i in z.infolist() if PurePosixPath(i.filename).name=="manifest.json"]
    if len(manifests)!=1 or manifests[0].file_size>1_000_000:raise ValueError("expected one source manifest")
    m=json.loads(z.read(manifests[0]));prefix=PurePosixPath(manifests[0].filename).parent
    files={}
    for key,layer in m["layers"].items():
        c=layer.get("coverage")
        if c is None:continue
        name=c["file"]
        if Path(name).name!=name or ":" in name or "\\" in name:raise ValueError("invalid layer path")
        info=z.getinfo(str(prefix/name))
        if info.file_size!=c["byte_size"] or info.file_size>1_000_000_000:raise ValueError("layer size mismatch")
        target=root/name
        with z.open(info) as src,target.open("xb") as dst:
            while chunk:=src.read(1024*1024):dst.write(chunk)
        with target.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
        if sha!=c["sha256"]:raise ValueError("layer digest mismatch")
        files[key]=target
    return m,files
