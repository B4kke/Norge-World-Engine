// Engine-independent traffic state transitions. Distances are route metres.
// No rules are inferred from an unclassified geographic intersection.
export const SPAWN_VISIBILITY=520;
export function busPlan(state,m,speed,stop,dt,policy,stopTarget){
  if(!Number.isFinite(stop)||state.phase==='served')return {target:Infinity,cap:Infinity};
  const remaining=stop-m;
  if(state.phase==='dwell'){
    state.remaining=Math.max(0,state.remaining-dt);
    if(state.remaining===0){state.phase='served';return {target:Infinity,cap:Infinity};}
    return {target:0,cap:stop};
  }
  // Never reverse a bus that was initially placed beyond its stop.
  if(remaining<-.01){state.phase='served';return {target:Infinity,cap:Infinity};}
  if(remaining<=.01&&speed<=.08){
    state.phase='dwell';state.remaining=5;
    return {target:0,cap:stop};
  }
  if(remaining>Math.max(35,speed*speed/(2*policy.decel)+speed*1.5))return {target:Infinity,cap:stop};
  return {target:stopTarget(Math.max(0,remaining),0,policy.decel,.35),cap:stop};
}
export function advanceBounded(m,speed,target,dt,cap,{accel=1.8,brake=4.5}={}){
  const next=Math.max(0,speed+Math.max(-brake*dt,Math.min(accel*dt,target-speed)));
  const distance=(speed+next)*.5*dt;
  if(m+distance>=cap&&cap>=m)return {m:cap,speed:0};
  return {m:m+distance,speed:next};
}
export function roundaboutController(){
  const tickets=new Map();let next=0,owner=null;
  return {decide(actors,playerInside=false){
    const valid=new Set(actors.map(a=>a.id));
    for(const id of tickets.keys())if(!valid.has(id))tickets.delete(id);
    const inside=actors.filter(a=>a.m+a.halfLength>=a.ring.entry&&a.m-a.halfLength<=a.ring.exit);
    const approaching=actors.filter(a=>a.m+a.halfLength<a.ring.entry&&a.ring.entry-a.m<=45);
    const eligible=new Set(approaching.map(a=>a.id));
    for(const id of tickets.keys())if(!eligible.has(id))tickets.delete(id);
    // Assign tickets in deterministic distance order for simultaneous arrivals.
    approaching.sort((a,b)=>(a.ring.entry-a.m)-(b.ring.entry-b.m)||a.id.localeCompare(b.id));
    for(const a of approaching)if(!tickets.has(a.id))tickets.set(a.id,next++);
    const ready=new Set(approaching.filter(a=>a.ready!==false).map(a=>a.id));
    if(owner&&!ready.has(owner))owner=null;
    if(playerInside||inside.length)return {allowed:null,waiting:tickets.size,occupied:inside.length};
    if(!owner)owner=[...tickets].filter(([id])=>ready.has(id)).sort((a,b)=>a[1]-b[1])[0]?.[0]??null;
    return {allowed:owner,waiting:tickets.size-(owner?1:0),occupied:0};
  }};
}
export function roundaboutExitSignal(path,m,speed){
  const ring=path.ring;
  if(!ring||m<ring.entry||m>ring.exit+2)return null;
  // The route compiler identifies the last point on the circulating arc.
  const lead=Math.max(6,Math.min(18,speed*2.5));
  return m>=ring.exit-lead?'right':null;
}
export function canRecycle(start,end,viewer,clear,visibility=SPAWN_VISIBILITY){
  if(!viewer||![viewer.x,viewer.z,start.x,start.z,end.x,end.z].every(Number.isFinite))return false;
  return clear&&Math.hypot(start.x-viewer.x,start.z-viewer.z)>visibility&&Math.hypot(end.x-viewer.x,end.z-viewer.z)>visibility;
}
export function vehicleObstacleTarget(gap,leadSpeed,policy,ownSpeed){
  if(!Number.isFinite(gap)||gap<=2)return 0;
  const lead=Math.max(0,Number.isFinite(leadSpeed)?leadSpeed:0);
  // Comfortable following target; emergency protection assumes the leader
  // can stop faster than the follower. Headway is a simulation parameter.
  const b=policy.decel,leaderBrake=5.5;
  const usable=Math.max(0,gap-2+lead*lead/(2*leaderBrake));
  const safe=Math.sqrt((b*.7)**2+2*b*usable)-b*.7;
  const desired=lead+(gap-2-ownSpeed*policy.headway)/Math.max(1,policy.headway);
  return Math.max(0,Math.min(safe,desired));
}

export function splitLampTriangles(index,vertexCount,xAt){
  const count=index?index.length:vertexCount;
  if(count%3!==0)return null;
  const sides={left:[],right:[]};
  for(let i=0;i<count;i+=3){
    const tri=[0,1,2].map(j=>index?index[i+j]:i+j);
    const xs=tri.map(xAt);
    // Reject shared/ambiguous geometry rather than flashing both sides.
    if(xs.some(x=>!Number.isFinite(x))||!(xs.every(x=>x<-.05)||xs.every(x=>x>.05)))return null;
    sides[xs[0]<0?'left':'right'].push(...tri);
  }
  return sides.left.length&&sides.right.length?sides:null;
}
export function signalOn(side,requested,clock){
  return side===requested&&Number.isFinite(clock)&&Math.floor(clock*2)%2===0;
}

// Detect a moving person's possible entry into the lane, not merely proximity
// to a pavement. All distances and velocities are in render-local metres.
export function pedestrianCorridorTarget(body,person,policy,stopTarget,ownSpeed){
  const dx=person.x-body.x,dz=person.z-body.z;
  const along=dx*body.fx+dz*body.fz,side=dx*(-body.fz)+dz*body.fx;
  const width=body.halfWidth+.5;
  const vx=Number.isFinite(person.vx)?person.vx:0,vz=Number.isFinite(person.vz)?person.vz:0;
  const lateralV=vx*(-body.fz)+vz*body.fx,alongV=vx*body.fx+vz*body.fz;
  if(along<-body.halfLength||along>policy.sight)return Infinity;
  if(Math.abs(side)<=width)return stopTarget(Math.max(0,along-body.halfLength-2),0,policy.decel);
  if(side*lateralV>=0||Math.abs(lateralV)<.1)return Infinity;
  const arrival=(Math.abs(side)-width)/Math.abs(lateralV);
  if(arrival>Math.min(3,Math.max(1,along/Math.max(1,ownSpeed)+.7)))return Infinity;
  const projected=along+alongV*arrival;
  return projected>=-body.halfLength&&projected<=policy.sight?
    stopTarget(Math.max(0,Math.min(along,projected)-body.halfLength-2),0,policy.decel):Infinity;
}
