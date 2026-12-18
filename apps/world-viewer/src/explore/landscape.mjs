import {EMPTY_GEO,treeKind,groundTint} from './openGeodata.mjs';
import {retailPaved,plazaSurface,rema,terminal} from './westPlaza.mjs';
import {crownCache} from './crownCache.mjs';
import { surfaceChunks,sector } from './visibility.mjs';
import { tuneDaylight } from './pilotLight.mjs';
import { terraceGrades,forecourt,walkSurface,alleyPaved } from './teiealleen.mjs';
import { torgPaved } from './torg.mjs';
import { sampleRenderedTerrainY } from '../renderedTerrainHeight.mjs';
import * as T from 'three/webgpu';
import { color, vec3, equirectUV, mix, positionLocal, smoothstep, uniform, vec4, texture as sample } from 'three/tsl';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { drapeRoadOnTerrain } from '../roadTerrainDrape.mjs';
import { geometry } from './architecture.mjs';
import { foliageMap } from './foliageMaps.mjs';
import { grassField,grassLayout } from './grassField.mjs';
import { fitKind } from './hybridTrees.mjs';
import { createNatureLod } from './natureLod.mjs';
import { groundLight } from './groundLight.mjs';
import { groundCover } from './groundCover.mjs';
import { roadWater } from './puddles.mjs';
import { bladeTufts,shrubLayer } from './verge.mjs';
import { schoolPaved,schoolAccess } from './schoolyard.mjs';
import { LIGHTING } from './settings.mjs';

const dir='/assets/nature/';
const texture = async (path, data=false)=>{
  const tex=await new T.TextureLoader().loadAsync(path);
  if(!data)tex.colorSpace=T.SRGBColorSpace;
  return tex;
};

