// Headless diagnostic: real or synthetic walkway geometry, synthetic agents.
// No renderer or ground mesh. Optional scripted vehicle contacts, not full traffic AI.
import {createCitizenNetwork,initCitizen,citizenPose,stepCitizen,socialEncounters} from './citizenLife.mjs';
import {crowdIndex,walkingDecision,createCrowdAdmission} from './crowdMotion.mjs';
import {updateConversations,updateGroups} from './citizenSocial.mjs';
import {pedestrianClearance} from './npcDriving.mjs';
import {overlap} from './vehicleContact.mjs';
export function stressCitizens(routes,people,{seconds=30,hz=30,blocked=()=>false,places=[],hour=12,carsAt=()=>[],traffic=null}={}){
  const network=createCitizenNetwork(routes,places),dt=1/hz;
  people.forEach(initCitizen);
  const initial=people.map(p=>citizenPose(p));
  let minGap=Infinity,maxStep=0,denied=0,overlapPairs=0,newOverlaps=0,visits=0,encounters=0;
  const oldPairs=new Set(),causes={},waitByCause={};
  let vehicleContactTicks=0,vehicleContactActors=new Set(),carOverlapTicks=0,busDwellTicks=0,maxJunctionWaiting=0;
  function measure(records,previous){
    const near=crowdIndex(records);
    const current=new Set();
    for(const r of records)for(const n of near(r.x,r.z,1.2)){
      if(n.id<=r.id)continue;
      const gap=Math.hypot(n.x-r.x,n.z-r.z);minGap=Math.min(minGap,gap);
      if(gap<.55-1e-6){const key=r.id+':'+n.id;current.add(key);if(previous&&!oldPairs.has(key))newOverlaps++;}
    }
    oldPairs.clear();for(const k of current)oldPairs.add(k);
    overlapPairs=Math.max(overlapPairs,current.size);
  }
  measure(initial.map((p,i)=>({id:people[i].style,...p})),false);
  for(let k=0;k<Math.round(seconds*hz);k++){
    const time=k*dt;
    updateConversations(people,time,citizenPose,blocked);
    if(k%hz===0){updateGroups(people,time);encounters+=socialEncounters(people,time,blocked,network);}
    const records=people.map(p=>({id:p.style,...citizenPose(p),vx:p.vx,vz:p.vz,radius:.55,path:p.path,m:p.m,dir:p.dir,waitSeconds:p.waitSeconds,waitReason:p.waitReason,retreat:p.retreat}));
    // Execute the shared runtime vehicle step, then pedestrian movement.
    if(traffic){traffic.setEnvironment({pedestrians:records.map(r=>({...r,radius:.35})),wet:0,visibility:1,demand:1});traffic.advance(dt);}
    const cars=traffic?traffic.contacts():carsAt(time),near=crowdIndex(records),gate=createCrowdAdmission(records,cars,blocked,dt);
    const goalLoad=new Map();for(const p of people)if(p.goal)goalLoad.set(p.goal.id,(goalLoad.get(p.goal.id)??0)+1);
    for(let j=0;j<people.length;j++){
      const p=people[(j+k)%people.length],before=citizenPose(p);
      stepCitizen(p,network,dt,{hour,rain:0,blocked,turnInPlace:true,goalLoad,acceptMove:gate.accept,admissionReason:gate.lastReason,peers:pos=>near(pos.x,pos.z,4,1),
        perceive:(_,pos)=>({neighbors:near(pos.x,pos.z,4,1),cars,blocked}),
        motion:(p,o)=>walkingDecision(p,{...o,neighbors:near(before.x,before.z,7,1),cars,blocked})});
      const after=citizenPose(p),step=Math.hypot(after.x-before.x,after.z-before.z);
      if(!Number.isFinite(step+after.yaw+p.gait+p.actualSpeed)||p.m<0||p.m>p.path.length+1e-6)
        throw Error('NPC_STRESS_INVALID_STATE:'+p.style);
      maxStep=Math.max(maxStep,step);gate.commit(p,after);
      if(p.waitSeconds>0&&p.waitReason)waitByCause[p.waitReason]=(waitByCause[p.waitReason]??0)+dt;
      if(cars.some(c=>pedestrianClearance(traffic?c:{...c,x:c.x+(c.vx??0)*dt,z:c.z+(c.vz??0)*dt},{...after,radius:.35})<0)){
        vehicleContactTicks++;vehicleContactActors.add(p.style);
      }
    }
    denied+=gate.denied();for(const [k,v] of Object.entries(gate.causes()))causes[k]=(causes[k]??0)+v;
    measure(records,true);
    if(traffic){
      for(let i=0;i<cars.length;i++)for(let j=i+1;j<cars.length;j++)if(overlap(cars[i],cars[j]))carOverlapTicks++;
      const stats=traffic.stats();busDwellTicks+=stats.busDwell;maxJunctionWaiting=Math.max(maxJunctionWaiting,stats.junctionWaiting);
    }
  }
  visits=people.reduce((n,p)=>n+p.livelihood.visits,0);
  return {population:people.length,seconds,hz,ticks:Math.round(seconds*hz),minGap:Number.isFinite(minGap)?minGap:null,maxStep,denied,overlapPairs,newOverlaps,visits,encounters,
    travelled:people.reduce((n,p)=>n+p.travelled,0),stalledAtEnd:people.filter(p=>p.waitSeconds>=2).length,
    longestWait:Math.max(0,...people.map(p=>p.maxWaitSeconds)),replans:people.reduce((n,p)=>n+p.replans,0),retreats:people.reduce((n,p)=>n+p.retreats,0),refuges:people.reduce((n,p)=>n+p.refuges,0),admissionCauses:causes,waitByCause,
    vehicleContactTicks,vehicleContactActors:vehicleContactActors.size,
    traffic:traffic?{...traffic.stats(),travelled:traffic.snapshot().reduce((n,a)=>n+a.odometer,0),carOverlapTicks,busDwellTicks,maxJunctionWaiting}:null,
    waitingActors:people.filter(p=>p.waitSeconds>=2).sort((a,b)=>b.waitSeconds-a.waitSeconds).slice(0,20).map(p=>({id:p.style,path:network.links.get(p.path)?.id,m:p.m,seconds:p.waitSeconds,reason:p.waitReason,replans:p.replans,dir:p.dir,lateral:p.lateral,width:p.path.walkWidth??1.6,goal:p.goal?.id??null}))};
}
