import { curbLayout } from './streetAlignment.mjs';
import * as T from 'three/webgpu';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mx_noise_float, positionWorld } from 'three/tsl';

// Source lines or explicitly estimated offsets. Cross sections and joints are visual estimates.
export function curbs(scene,features,origin,ground){
  const blocks=[],tmp=new T.Object3D(),seen=new Set();
  for(const f of curbLayout(features)){
    if(f.source_type_id!==9||!f.points)continue;
    const color={Granitt:0xb8b9b5,Betong:0xaaa79e,Asfalt:0x555556}[f.properties.Materialtype]??0x999993;
    for(let i=1;i<f.points.length;i++){
      const [a,b]=f.points[i-1],[c,d]=f.points[i];
      const key=[[a,b],[c,d]].sort().join('/');
      if(seen.has(key))continue;
      seen.add(key);
      const n=Math.max(1,Math.round(Math.hypot(c-a,d-b)));
      const dx=(c-a)/n,dz=(b-d)/n,len=Math.hypot(dx,dz);
      if(len<.02)continue;
      for(let j=0;j<n;j++){
        const x=a-origin[0]+dx*j,z=origin[1]-b+dz*j;
        const y=ground(x,z),end=ground(x+dx,z+dz);
        tmp.position.set(x+dx/2,(y+end)/2+.068,z+dz/2);
        tmp.rotation.set(0,Math.atan2(-dz,dx),Math.atan2(end-y,len),'YXZ');
        tmp.scale.x=Math.hypot(len,end-y)-.005;
        tmp.updateMatrix();
        blocks.push([tmp.matrix.clone(),new T.Color(color).multiplyScalar(.92+.08*Math.sin(x*7+z*19))]);
      }
    }
  }
  const mat=new T.MeshStandardNodeMaterial({roughness:.84});
  mat.colorNode=mx_noise_float(positionWorld.mul(84)).mul(.49).add(mx_noise_float(positionWorld.mul(2.8)).mul(.21)).add(.71);
  const mesh=new T.InstancedMesh(new RoundedBoxGeometry(1,.19,.17,1,.012),mat,blocks.length);
  blocks.forEach(([matrix,tint],i)=>{mesh.setMatrixAt(i,matrix);mesh.setColorAt(i,tint);});
  mesh.castShadow=mesh.receiveShadow=true;
  scene.add(mesh);
  return blocks.length;
}
