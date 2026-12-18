import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import * as T from 'three/webgpu';
import {interest,pilotTiles} from './src/explore/pilotTiles.mjs';
import {distance,pose} from './src/explore/pilot.mjs';
import {surfaceChunks} from './src/explore/visibility.mjs';
import {colliders} from './src/explore/travel.mjs';
import {TileStreamingScheduler} from '../../engine/streaming/tile_scheduler.mjs';
import manifest from '../../engine/world/nannestad/pilot-tiles.json' with {type:'json'};

const origin=[611500,6677500,194],camera=new T.PerspectiveCamera(59,16/9,.1,3000);
const bytes=(path,hash)=>{
  const b=fs.readFileSync('public'+path);
  assert.equal(createHash('sha256').update(b).digest('hex'),hash);
  return b;
};
for(const t of manifest.tiles)assert.equal(JSON.parse(bytes('/pilot/'+t.id+'.json',t.sha256)).id,t.id);
assert(distance>1812&&distance<1813);
const scene=new T.Scene(),app={dataset:{}},stream=pilotTiles(scene,origin,()=>0,bytes,app);
let now=0,peak=0;
for(let j=0;j<4;j++){
  for(let i=0;i<=132;i++){
    const p=pose(distance*(j%2?1-i/132:i/132),Boolean(j%2));
    assert(Math.max(Math.abs(p.x),Math.abs(p.z))<1498);
    camera.position.set(p.x,3,p.z);camera.rotation.y=-p.yaw;
    stream.update(camera,1080,now+=63);
    await new Promise(resolve=>setImmediate(resolve));
    peak=Math.max(peak,scene.children.length);
    assert.equal(scene.children.length,stream.stats()[0]);
    assert(stream.stats()[2]<=3);
  }
}
assert(peak<=16&&peak>0);
assert(stream.stats()[3]>0&&stream.stats()[4]===0);
console.log('Route',distance,'peak',peak,'final',stream.stats());
stream.dispose();
assert.equal(scene.children.length,0);
const surface=new T.Mesh(new T.PlaneGeometry(3000,3000,40,40).rotateX(-Math.PI/2));
const chunks=surfaceChunks(surface);
function triangles(g){
  const a=g.index.array,out=[];
  for(let i=0;i<a.length;i+=3)out.push(a.slice(i,i+3).join(','));
  return out;
}
assert.deepEqual(chunks.flatMap(c=>triangles(c.geometry)).sort(),triangles(surface.geometry).sort());
// Synthetic 100 km². Exercise the same scheduler, with no invented geographical records.
const grid=Array.from({length:1600},(_,i)=>({id:String(i),
  centerE:origin[0]+(i%40-19.5)*250,centerN:origin[1]+(Math.floor(i/40)-19.5)*250}));
let live=new Set(),max=0;
const scheduler=new TileStreamingScheduler({maxResidentTiles:16,maxConcurrentLoads:3,
  maxCacheBytes:262144,activeRadiusMeters:700,retainRadiusMeters:760,
  loadTile:async t=>({payload:t.id,byteSize:16384}),
  activateTile:t=>{live.add(t.id);max=Math.max(max,live.size)},
  deactivateTile:t=>live.delete(t.id)});
for(let j=0;j<4;j++)for(let i=0;i<=192;i++){
  const x=(i*50-4800)*(j%2?-1:1);
  camera.position.set(x,2,0);
  const {camera:focus,selected}=interest(camera,origin,{x:j%2?-1:1,z:0},1080,grid);
  await scheduler.update(focus,selected);
  const {metrics}=await scheduler.whenIdle();
  assert(metrics.bytesCached<=262144&&metrics.peakActiveLoads<=3);
  assert.equal(metrics.residentCount,live.size);
  assert(live.size>0&&max<=16);
}
for(let x=-4750;x<=4750;x+=250){
  const e=x+origin[0],n=origin[1]-4750;
  const hit=colliders([{polygon:[[e-1,n-1],[e+1,n-1],[e+1,n+1],[e-1,n+1],[e-1,n-1]]}],origin);
  for(const dx of [-.01,.01])assert(hit(Math.fround(x+dx),4750,.01));
  assert(!hit(x+1.1,4750,.01));
}
console.log('Synthetic',grid.length,'tiles, peak',max,'loads',scheduler.snapshot().metrics.loadsCompleted);

import {crownCache} from './src/explore/crownCache.mjs';
const trees=Array.from({length:60},(_,id)=>({id,kind:id%4}));
const batches=Array.from({length:12},(_,i)=>{
  const m=new T.InstancedMesh(new T.PlaneGeometry(),new T.MeshBasicMaterial(),i%3?15:30);
  for(let j=0;j<m.count;j++){
    const id=Math.floor(j/(i%3?1:2))*4+Math.floor(i/3);
    m.setMatrixAt(j,new T.Matrix4().makeTranslation(id,0,0));
    m.setColorAt(j,new T.Color(id,0,0));
  }
  return m;
});
const filter=crownCache(trees,batches);
for(const hidden of [[56,0,1,3,17,4],[14,11,55,56,12],[]]){
  filter(new Set(hidden));
  for(const [i,m] of batches.entries()){
    const ids=trees.filter(t=>!hidden.includes(t.id)&&t.kind===Math.floor(i/3)).flatMap(t=>i%3?[t.id]:[t.id,t.id]);
    assert.equal(m.count,ids.length);
    assert.deepEqual(ids,ids.map((_,j)=>m.instanceMatrix.array[16*j+12]));
    assert.deepEqual(ids,ids.map((_,j)=>m.instanceColor.getX(j)));
  }
}
import {resolveCanvasSafeRendererPreference} from './src/rendererBackendPreflight.mjs';
const gpu={requestAdapter:async()=>({info:{isFallbackAdapter:true}})};
assert.equal((await resolveCanvasSafeRendererPreference({gpu})).backend,'webgl2');
assert.equal((await resolveCanvasSafeRendererPreference({gpu,requestedBackend:'webgpu'})).backend,'webgpu');

import {terrainTrial} from './src/explore/terrainTrial.mjs';
import trial from '../../engine/world/nannestad/dtm-comparison.json' with {type:'json'};
const delta=fs.readFileSync('../../engine/world/nannestad/dtm-comparison.bin');
assert.equal(createHash('sha256').update(delta).digest('hex'),trial.sha256);
const original={mesh:{metadata:{origin,bounds:trial.bounds,outputSize:129}},artifact:{sha256:trial.base},elevations:new Float32Array(1e6).fill(194)};
const sampled=terrainTrial(original,delta.buffer.slice(delta.byteOffset,delta.byteOffset+delta.byteLength));
for(let j=0;j<1000;j++)for(const k of [j,999000+j,j*1000,j*1000+999])assert.equal(sampled.elevations[k],194);
assert.notDeepEqual(sampled.elevations,original.elevations);
assert.throws(()=>terrainTrial(original,new ArrayBuffer(1)));
assert.throws(()=>terrainTrial({...original,artifact:{}},delta.buffer));