export async function daylight(scene,profile,checked) {
  async function environment(file,sha){
    const bytes=await checked(dir+file,sha);
    const url=URL.createObjectURL(new Blob([bytes]));
    const map=await new HDRLoader().loadAsync(url).finally(()=>URL.revokeObjectURL(url));
    map.mapping=T.EquirectangularReflectionMapping;
    return map;
  }
  const [sky,clouds]=await Promise.all([
    environment('cumulus.hdr','5244534e9cf5b606f2ff513aa00ddb161b0a4826ffd88a0d3bd03ac29247d198'),
    environment('overcast.hdr','5f98aa01d43a49cd899299751a978b3e5559a76300198b5dd2d9c68ecc4ad130')
  ]);
  // A separate directional source casts shadows. Limit only the solar
  // core in the environment to avoid lighting every surface twice.
  const data=sky.image.data,ceiling=T.DataUtils.toHalfFloat(7);
  for(let i=0;i<data.length;i++)if(data[i]>ceiling)data[i]=ceiling;
  scene.environment=sky;
  scene.background=sky;
  const direction=positionLocal.normalize();
  const tint=uniform(new T.Color(LIGHTING.day.map));
  const glow=uniform(new T.Color(LIGHTING.day.sun));
  const skyBrightness=uniform(LIGHTING.day.sky);
  const solarDirection=uniform(new T.Vector3(.5,.7,-.5).normalize());
  const storm=uniform(0),rotation=uniform(new T.Vector2(1,0)),elevation=uniform(1);
  const skyRay=vec3(direction.x.mul(rotation.x).sub(direction.z.mul(rotation.y)),
    direction.y.mul(elevation),direction.z.mul(rotation.x).add(direction.x.mul(rotation.y))).normalize();
  const radiance=sample(sky,equirectUV(skyRay)).rgb;
  const horizon=smoothstep(-.045,.14,direction.y);
  const skyNode=mix(tint,radiance.mul(skyBrightness),horizon);
  const solarDot=direction.dot(solarDirection);
  // Broad low-angle atmospheric glow, and a much tighter visible sun disc.
  const broad=smoothstep(.82,.9998,solarDot).mul(.18);
  const disc=smoothstep(.99993,.99998,solarDot).mul(1.5);
  const directGlow=uniform(.9);
  const cloudGain=uniform(1);
  const overcast=sample(clouds,equirectUV(direction)).rgb.mul(cloudGain);
  scene.backgroundNode=mix(skyNode,overcast,storm.mul(horizon)).add(glow.mul(broad.add(disc)).mul(directGlow));
  const fog=new T.FogExp2(LIGHTING.day.map,LIGHTING.day.fog);
  scene.fog=fog;
  const sun=new T.DirectionalLight();
  sun.castShadow=profile.shadowMapSize>0;
  const extent=profile.shadowHalfExtentM*.82;
  sun.shadow.mapSize.setScalar(profile.shadowMapSize||512);
  Object.assign(sun.shadow.camera,{left:-extent,right:extent,bottom:-extent,top:extent,near:1,far:430});
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.bias=-.00022;
  sun.shadow.normalBias=.038;
  sun.shadow.radius=profile.pilot?2.15:1.65;
  const hemi=new T.HemisphereLight();
  scene.add(sun,sun.target,hemi);
  const offset=new T.Vector3();
  function apply(opts){
    const p=LIGHTING[opts.light]??LIGHTING.day;
    sun.color.setHex(p.sun); sun.intensity=p.direct;
    hemi.color.setHex(p.top);hemi.groundColor.setHex(p.ground);hemi.intensity=p.fill*opts.fill;
    scene.environmentIntensity=p.env*opts.fill;
    fog.color.setHex(p.map);fog.density=p.fog*opts.haze;
    tint.value.setHex(p.map);glow.value.setHex(p.sun);skyBrightness.value=p.sky;
    directGlow.value=opts.light==='cloudy'?.13:opts.light==='dusk'?.46:.87;
    const rain=opts.rain??0;
    const cloudy=opts.light==='cloudy';
    storm.value=cloudy?1:Math.sqrt(rain);
    cloudGain.value=(opts.light==='dusk'?.23:.67)*(1-rain*.63);
    // Specular and diffuse responses use the same sky as the background.
    const grey=cloudy||rain>.55;
    scene.environment=grey?clouds:sky;
    if(grey)scene.environmentIntensity*=.68-rain*.23;
    directGlow.value*=1-storm.value;
    sun.intensity*=Math.pow(1-Math.sqrt(rain)*.91,2);
    hemi.intensity+=rain*.44*opts.fill;
    if(profile.pilot)tuneDaylight(p,opts,sun,hemi,scene);
    fog.color.lerp(new T.Color(opts.light==='dusk'?0x384457:0x8393a2),storm.value);
    fog.density+=rain*.005;
    tint.value.copy(fog.color);
    const az=T.MathUtils.degToRad(p.azimuth), alt=T.MathUtils.degToRad(p.elevation);
    // Equirectangular solar peak measured at longitude 34.1°, altitude 48°.
    const angle=T.MathUtils.degToRad(124.1)-az;
    rotation.value.set(Math.cos(angle),Math.sin(angle));
    scene.environmentRotation.y=grey?0:angle;
    elevation.value=Math.tan(T.MathUtils.degToRad(48))/Math.tan(alt);
    offset.set(235*Math.cos(alt)*Math.sin(az),235*Math.sin(alt),-235*Math.cos(alt)*Math.cos(az));
    solarDirection.value.copy(offset).normalize();
  }
  function follow(x,y,z){
    const step=2*extent/(profile.shadowMapSize||512);
    const a=Math.round(x/step)*step, b=Math.round(z/step)*step;
    sun.target.position.set(a,Math.round(y/2)*2,b);
    sun.position.copy(sun.target.position).add(offset);
  }
  return {apply,follow,dispose(){sky.dispose();clouds.dispose();}};
}

