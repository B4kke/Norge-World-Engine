// Headless diagnostic: real or synthetic walkway geometry, synthetic agents.
// No renderer, live cars, ground meshes, collision geometry unless supplied.
import {createCitizenNetwork,initCitizen,citizenPose,stepCitizen,socialEncounters} from './citizenLife.mjs';
import {crowdIndex,walkingDecision,createCrowdAdmission} from './crowdMotion.mjs';
import {updateConversations,updateGroups} from './citizenSocial.mjs';
export function stressCitizens(routes,people,{seconds=30,hz=30,blocked=()=>false,places=[],hour=12}={}){
  const network=createCitizenNetwork(routes,places),dt=1/hz;
  people.forEach(initCitizen);
  const initial=people.map(p=>citizenPose(p));
  let minGap=Infinity,maxStep=0,denied=0,overlapPairs=0,newOverlaps=0,visits=0,encounters=0;
  const stuck=new Map(),oldPairs=new Set();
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
    const records=people.map(p=>({id:p.style,...citizenPose(p),vx:p.vx,vz:p.vz,radius:.55}));
    const near=crowdIndex(records),gate=createCrowdAdmission(records,[],blocked,dt);
    const goalLoad=new Map();for(const p of people)if(p.goal)goalLoad.set(p.goal.id,(goalLoad.get(p.goal.id)??0)+1);
    for(let j=0;j<people.length;j++){
      const p=people[(j+k)%people.length],before=citizenPose(p);
      stepCitizen(p,network,dt,{hour,rain:0,blocked,turnInPlace:true,goalLoad,acceptMove:gate.accept,
        perceive:(_,pos)=>({neighbors:near(pos.x,pos.z,4),blocked}),
        motion:(p,o)=>walkingDecision(p,{...o,neighbors:near(before.x,before.z,7),blocked})});
      const after=citizenPose(p),step=Math.hypot(after.x-before.x,after.z-before.z);
      if(!Number.isFinite(step+after.yaw+p.gait+p.actualSpeed)||p.m<0||p.m>p.path.length+1e-6)
        throw Error('NPC_STRESS_INVALID_STATE:'+p.style);
      maxStep=Math.max(maxStep,step);gate.commit(p,after);
      const stalled=p.activity==='yield'&&step/dt<.08;
      stuck.set(p.style,stalled?(stuck.get(p.style)??0)+dt:0);
    }
    denied+=gate.denied();
    measure(records,true);
  }
  visits=people.reduce((n,p)=>n+p.livelihood.visits,0);
  return {population:people.length,seconds,hz,ticks:Math.round(seconds*hz),minGap:Number.isFinite(minGap)?minGap:null,maxStep,denied,overlapPairs,newOverlaps,visits,encounters,
    travelled:people.reduce((n,p)=>n+p.travelled,0),stalledAtEnd:[...stuck.values()].filter(x=>x>=2).length};
}
