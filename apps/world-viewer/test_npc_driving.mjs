import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {busPlan,advanceBounded,roundaboutController,roundaboutExitSignal,canRecycle,vehicleObstacleTarget,splitLampTriangles,signalOn,pedestrianCorridorTarget,pedestrianSweepSafe,pedestrianClearance} from './src/explore/npcDriving.mjs';
import {conditions,stoppingTarget} from './src/explore/trafficLaw.mjs';
const policy=conditions();
// Integrate at the real fixed physics timestep, including full dwell and exit.
let m=0,speed=8,state={phase:'approach'},dwell=0,served=false;
for(let i=0;i<60*40;i++){
  const dt=1/60,plan=busPlan(state,m,speed,25,dt,policy,stoppingTarget);
  ({m,speed}=advanceBounded(m,speed,Math.min(8,plan.target),dt,plan.cap,{accel:1.15,brake:5}));
  if(state.phase==='dwell'){assert.ok(Math.abs(m-25)<=.011);assert.equal(speed,0);dwell+=dt;}
  if(state.phase==='served'&&m>27){served=true;break;}
}
assert.ok(served,'Bus never resumed after full stop');assert.ok(dwell>=4.99&&dwell<=5.03);
const beyond={phase:'approach'};assert.equal(busPlan(beyond,40,3,25,.1,policy,stoppingTarget).cap,Infinity);
assert.equal(beyond.phase,'served');
assert.deepEqual(advanceBounded(9.99,3,8,1/60,10),{m:10,speed:0});
const ring={entry:100,exit:135};
const a={id:'a',m:70,halfLength:2.35,ring},b={id:'b',m:60,halfLength:6.05,ring};
const q=roundaboutController();
assert.equal(q.decide([a,b]).allowed,'a');
assert.equal(q.decide([a,{...b,m:85}]).allowed,'a','Ticket owner should not be overtaken by later arrival');
assert.equal(q.decide([a,b],true).allowed,null);
assert.equal(q.decide([{...a,m:99},b]).allowed,null,'Front already occupies ring');
assert.equal(q.decide([{...a,m:136},b]).allowed,null,'Rear has not cleared');
assert.equal(q.decide([{...a,m:139},b]).allowed,'b');
const fair=roundaboutController();
assert.equal(fair.decide([{...a,ready:false}]).allowed,null);
assert.equal(fair.decide([{...a,ready:false},{...b,ready:true}]).allowed,'b');
assert.equal(fair.decide([{...a,ready:true},{...b,m:98,ready:true}]).allowed,null);
assert.equal(fair.decide([{...a,ready:true},{...b,m:142,ready:false}]).allowed,'a');
const revoked=roundaboutController();
assert.equal(revoked.decide([{...a,ready:true}]).allowed,'a');
assert.equal(revoked.decide([{...a,ready:false},{...b,ready:true}]).allowed,'b');
assert.equal(roundaboutExitSignal({ring},130,5),'right');
assert.equal(roundaboutExitSignal({ring},101,5),null);
assert.equal(roundaboutExitSignal({ring},140,5),null);
const start={x:0,z:0},end={x:400,z:0};
assert.equal(canRecycle(start,end,{x:300,z:0},true),false);
assert.equal(canRecycle(start,end,{x:1200,z:0},false),false);
assert.equal(canRecycle(start,end,{x:1200,z:0},true),true);
assert.equal(vehicleObstacleTarget(2,8,policy,8),0);
assert.ok(vehicleObstacleTarget(10,0,policy,8)<vehicleObstacleTarget(10,7,policy,8));
const body={x:0,z:0,fx:0,fz:-1,halfLength:2.35,halfWidth:.98};
assert.equal(pedestrianCorridorTarget(body,{x:2,z:-10,vx:0,vz:1},policy,stoppingTarget,8),Infinity);
assert.ok(Number.isFinite(pedestrianCorridorTarget(body,{x:2,z:-10,vx:-1.5,vz:0},policy,stoppingTarget,8)));
assert.equal(pedestrianCorridorTarget(body,{x:0,z:-3},policy,stoppingTarget,8),0);
assert.deepEqual(splitLampTriangles(null,6,i=>i<3?-1:1),{left:[0,1,2],right:[3,4,5]});
assert.equal(splitLampTriangles(null,3,i=>i===0?-1:1),null);
assert.equal(signalOn('right','right',.1),true);
assert.equal(signalOn('left','right',.1),false);
assert.equal(signalOn('right','right',.6),false);
// Final swept admission catches contacts the braking target alone misses.
const moving=t=>({...body,z:-4*t});
assert.equal(pedestrianSweepSafe(moving,4,[{x:0,z:-3}],1/10),false);
assert.equal(pedestrianSweepSafe(moving,4,[{x:3,z:-3}],1/10),true);
assert.equal(pedestrianSweepSafe(moving,4,[{x:0,z:2.5}],1/10),true);
assert.equal(pedestrianSweepSafe(moving,4,[{x:0,z:-2.5}],1/10),false);
assert.ok(pedestrianClearance(body,{x:0,z:0})<0);
assert.ok(pedestrianClearance(body,{x:2,z:0})>0);
// The endpoint is clear, but a crossing pedestrian intersects the sweep.
const shortBody={...body,halfLength:.2,halfWidth:.2};
assert.equal(pedestrianSweepSafe(t=>({...shortBody,z:-2*t}),2,[{x:0,z:-1}],.1),false);
// Moving pedestrian prediction and last-observed position are both checked.
assert.equal(pedestrianSweepSafe(t=>({...body,z:-t}),1,[{x:1.6,z:-3,vx:-3,vz:0}],.2),false);
console.log('NPC_PEDESTRIAN_SWEEP_PASS');
// Inspect real committed GLB primitives, not an invented lamp model.
// GLTF vehicle scene is rotated pi at load, reversing raw X.
const ids=['hot-hatchback','executive-sedan','electric-fastback','luxury-suv','city-bus','electric-bus'];
for(const id of ids){
  const data=readFileSync(new URL('./public/assets/fleet/'+id+'.glb',import.meta.url));
  assert.equal(data.readUInt32LE(0),0x46546c67);
  const n=data.readUInt32LE(12),g=JSON.parse(data.toString('utf8',20,20+n));
  const binaryStart=20+n+8;
  function accessor(i){
    const a=g.accessors[i],v=g.bufferViews[a.bufferView],off=binaryStart+(v.byteOffset??0)+(a.byteOffset??0);
    assert.equal(v.buffer,0);
    const bytes={5121:1,5123:2,5125:4,5126:4}[a.componentType];
    const stride=v.byteStride??bytes*(a.type==='VEC3'?3:1);
    const read={5121:'readUInt8',5123:'readUInt16LE',5125:'readUInt32LE',5126:'readFloatLE'}[a.componentType];
    return {count:a.count,at:j=>data[read](off+j*stride)};
  }
  let found=0;
  for(const mesh of g.meshes)for(const p of mesh.primitives){
    if(g.materials[p.material]?.name!=='Lamp_Amber')continue;
    const pos=accessor(p.attributes.POSITION),idx=p.indices==null?null:accessor(p.indices);
    const split=splitLampTriangles(idx?Array.from({length:idx.count},(_,j)=>idx.at(j)):null,pos.count,j=>-pos.at(j));
    assert.ok(split,id+' has ambiguous amber triangle geometry');
    assert.ok(split.left.length&&split.right.length,id+' lacks independent signal sides');found++;
  }
  assert.ok(found,id+' missing Lamp_Amber');
}
console.log('NPC_DRIVER_STATE_AND_REAL_LAMP_CONTRACT_PASS');
