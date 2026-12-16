// Renderer-neutral citizen simulation: metres, seconds, local X east/Z south.
// A destination is always a reachable point on an admitted walking route;
// no claim of a real resident, timetable, shop opening or door access.
import {advanceGait,activityWeights,gaitVariation,advanceTurn,turnToward} from './gait.mjs';
import {walkingPose} from './crowdMotion.mjs';
import {initLivelihood,completeActivity} from './citizenPersistence.mjs';
import {beginConversation,endConversation,socialProfile,coordinateGroup} from './citizenSocial.mjs';
import {initBrain,tickAwareness,chooseIntent,rememberBlockedGoal,goalPenalty,brainSpeed,brainSnapshot} from './citizenBrain.mjs';
import {initRoutine,routineIntent,updateNeeds,recordVisit,rememberEncounter} from './citizenRoutine.mjs';
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const hash=n=>(Math.imul((n|0)+73,2654435761)>>>0)/4294967296;
const dist=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
const roles=['commuter','shopper','local','jogger','visitor','social'];
const angle=(a,b)=>Math.atan2(Math.sin(a-b),Math.cos(a-b));
export function createCitizenNetwork(routes,places=[]){
  const nodes=[],links=new Map(),cells=new Map();
  function node(p){
    const x=Math.floor(p.x/.5),z=Math.floor(p.z/.5);
    for(let i=x-1;i<=x+1;i++)for(let j=z-1;j<=z+1;j++)for(const n of cells.get(i+':'+j)??[])
      if(dist(p,n)<=.35)return n;
    const n={id:nodes.length,x:p.x,z:p.z,edges:[]};nodes.push(n);
    const k=x+':'+z;if(!cells.has(k))cells.set(k,[]);cells.get(k).push(n);return n;
  }
  for(const [id,path] of routes.entries()){
    if(!(path.length>=2))continue;
    const a=node(path.pose(0)),b=node(path.pose(path.length));
    const edge={id,path,a,b};links.set(path,edge);a.edges.push(edge);if(b!==a)b.edges.push(edge);
  }
  const anchors=[];
  for(const place of places){
    if(!Number.isFinite(place.x)||!Number.isFinite(place.z))continue;
    let best=null;
    for(const e of links.values())for(let m=0;m<=e.path.length;m+=3){
      const p=e.path.pose(m),d=dist(p,place);
      if(!best||d<best.distance)best={edge:e,m,distance:d};
    }
    if(best&&best.distance<=26)anchors.push({...best,id:place.id,kind:place.kind});
  }
  // Add distributed ordinary destinations even with no named POIs.
  for(const edge of links.values())if(edge.path.length>=16)anchors.push({edge,m:edge.path.length*(.25+.5*hash(edge.id)),id:'walk:'+edge.id,kind:'walk'});
  const components=new Map();
  for(const n of nodes)if(!components.has(n)){
    const q=[n];components.set(n,n.id);
    for(let i=0;i<q.length;i++)for(const e of q[i].edges){
      const other=e.a===q[i]?e.b:e.a;
      if(!components.has(other)){components.set(other,n.id);q.push(other);}
    }
  }
  const byComponent=new Map();
  for(const a of anchors){const k=components.get(a.edge.a);if(!byComponent.has(k))byComponent.set(k,[]);byComponent.get(k).push(a);}
  function plan(p,goal){
    const edge=links.get(p.path);if(!edge)return null;
    if(edge===goal.edge)return [{path:p.path,end:goal.m,dir:goal.m>=p.m?1:-1}];
    const distances=new Map(),previous=new Map(),pending=new Set();
    for(const [n,cost] of [[edge.a,p.m],[edge.b,edge.path.length-p.m]]){
      if(!distances.has(n)||cost<distances.get(n)){distances.set(n,cost);previous.set(n,null);pending.add(n);}
    }
    let best=null;
    while(pending.size){
      let n;for(const k of pending)if(!n||distances.get(k)<distances.get(n))n=k;
      pending.delete(n);const d=distances.get(n);
      if(best&&d>best.cost)break;
      if(n===goal.edge.a||n===goal.edge.b){
        const cost=d+(n===goal.edge.a?goal.m:goal.edge.path.length-goal.m);
        if(!best||cost<best.cost)best={n,cost};
      }
      for(const e of n.edges){
        if(e===edge||e===goal.edge)continue;
        const other=e.a===n?e.b:e.a,next=d+e.path.length;
        if(next<(distances.get(other)??Infinity)){distances.set(other,next);previous.set(other,{node:n,edge:e});pending.add(other);}
      }
    }
    if(!best)return null;
    let n=best.n;const chain=[];
    while(previous.get(n)){const {node:from,edge:e}=previous.get(n);chain.unshift({path:e.path,end:e.a===from?e.path.length:0,dir:e.a===from?1:-1});n=from;}
    return [{path:p.path,end:n===edge.a?0:p.path.length,dir:n===edge.a?-1:1},...chain,
      {path:goal.edge.path,end:goal.m,dir:best.n===goal.edge.a?1:-1}];
  }
  function choose(p,context={}){
    const edge=links.get(p.path);if(!edge)return null;
    const all=byComponent.get(components.get(edge.a))??[];
    const intent=p.intent;
    if(intent==='home'&&p.home){
      const home={...p.home,edge:links.get(p.home.path)};
      if(home.edge){const itinerary=plan(p,home);if(itinerary)return {goal:home,itinerary};}
    }
    if(p.group&&!p.group.arrived&&p.group.intent===intent&&!goalPenalty(p,p.group.goalId)){
      const a=all.find(a=>a.id===p.group.goalId);
      if(a){const goal={...a,m:clamp(a.m+((p.style%5)-2)*.6,0,a.edge.path.length)};
        const itinerary=plan(p,goal);if(itinerary)return {goal,itinerary};}
    }
    const preferred=intent==='transit'?'transit':intent==='retail'?'retail':intent==='social'||intent==='work'?'public':intent==='exercise'?'walk':p.role==='commuter'?'transit':p.role==='shopper'?'retail':null;
    const pool=all.filter(a=>a.id!==p.goal?.id&&(a.edge!==edge||Math.abs(a.m-p.m)>5));
    if(!pool.length)return null;
    const ranked=pool.map(a=>({a,score:hash(p.style*1009+p.serial*43+a.edge.id*13+Math.round(a.m))*2+
      (a.kind===preferred?3:0)+(a.kind==='walk'&&intent==='exercise'?1:0)-((p.serial-(p.lastVisits?.[a.id]??-100))<3?1.5:0)-Math.min(3,(context.goalLoad?.get(a.id)??0)*.35)-goalPenalty(p,a.id)})).sort((a,b)=>b.score-a.score);
    for(const {a} of ranked.slice(0,8)){
      // Spread arrivals along a mapped walkway rather than stacking everyone
      // on the same landmark coordinate. No new access paths are inferred.
      const spread=((p.style%9)-4)*.8;
      const margin=Math.min(2,a.edge.path.length*.25);
      const goal={...a,m:clamp(a.m+spread,margin,a.edge.path.length-margin)};
      const itinerary=plan(p,goal);if(itinerary)return {goal,itinerary};
    }
    return null;
  }
  // A retreat uses only a mapped connected route behind the actor. Never
  // invent a sidestep into a road or a building to break a deadlock.
  function escape(p){
    const edge=links.get(p.path);if(!edge)return null;
    const node=p.dir>0?edge.a:edge.b,end=p.dir>0?0:p.path.length;
    if(Math.abs(p.m-end)>24)return null;
    const choices=node.edges.filter(e=>e!==edge&&e.path.length>=6&&e.a!==e.b).sort((a,b)=>a.id-b.id);
    if(!choices.length)return null;
    const next=choices[0],dir=next.a===node?1:-1,m=dir>0?Math.min(8,next.path.length):Math.max(0,next.path.length-8);
    return {goal:{edge:next,m,id:'escape:'+next.id,kind:'walk'},itinerary:[{path:p.path,end,dir:-p.dir},{path:next.path,end:m,dir}]};
  }
  return {nodes,links,anchors,choose,plan,escape};
}
export function initCitizen(p){
  p.role=roles[p.style%roles.length];p.serial=0;p.activity='walk';p.timer=p.style===0?0:hash(p.style)*2;
  p.stall=0;p.waitSeconds=0;p.maxWaitSeconds=0;p.replans=0;p.waitReason=null;p.retreat=false;p.retreats=0;p.refuge=null;p.refuges=0;p.socialPartner=null;p.busObserved=null;
  p.actualSpeed=0;p.travelled=0;p.gait=0;p.runBlend=0;p.gaitStrength=0;p.vx=0;p.vz=0;p.lookYaw=null;p.goal=null;p.itinerary=[];p.face=null;
  const maxOffset=Math.max(0,Math.min(1.5,(p.path.walkWidth??1.6)/2-.33));
  p.lateral=clamp(p.offset*(p.dir>0?1:-1),-maxOffset,maxOffset);
  p.turnPhase=0;p.turnStrength=0;p.idleWeights=activityWeights('walk');p.gaitVariation=gaitVariation(p.style);
  initRoutine(p);initBrain(p);p.social=socialProfile(p);p.conversation=null;p.group=null;initLivelihood(p);
}
export function citizenPose(p,useFace=true){
  // Fade lateral placement near joins to avoid snapping sides across paths.
  const pose=walkingPose(p,p.m);
  if(useFace&&Number.isFinite(p.face))pose.yaw=p.face;
  return pose;
}
function arrive(p){
  const kind=p.goal?.kind;
  recordVisit(p,p.goal);p.busObserved=null;p.retreat=false;
  if(p.group&&p.goal?.id===p.group.goalId)p.group.arrived=true;
  p.activity=kind==='home'?'rest-home':kind==='transit'?'wait-bus':kind==='retail'?'browse':p.intent==='work'&&kind==='public'?'work-break':p.role==='social'?'social-pause':p.role==='jogger'?'recover':'look-around';
  p.timer=(kind==='home'?25:kind==='transit'?18:kind==='retail'?8:p.activity==='work-break'?20:3)+hash(p.style*31+p.serial)*12;
  p.itinerary=[];p.actualSpeed=0;
}
export function stepCitizen(p,network,dt,context={}){
  dt=Number.isFinite(dt)?clamp(dt,0,.15):0;
  if(!dt)return;
  const travelled=p.travelled,yaw=citizenPose(p).yaw,wasWaiting=p.waitSeconds>0;
  advanceCitizen(p,network,dt,context);
  // A retry pause or turn without progress is still waiting. Arrival and
  // deliberate stationary activities are not a stall.
  if(p.travelled-travelled>=.08*dt||!['yield','turn','walk','jog'].includes(p.activity)){
    p.waitSeconds=0;p.waitReason=null;
  }else if(p.activity==='yield'||wasWaiting){
    p.waitSeconds+=dt;p.maxWaitSeconds=Math.max(p.maxWaitSeconds,p.waitSeconds);
  }
  advanceGait(p,p.travelled-travelled,dt);
  advanceTurn(p,angle(citizenPose(p).yaw,yaw),p.travelled-travelled,dt);
  if(p.conversation?.turn==='listen')p.idleWeights.talk=Math.max(0,p.idleWeights.talk-dt*5);
}
function advanceCitizen(p,network,dt,context){
  const before=citizenPose(p);
  if(p.refuge){p.refuge.remaining-=dt;if(p.refuge.remaining<=0)p.refuge=null;}
  updateNeeds(p,dt);
  tickAwareness(p,dt,before,context.perceive);
  p.vx=0;p.vz=0;
  {
    const scheduled=Number.isFinite(context.hour)?routineIntent(p,context.hour,context.rain??0):null;
    const intent=chooseIntent(p,{hour:context.hour,rain:context.rain,scheduled});
    if(intent!==p.intent){
      p.intent=intent;
      // Replan at the current position; never discard an active social encounter.
      if(p.timer<=0&&!p.retreat)p.itinerary=[];
      else if(p.activity==='rest-home'&&intent!=='home')p.timer=Math.min(p.timer,2);
    }
  }
  if(p.timer>0){
    p.timer=Math.max(0,p.timer-dt);p.actualSpeed=0;
    const attention=p.brain.attention;
    const look=attention?.kind==='traffic'?attention.yaw:p.lookYaw??attention?.yaw;
    if(Number.isFinite(look)){const old=p.face??before.yaw;p.face=old+clamp(angle(look,old),-dt*2.4,dt*2.4);}
    if(p.timer===0){completeActivity(p);endConversation(p);p.activity='walk';p.busObserved=null;p.lookYaw=null;}
    return;
  }
  // Resolve a confirmed opposing pedestrian conflict by yielding onto an
  // existing adjacent path. Only one actor may initiate: stable ID breaks
  // ties if both have an exit. Vehicle/static obstruction never qualifies.
  if(!p.retreat&&p.waitSeconds>=3&&p.waitReason==='pedestrian'&&p.brain.attention?.kind!=='traffic'){
    const self=network.escape(p);
    if(self){
      const peer=(context.peers?.(before)??[]).filter(n=>n.id!==p.style&&Number.isInteger(n.id)&&n.path===p.path&&n.dir===-p.dir&&
        (n.m-p.m)*p.dir>0&&Math.abs(n.m-p.m)<2.5&&n.waitSeconds>=2&&n.waitReason==='pedestrian'&&!n.retreat)
        .sort((a,b)=>Math.abs(a.m-p.m)-Math.abs(b.m-p.m)||a.id-b.id)[0];
      if(peer&&(!network.escape(peer)||p.style>peer.id)){
        rememberBlockedGoal(p,p.goal?.id);p.goal=self.goal;p.itinerary=self.itinerary;p.retreat=true;p.retreats++;p.stall=0;
      }
    }
  }
  if(!p.itinerary.length){
    p.serial++;const plan=network.choose(p,context);
    if(plan){p.goal=plan.goal;p.itinerary=plan.itinerary;}
    else {
      p.goal=null;
      const dir=(p.dir>0&&p.path.length-p.m<.006)||(p.dir<0&&p.m<.006)?-p.dir:p.dir;
      p.itinerary=[{path:p.path,end:dir>0?p.path.length:0,dir}];
    }
  }
  let leg=p.itinerary[0];
  const previousRoute={path:p.path,m:p.m,dir:p.dir};
  const handoff=leg.path!==p.path;
  if(handoff){
    const endpoint=leg.path.pose(leg.dir>0?0:leg.path.length);
    if(context.acceptMove&&!context.acceptMove(p,before,endpoint)){
      p.actualSpeed=0;p.activity='yield';p.waitReason=context.admissionReason?.()??'handoff';recordStall(p,dt,0);return;
    }
    p.path=leg.path;p.m=leg.dir>0?0:p.path.length;
  }
  p.dir=leg.dir;
  // A handoff may be accepted even if this tick only turns or arrives.
  function accountHandoff(){
    if(!handoff)return;
    const after=citizenPose(p),metres=dist(before,after);
    p.travelled+=metres;p.vx=(after.x-before.x)/dt;p.vz=(after.z-before.z)/dt;
  }
  // Turn before starting in a substantially different direction, rather than
  // walking backwards while the body catches up. Keep obstacle guards.
  const heading=citizenPose(p,false).yaw;
  if(context.turnInPlace&&p.actualSpeed<.12&&Number.isFinite(p.face)&&Math.abs(angle(heading,p.face))>.65&&!context.blocked?.(before.x,before.z,.28)){
    p.face=turnToward(p.face,heading,dt);p.actualSpeed=0;p.activity='turn';accountHandoff();return;
  }
  if(p.itinerary.length===1&&Math.abs(p.m-leg.end)<.006){accountHandoff();arrive(p);return;}
  const maxOffset=Math.max(0,Math.min(1.5,(p.path.walkWidth??1.6)/2-.33));
  let desiredOffset=clamp(p.offset*(p.dir>0?1:-1),-maxOffset,maxOffset);
  // Side-by-side contention: one actor shifts toward the already occupied
  // side of the mapped corridor, never crosses the other actor. A short
  // hold prevents immediately undoing the accepted displacement.
  if(!p.refuge&&!p.retreat&&p.waitSeconds>=2&&p.waitReason==='pedestrian'&&context.acceptMove&&p.brain.attention?.kind!=='traffic'){
    const peers=(context.peers?.(before)??[]).filter(n=>n.id!==p.style&&Number.isInteger(n.id)&&n.path===p.path&&Math.abs(n.m-p.m)<.8&&n.waitSeconds>=1&&n.waitReason==='pedestrian'&&!n.retreat);
    const peer=peers.sort((a,b)=>dist(a,before)-dist(b,before)||a.id-b.id)[0];
    if(peer&&p.style>peer.id){
      const choices=[-maxOffset,maxOffset].map(offset=>({offset,gap:dist(walkingPose(p,p.m,offset),peer)})).sort((a,b)=>b.gap-a.gap);
      const best=choices[0];
      if(best.gap>dist(before,peer)+.12){p.refuge={offset:best.offset,remaining:3};p.refuges++;}
    }
  }
  if(p.refuge)desiredOffset=clamp(p.refuge.offset,-maxOffset,maxOffset);
  const previousLateral=p.lateral;
  // Do not walk backward on a path to avoid a car; wait for the gap.
  const jog=p.role==='jogger'&&(context.rain??0)<.7&&(p.intent==='exercise'||!Number.isFinite(context.hour));
  const desired=p.speed*(p.retreat?.72:jog?1.85:p.intent==='transit'?1.16:1)*(.78+.22*p.needs.energy)*(context.rain>.65?1.08:1)*brainSpeed(p);
  const aheadM=p.m+p.dir*Math.min(Math.abs(leg.end-p.m),Math.max(.65,p.actualSpeed*dt+.35));
  const fade=clamp(Math.min(aheadM,p.path.length-aheadM)/2,0,1);
  const ahead=p.path.pose(aheadM,p.lateral*fade,.42);
  const blocked=context.blocked?.(ahead.x,ahead.z,.27);
  const obstacle=context.yieldAt?.(before,ahead,p);
  const terminal=p.itinerary.length===1;
  const approachSpeed=terminal?Math.sqrt(2*1.5*Math.abs(leg.end-p.m)):Infinity;
  const targetSpeed=Math.min(desired,approachSpeed);
  const decision=context.motion?.(p,{end:leg.end,desired:p.refuge?0:targetSpeed,preferred:desiredOffset,dt})??
    {speed:blocked||obstacle?0:targetSpeed,offset:desiredOffset,emergency:blocked||obstacle};
  // Emergency stop freezes lateral as well as forward movement.
  if(!decision.emergency)p.lateral+=clamp(decision.offset-p.lateral,-dt*.65,dt*.65);
  p.actualSpeed=decision.emergency?0:p.actualSpeed+clamp(decision.speed-p.actualSpeed,-2.8*dt,1.5*dt);
  if(p.actualSpeed<.035&&decision.speed<.035)p.actualSpeed=0;
  const yielding=decision.emergency||decision.speed<.08;
  p.activity=yielding?'yield':jog&&p.actualSpeed>1.8?'jog':'walk';
  if(yielding)p.waitReason=decision.reason??(blocked?'static':obstacle?'vehicle':'caution');
  // Charge patience only after measuring actual accepted movement.
  const m=p.m+p.dir*Math.min(Math.abs(leg.end-p.m),p.actualSpeed*dt);
  const next=walkingPose(p,m);
  const staticBlocked=context.blocked?.(next.x,next.z,.28);
  if(staticBlocked||(context.acceptMove&&!context.acceptMove(p,before,next))){
    p.waitReason=staticBlocked?'static':context.admissionReason?.()??'admission';
    p.lateral=previousLateral;
    // Roll back the whole path handoff if the combined movement is denied.
    if(handoff)Object.assign(p,previousRoute);
    p.actualSpeed=0;p.activity='yield';recordStall(p,dt,0);return;
  }
  const metres=dist(before,next);
  p.travelled+=metres;
  recordStall(p,dt,metres);
  p.m=m;
  if(dt>0){p.vx=(next.x-before.x)/dt;p.vz=(next.z-before.z)/dt;}
  if(p.timer>0)return;
  if(Math.abs(p.m-leg.end)<.006){
    p.itinerary.shift();
    if(!p.itinerary.length){if(!p.goal)p.dir*=-1;arrive(p);}
    else {
      leg=p.itinerary[0];const next=leg.path.pose(leg.dir>0?0:leg.path.length);
      // A route transition may use only a shared, very close endpoint.
      if(dist(citizenPose(p),next)>.4){p.itinerary=[];arrive(p);}
    }
  }
  const pose=citizenPose(p,false);
  if(p.activity==='walk'||p.activity==='jog'){
    p.lookYaw=null;const old=p.face??before.yaw;p.face=old+clamp(angle(pose.yaw,old),-dt*4,dt*4);
  }
}
function recordStall(p,dt,metres){
  if(metres/dt>=.08||p.activity!=='yield'){p.stall=0;return;}
  p.stall+=dt;
  if(p.stall>8*p.profile.patience){
    rememberBlockedGoal(p,p.goal?.id);
    p.itinerary=[];p.retreat=false;p.timer=1+hash(p.style+p.serial)*2;p.replans++;p.stall=0;p.actualSpeed=0;
  }
}
export function citizenSnapshot(p,network){
  const pose=citizenPose(p);
  return {id:'citizen:'+p.style,role:p.role,activity:p.rag?'fallen':p.activity,
    destination:p.goal?.id??null,intent:p.intent,busObserved:p.busObserved,needs:{...p.needs},knownPeople:Object.keys(p.acquaintances).length,socialPartner:p.socialPartner,conversation:p.conversation?{...p.conversation}:null,household:p.social.household,group:p.group?{...p.group}:null,livelihood:{...p.livelihood},path:network.links.get(p.path)?.id??null,
    m:p.m,x:pose.x,z:pose.z,yaw:pose.yaw,speed:p.actualSpeed??0,gaitStrength:p.gaitStrength,runBlend:p.runBlend,stalledSeconds:p.waitSeconds,retrySeconds:p.stall,maxWaitSeconds:p.maxWaitSeconds,replans:p.replans,retreats:p.retreats,retreat:p.retreat,refuges:p.refuges,waitReason:p.waitReason,turnStrength:p.turnStrength,brain:brainSnapshot(p)};
}

