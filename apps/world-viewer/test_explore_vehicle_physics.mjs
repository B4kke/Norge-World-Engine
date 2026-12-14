import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createVehiclePhysics, SURFACES, VEHICLE_MODELS } from './src/explore/vehiclePhysics.mjs';
import { createTravel, roadSegments, colliders } from './src/explore/travel.mjs';
import {box, overlap, impact} from './src/explore/vehicleContact.mjs';

const DT = 1 / 60;
const run = (id, seconds, input, initU) => {
  const v = createVehiclePhysics(id);
  if (initU) { v.state.u = initU; v.state.wheelOmega.fill(initU / v.params.wheelRadius); }
  let distance = 0, minU = 0, maxBeta = 0;
  for (let t = 0; t < seconds; t += DT) {
    v.step(DT, typeof input === 'function' ? input(t, v.state) : input);
    distance += v.state.u * DT;
    minU = Math.min(minU, v.state.u);
    maxBeta = Math.max(maxBeta, Math.abs(Math.atan2(v.state.v, Math.max(Math.abs(v.state.u), 1))));
    assert.ok(Number.isFinite(v.state.u + v.state.v + v.state.r + v.state.delta), `${id} non-finite state`);
  }
  return { v, distance, minU, maxBeta };
};
const timeTo100 = id => {
  const v = createVehiclePhysics(id);
  for (let t = 0; t < 30; t += DT) {
    v.step(DT, { throttle: 1, brake: 0, steer: 0 });
    if (v.state.u >= 100 / 3.6) return t + DT;
  }
  return Infinity;
};

// Per-model launch character (measured ranges, not exact constants).
const tEv = timeTo100('electric-fastback');
const tSedan = timeTo100('executive-sedan');
const tHatch = timeTo100('hot-hatchback');
const tSuv = timeTo100('luxury-suv');
assert.ok(tEv > 4.0 && tEv < 5.4, `EV 0-100 ${tEv}`);
assert.ok(tSedan > 7.8 && tSedan < 9.4, `sedan 0-100 ${tSedan}`);
assert.ok(tHatch > 7.6 && tHatch < 9.2, `hatch 0-100 ${tHatch}`);
assert.ok(tSuv > 7.0 && tSuv < 8.4, `SUV 0-100 ${tSuv}`);
assert.ok(tEv < tSedan && tSuv < tHatch);

// Braking distances from 100 km/h must follow surface friction.
const braking = (input, surface) => {
  const v = createVehiclePhysics('executive-sedan');
  v.state.u = 100 / 3.6;
  v.state.wheelOmega.fill(v.state.u / v.params.wheelRadius);
  let d = 0, minKappa = 0;
  for (let t = 0; t < 20 && v.state.u > 0.05; t += DT) {
    v.step(DT, { ...input, surface }); d += v.state.u * DT;
    minKappa = Math.min(minKappa, ...v.state.kappa);
  }
  if (input.brake > 0) assert.ok(minKappa > -0.55, `ABS slip bound ${surface} minKappa=${minKappa}`);
  return d;
};
const dry = braking({ throttle: 0, brake: 1, steer: 0 }, 'asphalt');
const wet = braking({ throttle: 0, brake: 1, steer: 0 }, 'wet-asphalt');
const off = braking({ throttle: 0, brake: 1, steer: 0 }, 'offroad');
const hbOnly = braking({ throttle: 0, brake: 0, steer: 0, handbrake: true }, 'asphalt');
assert.ok(dry > 46 && dry < 62, `dry braking ${dry}`);
assert.ok(wet > dry + 12, `wet ${wet} vs dry ${dry}`);
assert.ok(off > wet, `offroad ${off} vs wet ${wet}`);
assert.ok(hbOnly > dry + 40, `handbrake-only ${hbOnly} vs dry ${dry}`);

