import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as T from 'three/webgpu';
import { createRagdoll, JOINTS } from './src/explore/peoplePhysics.mjs';

const DT = 1 / 60;
const standing = {
  pelvis: [0, 0.98, 0], chest: [0, 1.32, 0.02], head: [0, 1.62, 0.03],
  shoulderL: [-0.21, 1.45, 0], elbowL: [-0.26, 1.15, 0.02], handL: [-0.25, 0.88, 0.05],
  shoulderR: [0.21, 1.45, 0], elbowR: [0.26, 1.15, 0.02], handR: [0.25, 0.88, 0.05],
  hipL: [-0.1, 0.95, 0], kneeL: [-0.11, 0.52, 0.01], ankleL: [-0.11, 0.09, 0.02], toeL: [-0.11, 0.05, 0.19],
  hipR: [0.1, 0.95, 0], kneeR: [0.11, 0.52, 0.01], ankleR: [0.11, 0.09, 0.02], toeR: [0.11, 0.05, 0.19],
};

function boneErrors(rag, ref) {
  const P = rag.positions();
  const bones = [['pelvis', 'chest'], ['chest', 'head'], ['hipL', 'kneeL'], ['kneeL', 'ankleL'],
    ['shoulderR', 'elbowR'], ['elbowR', 'handR'], ['ankleL', 'toeL']];
  let worst = 0;
  for (const [a, b] of bones) {
    const got = Math.hypot(P[b][0] - P[a][0], P[b][1] - P[a][1], P[b][2] - P[a][2]);
    const want = Math.hypot(ref[b][0] - ref[a][0], ref[b][1] - ref[a][1], ref[b][2] - ref[a][2]);
    worst = Math.max(worst, Math.abs(got - want) / want);
  }
  return worst;
}

// Pure ragdoll: collapses under gravity, respects bone lengths and ground.
{
  const rag = createRagdoll(() => 0);
  rag.init(standing, [0, 0, 0]);
  for (let t = 0; t < 5; t += DT) rag.step(DT);
  const P = rag.positions();
  for (const name of JOINTS) assert.ok(P[name].every(Number.isFinite), `${name} finite`);
  assert.ok(P.pelvis[1] < 0.6, `ragdoll settled low pelvis=${P.pelvis[1]}`);
  assert.ok(rag.maxSpeed() < 0.6, `ragdoll settled speed=${rag.maxSpeed()}`);
  assert.ok(boneErrors(rag, standing) < 0.05, `bone lengths preserved err=${boneErrors(rag, standing)}`);
  const radii = { pelvis: .13, chest: .14, head: .115, toeL: .045, ankleL: .055 };
  for (const [name, r] of Object.entries(radii)) assert.ok(P[name][1] >= r - 0.002, `${name} above ground y=${P[name][1]}`);
}

// Impulse: a sideways/upward hit throws the body and it lands displaced.
{
  const rag = createRagdoll(() => 0);
  rag.init(standing, [3, 2.5, 0]);
  let maxRise = 0;
  for (let t = 0; t < 1.2; t += DT) { rag.step(DT); maxRise = Math.max(maxRise, rag.positions().pelvis[1]); }
  const P = rag.positions();
  assert.ok(P.pelvis[0] > 0.9, `impulse displacement x=${P.pelvis[0]}`);
  assert.ok(maxRise > standing.pelvis[1] + 0.15, `impulse rise ${maxRise}`);
  assert.ok(P.pelvis[1] < maxRise - 0.3, 'falls back down after impulse');
}

// Determinism of the pure solver.
{
  const seq = () => {
    const rag = createRagdoll((x, z) => 0.05 * Math.sin(x * 0.4) * Math.cos(z * 0.3));
    rag.init(standing, [1.5, 1, 0.5]);
    for (let i = 0; i < 360; i++) rag.step(DT);
    return JSON.stringify(rag.positions());
  };
  assert.equal(seq(), seq());
}

