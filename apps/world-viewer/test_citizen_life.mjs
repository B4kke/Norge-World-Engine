import assert from 'node:assert/strict';
import {stressCitizens} from './src/explore/citizenStress.mjs';
import {coordinateGroup,updateGroups} from './src/explore/citizenSocial.mjs';
import {dialogueContext,localDialogue} from './src/explore/citizenDialogue.mjs';
import {turnToward} from './src/explore/gait.mjs';
import {completeActivity,encodeProfiles,restoreProfiles,localProfileStore,profileScope} from './src/explore/citizenPersistence.mjs';
import {beginConversation,updateConversations} from './src/explore/citizenSocial.mjs';
import {visualContact,audibleContact} from './src/explore/citizenSenses.mjs';
import {senseCitizen,tickAwareness,chooseIntent,rememberBlockedGoal,goalPenalty,brainSpeed,brainSnapshot} from './src/explore/citizenBrain.mjs';
import {walkingDecision,walkingPose,crowdIndex,createCrowdAdmission} from './src/explore/crowdMotion.mjs';
import {worldClock,routineIntent,trafficDemand,updateNeeds} from './src/explore/citizenRoutine.mjs';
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

const clock=worldClock(23.99,60);
for(let i=0;i<60;i++)clock.advance(1/60);
assert.ok(clock.hour()<.01);
assert.equal(worldClock().hour('dusk'),21);
assert.ok(trafficDemand(8)>trafficDemand(3));
assert.ok(trafficDemand(16.5)>trafficDemand(23));
const commuter={path:routes[0],m:8,style:0,dir:1,offset:.3,speed:1.4};
initCitizen(commuter);commuter.profile.chronotype=0;
assert.equal(routineIntent(commuter,8),'transit');
assert.equal(routineIntent(commuter,12),'work');
assert.equal(routineIntent(commuter,23),'home');
const tired={...commuter,needs:{energy:.1,social:.2,errand:.2},activity:'rest-home'};
assert.equal(routineIntent(tired,8),'home');
updateNeeds(tired,10);assert.ok(tired.needs.energy>.1);
commuter.m=15;
for(let i=0;i<30*60;i++)stepCitizen(commuter,network,1/60,{hour:23,rain:0,blocked:()=>false});
assert.equal(commuter.activity,'rest-home');
assert.ok(Math.abs(commuter.m-8)<.01);
assert.equal(commuter.goal.id,'home:0');
assert.equal(sa.acquaintances['citizen:2'],1);
assert.equal(sb.acquaintances['citizen:5'],1);
console.log('Daily routine, home return, demand, social memory and clock regressions passed');

const broad=line([0,0],[30,0]);broad.walkWidth=2.6;
const walker={path:broad,m:5,style:6,dir:1,offset:.3,speed:1.45};
initCitizen(walker);walker.actualSpeed=1.4;
const obstaclePose=walkingPose(walker,6.2,.3);
const avoid=walkingDecision(walker,{end:25,desired:1.4,preferred:.3,neighbors:[{id:9,...obstaclePose,vx:0,vz:0}]});
assert.ok(avoid.speed<1.4||Math.abs(avoid.offset-.3)>.1);
assert.ok(Math.abs(avoid.offset)<=.97);
const open=walkingDecision(walker,{end:25,desired:1.4,preferred:.3});
assert.equal(open.speed,1.4);assert.equal(open.offset,.3);
const narrow=line([0,0],[30,0]);narrow.walkWidth=1;
walker.path=narrow;walker.lateral=0;
const wall=walkingDecision(walker,{end:25,desired:1.4,preferred:.3,blocked:()=>true});
assert.equal(wall.speed,0);assert.ok(wall.emergency);
const near=crowdIndex([{x:2,z:1,id:1},{x:40,z:40,id:2}]);
assert.equal(near(0,0,5).length,1);
const approaching={x:8,z:0,fx:-1,fz:0,halfLength:1,halfWidth:1,vx:-2,vz:0};
const vehicle=walkingDecision(walker,{end:25,desired:1.4,preferred:0,cars:[approaching]});
assert.ok(vehicle.speed<1.4);
const runner={path:broad,m:8,style:3,dir:1,offset:.2,speed:1.45};
initCitizen(runner);runner.timer=0;runner.itinerary=[{path:broad,end:20,dir:1}];
const simpleNetwork={choose:()=>null};
let peakSpeed=0,lastSpeed=0,braked=false;
for(let i=0;i<600;i++){
  const old=runner.m;
  stepCitizen(runner,simpleNetwork,1/60,{rain:0,blocked:()=>false});
  peakSpeed=Math.max(peakSpeed,runner.actualSpeed);
  if(runner.actualSpeed<lastSpeed-.01&&runner.m>18&&runner.m<19.99)braked=true;
  lastSpeed=runner.actualSpeed;
  if(runner.timer>0)break;
  assert.ok(runner.m>=old);
}
assert.ok(peakSpeed>1.8&&braked);
assert.ok(Math.abs(runner.m-20)<.01);
console.log('Predictive passing, vehicle awareness, corridor limits and braking regressions passed');

