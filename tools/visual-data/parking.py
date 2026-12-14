"""Estimate rows within the compiled lots. Only lot outlines are geodata."""
import hashlib
import json
from math import atan2, cos, sin, pi, floor
from pathlib import Path
from random import Random

import numpy as np
import shapely as g
from shapely.affinity import rotate

root=Path(__file__).resolve().parents[2]
bundle=root/'apps/world-viewer/public/nannestad-preview-1'
world=root/'engine/world/nannestad'
district=(world/'district.json').read_bytes()
tile=json.loads(district)
marks=json.loads((world/'landmarks.json').read_text())
manifest=json.loads((bundle/'manifest.json').read_text())
west,south,east,north=tile['tile']['bounds']
origin=np.array([(west+east)/2,(south+north)/2])

def read(key):
    data=(bundle/manifest[key]['compiled_path']).read_bytes()
    if hashlib.sha256(data).hexdigest()!=tile['sources'][key]:
        raise ValueError(key)
    return json.loads(data)

def local(points):
    return (np.asarray(points)[:,:2]-origin)*[1,-1]

def surface(key):
    vertices=np.array(tile['surfaces_cm_from_nw'][key]).reshape(-1,3,2)
    return g.union_all(g.polygons(vertices*.01-500))

obstacles=[g.Polygon(local(f['polygon'])).buffer(2.5) for f in read('buildings')['features']+tile['roof_candidates']]
obstacles.extend(g.LineString(local(p['points'])).buffer(1.6) for p in read('roads')['paths'])
obstacles.extend(g.Point(p[1],p[2]).buffer(3.5) for p in marks['places'].values())
obstacles.extend(g.Point(*local([p])[0]).buffer(1) for p in tile['crowns'])
obstacles.append(g.Point(166,-146).buffer(8))
obstacles.append(surface('street').buffer(.6))
lots=surface('parking')
available=lots-g.union_all(obstacles)
rng=Random(701)
bays=[]
for lot in sorted(g.get_parts(lots),key=lambda p:p.bounds):
    if lot.area<180:continue
    edges=np.diff(g.get_coordinates(lot.minimum_rotated_rectangle),axis=0)
    dx,dz=max(edges,key=lambda v:v@v)
    angle=atan2(dz,dx)%pi
    a,b,c,d=rotate(lot,-angle,origin=(0,0),use_radians=True).bounds
    extent=d-b
    rows=max(1,floor((extent+6)/12))
    margin=(extent-5.6)/2 if rows==1 else .85
    def project(x,z):
        return [round(x*cos(angle)-z*sin(angle),3),round(x*sin(angle)+z*cos(angle),3)]
    safe=lot.intersection(available)
    g.prepare(safe)
    for z in np.linspace(b+margin+2.8,d-margin-2.8,rows):
        row=[]
        for x in np.arange(a+1.7,c-1.33,2.68):
            box=g.Polygon([project(x+i,z+j) for i,j in [(-1.32,-2.68),(1.32,-2.68),(1.32,2.68),(-1.32,2.68)]])
            if safe.contains(box):
                row.append([*project(x,z),round(angle,6)])
            else:
                if len(row)>1:bays.extend(row)
                row=[]
        if len(row)>1:bays.extend(row)
for bay in bays:
    bay.append(rng.randrange(36) if rng.random()<.54 else -1)
out=root/'apps/world-viewer/src/explore/parking.json'
out.write_text(json.dumps(dict(district_sha256=hashlib.sha256(district).hexdigest(),bays=bays),separators=(',',':'))+'\n')
print(len(bays),'bays',sum(b[-1]>=0 for b in bays),'cars')
