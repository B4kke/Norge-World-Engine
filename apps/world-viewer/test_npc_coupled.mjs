import assert from 'node:assert/strict';
import {route} from './src/explore/trafficRoute.mjs';
import {createTrafficSimulation} from './src/explore/trafficSimulation.mjs';
import {npcVehicle,npcState} from './src/explore/npcMotion.mjs';
import {stressCitizens} from './src/explore/citizenStress.mjs';
import {buildRoadNetwork,networkTrips} from './src/explore/roadNetwork.mjs';
import {exitSpaceClear} from './src/explore/npcJunctions.mjs';
import {box,overlap} from './src/explore/vehicleContact.mjs';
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

// Two independently arriving cars share a single synthetic conflict zone.
const east=route([[-45,0,0],[0,0,0,null,null,null,null,null,1],[45,0,0]]);
const north=route([[0,45,0],[0,0,0,null,null,null,null,null,1],[0,-45,0]]);
const first=testActor(east,1,5),second=testActor(north,2,5);
const junction=createTrafficSimulation({actors:[first,second],driving:[east,north]});
const junctionResult=stressCitizens([],[],{seconds:40,hz:30,traffic:junction});
assert.equal(junctionResult.traffic.carOverlapTicks,0);
assert.equal(junctionResult.traffic.terminal,2,'both conflicting approaches must eventually clear');
assert.ok(junctionResult.traffic.maxJunctionWaiting>0,'fixture must exercise reservation');
console.log('NPC_COUPLED_JUNCTION',JSON.stringify(junctionResult.traffic));

// Real route extension mechanism, using a synthetic directed circuit.
const circuit=buildRoadNetwork([{road_type:'Enkel bilveg',oneway:true,width_m:6,points:[[0,0],[100,0],[100,100],[0,100],[0,0]]}],[0,0]);
const trip=networkTrips(circuit,1)[0],circuitPath=route(trip.points);circuitPath.networkTrip=trip;
const loopCar=testActor(circuitPath,3,10);
const loopSimulation=createTrafficSimulation({actors:[loopCar],driving:[circuitPath],graph:circuit});
const loopResult=stressCitizens([],[],{seconds:180,hz:30,traffic:loopSimulation});
assert.equal(loopResult.traffic.networkTerminals,0);
assert.ok(loopResult.traffic.routeExtensions>=1);
assert.ok(loopResult.traffic.travelled>450,'must drive beyond one circuit');
assert.equal(loopResult.traffic.continuingActors,1);
console.log('NPC_COUPLED_CONTINUING_ROUTE',JSON.stringify(loopResult.traffic));

// An obstructed eastbound exit must not consume the junction reservation.
// An independently clear northbound approach can still go through.
const eastQueue=testActor(east,4,5),northQueue=testActor(north,5,5);
const blockedJunction=createTrafficSimulation({actors:[eastQueue,northQueue],driving:[east,north]});
const obstruction=box(16,0,Math.PI/2,2.35,.98);
assert.equal(exitSpaceClear(eastQueue,{id:eastQueue.id,halfLength:2.35,halfWidth:.98},52,[],obstruction),false);
assert.equal(exitSpaceClear(northQueue,{id:northQueue.id,halfLength:2.35,halfWidth:.98},52,[],obstruction),true);
const driver={mode:'drive',x:16,z:0,yaw:Math.PI/2,speed:0};
let contacts=0;
for(let i=0;i<30*20;i++){
  blockedJunction.advance(1/30,driver,obstruction);
  const [a,b]=blockedJunction.contacts();
  if(overlap(a,b)||overlap(a,obstruction)||overlap(b,obstruction))contacts++;
}
assert.ok(eastQueue.m<45,'blocked exit must hold before junction');
assert.ok(northQueue.m>55,'clear approach should not be starved');
assert.ok(blockedJunction.stats().exitBlockedTicks>0);
for(let i=0;i<30*30;i++){
  blockedJunction.advance(1/30);
  if(overlap(...blockedJunction.contacts()))contacts++;
}
assert.equal(contacts,0);
assert.equal(blockedJunction.stats().terminal,2,'both routes finish when exit clears');
console.log('NPC_COUPLED_EXIT_QUEUE',JSON.stringify(blockedJunction.stats()));
