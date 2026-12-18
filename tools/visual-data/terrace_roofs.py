"""Fit two roof planes from Kartverket DOM in the central Nannestad tile.

python terrace_roofs.py dom-611000-6677000.tif dtm-611000-6677000.tif
Requires NumPy, Rasterio, Shapely. Outputs presentation estimates only.
"""
import json
import hashlib
from pathlib import Path
import sys
import numpy as np
import rasterio
import shapely as geo

root = Path(__file__).resolve().parents[2]
app = root/'apps/world-viewer'
snapshot = app/'public/nannestad-preview-1'
district = json.loads((root/'engine/world/nannestad/district.json').read_bytes())
manifest = json.loads((snapshot/'manifest.json').read_bytes())
buildings = (snapshot/manifest['buildings']['compiled_path']).read_bytes()
def digest(b):
    return hashlib.sha256(b).hexdigest()

assert digest(buildings) == district['sources']['buildings']
assert digest(Path(sys.argv[1]).read_bytes()) == district['sources']['dom']
assert digest(Path(sys.argv[2]).read_bytes()) == '6f7f5e3abcdcb727b69470639733179916ad57128de41ca8691216798300a8a8'
def load(path):
    with rasterio.open(path) as f:
        assert f.crs.to_epsg()==25832 and list(f.bounds)==district['tile']['bounds'] and f.shape==(1000,1000)
        return f.read(1)
dom,dtm=[load(p) for p in sys.argv[1:3]]

def fit(p):
    x,z,xx,zz=np.rint(p.bounds).astype(int)
    j,i=np.mgrid[z:zz,x:xx]
    keep=geo.contains_xy(p.buffer(-.72),i+.5,j+.5)
    i,j=i[keep],j[keep]
    if len(i)<12:return
    tops=dom[j,i].astype('float64')
    floor=np.median(dtm[j,i])
    if np.median(tops)-floor<2.25 or np.ptp(np.percentile(tops,[10,90]))>7:return
    corners=np.asarray(p.exterior.coords[:-1])
    edges=corners-np.roll(corners,1,axis=0)
    axis=edges[np.linalg.norm(edges,axis=1).argmax()]
    axis=axis/np.linalg.norm(axis)
    best=.9
    result=None
    for cross in (axis,np.array([-axis[1],axis[0]])):
        across=corners@cross
        span=np.ptp(across)
        if not 3.2<span<21:continue
        for fraction in np.arange(.40,.61,.025):
            ridge=across.min()+span*fraction
            distance=np.abs((i+.5)*cross[0]+(j+.5)*cross[1]-ridge)
            left=across.min()-ridge
            right=across.max()-ridge
            depth=max(abs(left),right)
            if np.ptp(distance)<.5:continue
            good=np.ones(len(i),dtype='bool')
            for _ in range(3):
                if good.sum()<8:break
                m,h=np.polyfit(distance[good],tops[good],1)
                diff=np.abs(tops-m*distance-h)
                good=diff<np.percentile(diff,78)+.02
            error=np.median(diff)
            if not -.89<m<-.17 or h+m*depth-floor<2.18:continue
            if error>np.median(abs(tops-np.median(tops)))*.65:continue
            score=error+abs(fraction-.5)*.22
            if score<best and error<.32:
                best=score
                result=[round(float(v),4) for v in [cross[0],cross[1],ridge-cross.sum()*500,-m,h,depth,error]]
    return result

fits={}
for f in json.loads(buildings)['features']:
    if f['building'] not in ('house','garage','garages','detached'):continue
    p=geo.Polygon([(x-611000,6678000-y)for x,y in f['polygon']])
    data=fit(p)
    if data:fits[f['source_id']]=data
output={'columns':['east','south','center_m','pitch','ridge_NN2000_m','span_to_eave_m','median_error_m'],
        'source_dom':district['sources']['dom'],'source_buildings':district['sources']['buildings'],'roofs':fits}
(app/'src/explore/roofFits.json').write_text(json.dumps(output,indent=2)+'\n')
print(len(fits),'accepted',np.median([a[-1] for a in fits.values()]))
