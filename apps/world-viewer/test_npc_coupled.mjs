import assert from 'node:assert/strict';
import {route} from './src/explore/trafficRoute.mjs';
import {createTrafficSimulation} from './src/explore/trafficSimulation.mjs';
import {npcVehicle,npcState} from './src/explore/npcMotion.mjs';
import {stressCitizens} from './src/explore/citizenStress.mjs';
function testActor(path,id,m=0,coach=false){
  path.bumps??=[];
  const vehicleId=coach?'city-bus':'hot-hatchback';
  return {id:'test:'+id,vehicleId,path,m,coach,speed:0,initialPath:path,networkTrip:path.networkTrip??null,initialTrip:path.networkTrip??null,
    dynamics:npcVehicle(vehicleId,id),motion:npcState(),busState:{phase:'approach'},odometer:0,signal:null};
}
const road=route([[0,30],[0,-70]]);road.stop=50;
const cross=route([[-12,0],[12,0]]);cross.walkWidth=2.5;
const car=testActor(road,0,0,true),sim=createTrafficSimulation({actors:[car],driving:[road]});
const people=[{path:cross,m:5,style:0,dir:1,offset:0,speed:1.4}];
const result=stressCitizens([cross],people,{seconds:40,hz:30,traffic:sim});
assert.equal(result.vehicleContactTicks,0);
assert.equal(result.traffic.carOverlapTicks,0);
assert.ok(result.traffic.travelled>55,'vehicle must resume after bus dwell');
assert.ok(result.traffic.busDwellTicks>=149,'bus must dwell');
assert.ok(result.travelled>10,'pedestrian progress');
console.log('NPC_COUPLED_SYNTHETIC',JSON.stringify(result));
