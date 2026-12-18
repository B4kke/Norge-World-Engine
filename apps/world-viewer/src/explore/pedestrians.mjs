import {dialogueContext,dialogueReply} from './citizenDialogue.mjs';
import {updateConversations,updateGroups} from './citizenSocial.mjs';
import {localProfileStore} from './citizenPersistence.mjs';
import {visualContact} from './citizenSenses.mjs';
import {crowdIndex,walkingDecision,createCrowdAdmission} from './crowdMotion.mjs';
import {createCitizenNetwork,initCitizen,citizenPose,stepCitizen,citizenSnapshot,socialEncounters} from './citizenLife.mjs';
import {footPlacement} from './footPlacement.mjs';
import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clone } from 'three/addons/utils/SkeletonUtils.js';
import {makeMotion} from './personMotion.mjs';
import {createRagdoll} from './peoplePhysics.mjs';
import checksums from './pedestrianAssets.json' with { type: 'json' };

export const cast = ['hero_male','ingrid','older_man','young_man','middle_woman'];
const near=.035, standardNear=.12;
const faces=/\.(eyebrow\d+|eyelashes\d+|high-poly|short\d+|long\d+|ponytail\d+|teeth_base)$/;
const cutoutParts=/\.(eyebrow\d+|eyelashes\d+|short\d+|long\d+|ponytail\d+)$/;
const maxActors=256;
const wardrobe=[0xffffff,0x4d8897,0x626c6a,0x927261,0xcc8b63,0x396387,0xabb39c,0xc19a91];
const outfits=/\.(toigo_basic_tucked_t-shirt|toigo_female_suit|toigo_fisherman_sweater|male_casualsuit01)$/;

const seededRandom=(n=>()=>{n=(1664525*n+1013904223)>>>0;return n/4294967296;});

export function pickPerson(previous,random=Math.random){
  const pool=cast.filter(id=>id!==previous);
  return pool[Math.min(pool.length-1,Math.floor(random()*pool.length))];
}

export function populateWalkways(routes){
  // Long pavements host several people in both directions. Give short
  // connectors lower weight so an intersection doesn't attract a cluster.
  const quickRand=seededRandom(31712);
  const sorted=routes.filter(route=>route.length>=25).sort((a,b)=>b.length-a.length);
  const candidates=[];
  for(const path of sorted){
    const n=Math.min(8,Math.max(1,Math.floor(path.length/27)));
    for(let i=0;i<n;i++)candidates.push({path,m:(i+.5)*path.length/n});
  }
  // Choose in round-robin spatial sweeps instead of exhausting one route.
  const selected=[];
  for(let i=0;i<Math.min(maxActors,candidates.length);i++){
    selected.push(candidates[Math.floor(i*candidates.length/Math.min(maxActors,candidates.length))]);
  }
  return selected.map(({path,m},i)=>({path,m,style:i,dir:i%2?1:-1,speed:1.05+quickRand()*.55,
    stride:quickRand()*6,wait:0,offset:.25+.24*quickRand(),id:cast[i%cast.length]}));
}

function skinCut(body,threshold){
  const positions=body.geometry.getAttribute('position'),index=body.geometry.index;
  if(!index)return null;
  const triangles=[];
  for(let i=0;i<index.count;i+=3){
    const a=index.getX(i),b=index.getX(i+1),c=index.getX(i+2);
    if(Math.max(positions.getY(a),positions.getY(b),positions.getY(c))<threshold)triangles.push(a,b,c);
  }
  // Keep shared skin attributes (joints/weights included), with a player-only index.
  const geometry=new T.BufferGeometry();
  for(const [name,attribute] of Object.entries(body.geometry.attributes))geometry.setAttribute(name,attribute);
  geometry.setIndex(triangles);
  return geometry;
}

