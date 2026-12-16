// Local pedestrian interaction, independent of rendering. Metres and seconds.
// Candidate trajectories remain inside the supplied walkway corridor.
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
export function walkingPose(p,m,lateral=p.lateral){
  const fade=clamp(Math.min(m,p.path.length-m)/2,0,1);
  const pose=p.path.pose(m,lateral*fade,.42);
  pose.yaw+=p.dir<0?Math.PI:0;
  return pose;
}
export function crowdIndex(records,cellSize=4){
  const cells=new Map();
  for(const q of records){
    const k=Math.floor(q.x/cellSize)+':'+Math.floor(q.z/cellSize);
    if(!cells.has(k))cells.set(k,[]);cells.get(k).push(q);
  }
  return (x,z,r,padding=0)=>{
    const out=[];
    for(let i=Math.floor((x-r-padding)/cellSize);i<=Math.floor((x+r+padding)/cellSize);i++)
      for(let j=Math.floor((z-r-padding)/cellSize);j<=Math.floor((z+r+padding)/cellSize);j++)
        for(const q of cells.get(i+':'+j)??[])if(Math.hypot(q.x-x,q.z-z)<=r)out.push(q);
    return out;
  };
}
function vehicleGap(p,car,t){
  const dx=p.x-car.x-(car.vx??0)*t,dz=p.z-car.z-(car.vz??0)*t;
  const longitudinal=Math.abs(dx*car.fx+dz*car.fz)-car.halfLength;
  const lateral=Math.abs(dx*(-car.fz)+dz*car.fx)-car.halfWidth;
  return Math.hypot(Math.max(0,longitudinal),Math.max(0,lateral));
}
export function walkingDecision(p,{end,desired,preferred,neighbors=[],cars=[],blocked=()=>false,dt=1/60}){
  const origin=walkingPose(p,p.m);
  const halfWidth=Math.max(0,Math.min(1.5,(p.path.walkWidth??1.6)/2-.33));
  const remaining=Math.abs(end-p.m);
  const current=clamp(p.lateral,-halfWidth,halfWidth);
  const ahead=(t,speed,offset)=>walkingPose(p,p.m+p.dir*Math.min(remaining,speed*t),offset);
  const offsets=[preferred,current,preferred+p.dir*.22,preferred+p.dir*.45,0,-preferred]
    .map(x=>clamp(x,-halfWidth,halfWidth)).filter((v,i,a)=>a.indexOf(v)===i);
  let best=null;
  const rejected={static:0,vehicle:0,pedestrian:0};
  // Consider plausible side steps with a finite lateral velocity, and
  // progressively slower trajectories. Keep right unless passing requires it.
  candidates: for(const offset of offsets)for(const factor of [1,.75,.5,.25,0]){
    const speed=desired*factor;
    let score=0,valid=true;
    for(const t of [.25,.5,1,1.5]){
      const lat=current+clamp(offset-current,-.65*t,.65*t),q=ahead(t,speed,lat);
      if(blocked(q.x,q.z,.28)){rejected.static++;valid=false;break;}
      for(const car of cars){
        const initial=vehicleGap(origin,car,0),gap=vehicleGap(q,car,t);
        // Existing overlap must not prevent an actor from retreating.
        if(gap<.48&&gap<initial-.025){rejected.vehicle++;valid=false;break;}
        if(gap<1.15)score+=(1.15-gap)*1.8;
      }
      if(!valid)break;
      for(const n of neighbors){
        if(n.id===p.style)continue;
        const d=Math.hypot(q.x-n.x-(n.vx??0)*t,q.z-n.z-(n.vz??0)*t);
        const initial=Math.hypot(origin.x-n.x,origin.z-n.z);
        const hard=n.radius??.55;
        if(d<hard&&d<initial-.025){rejected.pedestrian++;valid=false;break;}
        if(d<1.05)score+=(1.05-d)*.75;
      }
      if(!valid)break;
    }
    if(!valid)continue;
    score+= (1-factor)*4+Math.abs(offset-preferred)*1.7+Math.abs(offset-current)*.6;
    if(!best||score<best.score)best={speed,offset,score};
    if(score<1e-8)break candidates;
  }
  const cause=()=>Object.keys(rejected).sort((a,b)=>rejected[b]-rejected[a])[0];
  if(!best)return {speed:0,offset:current,reason:cause(),emergency:true};
  // Safety check for the next actual integration step, independent of
  // the longer-horizon candidate score.
  const nextSpeed=p.actualSpeed+clamp(best.speed-p.actualSpeed,-2.8*dt,1.5*dt);
  const proposed=ahead(dt,Math.max(0,nextSpeed),current+clamp(best.offset-current,-.65*dt,.65*dt));
  const emergency=blocked(proposed.x,proposed.z,.28)||cars.some(c=>vehicleGap(proposed,c,dt)<.35&&vehicleGap(proposed,c,dt)<vehicleGap(origin,c,0)-.005)||
    neighbors.some(n=>n.id!==p.style&&Math.hypot(proposed.x-n.x,proposed.z-n.z)<.5&&Math.hypot(proposed.x-n.x,proposed.z-n.z)<Math.hypot(origin.x-n.x,origin.z-n.z)-.005);
  return {...best,reason:emergency||best.speed<desired*.99?(Object.values(rejected).some(Boolean)?cause():'caution'):'clear',emergency};
}

