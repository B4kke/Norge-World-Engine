import assert from 'node:assert/strict';
import {driveAcoustics, passingTraffic, footfallPCM} from './src/explore/soundscape.mjs';
const base=driveAcoustics(12,{kind:'ice',rpm:1900,driveForce:1400,surface:'asphalt'});
const rev=driveAcoustics(12,{kind:'ice',rpm:3200,driveForce:5000,surface:'asphalt'});
assert.ok(rev.pulse>base.pulse&&rev.motor>base.motor&&rev.induction>base.induction);
assert.ok(driveAcoustics(12,{rpm:3200,driveForce:5000,shiftTimer:.15}).motor<rev.motor);
assert.equal(driveAcoustics(0,{kind:'ev',rpm:0}).motor,0);
assert.ok(driveAcoustics(17,{surface:'offroad',v:2,handbrake:true}).slip>base.slip);
assert.ok(driveAcoustics(12,{surface:'wet-asphalt'}).road>base.road);
const damp=driveAcoustics(12,{surface:'wet-asphalt',wetness:.5});
assert.equal(damp.tireHz,895);
assert.ok(damp.road>base.road && damp.road<driveAcoustics(12,{surface:'wet-asphalt'}).road);
assert.equal(driveAcoustics(0,{wetness:1}).road,0);
const listener={x:0,y:0,z:0,yaw:0,mode:'walk'};
const [near,far]=passingTraffic(listener,[
  {id:'far',x:-20,z:-26,yaw:0,speed:12},
  {id:'filtered',x:900,z:0,yaw:0,speed:12},
  {id:'near',x:4,z:-3,yaw:Math.PI,speed:12},
]);
assert.equal(near.id,'near');
assert.equal(far.id,'far');
assert.ok(near.pan>0&&far.pan<0&&near.level>far.level&&near.rate>far.rate);
assert.ok(passingTraffic({...listener,yaw:Math.PI},[{id:'n',x:4,z:0}])[0].pan<0);
assert.equal(passingTraffic(listener,Array.from({length:40},(_,id)=>({id,x:id,z:-3}))).length,4);
const step=(surface,seed)=>footfallPCM(surface,48000,seed);
const asphalt=step('asphalt',33);
assert.equal(asphalt.length,15360);
assert.equal(asphalt[0],0);
assert.deepEqual(asphalt,step('asphalt',33));
assert.notDeepEqual(asphalt,step('asphalt',34));
assert.notDeepEqual(asphalt,step('gravel',33));
assert.notDeepEqual(step('grass',33),step('gravel',33));
assert.ok(asphalt.some(x=>Math.abs(x)>.1)&&asphalt.every(x=>Number.isFinite(x)&&Math.abs(x)<=1));
console.log('EXPLORE_SOUNDSCAPE_PASS (powertrain, slip, weather, spatial traffic, procedural footfall)');