// Lateral stability: steady corner and a highway-speed step steer stay bounded.
const corner = run('executive-sedan', 6, { throttle: 0.3, brake: 0, steer: 1 }, 15);
const rKin = corner.v.state.u * Math.tan(corner.v.state.delta) / corner.v.params.wheelbase;
assert.ok(corner.v.state.r > 0.1 && corner.maxBeta < 0.2, `corner r=${corner.v.state.r} beta=${corner.maxBeta}`);
assert.ok(corner.v.state.r < rKin * 1.05 && corner.v.state.r > rKin * 0.45, `corner r ${corner.v.state.r} vs kinematic ${rKin}`);
// Steering authority at road speed: full lock must actually turn the car
// (regression guard against dead-feeling speed caps on the rack).
const authority = run('executive-sedan', 3, { throttle: 0.25, brake: 0, steer: 1 }, 12);
assert.ok(authority.v.state.delta > 0.15 && authority.v.state.r > 0.45,
  `steering authority delta=${authority.v.state.delta} r=${authority.v.state.r}`);
const stepTop = run('executive-sedan', 5, { throttle: 0.2, brake: 0, steer: 1 }, 28);
assert.ok(stepTop.maxBeta < 0.12 && Math.abs(stepTop.v.state.r) < 0.6, `step@28 beta=${stepTop.maxBeta} r=${stepTop.v.state.r}`);
const cornerSuv = run('luxury-suv', 6, { throttle: 0.3, brake: 0, steer: 1 }, 15);
assert.ok(cornerSuv.v.state.roll > corner.v.state.roll * 1.2, `SUV roll ${cornerSuv.v.state.roll} vs sedan ${corner.v.state.roll}`);

// Parking-speed manoeuvre still turns (kinematic blend), without lateral blow-up.
const park = run('executive-sedan', 3, { throttle: 0.25, brake: 0, steer: 1 }, 2.5);
assert.ok(Math.abs(park.v.state.v) < 2, `parking v=${park.v.state.v}`);

// Handbrake pulse yaws the car and scrubs speed without spinning out
// (holding full lock + handbrake indefinitely is a spin, as in a real car).
const drift = run('hot-hatchback', 3, t => ({ throttle: 0, brake: 0, steer: 0.6, handbrake: t < 0.5 }), 12);
assert.ok(drift.maxBeta < 0.35 && drift.v.state.r > 0.4 && drift.v.state.u < 11,
  `drift beta=${drift.maxBeta} r=${drift.v.state.r} u=${drift.v.state.u}`);

// Grade: rolls back on a 10% hill with no pedal, held by the brake.
const roll = run('executive-sedan', 2, { throttle: 0, brake: 0, steer: 0, grade: 0.1 });
assert.ok(roll.v.state.u < -1, `hill rollback u=${roll.v.state.u}`);
const held = run('executive-sedan', 2, { throttle: 0, brake: 1, steer: 0, grade: 0.1 });
assert.ok(Math.abs(held.v.state.u) < 0.08 && held.distance > -0.5, `hill held creep u=${held.v.state.u} d=${held.distance}`);
const still = run('executive-sedan', 3, { throttle: 0, brake: 0, steer: 0 });
assert.equal(still.v.state.u, 0);

// Reverse is gear-limited, and the same pedal then brakes and drives forward.
const rev = run('executive-sedan', 5, { throttle: -1, brake: 0, steer: 0 });
assert.ok(rev.minU < -4 && rev.minU >= -8.5 && rev.v.state.gearLabel === 'R', `reverse min=${rev.minU} gear=${rev.v.state.gearLabel}`);
for (let t = 0; t < 4; t += DT) rev.v.step(DT, { throttle: 1, brake: 0, steer: 0 });
assert.ok(rev.v.state.u > 3 && rev.v.state.gearLabel.startsWith('D'), `after W u=${rev.v.state.u} gear=${rev.v.state.gearLabel}`);

// EV lift-off regeneration slows the car without the brake pedal.
const evCoast = run('electric-fastback', 3, { throttle: 0, brake: 0, steer: 0 }, 20);
assert.ok(evCoast.v.state.u < 16.5, `EV liftoff u=${evCoast.v.state.u}`);

// Speed- and friction-sensitive steering lock.
const probe = createVehiclePhysics('executive-sedan');
assert.ok(probe.steeringLimit(20, SURFACES.asphalt.mu) < probe.steeringLimit(5, SURFACES.asphalt.mu));
assert.ok(probe.steeringLimit(15, SURFACES.offroad.mu) < probe.steeringLimit(15, SURFACES.asphalt.mu));

