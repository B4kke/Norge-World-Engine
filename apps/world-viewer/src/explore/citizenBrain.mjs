// Renderer-neutral bounded citizen decisions. All input is synthetic world
// state, not real residents or inferred private activity. No safety override.
import {visualContact,audibleContact,vehicleSound} from './citizenSenses.mjs';
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const finite=(v,f=0)=>Number.isFinite(v)?v:f;
const yawTo=(a,b)=>Math.atan2(b.x-a.x,a.z-b.z);
export function initBrain(p){
  p.brain={time:0,nextSense:(p.style%11)*.04,nextThink:0,commitUntil:0,
    restLatch:false,reason:'initial',scores:{},attention:null,alertUntil:0,
    crowd:0,blockedGoals:[],samples:0,decisions:0};
}
// Proximity/prediction heuristic, not line-of-sight or a collision solver.
// Threats are closing vehicle centres with an expanded footprint.
export function senseCitizen(p,pose,{cars=[],neighbors=[],blocked=null,events=[]}={}){
  let threat=null;
  for(const c of cars){
    const dx=c.x-pose.x,dz=c.z-pose.z;
    const vx=finite(c.vx)-finite(p.vx),vz=finite(c.vz)-finite(p.vz);
    const vv=vx*vx+vz*vz,d=Math.hypot(dx,dz);
    if(vv<.25||d>35||dx*vx+dz*vz>=0)continue;
    const time=clamp(-(dx*vx+dz*vz)/vv,0,2.5);
    const gap=Math.hypot(dx+vx*time,dz+vz*time);
    const extent=Math.hypot(finite(c.halfLength,2.35),finite(c.halfWidth,.98))+.7;
    if(gap>extent)continue;
    const visual=!blocked||visualContact(pose,c,blocked);
    const sound=vehicleSound(c);
    if(!visual&&!(sound&&audibleContact(pose,sound,blocked)))continue;
    const risk=(1-time/3)*clamp(1-(gap/extent)*.5,0,1);
    if(!threat||risk>threat.risk||(risk===threat.risk&&String(c.id)<String(threat.id)))
      threat={id:String(c.id??'vehicle'),kind:'traffic',channel:visual?'vision':'hearing',yaw:yawTo(pose,c),risk};
  }
  let crowd=0,person=null;
  for(const n of neighbors){
    if(n.id===p.style||n.id==='citizen:'+p.style)continue;
    const d=Math.hypot(n.x-pose.x,n.z-pose.z);
    if(d<3)crowd++;
    if(d>.65&&d<4&&(!blocked||visualContact(pose,n,blocked,4))&&(!person||d<person.distance||(d===person.distance&&String(n.id)<person.id)))
      person={id:String(n.id),kind:n.id==='player'?'player':'person',yaw:yawTo(pose,n),distance:d};
  }
  const heard=events.filter(e=>audibleContact(pose,e,blocked)).sort((a,b)=>Math.hypot(a.x-pose.x,a.z-pose.z)-Math.hypot(b.x-pose.x,b.z-pose.z)||String(a.id).localeCompare(String(b.id)))[0];
  if(!person&&heard)person={id:String(heard.id),kind:'sound',channel:'hearing',yaw:yawTo(pose,heard)};
  return {threat,person,crowd};
}
export function tickAwareness(p,dt,pose,perceive){
  const b=p.brain;b.time+=dt;
  b.blockedGoals=b.blockedGoals.filter(g=>g.until>b.time);
  if(b.time>=b.nextSense){
    b.nextSense=b.time+.5;b.samples++;
    const s=senseCitizen(p,pose,perceive?.(p,pose));
    b.crowd=s.crowd;
    if(s.threat){b.attention=s.threat;b.alertUntil=b.time+1.2;}
    else if(b.time>=b.alertUntil)b.attention=s.person;
  }
  if(b.attention?.kind==='traffic'&&b.time>=b.alertUntil)b.attention=null;
}
export function chooseIntent(p,{hour,rain=0,scheduled}={}){
  const b=p.brain,n=p.needs;
  if(n.energy<.22)b.restLatch=true;
  else if(n.energy>.55)b.restLatch=false;
  const urgent=b.restLatch||scheduled==='home';
  // No simulation hour means preserve the existing sandbox behavior.
  if(!Number.isFinite(hour)&&!b.restLatch)return p.intent;
  if(!urgent&&(b.time<b.nextThink||b.time<b.commitUntil))return p.intent;
  if(urgent&&p.intent==='home'&&b.time<b.nextThink)return p.intent;
  const scores={explore:.35,home:b.restLatch?2:0,transit:0,work:0,
    retail:.15+.7*n.errand,social:.15+.7*n.social*p.profile.sociability,
    exercise:p.role==='jogger'&&rain<.7?.3*n.energy:0};
  if(scheduled&&scheduled in scores)scores[scheduled]+=1;
  if(scheduled==='home')scores.home+=2;
  if(rain>.7)scores.exercise=0;
  if(p.intent in scores)scores[p.intent]+=.12;
  b.scores=scores;
  b.nextThink=b.time+2;b.decisions++;
  const next=urgent?'home':Object.keys(scores).sort((a,c)=>scores[c]-scores[a]||a.localeCompare(c))[0];
  b.reason=b.restLatch?'low-energy':scheduled==='home'?'routine-home':next===scheduled?'routine':'needs';
  if(next!==p.intent)b.commitUntil=b.time+12;
  return next;
}
export function rememberBlockedGoal(p,id){
  if(!id)return;
  const b=p.brain;
  const old=b.blockedGoals.find(g=>g.id===id);
  b.blockedGoals=b.blockedGoals.filter(g=>g.id!==id);
  const count=Math.min(4,(old?.count??0)+1);
  b.blockedGoals.push({id,count,until:b.time+15*count});
  if(b.blockedGoals.length>8)b.blockedGoals.shift();
}
export function goalPenalty(p,id){
  return p.brain?.blockedGoals.some(g=>g.id===id&&g.until>p.brain.time)?8:0;
}
export function brainSpeed(p){
  const b=p.brain;
  const caution=b.attention?.kind==='traffic'?.72:1;
  return Math.min(caution,clamp(1-.07*Math.max(0,b.crowd-2),.65,1));
}
export function brainSnapshot(p){
  const b=p.brain;
  return {reason:b.reason,attention:b.attention?.kind??null,attentionId:b.attention?.id??null,channel:b.attention?.channel??(b.attention?'vision':null),
    crowd:b.crowd,restLatch:b.restLatch,blockedGoals:b.blockedGoals.map(g=>g.id),
    samples:b.samples,decisions:b.decisions,scores:{...b.scores}};
}
