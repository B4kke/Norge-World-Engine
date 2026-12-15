#!/usr/bin/env python3
"""Offline Unreal import inputs; no Unreal Editor dependency or asset downloads."""
import argparse
import json
from pathlib import Path
import shutil
from PIL import Image
from pack import digest

MAPS = {
    'diffuse': ('base_color', True, 'Default', 'RGB'),
    'normal_dx': ('normal', False, 'Normalmap', 'RGB: X,Y,Z; DirectX, do not flip green'),
    'roughness': ('roughness', False, 'Masks', 'R'),
    'ao': ('ambient_occlusion', False, 'Masks', 'R'),
    'displacement': ('height', False, 'Masks', 'R'),
}

def build(root, key, output):
    data = json.loads((root / 'registry.json').read_text())['assets'][key]
    if data.get('kind') != 'texture' or data.get('status') != 'processed' or data.get('license') != 'CC0-1.0':
        raise ValueError('Expected a processed CC0 texture')
    planned = {}
    for rel, meta in data['variant_files'].items():
        p = Path(rel)
        role = p.stem
        if role not in MAPS or p.suffix.lower() != '.jpg':
            continue
        if role in planned:
            raise ValueError(f'Ambiguous original: {role}')
        source = (root / p).resolve(strict=True)
        if not source.is_relative_to(root) or source.stat().st_size != meta['byte_size'] or digest(source) != meta['sha256']:
            raise ValueError(f'Original does not match receipt: {role}')
        with Image.open(source) as im:
            if im.format != 'JPEG' or list(im.size) != meta.get('pixels'):
                raise ValueError(f'Original dimensions/format mismatch: {role}')
            im.verify()
        planned[role] = source, meta
    if planned.keys() != MAPS.keys():
        raise ValueError('Pilot requires original base color, DirectX normal, roughness, AO and height')
    output.mkdir(parents=True, exist_ok=False)
    receipt = {'schema':'nwe.surface-unreal-import.v1','asset_id':key,'source_page':data['source_page'],
               'license':data['license'],'physical_size_cm':data.get('physical_size_cm'),
               'runtime_validation':'not-run','maps':{}}
    for source_role, (original, meta) in sorted(planned.items()):
        role, srgb, compression, channels = MAPS[source_role]
        target = output / (role + '.jpg')
        shutil.copyfile(original,target)
        if digest(target) != meta['sha256']:
            raise IOError(f'Copied-map verification failed: {role}')
        receipt['maps'][role] = {'file':target.name,'bytes':target.stat().st_size,'sha256':meta['sha256'],
                                  'pixels':meta['pixels'],'srgb':srgb,'compression':compression,
                                  'channels':channels,'flip_green':False if source_role == 'normal_dx' else None}
    (output/'unreal-import.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return receipt

if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('registry_dir',type=Path)
    cli.add_argument('asset')
    cli.add_argument('output',type=Path)
    a=cli.parse_args()
    receipt=build(a.registry_dir.resolve(strict=True),a.asset,a.output)
    print(json.dumps({'maps':len(receipt['maps']),'bytes':sum(x['bytes'] for x in receipt['maps'].values())}))
