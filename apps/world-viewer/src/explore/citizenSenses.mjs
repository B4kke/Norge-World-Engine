// Planar obstacle proxy, not a mesh/eye-height raycast. Motion safety is separate.
export function visualContact(pose,target,blocked,range=35,fov=2.45){
  const dx=target.x-pose.x,dz=target.z-pose.z,d=Math.hypot(dx,dz);
  if(!Number.isFinite(d)||d>range)return false;
  if(d>.8&&Number.isFinite(pose.yaw)){
    const a=Math.atan2(dx,-dz)-pose.yaw;
    if(Math.abs(Math.atan2(Math.sin(a),Math.cos(a)))>fov/2)return false;
  }
  const steps=Math.min(48,Math.ceil(d/.75));
  for(let i=1;i<steps;i++){
    const t=i/steps;
    if(blocked?.(pose.x+dx*t,pose.z+dz*t,.05))return false;
  }
  return true;
}
// Approximate audibility of explicit simulation events, not captured audio.
export function audibleContact(pose,event,blocked){
  const d=Math.hypot(event.x-pose.x,event.z-pose.z);
  if(!Number.isFinite(d)||!Number.isFinite(event.range)||event.range<=0)return false;
  const occluded=blocked?.((event.x+pose.x)/2,(event.z+pose.z)/2,.05);
  return d<=Math.min(35,event.range)*(occluded?.4:1);
}
export function vehicleSound(c){
  const speed=Math.hypot(c.vx??0,c.vz??0);
  if(!Number.isFinite(speed)||speed<2)return null;
  return {id:String(c.id??'vehicle'),x:c.x,z:c.z,range:Math.min(25,5+speed*1.4)};
}
