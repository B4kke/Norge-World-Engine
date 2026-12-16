import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { addDriver,cast } from './pedestrians.mjs';
import { cars } from './car.mjs';
import {box, overlap} from './vehicleContact.mjs';
import {segmentSpeed} from './nvdbSpeed.mjs';
import {npcVehicle,npcState,npcStep,npcWheelPose,routeCurvature} from './npcMotion.mjs';
import {junctionReservations,upcomingJunction,turnIntent,approachReady} from './npcJunctions.mjs';
import {buildRoadNetwork,networkTrips} from './roadNetwork.mjs';
import {routeVolume} from './nvdbVolume.mjs';
import {routeBumps} from './nvdbBumps.mjs';
import {segmentSurface} from './nvdbSurface.mjs';
import {conditions,routeLookahead,stoppingTarget,dailyPopulation} from './trafficLaw.mjs';
import {busPlan,roundaboutController,roundaboutExitSignal,canRecycle,vehicleObstacleTarget,pedestrianCorridorTarget,pedestrianSweepSafe} from './npcDriving.mjs';

// Arc length is in metres. Smooth the bearing across sample joins without
// rounding the centreline or moving a path across a junction.
export function route(points){
  const line=[points[0]],lengths=[0];
  for(const p of points.slice(1)){
    const q=line.at(-1),d=Math.hypot(q[0]-p[0],q[1]-p[1]);
    if(d<.005)continue;
    line.push(p);lengths.push(lengths.at(-1)+d);
  }
  const length=lengths.at(-1);
  function segmentAt(m){
    if(m<=0)return 1;
    if(m>=length)return line.length-1;
    let i=1;while(lengths[i]<m)i++;return i;
  }
  function at(m){
    if(m<=0)return line[0];
    if(m>=length)return line.at(-1);
    let i=1;
    while(lengths[i]<m)i++;
    const t=(m-lengths[i-1])/(lengths[i]-lengths[i-1]);
    return line[i].slice(0,3).map((v,k)=>line[i-1][k]*(1-t)+t*v);
  }
  function pose(m,offset=0,span=1.6){
    const [a,b]=at(m-span),[c,d]=at(m+span);
    const [x,z,lane=0]=at(m),yaw=Math.atan2(c-a,b-d);
    return {x:x+(offset+lane)*Math.cos(yaw),z:z+(offset+lane)*Math.sin(yaw),yaw};
  }
  const ringIndices=line.map((p,i)=>p[5]==='ring'?i:-1).filter(i=>i>=0);
  const ring=ringIndices.length>1?{entry:lengths[Math.max(0,ringIndices[0]-1)],exit:lengths[Math.min(line.length-1,ringIndices.at(-1)+1)],arc: ringIndices.map(i=>line[i].slice(0,2))}:null;
  const junctions=line.flatMap((p,i)=>p[8]!=null?[{id:p[8],m:lengths[i],x:p[0],z:p[1]}]:[]);
  return {length,pose,ring,junctions,points:line,advisorySpeed(m){const i=segmentAt(m);return (line[i]?.[9]===true?(line[i]?.[7]??Infinity):Math.min(line[i-1]?.[7]??Infinity,line[i]?.[7]??Infinity))/3.6;},surface(m){const i=segmentAt(m);return line[i]?.[9]===true?segmentSurface(line[i],line[i]):segmentSurface(line[i-1],line[i]);},speedLimit(m){const i=segmentAt(m);return line[i]?.[9]===true?segmentSpeed(line[i],line[i]):segmentSpeed(line[i-1],line[i]);}};
}

