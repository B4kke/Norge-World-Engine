import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { cameraAt } from './src/explore/landmarks.mjs';
import { lampLocations } from './src/explore/lightingFixtures.mjs';
import { colliders,createTravel,roadSegments } from './src/explore/travel.mjs';
import { LOCAL_TREES } from './src/explore/localTrees.mjs';
import { rainFraction } from './src/explore/rain.mjs';

const bytes=path=>readFileSync(new URL(path,import.meta.url));
const json=path=>JSON.parse(bytes(path));
const world='../../engine/world/nannestad/';
const snapshot='./public/nannestad-preview-1/';
const manifest=json(snapshot+'manifest.json');
const district=json(world+'district.json'),landmarks=json(world+'landmarks.json');
const {wings}=json(world+'wings.json');
const terrain=json(world+'understory.json');
const origin=[manifest.tile.center_e,manifest.tile.center_n];
assert.deepEqual(terrain.sources,district.sources);
for(const key of ['buildings','terrain','roads'])assert.equal(district.sources[key],manifest[key].artifact_sha256);
const buildings=json(snapshot+manifest.buildings.compiled_path).features;
const all=[...buildings,...district.roof_candidates];
for(const id of Object.keys(landmarks.profiles))assert.ok(all.some(f=>f.source_id===id));
const blocked=colliders(all,origin);
const ground=()=>3;
for(const place of Object.values(landmarks.places)){
  const {x,z}=cameraAt(place,ground);
  assert.ok(!blocked(x,z,1),place[0]+' camera inside a building');
}
const area=poly=>Math.abs(poly.slice(1).reduce((sum,[x,y],i)=>{
  const [a,b]=poly[i];
  return sum+(a-origin[0])*(y-origin[1])-(b-origin[1])*(x-origin[0]);
},0)/2);
for(const [source,parts] of Object.entries(wings)){
  const original=area(buildings.find(f=>f.source_id===source).polygon);
  assert.ok(Math.abs(parts.reduce((a,p)=>a+area(p.polygon),0)-original)<original*.001);
  assert.ok(parts.every(p=>p.height_m>0&&p.levels>=1));
}
const roads=json(snapshot+manifest.roads.compiled_path).paths;
const street=json(snapshot+manifest.realism_layers.street_detail.path);
const lamps=lampLocations(street,roads,origin);
assert.ok(lamps.adjusted>0);
const light=street.features.find(f=>f.source_type_id===87&&f.properties['Geometri, punkt']);
assert.ok(lamps.positions.some(([x,z])=>x===light.point[0]-origin[0]&&z===origin[1]-light.point[1]));
const segments=roadSegments(roads,origin);
const travel=createTravel({ground,blocked,segments,start:cameraAt(landmarks.places.sentrum,ground)});
const s=travel.state,input={forward:1,right:0,up:1};
travel.update(.1,input);
assert.ok(s.y>22);
travel.mode('car');
for(let i=0;i<30;i++)travel.update(.1,input);
assert.ok(s.distance>10&&!blocked(s.x,s.z,.97));
travel.mode('walk');
assert.equal(s.y,4.68);
assert.deepEqual([0,65,101,-4,'x'].map(rainFraction),[0,.65,1,0,0]);
for(const [name,meta] of Object.entries(LOCAL_TREES)){
  const data=bytes('./public/assets/real-trees/'+name+'.glb');
  assert.equal(data.length,meta.bytes);
  assert.equal(createHash('sha256').update(data).digest('hex'),meta.sha256);
}
console.log('EXPLORE_DISTRICT_PASS',lamps.positions.length,'lamps,',lamps.adjusted,'inferred setbacks');

