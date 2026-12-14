// Photo study at Smedstuvegen 2. Metres from the centre of the glazed bay,
// positive u toward the recessed door, positive v toward the street.
const scale=Math.hypot(5.96,5.26),c=5.96/scale,s=5.26/scale;
export const schoolPoint=(u,v)=>[400.76+c*u-s*v,-166.23-s*u-c*v];
const paths=[[4.38,-3.1,9.7,5.4],[5.1,5.4,8.27,11.57]];
export function schoolPaved(x,z){
  const a=x-400.76,b=z+166.23;
  const u=c*a-s*b,v=-s*a-c*b;
  // Extend by 12 cm at the end caps as well as the sides. A point
  // transformed from UTM can be just outside the first station.
  if(u>=verge[0][0]-.12&&u<=verge.at(-1)[0]+.12){
    for(let i=1;i<verge.length;i++){
      if(u>verge[i][0]&&i<verge.length-1)continue;
      const [l,a,b]=verge[i-1],[r,c,d]=verge[i],t=Math.max(0,Math.min(1,(u-l)/(r-l)));
      if(v>=a+(c-a)*t-.12&&v<=b+(d-b)*t+.12)return true;
      break;
    }
  }
  return paths.some(([l,t,r,d])=>u>l&&u<r&&v>t&&v<d);
}
export function schoolAccess(){
  const rectangles=paths.flatMap(([l,t,r,d])=>[[l,t],[r,t],[r,d],[l,t],[r,d],[l,d]]);
  return rectangles.concat(infill()).flatMap(([u,v])=>schoolPoint(u,v).map(m=>100*(m+500)));
}
export function schoolPlanting(origin,patches){
  const add=(u,v,h)=>{
    const [x,z]=schoolPoint(u,v);
    patches.push([origin[0]+x,origin[1]-z,h]);
  };
  for(let i=0;i<11;i++)add(-5.12-.38*i,-2.35+.48*Math.sin(i*2.5),1.31+.31*Math.cos(i*3));
  for(let i=0;i<33;i++)add(-12-.66*i,-25+.4*i,1.19+.29*Math.sin(i*4.1));
  for(let i=0;i<24;i++)add(9.8+.79*i,-31.2-.2*Math.sin(i),.87+.21*Math.cos(i*2.6));
}
export function schoolDetails(ground,beam){
  const yaw=Math.atan2(-s,-c);
  function box(u,v,z,w,d,h,col){
    const [x,b]=schoolPoint(u,v);
    beam(x,ground(x,b)+z,b,w,h,d,yaw,col);
  }
  // Electrical cabinet beside the vestibule and the drain below its outer lip.
  box(5.78,-1.65,.084,2.74,.23,.041,0x3d3f3c);
  for(let i=0;i<34;i++)box(4.46+.08*i,-1.65,.11,.021,.23,.012,0x818383);
  for(let i=0;i<5;i++)box(4.38,i+.38,.073,.14,.992,.155,0x9b9b90);
  // Pale cabinet and plinth outside the side door, facing the street.
  box(8.6,-.72,.87,.91,.53,1.74,0xdeddd4);
  box(8.6,-.72,1.76,.96,.58,.055,0x939a99);
  box(8.6,-.443,.92,.016,.018,1.51,0x898987);
  box(8.6,-.44,.16,.91,.032,.18,0x62686a);
}

// Match the visible kerb to the gap between the two compiled asphalt strips.
// Coordinates are station (u) and transverse offsets (v), all in metres.
const verge=[
  [-1.8,22.3,23.12],[0,20.15,21.04],[2,17.81,18.78],[4,15.47,16.53],
  [6,13.14,14.28],[8,10.8,12.03],[10,8.43,9.7],[12,6.03,7.28],
  [14,3.52,4.86],[16,1.08,2.5]
];
export function schoolKerb(origin){
  const points=verge.filter(([u])=>u<=12).map(([u,,v])=>{
    const [x,z]=schoolPoint(u,v-.08);
    return [origin[0]+x,origin[1]-z];
  });
  return {source_type_id:9,properties:{Materialtype:'Granitt'},points};
}
function infill(){
  const surface=[];
  for(let i=1;i<verge.length;i++){
    const [a,b,c]=verge[i-1],[d,e,f]=verge[i];
    const p=[a,b-.1],q=[a,c+.035],r=[d,f+.035],s=[d,e-.1];
    surface.push(p,q,r,p,r,s);
  }
  return surface;
}

// The grate in the reference photo is on the carriageway side. Align to
// the estimated granite run, sampling the road slope along both axes.
export function placeGully(mesh,ground){
  const [x,z]=schoolPoint(3.2,17.96);
  const [a,b]=schoolPoint(4.2,16.83);
  const yaw=Math.atan2(z-b,a-x),dx=Math.cos(yaw),dz=-Math.sin(yaw);
  const slope=(i,j)=>Math.atan2(ground(x+i*.24,z+j*.24)-ground(x-i*.24,z-j*.24),.48);
  mesh.position.set(x,ground(x,z)+.066,z);
  mesh.rotation.set(-slope(-dz,dx),yaw,slope(dx,dz),'YXZ');
  mesh.traverse(o=>{if(o.isMesh)o.receiveShadow=true;});
}
