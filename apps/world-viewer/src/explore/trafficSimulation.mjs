// Shared renderer-neutral traffic loop. Caller supplies route actors, terrain
// sampling and environmental contacts. No Three.js or model loading here.
import {box, overlap} from './vehicleContact.mjs';
import {npcState,npcStep,routeCurvature} from './npcMotion.mjs';
import {junctionReservations,upcomingJunction,turnIntent,approachReady,exitSpaceClear} from './npcJunctions.mjs';
import {routeVolume} from './nvdbVolume.mjs';
import {routeBumps} from './nvdbBumps.mjs';
import {conditions,routeLookahead,stoppingTarget} from './trafficLaw.mjs';
import {busPlan,roundaboutController,roundaboutExitSignal,canRecycle,vehicleObstacleTarget,pedestrianCorridorTarget,pedestrianSweepSafe} from './npcDriving.mjs';
import {route} from './trafficRoute.mjs';
export function createTrafficSimulation({actors,driving,graph={nodes:[],edges:[]},ground=()=>0,origin=[0,0],volumes=new Map(),widthFeatures=[],nvdbFeatures=[]}){
  const bodies=[];
  let pedestrians=[],wet=0,visibility=1,viewer=null,demand=1;
  const junction=roundaboutController(),networkJunctions=junctionReservations();
  let junctionWaiting=0,exitBlocked=0,exitBlockedTicks=0;
  let waiting=0,occupied=0,recycled=0,clock=0,pedestrianStops=0,routeExtensions=0;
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
    time:()=>clock,
    setViewer(position){viewer=position;},
    snapshot:()=>actors.map((a,i)=>({id:a.id,role:a.coach?'bus':'driver',vehicle:a.vehicleId??a.model?.name??'unknown',activity:a.busState.phase==='dwell'?'bus-dwell':a.speed<.05?'stopped':a.braking?'braking':'drive',x:bodies[i].x,z:bodies[i].z,yaw:Math.atan2(bodies[i].fx,-bodies[i].fz),speed:a.speed,signal:a.signal,odometer:a.odometer,waitSeconds:a.waitSeconds??0,maxWaitSeconds:a.maxWaitSeconds??0})),
    setEnvironment(data){pedestrians=data.pedestrians??[];wet=data.wet;visibility=data.visibility;demand=Number.isFinite(data.demand)?Math.max(.22,Math.min(1,data.demand)):1;},
    stats:()=>({demand,delayedDepartures:actors.filter(a=>(a.retryAt??0)>clock).length,junctionWaiting,networkNodes:graph.nodes.length,networkEdges:graph.edges.length,networkActors:actors.filter(a=>a.networkTrip).length,continuingActors:actors.filter(a=>a.networkTrip?.continuing).length,routeExtensions,exitBlocked,exitBlockedTicks,networkTerminals:actors.filter(a=>a.networkTrip&&a.m>=a.path.length-.001).length,fixedTerminals:actors.filter(a=>!a.networkTrip&&a.m>=a.path.length-.001).length,actors:actors.length,volumeRoutes:driving.filter(p=>p.volume).length,bumpRouteMatches:driving.reduce((n,p)=>n+(p.bumps??[]).length,0),waiting,occupied,recycled,pedestrianStops,waitingVehicles:actors.filter(a=>(a.waitSeconds??0)>=2).length,maxVehicleWait:Math.max(0,...actors.map(a=>a.maxWaitSeconds??0)),busDwell:actors.filter(a=>a.busState.phase==='dwell').length,signalling:actors.filter(a=>a.signal).length,signalCapable:actors.filter(a=>a.signalSides?.length===2).length,terminal:actors.filter(a=>a.m>=a.path.length-.001).length}),
    advance(dt,player={mode:'observer',x:0,z:0},playerBox=null){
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
            extendedAny=true;routeExtensions++;
          }else a.noSuccessor=true;
        }
      }
      if(extendedAny)updateBodies();
      exitBlocked=0;
      function readyToEnter(a,b,stop,exit){
        if(!approachReady(a,b,stop,actors,bodies))return false;
        const clear=exitSpaceClear(a,b,exit,bodies,playerBox);
        if(!clear)exitBlocked++;
        return clear;
      }
      const reservation=junction.decide(actors.flatMap((a,i)=>{
        if(!a.path.ring)return [];
        const b=bodies[i],ring=a.path.ring;
        return [{id:a.id,m:a.m,ring,halfLength:b.halfLength,
          ready:a.m+b.halfLength<ring.entry&&readyToEnter(a,b,ring.entry-b.halfLength-1,ring.exit)}];
      }),playerOnRing(playerBox));
      const allowed=reservation.allowed;waiting=reservation.waiting;occupied=reservation.occupied;
      const requests=[],blocked=new Set(),requestById=new Map();
      for(let i=0;i<actors.length;i++){
        const a=actors[i],b=bodies[i],j=upcomingJunction(a.path,a.m,b.halfLength);
        if(!j)continue;
        const request={zone:j.id,id:a.id,inside:Math.abs(j.m-a.m)<=7+b.halfLength,j,
          ready:a.m<j.m-7-b.halfLength&&readyToEnter(a,b,j.m-8-b.halfLength,j.m+7)};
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
      exitBlockedTicks+=exitBlocked;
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
          if(!requestById.get(a.id)?.inside&&(requestById.get(a.id)?.zone!==nextJunction.id||!admitted.has(a.id))){
            const stopAt=Math.max(a.m,stop);
            cap=Math.min(cap,stopAt);target=Math.min(target,stoppingTarget(stopAt-a.m,0,policy.decel));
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
        for(const bump of path.bumps??[]){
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
        a.waitSeconds=speed<.05&&m<a.path.length-.001&&a.busState.phase!=='dwell'?(a.waitSeconds??0)+dt:0;
        a.maxWaitSeconds=Math.max(a.maxWaitSeconds??0,a.waitSeconds);
        a.speed=speed;a.m=m;
        a.signal=roundaboutExitSignal(a.path,m,speed)??turnIntent(a.path,m,speed);
        proposedBodies.push(bodyOf(a,poseOf(a,m)));
      }
      updateBodies();
    },

  };
}