const twoWay=line([0,0],[40,0]);twoWay.walkWidth=2.6;
const meeting=[{path:twoWay,m:8,style:0,dir:1,offset:.3,speed:1.4},{path:twoWay,m:20,style:1,dir:-1,offset:.3,speed:1.4}];
for(const p of meeting){initCitizen(p);p.timer=0;p.itinerary=[{path:twoWay,end:p.dir>0?35:2,dir:p.dir}];}
let minimum=Infinity;
for(let i=0;i<900;i++){
  const records=meeting.map(p=>({id:p.style,...citizenPose(p),vx:p.vx,vz:p.vz}));
  for(const p of meeting)stepCitizen(p,simpleNetwork,1/60,{rain:0,blocked:()=>false,motion:(p,o)=>walkingDecision(p,{...o,neighbors:records})});
  const [a,b]=meeting.map(citizenPose);minimum=Math.min(minimum,Math.hypot(a.x-b.x,a.z-b.z));
}
assert.ok(minimum>=.55,'oncoming pedestrian separation');
assert.ok(meeting[0].m>meeting[1].m+5,'both walkers passed');
console.log('Two-way pedestrian encounter: minimum separation',minimum.toFixed(3),'m');

const stopped={path:broad,m:8,style:6,dir:1,offset:.2,speed:1.4};
initCitizen(stopped);stopped.timer=0;stopped.itinerary=[{path:broad,end:25,dir:1}];
for(let i=0;i<120;i++)stepCitizen(stopped,simpleNetwork,1/60,{rain:0,blocked:()=>false});
assert.ok(stopped.gaitStrength>.8);
const phaseBefore=stopped.gait,distBefore=stopped.travelled;
for(let i=0;i<60;i++)stepCitizen(stopped,simpleNetwork,1/60,{rain:0,blocked:()=>true});
assert.equal(stopped.gaitStrength,0);assert.equal(stopped.gait,phaseBefore);assert.equal(stopped.travelled,distBefore);
assert.ok(stopped.stall>.9&&stopped.idleWeights.scan>.99);
for(let i=0;i<120;i++)stepCitizen(stopped,simpleNetwork,1/60,{rain:0,blocked:()=>false});
assert.ok(stopped.gaitStrength>.8&&stopped.travelled>distBefore);assert.ok(stopped.idleWeights.scan<.01);
const identity={...stopped};initCitizen(identity);assert.deepEqual(identity.gaitVariation,stopped.gaitVariation);
const alternate={...stopped,style:7};initCitizen(alternate);assert.notDeepEqual(alternate.gaitVariation,stopped.gaitVariation);
const oldPhase=stopped.gait;stepCitizen(stopped,simpleNetwork,0);assert.equal(stopped.gait,oldPhase);
console.log('NPC gait stop/restart, activity blend and stable identity regressions passed');


