"""Build the 8 km² ring around the locked central square. Run with PYTHONPATH=engine/compiler/src:tools/geo."""
import argparse
import json
import hashlib
from pathlib import Path
import subprocess

import numpy as np
import rasterio
from rasterio.features import rasterize
from pyproj import Transformer
import shapely as g
from scipy import ndimage as nd

BOUNDS = (610000,6676000,613000,6679000)
CORE = g.box(611000,6677000,612000,6678000)
AREA = g.box(*BOUNDS)
RING = AREA.difference(CORE)
ID = "epsg25832_610000_6676000_3000m"
transform = rasterio.Affine(1,0,610000,0,-1,6679000)


def acquire(folder):
    from nwe_compiler.acquisition import nvdb_contract
    import compile_nvdb_street_detail as nv
    import compile_nvdb_road_realism as widths
    nv.TILE_BOUNDS = widths.TILE_BOUNDS = BOUNDS
    # Use the same registered street-detail types as the central tile.
    # Existing pinned artifacts are unchanged until explicitly rebuilt.
    url = nvdb_contract(BOUNDS).request_url
    for i in range(64):
        if not url.startswith('https://nvdbapiles.atlas.vegvesen.no/'):
            raise ValueError('NVDB host changed')
        raw = nv.fetch_bytes(url)
        (folder/f'roads{i}.json').write_bytes(raw)
        page = json.loads(raw)
        if not page['objekter'] or not page['metadata'].get('neste'):
            break
        url = page['metadata']['neste']['href']
    else:
        raise ValueError('Incomplete road network')
    for name,compiler in [('detail3',nv),('widths3',widths)]:
        artifact,_ = compiler.compile_artifact()
        (folder/(name+'.json')).write_text(json.dumps(artifact))
    def get(name,url):
        out = folder/name
        if not out.exists():
            subprocess.run(['curl','-fsSL','--retry','3','-A','NorgeWorldEngine/0.1',url,'-o',str(out)],check=True)
    get('outer.json','https://api.openstreetmap.org/api/0.6/map.json?bbox=10.9844,60.2050,11.0407,60.2330')
    for k in ['dtm','dom']:
        for y in range(6676000,6679000,1000):
            for x in range(610000,613000,1000):
                get(f'{k}-{x}-{y}.tif',f'https://wcs.geonorge.no/skwms1/wcs.hoyde-{k}-nhm-25832?SERVICE=WCS&VERSION=1.0.0&REQUEST=GetCoverage&COVERAGE=nhm_{k}_topo_25832&CRS=EPSG:25832&RESPONSE_CRS=EPSG:25832&BBOX={x},{y},{x+1000},{y+1000}&WIDTH=1000&HEIGHT=1000&FORMAT=GeoTIFF')


def line_parts(line):
    for part in g.get_parts(line.intersection(RING)):
        if part.geom_type=='LineString' and part.length>.05:
            yield np.round(part.coords,3).tolist()


