import * as T from 'three/webgpu';

// Share surface vertices and normals. Each triangle belongs to exactly one
// index list, including those straddling an edge. No independent re-draping.
export function surfaceChunks(mesh,size=320){
  const source=mesh.geometry,index=source.index.array,p=source.attributes.position;
  const batches=new Map();
  for(let i=0;i<index.length;i+=3){
    const v=index[i],key=Math.floor(p.getX(v)/size)*64+Math.floor(p.getZ(v)/size);
    if(!batches.has(key))batches.set(key,[]);
    batches.get(key).push(v,index[i+1],index[i+2]);
  }
  const point=new T.Vector3();
  return Array.from(batches.values(),ids=>{
    const g=new T.BufferGeometry();
    for(const [k,v] of Object.entries(source.attributes))g.setAttribute(k,v);
    g.setIndex(ids);
    g.boundingBox=new T.Box3();
    for(const i of ids)g.boundingBox.expandByPoint(point.fromBufferAttribute(p,i));
    g.boundingSphere=g.boundingBox.getBoundingSphere(new T.Sphere());
    const part=new T.Mesh(g,mesh.material);
    part.receiveShadow=mesh.receiveShadow;
    return part;
  });
}
// Horizontal sector with a padded angular interval. No near-tree or
// shadow caster is dropped, including during a sharp turn.
export function sector(camera,previous){
  const dir=camera.getWorldDirection(new T.Vector3()),yaw=Math.atan2(dir.x,-dir.z);
  const angle=Math.round(yaw*12)/12;
  const fov=Math.atan(Math.tan(camera.fov*Math.PI/360)*camera.aspect);
  const pitch=Math.asin(Math.min(1,Math.abs(dir.y)));
  const half=fov+.15+pitch;
  if(previous?.angle===angle&&previous.half===half)return previous;
  const dx=Math.sin(angle),dz=-Math.cos(angle),cos=Math.cos(half);
  return {angle,half,contains(x,z,r){
    return half>=Math.PI/2||x*dx+z*dz+r>=Math.sqrt(x*x+z*z)*cos;
  }};
}
