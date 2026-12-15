#!/usr/bin/env python3
"""Offline PR92 material pack; emits no source files and performs no network calls."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import struct
from PIL import Image, ImageDraw

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def pack(root, key, out, encoder=None):
    record = json.loads((root / 'registry.json').read_text())['assets'][key]
    if record['status'] != 'processed' or record['kind'] != 'texture' or record['license'] != 'CC0-1.0':
        raise ValueError('Expected a processed CC0 texture')
    paths = {}
    for relative, metadata in record['variant_files'].items():
        p = Path(relative)
        m = re.fullmatch(r'web-(diffuse|normal_gl|roughness|ao|displacement)\.jpg', p.name)
        if not m:
            continue
        source = (root / p).resolve(strict=True)
        if not source.is_relative_to(root) or source.stat().st_size != metadata['byte_size'] or digest(source) != metadata['sha256']:
            raise ValueError(f'Invalid source: {p.name}')
        if m[1] in paths:
            raise ValueError(f'Ambiguous role: {m[1]}')
        paths[m[1]] = source
    if not {'diffuse','normal_gl','roughness'} <= paths.keys():
        raise ValueError('Required map missing')
    out.mkdir(parents=True, exist_ok=False)
    manifest = {'schema': 'nwe.surface-ktx2-pilot.v1' if encoder else 'nwe.surface-webp-pilot.v1', 'material_id': key, 'license': record['license'],
                'source': record['source_page'], 'physical_size_cm': record.get('physical_size_cm'), 'maps': {}}
    role_names = {'diffuse':'base_color','displacement':'height'}
    for role, path in sorted(paths.items()):
        with Image.open(path) as image:
            image = image.convert('RGB')
            target = out / f'{role}.webp'
            image.save(target, 'WEBP', **({'quality': 92} if role == 'diffuse' else {'lossless': True}), method=6)
            with Image.open(target) as restored:
                restored.load()
                if restored.size != image.size or (role != 'diffuse' and restored.tobytes() != image.tobytes()):
                    raise ValueError('Map round-trip failed')
            if encoder:
                target = out / f'{role}.ktx2'
                subprocess.run([str(encoder), '--t2', '--genmipmap', '--threads', '2', '--encode',
                                'etc1s' if role == 'diffuse' else 'uastc', *([] if role == 'diffuse' else ['--zcmp', '9', '--uastc_quality', '1']), '--assign_oetf',
                                'srgb' if role == 'diffuse' else 'linear', '--assign_primaries', 'bt709' if role == 'diffuse' else 'none', str(target), str(path)], check=True)
                with target.open('rb') as f:
                    header = f.read(48)
                if header[:12] != bytes.fromhex('ab4b5458203230bb0d0a1a0a') or struct.unpack_from('<I',header,40)[0] != max(image.size).bit_length():
                    raise ValueError('Expected KTX2 with complete mip chain')
                target.with_suffix('.webp').unlink()
            manifest['maps'][role_names.get(role,role)] = {
                'file': target.name, 'color_space': 'sRGB' if role == 'diffuse' else 'linear',
                'width': image.width, 'height': image.height, 'source_bytes': path.stat().st_size,
                'bytes': target.stat().st_size, 'sha256': digest(target), 'source_sha256': digest(path)}
            if role == 'diffuse' and not encoder:
                with Image.open(target) as after:
                    sheet = Image.new('RGB', (1024, 534))
                    for j, sample in enumerate((image, after)):
                        tile = sample.resize((256,256), Image.Resampling.LANCZOS)
                        for x in range(2):
                            for y in range(2):
                                sheet.paste(tile,(j*512+x*256,y*256+22))
                    draw = ImageDraw.Draw(sheet)
                    draw.text((8,4),'Before: verified web JPEG (2x2)',fill='white')
                    draw.text((520,4),'After: WebP candidate (2x2)',fill='white')
                    sheet.save(out/'comparison.png')
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n')
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('registry_dir',type=Path)
    p.add_argument('asset')
    p.add_argument('output',type=Path)
    p.add_argument('--toktx',type=Path)
    args=p.parse_args()
    result=pack(args.registry_dir.resolve(strict=True),args.asset,args.output,args.toktx.resolve(strict=True) if args.toktx else None)
    print(json.dumps({'maps':len(result['maps']), 'source_bytes':sum(x['source_bytes'] for x in result['maps'].values()), 'output_bytes':sum(x['bytes'] for x in result['maps'].values())}))