def compile_ring(folder,out):
    hashes={}
    def read(name):
        raw=(folder/name).read_bytes()
        hashes[name]=hashlib.sha256(raw).hexdigest()
        return json.loads(raw)
    district=json.loads((out/'district.json').read_bytes())
    widths=district['fallback_widths_m']
    paths=[]
    strips=[]
    project=Transformer.from_crs(25833,25832,always_xy=True)
    for i in range(64):
        page=read(f'roads{i}.json')
        for obj in page['objekter']:
            kind=obj['typeVeg']
            if kind not in widths:
                continue
            geom=obj['geometri']
            if geom.get('srid')!=5973:
                raise ValueError('Road CRS')
            line=g.LineString([project.transform(e,n) for e,n in g.get_coordinates(g.from_wkt(geom['wkt']))])
            category=obj.get('vegsystemreferanse',{}).get('vegsystem',{}).get('vegkategori')
            w=6.4 if kind=='Enkel bilveg' and category=='F' else widths[kind]
            strips.append(line.buffer(w/2,quad_segs=3))
            for pts in line_parts(line):
                paths.append(dict(points=pts,road_type=kind,width_m=w,source_sequence_ids=[obj['veglenkesekvensid']]))
        if not page['objekter'] or not page['metadata'].get('neste'):
            break
    for item in read('widths3.json')['width_features']:
        line=g.LineString([p[:2] for p in item['points']])
        strips.append(line.buffer(item['width_m']/2,quad_segs=4))
        for pts in line_parts(line):
            paths.append(dict(points=pts,road_type='source-width-overlay',width_m=item['width_m'],
                source_sequence_ids=[loc['sequence_id'] for loc in item['locations']]))
    paved=g.union_all(strips).simplify(.08).intersection(RING)
    details=read('detail3.json')
    features=[]
    for f in details['features']:
        if 'point' in f:
            if not CORE.covers(g.Point(f['point'])):
                features.append(f)
        else:
            for part in line_parts(g.LineString(f['points'])):
                features.append({**f,'points':part})
    def mosaic(k):
        data=np.empty((3000,3000),dtype='float32')
        for row,y in enumerate(range(6678000,6675000,-1000)):
            for col,x in enumerate(range(610000,613000,1000)):
                name=f'{k}-{x}-{y}.tif'
                hashes[name]=hashlib.sha256((folder/name).read_bytes()).hexdigest()
                with rasterio.open(folder/name) as d:
                    if (d.crs.to_epsg()!=25832 or d.shape!=(1000,1000) or
                            d.transform!=rasterio.Affine(1,0,x,0,-1,y+1000)):
                        raise ValueError(name)
                    data[row*1000:row*1000+1000,col*1000:col*1000+1000]=d.read(1)
        if not np.isfinite(data).all() or data.min()<0 or data.max()>1000:
            raise ValueError('Invalid '+k)
        return data
    dtm=mosaic('dtm')
    relief=mosaic('dom')-dtm
    rows,cols=np.mgrid[0:751,0:751]*4-.5
    height=nd.map_coordinates(dtm,[rows,cols],order=1,mode='nearest')
    np.rint(height*100).astype('<u2').tofile(out/'ring.bin')
    elements=read('outer.json')['elements']
    osm=Transformer.from_crs(4326,25832,always_xy=True)
    nodes={e['id']:osm.transform(e['lon'],e['lat']) for e in elements if e['type']=='node'}
    buildings=[]
    polygons=[]
    fields=[]
    for way in elements:
        tags=way.get('tags',{})
        if way['type']!='way' or way['nodes'][0]!=way['nodes'][-1]:
            continue
        if not tags.get('building') and tags.get('landuse') not in ['farmland','farmyard','meadow']:
            continue
        poly=g.Polygon([nodes[n] for n in way['nodes']]).buffer(0)
        if not tags.get('building'):
            fields.append(poly)
            continue
        if poly.geom_type!='Polygon' or poly.area<4 or not RING.covers(poly):
            continue
        x,y=poly.representative_point().coords[0]
        a,b=int(x-610000),int(6679000-y)
        samples=relief[max(b-2,0):b+3,max(a-2,0):a+3]
        h=float(np.median(samples))
        buildings.append(dict(source_id=f"osm:way:{way['id']}",building=tags['building'],
            polygon=np.round(poly.exterior.coords,2).tolist(),height_m=round(h,2) if 2<h<36 else 4.5))
        polygons.append(poly.buffer(2))
    def mask(areas):
        return rasterize(areas,out_shape=dtm.shape,transform=transform,dtype='uint8')
    blocked=mask([CORE,paved.buffer(1.1),*polygons])
    canopy=np.where(blocked,0,np.clip(relief,0,40))
    smooth=nd.gaussian_filter(canopy,1.35)
    maxima=(smooth==nd.maximum_filter(smooth,9))&(smooth>3.2)&(canopy>3)
    crowns=[[610000.5+int(c),6678999.5-int(r),round(float(canopy[r,c]),2)] for r,c in np.argwhere(maxima)]
    shade=nd.gaussian_filter(np.clip(relief/6,0,1),2.5)
    cover=np.uint8(np.stack([255-165*shade,255*(1-blocked),255*mask(fields)]))
    with rasterio.open(out/'ring.png','w',driver='PNG',width=3000,height=3000,count=3,dtype='uint8') as dst:
        dst.write(cover)
    triangles=g.constrained_delaunay_triangles(g.set_precision(paved,.01))
    coords=g.get_coordinates(triangles).reshape(-1,4,2)[:,:3]
    street=np.rint((coords-[610000,6679000])*[100,-100]).astype(int).ravel().tolist()
    ring=dict(schema='nwe.ring/1',tile_id=ID,bounds=BOUNDS,crs='EPSG:25832',height='NN2000 uint16 centimetres NW 4m',
        core=district['tile']['id'],sources=hashes,paths=paths,buildings=buildings,crowns=crowns,street=street,
        details=dict(schema=details['schema'],tile_id=ID,features=features))
    (out/'ring.json').write_text(json.dumps(ring,ensure_ascii=False,separators=(',',':')))
    checks={ext:hashlib.sha256((out/('ring.'+ext)).read_bytes()).hexdigest() for ext in ['bin','png','json']}
    (out/'ring.sha256.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(len(paths),len(buildings),len(crowns),len(street)//6,len(features))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    if args.fetch:
        args.folder.mkdir(parents=True,exist_ok=True)
        acquire(args.folder)
    compile_ring(args.folder,args.output)