// Real rig: improved gait quantities on the hero_male GLB (textures stripped
// exactly as in test_explore_pedestrians.mjs).
const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
const { makeMotion } = await import('./src/explore/personMotion.mjs');
const bytes0 = readFileSync(new URL('./public/assets/pedestrians/hero_male.glb', import.meta.url));
const end = 20 + bytes0.readUInt32LE(12);
const gltf = JSON.parse(bytes0.toString('utf8', 20, end));
gltf.materials = gltf.materials.map(({ name }) => ({ name }));
delete gltf.textures; delete gltf.images; gltf.extensionsUsed = []; gltf.extensionsRequired = [];
const bytes = Buffer.from(bytes0);
bytes.fill(32, 20, end);
bytes.write(JSON.stringify(gltf), 20, end - 20);
const { scene } = await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length), '');
scene.updateMatrixWorld(true);
const rig = new Map();
scene.traverse(o => { if (o.isBone) rig.set(o.userData.name, o); });
const motion = makeMotion(rig);
const W = n => rig.get(n).getWorldPosition(new T.Vector3());
let handMin = 1e9, handMax = -1e9, elbowMin = 1e9, elbowMax = -1e9, toeStrike = null, toeOff = null;
for (let i = 0; i < 32; i++) {
  const phase = i / 32 * 2 * Math.PI;
  motion.walk(phase, 1, 0, 0);
  scene.updateMatrixWorld(true);
  handMin = Math.min(handMin, W('wrist.L').z); handMax = Math.max(handMax, W('wrist.L').z);
  elbowMin = Math.min(elbowMin, W('lowerarm01.L').y); elbowMax = Math.max(elbowMax, W('lowerarm01.L').y);
  if (i === 0) toeStrike = W('toe1-1.L').y - W('foot.L').y;
  if (i === 17) toeOff = W('toe1-1.L').y - W('foot.L').y;
}
assert.ok(handMax - handMin > 0.3, `arm swing travel=${handMax - handMin}`);
assert.ok(elbowMax - elbowMin > 0.045, `elbow height variation=${elbowMax - elbowMin}`);
assert.ok(toeStrike > toeOff + 0.05, `foot roll strike=${toeStrike} toeoff=${toeOff}`);

// Ragdoll pose applied to the real rig drops the head toward the ground.
{
  motion.walk(0, 1, 0, 0);
  scene.updateMatrixWorld(true);
  const anchors = motion.anchors();
  const headBefore = W('head').y;
  const rag = createRagdoll(() => 0);
  rag.init(anchors, [2.2, 1.6, 0]);
  for (let t = 0; t < 1.2; t += DT) rag.step(DT);
  const P = rag.positions();
  // Mirror the pedestrian integrator: root follows the pelvis particle.
  scene.position.set(P.pelvis[0] - anchors.pelvis[0], P.pelvis[1] - anchors.pelvis[1], P.pelvis[2] - anchors.pelvis[2]);
  motion.ragdollPose(P);
  scene.updateMatrixWorld(true);
  const headAfter = W('head');
  assert.ok(Number.isFinite(headAfter.x + headAfter.y + headAfter.z), 'ragdoll pose finite');
  assert.ok(headAfter.y < headBefore - 0.25, `head fell ${headBefore} -> ${headAfter.y}`);
  assert.ok(Math.abs(headAfter.x) > 0.3, `head displaced sideways x=${headAfter.x}`);
}

console.log('PEOPLE_PHYSICS_PASS: ragdoll settle/impulse/determinism, gait arm swing + foot roll, rig ragdoll pose');

// Identical elapsed time under different frame partitions, including a wall.
function trace(hz){
  const rag=createRagdoll(()=>0,(x,z,r)=>x+r<=1);
  rag.init(standing,[4,0,0]);
  for(let i=0;i<2*hz;i++)rag.step(1/hz);
  const p=rag.positions();
  assert.ok(p.pelvis[0]<=.68 && p.pelvis[1]<.45);
  const axis=p.hipL.map((v,i)=>v-p.hipR[i]);
  for(const joint of ['knee','ankle']){
    const gap=axis.reduce((sum,v,i)=>sum+v*(p[joint+'L'][i]-p[joint+'R'][i]),0);
    assert.ok(gap>0,joint+' crossed hip axis');
  }
  return p;
}
assert.deepEqual(trace(30),trace(144));
const {createTravel}=await import('./src/explore/travel.mjs');
const t=createTravel({segments:[],ground:()=>0,blocked:()=>false,start:{x:0,y:0,z:0,yaw:0,pitch:0}});
t.mode('walk');
t.toggleFall(standing);
for(let i=0;i<120;i++)t.update(DT,{forward:1,fast:true});
assert.equal(t.state.steps,0);
assert.equal(t.state.speed,0);
assert.ok(t.state.z<0);
t.toggleFall();
for(let i=0;i<100;i++)t.update(DT,{});
assert.equal(t.state.fall,null);
t.update(DT,{forward:1});
assert.ok(t.state.speed>0);
t.toggleFall(standing);
t.mode('drone');
assert.equal(t.state.fall,null);
console.log('PLAYER_FALL_PASS');