function roadMesh(coords,mesh,material,lift,period){
  const [west,south,east,north]=mesh.metadata.bounds;
  const positions=[],uvs=[],indices=[];
  for(let i=0;i<coords.length;i+=2){
    const x=coords[i]*.01-(east-west)*.5,z=coords[i+1]*.01-(north-south)*.5;
    positions.push(x,0,z);uvs.push(x/period,-z/period);indices.push(i/2);
  }
  const result=drapeRoadOnTerrain({positions,uvs,indices},mesh,lift);
  // Clipping duplicates vertices. Reconstruct common normals from the terrain
  // slope to prevent visible triangular highlights across a single carriageway.
  const geo=geometry(result),normal=geo.attributes.normal;
  const p=result.positions;
  const sample=(x,z)=>sampleRenderedTerrainY(mesh,T.MathUtils.clamp(x,mesh.positions[0],mesh.positions.at(-3)),
    T.MathUtils.clamp(z,mesh.positions[2],mesh.positions.at(-1)));
  const v=new T.Vector3();
  for(let i=0;i<p.length;i+=3){
    const x=p[i],z=p[i+2];
    v.set(sample(x-1,z)-sample(x+1,z),2,sample(x,z-1)-sample(x,z+1)).normalize();
    normal.setXYZ(i/3,v.x,v.y,v.z);
  }
  const surface=new T.Mesh(geo,material);
  surface.receiveShadow=true;
  return surface;
}


function sampler(tex,extent=1000){
  const img=tex.image,cvs=document.createElement('canvas');
  cvs.width=img.width;cvs.height=img.height;
  const ctx=cvs.getContext('2d');ctx.drawImage(img,0,0);
  const data=ctx.getImageData(0,0,img.width,img.height).data;
  return (x,z,ch=0)=>{
    const row=Math.min(img.height-1,Math.max(0,Math.floor((z/extent+.5)*img.height)));
    const col=Math.min(img.width-1,Math.max(0,Math.floor((x/extent+.5)*img.width)));
    return data[4*(row*img.width+col)+ch]/255;
  };
}

