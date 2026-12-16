import {box,overlap} from './vehicleContact.mjs';
// Conservative conflict-zone admission for network junctions. Not a
// right-of-way classifier: arrival order is a simulation fallback.
export function junctionReservations(){
  const owners=new Map(),tickets=new Map();let serial=0;
  return {decide(requests,blocked=new Set()){
    const groups=new Map(),admitted=new Set(),live=new Set();
    for(const r of requests){
      const key=r.zone+':'+r.id;live.add(key);
      if(!tickets.has(key))tickets.set(key,serial++);
      if(!groups.has(r.zone))groups.set(r.zone,[]);
      groups.get(r.zone).push(r);
    }
    for(const key of tickets.keys())if(!live.has(key))tickets.delete(key);
    for(const zone of owners.keys())if(!groups.has(zone))owners.delete(zone);
    for(const [zone,rs] of groups){
      const occupying=rs.filter(r=>r.inside);
      if(occupying.length){
        for(const r of occupying)admitted.add(r.id);
        owners.set(zone,occupying[0].id);continue;
      }
      const ready=rs.filter(r=>r.ready!==false);
      let owner=ready.find(r=>r.id===owners.get(zone));
      if(!owner){
        owner=ready.slice().sort((a,b)=>tickets.get(zone+':'+a.id)-tickets.get(zone+':'+b.id)||a.id.localeCompare(b.id))[0];
        if(owner)owners.set(zone,owner.id);else owners.delete(zone);
      }
      if(owner&&!blocked.has(zone))admitted.add(owner.id);
    }
    return admitted;
  }};
}
export function upcomingJunction(path,m,halfLength){
  return (path.junctions??[]).find(j=>j.m+7+halfLength>=m&&j.m-m<=35)??null;
}
export function turnIntent(path,m,speed){
  const junction=(path.junctions??[]).find(j=>j.m>=m-2&&j.m-m<=Math.max(8,Math.min(24,speed*3)));
  if(!junction||junction.m<4||junction.m+4>path.length)return null;
  const d=path.pose(junction.m+4).yaw-path.pose(junction.m-4).yaw;
  const angle=Math.atan2(Math.sin(d),Math.cos(d));
  return Math.abs(angle)>.45?(angle>0?'right':'left'):null;
}

// A ticket is a place in the queue, not a right to reserve from behind
// another car. Only a near, unqueued approach can hold an entry token.
// Shared-route arc distance handles curves; the local forward corridor
// also catches a leader on a different trip over the same stretch of road.
export function approachReady(actor,body,stop,actors,bodies){
  const remaining=stop-actor.m;
  if(remaining>12)return false;
  if(remaining<0)return true;
  for(let i=0;i<actors.length;i++){
    const other=actors[i],b=bodies[i];
    if(other.id===actor.id)continue;
    if(other.path===actor.path){
      const lead=other.m-actor.m;
      if(lead>0&&lead-b.halfLength<=remaining+.5)return false;
      continue;
    }
    const dx=b.x-body.x,dz=b.z-body.z;
    const lead=dx*body.fx+dz*body.fz;
    const lateral=Math.abs(dx*body.fz-dz*body.fx);
    if(lead>0&&lead-b.halfLength<=remaining+.5&&lateral<1.6&&
       b.fx*body.fx+b.fz*body.fz>.65)return false;
  }
  return true;
}

// Check that the complete body can leave the conflict zone. This is a
// conservative simulation guard, not a classification of legal priority.
// Use oriented rectangles on the outgoing route, not a radial exclusion.
export function exitSpaceClear(actor,body,zoneExit,bodies,playerBox=null){
  const path=actor.path,clearAt=zoneExit+body.halfLength+.5;
  if(!Number.isFinite(clearAt)||clearAt>path.length)return false;
  const end=Math.min(path.length,clearAt+2);
  for(const m of [clearAt,(clearAt+end)/2,end]){
    const p=path.pose(m,0,actor.coach?3:1.6);
    if(![p.x,p.z,p.yaw].every(Number.isFinite))return false;
    const space=box(p.x,p.z,p.yaw,body.halfLength+.75,body.halfWidth+.08);
    if(playerBox&&overlap(space,playerBox))return false;
    for(const other of bodies){
      if(other.id===actor.id)continue;
      if(overlap(space,other))return false;
    }
  }
  return true;
}
