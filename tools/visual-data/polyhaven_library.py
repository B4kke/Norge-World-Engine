"""Poly Haven acquisition adapter. Local, explicit selection, no runtime HTTP.
Use existing NWE catalog rather than replacing renderer material contracts.
"""
from __future__ import annotations
import argparse,hashlib,json,re,time
from pathlib import Path,PurePosixPath
from tempfile import TemporaryDirectory
from urllib.parse import urlparse,unquote
from urllib.request import Request,build_opener,HTTPRedirectHandler

UA="NorgeWorldEngine-AssetPipeline/1.0"
API="https://api.polyhaven.com"
HOSTS={"api.polyhaven.com","dl.polyhaven.org","dl.polyhaven.com","cdn.polyhaven.com"}
def checked_url(url):
    p=urlparse(url)
    if p.scheme!="https" or p.hostname not in HOSTS or p.username or p.password or p.port not in (None,443):
        raise ValueError("unapproved asset URL")
    return url
class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,checked_url(newurl))
def request(url):
    return build_opener(SafeRedirect()).open(Request(checked_url(url),headers={"User-Agent":UA}),timeout=60)
def api(path):
    with request(API+path) as f:
        raw=f.read(32*1024*1024+1)
    if len(raw)>32*1024*1024:raise ValueError("API response budget exceeded")
    time.sleep(.25)
    return json.loads(raw)
