import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import * as T from 'three/webgpu';
import { createPedestrians,cast,pickPerson,populateWalkways,normalizeCastMaterials } from './src/explore/pedestrians.mjs';
import { trafficPaths } from './src/explore/traffic.mjs';
const file=p=>readFileSync(new URL(p,import.meta.url));
const json=p=>JSON.parse(file(p));
assert.deepEqual(cast.map((_,i)=>pickPerson(undefined,()=>i/cast.length)),cast);
for(const id of cast)for(const value of [0,.25,.5,.75])assert.notEqual(pickPerson(id,()=>value),id);
const uploads='./public/assets/pedestrians/';
const source=json(uploads+'cast-source.json');
const hash=b=>createHash('sha256').update(b).digest('hex');
const checks=json('./src/explore/pedestrianAssets.json');
assert.equal(hash(file(uploads+'skin-detail.png')),checks.skinDetail);
assert.deepEqual(source.characters.map(p=>p.id),cast);
for(const id of cast){
  const fileName=id+'.glb',b=file(uploads+fileName);
  assert.equal(b.subarray(0,4).toString(),'glTF');
  assert.equal(hash(b),checks[id]);
  const d=JSON.parse(b.toString('utf8',20,20+b.readUInt32LE(12)));
  const triangles=d.meshes.flatMap(m=>m.primitives).reduce((n,p)=>n+d.accessors[p.indices].count/3,0);
  assert.equal(triangles,source.characters.find(c=>c.id===id).tris);
  const skin=d.images.find(im=>im.name.includes('skin'));
  const offset=28+b.readUInt32LE(12)+d.bufferViews[skin.bufferView].byteOffset;
  // Blender exports opaque skin as lossy WebP with a VP8 frame header.
  assert.equal(b.toString('ascii',offset+12,offset+16),'VP8 ');
  for(const pos of [26,28])assert.equal(b.readUInt16LE(offset+pos)&0x3fff,3072);
  assert.equal(d.skins.length,1);
  for(const part of ['body','shoes01','high-poly'])assert.ok(d.nodes.some(n=>n.name?.endsWith('.'+part)));
  for(const limb of ['upperleg01','lowerleg01','foot','upperarm01','lowerarm01']){
    assert.ok(d.nodes.some(n=>n.name===limb+'.L'));
    assert.ok(d.nodes.some(n=>n.name===limb+'.R'));
  }
  assert.ok(d.images.every(i=>!i.uri));
}
const graph=new T.Group();
for(const [name,alphaTest] of [['test.body',0],['test.cortu_cargo_pants',0],
  ['test.high-poly',0],['test.teeth_base',0],['test.long01',.45],['test.eyelashes01',.45]]){
  const material=new T.MeshStandardMaterial({transparent:true,opacity:.5,depthWrite:false});
  const mesh=new T.Mesh(new T.BoxGeometry(),material);
  const node=new T.Group();node.userData.name=name;node.add(mesh);graph.add(node);
  normalizeCastMaterials(graph);
  assert.equal(material.transparent,false);
  assert.equal(material.opacity,1);
  assert.equal(material.depthWrite,true);
  assert.equal(material.alphaTest,alphaTest);
}
const snapshot='./public/nannestad-preview-1/',manifest=json(snapshot+'manifest.json');
const district=json('../../engine/world/nannestad/ring.json');
const roads=json(snapshot+manifest.roads.compiled_path).paths;
const overlays=json(snapshot+manifest.realism_layers.road_realism.path).width_features.map(f=>({
  ...f,width_source_object_id:f.source_object_id,road_type:'source-width-overlay',
}));
const allPaths=[...roads,...overlays,...district.paths],origin=[manifest.tile.center_e,manifest.tile.center_n];
const {walking,driving}=trafficPaths(allPaths,origin);
const crowd=populateWalkways(walking);
assert.ok(crowd.length>Math.ceil(walking.reduce((n,p)=>n+(p.length>72?Math.ceil(p.length/126):0),0)));
assert.ok(crowd.length>=30&&crowd.length<=256);
assert.equal(new Set(crowd.map(p=>p.id)).size,5);
assert.ok(crowd.every(p=>p.m>=0&&p.m<=p.path.length&&Number.isFinite(p.path.pose(p.m).yaw)));
const {stressCitizens}=await import('./src/explore/citizenStress.mjs');
const stress=stressCitizens(walking,populateWalkways(walking),{seconds:30,hz:30});
assert.ok(stress.travelled>stress.population,'crowd must make progress');
assert.ok(stress.maxStep<=1,'bounded per-tick displacement');
console.log('NPC_REAL_WALKWAY_STRESS',JSON.stringify(stress));
// Longer same-geometry proof catches repeated destination/retreat cycles.
const longStress=stressCitizens(walking,populateWalkways(walking),{seconds:120,hz:30});
assert.ok(longStress.travelled>stress.travelled*2,'sustained crowd progress');
assert.ok(longStress.maxStep<=1,'bounded long-run displacement');
assert.equal(stress.newOverlaps,0,'no new short-run pedestrian overlaps');
assert.equal(longStress.newOverlaps,0,'no new long-run pedestrian overlaps');
console.log('NPC_REAL_WALKWAY_LONG_STRESS',JSON.stringify(longStress));
const {createTrafficSimulation}=await import('./src/explore/trafficSimulation.mjs');
const {npcVehicle,npcState}=await import('./src/explore/npcMotion.mjs');
const {buildRoadNetwork,networkTrips}=await import('./src/explore/roadNetwork.mjs');
const {route}=await import('./src/explore/trafficRoute.mjs');
const {box,overlap}=await import('./src/explore/vehicleContact.mjs');
const roadGraph=buildRoadNetwork(allPaths,origin);
for(const trip of networkTrips(roadGraph,26)){const p=route(trip.points);p.networkTrip=trip;driving.push(p);}
const actors=[];
for(const [i,path] of driving.entries()){
  path.bumps=[];
  for(let j=0;j<(i<4?3:1);j++){
    const m=path.length*(j+.35)/(i<4?3:1),pose=path.pose(m);
    const coach=i<2&&j===0,vehicleId=coach?'city-bus':'hot-hatchback';
    const b=box(pose.x,pose.z,pose.yaw,coach?6.05:2.35,coach?1.27:.98);
    if(actors.some(a=>{const p=a.path.pose(a.m);return overlap(b,box(p.x,p.z,p.yaw,a.coach?6.05:2.35,a.coach?1.27:.98));}))continue;
    actors.push({id:'mapped:'+i+':'+j,vehicleId,path,m,coach,speed:0,initialPath:path,networkTrip:path.networkTrip??null,initialTrip:path.networkTrip??null,
      dynamics:npcVehicle(vehicleId,actors.length),motion:npcState(),busState:{phase:'approach'},odometer:0,signal:null});
  }
}
const coupled=stressCitizens(walking,populateWalkways(walking),{seconds:60,hz:30,traffic:createTrafficSimulation({actors,driving,graph:roadGraph,origin})});
assert.ok(coupled.traffic.actors>=10&&coupled.traffic.travelled>100,'mapped traffic progress');
assert.ok(coupled.travelled>coupled.population,'mapped pedestrian progress');
console.log('NPC_REAL_COUPLED_STRESS',JSON.stringify(coupled));
console.log('PEDESTRIANS_PASS: all 5 checksummed GLBs and rigs, distinct avatar selection,',crowd.length,'people on mapped walkways');

