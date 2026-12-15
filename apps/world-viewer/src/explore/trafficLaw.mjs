// Deterministic NPC safety policy, not a complete legal driving model.
// Legal basis: vegtrafikkloven §§ 3,6; trafikkreglene §§ 5,7,13.
export function stoppingTarget(distance,endSpeed=0,decel=2.8,reaction=.7){
  if(!Number.isFinite(distance)||distance<=0)return Math.max(0,endSpeed);
  const b=Math.max(.1,decel),t=Math.max(0,reaction);
  return Math.max(endSpeed,Math.sqrt((b*t)**2+endSpeed**2+2*b*distance)-b*t);
}
export function conditions({wet=0,visibility=1,surface=null}={}){
  wet=Number.isFinite(wet)?Math.max(0,Math.min(1,wet)):0;
  visibility=Number.isFinite(visibility)?Math.max(.1,Math.min(1,visibility)):1;
  const gravel=surface==='gravel';
  return {decel:(2.8-1.1*wet)*(gravel?.72:1),headway:2+wet+(gravel?.5:0),curveAccel:(2.1-.9*wet)*(gravel?.72:1),
    sight:Math.max(10,100*visibility)};
}
export function followingTarget(gap,leadSpeed,policy){
  if(!Number.isFinite(gap)||gap<=2)return 0;
  const v=Math.max(0,Number.isFinite(leadSpeed)?leadSpeed:0);
  return Math.min((gap-2)/policy.headway,stoppingTarget(gap-2,v,policy.decel));
}
export function curveTarget(yawA,yawB,span,policy){
  const angle=Math.abs(Math.atan2(Math.sin(yawB-yawA),Math.cos(yawB-yawA)));
  return angle<.005?Infinity:Math.sqrt(policy.curveAccel*Math.max(.1,span)/angle);
}
export function pedestrianTarget({x,z,fx,fz,halfLength},person,policy){
  // A person in the forward swept corridor must be protected regardless of
  // whether the crossing is marked. No inference of legal priority outside it.
  const dx=person.x-x,dz=person.z-z,lead=dx*fx+dz*fz,lateral=Math.abs(dx*fz-dz*fx);
  if(lead<0||lateral>2.0||lead>policy.sight)return Infinity;
  return stoppingTarget(Math.max(0,lead-halfLength-2),0,policy.decel);
}
export function routeLookahead(path,m,speed,policy){
  const horizon=Math.min(path.length,m+Math.max(15,speed*speed/(2*policy.decel)+speed*1.5));
  let target=Infinity;
  for(let q=m;q<horizon;q+=2){
    const limit=path.speedLimit(q);
    if(limit!=null)target=Math.min(target,stoppingTarget(q-m,limit/3.6,policy.decel));
    const a=path.pose(Math.max(0,q-3)),b=path.pose(Math.min(path.length,q+3));
    const corner=curveTarget(a.yaw,b.yaw,6,policy);
    if(Number.isFinite(corner))target=Math.min(target,stoppingTarget(q-m,corner,policy.decel));
  }
  const limit=path.speedLimit(horizon);
  if(limit!=null)target=Math.min(target,stoppingTarget(horizon-m,limit/3.6,policy.decel));
  return Math.min(target,stoppingTarget(policy.sight,0,policy.decel));
}
// ÅDT is vehicles/day in both directions, not a live count. For the current
// paired two-way demo routes only: steady average, half per direction,
// capped by spacing and a runtime budget. No rush-hour data is inferred.
export function dailyPopulation(aadt,length,cruise,fallback,coach=false){
  if(!Number.isFinite(aadt)||aadt<0||!Number.isFinite(length)||length<=0)return fallback;
  const estimate=aadt/86400/2*length/Math.max(3,cruise);
  const capacity=Math.max(1,Math.floor(length/15));
  return Math.max(coach?1:0,Math.min(18,capacity,Math.round(estimate)));
}