export async function surfaces(scene,terrain,materials,district,cover,profile,checked,ring,openGeo=EMPTY_GEO){
  const mesh=terrain.mesh, center=sampler(cover), outer=sampler(ring.cover,3000), macro=sampler(materials.terrain.map);
  const mask=(x,z,ch=0)=>Math.max(Math.abs(x),Math.abs(z))<500?center(x,z,ch):outer(x,z,ch);
  const [grass,normal]=await Promise.all([texture(dir+(profile.compact?'Diffuse-mobile.webp':'Diffuse.jpg')),
    profile.normalMaps ? texture(dir+'nor_gl.jpg',true) : null]);
  for(const tex of [grass,normal].filter(Boolean)){
    tex.wrapS=tex.wrapT=T.RepeatWrapping;tex.anisotropy=profile.textureAnisotropy;
  }
  const colors=new Float32Array(mesh.positions.length);
  for(let i=0;i<colors.length;i+=3){
    const x=mesh.positions[i], z=mesh.positions[i+2];
    const occlusion=mask(x,z), pitch=mask(x,z,2);
    const macroLight=.48+1.4*macro(x,z,1);
    const light=(.5+.5*occlusion)*macroLight*(.96+.07*Math.sin(x*.31+z*.11)+.04*Math.cos(z*.67-x*.5));
    colors[i]=light*(.64+macro(x,z)-macro(x,z,1)-pitch*.16);
    colors[i+1]=light*(1.06+pitch*.18);
    colors[i+2]=light*(.86+macro(x,z,2)*.55);
    if(openGeo!==EMPTY_GEO){
      const tint=groundTint(openGeo,mesh.metadata.origin[0]+x,mesh.metadata.origin[1]-z);
      for(let c=0;c<3;c++)colors[i+c]*=tint[c];
    }
  }
  const surfaces=await groundCover(district,profile,materials.roadAsphalt,grass,normal,checked);
  const {road,lot,shoulder}=surfaces;
  const bounce=await groundLight(checked,district,surfaces,profile.pilot);
  mask.light=opts=>{
    const p=LIGHTING[opts.light]??LIGHTING.day;
    const cloud=Math.sqrt(opts.rain||0);
    const light=profile.pilot?p.env*.68*(1-.55*cloud)+p.direct*.092*(1-.91*cloud)**2:
      p.env*.68+p.direct*.092*(1-(opts.rain||0));
    bounce.apply(opts.fill*light);
  };
  const edge=sampler(surfaces.atlas);
  mask.grass=(x,z)=>{
    if(Math.max(Math.abs(x),Math.abs(z))>=500)return outer(x,z,1)>.5;
    if(retailPaved(x,z)||alleyPaved(x,z)||schoolPaved(x,z)||profile.tier!=='low'&&torgPaved(x,z))return false;
    const d=edge(x,z);
    // The canopy exclusion buffer is wider than a roadside grass verge.
    return d<.38 && (center(x,z,1)>.5 || (d>0 && center(x,z,2)<.5 && center(x,z)>.79));
  };
  mask.audioSurface=(x,z)=>{
    if(Math.max(Math.abs(x),Math.abs(z))>=500)return mask(x,z,1)>.5?'grass':'asphalt';
    if(retailPaved(x,z)||alleyPaved(x,z)||schoolPaved(x,z)||profile.tier!=='low'&&torgPaved(x,z))return 'asphalt';
    const signedEdge=edge(x,z);
    if(signedEdge>.47)return 'asphalt';
    return mask.grass(x,z)?'grass':'gravel';
  };
  const lawn=new T.Mesh(geometry({...mesh,colors}),surfaces.lawn);
  lawn.receiveShadow=true;scene.add(...(profile.pilot?surfaceChunks(lawn,250):[lawn]));
  if(profile.pilot&&profile.tier!=='low'){
    const slope=new T.Mesh(geometry(terraceGrades(ring.ground,mesh.metadata.origin[2])),surfaces.lawn);
    slope.receiveShadow=true;
    scene.add(slope);
  }
  const data=district.surfaces_cm_from_nw;
  const pavement=[roadMesh(data.street,mesh,road,.059,4.8),roadMesh(data.parking,mesh,lot,.054,5.9)];
  pavement.push(roadMesh(forecourt(),mesh,lot,.054,5.9),roadMesh(walkSurface(),mesh,lot,.132,4.6));
  for(const pad of [rema,terminal])pavement.push(roadMesh(pad.surface,mesh,lot,.057,4.8));
  pavement.push(roadMesh(plazaSurface(),mesh,lot,.076,4.8));
  pavement.push(roadMesh(schoolAccess(),mesh,lot,.064,5.9));
  scene.add(...pavement,roadMesh(data.shoulder,mesh,shoulder,.053,1000));
  const frame=ring.terrain.mesh;
  const tones=new Float32Array(frame.positions.length);
  for(let i=0;i<tones.length;i+=3){
    const x=frame.positions[i],z=frame.positions[i+2];
    const light=outer(x,z)*(.89+.09*Math.sin(x*.07+z*.02));
    const field=outer(x,z,2);
    tones.set([light*(.64+field*.94),light*(1.06-field*.14),light*(.99-field*.27)],i);
    if(openGeo!==EMPTY_GEO){
      const tint=groundTint(openGeo,mesh.metadata.origin[0]+x,mesh.metadata.origin[1]-z);
      for(let c=0;c<3;c++)tones[i+c]*=tint[c];
    }
  }
  const outerLawn=new T.Mesh(geometry({...frame,colors:tones}),surfaces.lawn);
  outerLawn.receiveShadow=true;
  const outerRoad=roadMesh(ring.street,frame,road,.059,2);
  const roadParts=profile.pilot?surfaceChunks(outerRoad,500):[outerRoad];
  scene.add(...(profile.pilot?surfaceChunks(outerLawn,500):[outerLawn]),...roadParts);
  pavement.push(...roadParts);
  const water=roadWater(scene,pavement,profile);
  mask.wet=(amount,groundY,altitude,rain)=>{
    water(amount,groundY,altitude,rain);
    surfaces.wet.value=amount;
  };
  mask.dispose=()=>{bounce.dispose();surfaces.dispose();};
  return mask;
}