// Per-wheel hardware: Ackermann split, rolling wheel speeds in cruise,
// load transfer under braking, split-mu launch with EDL, suspension bump.
const ack = run('executive-sedan', 1.5, { throttle: 0.3, brake: 0, steer: 1 }, 2);
assert.ok(ack.v.state.steerR > ack.v.state.steerL * 1.08 && ack.v.state.steerL > 0,
  `Ackermann inner=${ack.v.state.steerR} outer=${ack.v.state.steerL}`);
const cruise = createVehiclePhysics('executive-sedan');
cruise.state.u = 20; cruise.state.wheelOmega.fill(20 / cruise.params.wheelRadius);
let maxOmegaDev = 0;
for (let t = 0; t < 5; t += DT) {
  cruise.step(DT, { throttle: 0.12, brake: 0, steer: 0 });
  for (const o of cruise.state.wheelOmega) maxOmegaDev = Math.max(maxOmegaDev, Math.abs(o - cruise.state.u / cruise.params.wheelRadius));
}
assert.ok(maxOmegaDev < 2, `cruise wheel speed deviation ${maxOmegaDev}`);
const transfer = createVehiclePhysics('executive-sedan');
transfer.state.u = 20; transfer.state.wheelOmega.fill(20 / transfer.params.wheelRadius);
for (let t = 0; t < 1; t += DT) transfer.step(DT, { throttle: 0, brake: 1, steer: 0 });
const staticFront = 1660 * 9.81 * (transfer.params.wheelbase - transfer.params.frontAxle) / transfer.params.wheelbase;
assert.ok(transfer.state.fz[0] + transfer.state.fz[1] > staticFront * 1.15,
  `braking transfer front=${transfer.state.fz[0] + transfer.state.fz[1]} static=${staticFront}`);
const launchDry = run('executive-sedan', 3, { throttle: 1, brake: 0, steer: 0 });
const launchIce = run('executive-sedan', 3, { throttle: 1, brake: 0, steer: 0, wheelGrip: [1, 1, 1, 0.12] });
assert.ok(launchIce.v.state.u > launchDry.v.state.u * 0.35 && launchIce.v.state.u < launchDry.v.state.u * 0.8,
  `split-mu ice=${launchIce.v.state.u} dry=${launchDry.v.state.u}`);
const bumpCar = createVehiclePhysics('executive-sedan');
bumpCar.state.u = 12; bumpCar.state.wheelOmega.fill(12 / bumpCar.params.wheelRadius);
let maxHeave = 0;
for (let t = 0; t < 4; t += DT) {
  const grip = (t > 0.5 && t < 1.5) ? [0.1, 0.1, 0, 0] : [0, 0, 0, 0];
  bumpCar.step(DT, { throttle: 0.15, brake: 0, steer: 0, wheelGroundRel: grip });
  maxHeave = Math.max(maxHeave, Math.abs(bumpCar.state.heave));
}
assert.ok(maxHeave > 0.03, `bump heave ${maxHeave}`);
assert.ok(Math.abs(bumpCar.state.heave) < 0.01 && Math.abs(bumpCar.state.pitch) < 0.01,
  `bump settled heave=${bumpCar.state.heave} pitch=${bumpCar.state.pitch}`);

// Determinism: identical input sequences produce identical state.
const seq = () => {
  const v = createVehiclePhysics('luxury-suv');
  for (let i = 0; i < 600; i++) v.step(DT, { throttle: Math.sin(i / 50) * 0.8, brake: i > 400 ? 0.5 : 0, steer: Math.sin(i / 33), surface: i > 300 ? 'wet-asphalt' : 'asphalt', grade: 0.03 });
  return JSON.stringify(v.state);
};
assert.equal(seq(), seq());
assert.throws(() => createVehiclePhysics('nope'), /unknown vehicle/);
assert.throws(() => createVehiclePhysics('executive-sedan').step(DT, { surface: 'lava' }), /unknown surface/);

