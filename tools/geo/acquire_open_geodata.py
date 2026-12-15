#!/usr/bin/env python3
"""Acquire reviewed open geographic files without credentials, then compile.
An approved manifest is required: no guessed URL, license, file member or hash.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
import zipfile

HOSTS=("geonorge.no","kartverket.no","nibio.no","ngu.no","nve.no","miljodirektoratet.no")
LICENSES={"NLOD-1.0","NLOD-2.0","CC-BY-4.0","CC0-1.0"}
MAX_BYTES=4*1024**3
def checked_url(url):
    parsed=urlsplit(url)
    host=parsed.hostname or ""
    if (parsed.scheme!="https" or parsed.username or parsed.password or parsed.port not in (None,443)
        or not any(host==h or host.endswith("."+h) for h in HOSTS)):
        raise ValueError("Unapproved provider URL")
    return url

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,checked_url(newurl))

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()

def pinned(value):
    if not isinstance(value,str) or not re.fullmatch("[a-f0-9]{64}",value):
        raise ValueError("Expected reviewed SHA-256")
    return value

def limited_copy(src,dst,limit):
    h=hashlib.sha256(); count=0
    for block in iter(lambda:src.read(1<<20),b""):
        count+=len(block)
        if count>limit: raise ValueError("Source exceeds byte budget")
        h.update(block);dst.write(block)
    return h.hexdigest()

def cached_file(target,expected,producer,limit):
    pinned(expected)
    if target.is_file() and target.stat().st_size<=limit and digest(target)==expected:
        return
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=".partial-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as dst:
            with producer() as src: actual=limited_copy(src,dst,limit)
        if actual!=expected: raise ValueError("Source checksum mismatch")
        os.replace(name,target)
    finally:
        Path(name).unlink(missing_ok=True)

def acquire(spec,root,opener=None):
    if spec.get("license") not in LICENSES: raise ValueError("Open redistribution license required")
    for key in ("source","edition","source_url","attribution"):
        if not isinstance(spec.get(key),str) or not spec[key].strip(): raise ValueError("Missing "+key)
    checked_url(spec["source_url"])
    url=checked_url(spec["download_url"])
    expected=pinned(spec["download_sha256"])
    final=pinned(spec["sha256"])
    suffix={"raster":".tif","geojson":".geojson"}.get(spec.get("format","raster"))
    if suffix is None: raise ValueError("Unsupported input format")
    limit=spec.get("max_bytes",MAX_BYTES)
    if type(limit) is not int or not 0<limit<=MAX_BYTES: raise ValueError("Invalid byte budget")
    target=root/(final+suffix)
    opener=opener or build_opener(SafeRedirect())
    def open_remote():
        return opener.open(Request(url,headers={"User-Agent":"NorgeWorldEngine/1 open-data compiler"}),timeout=90)
    member=spec.get("zip_member")
    if member:
        archive=root/(expected+".zip")
        cached_file(archive,expected,open_remote,limit)
        # Read exactly the reviewed member, never extract archive paths.
        with zipfile.ZipFile(archive) as z:
            matches=[i for i in z.infolist() if i.filename==member]
            if len(matches)!=1 or matches[0].is_dir() or matches[0].file_size>limit:
                raise ValueError("Missing, ambiguous or oversized archive member")
            cached_file(target,final,lambda:z.open(matches[0]),limit)
    else:
        if expected!=final: raise ValueError("Direct file hashes must match")
        cached_file(target,final,open_remote,limit)
    return {k:v for k,v in spec.items() if k not in ("download_url","download_sha256","zip_member","max_bytes")} | {"path":target.name}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("--cache",type=Path,default=Path("data/raw/open-geodata"))
    p.add_argument("--output",type=Path,default=Path("engine/world/nannestad/open-geodata"))
    p.add_argument("--nvdb",action="store_true")
    args=p.parse_args()
    specs=json.loads(args.manifest.read_text())
    if not isinstance(specs,list) or not specs: p.error("Expected nonempty reviewed source list")
    if len({s["kind"] for s in specs})!=len(specs): p.error("Duplicate domains")
    args.cache.mkdir(parents=True,exist_ok=True)
    prepared=[acquire(s,args.cache) for s in specs]
    with tempfile.NamedTemporaryFile(mode="w",suffix=".json",dir=args.cache,delete=False) as f:
        json.dump(prepared,f); name=f.name
    try:
        cmd=[sys.executable,str(Path(__file__).with_name("compile_open_geodata.py")),
             "--inputs",name,"--output",str(args.output)]
        if args.nvdb: cmd.append("--nvdb")
        subprocess.run(cmd,check=True)
    finally: Path(name).unlink(missing_ok=True)
if __name__=="__main__": main()