// Transform GLB vertices back to EPSG:25832. A mirrored export can look
// plausible in an isolated Blender preview yet cover the wrong street.
for(const [source,parts] of Object.entries(wings)){
  const {model}=landmarks.profiles[source];
  const file=bytes('./public/assets/landmarks/'+model.file);
  assert.equal(createHash('sha256').update(file).digest('hex'),model.sha256);
  const end=20+file.readUInt32LE(12), gltf=JSON.parse(file.toString('utf8',20,end));
  const [ex,ny]=model.x_axis_en,scale=Math.hypot(ex,ny);
  const cos=ex/scale,sin=ny/scale;
  for(const [index,wing] of parts.entries()){
    const node=gltf.nodes.find(o=>o.name?.startsWith('Fløy '+String(index+1).padStart(2,'0')+' '));
    assert.ok(node&&!node.rotation&&!node.translation&&!node.scale);
    const roof=[];
    for(const primitive of gltf.meshes[node.mesh].primitives){
      const a=gltf.accessors[primitive.attributes.POSITION];
      const view=gltf.bufferViews[a.bufferView];
      assert.equal(a.componentType,5126);
      for(let j=0;j<a.count;j++){
        const offset=end+8+(view.byteOffset??0)+(a.byteOffset??0)+j*(view.byteStride??12);
        const x=file.readFloatLE(offset),y=file.readFloatLE(offset+4),z=file.readFloatLE(offset+8);
        if(Math.abs(y-wing.height_m)<.001)
          roof.push([model.anchor[0]+x*cos+z*sin,model.anchor[1]+x*sin-z*cos]);
      }
    }
    for(const [e,n] of wing.polygon)assert.ok(roof.some(([a,b])=>Math.hypot(a-e,b-n)<.005),node.name);
  }
}
console.log('EXPLORE_BLENDER_REGISTRATION_PASS');

const ring=json(world+'ring.json');
const digest=path=>createHash('sha256').update(bytes(path)).digest('hex');
for(const [ext,sha] of Object.entries(json(world+'ring.sha256.json'))){
  assert.equal(digest(world+'ring.'+ext),sha);
}
assert.deepEqual(ring.bounds,[610000,6676000,613000,6679000]);
assert.equal(ring.core,manifest.tile.id);
assert.equal(bytes(world+'ring.bin').length,751*751*2);
assert.equal(ring.details.tile_id,ring.tile_id);
assert.equal(ring.street.length%6,0);
const extended=colliders([...all,...ring.buildings],origin);
for(const [title,x,z] of Object.values(landmarks.places))assert.ok(!extended(x,z,.32),title);
for(const [id,v] of Object.entries(json(world+'studies.json'))){
  assert.ok(all.some(f=>f.source_id===id));
  assert.equal(digest('./public/assets/landmarks/'+v.file),v.sha256);
}
const field=json(world+'road-field.json');
assert.equal(digest(world+'road-field.png'),field.sha256);
assert.deepEqual(field.sources,district.sources);
assert.deepEqual(field.bounds,ring.bounds.map((v,i)=>v+(i<2?1000:-1000)));
const materialDir='./public/assets/materials/polyhaven/';
for(const pair of Object.values(json(materialDir+'verge.json'))){
  for(const file of Object.values(pair))assert.equal(digest(materialDir+file.path),file.sha256);
}
const {trafficPaths}=await import('./src/explore/traffic.mjs');
const overlays=json(snapshot+manifest.realism_layers.road_realism.path).width_features.map(f=>({
  ...f,source_sequence_ids:f.locations.map(l=>l.sequence_id),width_source_object_id:f.source_object_id,road_type:'source-width-overlay',
}));
const routes=trafficPaths([...roads,...overlays,...ring.paths],origin);
assert.equal(routes.driving.length,4);
assert.ok(routes.walking.length>16);
for(const route of routes.driving){
  let last=route.pose(0);
  for(let m=1;m<route.length;m++){
    const p=route.pose(m);
    assert.ok(Number.isFinite(p.yaw)&&Math.hypot(p.x-last.x,p.z-last.z)<3);
    assert.ok(!extended(p.x,p.z,.9),'traffic intersects building at '+p.x+', '+p.z);
    last=p;
  }
}
for(const [dx,dz] of [[1,0],[-1,0],[0,1],[0,-1]]){
  const outside=createTravel({ground,blocked:extended,segments:roadSegments(ring.paths,origin),limit:1498,
    start:{x:dx*490,y:65,z:dz*490,pitch:0,yaw:Math.atan2(dx,-dz)}});
  for(let i=0;i<160;i++)outside.update(.15,{...input,up:0,fast:true});
  const {x,z}=outside.state;
  assert.ok(Math.abs(x*dx+z*dz-1498)<.01);
  outside.mode('car');
  assert.ok(Math.max(Math.abs(outside.state.x),Math.abs(outside.state.z))>500);
}
console.log('NANNESTAD_3KM_PASS',ring.buildings.length,'outer buildings,',routes.walking.length,'pedestrian paths');
const {roadEdges,refugeEnds,curbLayout}=await import('./src/explore/streetAlignment.mjs');
const aligned=roadEdges([...roads,...overlays])(street.features,district.tile.bounds);
for(const f of aligned.filter(f=>f.placement))for(const [e,n] of f.points)assert.ok(Math.max(Math.abs(e-origin[0]),Math.abs(n-origin[1]))<=500);
assert.ok(aligned.some(f=>f.placement==='estimated-zebra'));
for(const f of street.features.filter(f=>[9,99].includes(f.source_type_id))){
  const rendered=aligned.find(r=>r.source_object_id===f.source_object_id&&r.part_index===f.part_index);
  if(f.properties['Geometri, linje'])assert.deepEqual(f.points,rendered.points);
  if(rendered.placement==='estimated-width-offset'&&f.source_type_id===99){
    const [x,y]=f.points[0],[a,b]=rendered.points[0];
    assert.ok(Math.hypot(a-x,b-y)>1.8);
  }
}
const runtimeLamps=lampLocations(street,[...roads,...overlays,...ring.paths],origin);
for(const path of routes.driving.slice(0,2)){
  for(let metre=0;metre<path.length;metre+=.5){
    const point=path.pose(metre,0,3);
    assert.ok(runtimeLamps.positions.every(([x,z])=>Math.hypot(point.x-x,point.z-z)>1.35),'pole in bus lane');
  }
}