// Travel integration: car mode drives, shows gear, brakes to a stop, and
// terrain grade reaches the physics (rolls back on an uphill-facing start).
const segments = roadSegments([{ road_type: 'Enkel bilveg', width_m: 6, points: [[0, 1000], [0, 2000]] }], [0, 1000]);
const flat = createTravel({ segments, ground: () => 3, blocked: () => false, start: { x: 0, y: 0, z: 0, yaw: 0, pitch: 0 }, vehicle: 'executive-sedan' });
flat.mode('car');
for (let i = 0; i < 180; i++) flat.update(DT, { forward: 1, right: 0, brake: 0 });
assert.ok(flat.state.speed > 5 && flat.state.distance > 5, `travel drive speed=${flat.state.speed} dist=${flat.state.distance}`);
assert.match(flat.state.gear, /^D\d/);
assert.ok(Number.isFinite(flat.state.bodyPitch + flat.state.bodyRoll));
for (let i = 0; i < 240; i++) flat.update(DT, { forward: 0, right: 0, brake: 1 });
assert.ok(Math.abs(flat.state.speed) < 0.5, `travel brake stop speed=${flat.state.speed}`);
const uphill = createTravel({ segments, ground: (x, z) => 3 - z * 0.1, blocked: () => false, start: { x: 0, y: 0, z: 0, yaw: 0, pitch: 0 } });
uphill.mode('car');
for (let i = 0; i < 60; i++) uphill.update(DT, { forward: 0, right: 0, brake: 0 });
assert.ok(uphill.state.speed < -0.2, `travel grade rollback speed=${uphill.state.speed}`);
// Suspension through travel: a smooth ridge across the road ahead lifts the
// body (heave/pitch from per-wheel ground heights) while driving over it.
const ridge = createTravel({ segments, ground: (x, z) => 3 + 0.12 * Math.exp(-(((z + 25) / 4) ** 2)),
  blocked: () => false, start: { x: 0, y: 0, z: 0, yaw: 0, pitch: 0 } });
ridge.mode('car');
let maxTravelHeave = 0;
for (let i = 0; i < 480; i++) {
  ridge.update(DT, { forward: 1, right: 0, brake: 0 });
  maxTravelHeave = Math.max(maxTravelHeave, Math.abs(ridge.state.heave || 0));
  assert.ok(Number.isFinite(ridge.state.bodyPitch + ridge.state.heave + ridge.state.speed), 'travel ridge non-finite');
}
assert.ok(maxTravelHeave > 0.015 && ridge.state.speed > 2, `travel ridge heave=${maxTravelHeave} speed=${ridge.state.speed}`);
// Junction turn through travel at town speed: slow to ~6 m/s, full steer
// for 2 s must rotate the car by more than ~0.9 rad (a real corner, not a
// sweeper), with the manual (assist-off) path used by the player.
const junction = createTravel({ segments, ground: () => 3, blocked: () => false, start: { x: 0, y: 0, z: 0, yaw: 0, pitch: 0 } });
junction.state.assist = false;
junction.mode('car');
for (let i = 0; i < 72; i++) junction.update(DT, { forward: 1, right: 0, brake: 0 });
const yawBeforeTurn = junction.state.yaw;
for (let i = 0; i < 120; i++) junction.update(DT, { forward: 0.3, right: 1, brake: 0 });
assert.ok(Math.abs(junction.state.yaw - yawBeforeTurn) > 0.9 && junction.state.speed > 2,
  `junction yaw=${junction.state.yaw - yawBeforeTurn} speed=${junction.state.speed}`);

// Live rain changes road grip without replacing the current car or resetting speed.
const surfaceRun = rain => {
  const t = createTravel({segments, ground: () => 3, blocked: () => false,
    start: {x: 0, y: 0, z: -250, yaw: 0, pitch: 0}, vehicle: 'executive-sedan'});
  t.mode('car');
  t.vehicle.state.u = 20;
  t.setRoadWetness(rain);
  const start = t.state.z;
  for (let i = 0; i < 600 && t.vehicle.state.u > .01; i++)
    t.update(DT, {forward: 0, right: 0, brake: 1});
  return {distance: start-t.state.z, surface: t.state.surface};
};
const stops=[0,.24,.26,.5,1].map(rain=>surfaceRun(rain).distance);
assert.ok(stops.every((d,i)=>!i||d>stops[i-1]),JSON.stringify(stops));
assert.ok(stops[2]-stops[1]<1,'no grip cliff at the wet HUD threshold');
assert.equal(surfaceRun(0).surface, 'asphalt');
assert.equal(surfaceRun(.8).surface, 'wet-asphalt');
assert.ok(surfaceRun(.8).distance > surfaceRun(0).distance+8);
// Direction-aware ABS: reverse slip has the opposite sign in body coordinates.
for(const surface of ['asphalt','wet-asphalt']){
  const v=createVehiclePhysics('executive-sedan');
  v.state.driveMode='R'; v.state.u=-5; v.state.wheelOmega.fill(-5/v.params.wheelRadius);
  let active=0;
  for(let i=0;i<180&&v.state.u<-.05;i++){
    v.step(DT,{brake:1,surface});
    active+=Number(v.state.absActive);
  }
  assert.ok(active>4&&Math.abs(v.state.u)<.1,`reverse ABS ${surface}: ${active}, ${v.state.u}`);
}

