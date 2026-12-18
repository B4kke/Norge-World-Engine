"""Infer low cover patches from surface height. Positions are presentation hints."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import rasterio
from scipy import ndimage


def compile_understory(snapshot, dom, directory):
    data=json.loads((directory/'district.json').read_bytes())
    manifest=json.loads((snapshot/'manifest.json').read_bytes())

    def checked(path,sha):
        contents=path.read_bytes()
        if hashlib.sha256(contents).hexdigest()!=sha:
            raise ValueError('Unmatched layer '+str(path))
        return contents

    heights=checked(snapshot/manifest['terrain']['compiled_path'],data['sources']['terrain'])
    cover=directory/'cover.png'
    checked(cover,data['cover_sha256'])
    checked(dom,data['sources']['dom'])
    with rasterio.open(cover) as mask, rasterio.open(dom) as surface:
        eligible=(mask.read(2)>0)&(mask.read(3)==0)
        dtm=np.frombuffer(heights,'<f4',offset=12+int.from_bytes(heights[8:12],'little')).reshape(surface.shape)
        h=ndimage.median_filter(surface.read(1)-dtm,3)
        variation=np.sqrt(np.maximum(0,ndimage.uniform_filter(h*h,5)-ndimage.uniform_filter(h,5)**2))
        patches,_=ndimage.label(eligible & (h>.73) & (h<2.8) & (variation>.22) & (variation<1.4))
        areas=np.bincount(patches.ravel())
        rows,cols=np.where((patches>0)&(areas[patches]>=11)&(areas[patches]<420))
        xs,ys=surface.xy(rows,cols)
    output=dict(tile_id=data['tile']['id'],sources=data['sources'],schema='nwe.low-cover/1',
                semantics='Candidate bushes, not classified. E,N and height in m.',
                patches=[[float(x),float(y),round(float(v),2)] for x,y,v in zip(xs,ys,h[rows,cols])])
    (directory/'understory.json').write_text(json.dumps(output,separators=(',',':'))+'\n')
    print(len(rows),'low-cover samples')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ['snapshot','dom','directory']:
        parser.add_argument(name,type=Path)
    compile_understory(**vars(parser.parse_args()))