function batch(scene,map,count,shadow,lit=false,wind=null,kind=null) {
  const options={map,side:T.DoubleSide,alphaTest:kind==='card'?.135:.26,alphaToCoverage:kind==='card'};
  const mat=wind ? wind.animate(lit ? new T.MeshLambertNodeMaterial(options) : new T.MeshBasicNodeMaterial(options),kind)
    : lit ? new T.MeshLambertMaterial(options) : new T.MeshBasicMaterial(options);
  const mesh=new T.InstancedMesh(new T.PlaneGeometry(),mat,count);
  mesh.castShadow=shadow;
  mesh.receiveShadow=lit;
  mesh.count=0;mesh.frustumCulled=false;
  scene.add(mesh);
  return mesh;
}
const temp=new T.Object3D(), tint=new T.Color();
function put(mesh,x,y,z,w,h,yaw,pitch,color){
  temp.position.set(x,y,z);
  temp.rotation.set(pitch,yaw,0,'YXZ');
  temp.scale.set(w,h,1);
  temp.updateMatrix();
  mesh.setMatrixAt(mesh.count,temp.matrix);
  mesh.setColorAt(mesh.count++,color);
}

const species=['birch','oak','pine','spruce'];
const crownWidths=[.78,1.2,.62,.62];
export function loadPlantTextures(checked){
  const names=species.flatMap(key=>[0,1,2].map(view=>key+'-'+view));
  return Promise.all([...names,'meadow'].map(name=>foliageMap(checked,name)));
}

