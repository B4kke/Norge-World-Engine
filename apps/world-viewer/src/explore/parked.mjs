import {remaBays} from './westPlaza.mjs';
import { kiwiBays } from './teiealleen.mjs';
import * as T from 'three/webgpu';
import {cars} from './car.mjs';
import layout from './parking.json' with {type:'json'};

// Rows are estimated inside compiled lots. They belong to the local scene.
export function parking(scene,ground,origin,fleet,profile){
  const {templates,paints,shade}=fleet;
  const obstacles=[],entries=[],lines=[],seen=new Set();
  const tmp=new T.Object3D();
  for(const [x,z,angle,index,half=1.34] of layout.bays.concat(kiwiBays(),remaBays)){
    const c=Math.cos(angle),s=Math.sin(angle);
    const pos=(u,v)=>[x+c*u-s*v,z+s*u+c*v];
    const h=(u,v)=>ground(...pos(u,v));
    for(const side of [-half,half]){
      const [a,b]=pos(side,0),key=Math.round(a*10)+':'+Math.round(b*10);
      if(seen.has(key))continue;
      seen.add(key);
      for(let i=-5;i<=5;i++){
        const v=i*.44;
        for(const [du,dv] of [[-.042,-.22],[-.042,.22],[.042,.22],[-.042,-.22],[.042,.22],[.042,-.22]]){
          const [px,pz]=pos(side+du,v+dv);
          lines.push(px,ground(px,pz)+.065,pz);
        }
      }
    }
    if(index<0)continue;
    const pitch=-Math.atan2(h(0,1.4)-h(0,-1.4),2.8);
    const roll=Math.atan2(h(.85,0)-h(-.85,0),1.7);
    if(Math.hypot(pitch,roll)>.175)continue;
    tmp.position.set(x,(h(0,1.4)+h(0,-1.4))/2+.059,z);
    tmp.rotation.set(pitch,-angle,roll,'YXZ');
    tmp.rotateY((index%3===0?Math.PI:0)+Math.sin(x)*.026);
    tmp.updateMatrix();
    const polygon=[[-1,-2.35],[1,-2.35],[1,2.35],[-1,2.35]].map(([u,v])=>{
      const [px,pz]=pos(u,v);
      return [origin[0]+px,origin[1]-pz];
    });
    obstacles.push({polygon});
    entries.push({x,z,matrix:tmp.matrix.clone(),id:cars[index%cars.length],index});
  }
  const stripes=new T.BufferGeometry();
  stripes.setAttribute('position',new T.Float32BufferAttribute(lines,3));
  stripes.computeVertexNormals();
  const paint=new T.Mesh(stripes,new T.MeshStandardMaterial({color:0xb9b8ad,roughness:.95,polygonOffset:true,polygonOffsetFactor:-1}));
  paint.receiveShadow=true;
  scene.add(paint);

  // Reuse the traffic meshes. Draw by model and material, independent of occupancy.
  const groups=new Map(),shadowGeom=new T.PlaneGeometry(3.4,6.55).rotateX(-Math.PI/2).translate(0,.025,0);
  const identity=new T.Matrix4();
  for(const id of cars){
    const template=templates.get(id+'-road'),parts=[];
    const slots=entries.filter(p=>p.id===id);
    function batch(geometry,material,local,body=false){
      const mesh=new T.InstancedMesh(geometry,material,slots.length);
      mesh.receiveShadow=true;
      mesh.castShadow=profile.shadowMapSize>0&&!material.transparent;
      mesh.frustumCulled=false;
      mesh.count=0;
      scene.add(mesh);
      parts.push({mesh,local,body});
    }
    template.updateMatrixWorld(true);
    template.traverse(o=>{
      if(!o.isMesh)return;
      const body=o.material.name==='Bodywork';
      const mat=body?o.material.clone():o.material;
      if(body)mat.color.setScalar(1);
      batch(o.geometry,mat,o.matrixWorld,body);
    });
    batch(shadowGeom,shade,identity);
    groups.set(id,{parts,slots});
  }
  const color=new T.Color(),matrix=new T.Matrix4();
  // Keep the nearest cars at full detail. Reuse a bounded number of bodies
  // per model, with a small distance bias to keep the same car on ties.
  const pool=new Map(),limit=profile.compact?1:2;
  const detailed=new Set();
  function closeCars(camera){
    const candidates=[];
    for(const p of entries){
      const e=p.matrix.elements,d=Math.hypot(camera.x-p.x,camera.z-p.z,camera.y-e[13]);
      const rank=d-(detailed.has(p)?3:0);
      if(rank<21)candidates.push({p,rank});
    }
    candidates.sort((a,b)=>a.rank-b.rank);
    detailed.clear();
    for(const car of pool.values())car.visible=false;
    const counts=new Map();
    for(const {p} of candidates){
      if(detailed.size===limit*3)break;
      const n=counts.get(p.id)??0;
      if(n>=limit)continue;
      counts.set(p.id,n+1);
      const key=p.id+n;
      if(!pool.has(key)){
        const model=fleet.create(p.id,40+cars.indexOf(p.id)*limit+n);
        model.pose(0,0,0,false);
        model.car.matrixAutoUpdate=false;
        pool.set(key,model.car);scene.add(model.car);
      }
      const car=pool.get(key);
      car.visible=true;
      car.matrix.copy(p.matrix);
      car.matrixWorldNeedsUpdate=true;
      if(car.userData.paintIndex!==p.index){
        car.traverse(o=>{
          if(o.isMesh&&/^(Paint_|Bodywork)/.test(o.material.name))o.material.color.setHex(paints[p.index%paints.length]);
        });
        car.userData.paintIndex=p.index;
      }
      detailed.add(p);
    }
  }
  let last=null;
  const radius=profile.compact?135:280;
  return {obstacles,update(camera){
    if(last&&last.distanceToSquared(camera)<9)return;
    last=camera.clone();
    closeCars(camera);
    for(const {parts,slots} of groups.values()){
      const visible=slots.filter(p=>!detailed.has(p)&&Math.hypot(camera.x-p.x,camera.z-p.z)<radius+camera.y*.85);
      for(const {mesh,local,body} of parts){
        mesh.count=0;
        for(const p of visible){
          if(body)mesh.setColorAt(mesh.count,color.setHex(paints[p.index%paints.length]));
          mesh.setMatrixAt(mesh.count++,matrix.multiplyMatrices(p.matrix,local));
        }
        mesh.instanceMatrix.needsUpdate=true;
        if(mesh.instanceColor)mesh.instanceColor.needsUpdate=true;
      }
    }
  }};
}