function initModel(source,player=false,fieldRig=false,variation=0,npcIK=false){
  const root=new T.Group(), model=clone(source);
  root.add(model);
  model.updateMatrixWorld(true);
  const shoes=[],faceMeshes=[],bodies=[],rig=new Map();
  const hitRay=new T.Raycaster(), hitPoint=new T.Vector2();
  let eyeY,eyeZ,skeleton;
  const shirts=[],smallParts=[];
  model.traverse(mesh=>{
    const name=mesh.userData.name??mesh.parent?.userData.name??mesh.name;
    if(mesh.isBone)rig.set(name,mesh);
    if(!mesh.isMesh)return;
    mesh.castShadow=true;mesh.receiveShadow=true;
    // All parts of a cast GLB were skinned to the same armature. Share the
    // cloned palette between garments instead of uploading one per material.
    if(mesh.isSkinnedMesh){
      skeleton??=mesh.skeleton;
      if(skeleton.bones.length===mesh.skeleton.bones.length&&skeleton.bones.every((b,i)=>b===mesh.skeleton.bones[i]))mesh.skeleton=skeleton;
    }
    if(outfits.test(name)){
      mesh.material=mesh.material.clone();
      shirts.push(mesh.material);
    }
    if(/\.(eyebrow\d+|eyelashes\d+|high-poly|teeth_base)$/.test(name))smallParts.push(mesh);
    if(!mesh.geometry.boundingBox)mesh.geometry.computeBoundingBox();
    if(fieldRig){
      if(name==='Eirik.Boot.L')shoes.push(mesh);
      if(/^Eirik\.(Face|Ear|Eye|Neck|Crown|Cuff)/.test(name))faceMeshes.push(mesh);
      if(name==='Eirik.Eye1'){
        const bounds=mesh.geometry.boundingBox;
        eyeY=(bounds.min.y+bounds.max.y)/2;
        eyeZ=bounds.max.z;
      }
    }
    if(name.endsWith('shoes01'))shoes.push(mesh);
    if(name.endsWith('.body'))bodies.push(mesh);
    if(name.endsWith('.high-poly')){
      const bb=mesh.geometry.boundingBox;
      eyeY=(bb.max.y+bb.min.y)/2;
      eyeZ=bb.max.z;
    }
    if(faces.test(name))faceMeshes.push(mesh);
  });
  if((!fieldRig&&!bodies.length)||shoes.length!==1||!Number.isFinite(eyeY)||!Number.isFinite(eyeZ))throw new Error('Ugyldig Nannestad-figur');
  const floor=shoes[0].geometry.boundingBox.min.y;
  const bodyLayers=player?bodies.map(body=>({body,full:body.geometry,cut:skinCut(body,eyeY-.16)})):[];
  if(bodyLayers.some(layer=>!layer.cut))throw new Error('Figuren mangler førstepersonsgeometri');
  const motion=makeMotion(rig,variation);
  const hipOffset=new T.Vector3().fromArray(motion.anchors().pelvis);
  const placeFeet=fieldRig&&player?footPlacement(rig,floor):!player&&!fieldRig&&npcIK?
    footPlacement(rig,floor,{names:['upperleg01','lowerleg01','foot'],heel:-.07,toe:.17}):null;
  let landing=null;
  let firstPerson=false;
  return {root,bodyInView(camera){
    root.updateMatrixWorld(true);camera.updateMatrixWorld(true);
    // Compute proof only on request; rays confirm that the actual skinned
    // body/wardrobe, not a HUD or proxy, occupies the downward camera view.
    for(const x of [-.35,0,.35])for(const y of [-.45,0,.45]){
      hitRay.setFromCamera(hitPoint.set(x,y),camera);
      if(hitRay.intersectObject(root,true).some(hit=>hit.object.visible&&hit.distance>camera.near))return true;
    }
    return false;
  },eyeHeight:eyeY-floor,eyeForward:eyeZ+.032,setPerspective(fpv){
    if(!player||fpv===firstPerson)return;
    firstPerson=fpv;
    for(const part of faceMeshes)part.visible=!fpv;
    for(const {body,cut,full} of bodyLayers)body.geometry=fpv?cut:full;
  },seat(coach){return motion.seated(coach);},
  grip:motion.grip,
  anchors:()=>motion.anchors(),
  ragdollPose:P=>motion.ragdollPose(P),
  placeFeet,
  fallPose(P,rise){
    if(rise && landing){
      // Keep the landing fixed while the live target crouches and stands.
      const weight=1-T.MathUtils.smoothstep(rise,0,.68);
      const pivot=root.position.clone().add(hipOffset.clone().applyQuaternion(root.quaternion));
      root.quaternion.slerp(landing.rotation,weight);
      root.position.copy(pivot.lerp(landing.hip,weight)).sub(hipOffset.clone().applyQuaternion(root.quaternion));
      for(const [bone,q] of landing.bones)bone.quaternion.slerp(q,weight);
      return;
    }
    // Reconstruct a torso frame, keeping the pelvis pivot at the simulated hip.
    const point=name=>new T.Vector3().fromArray(P[name]);
    const up=point('chest').sub(point('pelvis')).normalize();
    const across=point('shoulderL').sub(point('shoulderR')).normalize();
    const front=across.clone().cross(up).normalize();
    if(front.lengthSq()<.5)return;
    across.crossVectors(up,front);
    const orientation=new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(across,up,front));
    root.quaternion.copy(orientation);
    root.position.copy(point('pelvis')).sub(hipOffset.clone().applyQuaternion(orientation));
    motion.ragdollPose(P);
    landing??={rotation:new T.Quaternion(),hip:new T.Vector3(),bones:[...rig.values()].map(b=>[b,new T.Quaternion()])};
    landing.rotation.copy(root.quaternion);
    landing.hip.copy(point('pelvis'));
    for(const [bone,q] of landing.bones)q.copy(bone.quaternion);
  },
  appearance(index,distance){
    for(const part of smallParts)part.visible=distance<24;
    for(const material of shirts)material.color.setHex(wardrobe[index%wardrobe.length]);
  },
  pose({x,z,yaw,ground,phase,strength,clock=0,runBlend=0,crouch=0,activity='walk',idle=null,gaitVariation=undefined}){
    root.rotation.set(0,Math.PI-yaw,0);
    const dip=motion.walk(phase,strength,clock,runBlend,crouch,activity,idle,gaitVariation);
    root.position.set(x,ground-floor+.015-dip,z);
  },dispose(){skeleton?.dispose();for(const m of shirts)m.dispose();for(const {cut} of bodyLayers){for(const key of Object.keys(cut.attributes))cut.deleteAttribute(key);cut.dispose();}}};
}

