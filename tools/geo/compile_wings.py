"""Recover major flat-roof wings within a verified footprint, in its local axes."""
import argparse
import json
import hashlib
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import shapes
from scipy import ndimage
import shapely as geo
from shapely import affinity


def parts(shape):
    if shape.geom_type == "Polygon":
        if not shape.is_empty:
            yield shape
    elif hasattr(shape, "geoms"):
        for part in shape.geoms:
            yield from parts(part)


def wings(polygon, relief, transform, bands):
    # Sample on a 1 m lattice aligned to a long wall, to avoid staircase
    # contours along oblique facades. Keep the original exterior boundary.
    ring = np.asarray(polygon.exterior.coords)
    edges = np.diff(ring,axis=0)
    dx,dy = edges[np.argmax(np.linalg.norm(edges,axis=1))]
    angle = np.arctan2(dy,dx)
    center = polygon.centroid.coords[0]
    local = affinity.rotate(polygon,-angle,origin=center,use_radians=True)
    l,b,r,t = local.bounds
    grid = rasterio.Affine.translation(l-3,t+3)*rasterio.Affine.scale(1,-1)
    rows,cols = np.indices((int(t-b)+7,int(r-l)+7))
    u,v = grid*(cols+.5,rows+.5)
    rot = rasterio.Affine.rotation(np.rad2deg(angle),center)
    x,y = ~transform*rot*(u,v)
    inside = geo.contains_xy(local,u,v)
    if x[inside].min()<0 or y[inside].min()<0 or x[inside].max()>=relief.shape[1] or y[inside].max()>=relief.shape[0]:
        raise ValueError("Roof analysis requires full coverage")
    field = np.zeros_like(x)
    field[inside] = relief[y[inside].astype(int),x[inside].astype(int)]
    # Reuse the nearest interior sample at the footprint boundary.
    nearest = ndimage.distance_transform_edt(~inside,return_distances=False,return_indices=True)
    field = ndimage.median_filter(field[tuple(nearest)],3)
    remaining = geo.set_precision(polygon,.01)
    result=[]
    for i in reversed(range(len(bands))):
        if i:
            upper = field > (bands[i]+bands[i-1])/2
            regions = [geo.geometry.shape(s) for s,_ in shapes(upper.astype('uint8'),upper,transform=grid)]
            upper_shape = geo.union_all(regions).simplify(1.15)
            mask = affinity.rotate(upper_shape,angle,origin=center,use_radians=True)
            selected = remaining.intersection(geo.set_precision(mask,.01))
        else:
            selected=remaining
        for poly in parts(selected):
            if poly.area < (24 if i else 4):
                continue
            # Preserve courtyards as unassigned lower roofs.
            if poly.interiors:
                raise ValueError("Courtyard needs separate footprint parts")
            result.append(dict(polygon=np.round(poly.exterior.coords,3).tolist(),height_m=bands[i],levels=i+1))
            remaining=remaining.difference(poly)
    for gap in parts(remaining):
        if gap.area>4:
            continue
        index=max(range(len(result)),key=lambda i:gap.intersection(geo.Polygon(result[i]['polygon'])).length)
        neighbor=geo.set_precision(geo.Polygon(result[index]['polygon']),.01)
        merged=neighbor.union(gap)
        if merged.geom_type=='Polygon' and not merged.interiors:
            result[index]['polygon']=np.round(merged.exterior.coords,3).tolist()
    coverage=geo.union_all([geo.Polygon(item['polygon']) for item in result])
    if polygon.symmetric_difference(coverage).area > polygon.area*.001:
        raise ValueError("Excess uncovered footprint")
    return result


def compile_wings(snapshot,dom,district_dir):
    district=json.loads((district_dir/'district.json').read_bytes())
    manifest=json.loads((snapshot/'manifest.json').read_bytes())

    def read(key,path):
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=district['sources'][key]:
            raise ValueError('Source mismatch '+key)
        return data

    heights=read('terrain',snapshot/manifest['terrain']['compiled_path'])
    buildings=json.loads(read('buildings',snapshot/manifest['buildings']['compiled_path']))
    read('dom',dom)
    with rasterio.open(dom) as ds:
        dtm=np.frombuffer(heights,'<f4',offset=12+int.from_bytes(heights[8:12],'little')).reshape(ds.shape)
        relief=ds.read(1)-dtm
        transform=ds.transform

    data=json.loads((district_dir/'landmarks.json').read_bytes())
    output={}
    for f in buildings['features']:
        key=f['source_id']
        bands=data['profiles'].get(key,{}).get('roof_bands_m')
        if bands:
            output[key]=wings(geo.Polygon(f['polygon']),relief,transform,bands)
    result=dict(schema='nwe.roof-wings/1',tile_id=district['tile']['id'],dom_sha256=district['sources']['dom'],
                building_sha256=district['sources']['buildings'],wings=output)
    (district_dir/'wings.json').write_text(json.dumps(result,separators=(',',':'))+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ['snapshot','dom','district_dir']:
        parser.add_argument(arg,type=Path)
    compile_wings(**vars(parser.parse_args()))
