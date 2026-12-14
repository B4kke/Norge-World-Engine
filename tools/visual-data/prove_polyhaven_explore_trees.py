from pathlib import Path
import struct,json,hashlib
folder=Path('apps/world-viewer/public/assets/real-trees')
doc=json.loads((folder/'sources.json').read_text());proofs={}
for f in sorted(folder.glob('*.glb')):
 buf=f.read_bytes(); length,kind=struct.unpack_from('<I4s',buf,12);assert kind==b'JSON'
 s=json.loads(buf[20:20+length]); assert all('uri' not in o for o in s['images']+s['buffers']);assert any(m.get('alphaMode')=='MASK' for m in s['materials'])
 entries=[p for m in s['meshes'] for p in m['primitives']];nums=[s['accessors'][p['indices']]['count']//3 for p in entries]
 hmin=min(s['accessors'][p['attributes']['POSITION']]['min'][1] for p in entries)
 hmax=max(s['accessors'][p['attributes']['POSITION']]['max'][1] for p in entries)
 print(f.stem,hmin,hmax,nums)
 assert -.025<=hmin<=.035 and .90<hmax<1.18
 assert sum(nums)<54000 and len(nums)>=2
 proofs[f.stem]={'bytes':len(buf),'sha256':hashlib.sha256(buf).hexdigest(),'triangles':sum(nums),'materials':len(s['materials'])}
(folder/'sources.json').write_text(json.dumps({'source_assets':doc.get('source_assets',doc),'runtime_assets':proofs,'reducer':'whole foliage-component sampling, textured glTF bake, gltfpack 0.25.0','license':'CC0-1.0'},indent=2)+'\n')
Path('apps/world-viewer/src/explore/realTreeProofs.mjs').write_text('export const TREE_PROOFS=Object.freeze('+json.dumps(proofs,indent=2)+');\n')
