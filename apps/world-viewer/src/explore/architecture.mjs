import {northTorg,shopfront,municipalEntry} from './centreFronts.mjs';
import { isStreetBlock } from './teiealleen.mjs';
import { torgEntry } from './torg.mjs';
import { texture,uv,vec2,vec3,normalMap } from 'three/tsl';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import studies from '../../../../engine/world/nannestad/studies.json';
import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { buildBuildingSurfaceGeometry } from '../buildingSurfaceGeometry.mjs';
import { createThreeBuildingFacadeLayer } from '../threeBuildingFacadeLayer.mjs';
import { buildingSurfaceStyle } from '../buildingPresentationPalette.mjs';
import { facadeDetails, brickwork, lettering } from './landmarks.mjs';
import { roofLines, terraceDetails } from './roofLines.mjs';
import { frontage, facadeFinish, cladding } from './frontage.mjs';
import { schoolDetails,placeGully } from './schoolyard.mjs';
import { nearestRoad } from './travel.mjs';

export function geometry(data) {
  const g=new T.BufferGeometry();
  for (const [key,values,size] of [['position',data.positions,3],['uv',data.uvs,2],['color',data.colors,3]]) {
    if(values)g.setAttribute(key,new T.BufferAttribute(values,size));
  }
  g.setIndex(new T.BufferAttribute(data.indices,1));
  for (const group of data.materialGroups ?? []) g.addGroup(group.start,group.count,group.materialIndex);
  g.computeVertexNormals();
  return g;
}

