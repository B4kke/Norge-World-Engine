"""Bake diffuse sky visibility and two transfers of reflected daylight.
Input: matching NHM DOM, existing DTM and district. No imagery is sampled.
An azimuth sweep integrates projected horizon angles with a cosine lobe.
This is a ground-level, height-field approximation, not a full 3D lightmap.
"""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy.ndimage import gaussian_filter
import shapely

root = Path(__file__).resolve().parents[2]
district = root/'engine/world/nannestad'
bundle = root/'apps/world-viewer/public/nannestad-preview-1'
tile = json.loads((district/'district.json').read_text())
manifest = json.loads((bundle/'manifest.json').read_text())


def checked(path, name):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != tile['sources'][name]:
        raise ValueError(name)
    return data


def bake(dom_path):
    checked(dom_path,'dom')
    data = checked(bundle/manifest['terrain']['compiled_path'],'terrain')
    terrain = np.frombuffer(data, '<f4', offset=12+int.from_bytes(data[8:12], 'little')).reshape(1000,1000)
    with rasterio.open(dom_path) as dom:
        if list(dom.bounds)!=tile['tile']['bounds'] or dom.crs.to_string()!='EPSG:25832':
            raise ValueError('unaligned DOM')
        relief = dom.read(1)-terrain
        transform=dom.transform
    buildings = json.loads(checked(bundle/manifest['buildings']['compiled_path'],'buildings'))
    roofs = [shapely.Polygon(f['polygon']) for f in buildings['features']+tile['roof_candidates']]
    built = rasterize(roofs, terrain.shape, transform=transform).astype(bool)
    def pavement():
        for name in ('street','parking'):
            verts = np.array(tile['surfaces_cm_from_nw'][name]).reshape(-1,3,2)
            yield from shapely.polygons(verts*[.01,-.01]+[transform.c,transform.f])
    road=rasterize(pavement(),terrain.shape,transform=transform).astype(bool)
    # Porous canopy transmits some sky. Exclude small mobile objects on asphalt.
    canopy = (~built)&(~road)&(relief>2.2)
    height = terrain+np.where(built,relief,np.where(canopy,relief*.87,0))
    reflectance = np.empty((*terrain.shape,3),'f')
    reflectance[:]=(.16,.23,.075)
    reflectance[canopy]=(.095,.17,.047)
    reflectance[built]=(.44,.355,.265)
    reflectance[road]=(.093,.099,.11)
    h,w=terrain.shape
    receiver=terrain+.28
    sky=np.ones((h,w),'f')
    index=np.arange(h*w,dtype=np.int32).reshape(h,w)
    transfers=[]
    count=24
    # The increase in sin²(horizon) gives the projected solid angle blocked
    # by the tallest surface along each azimuth. Keep the dominant reflector.
    for a in np.arange(count)*np.pi*2/count:
        slope=np.zeros_like(sky)
        field=index.copy()
        for dist in [1,2,3,4,5,6,7,8,10,12,15,19,24,30,38,48]:
            x,y=round(dist*np.sin(a)),round(dist*np.cos(a))
            t=np.s_[max(0,-y):min(h,h-y),max(0,-x):min(w,w-x)]
            u=np.s_[max(0,y):min(h,h+y),max(0,x):min(w,w+x)]
            angle=(height[u]-receiver[t])/np.float32(np.hypot(x,y))
            np.copyto(field[t],index[u],where=angle>slope[t])
            np.maximum(slope[t],angle,out=slope[t])
        weight=slope**2/(1+slope**2)/count
        weight*=np.where(canopy.ravel()[field],.58,1.)
        sky-=weight
        transfers.append((field,weight))
    light=sky[...,None]*np.ones(3,'f')
    light[built|canopy]=.64
    total=np.zeros_like(light)
    for bounce in range(2):
        outgoing=(light*reflectance).reshape(-1,3)
        light=np.zeros_like(light)
        for field,weight in transfers:
            light+=outgoing[field]*weight[...,None]
        total+=light
    # Pack linear RGB indirect / 0.32, A diffuse visibility, north first.
    packed=np.dstack((total/.32,sky))
    result=gaussian_filter(packed,(.76,.76,0))
    return np.uint8(np.round(np.clip(result,0,1)*255))


if __name__=='__main__':
    data=bake(Path(sys.argv[1])).tobytes()
    out=district/'daylight.bin'
    out.write_bytes(data)
    info={'schema':'nwe.ground-irradiance/1','tile':tile['tile']['id'],'sources':tile['sources'],
          'district_sha256':hashlib.sha256((district/'district.json').read_bytes()).hexdigest(),
          'sha256':hashlib.sha256(data).hexdigest(),'size':1000,'indirect_scale':.32}
    (district/'daylight.json').write_text(json.dumps(info,indent=2)+'\n')
    print(info['sha256'])
