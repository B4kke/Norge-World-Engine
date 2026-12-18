import * as T from 'three/webgpu';
import { makeRand } from './natureMeshes.mjs';

// Cells only control residency. A cached point keeps its world-space root,
// tint and individual fade range, even when another cell becomes resident.
const size=6;
export function grassLayout(profile){
  const r=profile.grassRadius;
  return [
    {reach:r,count:4*profile.grassPerCell},
    {reach:r*2.25,count:Math.ceil(profile.grassPerCell*.42)}
  ].map(layer=>{
    const span=Math.ceil((layer.reach+.6)/size);
    return {...layer,span,capacity:layer.count*(2*span+1)**2};
  });
}

export function grassField(meshes,layout,ground,mask){
  for(const mesh of meshes){
    mesh.instanceColor=new T.InstancedBufferAttribute(new Float32Array(mesh.instanceMatrix.count*3),3);
    mesh.instanceColor.setUsage(T.DynamicDrawUsage);
    const attr=new T.InstancedBufferAttribute(new Float32Array(mesh.instanceMatrix.count*2),2);
    mesh.geometry.setAttribute('tuft',attr.setUsage(T.DynamicDrawUsage));
    mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
  }
  const layers=layout.map(l=>({...l,cache:new Map()}));
  const matrix=new T.Matrix4();
  function scatter(a,b,level,layer){
    const rand=makeRand(Math.imul(a,73856093)^Math.imul(b,19349663)^((level+1)*96557));
    // Sort by draw distance once. On a cell crossing we can copy a
    // contiguous prefix without recomputing transforms or colours.
    const transforms=new Float32Array(layer.count*16);
    const colors=new Float32Array(layer.count*3);
    const tufts=new Float32Array(layer.count*2);
    let count=0;
    for(let j=0;j<layer.count;j++){
      const fraction=1-(j+rand())/layer.count;
      const reach=layer.reach*(level?.63+.37*fraction:.34+.66*fraction**2);
      const x=(a+rand())*size,z=(b+rand())*size;
      if(Math.max(Math.abs(x),Math.abs(z))>1499||!mask.grass(x,z))continue;
      const patch=.5+.25*Math.sin(.71*x+.42*z)+.25*Math.cos(z*.84-x*.29);
      // The central pavements are bordered by short, mown lawns.
      const urban=Math.max(Math.abs(x),Math.abs(z))<480;
      const h=(level?1.86:1)*(.068+.104*rand())*(.71+.63*patch)*(urban?.82:1.27);
      const tone=mask(x,z)*(.68+.2*patch+.15*rand());
      const width=level?h*1.78:.37,depth=level?1:.37;
      const yaw=rand()*Math.PI,c=Math.cos(yaw),s=Math.sin(yaw);
      matrix.set(c*width,0,s*depth,x, 0,h,0,ground(x,z)-.015+(level?h/2:0), -s*width,0,c*depth,z, 0,0,0,1);
      matrix.toArray(transforms,count*16);
      colors[count*3]=level?.55*tone:tone;
      colors[count*3+1]=level?.63*tone:tone;
      colors[count*3+2]=level?.6*tone:tone;
      tufts[count*2]=h;tufts[count*2+1]=reach;
      count++;
    }
    return {transforms,colors,tufts,count};
  }
  let lastX,lastZ,lastView;
  return (camera,view)=>{
    const cx=Math.floor(camera.x/size),cz=Math.floor(camera.z/size);
    if(cx===lastX&&cz===lastZ&&view===lastView)return;
    lastView=view;
    lastX=cx;lastZ=cz;
    for(const mesh of meshes)mesh.count=0;
    layers.forEach((layer,level)=>{
      const {span,cache}=layer;
      const next=new Map();
      for(let a=cx-span;a<=cx+span;a++)for(let b=cz-span;b<=cz+span;b++){
        // Minimum separation of the camera cell and the sample cell.
        // Include horizontal vertex displacement beyond the root.
        const dx=Math.max(0,Math.abs(a-cx)-1)*size,dz=Math.max(0,Math.abs(b-cz)-1)*size;
        const lower=Math.sqrt(dx*dx+dz*dz)-.6;
        if(lower>layer.reach)continue;
        const key=a*4096+b;
        if(view&&!view.contains((a-cx)*size,(b-cz)*size,11)){
          if(cache.has(key))next.set(key,cache.get(key));
          continue;
        }
        const cell=cache.get(key)??scatter(a,b,level,layer);
        next.set(key,cell);
        const {transforms,colors,tufts,count}=cell;
        let lo=0,hi=count;
        while(lo<hi){
          const mid=(lo+hi)>>1;
          if(tufts[mid*2+1]>=lower)lo=mid+1;
          else hi=mid;
        }
        if(!lo)continue;
        const mesh=meshes[level],i=mesh.count;
        mesh.instanceMatrix.array.set(transforms.subarray(0,lo*16),i*16);
        mesh.instanceColor.array.set(colors.subarray(0,lo*3),i*3);
        mesh.geometry.attributes.tuft.array.set(tufts.subarray(0,lo*2),i*2);
        mesh.count+=lo;
      }
      layer.cache=next;
    });
    for(const mesh of meshes){
      for(const attr of [mesh.geometry.attributes.tuft,mesh.instanceMatrix,mesh.instanceColor]){
        if(!attr||!mesh.count)continue;
        attr.clearUpdateRanges();
        attr.addUpdateRange(0,mesh.count*attr.itemSize);
        attr.needsUpdate=true;
      }
    }
  };
}