export function trafficPaths(paths,origin,limits=new Map(),surfaces=new Map()){
  const local=([e,n])=>[e-origin[0],origin[1]-n];
  const observed=new Map(paths.filter(p=>p.width_source_object_id).map(p=>[String(p.width_source_object_id),p]));
  function chain(ids){
    return ids.flatMap(id=>{
      const path=observed.get(String(id));
      return path.points.map(p=>[...local(p),path.width_m*.23,limits.get(String(id))??null,String(id),null,surfaces.get(String(id))??null]);
    });
  }
  const west=chain([1026858005,1026858004,1026858003]);
  const east=chain([1026858002,1026858001,1026858000]);
  const north=chain(Array.from({length:12},(_,i)=>1026858162-i));
  const circle=paths.find(p=>p.road_type==='Rundkjøring').points.map(p=>[...local(p),0,null,null,'ring']);
  // Travel counterclockwise on the actual single-lane ring. Use the closest
  // entry and exit vertices on the ordered NVDB path, with space for turning.
  function through(entry,exit){
    const nearest=p=>circle.reduce((i,q,j)=>Math.hypot(q[0]-p[0],q[1]-p[1])<
      Math.hypot(circle[i][0]-p[0],circle[i][1]-p[1])?j:i,0);
    const i=nearest(entry.at(-1)),j=nearest(exit[0]);
    const arc=[...circle,...circle].slice(i+3,(j<i?j+circle.length:j)-2);
    return route([...entry.slice(0,-1),...arc,...exit.slice(1)]);
  }
  const driving=[through(west,east),through([...east].reverse(),[...west].reverse()),route(north),route([...north].reverse())];
  const walking=paths.filter(p=>['Fortau','Gangveg','Gang- og sykkelveg'].includes(p.road_type))
    .filter(p=>p.points?.length>=2).map(p=>{const walk=route(p.points.map(local));walk.walkWidth=Math.max(1,Math.min(4,Number(p.width_m)|| (p.road_type==='Gang- og sykkelveg'?2.5:1.6)));return walk;}).filter(p=>p.length>=2);
  return {driving,walking};
}

// Small paved landing under the two already modelled shelters. The shelter
// model provides the footprint; margin and concrete finish are estimates.
function shelterLanding(scene,station,ground){
  station.updateMatrixWorld(true);
  const bounds=new T.Box3().setFromObject(station);
  if(bounds.isEmpty())return;
  const x0=bounds.min.x-.5,x1=bounds.max.x+.5,z0=bounds.min.z-.5,z1=bounds.max.z+.5;
  const positions=[],indices=[],steps=8;
  for(let j=0;j<=steps;j++)for(let i=0;i<=steps;i++){
    const x=x0+(x1-x0)*i/steps,z=z0+(z1-z0)*j/steps;
    positions.push(x,ground(x,z)+.085,z);
    if(i<steps&&j<steps){const k=j*(steps+1)+i;indices.push(k,k+steps+1,k+1,k+1,k+steps+1,k+steps+2);}
  }
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(positions,3));geo.setIndex(indices);geo.computeVertexNormals();
  const pad=new T.Mesh(geo,new T.MeshStandardMaterial({color:0x777775,roughness:.94}));
  pad.receiveShadow=true;pad.name='NWE_Shelter_Paved_Landing_Estimate';scene.add(pad);
}

