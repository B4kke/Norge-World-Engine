// Renderer-neutral citizen simulation: metres, seconds, local X east/Z south.
// A destination is always a reachable point on an admitted walking route;
// no claim of a real resident, timetable, shop opening or door access.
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
    const preferred=p.role==='commuter'?'transit':p.role==='shopper'?'retail':p.role==='social'?'public':null;
    const pool=all.filter(a=>a.id!==p.goal?.id&&(a.edge!==edge||Math.abs(a.m-p.m)>5));
    if(!pool.length)return null;
    const ranked=pool.map(a=>({a,score:hash(p.style*1009+p.serial*43+a.edge.id*13+Math.round(a.m))*2+
      (a.kind===preferred&&context.light!=='dusk'?2:0)+(a.kind==='walk'&&p.role==='jogger'?2:0)})).sort((a,b)=>b.score-a.score);
    for(const {a} of ranked.slice(0,8)){const itinerary=plan(p,a);if(itinerary)return {goal:a,itinerary};}
    return null;
  }
  return {nodes,links,anchors,choose};
}
export function initCitizen(p){
  p.role=roles[p.style%roles.length];p.serial=0;p.activity='walk';p.timer=p.style===0?0:hash(p.style)*2;
  p.stall=0;p.socialPartner=null;
  p.actualSpeed=0;p.travelled=0;p.gait=0;p.goal=null;p.itinerary=[];p.face=null;
  p.lateral=p.offset*(p.dir>0?1:-1);
}
export function citizenPose(p,useFace=true){
  // Fade lateral placement near joins to avoid snapping sides across paths.
  const fade=clamp(Math.min(p.m,p.path.length-p.m)/2,0,1);
  const pose=p.path.pose(p.m,p.lateral*fade,.42);
  pose.yaw+=p.dir<0?Math.PI:0;
  if(useFace&&Number.isFinite(p.face))pose.yaw=p.face;
  return pose;
}
function arrive(p){
  const kind=p.goal?.kind;
  p.activity=kind==='transit'?'wait-bus':kind==='retail'?'browse':p.role==='social'?'social-pause':p.role==='jogger'?'recover':'look-around';
  p.timer=(kind==='transit'?18:kind==='retail'?8:3)+hash(p.style*31+p.serial)*12;
  p.itinerary=[];p.actualSpeed=0;
}
export function stepCitizen(p,network,dt,context={}){
  dt=clamp(dt,0,.15);
  const before=citizenPose(p);
  if(p.timer>0){
    p.timer=Math.max(0,p.timer-dt);p.actualSpeed=0;
    if(p.timer===0){p.activity='walk';p.socialPartner=null;}
    return;
  }
  if(!p.itinerary.length){
    p.serial++;const plan=network.choose(p,context);
    if(plan){p.goal=plan.goal;p.itinerary=plan.itinerary;}
    else {p.goal=null;p.itinerary=[{path:p.path,end:p.dir>0?p.path.length:0,dir:p.dir}];}
  }
  let leg=p.itinerary[0];
  if(leg.path!==p.path){p.path=leg.path;p.m=leg.dir>0?0:p.path.length;}
  p.dir=leg.dir;
  const desiredOffset=p.offset*(p.dir>0?1:-1);
  p.lateral+=clamp(desiredOffset-p.lateral,-dt*.35,dt*.35);
  // Do not walk backward on a path to avoid a car; wait for the gap.
  const jog=p.role==='jogger'&&context.rain<.7;
  const desired=p.speed*(jog?1.85:p.role==='commuter'?1.16:1)*(context.rain>.65?1.08:1);
  const ahead=p.path.pose(clamp(p.m+p.dir*Math.max(.65,p.actualSpeed*dt+.35),0,p.path.length),p.lateral,.42);
  const blocked=context.blocked?.(ahead.x,ahead.z,.27);
  const obstacle=context.yieldAt?.(before,ahead,p);
  const target=blocked||obstacle?0:desired;
  p.actualSpeed+=clamp(target-p.actualSpeed,-3.4*dt,1.8*dt);
  if(blocked||obstacle){
    p.activity='yield';p.actualSpeed=0;p.stall+=dt;
    // A persistent obstacle may invalidate an itinerary; replan rather than
    // walking through geometry. Cars and other people remain dynamic hazards.
    if(p.stall>8){p.itinerary=[];p.timer=1+hash(p.style+p.serial)*2;p.stall=0;}
    return;
  }
  p.stall=0;
  p.activity=jog?'jog':'walk';
  const m=p.m+p.dir*Math.min(Math.abs(leg.end-p.m),p.actualSpeed*dt);
  p.travelled+=Math.abs(m-p.m);p.gait+=Math.abs(m-p.m)*4.8;p.m=m;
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
    const old=p.face??before.yaw;p.face=old+angle(pose.yaw,old)*(1-Math.exp(-7*dt));
  }
}
export function citizenSnapshot(p,network){
  const pose=citizenPose(p);
  return {id:'citizen:'+p.style,role:p.role,activity:p.rag?'fallen':p.activity,
    destination:p.goal?.id??null,socialPartner:p.socialPartner,path:network.links.get(p.path)?.id??null,
    m:p.m,x:pose.x,z:pose.z,yaw:pose.yaw,speed:p.actualSpeed??0};
}

// Pair already stationary citizens only, never teleport a character to a
// conversation or interrupt a road crossing. Partner IDs survive LOD changes.
export function socialEncounters(people,clock){
  const candidates=people.filter(p=>!p.rag&&p.timer>2&&['social-pause','look-around','browse'].includes(p.activity)&&!p.socialPartner);
  const paired=new Set();
  for(let i=0;i<candidates.length;i++){
    const a=candidates[i];if(paired.has(a)||a.role!=='social')continue;
    const ap=citizenPose(a);
    let best=null;
    for(let j=0;j<candidates.length;j++){
      const b=candidates[j];if(a===b||paired.has(b)||a.path!==b.path)continue;
      const bp=citizenPose(b),d=dist(ap,bp);
      if(d>.65&&d<2.2&&(!best||d<best.d))best={b,bp,d};
    }
    if(!best)continue;
    const {b,bp}=best;
    const duration=6+hash(a.style+b.style+Math.floor(clock))*6;
    a.activity=b.activity='social-pause';a.timer=b.timer=duration;
    a.socialPartner='citizen:'+b.style;b.socialPartner='citizen:'+a.style;
    a.face=Math.atan2(bp.x-ap.x,ap.z-bp.z);b.face=Math.atan2(ap.x-bp.x,bp.z-ap.z);
    paired.add(a);paired.add(b);
  }
  return paired.size/2;
}
