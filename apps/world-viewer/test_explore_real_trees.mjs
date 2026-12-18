import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { TREE_PROOFS } from './src/explore/realTreeProofs.mjs';
const dir=new URL('./public/assets/real-trees/',import.meta.url);
assert.equal(Object.keys(TREE_PROOFS).length,4);
for(const [name,p] of Object.entries(TREE_PROOFS)){
  const bytes=readFileSync(new URL(name+'.glb',dir));
  assert.equal(bytes.byteLength,p.bytes);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),p.sha256);
  const json=JSON.parse(bytes.toString('utf8',20,20+bytes.readUInt32LE(12)));
  for(const item of [...json.images,...json.buffers])assert.equal(item.uri,undefined);
  assert.ok(json.images.length>=3&&json.materials.some(m=>m.alphaMode==='MASK'));
  assert.ok(json.materials.some(m=>m.normalTexture));
  if(name.endsWith('-near'))assert.ok(p.triangles>TREE_PROOFS[name.replace(/near$/,'mid')].triangles);
}
console.log('EXPLORE_REAL_TREES_PASS');
