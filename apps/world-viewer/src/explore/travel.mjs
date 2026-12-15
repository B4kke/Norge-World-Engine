import {createRagdoll} from './peoplePhysics.mjs';
import { stepLength } from './gait.mjs';
import { createVehiclePhysics, roadConditions } from './vehiclePhysics.mjs';
import {box, overlap, sweep, impact} from './vehicleContact.mjs';

// Render-local metres, clockwise bearings from grid north, seconds.
const clamp = (x, min, max) => Math.max(min, Math.min(max, x));
const turn = angle => Math.atan2(Math.sin(angle), Math.cos(angle));
const modes = ['drone', 'car', 'walk'];
const TICK=1/60;

export function roadSegments(paths, origin) {
  const result = [];
  for (const path of paths) {
    if (!['Enkel bilveg', 'Kanalisert veg', 'Rundkjøring', 'source-width-overlay'].includes(path.road_type)) continue;
    for (let i = 1; i < path.points.length; i++) {
      const [e,n] = path.points[i-1], [endE,endN] = path.points[i];
      const dx = endE-e, dz = n-endN;
      const length = Math.hypot(dx,dz);
      if (length < .01) continue;
      result.push({x:e-origin[0], z:origin[1]-n, dx:dx/length, dz:dz/length,
        length, width:path.width_m ?? 4.6, observed:path.road_type === 'source-width-overlay',sourceWidthId:path.width_source_object_id==null?null:String(path.width_source_object_id),surface:null});
    }
  }
  return result;
}

export function nearestRoad(segments, x, z, yaw, align = false) {
  let best = null;
  for (const s of segments) {
    const u = clamp((x-s.x)*s.dx + (z-s.z)*s.dz, 0, s.length);
    const px = s.x+u*s.dx, pz = s.z+u*s.dz;
    const d2 = (x-px)**2 + (z-pz)**2;
    if (best && d2 > best.cost) continue;
    const dot = s.dx*Math.sin(yaw)-s.dz*Math.cos(yaw);
    const cost = d2 + (s.observed ? 0 : 1.2) + (align ? 25*(1-Math.abs(dot)) : 0);
    if (best && cost >= best.cost) continue;
    const bearing = Math.atan2(s.dx,-s.dz) + (dot < 0 ? Math.PI : 0);
    const lane = s.width >= 5.6 ? s.width*.235 : 0;
    best = {x:px+Math.cos(bearing)*lane, z:pz+Math.sin(bearing)*lane, bearing,
      cost, distance:Math.sqrt(d2), width:s.width,surface:s.surface};
  }
  return best;
}