// Sequential final admission is independent of the predictive candidate
// ranking. Records describe the latest accepted position in this tick.
// Reject new/worsening overlaps, but allow escape from existing overlap.
// A 2.5 m query covers the hard radius plus bounded sub-metre tick movement.
export function createCrowdAdmission(records,cars=[],blocked=()=>false,dt=1/60){
  const nearby=crowdIndex(records),byId=new Map(records.map(r=>[r.id,r]));
  let denied=0,lastReason=null;
  const causes={invalid:0,static:0,pedestrian:0,vehicle:0};
  function reject(reason){denied++;causes[reason]++;lastReason=reason;return false;}
  function accept(p,from,to){
    const dx=to.x-from.x,dz=to.z-from.z,span=Math.hypot(dx,dz);
    lastReason=null;
    if(!Number.isFinite(span)||span>1)return reject('invalid');
    if(span<1e-8)return true;
    // Buckets describe tick-start positions, records can move up to one metre.
    const neighbors=nearby(from.x,from.z,2.5,1);
    const vehicles=cars.filter(car=>Math.hypot(car.x-from.x,car.z-from.z)<=Math.hypot(car.halfLength,car.halfWidth)+span+.48+Math.hypot(car.vx??0,car.vz??0)*dt);
    const steps=Math.max(1,Math.ceil(span/.08));
    for(let i=1;i<=steps;i++){
      const t=i/steps,point={x:from.x+dx*t,z:from.z+dz*t};
      if(blocked(point.x,point.z,.28))return reject('static');
      for(const n of neighbors){
        if(n.id===p.style)continue;
        const initial=Math.hypot(from.x-n.x,from.z-n.z);
        const gap=Math.hypot(point.x-n.x,point.z-n.z);
        if(gap<Math.min(initial,n.radius??.55)-1e-6)return reject('pedestrian');
      }
      for(const car of vehicles){
        const initial=vehicleGap(from,car,0);
        const gap=vehicleGap(point,car,dt*t);
        // A car that advances into a stationary actor is not a pedestrian
        // admission failure; never allow movement that worsens that contact.
        const stationary=vehicleGap(from,car,dt*t);
        if(gap<Math.min(.48,initial,stationary)-1e-6)return reject('vehicle');
      }
    }
    return true;
  }
  function commit(p,pose){
    const r=byId.get(p.style);if(r){r.x=pose.x;r.z=pose.z;r.vx=p.vx;r.vz=p.vz;}
  }
  return {accept,commit,denied:()=>denied,causes:()=>({...causes}),lastReason:()=>lastReason};
}
