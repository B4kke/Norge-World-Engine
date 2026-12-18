"""Road-edge distance, wheel wear and carriageway mask in the district frame."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy import ndimage
import shapely as geo


def compile_field(snapshot,directory,size=4096):
    manifest=json.loads((snapshot/'manifest.json').read_text())
    district=json.loads((directory/'district.json').read_text())
    def layer(key):
        item=manifest.get(key) or manifest['realism_layers'][key]
        contents=(snapshot/(item.get('compiled_path') or item['path'])).read_bytes()
        if hashlib.sha256(contents).hexdigest()!=district['sources'][key]:
            raise ValueError('Invalid '+key)
        return json.loads(contents)

    west,south,east,north=district['tile']['bounds']
    step=(east-west)/size
    if north-south!=east-west:
        raise ValueError('Expected square tile')
    transform=rasterio.transform.from_bounds(west,south,east,north,size,size)
    shape=(size,size)
    surfaces=district['surfaces_cm_from_nw']
    def triangles():
        for name in ['street','parking']:
            vertices=np.asarray(surfaces[name]).reshape(-1,3,2)*[.01,-.01]+[west,north]
            yield from geo.polygons(vertices)
    pavement=rasterize(triangles(),out_shape=shape,transform=transform).astype(bool)
    distance=ndimage.distance_transform_edt(pavement).astype('float32')
    distance-=ndimage.distance_transform_edt(~pavement)
    distance=(distance-np.sign(distance)*.5)*step
    edge=np.uint8(np.clip(128+distance*120,0,255))
    tracks=np.zeros(shape,dtype='float32')
    motor=np.zeros(shape,dtype='uint8')
    observed=np.zeros_like(motor)
    widths=district['fallback_widths_m']
    def add(path,width,lanes,measured):
        points=np.array([p[:2] for p in path['points']])
        for a,b in zip(points,points[1:]):
            length=np.linalg.norm(b-a)
            if length<.01:
                continue
            dx,dy=(b-a)/length
            radius=width*.5+.7
            x0=max(0,int((min(a[0],b[0])-radius-west)/step))
            x1=min(size,int((max(a[0],b[0])+radius-west)/step)+1)
            y0=max(0,int((north-max(a[1],b[1])-radius)/step))
            y1=min(size,int((north-min(a[1],b[1])+radius)/step)+1)
            rows,cols=np.ogrid[y0:y1,x0:x1]
            x=west+(cols+.5)*step-a[0]
            y=north-(rows+.5)*step-a[1]
            along=x*dx+y*dy
            across=np.abs(x*dy-y*dx)
            outside=np.maximum(0,np.maximum(-along,along-length))
            # A smooth envelope fades before junctions and avoids hard seams at joins.
            center=width*.245 if lanes==2 else 0.
            track=np.abs(across-center)-.78
            strength=np.exp(-.5*((track/.325)**2+(outside/.72)**2))
            region=np.s_[y0:y1,x0:x1]
            inside=(np.hypot(outside,across)<=width*.5+.25)
            if not measured:
                inside &= observed[region]==0
            else:
                observed[region]|=inside
            np.maximum(tracks[region],strength*inside,out=tracks[region])
            motor[region]|=inside

    for f in layer('road_realism')['width_features']:
        width=f['width_m']
        add(f,width,2 if width>=5.6 else 1,True)
    for f in layer('roads')['paths']:
        kind=f['road_type']
        if kind in ('Enkel bilveg','Kanalisert veg','Rundkjøring'):
            add(f,widths[kind],2 if kind=='Enkel bilveg' else 1,False)
    # Blue separates driveable paths from other paved areas. Green encodes
    # estimated wear, never the location of a recorded vehicle.
    blue=ndimage.gaussian_filter(motor.astype('float32'),1.7)
    green=ndimage.gaussian_filter(tracks,.57)
    result=np.stack((edge,np.uint8(green*255),np.uint8(blue*255)))
    path=directory/'road-field.png'
    with rasterio.open(path,'w',driver='PNG',width=size,height=size,count=3,dtype='uint8') as out:
        out.write(result)
    meta=dict(schema='nwe.road-field/1',tile_id=district['tile']['id'],bounds=district['tile']['bounds'],
              pixel_m=step,origin='NW',channels=['signed_distance_to_paving_edge_120_per_m_bias_128',
              'estimated_wheel_wear','motor_road'],sources=district['sources'],
              sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (directory/'road-field.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('snapshot',type=Path)
    parser.add_argument('directory',type=Path)
    compile_field(**vars(parser.parse_args()))