export function colliders(features, origin) {
  const polygons = features.map((f,id) => {
    const p = f.polygon.map(([x,y]) => [x-origin[0],origin[1]-y]);
    const xs=p.map(a=>a[0]), zs=p.map(a=>a[1]);
    return {p,id,left:Math.min(...xs),right:Math.max(...xs),top:Math.min(...zs),bottom:Math.max(...zs)};
  });
  const cells=new Map(), cell=v=>Math.floor(v/32);
  for(const polygon of polygons){
    for(let i=cell(polygon.left);i<=cell(polygon.right);i++)
      for(let j=cell(polygon.top);j<=cell(polygon.bottom);j++){
        const key=i+':'+j;
        if(!cells.has(key))cells.set(key,[]);
        cells.get(key).push(polygon);
      }
  }
  function contact(x,z,r){
    for(let i=cell(x-r);i<=cell(x+r);i++)
      for(let j=cell(z-r);j<=cell(z+r);j++)
        for(const {p,id,left,right,top,bottom} of cells.get(i+':'+j)??[]){
      if (x<left-r || x>right+r || z<top-r || z>bottom+r) continue;
      let inside=false,best=Infinity,nx=0,nz=0,edgeX=0,edgeZ=0;
      for(let i=0,j=p.length-1;i<p.length;j=i++){
        const [a,b]=p[j],[c,d]=p[i],dx=c-a,dz=d-b;
        const t=clamp(((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz||1),0,1);
        const rx=x-a-t*dx,rz=z-b-t*dz,distance=rx*rx+rz*rz;
        if(distance<best){best=distance;nx=rx;nz=rz;edgeX=-dz;edgeZ=dx;}
        if((b>z)!==(d>z) && x<a+dx*(z-b)/dz)inside=!inside;
      }
      const d=Math.sqrt(best);
      if(inside || d<r){
        const sign=inside?-1:1, l=Math.hypot(edgeX,edgeZ)||1;
        return {id:'building:'+id,nx:d>1e-8?sign*nx/d:edgeX/l,nz:d>1e-8?sign*nz/d:edgeZ/l,depth:inside?r+d:r-d};
      }
    }
    return null;
  }
  return Object.assign((x,z,r)=>Boolean(contact(x,z,r)),{contact});
}

export function createTravel({segments, ground, blocked, start, limit=498, vehicle:vehicleId, traffic}) {
  const s = {wetness:0};
  const vehicleSim = createVehiclePhysics(vehicleId);
  let rainTarget=null, accumulator=0;
  const P=vehicleSim.params;
  const halfWidth=Math.max(P.trackFront,P.trackRear)/2+.18;
  const halfLength=Math.max(P.frontAxle,P.wheelbase-P.frontAxle)+.9;
  const carBox=p=>box(p.x,p.z,p.yaw,halfLength,halfWidth);
  function probe(p) {
    const body=carBox(p);
    // Rounded footprint for building outlines, oriented box for vehicles.
    let hit=null;
    const reach=halfLength-halfWidth;
    for(const f of [-reach,-reach/2,0,reach/2,reach]){
      const x=p.x+f*body.fx,z=p.z+f*body.fz,r=halfWidth;
      let h=blocked.contact?.(x,z,r);
      if(!h && (Math.abs(x)>limit-r||Math.abs(z)>limit-r)){
        h=Math.abs(x)>Math.abs(z)?{id:'edge-x',nx:-Math.sign(x),nz:0,depth:Math.abs(x)-(limit-r)}:
          {id:'edge-z',nx:0,nz:-Math.sign(z),depth:Math.abs(z)-(limit-r)};
      }
      if(!h&&!blocked.contact&&blocked(x,z,r)){
        const e=.055;
        const nx=Number(blocked(x-e,z,r))-Number(blocked(x+e,z,r));
        const nz=Number(blocked(x,z-e,r))-Number(blocked(x,z+e,r));
        const len=Math.hypot(nx,nz);
        h={id:'obstacle',nx:len?nx/len:0,nz:len?nz/len:0,depth:.001};
      }
      if(h&&(!hit||h.depth>hit.depth))hit=h;
    }
    for(const other of traffic?.contacts()??[]){
      if(Math.abs(other.x-p.x)>11||Math.abs(other.z-p.z)>11)continue;
      const h=overlap(body,other);
      if(h&&(!hit||h.depth>hit.depth))hit={...h,id:other.id,vx:other.vx,vz:other.vz};
    }
    return hit;
  }
  const fits = (x,z,r) => Math.max(Math.abs(x),Math.abs(z)) <= limit-r && !blocked(x,z,r);
  function syncVehicle() {
    const v=vehicleSim.state;
    s.speed=v.u; s.steer=v.delta; s.gear=v.gearLabel; s.rpm=Math.round(v.rpm);
    s.bodyPitch=v.pitch; s.bodyRoll=v.roll; s.braking=v.braking; s.abs=v.absActive;
    s.heave=v.heave; s.wheelDisp=[...v.wheelDisp]; s.wheelAngles=[...v.wheelAngles];
    s.steerL=v.steerL; s.steerR=v.steerR; s.slip=v.tireSlip; s.driveForce=v.driveForce;
  }
  function reset() {
    Object.assign(s, start, {mode:'drone', speed:0, steer:0, roll:0, look:0, distance:0, assist:true});
    s.fall=null;
    s.steps=s.runBlend=s.walkVX=s.walkVZ=0; accumulator=0; vehicleSim.reset(); s.surface=null; s.contact=null; syncVehicle();
  }
  function mode(next) {
    if (!modes.includes(next) || next===s.mode) return;
    if (next==='car' || (next==='walk' && !fits(s.x,s.z,.32))) {
      const road=nearestRoad(segments,s.x,s.z,s.yaw);
      if (!road) return;
      s.x=clamp(road.x,2-limit,limit-2);
      s.z=clamp(road.z,2-limit,limit-2);
      s.yaw=road.bearing;
    }
    Object.assign(s,{mode:next, speed:0, steer:0, look:0, distance:0, pitch:next==='drone'?-.32:0});
    s.fall=null;
    s.steps=s.runBlend=s.walkVX=s.walkVZ=0; accumulator=0; vehicleSim.reset(); s.surface=null; s.contact=null; syncVehicle();
    s.y=ground(s.x,s.z)+(next==='drone'?16:next==='walk'?1.68:.065);
  }
  function toggleFall(anchors){
    if(s.mode!=='walk')return;
    if(s.fall){
      s.fall.riseRequested=true;
      return;
    }
    if(!anchors)return;
    const rag=createRagdoll(ground,fits);
    // A stumble carries the existing horizontal momentum into the fall.
    const tip=Math.max(0,1.25-s.speed);
    rag.init(anchors,[s.walkVX+Math.sin(s.yaw)*tip,0,s.walkVZ-Math.cos(s.yaw)*tip]);
    s.fall={rag,age:0,rise:0,riseRequested:false};
    s.walkVX=s.walkVZ=s.speed=s.runBlend=0;
  }
  function fallStep(dt){
    const f=s.fall;
    if(f.rise){
      f.rise=Math.min(1,f.rise+dt/1.25);
      if(f.rise>=1)s.fall=null;
      return;
    }
    f.age+=dt;
    f.rag.step(dt);
    const [x,y,z]=f.rag.positions().pelvis;
    if(fits(x,z,.32)){s.x=x;s.z=z;s.y=ground(x,z)+1.68;}
    if(f.riseRequested && f.age>.6 && (f.rag.maxSpeed()<.7 || f.age>2.4))f.rise=dt/1.25;
  }
  function walk(dt, forward, right, fast) {
    if(s.fall)return fallStep(dt);
    // Keep momentum in world axes even when the camera turns.
    const magnitude=Math.hypot(forward,right);
    const scale=(fast?4.6:1.65)/Math.max(1,magnitude);
    const sin=Math.sin(s.yaw), cos=Math.cos(s.yaw);
    const dx=(sin*forward+cos*right)*scale-s.walkVX;
    const dz=(-cos*forward+sin*right)*scale-s.walkVZ;
    // Tunable acceleration limits in m/s², shared across both axes.
    const braking=dx*s.walkVX+dz*s.walkVZ<0;
    const limit=(braking?8:fast?5:4)*(1-.25*s.wetness);
    const fraction=Math.min(1,limit*dt/Math.max(1e-9,Math.hypot(dx,dz)));
    let vx=s.walkVX+dx*fraction, vz=s.walkVZ+dz*fraction;
    const radius=.32;
    const free=(u,v)=>fits(s.x+u*dt,s.z+v*dt,radius);
    if (!free(vx,vz)) {
      const hit=blocked.contact?.(s.x+vx*dt,s.z+vz*dt,radius);
      if (hit) {
        // Spend the acceleration budget along the wall once contact
        // cancels inward motion. Preserve any outward velocity.
        const tangent=-s.walkVX*hit.nz+s.walkVZ*hit.nx;
        const along=tangent+clamp(-dx*hit.nz+dz*hit.nx,-limit*dt,limit*dt);
        const outward=Math.max(0,vx*hit.nx+vz*hit.nz);
        vx=outward*hit.nx-along*hit.nz;
        vz=outward*hit.nz+along*hit.nx;
      }
      // Recheck the tangent at corners and handle bounds or boolean colliders.
      if (!free(vx,vz)) {
        if (free(vx,0)) vz=0;
        else if (free(0,vz)) vx=0;
        else vx=vz=0;
      }
    }
    s.walkVX=vx;
    s.walkVZ=vz;
    s.speed=Math.hypot(vx,vz);
    // Count half strides from actual travel after resolving contacts.
    s.runBlend=clamp((s.speed-1.65)/(4.6-1.65),0,1);
    s.steps+=s.speed*dt/stepLength(s.runBlend);
    s.distance+=s.speed*dt;
    s.x+=vx*dt;
    s.z+=vz*dt;
    s.y=ground(s.x,s.z)+1.68;
  }
  function step(dt, input) {
    const {forward=0, right=0, up=0, fast, brake}=input;
    if (rainTarget!==null) {
      const rate=rainTarget>s.wetness?.65:.07;
      s.wetness+=(rainTarget-s.wetness)*(1-Math.exp(-rate*dt));
    }
    traffic?.advance(dt,s,s.mode==='car'?carBox(s):null);
    const previousYaw=s.yaw;
    s.contact=null;
    const car=s.mode==='car', drone=s.mode==='drone';
    if (s.mode==='walk') return walk(dt,forward,right,fast);
    let lateral=0;
    if (car) {
      const road=nearestRoad(segments,s.x,s.z,s.yaw,true);
      const off=!road||road.distance>road.width/2+.6;
      const surface=off?'offroad':road.surface==='gravel'?'gravel':s.wetness>=.25?'wet-asphalt':'asphalt';
      s.surface=surface;
      let steerIn=clamp(right||0,-1,1);
      if (Math.abs(steerIn)<.03 && s.assist && !off && vehicleSim.state.u>1) {
        const look=4+Math.abs(vehicleSim.state.u)*.58;
        const target=nearestRoad(segments,s.x+Math.sin(s.yaw)*look,s.z-Math.cos(s.yaw)*look,s.yaw,true);
        const delta=turn(Math.atan2(target.x-s.x,s.z-target.z)-s.yaw);
        const desired=clamp(Math.atan2(5.4*Math.sin(delta),look),-.46,.46);
        steerIn=clamp(desired/vehicleSim.steeringLimit(Math.abs(vehicleSim.state.u),roadConditions(surface,s.wetness).mu),-1,1);
      }
      const a=P.frontAxle, b=P.wheelbase-a;
      const fwdX=Math.sin(s.yaw), fwdZ=-Math.cos(s.yaw), rightX=Math.cos(s.yaw), rightZ=Math.sin(s.yaw);
      const centerG=ground(s.x,s.z);
      const relAt=(fx,ry)=>ground(s.x+fwdX*fx+rightX*ry,s.z+fwdZ*fx+rightZ*ry)-centerG;
      const wheelGroundRel=[relAt(a,-P.trackFront/2),relAt(a,P.trackFront/2),relAt(-b,-P.trackRear/2),relAt(-b,P.trackRear/2)];
      const slope=((wheelGroundRel[0]+wheelGroundRel[1])-(wheelGroundRel[2]+wheelGroundRel[3]))/2/P.wheelbase;
      vehicleSim.step(dt,{throttle:forward, brake:typeof brake==='number'?brake:(brake?1:0),
        steer:steerIn, handbrake:!!input.handbrake, surface, wetness:s.wetness, wheelGroundRel,
        grade:clamp(slope/Math.sqrt(1+slope*slope),-.45,.45)});
      s.yaw+=vehicleSim.state.deltaYaw;
      lateral=vehicleSim.state.v;
      syncVehicle();
    } else {
      const scale=(fast?47:14)/Math.max(1,Math.hypot(forward,right));
      s.speed=forward*scale;
      lateral=right*scale;
    }
    const mid=car?(previousYaw+s.yaw)/2:s.yaw;
    const vx=Math.sin(mid)*s.speed+Math.cos(mid)*lateral;
    const vz=-Math.cos(mid)*s.speed+Math.sin(mid)*lateral;
    const x=clamp(s.x+vx*dt,-limit,limit),z=clamp(s.z+vz*dt,-limit,limit);
    if(car){
      const {pose,contact}=sweep({x:s.x,z:s.z,yaw:previousYaw},{x,z,yaw:s.yaw},halfLength,probe);
      s.distance+=Math.hypot(pose.x-s.x,pose.z-s.z)*Math.sign(s.speed);
      Object.assign(s,pose);
      if(contact){
        s.contact=contact.id;
        if(Math.hypot(contact.nx,contact.nz)<.5){
          const mag=Math.hypot(vx,vz)||1;
          contact.nx=-vx/mag; contact.nz=-vz/mag;
        }
        const out=impact(vx,vz,contact);
        vehicleSim.resolveImpact(out.vx*Math.sin(s.yaw)-out.vz*Math.cos(s.yaw),
          out.vx*Math.cos(s.yaw)+out.vz*Math.sin(s.yaw),.45);
        syncVehicle();
      }
    }else{
      s.distance+=Math.hypot(x-s.x,z-s.z)*Math.sign(s.speed);
      s.x=x;s.z=z;
    }
    const floor=ground(s.x,s.z);
    s.y=drone ? clamp(s.y+up*dt*(fast?24:8),floor+1,260) : floor+.065;
  }
  reset();
  return {state:s, reset, mode, toggleFall, vehicle:vehicleSim,
    setRain(value) {
      const rain=clamp(Number.isFinite(value)?value:0,0,1);
      if (rainTarget===null) s.wetness=rain;
      rainTarget=rain;
    },
    setRoadWetness(value) {
      rainTarget=null;
      s.wetness=clamp(Number.isFinite(value)?value:0,0,1);
    },
    update(seconds,input) {
      accumulator+=clamp(Number.isFinite(seconds)?seconds:0,0,.15);
      while(accumulator+1e-9>=TICK){
        step(TICK,input);
        accumulator=Math.max(0,accumulator-TICK);
      }
    }};
}