export async function traffic(scene,paths,origin,ground,fleet,personModels,limits=new Map(),volumes=new Map(),widthFeatures=[],nvdbFeatures=[],surfaces=new Map()){
  const {driving}=trafficPaths(paths,origin,limits,surfaces);
  const loader=new GLTFLoader();
  const shelter=(await loader.loadAsync('/assets/landmarks/BusShelter.glb')).scene;
  // OSM shelter=yes stops. A stop node identifies the boarding area on the
  // cycle path, not the centre of the canopy. Street View (aug. 2026, see
  // docs/bussholdeplass-sykehjemmet.md) puts the pad behind the cycle path:
  // shelter centre ~3.4 m beyond the node, away from the road. Align the
  // bench with the nearest lane; lightbox end is downstream on both sides.
  for(const [lane,e,n] of [[1,611895.801,6677825.909],[0,611910.823,6677816.896]]){
    const path=driving[lane];
    let best;
    for(let m=0;m<path.length;m+=.5){
      const q=path.pose(m),distance=Math.hypot(q.x+origin[0]-e,origin[1]-q.z-n);
      if(!best||distance<best.distance)best={distance,m};
    }
    const {x,z,yaw}=path.pose(best.m,Math.max(7,best.distance+3.4));
    const station=shelter.clone();
    station.position.set(x,ground(x,z),z);
    station.rotation.y=-yaw-Math.PI/2;
    station.traverse(o=>{if(o.isMesh){
      const m=o.material;
      o.castShadow=!(m&&m.transparent);
      o.receiveShadow=true;
    }});
    scene.add(station);
    shelterLanding(scene,station,ground);
    station.position.y+=.085;
    path.stop=best.m;
  }
  const graph=buildRoadNetwork(paths,origin,limits,surfaces,nvdbFeatures);
  const trips=networkTrips(graph,26);
  for(const trip of trips){
    const p=route(trip.points);p.networkTrip=trip;driving.push(p);
  }
  const actors=[];
  driving.forEach((path,lane)=>{
    const measured=routeVolume(path.points,volumes);
    path.volume=measured;
    path.bumps=routeBumps(path.points,widthFeatures,nvdbFeatures,origin);
    const count=path.networkTrip?1:dailyPopulation(measured?.aadt,path.length,lane<2?8:10.7,lane<2?5:9,lane<2);
    for(let i=0;i<count;i++){
      const coach=lane<2&&i===Math.min(count-1,lane?3:1);
      const id=coach?(lane?'electric-bus':'city-bus'):cars[actors.length%cars.length];
      const startM=(i+(lane%2?.73:.28))*path.length/count;
      const start=path.pose(startM);
      const startBox=box(start.x,start.z,start.yaw,coach?6.05:2.35,coach?1.27:.98);
      if(path.networkTrip&&actors.some(a=>{
        const p=a.path.pose(a.m);
        return overlap(startBox,box(p.x,p.z,p.yaw,a.coach?6.05:2.35,a.coach?1.27:.98));
      }))continue;
      const {car:model,pose:animate,signalSides}=fleet.create(id,actors.length+1);
      if(personModels)addDriver(model,personModels[cast[actors.length%cast.length]],actors.length);
      scene.add(model);
      actors.push({id:'traffic:'+actors.length,path,coach,model,animate,m:startM,speed:0,networkTrip:path.networkTrip??null,initialPath:path,initialTrip:path.networkTrip??null,dynamics:npcVehicle(id,actors.length),motion:npcState(),
        busState:{phase:'approach'},signal:null,signalSides,odometer:0,sound:{id:actors.length,coach}});
    }
  });
  const nearbySound=[], bodies=[];
  let pedestrians=[],wet=0,visibility=1,viewer=null,demand=1;
  const junction=roundaboutController(),networkJunctions=junctionReservations();
  let junctionWaiting=0;
  let waiting=0,occupied=0,recycled=0,clock=0,pedestrianStops=0;
  function playerOnRing(playerBox){
    if(!playerBox)return false;
    return driving.some(p=>p.ring?.arc.some(([x,z],i,arc)=>{
      if(i===0)return false;
      const [a,b]=arc[i-1],dx=x-a,dz=z-b,len=dx*dx+dz*dz;
      const t=len?Math.max(0,Math.min(1,((playerBox.x-a)*dx+(playerBox.z-b)*dz)/len)):0;
      return Math.hypot(playerBox.x-a-t*dx,playerBox.z-b-t*dz)<playerBox.halfLength+2;
    }));
  }

  function poseOf(a,m=a.m){
    return a.path.pose(m,0,a.coach?3:1.6);
  }
  function bodyOf(a,{x,z,yaw}=poseOf(a)){
    const b=box(x,z,yaw,a.coach?6.05:2.35,a.coach?1.27:.98);
    return {...b,id:a.id,vx:b.fx*a.speed,vz:b.fz*a.speed,busDwell:a.coach&&a.busState.phase==='dwell',coach:a.coach};
  }
  function updateBodies(){
    for(let i=0;i<actors.length;i++)bodies[i]=bodyOf(actors[i]);
  }
  updateBodies();
  return {
    contacts:()=>bodies,
    snapshot:()=>actors.map((a,i)=>({id:a.id,role:a.coach?'bus':'driver',vehicle:a.model.name,activity:a.busState.phase==='dwell'?'bus-dwell':a.speed<.05?'stopped':a.braking?'braking':'drive',x:bodies[i].x,z:bodies[i].z,yaw:Math.atan2(bodies[i].fx,-bodies[i].fz),speed:a.speed,signal:a.signal,odometer:a.odometer})),
    setEnvironment(data){pedestrians=data.pedestrians??[];wet=data.wet;visibility=data.visibility;demand=Number.isFinite(data.demand)?Math.max(.22,Math.min(1,data.demand)):1;},
    stats:()=>({demand,delayedDepartures:actors.filter(a=>(a.retryAt??0)>clock).length,junctionWaiting,networkNodes:graph.nodes.length,networkEdges:graph.edges.length,networkActors:actors.filter(a=>a.networkTrip).length,actors:actors.length,volumeRoutes:driving.filter(p=>p.volume).length,bumpRouteMatches:driving.reduce((n,p)=>n+p.bumps.length,0),waiting,occupied,recycled,pedestrianStops,busDwell:actors.filter(a=>a.busState.phase==='dwell').length,signalling:actors.filter(a=>a.signal).length,signalCapable:actors.filter(a=>a.signalSides?.length===2).length,terminal:actors.filter(a=>a.m>=a.path.length-.001).length}),
    advance(dt,player,playerBox){
      clock+=dt;
      // Finalize route coordinates before computing admission and headway.
      // Otherwise a continuation can change arc metres after reservations.
      let extendedAny=false;
      for(const a of actors){
        if(a.networkTrip&&a.path.length-a.m<45&&!a.noSuccessor){
          const next=a.networkTrip.continuation(a.odometer|0);
          if(next){
            const old=a.path.points;let trim=0,index=0;
            while(index+1<old.length){
              const d=Math.hypot(old[index+1][0]-old[index][0],old[index+1][1]-old[index][1]);
              if(trim+d>a.m-12)break;
              trim+=d;index++;
            }
            const extended=route([...old.slice(index),...next.points.slice(1)]);
            extended.bumps=routeBumps(extended.points,widthFeatures,nvdbFeatures,origin);
            extended.volume=routeVolume(extended.points,volumes);
            a.path=extended;a.m-=trim;a.networkTrip={...a.networkTrip,...next};a.previewAge=1;
            extendedAny=true;
          }else a.noSuccessor=true;
        }
      }
      if(extendedAny)updateBodies();
      const reservation=junction.decide(actors.flatMap((a,i)=>{
        if(!a.path.ring)return [];
        const b=bodies[i],ring=a.path.ring;
        return [{id:a.id,m:a.m,ring,halfLength:b.halfLength,
          ready:approachReady(a,b,ring.entry-b.halfLength-1,actors,bodies)}];
      }),playerOnRing(playerBox));
      const allowed=reservation.allowed;waiting=reservation.waiting;occupied=reservation.occupied;
      const requests=[],blocked=new Set(),requestById=new Map();
      for(let i=0;i<actors.length;i++){
        const a=actors[i],b=bodies[i],j=upcomingJunction(a.path,a.m,b.halfLength);
        if(!j)continue;
        const request={zone:j.id,id:a.id,inside:Math.abs(j.m-a.m)<=7+b.halfLength,j,
          ready:approachReady(a,b,j.m-8-b.halfLength,actors,bodies)};
        requests.push(request);requestById.set(a.id,request);
      }
      for(const req of requests){
        const {j,zone}=req;
        if(playerBox&&Math.hypot(playerBox.x-j.x,playerBox.z-j.z)<9+playerBox.halfLength)blocked.add(zone);
        for(const b of bodies){
          if(requestById.get(b.id)?.zone===zone)continue;
          const dx=j.x-b.x,dz=j.z-b.z,along=dx*b.fx+dz*b.fz;
          const lateral=Math.abs(dx*b.fz-dz*b.fx);
          if(Math.hypot(dx,dz)<7+b.halfLength||
            (along>0&&along<12+b.halfLength&&lateral<4&&Math.hypot(b.vx,b.vz)>1))blocked.add(zone);
        }
      }
      const admitted=networkJunctions.decide(requests,blocked);
      junctionWaiting=requests.filter(q=>!admitted.has(q.id)).length;
      const proposedBodies=[];
      const contacts=player.mode==='walk'?[...pedestrians,{x:player.x,z:player.z,vx:player.walkVX??0,vz:player.walkVZ??0,radius:.45}]:pedestrians;
      // Snapshot neighbours; accepted proposals also prevent simultaneous overlaps.
      for(let i=0;i<actors.length;i++){
        const a=actors[i],b=bodies[i],{coach}=a;
        const path=a.path;
        const {x,z,fx:sn,fz}=b,cs=-fz;
        const policy=conditions({wet,visibility,surface:path.surface(a.m)});
        const ring=path.ring,inside=ring&&a.m+b.halfLength>=ring.entry&&a.m-b.halfLength<=ring.exit;
        let cap=path.length;
        let target=(inside?5:coach?9:10.7)*a.dynamics.cruiseScale;
        const nextJunction=upcomingJunction(path,a.m,b.halfLength);
        if(nextJunction){
          const stop=nextJunction.m-8-b.halfLength;
          if(a.m<=stop&&(requestById.get(a.id)?.zone!==nextJunction.id||!admitted.has(a.id))){
            cap=Math.min(cap,stop);target=Math.min(target,stoppingTarget(stop-a.m,0,policy.decel));
          }
          if(Math.abs(nextJunction.m-a.m)<14)target=Math.min(target,5);
        }
        if(a.networkTrip){
          if(path.speedLimit(a.m)==null)target=Math.min(target,7);
          target=Math.min(target,path.advisorySpeed(a.m));
          const advisory=path.advisorySpeed(Math.min(path.length,a.m+15));
          if(Number.isFinite(advisory))target=Math.min(target,stoppingTarget(Math.min(15,path.length-a.m),advisory,policy.decel));
        }
        if(path.surface(a.m)==='gravel')target=Math.min(target,7.5);
        if(ring&&!inside&&a.m<ring.entry&&a.id!==allowed&&ring.entry-a.m<45){
          const stop=Math.max(a.m,ring.entry-b.halfLength-1);
          cap=Math.min(cap,stop);target=Math.min(target,stoppingTarget(stop-a.m,0,policy.decel));
        }
        target=Math.min(target,stoppingTarget(path.length-a.m,0,policy.decel));
        // Recompute expensive route preview at 5 Hz per actor; the immediate
        // speed rule and dynamic obstacles are checked on every physics step.
        a.previewAge=(a.previewAge??1)+dt;
        if(a.previewAge>=.2){a.previewTarget=routeLookahead(path,a.m,a.speed,policy);a.previewAge=0;}
        target=Math.min(target,a.previewTarget??Infinity);
        for(const bump of path.bumps){
          const remaining=bump.m-a.m;
          if(remaining>=-3&&remaining<45)target=Math.min(target,stoppingTarget(Math.max(0,remaining-b.halfLength-1),bump.advisoryMps,policy.decel));
        }
        // Registered limits cap the simulated target; they do not command
        // acceleration or replace curvature, bus stops and collision logic.
        const kmh=path.speedLimit(a.m);
        if(kmh!=null)target=Math.min(target,kmh/3.6);
        const lookahead=Math.min(path.length,a.m+Math.max(6,a.speed*2));
        const upcoming=path.speedLimit(lookahead);
        if(upcoming!=null)target=Math.min(target,Math.sqrt((upcoming/3.6)**2+2*3*(lookahead-a.m)));
        if(coach&&path.stop!=null){
          const plan=busPlan(a.busState,a.m,a.speed,path.stop,dt,policy,stoppingTarget);
          target=Math.min(target,plan.target);cap=Math.min(cap,plan.cap);
        }
        const brakeFor=(other,d)=>{
          const dx=other.x-x,dz=other.z-z;
          const lead=dx*sn-dz*cs;
          if(lead>0&&lead<policy.sight&&Math.abs(dx*cs+dz*sn)<1.74){
            const leadSpeed=(other.vx??0)*sn-(other.vz??0)*cs;
            target=Math.min(target,vehicleObstacleTarget(lead-d,leadSpeed,policy,a.speed));
          }
        };
        for(let j=0;j<bodies.length;j++){
          if(j===i)continue;
          const other=bodies[j],leader=actors[j];
          if(leader.path===path&&leader.m>a.m){
            const gap=leader.m-a.m-b.halfLength-other.halfLength;
            target=Math.min(target,vehicleObstacleTarget(gap,leader.speed,policy,a.speed));
          }else brakeFor(other,b.halfLength+other.halfLength);
        }
        if(playerBox)brakeFor({...playerBox,vx:Math.sin(player.yaw)*player.speed,vz:-Math.cos(player.yaw)*player.speed},b.halfLength+playerBox.halfLength);
        for(const p of pedestrians)target=Math.min(target,pedestrianCorridorTarget(b,p,policy,stoppingTarget,a.speed));
        if(player.mode==='walk')target=Math.min(target,pedestrianCorridorTarget(b,{...player,vx:player.walkVX,vz:player.walkVZ},policy,stoppingTarget,a.speed));
        const span=a.dynamics.wheelbase/2;
        const grade=(ground(x+sn*span,z-cs*span)-ground(x-sn*span,z+cs*span))/(2*span);
        const curvature=routeCurvature(path,a.m,coach?5:3);
        let {m,speed}=npcStep(a.motion,a.dynamics,{m:a.m,speed:a.speed,target,dt,cap,grade,curvature,wet,surface:path.surface(a.m)});
        if(playerBox&&Math.hypot(x-player.x,z-player.z)<15){
          const current=overlap(b,playerBox);
          const proposed=overlap(bodyOf(a,poseOf(a,m)),playerBox);
          if(proposed&&(!current||proposed.depth>=current.depth-1e-6)){m=a.m;speed=0;}
        }
        const proposal=bodyOf(a,poseOf(a,m));
        for(const other of [...bodies,...proposedBodies]){
          if(other.id===b.id)continue;
          const next=overlap(proposal,other),current=overlap(b,other);
          if(next&&(!current||next.depth>=current.depth-1e-6)){m=a.m;speed=0;break;}
        }
        // Recheck the actual route movement against pedestrian footprints,
        // independently of the earlier braking target.
        if(!pedestrianSweepSafe(t=>bodyOf(a,poseOf(a,a.m+(m-a.m)*t)),m-a.m,contacts,dt)){
          m=a.m;speed=0;pedestrianStops++;
        }
        if(m===a.m&&speed===0)a.motion.accel=0;
        a.braking=a.motion.accel<-.2||speed<a.speed-.05||target<speed-.1||a.busState.phase==='dwell';
        a.odometer+=Math.max(0,m-a.m);
        // Fixed demo routes have no verified successor. Do not visibly teleport
        // or spawn into an occupied lane. Hold at the terminal if observed.
        if((!a.networkTrip||a.noSuccessor)&&m>=path.length-.001&&a.m>=path.length-.001){
          const start=a.initialPath.pose(0),end=poseOf(a,path.length),spawn=bodyOf(a,start);
          const clear=![...bodies,...proposedBodies,...(playerBox?[playerBox]:[])].some(other=>other.id!==b.id&&overlap(spawn,other))
            &&!pedestrians.some(p=>Math.hypot(p.x-start.x,p.z-start.z)<8);
          if(a.terminalSince==null)a.terminalSince=clock;
          // Do not despawn a visible vehicle. Apply synthetic off-peak demand
          // only to the next safe offscreen departure; buses keep their service.
          const delay=a.coach?0:(1/demand-1)*(8+(i%7)*2);
          a.retryAt=a.terminalSince+delay;
          if(clock>=a.retryAt&&canRecycle(start,end,viewer,clear)&&Math.hypot(start.x-player.x,start.z-player.z)>15){
            m=0;speed=0;a.path=a.initialPath;a.networkTrip=a.initialTrip;a.noSuccessor=false;a.motion=npcState();a.busState={phase:'approach'};a.previewAge=1;a.terminalSince=null;a.retryAt=0;recycled++;
          }
        }
        a.speed=speed;a.m=m;
        a.signal=roundaboutExitSignal(a.path,m,speed)??turnIntent(a.path,m,speed);
        proposedBodies.push(bodyOf(a,poseOf(a,m)));
      }
      updateBodies();
    },
    render(camera,player){
      nearbySound.length=0;viewer={x:camera.x,z:camera.z};
      for(let i=0;i<actors.length;i++){
        const a=actors[i],{path,model,coach}=a;
        const {x,z,fx:sn,fz}=bodies[i],cs=-fz;
        const yaw=Math.atan2(sn,cs),span=coach?3.4:1.35;
        const front=ground(x+sn*span,z-cs*span),back=ground(x-sn*span,z+cs*span);
        model.position.set(x,(front+back)/2+.064,z);
        const track=a.dynamics.track/2;
        const left=ground(x-cs*track,z-sn*track),right=ground(x+cs*track,z+sn*track);
        model.rotation.set(Math.atan2(front-back,2*span)+a.motion.pitch,-yaw,Math.atan2(right-left,2*track)+a.motion.roll,'YXZ');
        const distance=model.position.distanceTo(camera);
        model.visible=distance<490;
        if(model.visible){
          a.animate(distance,a.odometer,a.motion.steer,a.braking,npcWheelPose(a.motion,a.dynamics),a.signal,clock);
        }
        if(Math.hypot(x-player.x,z-player.z)<114){
          Object.assign(a.sound,{x,y:model.position.y,z,yaw,speed:a.speed});
          nearbySound.push(a.sound);
        }
      }
      return nearbySound;
    },
  };
}