// Keep estimated parking, roof surveys and static irradiance bound to the
// same central dataset. A moved road or building requires a new bake.
const sky=json(world+'daylight.json'),irradiance=bytes(world+'daylight.bin');
const rows=json('./src/explore/parking.json');
const fits=json('./src/explore/roofFits.json');
assert.equal(sky.district_sha256,digest(world+'district.json'));
assert.equal(rows.district_sha256,sky.district_sha256);
assert.equal(fits.source_dom,district.sources.dom);
assert.equal(fits.source_buildings,district.sources.buildings);
assert.equal(sky.tile,district.tile.id);
assert.equal(sky.sha256,digest(world+'daylight.bin'));
assert.equal(irradiance.length,4*sky.size**2);
assert.ok(irradiance.some((v,i)=>i%4===3&&v<140));
assert.ok(irradiance.some((v,i)=>i%4===3&&v>248));
assert.ok(irradiance.some((v,i)=>i%4!==3&&v>24));
for(const f of Object.values(landmarks.profiles)){
  if(f.model)assert.equal(digest('./public/assets/landmarks/'+f.model.file),f.model.sha256);
}
const {parking}=await import('./src/explore/parked.mjs');
const {cars}=await import('./src/explore/car.mjs');
const T=await import('three/webgpu');
const scene=new T.Scene();
const mock={templates:new Map(cars.map(id=>[id+'-road',new T.Group()])),paints:[0x888888],
  shade:new T.MeshBasicMaterial(),create:()=>({car:new T.Group(),pose(){}})};
const lots=parking(scene,ground,origin,mock,{compact:false,shadowMapSize:0});
const {kiwiBays}=await import('./src/explore/teiealleen.mjs');
const {remaBays,rema,plazaObstacles,plazaPoint,retailPaved}=await import('./src/explore/westPlaza.mjs');
assert.equal(remaBays.length,15);
for(const [x,z] of remaBays)assert.ok(rema.contains(x,z)&&retailPaved(x,z));
const decks=colliders(plazaObstacles(origin),origin);
for(const u of [9.9,24.9]){
  assert.ok(decks(...plazaPoint(u,3),.3));
  assert.ok(!decks(...plazaPoint(u,8),.3));
}
const occupied=rows.bays.concat(kiwiBays(),remaBays).filter(p=>p[3]>=0);
assert.equal(lots.obstacles.length,occupied.length);
const parked=colliders(lots.obstacles,origin);
assert.ok(occupied.length>0);
for(const [x,z,,id] of rows.bays.concat(kiwiBays(),remaBays)){
  assert.ok(!blocked(x,z,1.5));
  assert.equal(parked(x,z,.28),id>=0);
}
for(const [,x,z] of Object.values(landmarks.places))assert.ok(!parked(x,z,1));
for(const [x,z] of occupied.slice(0,5)){
  lots.update(new T.Vector3(x,4,z));
  const nearby=scene.children.filter(o=>o.isGroup&&o.visible);
  assert.ok(nearby.length<=6&&nearby.some(o=>o.matrix.elements[12]===x&&o.matrix.elements[14]===z));
}
console.log('DISTRICT_LIGHT_PARKING_PASS',rows.bays.length,occupied.length,Object.keys(fits.roofs).length);