// Brain tests use synthetic observations. Collision guards remain independent.
const mindful={path:broad,m:8,style:0,dir:1,offset:0,speed:1.4};
initCitizen(mindful);mindful.timer=0;mindful.profile.chronotype=0;mindful.needs.energy=.8;
const at={x:0,z:0,yaw:0};
const approachingCar={id:'car',x:8,z:0,vx:-5,vz:0,halfLength:2.35,halfWidth:.98};
assert.equal(senseCitizen(mindful,at,{cars:[approachingCar]}).threat.id,'car');
assert.equal(senseCitizen(mindful,at,{cars:[{...approachingCar,vx:5}]}).threat,null);
assert.equal(senseCitizen(mindful,at,{cars:[{...approachingCar,z:12}]}).threat,null);
tickAwareness(mindful,1/60,at,()=>({cars:[approachingCar]}));
assert.equal(brainSnapshot(mindful).attention,'traffic');assert.ok(brainSpeed(mindful)<1);
for(let i=0;i<100;i++)tickAwareness(mindful,1/60,at,()=>({}));
assert.equal(brainSnapshot(mindful).attention,null);
assert.ok(mindful.brain.samples<6);
assert.equal(chooseIntent(mindful,{hour:8,scheduled:'transit'}),'transit');
mindful.intent='transit';mindful.needs.energy=.1;
assert.equal(chooseIntent(mindful,{hour:8,scheduled:'transit'}),'home');
mindful.intent='home';mindful.needs.energy=.3;
assert.equal(chooseIntent(mindful,{hour:8,scheduled:'transit'}),'home');
mindful.needs.energy=.8;
for(let i=0;i<900;i++)tickAwareness(mindful,1/60,at,()=>({}));
assert.equal(chooseIntent(mindful,{hour:8,scheduled:'transit'}),'transit');
for(let i=0;i<12;i++)rememberBlockedGoal(mindful,'goal:'+i);
assert.equal(mindful.brain.blockedGoals.length,8);assert.equal(goalPenalty(mindful,'goal:11'),8);
for(let i=0;i<1000;i++)tickAwareness(mindful,1/60,at,()=>({}));
assert.equal(goalPenalty(mindful,'goal:11'),0);
const observer={path:broad,m:8,style:0,dir:1,offset:0,speed:1.4};
initCitizen(observer);observer.timer=2;observer.activity='wait-bus';
const old=observer.m;
for(let i=0;i<60;i++)stepCitizen(observer,simpleNetwork,1/60,{perceive:()=>({neighbors:[{id:'player',x:8,z:2}]})});
assert.equal(observer.m,old);assert.equal(brainSnapshot(observer).attention,'player');assert.ok(Number.isFinite(observer.face));
console.log('NPC brain perception, reaction expiry, intent hysteresis, bounded memory and stationary attention passed');

{
const eye={x:0,z:0,yaw:0},senseWall=(x,z)=>z< -2&&z> -3;
assert.equal(visualContact(eye,{x:0,z:-5},()=>false),true);
assert.equal(visualContact(eye,{x:0,z:5},()=>false),false);
assert.equal(visualContact(eye,{x:0,z:-5},senseWall),false);
assert.equal(audibleContact(eye,{x:0,z:-5,range:12},senseWall),false);
assert.equal(audibleContact(eye,{x:0,z:5,range:12},()=>false),true);
const rearCar={id:'rear',x:0,z:8,vx:0,vz:-5,halfLength:2,halfWidth:1};
assert.equal(senseCitizen(mindful,eye,{cars:[rearCar],blocked:()=>false}).threat.channel,'hearing');
assert.equal(senseCitizen(mindful,eye,{neighbors:[{id:'rear',x:0,z:3}],blocked:()=>false}).person,null);
}
console.log('NPC visual field, planar occlusion and synthetic hearing passed');

{
const a={path:broad,m:8,style:5,dir:1,offset:0,speed:1.4},b={...a,style:2,m:9.4};
initCitizen(a);initCitizen(b);beginConversation(a,b,0,10);
updateConversations([a,b],.2,citizenPose);
assert.equal(a.conversation.turn,'listen');assert.equal(b.conversation.turn,'speak');
updateConversations([a,b],2.4,citizenPose);
assert.equal(a.conversation.turn,'speak');assert.equal(b.conversation.turn,'listen');
b.brain.attention={kind:'traffic'};
updateConversations([a,b],3,citizenPose);
assert.equal(a.socialPartner,null);assert.equal(b.socialPartner,null);
beginConversation(a,b,4,10);b.brain.attention=null;b.rag={};
updateConversations([a,b],5,citizenPose);
assert.equal(a.conversation,null);assert.equal(b.conversation,null);
assert.equal(a.social.household,'synthetic-household:1');
}
console.log('NPC reciprocal conversation, turn taking and interruption passed');