// Pair already stationary citizens only, never teleport a character to a
// conversation or interrupt a road crossing. Partner IDs survive LOD changes.
export function socialEncounters(people,clock,blocked,network=null){
  const candidates=people.filter(p=>!p.rag&&p.timer>2&&['social-pause','look-around','browse'].includes(p.activity)&&!p.socialPartner);
  const paired=new Set();
  for(let i=0;i<candidates.length;i++){
    const a=candidates[i];if(paired.has(a)||(a.role!=='social'&&!(a.needs.social>.8&&a.profile.sociability>.6)))continue;
    const ap=citizenPose(a);
    let best=null;
    for(let j=0;j<candidates.length;j++){
      const b=candidates[j];if(a===b||paired.has(b)||a.path!==b.path)continue;
      const bp=citizenPose(b),d=dist(ap,bp);
      const score=d-Math.min(5,a.acquaintances['citizen:'+b.style]??0)*.18;
      if(a.brain.attention?.kind==='traffic'||b.brain.attention?.kind==='traffic'||blocked?.((ap.x+bp.x)/2,(ap.z+bp.z)/2,.05))continue;
      if(d>.65&&d<2.2&&(!best||score<best.score))best={b,bp,d,score};
    }
    if(!best)continue;
    const {b,bp}=best;
    const duration=6+hash(a.style+b.style+Math.floor(clock))*6;
    beginConversation(a,b,clock,duration);
    if(network)coordinateGroup(a,b,network,clock);
    rememberEncounter(a,b);rememberEncounter(b,a);
    a.lookYaw=Math.atan2(bp.x-ap.x,ap.z-bp.z);b.lookYaw=Math.atan2(ap.x-bp.x,bp.z-ap.z);
    paired.add(a);paired.add(b);
  }
  return paired.size/2;
}
