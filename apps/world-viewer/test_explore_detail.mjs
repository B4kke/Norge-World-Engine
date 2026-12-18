import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import * as T from 'three/webgpu';
import { grassField,grassLayout } from './src/explore/grassField.mjs';
import { exploreQuality } from './src/explore/quality.mjs';
import { VEHICLES,WOODLAND } from './src/explore/modelProofs.mjs';
import { foliageDigests } from './src/explore/foliageMaps.mjs';

function verify(file,digest){
  const bytes=readFileSync(new URL('./public/assets/'+file,import.meta.url));
  assert.equal(createHash('sha256').update(bytes).digest('hex'),digest,file);
  return bytes;
}
for(const [name,sha] of Object.entries(foliageDigests))verify('nature/'+name+'.png',sha);
for(const [name,proof] of Object.entries({...VEHICLES,...WOODLAND})){
  const file=(WOODLAND[name]?'real-trees/':'fleet/')+name+'.glb';
  const b=verify(file,proof.sha256);
  assert.equal(b.length,proof.bytes);
  const g=JSON.parse(b.toString('utf8',20,20+b.readUInt32LE(12)));
  for(const item of [...g.buffers,...(g.images??[])])assert.equal(item.uri,undefined);
  const triangles=g.meshes.flatMap(m=>m.primitives).reduce((n,p)=>n+g.accessors[p.indices].count/3,0);
  assert.equal(triangles,proof.triangles);
  if(!VEHICLES[name]||name.endsWith('-road'))continue;
  assert.ok(VEHICLES[name+'-road'].triangles<triangles*.2);
  const wheels=g.nodes.filter(n=>n.name.startsWith('Wheel_'));
  assert.equal(wheels.length,4);
  for(const n of wheels)assert.ok(n.translation[1]>.2&&n.translation[1]<.6);
}

// Cross both axes and return from a teleport. All visible roots must still
// have the very same matrix and fade parameters on either side of a seam.
const layout=grassLayout(exploreQuality('high'));
const meshes=layout.map(l=>new T.InstancedMesh(new T.PlaneGeometry(),new T.MeshBasicMaterial(),l.capacity));
let samples=0;
const grass=grassField(meshes,layout,()=>0,Object.assign(()=>1,{grass:()=>{samples++;return true;}}));
function visible(x,z){
  grass({x,y:1.68,z});
  return meshes.map(mesh=>{
    const roots=new Map(),tuft=mesh.geometry.attributes.tuft;
    assert.ok(mesh.count>0&&mesh.count<=mesh.instanceMatrix.count);
    for(let i=0;i<mesh.count;i++){
      const m=mesh.instanceMatrix.array.subarray(i*16,(i+1)*16);
      const d=Math.hypot(m[12]-6,m[14]+6,1.68);
      if(d<tuft.getY(i))roots.set(m[12]+','+m[14],[...m,tuft.getX(i),tuft.getY(i)]);
    }
    return roots;
  });
}
const start=visible(5.999,-6.001);
const first=samples;
grass({x:2.4,y:1.68,z:-7});
assert.equal(samples,first);
assert.deepEqual(visible(6.001,-5.999),start);
assert.ok(samples-first<first*.2);
grass({x:310,y:31,z:340});
assert.deepEqual(visible(5.999,-6.001),start);
assert.ok(start[0].size>5000&&start[1].size>5000);
console.log('EXPLORE_DETAIL_PASS',start.map(m=>m.size),'stable visible roots');
