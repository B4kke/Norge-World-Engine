import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { addDriver,cast } from './pedestrians.mjs';
import { cars } from './car.mjs';
import {box, overlap} from './vehicleContact.mjs';
import {npcVehicle,npcState,npcWheelPose} from './npcMotion.mjs';
import {buildRoadNetwork,networkTrips} from './roadNetwork.mjs';
import {routeVolume} from './nvdbVolume.mjs';
import {routeBumps} from './nvdbBumps.mjs';
import {dailyPopulation} from './trafficLaw.mjs';

// Arc length is in metres. Smooth the bearing across sample joins without
// rounding the centreline or moving a path across a junction.
import {route} from './trafficRoute.mjs';
import {createTrafficSimulation} from './trafficSimulation.mjs';
export {route};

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
      actors.push({id:'traffic:'+actors.length,vehicleId:model.name,path,coach,model,animate,m:startM,speed:0,networkTrip:path.networkTrip??null,initialPath:path,initialTrip:path.networkTrip??null,dynamics:npcVehicle(id,actors.length),motion:npcState(),
        busState:{phase:'approach'},signal:null,signalSides,odometer:0,sound:{id:actors.length,coach}});
    }
  });
  const nearbySound=[];
  const simulation=createTrafficSimulation({actors,driving,graph,ground,origin,volumes,widthFeatures,nvdbFeatures});
  return {
    ...simulation,
    render(camera,player){
      nearbySound.length=0;simulation.setViewer({x:camera.x,z:camera.z});
      const bodies=simulation.contacts(),clock=simulation.time();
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