// Run the same input tape on six frame schedules (including alternating jitter).
function trace(frame){
  const t=createTravel({segments,ground:()=>3,blocked:()=>false,
    start:{x:0,y:0,z:-100,yaw:0,pitch:0},vehicle:'executive-sedan'});
  t.mode('car');t.state.assist=false;
  for(const input of [{forward:1,right:0},{forward:.35,right:.4},{forward:0,right:-.2,brake:.7}]){
    let remaining=2,i=0;
    while(remaining>1e-9){
      const dt=Math.min(remaining,frame(i++));
      t.update(dt,input);remaining-=dt;
    }
  }
  return JSON.stringify({travel:t.state,vehicle:t.vehicle.state});
}
const expected=trace(()=>DT);
for(const hz of [30,90,120,144])assert.equal(trace(()=>1/hz),expected,`same result at ${hz} Hz`);
assert.equal(trace(i=>i%2?1/100:1/42),expected,'irregular render frames');

const world=(blocked,traffic)=>createTravel({segments,ground:()=>3,blocked,traffic,
  start:{x:0,y:0,z:0,yaw:0,pitch:0},vehicle:'executive-sedan'});
const forward={forward:0,right:0,brake:0};
const velocity=(t,u,v=0)=>{t.vehicle.state.u=u;t.vehicle.state.v=v;t.vehicle.state.wheelOmega.fill(u/t.vehicle.params.wheelRadius);};
const wall=colliders([{polygon:[[-5,4],[5,4],[5,4.1],[-5,4.1]]}],[0,0]);
function runOnFoot(rain,hz){
  const t=world(()=>false);
  t.mode('walk');
  t.setRoadWetness(rain);
  for(let i=0;i<hz*2;i++) t.update(1/hz,{right:1,fast:true});
  assert.equal(t.state.speed,4.6);
  const x=t.state.x;
  t.state.yaw=Math.PI/2;
  t.update(DT,{});
  assert.ok(t.state.x>x && t.state.z===0,'turning the camera preserves momentum');
  for(let i=0;i<60;i++) t.update(DT,{});
  assert.equal(t.state.speed,0);
  assert.equal(t.state.distance,t.state.x);
  return t.state.x-x;
}
function weatherTrace(hz){
  const t=world(()=>false);
  t.mode('walk');
  t.setRain(1);
  t.setRain(0);
  for(let i=0;i<hz*2;i++) t.update(1/hz,{fast:true,forward:1});
  const {wetness,steps,runBlend}=t.state;
  assert.ok(Math.abs(wetness-Math.exp(-.14))<1e-10);
  assert.equal(runBlend,1);
  const before=steps;
  for(let i=0;i<hz;i++) t.update(1/hz,{fast:true,forward:1});
  assert.ok(Math.abs(t.state.steps-before-4.6/1.3)<1e-9);
  t.mode('car');
  assert.equal(t.state.steps,0);
  t.update(.1,{});
  assert.equal(t.state.surface,'wet-asphalt');
  t.setRain(1);
  t.update(.1,{});
  assert.ok(t.state.wetness>Math.exp(-.21));
  return [steps,t.state.wetness];
}
assert.deepEqual(weatherTrace(30),weatherTrace(144));
const dryRun=runOnFoot(0,30), wetRun=runOnFoot(1,30);
assert.equal(dryRun,runOnFoot(0,144));
assert.ok(dryRun>1 && wetRun>dryRun);
const walker=world(wall);
walker.mode('walk');
for(let i=0;i<85;i++) walker.update(DT,{forward:1,fast:true});
const before=walker.state.z;
for(let i=0;i<30;i++) walker.update(DT,{forward:1,right:1,fast:true});
assert.ok(before>=-3.68 && before<-3.59 && walker.state.z>=-3.68 && walker.state.x>.5);
walker.mode('drone');
walker.mode('walk');
walker.update(DT,{});
assert.equal(walker.state.speed,0);
console.log('TRAVEL_PASS car stops (m)', stops.map(d=>d.toFixed(2)), 'run stops (m)',dryRun,wetRun);
const clear=world(wall);
clear.mode('car');velocity(clear,24);
let hitWall=false, bounced=false;
for(let i=0;i<35;i++){
  clear.update(DT,forward);
  assert.ok(clear.state.z>-2,'front does not tunnel through 10 cm wall');
  if(clear.state.contact==='building:0'){
    hitWall=true;bounced ||= clear.state.speed<-.2;
  }
}
assert.ok(hitWall&&bounced,'wall arrests inward velocity and produces small rebound');
clear.mode('walk');clear.mode('car');assert.equal(clear.state.slip,0);

