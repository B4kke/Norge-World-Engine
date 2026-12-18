import assert from 'node:assert/strict';
import {npcVehicle,npcState,npcStep,npcWheelPose,routeCurvature} from './src/explore/npcMotion.mjs';
import {junctionReservations,upcomingJunction,turnIntent,approachReady} from './src/explore/npcJunctions.mjs';
const car=npcVehicle('executive-sedan',1),bus=npcVehicle('city-bus',1),dt=1/60;
function accelerate(vehicle,grade=0){
  const state=npcState();let m=0,speed=0;
  for(let i=0;i<180;i++){
    const old=state.accel;
    ({m,speed}=npcStep(state,vehicle,{m,speed,target:12,dt,grade}));
    assert.ok(state.accel-old<=vehicle.jerk*dt+1e-8);
    assert.ok(Number.isFinite(m)&&Number.isFinite(speed));
  }
  return speed;
}
assert.ok(accelerate(car)>accelerate(bus));
assert.ok(accelerate(car,.08)<accelerate(car));
function stop(wet,curvature=0){
  const state=npcState();let m=0,speed=12;
  for(let i=0;i<3600&&speed>.01;i++){
    ({m,speed}=npcStep(state,car,{m,speed,target:0,dt,wet,curvature}));
  }
  assert.ok(speed<=.01);
  return m;
}
assert.ok(stop(1)>stop(0),'Wet stopping distance must increase');
assert.ok(stop(1,.018)>stop(1),'Lateral demand reduces braking capacity');
let state=npcState(),m=0,speed=0;
for(let i=0;i<2000;i++){
  ({m,speed}=npcStep(state,bus,{m,speed,target:8,dt,cap:20}));
  assert.ok(m<=20&&speed>=0);
}
assert.equal(m,20);assert.equal(speed,0);
state.steer=.3;const wheels=npcWheelPose(state,car);
assert.ok(wheels.steerR>wheels.steerL);
state.steer=-.3;assert.ok(npcWheelPose(state,car).steerL<npcWheelPose(state,car).steerR);
const path={length:100,junctions:[{id:4,m:40}],pose:m=>({yaw:m<40?0:.8})};
assert.ok(routeCurvature(path,40)>0);
assert.equal(turnIntent(path,30,6),'right');
assert.equal(turnIntent(path,10,6),null);
assert.equal(upcomingJunction(path,10,2).id,4);
assert.equal(upcomingJunction(path,55,2),null);
const ctl=junctionReservations();
const a={zone:4,id:'a',inside:false},b={zone:4,id:'b',inside:false};
assert.deepEqual([...ctl.decide([a,b])],['a']);
assert.deepEqual([...ctl.decide([b,a])],['a']);
assert.equal(ctl.decide([a,b],new Set([4])).size,0);
assert.deepEqual([...ctl.decide([{...a,inside:true},b])],['a']);
assert.deepEqual([...ctl.decide([b])],['b']);
assert.deepEqual([...ctl.decide([b,{...a,zone:9}])],['b','a']);
// A rear actor can be registered first; it must not hold the token from
// behind a queue head. Preserve its ticket for when it becomes eligible.
const queueCtl=junctionReservations();
assert.equal(queueCtl.decide([{...a,ready:false}]).size,0);
assert.deepEqual([...queueCtl.decide([{...a,ready:false},{...b,ready:true}])],['b']);
assert.deepEqual([...queueCtl.decide([{...a,ready:true},{...b,inside:true}])],['b']);
assert.deepEqual([...queueCtl.decide([{...a,ready:true}])],['a']);
const approach={id:'rear',path,m:20};
const head={id:'head',path,m:28};
const body={x:0,z:0,fx:0,fz:-1,halfLength:2.35};
const ahead={...body,z:-8};
assert.equal(approachReady(approach,body,30,[approach,head],[body,ahead]),false);
assert.equal(approachReady(head,ahead,30,[approach,head],[body,ahead]),true);
assert.equal(approachReady(approach,body,40,[approach],[body]),false);
assert.equal(approachReady(approach,body,30,[approach,{...head,path:{}}],[body,ahead]),false);
assert.equal(approachReady(approach,body,30,[approach,{...head,path:{}}],[body,{...ahead,x:3}]),true);
assert.equal(approachReady(approach,body,30,[approach,{...head,path:{}}],[body,{...ahead,fx:0,fz:1}]),true);
console.log('NPC reduced dynamics and junction reservation regressions passed');