// The authored exporter used alphaMode=BLEND even for trousers, skin,
// teeth and shoes. Those surfaces need opaque depth testing; only the
// hair/brow/lash cards actually have cutout silhouettes.
export function normalizeCastMaterials(model){
  model.traverse(mesh=>{
    if(!mesh.isMesh)return;
    const name=mesh.userData.name??mesh.parent?.userData.name??mesh.name;
    for(const material of (Array.isArray(mesh.material)?mesh.material:[mesh.material])){
      material.transparent=false;
      material.opacity=1;
      material.depthTest=true;
      material.depthWrite=true;
      material.alphaTest=cutoutParts.test(name)?.45:0;
      material.needsUpdate=true;
    }
  });
  return model;
}

// The Blender eye shader uses procedural iris and pupil nodes. glTF carries
// only its white base colour. Restore the matching MakeHuman eye UV maps.
const eyeMaps={
  blue:'572ddc93ab3e177100619ec7c00b2574540cfb382805afc2e450788117f6140c',
  brown:'4659691c7295ad6206c78b003e5fd0e5f91dcd53032fa914a229bb48cabe424b'
};
async function loadCastMap(checked,file,hash,detail=false){
  const bytes=await checked('/assets/pedestrians/'+file,hash);
  const url=URL.createObjectURL(new Blob([bytes],{type:'image/png'}));
  try{
    const map=await new T.TextureLoader().loadAsync(url);
    map.flipY=false;
    if(detail){
      map.wrapS=map.wrapT=T.RepeatWrapping;
      map.repeat.set(30,30);
    }else map.colorSpace=T.SRGBColorSpace;
    return map;
  }finally{URL.revokeObjectURL(url);}
}