{
const a={path:broad,m:8,style:5,dir:1,offset:0,speed:1.4};initCitizen(a);
const before=a.livelihood.credits;a.activity='work-break';completeActivity(a);
assert.equal(a.livelihood.credits,before+12);a.activity='browse';completeActivity(a);
assert.equal(a.livelihood.credits,before+8);
a.needs.energy=.42;a.acquaintances={'citizen:2':3};
const b={...a,m:15};initCitizen(b);
const raw=encodeProfiles([a]);assert.equal(restoreProfiles([b],raw),1);
assert.equal(b.needs.energy,.42);assert.equal(b.acquaintances['citizen:2'],3);assert.equal(b.m,15);
assert.deepEqual(b.livelihood,a.livelihood);
assert.equal(restoreProfiles([b],'{'),0);assert.equal(restoreProfiles([b],JSON.stringify({schema:2,actors:[]})),0);
const mem=new Map(),store=localProfileStore([broad],{getItem:k=>mem.get(k),setItem:(k,v)=>mem.set(k,v)});
assert.equal(store.save([a]),true);assert.equal(store.load([b]),1);
assert.notEqual(profileScope([broad]),profileScope([narrow]));
assert.notEqual(profileScope([broad],'origin-a'),profileScope([broad],'origin-b'));
a.serial=200000;a.lastVisits={'walk:0':199999};assert.equal(restoreProfiles([b],encodeProfiles([a])),1);assert.equal(b.lastVisits['walk:0'],199999);
assert.equal(localProfileStore([broad],{getItem(){throw Error('denied')},setItem(){throw Error('denied')}}).save([a]),false);
}
console.log('NPC synthetic economy, bounded profile persistence and failure handling passed');

{
const a={path:broad,m:8,style:0,dir:1,offset:0,speed:1.4};initCitizen(a);a.timer=0;
a.face=citizenPose(a).yaw;a.itinerary=[{path:broad,end:2,dir:-1}];
stepCitizen(a,simpleNetwork,1/60,{turnInPlace:true});
assert.equal(a.activity,'turn');assert.equal(a.m,8);assert.equal(a.travelled,0);assert.ok(a.turnPhase>0);
for(let i=0;i<180;i++)stepCitizen(a,simpleNetwork,1/60,{turnInPlace:true});
assert.ok(a.m<7);assert.ok(Math.abs(turnToward(3.13,-3.13,1/60)-3.13)<.04);
}
console.log('NPC stationary turn and restart regressions passed');

{
const a={path:routes[0],m:5,style:5,dir:1,offset:0,speed:1.4},b={...a,style:2,m:6.5};
initCitizen(a);initCitizen(b);a.intent=b.intent='social';
assert.ok(coordinateGroup(a,b,network,0));assert.equal(a.group.id,b.group.id);
assert.equal(network.choose(a).goal.id,network.choose(b).goal.id);
b.intent='home';updateGroups([a,b],1);assert.equal(a.group,null);assert.equal(b.group,null);
const separated={...b,path:routes[3],m:8};initCitizen(separated);separated.intent='social';
assert.equal(coordinateGroup(a,separated,network,0),false);
assert.equal(localDialogue(dialogueContext(a,'weather',{rain:1})),'Det er godt å ha regnjakke i dag.');
a.brain.attention={kind:'traffic'};assert.equal(localDialogue(dialogueContext(a,'destination')),'Pass på trafikken!');
}
console.log('NPC shared reachable destination, group cancellation and local dialogue passed');

