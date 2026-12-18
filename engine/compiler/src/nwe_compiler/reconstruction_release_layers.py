"""Shared bounded release layer extraction with actual binary digest checks."""
from pathlib import Path,PurePosixPath
import json,hashlib,stat

def extract_release_layers(z,root):
    manifests=[i for i in z.infolist() if PurePosixPath(i.filename).name=="manifest.json"]
    if len(manifests)!=1 or manifests[0].file_size>1_000_000:raise ValueError("expected one source manifest")
    m=json.loads(z.read(manifests[0]));prefix=PurePosixPath(manifests[0].filename).parent
    if prefix.is_absolute() or ".." in prefix.parts:raise ValueError("unsafe release manifest path")
    files={};total=0
    for key,layer in m["layers"].items():
        c=layer.get("coverage")
        if c is None:continue
        name=c["file"]
        if Path(name).name!=name or ":" in name or "\\" in name:raise ValueError("invalid layer path")
        info=z.getinfo(str(prefix/name))
        if info.file_size!=c["byte_size"] or info.file_size>1_000_000_000 or stat.S_ISLNK(info.external_attr>>16):raise ValueError("layer size mismatch or unsupported member")
        total+=info.file_size
        if total>8_000_000_000:raise ValueError("release extraction budget exceeded")
        target=root/name
        with z.open(info) as src,target.open("xb") as dst:
            while chunk:=src.read(1024*1024):dst.write(chunk)
        with target.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
        if sha!=c["sha256"]:raise ValueError("layer digest mismatch")
        files[key]=target
    return m,files
