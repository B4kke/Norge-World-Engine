import * as T from 'three/webgpu';
import { createFloorGeometry,makeRand } from './natureMeshes.mjs';

// One tuft per instance. The local vertical coordinate is also the wind weight.
export function bladeTufts(scene,wind,capacity,compact){
  const rand=makeRand(3091),points=[],colors=[],indices=[];
  for(let i=0;i<(compact?8:14);i++){
    const x=rand()-.5,z=rand()-.5,y=.46+rand()*.54;
    const a=rand()*Math.PI*2,w=.008+.014*rand(),lean=.15+.37*rand();
    const dx=w*Math.sin(a),dz=w*Math.cos(a),vx=lean*Math.cos(a),vz=-lean*Math.sin(a);
    const j=points.length/3;
    points.push(x-dx,0,z-dz,x+dx,0,z+dz,x+vx*.32-dx*.63,y*.65,z+vz*.32-dz*.63,
      x+vx*.32+dx*.63,y*.65,z+vz*.32+dz*.63,x+vx,y,z+vz);
    const shade=rand()*.12;
    for(const light of [.42,.42,.91,.91,1.23])colors.push((.088+shade)*light,.218*light,.04*light);
    indices.push(j,j+1,j+2,j+1,j+3,j+2,j+2,j+3,j+4);
  }
  const geometry=new T.BufferGeometry();
  geometry.setAttribute('position',new T.Float32BufferAttribute(points,3));
  geometry.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  geometry.setIndex(indices);
  // A thin blade transmits light from both sides. Bias normals skyward.
  const normals=new Float32Array(points.length);
  for(let i=1;i<normals.length;i+=3)normals[i]=1;
  geometry.setAttribute('normal',new T.BufferAttribute(normals,3));
  const mat=wind.animate(new T.MeshLambertNodeMaterial({vertexColors:true,side:T.DoubleSide}),'blade');
  mat.emissive.setHex(0x1b230a);
  const mesh=new T.InstancedMesh(geometry,mat,capacity);
  mesh.frustumCulled=false;mesh.receiveShadow=true;mesh.count=0;
  scene.add(mesh);
  return mesh;
}

export function shrubLayer(scene,patches,origin,ground,profile,wind,bush){
  const rand=makeRand(173);
  const bins=new Map(),key=(x,z)=>Math.floor(x/32)*1000+Math.floor(z/32);
  for(const [e,n,h,lift=0,width=1,brightness=1] of patches){
    const x=e-origin[0]+rand()*.26-.13,z=origin[1]-n+rand()*.26-.13;
    const k=key(x,z);
    if(!bins.has(k))bins.set(k,[]);
    bins.get(k).push({x,z,h,lift,width,yaw:rand()*6.28,tone:(.39+rand()*.44)*brightness});
  }
  const budget=profile.compact?365:850;
  const parts=bush?.meshes??[{
    geometry:createFloorGeometry('shrub'),
    material:wind.animate(new T.MeshLambertNodeMaterial({side:T.DoubleSide,vertexColors:true}),'shrub')
  }];
  const meshes=parts.map(({geometry,material})=>{
    const mesh=new T.InstancedMesh(geometry,material,budget);
    mesh.castShadow=profile.shadowMapSize>0;
    mesh.receiveShadow=true;mesh.frustumCulled=false;
    scene.add(mesh);
    return mesh;
  });
  let lastX=Infinity,lastZ=Infinity;
  const temp=new T.Object3D(),tint=new T.Color();
  return camera=>{
    if(Math.hypot(lastX-camera.x,lastZ-camera.z)<6)return;
    lastX=camera.x;lastZ=camera.z;
    const near=[];
    for(let a=-3;a<=3;a++)for(let b=-3;b<=3;b++){
      for(const plant of bins.get(key(lastX+32*a,lastZ+32*b))??[]){
        plant.distance=Math.hypot(plant.x-lastX,plant.z-lastZ);
        if(plant.distance<89)near.push(plant);
      }
    }
    near.sort((a,b)=>a.distance-b.distance);
    const count=Math.min(near.length,budget);
    for(let i=0;i<count;i++){
      const {x,z,h,lift,width,yaw,tone}=near[i];
      temp.position.set(x,ground(x,z)-.09+lift,z);temp.rotation.y=yaw;
      temp.scale.set(1.26*width,h*1.12,1.22*width);temp.updateMatrix();
      for(const mesh of meshes){mesh.setMatrixAt(i,temp.matrix);mesh.setColorAt(i,tint.setScalar(tone));}
    }
    for(const mesh of meshes){
      mesh.count=count;
      mesh.instanceMatrix.needsUpdate=true;
      if(mesh.instanceColor)mesh.instanceColor.needsUpdate=true;
    }
  };
}
