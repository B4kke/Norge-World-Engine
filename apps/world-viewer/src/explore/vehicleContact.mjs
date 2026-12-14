// Horizontal contact primitives; axes are in render-local metres (X/Z).
export const box = (x,z,yaw,halfLength,halfWidth) => ({
  x,z, fx:Math.sin(yaw), fz:-Math.cos(yaw), halfLength,halfWidth,
});

// Separating axis theorem. Normal points from the other body to the player.
export function overlap(a,b){
  const dx=a.x-b.x, dz=a.z-b.z;
  let best=null;
  for(const [nx,nz] of [[a.fx,a.fz],[-a.fz,a.fx],[b.fx,b.fz],[-b.fz,b.fx]]){
    const gap=dx*nx+dz*nz;
    const span=(p)=>p.halfLength*Math.abs(p.fx*nx+p.fz*nz)+p.halfWidth*Math.abs(-p.fz*nx+p.fx*nz);
    const depth=span(a)+span(b)-Math.abs(gap);
    if(depth<=0)return null;
    if(!best||depth<best.depth){
      const side=gap<0?-1:1;
      best={nx:nx*side,nz:nz*side,depth};
    }
  }
  return best;
}

// Sample the swept path (including rotation), then refine first contact.
export function sweep(from,to,extent,contact){
  const move=Math.hypot(to.x-from.x,to.z-from.z)+extent*Math.abs(to.yaw-from.yaw);
  const steps=Math.max(1,Math.ceil(move/.18));
  const at=t=>({x:from.x+(to.x-from.x)*t,z:from.z+(to.z-from.z)*t,yaw:from.yaw+(to.yaw-from.yaw)*t});
  let safe=0;
  const initial=contact(from);
  for(let i=1;i<=steps;i++){
    let hit=i/steps;
    const info=contact(at(hit));
    if(!info || (initial && info.id===initial.id && info.depth<initial.depth-1e-6)){
      safe=hit;
      continue;
    }
    for(let j=0;j<8;j++){
      const mid=(safe+hit)/2;
      if(contact(at(mid)))hit=mid;else safe=mid;
    }
    return {pose:at(safe),contact:contact(at(hit))??info};
  }
  return {pose:to,contact:null};
}

export function impact(vx,vz,{nx,nz,vx:otherX=0,vz:otherZ=0},restitution=.12){
  const vn=(vx-otherX)*nx+(vz-otherZ)*nz;
  if(vn>=0)return {vx,vz};
  const bounce=Math.abs(vn)>.85?restitution:0;
  const j=-(1+bounce)*vn;
  return {vx:vx+j*nx,vz:vz+j*nz};
}
