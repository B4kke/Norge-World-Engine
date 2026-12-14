import * as T from 'three/webgpu';

export function rainFraction(value) {
  const percent=Number(value);
  return Number.isFinite(percent)?Math.min(1,Math.max(0,percent/100)):0;
}

// Recycle a volume around the viewer. Keep drops world-locked when the camera moves.
export function precipitation(scene,compact) {
  const count=compact?2200:4800;
  const points=new Float32Array(count*6);
  const geometry=new T.BufferGeometry();
  const position=new T.BufferAttribute(points,3).setUsage(T.DynamicDrawUsage);
  geometry.setAttribute('position',position);
  const material=new T.LineBasicMaterial({color:0xc9dbee,transparent:true,depthWrite:false});
  const drops=new T.LineSegments(geometry,material);
  drops.frustumCulled=false;
  scene.add(drops);
  const wrap=(x,center,range)=>x-range*Math.round((x-center)/range);
  for(let i=0;i<points.length;i++)points[i]=Math.random()*120;
  return (camera,dt,rain,wind,mask,ground,wet)=>{
    const groundY=ground(camera.x,camera.z);
    mask.wet(wet,groundY,camera.y-groundY,rain);
    drops.visible=rain>0;
    if(!drops.visible)return;
    const active=Math.floor(count*rain);
    geometry.setDrawRange(0,active*2);
    material.opacity=.13+.17*rain;
    const vx=wind*.54,vz=wind*.31;
    for(let i=0;i<active*6;i+=6){
      const vy=6+(i%17)*.21;
      const shutter=.016+(i%7)*.002;
      points[i]=wrap(points[i]+dt*vx,camera.x,22);
      points[i+1]=wrap(points[i+1]-dt*vy,camera.y,15);
      points[i+2]=wrap(points[i+2]+dt*vz,camera.z,22);
      points[i+3]=points[i]-vx*shutter;
      points[i+4]=points[i+1]+vy*shutter;
      points[i+5]=points[i+2]-vz*shutter;
    }
    position.needsUpdate=true;
  };
}