{
  const a={style:0},b={style:1};
  const records=[{id:0,x:-.6,z:0,radius:.55},{id:1,x:.6,z:0,radius:.55}];
  const gate=createCrowdAdmission(records);
  assert.ok(gate.accept(a,records[0],{x:-.05,z:0}));gate.commit(a,{x:-.05,z:0});
  assert.equal(gate.accept(b,records[1],{x:.05,z:0}),false);
  assert.ok(gate.accept(b,records[1],{x:.8,z:0}));
  assert.equal(gate.denied(),1);
  const overlap=[{id:0,x:0,z:0},{id:1,x:.3,z:0}];
  const recovery=createCrowdAdmission(overlap);
  assert.ok(recovery.accept(a,overlap[0],{x:-.1,z:0}));
  assert.equal(recovery.accept(a,overlap[0],{x:.1,z:0}),false);
  const obstacle=createCrowdAdmission([],[],(x,z)=>x>.15&&x<.25);
  assert.equal(obstacle.accept(a,{x:0,z:0},{x:.4,z:0}),false);
}
console.log('NPC final admission: conflicting plans, overlap recovery and swept obstruction passed');

{
  const wide=line([0,0],[100,0]);wide.walkWidth=3;
  const actors=Array.from({length:8},(_,i)=>({path:wide,m:8+i*10,style:i,dir:i%2?1:-1,offset:.4,speed:1.3}));
  const result=stressCitizens([wide],actors,{seconds:30,hz:30});
  assert.equal(result.newOverlaps,0);assert.ok(result.travelled>100);assert.ok(result.maxStep<1);
  console.log('NPC_SYNTHETIC_STRESS',JSON.stringify(result));
}

{
  const a=line([0,0],[10,0]),b=line([10.2,0],[20,0]);
  const actor={path:a,m:a.length,style:0,dir:1,offset:0,speed:1.4};
  initCitizen(actor);actor.itinerary=[{path:b,end:5,dir:1}];
  const net=createCitizenNetwork([a,b]);
  const previous=citizenPose(actor);let calls=0;
  stepCitizen(actor,net,1/30,{acceptMove:()=>++calls===1});
  assert.equal(actor.path,a);assert.equal(actor.m,a.length);assert.equal(actor.travelled,0);
  stepCitizen(actor,net,1/30,{acceptMove:()=>true});
  assert.equal(actor.path,b);assert.ok(Math.abs(actor.travelled-Math.hypot(citizenPose(actor).x-previous.x,citizenPose(actor).z-previous.z))<1e-8);
}
console.log('NPC route handoff rollback and displacement accounting passed');

{
 const short=line([0,0],[10,0]),net=createCitizenNetwork([short]);
 for(const dir of [1,-1]){
  const p={path:short,m:dir===1?10:0,style:0,dir,offset:0,speed:1.4};initCitizen(p);
  for(let i=0;i<120;i++)stepCitizen(p,net,1/60,{});
  assert.ok(p.travelled>1);assert.ok(dir===1?p.m<9:p.m>1);
 }
}
console.log('NPC isolated outward endpoint recovery passed');

{
 const wide=line([0,0],[100,0]);wide.walkWidth=3;
 const actor={path:wide,m:10,style:0,dir:1,offset:.4,speed:1.4};
 initCitizen(actor);const net=createCitizenNetwork([wide]);
 actor.itinerary=[{path:wide,end:90,dir:1}];
 const lateral=actor.lateral;
 for(let i=0;i<1200;i++)stepCitizen(actor,net,1/60,{motion:()=>({speed:0,offset:-1,emergency:true,reason:'vehicle'})});
 assert.equal(actor.lateral,lateral);assert.ok(actor.replans>0);assert.ok(actor.waitSeconds>15,'continuous wait '+actor.waitSeconds);assert.equal(actor.waitReason,'vehicle');
 const records=[{id:0,x:1.95,z:0},{id:1,x:4.01,z:0}];
 const gate=createCrowdAdmission(records);gate.commit({style:1},{x:3.02,z:0});
 assert.equal(gate.accept({style:0},{x:1.95,z:0},{x:2.7,z:0}),false);
 assert.equal(gate.lastReason(),'pedestrian');
 const stop=createCrowdAdmission([],[],()=>true);
 assert.equal(stop.accept({style:0},{x:0,z:0},{x:.1,z:0}),false);
 assert.equal(stop.lastReason(),'static');assert.equal(stop.causes().static,1);
}
{
 const lane=line([0,0],[30,0]);lane.walkWidth=1.4;
 const car={id:'fixture-car',x:12,z:0,fx:0,fz:1,halfLength:2,halfWidth:1,vx:0,vz:0};
 const actors=[{path:lane,m:8,style:0,dir:1,offset:0,speed:1.4}];
 const result=stressCitizens([lane],actors,{seconds:20,hz:30,carsAt:time=>time<8?[car]:[]});
 console.log('NPC_MIXED_SCRIPTED_STRESS',JSON.stringify(result));
 assert.equal(result.vehicleContactTicks,0);assert.ok(result.longestWait>1,'wait '+result.longestWait);assert.ok(result.travelled>5,'travel '+result.travelled);
}
console.log('NPC continuous wait, emergency lateral stop and vehicle obstruction regressions passed');