function tailor(model,eye,detail){
  model.traverse(mesh=>{
    if(!mesh.isMesh)return;
    const m=mesh.material,name=m.name;
    if(name.endsWith('.high-poly')){
      // A narrow dielectric reflection over a softer pigmented iris.
      mesh.material=new T.MeshPhysicalMaterial({
        name,map:eye,side:m.side,color:0xe2dbd4,alphaTest:.5,roughness:.32,
        clearcoat:.78,clearcoatRoughness:.085,ior:1.34
      });
    }
    if(/\.(body|ears|lips)$/.test(name)){
      const lips=name.endsWith('.lips');
      m.roughness=lips?.39:.56;
      m.normalMap=detail;
      m.normalScale.setScalar(lips?.32:.72);
      if(lips)m.color.setHex(0xffeae7);
    }
    if(/\.(short|long|ponytail)\d+$/.test(name)){
      m.roughness=.48;
      m.bumpMap=m.map;
      m.bumpScale=.00042;
    }
    if(name.endsWith('shoes01'))m.color.setHex(0x675e59);
    if(m.sheen)m.sheen=.065;
    if(name.endsWith('t-shirt')||name.endsWith('female_suit')){
      m.bumpMap=m.normalMap;m.normalMap=null;m.bumpScale=.0025;
    }
    // Ease the garment seams over the shoulders and leave room for the
    // knees when bending. The tucked shirts use a lower trouser waistband.
    const suit=name.endsWith('female_suit'),shirt=name.endsWith('t-shirt');
    const wool=name.endsWith('wool_pants'),knit=name.endsWith('fisherman_sweater');
    if(!(suit||shirt||wool||knit))return;
    const geo=mesh.geometry,{position,normal}=geo.attributes;
    geo.computeBoundingBox();
    const hem=wool?geo.boundingBox.max.y:geo.boundingBox.min.y;
    for(let i=0;i<position.count;i++){
      let x=position.getX(i),y=position.getY(i),z=position.getZ(i);
      const seam=1-T.MathUtils.smoothstep(Math.abs(y-hem),.008,.175);
      if(suit){
        z+=(z>.04?.049:-.04)*seam;
      }else if(wool){
        x*=1-.12*seam;
        z*=1-.11*seam;
      }else{
        // Leave the sweater cuffs and hands untouched.
        if(Math.abs(x)<.24){
          x*=1+(shirt?.21:.065)*seam;
          z*=1+(shirt?.26:.07)*seam;
          if(z<0)z-=(shirt?.049:.04)*seam;
          y-=(shirt?.069:.048)*seam;
        }
        const offset=.008*T.MathUtils.smoothstep(Math.abs(x),.085,.175);
        x+=offset*normal.getX(i);y+=offset*normal.getY(i);z+=offset*normal.getZ(i);
      }
      position.setXYZ(i,x,y,z);
    }
    position.needsUpdate=true;
    geo.computeBoundingBox();geo.computeBoundingSphere();
  });
  return model;
}

export async function loadPedestrianCast(checked,loader=new GLTFLoader()){
  const eyes={blue:loadCastMap(checked,'blue_eye.png',eyeMaps.blue),brown:loadCastMap(checked,'brown_eye.png',eyeMaps.brown)};
  const relief=loadCastMap(checked,'skin-detail.png',checksums.skinDetail,true);
  const result=await Promise.all([...cast,'eirik'].map(async (id,i)=>{
    if(id==='eirik'){
      const bytes=await checked('/assets/pedestrians/eirik.glb',checksums.eirik);
      const {scene}=await loader.parseAsync(bytes,'');
      scene.traverse(mesh=>{
        if(!mesh.isMesh)return;
        const m=mesh.material;
        m.map.anisotropy=8;
        if(m.name!=='Eirik cornea'){
          m.bumpMap=m.map;
          m.bumpScale=m.name==='Eirik skin'?.00014:.0005;
        }
        if(m.name==='Eirik cornea'){
          m.clearcoat=.045;
          m.roughness=.38;
        }
      });
      return [id,scene];
    }
    const [bytes,map,detail]=await Promise.all([checked('/assets/pedestrians/'+id+'.glb',checksums[id]),eyes[i%2?'brown':'blue'],relief]);
    return [id,tailor(normalizeCastMaterials((await loader.parseAsync(bytes,'')).scene),map,detail)];
  }));
  return Object.fromEntries(result);
}

// Hip anchor and seated height measured in each vehicle's GLB coordinate
// frame (+Z is forward). Attach to the interior LOD so the driver disappears
// with the seats and the transparent glass, never through the roof.
const seats={
  'electric-fastback':[.37,.555,-.165,.69], 'hot-hatchback':[.36,.545,-.235,.735],
  'luxury-suv':[.41,.795,-.165,.815], 'executive-sedan':[.37,.575,-.247,.73],
  'city-bus':[.62,1.24,4.535,.84], 'electric-bus':[.62,1.21,4.405,.84]
};
export function addDriver(car,source,index=0){
  const [x,y,z,size]=seats[car.name];
  const driver=initModel(source);
  const {seatY,bodyHeight}=driver.seat(car.name.endsWith('bus'));
  const scale=size/bodyHeight;
  driver.root.scale.setScalar(scale);
  driver.root.position.set(x,y-scale*seatY,z);
  const interior=car.children[0],wheel=interior.getObjectByName('Steering_Wheel');
  driver.appearance(index,0);
  if(wheel)driver.grip(wheel,car.name.endsWith('bus')?.224:.18);
  interior.add(driver.root);
}