// Exercise the real rig without sending textures through a DOM image loader.
// Camera rendering is checked separately in the browser.
const {GLTFLoader}=await import('three/addons/loaders/GLTFLoader.js');
const {makeMotion}=await import('./src/explore/personMotion.mjs');
const loader=new GLTFLoader();
for(const id of [...cast,'eirik']){
  const b=file(uploads+id+'.glb');
  const end=20+b.readUInt32LE(12);
  const gltf=JSON.parse(b.toString('utf8',20,end));
  if(id==='eirik'){
    assert.equal(hash(b),checks.eirik);
    assert.equal(gltf.images.length,1);
    assert.equal(gltf.skins.length,1);
    assert.equal(gltf.skins[0].joints.length,15);
    assert.ok(gltf.materials.every(m=>!m.normalTexture && m.pbrMetallicRoughness.baseColorTexture));
    for(const part of ['Face','Crown','Shell','Boot.L','Eye1','Eye-1'])
      assert.ok(gltf.nodes.some(node=>node.name==='Eirik.'+part && node.skin===0));
  }
  gltf.materials=gltf.materials.map(({name})=>({name}));
  delete gltf.textures;delete gltf.images;
  gltf.extensionsUsed=[];gltf.extensionsRequired=[];
  const bytes=Buffer.from(b);
  bytes.fill(32,20,end);
  assert.ok(bytes.write(JSON.stringify(gltf),20,end-20)<end-20);
  const {scene}=await loader.parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.length),'');
  scene.updateMatrixWorld(true);
  if(id===cast[0]){
    const camera=new T.PerspectiveCamera();
    const actor=createPedestrians({scene:new T.Scene(),models:{[id]:scene},
      ground:()=>0,blocked:()=>false,routes:[{length:32,pose:x=>({x:x-16,z:0,yaw:0})}]});
    actor.stepCrowd(camera,1/60,{mode:'car',speed:4,x:0,z:0,yaw:0});
    assert.equal(actor.stats().ragdolls,1);
    for(let i=0;i<240;i++)actor.stepCrowd(camera,1/30);
    assert.equal(actor.stats().ragdolls,0);
    assert.equal(actor.stats().visible,1);
    actor.dispose();
    console.log('CROWD_RECOVERY_PASS');
  }
  const rig=new Map();
  scene.traverse(o=>{if(o.isBone)rig.set(o.userData.name,o);});
  const motion=makeMotion(rig);
  const place=id==='eirik'?(await import('./src/explore/footPlacement.mjs')).footPlacement(rig,0):null;
  if(id!=='eirik'){
    motion.walk(0,0,.3);
    const gaze=rig.get('eye.L').quaternion.clone();
    motion.walk(0,0,1.8);
    const angle=gaze.angleTo(rig.get('eye.L').quaternion);
    assert.ok(angle>.005&&angle<.15,id+' subtle change of fixation');
    motion.walk(0,0,.3);
    assert.ok(gaze.equals(rig.get('eye.L').quaternion),id+' no gaze drift');
  }
  const sample=(phase,runBlend=0)=>{
    const dip=motion.walk(phase,1,0,runBlend);
    const foot=rig.get(id==='eirik'?'boot.L':'foot.L').getWorldPosition(new T.Vector3());
    foot.y-=dip;
    return foot;
  };
  if(id==='eirik'){
    const ankle=phase=>{
      sample(phase,1);
      return rig.get('boot.L').getWorldPosition(new T.Vector3());
    };
    const contact=ankle(0);
    assert.ok(ankle(Math.PI*1.35).y>contact.y+.06);
    assert.ok(contact.distanceTo(ankle(Math.PI*2))<.0001);
    assert.ok(rig.get('head').getWorldPosition(new T.Vector3()).y>1.48);
    // Measure the lowest skinned sole vertices, independently of IK targets.
    const boots=[];
    scene.traverse(o=>{if(o.isSkinnedMesh&&o.userData.name?.startsWith('Eirik.Boot.'))boots.push(o);});
    assert.equal(boots.length,2);
    const slope=(x,z)=>.18*x-.12*z;
    const worst=[0,0];
    const point=new T.Vector3();
    for(const run of [0,1])for(let i=0;i<32;i++){
      const phase=2*Math.PI*i/32;
      scene.rotation.y=.7;
      scene.position.y=.015-motion.walk(phase,1,0,run);
      for(const pass of [0,1]){
        if(pass)place(scene,slope,phase,run,1);
        scene.updateMatrixWorld(true);
        for(const boot of boots){
          const t=(i/32+(boot.userData.name.endsWith('.L')?0:.5))%1;
          if(t>.54-.19*run)continue;
          let min=Infinity;
          for(let j=0;j<boot.geometry.attributes.position.count;j++){
            boot.getVertexPosition(j,point).applyMatrix4(boot.matrixWorld);
            min=Math.min(min,point.y-slope(point.x,point.z));
          }
          worst[pass]=Math.max(worst[pass],Math.abs(min));
        }
      }
    }
    console.log('Stance max absolute gap (m), before/after',worst);
    assert.ok(worst[1]<.016 && worst[1]<worst[0]);
    console.log('EIRIK_PASS: verified atlas, skinned parts, cyclic running pose');
    continue;
  }
  const landing=sample(0),support=sample(Math.PI*.54),lifted=sample(Math.PI*1.54);
  assert.ok(landing.z>support.z+.22,id+' leg at heel strike');
  assert.ok(lifted.y>support.y+.04,id+' clears pavement');
  assert.ok(lifted.distanceTo(sample(-Math.PI*.46))<.0001,id+' walking both directions');
  const running=sample(Math.PI*1.35,1);
  assert.ok(running.y>lifted.y,id+' greater toe clearance when running');
  assert.ok(running.distanceTo(sample(Math.PI*3.35,1))<.0001,id+' repeatable running cycle');
  // Candidate NPC IK sanity test against actual cast joints, not a visual acceptance.
  const npcPlace=(await import('./src/explore/footPlacement.mjs')).footPlacement(rig,0,{names:['upperleg01','lowerleg01','foot'],heel:-.07,toe:.17});
  for(let i=0;i<16;i++){
    const phase=i*Math.PI/8;scene.position.y=-motion.walk(phase,1,0);
    npcPlace(scene,(x,z)=>.08*x-.06*z,phase,0,1);
    for(const side of ['L','R'])assert.ok(rig.get('foot.'+side).getWorldPosition(new T.Vector3()).toArray().every(Number.isFinite));
  }
  scene.position.y=0;
  const {bodyHeight}=motion.seated(true);
  assert.ok(bodyHeight>.6&&bodyHeight<1.0);
}
console.log('PEDESTRIAN_MOTION_PASS: five walking, running and seated rigs');