{
 // Two opposing blocked actors, only one has a verified exit behind.
 const corridor=line([0,0],[18,0]),exit=line([0,0],[0,12]);corridor.walkWidth=1.4;exit.walkWidth=2;
 const net=createCitizenNetwork([corridor,exit]);
 const a={path:corridor,m:5,style:0,dir:1,offset:0,speed:1.4},b={path:corridor,m:5.8,style:1,dir:-1,offset:0,speed:1.4};
 initCitizen(a);initCitizen(b);a.timer=b.timer=0;
 a.waitSeconds=b.waitSeconds=4;a.waitReason=b.waitReason='pedestrian';
 a.itinerary=[{path:corridor,end:18,dir:1}];b.itinerary=[{path:corridor,end:0,dir:-1}];
 const peer={id:1,path:corridor,m:b.m,dir:b.dir,waitSeconds:4,waitReason:'pedestrian',retreat:false};
 assert.ok(net.escape(a));assert.equal(net.escape(b),null);
 assert.equal(createCitizenNetwork([corridor]).escape(a),null);
 stepCitizen(a,net,1/30,{peers:()=>[peer],acceptMove:()=>false});
 assert.equal(a.retreat,true);assert.equal(a.retreats,1);assert.equal(a.m,5);
 for(let i=0;i<500;i++)stepCitizen(a,net,1/30,{});
 assert.ok(a.travelled>5);assert.ok(a.retreats===1);
 // A vehicle wait must never trigger the retreat.
 const vehicleWait={path:corridor,m:5,style:2,dir:1,offset:0,speed:1.4};
 initCitizen(vehicleWait);vehicleWait.timer=0;vehicleWait.waitSeconds=5;vehicleWait.waitReason='vehicle';
 stepCitizen(vehicleWait,net,1/30,{peers:()=>[peer],motion:()=>({speed:0,offset:0,emergency:true,reason:'vehicle'})});
 assert.equal(vehicleWait.retreats,0);
}
console.log('NPC mapped escape route, single-party retreat and vehicle exclusion passed');

{
 const wide=line([0,0],[100,0]);wide.walkWidth=2.4;
 const net=createCitizenNetwork([wide]);
 const a={path:wide,m:10,style:0,dir:1,offset:.4,speed:1.4},b={path:wide,m:10,style:1,dir:-1,offset:.4,speed:1.4};
 initCitizen(a);initCitizen(b);
 assert.ok(net.choose(a).goal.m!==net.choose(b).goal.m,'ordinary destination slots differ');
 b.timer=0;b.waitSeconds=3;b.waitReason='pedestrian';b.itinerary=[{path:wide,end:0,dir:-1}];
 const peer={id:0,path:wide,m:10,dir:1,waitSeconds:3,waitReason:'pedestrian',retreat:false,...citizenPose(a)};
 const before=b.lateral;
 stepCitizen(b,net,1/30,{peers:()=>[peer],acceptMove:()=>false,motion:(p,o)=>({speed:0,offset:o.preferred,emergency:false,reason:'pedestrian'})});
 assert.equal(b.refuges,1);assert.equal(b.lateral,before,'refuge may not bypass final admission');
 stepCitizen(b,net,1/30,{peers:()=>[peer],acceptMove:()=>true,motion:(p,o)=>({speed:0,offset:o.preferred,emergency:false,reason:'pedestrian'})});
 assert.ok(b.lateral<before,'move away from peer');
}
console.log('NPC distributed walk goals and guarded lateral refuge passed');