export async function architecture({checked,profile:quality,wings,profiles,scene,features,terrain,ground,materials,segments}) {
  const [east,north,up]=terrain.mesh.metadata.origin;
  const project=([e,n])=>[e-east,ground(e-east,north-n),north-n];
  const parts=[], glass=[], temp=new T.Object3D();
  function add(bucket,x,y,z,w,h,d,yaw,color){
    temp.position.set(x,y,z);temp.rotation.set(0,yaw,0);temp.scale.set(w,h,d);temp.updateMatrix();
    bucket.push([temp.matrix.clone(),color]);
  }
  const beam=add.bind(null,parts),pane=add.bind(null,glass);
  const authored=new Set();
  const [glazing,finishes,roofs]=await Promise.all([
    frontage(scene,beam,checked,ground),cladding(checked),roofLines(checked,scene,beam,up)
  ]);
  if(quality.tier!=='low'){
    const loader=new GLTFLoader();
    const block=await loader.parseAsync(await checked('/assets/landmarks/smedhagen.glb',
      'eb0489f27081c77fd7af8d8f6ef4086f3233ca21a8293016f9b48c202bcf4244'),'');
    block.scene.position.y=194-up;
    block.scene.traverse(o=>{
      if(!o.isMesh)return;
      const m=o.material;
      if(m.name==='Rooms'){
        m.map=glazing.map;m.emissiveMap=glazing.map;m.emissive.setHex(0x50473c);
        m.envMapIntensity=2.25;
        if(quality.pilot){
          m.color.setRGB(.22,.265,.28);m.emissive.setHex(0x221e17);
          m.metalness=.69;m.roughness=.095;m.envMapIntensity=3.25;
        }
      }
      if(quality.pilot&&m.name.startsWith('Timber')){
        const wood=new T.MeshStandardNodeMaterial({roughness:.76});
        const grain=texture(finishes.panel,uv().mul(vec2(.114,1.43))).r;
        wood.colorNode=vec3(m.color.r,m.color.g,m.color.b).mul(grain.mul(.52).add(.62));
        o.material=wood;
      }
      if(m.name==='RailClear'||m.name==='RailMilk'){
        m.transparent=true;m.depthWrite=false;m.opacity=m.name==='RailMilk'?.48:.21;
        m.envMapIntensity=1.68;m.side=T.FrontSide;
      }
      o.castShadow=!m.transparent;o.receiveShadow=true;
    });
    scene.add(block.scene);
    for(const f of features)if(isStreetBlock(f))authored.add(f.source_id);
    const drain=await loader.parseAsync(await checked('/assets/landmarks/gully.glb',
      'b3afc57ecdace3f3db9ab06259e7fc4070f5d99bef5850d5c5b6385863536a89'),'');
    placeGully(drain.scene,ground);
    scene.add(drain.scene);
    // Fetch a bounded window of verified GLBs without changing scene order.
    const pending=new Map();
    const queue=features.map(f=>studies[f.source_id]??profiles[f.source_id]?.model).filter(Boolean);
    function prefetch(){
      while(queue.length&&pending.size<(quality.pilot?4:1)){
        const model=queue.shift();
        pending.set(model,checked('/assets/landmarks/'+model.file,model.sha256).catch(error=>({error})));
      }
    }
    prefetch();
    for(const f of features){
      const model=studies[f.source_id]??profiles[f.source_id]?.model;
      if(!model)continue;
      const data=await pending.get(model);
      pending.delete(model);prefetch();
      if(data.error)throw data.error;
      const {scene:group}=await loader.parseAsync(data,'');
      if(model.file==='nannestad_torg.glb')await torgEntry(scene,loader,checked,ground,beam);
      if(model.file==='nannestad_torg.glb')northTorg(scene,beam,pane,model.datum-up);
      if(model.file==='rema_nannestad.glb')shopfront(scene,beam,glazing,model.datum-up);
      const [x,y,z]=project(model.anchor);
      group.position.set(x,model.datum==null?y+.06:model.datum-up,z);
      group.rotation.y=Math.atan2(model.x_axis_en[1],model.x_axis_en[0]);
      if(model.file==='school.glb'){
        // Outer two-storey wing facing the forecourt, beside the projecting bay.
        const wall=wings[f.source_id][4].polygon;
        const [a,,b]=project(wall[55]),[c,,d]=project(wall[56]);
        const len=Math.hypot(c-a,d-b),nx=(d-b)/len,nz=(a-c)/len;
        const at=h=>[a+(c-a)*.32+nx*.135,group.position.y+h,b+(d-b)*.32+nz*.135];
        lettering(scene,'NANNESTAD',at(7.49),Math.atan2(nx,nz),4.02,.56,true);
        lettering(scene,'VIDEREGÅENDE SKOLE',at(7.03),Math.atan2(nx,nz),4.04,.31,true);
      }
      group.traverse(node=>{
        if(!node.isMesh)return;
        node.castShadow=node.receiveShadow=true;
        if(node.material.name.startsWith('Lys tegl')&&node.geometry.attributes.uv){
          // Blender UVs span four metres. Match the pale stretcher bond
          // at the entry, retaining only the scan's surface relief and grain.
          const wall=new T.MeshStandardNodeMaterial({roughness:.82});
          const texel=uv().mul(2.38);
          const grain=texture(finishes.diffuse,texel).r.sub(.16).mul(.82).clamp(-.2,.28);
          wall.colorNode=vec3(.56,.345,.191).mul(grain.add(1));
          wall.normalNode=normalMap(texture(finishes.normal,texel).rgb,vec2(.38));
          node.material=wall;
        }
        if(node.material.name.startsWith('Isolerglass')){
          node.material=node.material.clone();
          node.material.roughness=.066;
          node.material.metalness=.76;
          if(node.name.startsWith('Glassfelt'))node.material.color.setRGB(.48,.55,.6);
          else node.material.color.setRGB(.125,.155,.17);
          node.material.envMapIntensity=node.name.startsWith('Glassfelt')?4.4:1.89;
        }
      });
      authored.add(f.source_id);
      if(!model.datum){scene.add(group);continue;}
      for(const id of model.also??[])authored.add(id);
      // Hundreds of window and balcony nodes share materials in the source GLBs.
      group.updateMatrixWorld(true);
      const buckets=new Map();
      const ring=f.polygon.slice(0,-1).map(project);
      group.traverse(node=>{
        if(!node.isMesh)return;
        if(model.file==='nannestad_torg.glb'&&/^(Shop_sign_|Entrance_)/.test(node.name))return;
        const key=node.material;
        // The original flat KIWI parking prism and markings cut across
        // terrain and the wing. Render the draped forecourt instead.
        if(model.file==='kiwi_nannestad.glb'&&['AsphaltPark','ParkingWhite','GrassStrip'].includes(key.name))return;
        if(model.file==='rema_nannestad.glb'&&['AsphaltPark','ParkingWhite'].includes(key.name))return;
        if(!buckets.has(key))buckets.set(key,[]);
        const g=node.geometry.clone().applyMatrix4(node.matrixWorld);
        glazing.dress(node,g,ring,model.file==='nannestad_torg.glb',model.file==='nannestad_ungdomsskole.glb');
        buckets.get(key).push(g.index?g.toNonIndexed():g);
      });
      for(const [material,geos] of buckets){
        // Some study exports bind the same charcoal image to every finish,
        // including the normal input. Keep authored UVs and restore the palette.
        if(material.normalMap?.image===material.map?.image)material.normalMap=null;
        const geometry=mergeGeometries(geos);
        facadeFinish(geometry,material,f,finishes,ground,profiles[f.source_id]);
        if(material.name==='ArcadeGlass'){
          material.map=glazing.map;
          material.emissiveMap=glazing.map;
          material.emissive.setHex(0x34281f);
          material.envMapIntensity=2.55;
        }
        if(material.name.startsWith('Glass')){
          material.roughness=.17;material.envMapIntensity=1.65;
        }
        const surface=new T.Mesh(geometry,material);
        surface.receiveShadow=surface.castShadow=true;
        scene.add(surface);
      }
    }
  }
  if(quality.tier!=='low'){schoolDetails(ground,beam);municipalEntry(beam,pane,ground);}
  const volumes=features.filter(f=>!authored.has(f.source_id)).flatMap(f=>wings[f.source_id]?.map(part=>({...f,...part}))??[f]);
  const buildings=volumes.map(f=>{
    const ring=f.polygon.slice(0,-1).map(project);
    const levels=ring.map(p=>p[1]).sort((a,b)=>a-b);
    const base=levels[Math.floor(levels.length*.65)]+.08;
    const variant=buildingSurfaceStyle(f).variant;
    const profile=profiles[f.source_id];
    const heightToEaves=roofs.place(f,ring,base);
    if(heightToEaves){
      f={...f,height_m:heightToEaves,presentation_roof_shape:'flat',fitted:true};
      if(f.source_id==='osm:way:617884799')terraceDetails(ring,base,beam);
    }
    const height=f.height_m||5;
    const gabled=!profile&&ring.length===4&&f.presentation_roof_shape==='gabled';
    const rise=gabled?Math.min(f.presentation_gable_rise_m??1.5,height*.45,5):0;
    const wall=height-rise;
    const trim=[0xe8dfc9,0x4a4946,0xe2e6e5][variant];
    let door=0, min=Infinity;
    ring.forEach(([a,,b],i)=>{
      const [c,,d]=ring[(i+1)%ring.length], len=Math.hypot(c-a,d-b);
      if(len<.3)return;
      const yaw=Math.atan2(b-d,c-a), x=(a+c)/2, z=(b+d)/2;
      const score=nearestRoad(segments,x,z,0).distance+Math.abs(ground(x,z)-base)*8;
      if(len>3 && score<min){min=score;door=i;}
      beam(x,base-.32,z,len+.04,.78,.16,yaw,0x89877e);
      if(!gabled&&!heightToEaves)beam(x,base+wall,z,len+.22,.19,.32,yaw,0x424447);
      if(profile)return;
      if(f.building==='apartments' && len>8) {
        for(let floor=1; floor<Math.floor(wall/2.75);floor++)
          beam(x,base+floor*2.75,z,len+.05,.16,.24,yaw,trim);
      } else if(wall>2 && len>2) {
        beam(a,base+wall/2,b,.17,wall,.17,yaw,trim);
      }
    });
    if(profile){
      const atrium=profile.atrium_center&&project(profile.atrium_center);
      facadeDetails(scene,ring,base,wall,{...profile,atrium,levels:f.levels??profile.levels},beam,pane);
    }
    return {...f, ...(profile?{presentation_roof_shape:'flat'}:{}), floor_m:base+up-.085, floor_local_m:base, entrance_edge:door};
  });
  const artifact={features:buildings.filter(f=>!profiles[f.source_id])};
  const brick=await brickwork();
  for(const f of buildings){
    const profile=profiles[f.source_id];
    if(!profile)continue;
    const {walls,roofs}=buildBuildingSurfaceGeometry({features:[f]},{projectPoint:project,resolved:!!f.height_m});
    const masonry=['ribbon','arcade','grid'].includes(profile.design);
    const mat=masonry?brick:profile.design==='barn'||profile.design==='balcony'?materials.resolvedWall:materials.resolvedWallAlt;
    for(const [data,material,paint] of [[walls,mat,profile.wall],[roofs,materials.resolvedRoofAlt,'#797c7e']]){
      const color=new T.Color(paint).multiplyScalar(masonry?1:1.4);
      for(let i=0;i<data.colors.length;i+=3)color.toArray(data.colors,i);
      const mesh=new T.Mesh(geometry(data),material);
      mesh.castShadow=mesh.receiveShadow=true;
      scene.add(mesh);
    }
  }
  roofs.finish();
  const fitted=artifact.features.filter(f=>f.fitted);
  const ordinary={features:artifact.features.filter(f=>!f.fitted)};
  for(const terrace of [false,true]){
    const features=fitted.filter(f=>(f.source_id==='osm:way:617884799')===terrace);
    const {walls}=buildBuildingSurfaceGeometry({features},{projectPoint:project,resolved:true});
    if(terrace){
      const color=new T.Color(0xa8b3a8).multiplyScalar(1.6);
      for(let i=0;i<walls.colors.length;i+=3)color.toArray(walls.colors,i);
    }
    const wall=new T.Mesh(geometry(walls),[materials.resolvedWall,materials.resolvedWallAlt]);
    wall.castShadow=wall.receiveShadow=true;
    scene.add(wall);
  }
  for(const resolved of [true,false]){
    const surfaces=buildBuildingSurfaceGeometry(ordinary,{projectPoint:project,resolved});
    for(const [key,mat] of [['walls','resolvedWall'],['roofs','resolvedRoof']]){
      const data=surfaces[key];
      if(!data.indices.length)continue;
      const mesh=new T.Mesh(geometry(data),[materials[mat],materials[mat+'Alt']]);
      mesh.castShadow=mesh.receiveShadow=true;
      scene.add(mesh);
    }
  }
  const facade=createThreeBuildingFacadeLayer({buildingsArtifact:artifact,terrainPayload:terrain,profile:{id:'district'}});
  scene.add(facade.root);
  const windows=facade.root.getObjectByName('NWE_Procedural_Window_Glass');
  const frame=facade.root.getObjectByName('NWE_Procedural_Window_Frames');
  const m=new T.Matrix4(), tint=new T.Color(), sill=new T.Matrix4();
  for(let i=0;i<windows.count;i++){
    windows.getMatrixAt(i,m);
    frame.getColorAt(i,tint);
    const a=m.elements;
    glazing.panel(a[12]+a[8]*.026,a[13],a[14]+a[10]*.026,
      Math.hypot(a[0],a[2])*.82,a[5]*.79,a[8],a[10]);
    const seed=Math.abs(Math.sin(m.elements[12]*127+m.elements[14]*67));
    windows.setColorAt(i,new T.Color().setScalar(.4+seed*1.1));
    function detail(y,z,w,h,d){
      sill.makeScale(w,h,d);sill.setPosition(0,y,z);
      parts.push([sill.clone().premultiply(m),tint.getHex()]);
    }
    detail(-.5,.065,1.1,.052,.22);
    if(m.elements[0]**2+m.elements[2]**2>1.2)detail(0,.039,.045,.83,.056);
    if(seed<.47)detail(.18,.039,.87,.04,.056);
  }
  glazing.finish();
  const trim=new T.InstancedMesh(new T.BoxGeometry(),new T.MeshStandardMaterial({roughness:.71}),parts.length);
  parts.forEach(([matrix,color],i)=>{trim.setMatrixAt(i,matrix);trim.setColorAt(i,tint.setHex(color));});
  trim.castShadow=trim.receiveShadow=true;
  scene.add(trim);
  const panes=new T.InstancedMesh(new T.BoxGeometry(),new T.MeshStandardMaterial({roughness:.095,metalness:.46,envMapIntensity:2.5}),glass.length);
  glass.forEach(([matrix,color],i)=>{panes.setMatrixAt(i,matrix);panes.setColorAt(i,tint.setHex(color));});
  panes.receiveShadow=true;
  scene.add(panes);
  return {...facade.stats,models:authored.size,custom:features.length-artifact.features.length,glass:glass.length};
}