const side=colliders([{polygon:[[2.7,-10],[2.8,-10],[2.8,30],[2.7,30]]}],[0,0]);
const glance=world(side);glance.mode('car');glance.state.assist=false;
velocity(glance,10,5);
let slid=false;
for(let i=0;i<30;i++){
  glance.update(DT,forward);
  if(glance.state.contact==='building:0')slid ||= glance.state.speed>7;
}
assert.ok(slid&&glance.state.x<1.76,'glancing blow retains tangent speed without wall penetration');

const npc={...box(1.41,-8,0,2.35,.98),id:'traffic:fixture',vx:0,vz:0};
let trafficTicks=0;
const traffic={contacts:()=>[npc],advance:()=>{trafficTicks++;}};
const t=world(()=>false,traffic);
t.mode('car');velocity(t,18);
let hitNpc=false;
for(let i=0;i<45;i++){
  t.update(DT,forward);hitNpc ||= t.state.contact===npc.id;
  assert.ok(t.state.z>-4,'vehicle does not reach the inside of traffic vehicle');
}
assert.ok(hitNpc&&trafficTicks===45,'traffic is stepped synchronously and participates in collision');
const response=impact(8,-6,{nx:-1,nz:0,vx:1,vz:0});
assert.ok(response.vx<1&&response.vx>0&&response.vz===-6,'relative normal impulse preserves tangential speed');
assert.equal(overlap(box(0,0,0,2,.9),box(2.2,0,0,2,.9)),null,'adjacent lanes stay separate');
assert.ok(overlap(box(0,0,0,2,.9),box(1.8,1,Math.PI/4,2,.9)).depth>0,'angled corner overlaps');

// Mobile control contract in the cockpit sources.
const cockpit = readFileSync(new URL('./src/explore/cockpit.mjs', import.meta.url), 'utf8');
const css = readFileSync(new URL('./src/explore/cockpit.css', import.meta.url), 'utf8');
for (const needle of ['data-wheel', 'data-pedal="gas"', 'data-pedal="brake"', 'data-handbrake', "held('ArrowUp')", 'touch-car']) {
  assert.ok(cockpit.includes(needle), `cockpit missing ${needle}`);
}
assert.ok(css.includes('.touch-car') && css.includes('[data-mode=car] .touch-car'), 'css touch-car rules missing');
for (const id of Object.keys(VEHICLE_MODELS)) assert.ok(flat.vehicle.params.mass > 0, id);

