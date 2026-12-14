"""Compare Kartverket direct EPSG:25832 to the staged DTM. Run after staging the viewer.
Pass a directory containing dtm-all.tif and dtm-k.tif, or an empty cache for downloads.
"""
import sys, json, hashlib, urllib.request, struct
from pathlib import Path
import numpy as np
import rasterio
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'engine/compiler/src'))
from nwe_compiler.nhm_wcs_source_candidate import WCS_ENDPOINT, WCS_COVERAGE, VERTICAL_DATUM
cache=Path(sys.argv[1])
cache.mkdir(parents=True,exist_ok=True)
base=root/'apps/world-viewer/public/nannestad-preview-1'
out=root/'engine/world/nannestad'
digest=lambda b:hashlib.sha256(b).hexdigest()
sources=[]
def raster(name,bbox,sha):
    url=f'{WCS_ENDPOINT}?service=WCS&version=1.0.0&request=GetCoverage&coverage={WCS_COVERAGE}&crs=EPSG%3A25832&bbox='+','.join(map(str,bbox))+'&format=GeoTIFF&resx=1&resy=1'
    path=cache/name
    data=path.read_bytes() if path.exists() else urllib.request.urlopen(url,timeout=90).read()
    if digest(data)!=sha:raise ValueError('Endret WCS-kilde, kontroller ny leveranse')
    if not path.exists():path.write_bytes(data)
    sources.append(dict(url=url,sha256=sha))
    with rasterio.MemoryFile(data) as mem,mem.open() as f:
        a=f.read(1)
        if (tuple(f.bounds)!=bbox or f.crs.to_epsg()!=25832 or f.res!=(1,1) or f.transform.e!=-1 or
            not np.all(np.isfinite(a)) or a.min()<100 or a.max()>250):raise ValueError(name)
        return a
new=raster('dtm-all.tif',(611000,6677000,612000,6678000),'6f7f5e3abcdcb727b69470639733179916ad57128de41ca8691216798300a8a8')
check=raster('dtm-k.tif',(611370,6677160,611530,6677280),'b63ac7fb20fc4655b3ca865fc1609e50ee8510fa1933a966e8bfd9e50576f930')
if not np.array_equal(new[720:840,370:530],check):raise ValueError('Ulik overlapp')
m=json.loads((base/'manifest.json').read_text())['terrain']
buf=(base/m['compiled_path']).read_bytes()
if digest(buf)!=m['artifact_sha256'] or buf[:8]!=b'NWEHGT01':raise ValueError('DTM')
offset=12+struct.unpack_from('<I',buf,8)[0]
h=json.loads(buf[12:offset])
if h['bounds']!=[611000,6677000,612000,6678000]:raise ValueError('bounds')
old=np.frombuffer(buf,dtype='<f4',offset=offset).reshape(1000,1000)
delta=new.astype('float64')-old
if np.max(abs(delta))>32:raise ValueError('Uventet høydeavvik')
data=np.rint(delta*1000).astype('<i2').tobytes()
info=dict(sources=sources,credit='Kartverket NHM DTM, CC BY 4.0',retrieved='2026-12-14',
    crs='EPSG:25832',verticalAssumption=VERTICAL_DATUM,bounds=h['bounds'],base=digest(buf),
    encoding='int16 LE delta mm, 1000 x 1000 north first, pixel centres',sha256=digest(data),
    rmse=float(np.sqrt(np.mean(delta**2))),absoluteP50P95Max=np.percentile(abs(delta),[50,95,100]).tolist())
(out/'dtm-comparison.bin').write_bytes(data)
(out/'dtm-comparison.json').write_text(json.dumps(info,indent=2)+'\n')
print(info['rmse'],info['absoluteP50P95Max'])