// Compare the fitted camera to the original 640 × 427 pixel reference.
// Checks for swapped axes, wrong projection or a detached sidewalk.
const {schoolPoint,schoolAccess,schoolPaved,schoolKerb,placeGully}=await import('./src/explore/schoolyard.mjs');
const photo=landmarks.places.skolefoto;
const pose=cameraAt(photo,ground);
const camera=new T.PerspectiveCamera(photo[7],640/427,.12,3700);
camera.position.set(pose.x,pose.y,pose.z);
camera.rotation.set(pose.pitch,-pose.yaw,0,'YXZ');
camera.updateMatrixWorld();
for(const [u,h,x,y] of [[3.97,11.85,293,77],[-3.97,11.85,390,97],[3.97,0,293,240],[-3.97,0,391,236]]){
  const [east,south]=schoolPoint(u,0);
  const point=new T.Vector3(east,ground()+h,south).project(camera);
  assert.ok(Math.hypot((1+point.x)*320-x,(1-point.y)*213.5-y)<8);
}
const paved=schoolAccess();
assert.equal(paved.length%6,0);
for(const [e,n] of schoolKerb(origin).points){
  const x=e-origin[0],z=origin[1]-n;
  assert.ok(schoolPaved(x,z));
  let nearest=Infinity;
  for(let i=0;i<paved.length;i+=2)
    nearest=Math.min(nearest,Math.hypot(x+500-paved[i]/100,z+500-paved[i+1]/100));
  assert.ok(nearest<.15);
}
const drain=new T.Group();
placeGully(drain,(x,z)=>.024*x-.016*z);
assert.ok(drain.rotation.toArray().slice(0,3).every(Number.isFinite));
assert.equal(digest('./public/assets/landmarks/gully.glb'),'b3afc57ecdace3f3db9ab06259e7fc4070f5d99bef5850d5c5b6385863536a89');
assert.equal(digest('./public/assets/nature/overcast.hdr'),'5f98aa01d43a49cd899299751a978b3e5559a76300198b5dd2d9c68ecc4ad130');
console.log('SCHOOL_PERSPECTIVE_AND_FOOTPATH_PASS');

// The doorway is closed. Its approach must stay clear even between the stands.
const {torgObstacles,torgPoint,torgPaved,torgEntry}=await import('./src/explore/torg.mjs');
const obstacle=colliders([...all,...torgObstacles(origin)],origin);
for(const out of [1.4,2,3,4,5,6,7]){
  assert.ok(torgPaved(...torgPoint(0,out)));
  assert.ok(!obstacle(...torgPoint(0,out),.29));
}
for(const u of [-1.83,1.83])assert.ok(obstacle(...torgPoint(u,3),.29));
assert.ok(obstacle(...torgPoint(0,.9),.29));
const paverRows=new Map();
await torgEntry({add(){}},{parseAsync:async()=>({scene:{position:{set(){}},rotation:{},traverse(){}}})},
  (url,hash)=>assert.equal(createHash('sha256').update(bytes('./public'+url)).digest('hex'),hash),
  ground,(x,y,z,width,h,d,yaw)=>{
    const u=(x-166.03)*Math.cos(yaw)-(z+145.94)*Math.sin(yaw);
    const row=Math.floor(((x-166.03)*Math.sin(yaw)+(z+145.94)*Math.cos(yaw))*100);
    if(!paverRows.has(row))paverRows.set(row,[]);
    paverRows.get(row).push([u-width/2,u+width/2]);
  });
assert.equal(paverRows.size,30);
for(const row of paverRows.values()){
  assert.ok(Math.abs(row[0][0]+6.4)<.004&&Math.abs(row.at(-1)[1]-13.6)<.004);
  for(let i=1;i<row.length;i++)assert.ok(Math.abs(row[i][0]-row[i-1][1]-.005)<1e-6);
}
const island=aligned.find(f=>f.relations?.foreldre?.some(p=>p.vegobjekter.includes(909908661))&&f.source_type_id===9);
const ends=refugeEnds(island,aligned);
assert.equal(ends.length,10);
assert.equal(refugeEnds({...island,properties:{'Geometri, linje':true}},aligned),null);
for(const end of ends)for(const [e,n] of end.points)
  assert.ok(Math.hypot(e-611755.42,n-6677701.71)>1.7);
const lip=curbLayout(aligned).find(f=>f.placement==='estimated-refuge-cap');
for(const [e,n] of lip.points){
  const [x,y]=island.points.at(-1);
  assert.ok(Math.hypot(e-x,n-y)<.45);
}
console.log('TORG_ENTRANCE_AND_REFUGE_PASS');