// Advanced systems (PHYSICS-04): camber gain + aligning torque, ESC
// single-wheel braking, LSD on split-mu, tire temperature grip, brake fade,
// bump steer and tire enveloping.
{
  const v = createVehiclePhysics('executive-sedan');
  v.state.u = 14; v.state.wheelOmega.fill(14 / v.params.wheelRadius);
  for (let t = 0; t < 5; t += DT) v.step(DT, { throttle: 0.3, brake: 0, steer: 1 });
  assert.ok(v.state.camber[0] < v.state.camber[1] - 0.02,
    `camber outside<inside FL=${v.state.camber[0]} FR=${v.state.camber[1]}`);
  assert.ok(v.state.alignTorque < -50, `aligning torque restoring=${v.state.alignTorque}`);
  assert.ok(v.state.delta < v.steeringLimit(Math.abs(v.state.u), 0.85), 'compliance droop below rack target');

  const escCar = createVehiclePhysics('executive-sedan');
  escCar.state.u = 28; escCar.state.wheelOmega.fill(28 / escCar.params.wheelRadius);
  let escSeen = false, escBeta = 0;
  for (let t = 0; t < 5; t += DT) {
    escCar.step(DT, { throttle: 0.2, brake: 0, steer: 1 });
    escSeen = escSeen || escCar.state.escWheel >= 0;
    escBeta = Math.max(escBeta, Math.abs(Math.atan2(escCar.state.v, Math.max(Math.abs(escCar.state.u), 1))));
  }
  assert.ok(escSeen && escBeta < 0.15, `ESC wheel braking seen=${escSeen} beta=${escBeta}`);

  const launchIce = lsd => {
    const base = createVehiclePhysics('hot-hatchback').params;
    const car = createVehiclePhysics({ ...base, ...(lsd ? {} : { lsdGain: 0, lsdMax: 0 }) });
    for (let t = 0; t < 3; t += DT) car.step(DT, { throttle: 1, brake: 0, steer: 0, wheelGrip: [0.12, 1, 1, 1] });
    return car.state.u;
  };
  assert.ok(launchIce(true) > launchIce(false) * 1.4,
    `LSD split-mu on=${launchIce(true)} off=${launchIce(false)}`);

  const stopFrom100 = setup => {
    const car = createVehiclePhysics('executive-sedan');
    car.state.u = 100 / 3.6; car.state.wheelOmega.fill(car.state.u / car.params.wheelRadius);
    setup(car);
    let d = 0;
    for (let t = 0; t < 20 && car.state.u > 0.05; t += DT) { car.step(DT, { throttle: 0, brake: 1, steer: 0 }); d += car.state.u * DT; }
    return d;
  };
  const coldStop = stopFrom100(car => car.state.tireTemp.fill(25));
  const warmStop = stopFrom100(car => car.state.tireTemp.fill(95));
  assert.ok(warmStop < coldStop * 0.92, `warm tires stop shorter cold=${coldStop} warm=${warmStop}`);
  const fadedStop = stopFrom100(car => { car.state.tireTemp.fill(95); car.state.brakeTemp.fill(650); });
  assert.ok(fadedStop > warmStop * 1.03, `brake fade faded=${fadedStop} fresh=${warmStop}`);

  const bumpCar = createVehiclePhysics('executive-sedan');
  bumpCar.state.u = 8; bumpCar.state.wheelOmega.fill(8 / bumpCar.params.wheelRadius);
  for (let t = 0; t < 1; t += DT) bumpCar.step(DT, { throttle: 0.25, brake: 0, steer: 0 });
  let maxBumpSteer = 0;
  for (let t = 0; t < 0.4; t += DT) {
    bumpCar.step(DT, { throttle: 0.25, brake: 0, steer: 0, wheelGroundRel: [0.1, 0.1, 0, 0] });
    maxBumpSteer = Math.max(maxBumpSteer, Math.abs(bumpCar.state.bumpSteerAngle));
  }
  assert.ok(bumpCar.state.relEff[0] > 0.09, `enveloping settled relEff=${bumpCar.state.relEff[0]}`);
  assert.ok(maxBumpSteer > 0.003, `bump steer angle=${maxBumpSteer}`);
}

console.log('EXPLORE_VEHICLE_PHYSICS_PASS', `0-100 EV=${tEv.toFixed(1)}s sedan=${tSedan.toFixed(1)}s hatch=${tHatch.toFixed(1)}s SUV=${tSuv.toFixed(1)}s brake100-0 dry=${dry.toFixed(1)}m wet=${wet.toFixed(1)}m offroad=${off.toFixed(1)}m handbrake=${hbOnly.toFixed(1)}m`);
