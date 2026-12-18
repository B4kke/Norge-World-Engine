// Northeast doorway in the local east/south frame of OSM way 617877896.
// "right" is viewer-right when looking in from the car park.
const length=Math.hypot(1,.274);
const c=1/length,s=.274/length;
export const torgPoint=(right,out)=>[166.03-c*right+s*out,-145.94-s*right-c*out];
export function torgPaved(x,z){
  const a=x-166.03,b=z+145.94;
  const u=-a*c-b*s,d=a*s-b*c;
  return u>=-6.45&&u<=13.6&&d>-.14&&d<7.5;
}
export function torgObstacles(origin){
  const edges=[[-3.54,3.54,-.24,1.01],[-2.33,-1.36,1.8,4.19],[1.36,2.33,1.8,4.19]];
  for(const side of [-1,1])edges.push([side*2.72-.34,side*2.72+.34,3.43,3.61]);
  return edges.map(([a,b,c,d])=>({polygon:[[a,c],[b,c],[b,d],[a,d]].map(([i,j])=>{
    const [x,z]=torgPoint(i,j);return [origin[0]+x,origin[1]-z];
  })}));
}
export async function torgEntry(scene,loader,checked,ground,beam){
  const bytes=await checked('/assets/landmarks/torg_entry.glb','2946e172312c61a2dfce4bff2c68bb10c116d875ba4e30fdff69788640cdc327');
  const {scene:entry}=await loader.parseAsync(bytes,'');
  const [x,z]=torgPoint(0,0);
  const threshold=ground(...torgPoint(0,1))+.099;
  const yaw=Math.atan2(s,-c);
  entry.position.set(x,threshold,z);
  entry.rotation.y=yaw;
  entry.traverse(o=>{
    if(!o.isMesh)return;
    const m=o.material;
    if(m.name==='Skyvedør'){
      m.transparent=true;m.opacity=.37;m.depthWrite=false;
      m.envMapIntensity=1.83;
    }
    o.castShadow=!m.transparent;
    o.receiveShadow=true;
  });
  scene.add(entry);
  // Near the doorway retain a flat landing, then follow the surface into
  // the parking lot. Keep the running bond and a full-width edging course.
  const tones=[0x89867d,0x96938c,0x8e8c86,0x878580,0x908e88,0x939087];
  for(let row=0;row<30;row++){
    const d=.25*row+.125;
    const stagger=row%2===1&&row!==29;
    for(let i=0;i<50+Number(stagger);i++){
      const half=stagger&&(i===0||i===50);
      const u=half?(i===0?-6.3:13.5):-6.4+.4*(i+(stagger?0:.5));
      const [a,b]=torgPoint(u,d);
      const blend=Math.max(0,Math.min(1,Math.max((Math.abs(u)-3)*.53,(d-4.3)*.39)));
      const top=threshold+(ground(a,b)+.086-threshold)*blend;
      const border=i===0||i===(stagger?50:49)||row===29;
      const col=border?0x575857:tones[Math.floor(3+2.98*Math.sin(i*517+row*23+i*row*17))];
      beam(a,top-.085,b,half?.195:.395,.168,.245,yaw,col);
    }
  }
}