export function createPedestrians({scene,models,routes,ground,blocked,compact=false,getPerspective,getCars=null,random=Math.random,places=[],profileStorage=null,profileNamespace='',dialogueProvider=null}){
  const people=populateWalkways(routes),crowd=new Map();
  const network=createCitizenNetwork(routes,places);people.forEach(initCitizen);
  // Opt-in until the world identity and persistence UX are accepted.
  if(!profileStorage){try{if(new URLSearchParams(globalThis.location?.search??'').get('npc-persist')==='1')profileStorage=globalThis.localStorage;}catch{}}
  const profiles=profileStorage?localProfileStore(routes,profileStorage,profileNamespace):null;
  const restoredProfiles=profiles?.load(people)??0;let lastSave=0,profileSaved=false;
  const reach=compact?115:185,visibleMax=compact?10:22;
  const npcIK=new URLSearchParams(globalThis.location?.search??'').get('npc-ik')==='1';
  let simulationEnvironment={rain:0,light:'day'},socialClock=0,crowdTime=0,crowdTick=0,encounters=0,admissionDenials=0;
  const forward=new T.Vector3();
  for(const id of cast)crowd.set(id,[]);
  let avatarId,avatar,lastMode,clock=0,visibleCount=0;
  let previouslyVisible=new Set();
  function getSlot(id,slot){
    const pool=crowd.get(id);
    if(!pool[slot]){
      pool[slot]=initModel(models[id],false,false,slot*3+cast.indexOf(id),npcIK);
      scene.add(pool[slot].root);
    }
    return pool[slot];
  }
  function changeAvatar(id){
    if(avatar){scene.remove(avatar.root);avatar.dispose();}
    avatarId=id;
    avatar=initModel(models[id],true,id==='eirik',cast.indexOf(id));
    scene.add(avatar.root);
  }
  const selectable=['eirik',...cast];
  const portraitFill=new T.PointLight(0xffefdb,.72,3.4);
  function cycleAvatar(){
    if(lastMode==='walk')changeAvatar(selectable[(selectable.indexOf(avatarId)+1)%selectable.length]);
  }
  let bodyYaw;
  function activePlayer(camera,s,dt){
    clock+=dt;
    const portrait=s.mode==='walk'&&getPerspective()==='portrait';
    if(portrait&&!portraitFill.parent)scene.add(portraitFill);
    if(!portrait&&portraitFill.parent)portraitFill.removeFromParent();
    const zoom=portrait?2.42:1;
    if(camera.zoom!==zoom){camera.zoom=zoom;camera.updateProjectionMatrix();}
    if(s.mode!=='walk'){
      if(avatar)avatar.root.visible=false;
      if(camera.near!==standardNear){camera.near=standardNear;camera.updateProjectionMatrix();}
      lastMode=s.mode;
      return false;
    }
    if(lastMode!=='walk'){
      bodyYaw=s.yaw;
      changeAvatar(avatarId?pickPerson(avatarId,random):'eirik');
    }
    lastMode='walk';
    const phase=s.steps*Math.PI, speed=s.speed;
    const grade=ground(s.x,s.z),view=getPerspective(),fpv=view==='first';
    avatar.root.visible=true;
    avatar.setPerspective(fpv);
    // Kroppen følger bevegelsesretningen; kameraet beholder sin egen retning.
    const targetYaw=speed>.08?Math.atan2(s.walkVX,-s.walkVZ):bodyYaw;
    const turn=targetYaw-bodyYaw;
    bodyYaw+=Math.atan2(Math.sin(turn),Math.cos(turn))*(1-Math.exp(-12*dt));
    const rise=s.fall?.rise??0;
    const crouch=T.MathUtils.smoothstep(rise,0,.57)*(1-T.MathUtils.smoothstep(rise,.63,1));
    avatar.pose({x:s.x,z:s.z,yaw:bodyYaw,ground:grade,phase,clock,runBlend:s.runBlend,crouch,strength:T.MathUtils.clamp(speed/1.65,0,1)});
    if(!s.fall||rise)avatar.placeFeet?.(avatar.root,ground,phase,s.runBlend,T.MathUtils.clamp(speed/1.65,0,1));
    if(s.fall)avatar.fallPose(s.fall.rag.positions(),rise);
    const fx=Math.sin(s.yaw),fz=-Math.cos(s.yaw);
    if(camera.near!==(fpv?near:standardNear)){camera.near=fpv?near:standardNear;camera.updateProjectionMatrix();}
    if(fpv){
      camera.position.set(s.x+fx*avatar.eyeForward,grade+avatar.eyeHeight+.015+Math.sin(phase*2)*Math.min(.026,speed*.012),s.z+fz*avatar.eyeForward);
      camera.rotation.set(s.pitch,-s.yaw,0,'YXZ');
    }else if(view==='portrait'){
      // A short telephoto view avoids the wide-angle distortion of a selfie.
      const targetY=grade+avatar.eyeHeight+.002;
      const distance=1.14, offset=-.075;
      camera.position.set(s.x+fx*distance-fz*offset,targetY+.035,s.z+fz*distance+fx*offset);
      portraitFill.position.copy(camera.position);
      portraitFill.position.y+=.26;
      camera.lookAt(s.x+fx*.09,targetY,s.z+fz*.09);
    }else {
      const pitch=T.MathUtils.clamp(s.pitch,-.72,.46),distance=3.85;
      const down=s.fall?T.MathUtils.smoothstep(s.fall.age,0,.85)*(1-rise):0;
      const height=avatar.eyeHeight*.51-.52*down;
      const y=grade+height;
      let behind=distance;
      for(let d=.33;d<distance;d+=.25)if(blocked(s.x-fx*d,s.z-fz*d,.18)){behind=Math.max(.24,d-.26);break;}
      const x=s.x-fx*behind,z=s.z-fz*behind;
      camera.position.set(x,Math.max(ground(x,z)+.75,y+.95+.6*down-Math.sin(pitch)*behind),z);
      camera.lookAt(s.x,y+Math.sin(pitch)*2,s.z);
    }
    return true;
  }
  // Car contact test in the traffic box convention (fx/fz forward axes):
  // returns the hitting car body (with vx/vz) or null.
  function personHit(px,pz,player){
    const cars=[];
    if(player&&player.mode==='car'&&Math.abs(player.speed)>1.2){
      const fx=Math.sin(player.yaw),fz=-Math.cos(player.yaw);
      cars.push({x:player.x,z:player.z,fx,fz,halfLength:2.35,halfWidth:.98,vx:fx*player.speed,vz:fz*player.speed});
    }
    if(getCars)for(const b of getCars())cars.push(b);
    for(const c of cars){
      if(Math.hypot(c.vx||0,c.vz||0)<1.2)continue;
      const dx=px-c.x,dz=pz-c.z;
      const fwd=dx*c.fx+dz*c.fz,lat=dx*(-c.fz)+dz*c.fx;
      if(Math.abs(fwd)<c.halfLength+.5&&Math.abs(lat)<c.halfWidth+.5)return c;
    }
    return null;
  }
  function applyRagdoll(p,model){
    const P=p.rag.positions();
    model.root.position.set(P.pelvis[0]-p.ragOff[0],P.pelvis[1]-p.ragOff[1],P.pelvis[2]-p.ragOff[2]);
    model.ragdollPose(P);
  }
  function stepCrowd(camera,dt,player){
    const best=[],carContacts=getCars?.()??[],goalLoad=new Map();
    for(const p of people)if(p.goal)goalLoad.set(p.goal.id,(goalLoad.get(p.goal.id)??0)+1);
    crowdTime+=dt;socialClock+=dt;
    if(profiles&&crowdTime-lastSave>=30){lastSave=crowdTime;profileSaved=profiles.save(people);}
    updateConversations(people,crowdTime,citizenPose,blocked);
    if(socialClock>=1){socialClock%=1;updateGroups(people,crowdTime);encounters+=socialEncounters(people,crowdTime,blocked,network);}
    const records=people.map(p=>{
      if(p.rag){const pos=p.rag.positions().pelvis;return {id:p.style,x:pos[0],z:pos[2],vx:0,vz:0,radius:.8};}
      return {id:p.style,...citizenPose(p),vx:p.vx,vz:p.vz,radius:.55,path:p.path,m:p.m,dir:p.dir,waitSeconds:p.waitSeconds,waitReason:p.waitReason,retreat:p.retreat};
    });
    // Include the player as a normal pedestrian or a moving vehicle.
    if(player?.mode==='walk')records.push({id:'player',x:player.x,z:player.z,vx:player.walkVX??0,vz:player.walkVZ??0,radius:.62});
    const cars=carContacts.slice();
    if(player?.mode==='car'){
      const fx=Math.sin(player.yaw),fz=-Math.cos(player.yaw);
      cars.push({id:'player',x:player.x,z:player.z,fx,fz,halfLength:2.35,halfWidth:.98,vx:fx*player.speed,vz:fz*player.speed});
    }
    const nearby=crowdIndex(records);
    const nearCars=crowdIndex(cars,12);
    const admission=createCrowdAdmission(records,cars,blocked,Math.min(.15,dt));
    function perceive(p,pos){
      return {neighbors:nearby(pos.x,pos.z,4,1),cars:nearCars(pos.x,pos.z,35),blocked};
    }
    function motion(p,options){
      const pos=citizenPose(p);
      const neighbors=nearby(pos.x,pos.z,7,1);
      const vehicles=cars.filter(c=>Math.hypot(pos.x-c.x,pos.z-c.z)<c.halfLength+5+1.5*Math.hypot(c.vx??0,c.vz??0));
      return walkingDecision(p,{...options,neighbors,cars:vehicles,blocked});
    }
    camera.getWorldDirection(forward);
    // Rotate the first actor for fair deterministic contention resolution.
    const start=crowdTick++%Math.max(1,people.length);
    for(let i=0;i<people.length;i++){
      const p=people[(start+i)%people.length];
      if(p.rag){
        p.rag.step(dt);p.ragT+=dt;
        p.ragStill=p.rag.maxSpeed()<.35?p.ragStill+dt:0;
        p.ragReady=p.ragT>2.5&&p.ragStill>1.2;
        const P=p.rag.positions(),pelvis=P.pelvis;
        const distance=Math.hypot(pelvis[0]-camera.position.x,pelvis[2]-camera.position.z);
        if(distance<reach*1.35)best.push({p,pose:null,distance,bias:-1000});
        continue;
      }
      if(p.activity==='wait-bus'&&p.timer>0){
        const pos=citizenPose(p);
        const bus=carContacts.filter(b=>b.busDwell&&visualContact(pos,b,blocked,14,Math.PI*2)).sort((a,b)=>Math.hypot(a.x-pos.x,a.z-pos.z)-Math.hypot(b.x-pos.x,b.z-pos.z))[0];
        if(bus){p.busObserved=bus.id;p.lookYaw=Math.atan2(bus.x-pos.x,pos.z-bus.z);}
        else if(p.busObserved){p.busObserved=null;p.lookYaw=null;}
      }
      stepCitizen(p,network,dt,{...simulationEnvironment,blocked,motion,goalLoad,perceive,turnInPlace:true,acceptMove:admission.accept,admissionReason:admission.lastReason,peers:pos=>nearby(pos.x,pos.z,4,1)});
      const pose=citizenPose(p);
      admission.commit(p,pose);
      const distance=Math.hypot(pose.x-camera.position.x,pose.z-camera.position.z);
      if(distance>reach||blocked(pose.x,pose.z,.29))continue;
      const approach=(pose.x-camera.position.x)*forward.x+(pose.z-camera.position.z)*forward.z;
      best.push({p,pose,distance,bias:approach<distance*.25?reach:0});
    }
    admissionDenials+=admission.denied();
    // Hysteresis prevents rapidly swapping equally distant characters.
    best.sort((a,b)=>(a.distance+a.bias-(previouslyVisible.has(a.p.style)?5:0))-(b.distance+b.bias-(previouslyVisible.has(b.p.style)?5:0)));
    visibleCount=Math.min(visibleMax,best.length);
    const selected=best.slice(0,visibleCount);
    const wanted=new Set(selected.map(({p})=>p.style));
    previouslyVisible=wanted;
    const used=new Set();
    for(let i=0;i<visibleCount;i++){
      const {p,pose}=selected[i];
      const pool=crowd.get(p.id);
      let slot=pool.findIndex(model=>model.actorStyle===p.style&&!used.has(model));
      if(slot<0)slot=pool.findIndex(model=>!wanted.has(model.actorStyle)&&!used.has(model));
      if(slot<0)slot=pool.length;
      const model=getSlot(p.id,slot);
      model.actorStyle=p.style;used.add(model);
      model.root.visible=true;
      model.appearance(p.style,best[i].distance);
      if(p.rag){
        // The sorted slot can have belonged to a different person last frame.
        // Capture this person's settled position before releasing the ragdoll.
        // A path pose is only sampled on the next crowd update.
        applyRagdoll(p,model);
        if(p.ragReady&&!p.getup){
          p.getup={t:0,from:model.root.position.clone()};
          p.rag=null;p.ragReady=false;
        }
        continue;
      }
      const phase=p.gait+p.turnPhase+p.stride,strength=Math.max(p.gaitStrength,p.turnStrength);
      model.pose({...pose,ground:ground(pose.x,pose.z),
        phase,clock:crowdTime+p.stride,strength,runBlend:p.runBlend,activity:p.activity,idle:p.idleWeights,gaitVariation:p.gaitVariation});
      if(npcIK&&!p.getup&&best[i].distance<12)model.placeFeet?.(model.root,ground,phase,p.runBlend,strength);
      if(p.getup){
        p.getup.t+=dt;
        const k=T.MathUtils.smoothstep(Math.min(1,p.getup.t/1.1),0,1);
        model.root.position.lerpVectors(p.getup.from,model.root.position,k);
        if(k>=1)p.getup=null;
      }else{
        const hit=personHit(pose.x,pose.z,player);
        if(hit){
          model.root.updateMatrixWorld(true);
          const anchors=model.anchors();
          p.rag=createRagdoll(ground);
          p.rag.init(anchors,[hit.vx*.9,2.1,hit.vz*.9]);
          p.ragT=0;p.ragStill=0;p.ragReady=false;
          const rp=model.root.position;
          p.ragOff=[anchors.pelvis[0]-rp.x,anchors.pelvis[1]-rp.y,anchors.pelvis[2]-rp.z];
          applyRagdoll(p,model);
        }
      }
    }
    for(const list of crowd.values())for(const model of list)if(!used.has(model))model.root.visible=false;
  }
  function trafficContacts(){
    return people.map(p=>{
      if(p.rag){const pos=p.rag.positions().pelvis;return {x:pos[0],z:pos[2],radius:.8};}
      const pose=citizenPose(p,false);
      return {...pose,vx:p.vx,vz:p.vz,radius:.35};
    }).filter(p=>!blocked(p.x,p.z,.29));
  }
  let dialogueBusy=false;
  async function interact(player,topic='greeting'){
    if(dialogueBusy)return null;
    if(player?.mode!=='walk')return null;
    const candidates=people.filter(p=>!p.rag&&!p.getup&&p.actualSpeed<.2).map(p=>({p,pos:citizenPose(p)}))
      .filter(({pos})=>visualContact(player,pos,blocked,3,Math.PI*2))
      .sort((a,b)=>Math.hypot(a.pos.x-player.x,a.pos.z-player.z)-Math.hypot(b.pos.x-player.x,b.pos.z-player.z)||a.p.style-b.p.style);
    const chosen=candidates[0];if(!chosen)return null;
    dialogueBusy=true;
    try{return {id:'citizen:'+chosen.p.style,text:await dialogueReply(dialogueContext(chosen.p,topic,simulationEnvironment),dialogueProvider)};}
    finally{dialogueBusy=false;}
  }
  return {trafficContacts,activePlayer,cycleAvatar,interact,setEnvironment(data){simulationEnvironment={...simulationEnvironment,...data};},snapshot:()=>people.map(p=>citizenSnapshot(p,network)),playerAnchors:()=>avatar?.anchors(),stepCrowd,stats:()=>({population:people.length,visible:visibleCount,restoredProfiles,profileSaved,
    ragdolls:people.filter(p=>p.rag).length,anchors:network.anchors.length,networkNodes:network.nodes.length,encounters,activeConversations:people.filter(p=>p.socialPartner).length/2,activeGroups:new Set(people.filter(p=>p.group).map(p=>p.group.id)).size,busObservers:people.filter(p=>p.busObserved).length,stalledWalkers:people.filter(p=>p.waitSeconds>2).length,admissionDenials,trafficAlert:people.filter(p=>p.brain.attention?.kind==='traffic').length,brainSamples:people.reduce((n,p)=>n+p.brain.samples,0),intents:Object.fromEntries([...new Set(people.map(p=>p.intent))].map(k=>[k,people.filter(p=>p.intent===k).length])),activities:Object.fromEntries([...new Set(people.map(p=>p.activity))].map(k=>[k,people.filter(p=>p.activity===k).length])),
    avatar:lastMode==='walk'?avatarId:'',eye:avatar?.eyeHeight??0}),bodyInView:camera=>Boolean(avatar?.bodyInView(camera)),dispose(){profiles?.save(people);portraitFill.removeFromParent();avatar?.dispose();}};
}