def identifier(s):
    if not isinstance(s,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",s):raise ValueError("invalid asset id")
    return s
def relative(s):
    if not isinstance(s,str) or not s or "\\" in s or ":" in s or any(ord(c)<32 for c in s):
        raise ValueError("unsafe asset path")
    p=PurePosixPath(s)
    if p.is_absolute() or any(x in ("..",".","") for x in s.split("/")):raise ValueError("unsafe asset path")
    return p.as_posix()
def descriptor(rec):
    url=checked_url(rec["url"]);size=rec["size"];md5=rec["md5"]
    if type(size)!=int or not 0<size<=2_000_000_000 or not re.fullmatch("[a-fA-F0-9]{32}",md5):
        raise ValueError("invalid source file metadata")
    return {"url":url,"byte_size":size,"md5":md5.lower()}
def build_plan(selection,catalog,get_files,*,max_bytes):
    if type(max_bytes)!=int or max_bytes<=0:raise ValueError("invalid byte budget")
    files={};assets={};total=0
    for a in selection:
        ident=identifier(a["asset_id"]);variant=identifier(a["variant"])
        key=ident+"/"+variant
        if key in assets:raise ValueError("duplicate asset variant")
        meta=catalog[ident]
        kind=a["kind"]
        if meta["type"]!={"hdri":0,"texture":1,"model":2}[kind]:raise ValueError("asset type mismatch")
        selected=get_files(ident);roles={}
        for role,selector in sorted(a["files"].items()):
            identifier(role)
            if not isinstance(selector,list) or not selector:raise ValueError("explicit file selector required")
            rec=selected
            for component in selector:rec=rec[identifier(component)]
            main=relative(unquote(urlparse(rec["url"]).path.rsplit("/",1)[-1]))
            roles[role]=key+"/"+main
            entries={main:rec}
            for name,dep in rec.get("include",{}).items():
                name=relative(name)
                if name in entries:raise ValueError("duplicate dependency")
                if dep.get("include"):raise ValueError("nested dependencies require explicit support")
                entries[name]=dep
            for name,entry in entries.items():
                dest=key+"/"+name;d=descriptor(entry)
                if dest in files:
                    if files[dest]!=d:raise ValueError("conflicting dependency")
                    continue
                files[dest]=d;total+=d["byte_size"]
                if total>max_bytes:raise ValueError("download budget exceeded")
        if not roles:raise ValueError("no files selected")
        assets[key]={"asset_id":ident,"kind":kind,"variant":variant,"license":"CC0-1.0",
                     "source_page":"https://polyhaven.com/a/"+ident,"roles":roles,
                     "source_dimensions":meta.get("dimensions"),"source_files_hash":meta.get("files_hash"),
                     "attribution":"Poly Haven","authority":"presentation-only"}
    return {"schema":"nwe.polyhaven-acquisition/1","assets":assets,"files":files,"total_bytes":total,
            "license":"CC0-1.0","runtime_policy":"same-origin-local-assets-only"}
def stage(plan,output,opener=request,reuse=None):
    output=Path(output)
    if output.exists():raise ValueError("refusing overwrite")
    reuse={relative(k):Path(v) for k,v in (reuse or {}).items()}
    if not set(reuse)<=set(plan["files"]):raise ValueError("reuse entry outside plan")
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        root=Path(tmp)/"library";root.mkdir();receipt={}
        for name,d in sorted(plan["files"].items()):
            target=root/relative(name);target.parent.mkdir(parents=True,exist_ok=True)
            if name in reuse:
                source=reuse[name].resolve(strict=True)
                sha=hashlib.sha256();md5=hashlib.md5(usedforsecurity=False);size=0
                with source.open("rb") as src,target.open("xb") as dest:
                    while chunk:=src.read(1024*1024):
                        size+=len(chunk);sha.update(chunk);md5.update(chunk);dest.write(chunk)
                if size!=d["byte_size"] or md5.hexdigest()!=d["md5"]:
                    raise ValueError("reuse source checksum mismatch")
                receipt[name]={**d,"sha256":sha.hexdigest(),"reused_from":str(source)}
                continue
            sha=hashlib.sha256();md5=hashlib.md5(usedforsecurity=False);size=0
            with opener(checked_url(d["url"])) as source,target.open("xb") as dest:
                while chunk:=source.read(1024*1024):
                    size+=len(chunk)
                    if size>d["byte_size"]:raise ValueError("source length mismatch")
                    sha.update(chunk);md5.update(chunk);dest.write(chunk)
            if size!=d["byte_size"] or md5.hexdigest()!=d["md5"]:raise ValueError("source checksum mismatch")
            receipt[name]={**d,"sha256":sha.hexdigest()}
        (root/"manifest.json").write_text(json.dumps({**plan,"files":receipt},indent=2,sort_keys=True)+"\n")
        root.rename(output)
def material_catalog(receipt,bindings,root):
    """Project a verified library receipt into the existing four-role schema.
    Additional roles are preserved; existing consumers choose supported roles.
    Tile sizes are explicit presentation choices, not inferred from metadata.
    """
    required={"terrain","road_asphalt","building_walls","building_roofs"}
    if receipt.get("schema")!="nwe.polyhaven-acquisition/1" or not required<=set(bindings):
        raise ValueError("missing required material roles or acquisition receipt")
    assets={};root=Path(root).resolve()
    for role,b in sorted(bindings.items()):
        identifier(role)
        a=receipt["assets"][b["variant_key"]];size=b["tile_size_m"]
        if a["kind"]!="texture" or type(size) not in (int,float) or not 0<size<=100:
            raise ValueError("invalid texture binding")
        maps={}
        for m in ("diffuse","normal_gl","normal_dx","roughness"):
            name=relative(a["roles"][m]);d=receipt["files"][name]
            if not name.endswith(".jpg") or not re.fullmatch("[a-f0-9]{64}",d["sha256"]):
                raise ValueError("existing material catalog requires verified JPEG maps")
            file=(root/name).resolve()
            if not file.is_relative_to(root) or file.stat().st_size!=d["byte_size"]:
                raise ValueError("local material size or path mismatch")
            with file.open("rb") as stream:
                if hashlib.file_digest(stream,"sha256").hexdigest()!=d["sha256"]:raise ValueError("local material hash mismatch")
            maps[m]={"path":name,"byte_size":d["byte_size"],"md5":d["md5"],"sha256":d["sha256"]}
        assets[role]={"asset_id":a["asset_id"],"source_page":a["source_page"],"tile_size_m":size,"maps":maps}
    return {"schema":"nwe.polyhaven-material-catalog/0.1","license":"CC0-1.0",
            "license_url":"https://polyhaven.com/license","runtime_policy":"same-origin-local-assets-only",
            "texture_resolution":"selected-per-asset","assets":assets}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("selection",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--max-bytes",type=int,default=2_000_000_000)
    p.add_argument("--download",action="store_true")
    p.add_argument("--reuse",type=Path,help="JSON map of planned file to verified local file")
    p.add_argument("--material-bindings",type=Path,help="Use selection as local receipt and generate existing material catalog instead of contacting API")
    args=p.parse_args()
    selection=json.loads(args.selection.read_text())
    if args.material_bindings:
        result=material_catalog(selection,json.loads(args.material_bindings.read_text()),args.selection.parent)
        with args.output.open("x") as f:json.dump(result,f,indent=2,sort_keys=True)
        return
    catalog=api("/assets");cache={}
    def get_files(ident):
        if ident not in cache:cache[ident]=api("/files/"+ident)
        return cache[ident]
    plan=build_plan(selection,catalog,get_files,max_bytes=args.max_bytes)
    if args.download:stage(plan,args.output,reuse=json.loads(args.reuse.read_text()) if args.reuse else None)
    else:
        with args.output.open("x") as f:json.dump(plan,f,indent=2,sort_keys=True)
    print("Poly Haven:",len(plan["assets"]),"variants,",plan["total_bytes"],"bytes")
if __name__=="__main__":main()
