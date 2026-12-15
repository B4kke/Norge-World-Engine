import assert from 'node:assert/strict';
import {createCitizenNetwork,initCitizen,citizenPose,stepCitizen,citizenSnapshot,socialEncounters} from './src/explore/citizenLife.mjs';
import {createSignClearance,solveSignPlacement,createPavementClearance} from './src/signPlacement.mjs';
const line=(a,b)=>{const length=Math.hypot(b[0]-a[0],b[1]-a[1]),yaw=Math.atan2(b[0]-a[0],a[1]-b[1]);return {length,pose(m,offset=0){const t=m/length;return {x:a[0]+t*(b[0]-a[0])+offset*Math.cos(yaw),z:a[1]+t*(b[1]-a[1])+offset*Math.sin(yaw),yaw};}};};
const routes=[line([0,0],[20,0]),line([20,0],[20,25]),line([20,25],[40,25]),line([100,100],[140,100])];
const network=createCitizenNetwork(routes,[{id:'bus',kind:'transit',x:37,z:25}]);
assert.equal(network.nodes.length,6);
assert.ok(network.anchors.some(a=>a.id==='bus'));
const person={path:routes[0],m:8,style:0,dir:1,offset:.3,speed:1.4};
initCitizen(person);
let seenBus=false,seenWait=false,seenOther=false;
for(let i=0;i<120*60;i++){
  const old=citizenPose(person);
  stepCitizen(person,network,1/60,{rain:0,blocked:()=>false});
  const current=citizenPose(person);
  assert.ok(Math.hypot(current.x-old.x,current.z-old.z)<.5,'discontinuous step');
  assert.notEqual(person.path,routes[3]);
  seenBus||=person.goal?.id==='bus';seenWait||=person.activity==='wait-bus';seenOther||=person.path!==routes[0];
}
assert.ok(seenBus&&seenWait&&seenOther);
const snapshot=citizenSnapshot(person,network);
assert.equal(snapshot.id,'citizen:0');assert.ok(Number.isFinite(snapshot.x+snapshot.z+snapshot.yaw));
person.timer=0;person.itinerary=[];const before=person.m;
stepCitizen(person,network,1/60,{blocked:()=>true});
assert.equal(person.m,before);assert.equal(person.activity,'yield');assert.equal(person.actualSpeed,0);
const road=(a,b,halfWidthM)=>({a,b,halfWidthM});
const axis={tangentEN:[1,0],closestEN:[0,0],signedLateralM:0};
const clearance=createSignClearance([road([-20,0],[20,0],3),road([0,-20],[0,20],3)],
 [road([-20,5],[20,5],.9)],[[[-10,7],[-5,7],[-5,11],[-10,11]]]);
const placed=solveSignPlacement({point:[0,0],axis,halfWidth:3,side:'V',clearance});
assert.equal(placed.clearanceUnresolved,false);
assert.ok(placed.pointEN[1]>0&&clearance(placed.pointEN).safe);
assert.ok(Math.abs(placed.pointEN[0])>3);
const none=solveSignPlacement({point:[0,0],axis,halfWidth:3,clearance,valid:()=>false});
assert.equal(none.clearanceUnresolved,true);
const surveyed=solveSignPlacement({point:[12,9],axis:{...axis,closestEN:[12,0],signedLateralM:9},halfWidth:3,clearance});
assert.deepEqual(surveyed.pointEN,[12,9]);
console.log('Citizen itineraries, safe stops and sign clearance regressions passed');

const pavement=createPavementClearance([{bounds:[0,0,10,10],coords:[0,0,1000,0,0,1000]}]);
assert.equal(pavement([1,9]),false);
assert.equal(pavement([9,1]),true);
const sa={path:routes[0],m:4,style:5,dir:1,offset:0,speed:1.3},sb={...sa,m:5.3,style:2};
initCitizen(sa);initCitizen(sb);
sa.activity='social-pause';sb.activity='look-around';sa.timer=sb.timer=5;
assert.equal(socialEncounters([sa,sb],0),1);
assert.equal(sa.socialPartner,'citizen:2');assert.equal(sb.socialPartner,'citizen:5');
assert.equal(socialEncounters([sa,sb],1),0);