export function plants(scene,terrain,district,ground,mask,profile,maps,realTrees,wind,openGeo=EMPTY_GEO,hybridFits=new Map()){
  const [e,n]=terrain.mesh.metadata.origin;
  let seed=121;
  const rand=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296);
  const trees=district.crowns.map(([east,north,h],id)=>{
    const x=east-e,z=n-north;
    const pick=rand(), needle=h>9&&pick<(x>0&&z<170?.29:.65);
    const yaw=rand()*Math.PI*2, width=.87+rand()*.26, tone=.85+rand()*.23;
    let kind=treeKind(openGeo.sample('species',east,north),needle?(id%5===0?2:3):id%3===0?1:0,id);
    const fit=hybridFits.get(id);
    if(fit){
      kind=fitKind(fit,kind);
      const [re,rn]=fit.root_xy,fx=re-e,fz=n-rn;
      const height=Math.max(fit.height_m,fit.anchor_ground_z_m+fit.crown_top_m-fit.root_ground_z_m);
      return {id,x:fx,z:fz,y:ground(fx,fz),height,yaw,width:fit.crown_diameter_major_m/(height*crownWidths[kind]),tone,kind,species:species[kind]+'-tree',fit};
    }
    return {id,x,z,y:ground(x,z)-.023,height:h,yaw,width:width*(kind===0?1.15:.97),tone,kind,species:species[kind]+'-tree'};
  });
  const counts=species.map((_,kind)=>trees.filter(t=>t.kind===kind).length);
  const batches=maps.slice(0,-1).map((tex,i)=>{
    const capacity=counts[Math.floor(i/3)]*(i%3===0&&profile.canopyPlanes===3?2:1);
    return batch(scene,tex,capacity,false,false,wind,'card');
  });
  function buildFar(membership){
    for(const mesh of batches)mesh.count=0;
    for(const t of trees){
      if(membership.has(t.id))continue;
      const {x,y,z,yaw,height:h,width,tone,kind}=t,i=kind*3;
      const w=h*width*crownWidths[kind];
      if(kind===3)tint.setRGB(.46,.76,.61).multiplyScalar(tone);
      else tint.setRGB(1.4,1.59,1.33).multiplyScalar(tone);
      for(let j=0;j<2;j++)put(batches[i+j],x,y+h/2,z,w,h,yaw+j*Math.PI/2,0,tint);
      if(profile.canopyPlanes===3)put(batches[i],x,y+h/2,z,w*.94,h,yaw+Math.PI*.25,0,tint);
      put(batches[i+2],x,y+h*(kind>=2?.58:.69),z,w,w,yaw,-Math.PI/2,tint);
    }
    for(const mesh of batches){
      mesh.instanceMatrix.needsUpdate=true;
      if(mesh.instanceColor)mesh.instanceColor.needsUpdate=true;
    }
  }
  if(profile.pilot)buildFar(new Map());
  const far=profile.pilot?crownCache(trees,batches):buildFar;
  const nature=createNatureLod(scene,trees,profile,realTrees,far);
  const shrubs=shrubLayer(scene,district.understory,terrain.mesh.metadata.origin,ground,profile,wind,realTrees?.get('round-bush'));
  const layout=grassLayout(profile);
  const blades=bladeTufts(scene,wind,layout[0].capacity,profile.compact);
  const tufts=batch(scene,maps.at(-1),layout[1].capacity,false,true,wind,'grass');
  const normals=tufts.geometry.attributes.normal;
  for(let i=0;i<normals.count;i++)normals.setXYZ(i,0,1,0);
  // The blade texture has transparent black outside the silhouette.
  // Recover colour lost when the mip filter averages over empty texels.
  const meadow=sample(maps.at(-1));
  tufts.material.colorNode=vec4(meadow.rgb.div(meadow.a.max(.32)).mul(.85),meadow.a);
  tufts.material.emissive.setHex(0x232818);
  let view;
  const grass=grassField([blades,tufts],layout,ground,mask);
  return {
    update(s,camera){
      if(profile.pilot&&camera)view=sector(camera,view);
      const stats=nature.update(s,view);
      shrubs(s);grass(s,view);
      const overhead=s.y-ground(s.x,s.z)>17;
      for(let i=2;i<batches.length;i+=3)batches[i].visible=overhead;
      return stats;
    },
    dispose(){nature.dispose();},
  };
}

// Terrain and surface relief taper out to the atmospheric horizon. The
// detailed district occupies a hole with a matching three-kilometre boundary.
export function horizon(scene,bytes,ground,up){
  const data=new DataView(bytes), points=[],indices=[],colors=[];
  const side=501;
  if(bytes.byteLength!==side*side*3)throw new Error('Feil format på terrengdata');
  for(let row=0;row<side;row++)for(let col=0;col<side;col++){
    const i=row*side+col,x=(col-250)*10,z=(row-250)*10;
    const r=Math.max(Math.abs(x),Math.abs(z));
    const h=data.getUint16(i*3,true)/10-up, canopy=data.getUint8(i*3+2)/10;
    const fade=T.MathUtils.clamp((r-1500)/45,0,1);
    const y=h+canopy*.66*fade;
    points.push(x,r===1500?ground(x,z)-.18:y,z);
    const cover=T.MathUtils.clamp(canopy/12,0,1);
    colors.push(.19-.154*cover,.24-.16*cover,.091-.058*cover);
    if(row===500||col===500||(row>=100&&row<400&&col>=100&&col<400))continue;
    indices.push(i,i+side,i+1,i+1,i+side,i+side+1);
  }
  const g=geometry({positions:new Float32Array(points),colors:new Float32Array(colors),indices:new Uint32Array(indices)});
  scene.add(new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,roughness:1})));
}
