// OSM 591392897 east edge, local X east and Z south. U increases northwards.
// Limits are estimates based on the distance to the mapped cycle path.
const x0=161.291,z0=-46.6;
const angle=Math.atan2(31.539,18.275),c=Math.cos(angle),s=Math.sin(angle);
export const plazaPoint=(u,d)=>[x0+u*c+d*s,z0-u*s+d*c];
const slabs=[[-8,37,-.3,7.8],[37,43,-10,7.8],[-38,-8,-.45,7.8]];
export function plazaPaved(x,z){
  if(x<139||x>196||z< -92||z> -8)return false;
  const a=x-x0,b=z-z0,u=c*a-s*b,d=s*a+c*b;
  return slabs.some(([l,r,n,f])=>u>=l&&u<=r&&d>=n&&d<=f);
}
export function plazaSurface(){
  return slabs.flatMap(([a,b,c,d])=>[[a,c],[a,d],[b,d],[a,c],[b,d],[b,c]]
    .flatMap(p=>plazaPoint(...p).map(v=>(500+v)*100)));
}
export function plazaObstacles([e,n]){
  return [[3.65,16.15],[20.275,29.525]].map(([l,r])=>({
    polygon:[[l,0],[r,0],[r,6],[l,6],[l,0]].map(p=>{
      const [x,z]=plazaPoint(...p);return [e+x,n-z];
    })
  }));
}

// Match the REMA shop's local axes and the canopy of the Torg terminal.
// Keep the hall landing level, taper the surrounding apron to the DTM.
export function pad(x,z,angle,l,r,n,f){
  const c=Math.cos(angle),s=Math.sin(angle);
  const point=(u,d)=>[x+c*u-s*d,z+s*u+c*d];
  const local=(a,b)=>[(a-x)*c+(b-z)*s,(b-z)*c-(a-x)*s];
  return {angle,point,local,
    contains(a,b){
      const u=(a-x)*c+(b-z)*s,d=(b-z)*c-(a-x)*s;
      return u>=l&&u<=r&&d>=n&&d<=f;
    },
    surface:[[l,n],[l,f],[r,f],[l,n],[r,f],[r,n]].flatMap(p=>point(...p).map(v=>(500+v)*100))
  };
}
export const rema=pad(90.784,-207.594,Math.atan2(.2588,.9659),-18,24,32.5,53.5);
// Approximate apron extension toward mapped OSM bus station node 6373567073\n// (EPSG:25832 611547.73, 6677587.15); platform outline needs surveyed QA.\nexport const terminal=pad(66.685,-82.251,Math.atan2(.2619,.9659),-23,9,-17,16);
export const retailPaved=(x,z)=>plazaPaved(x,z)||rema.contains(x,z)||terminal.contains(x,z);
export const remaBays=Array.from({length:15},(_,i)=>[
  ...rema.point(-16.1+i*2.6,39.5),rema.angle,[1,3,4,8,12,14].includes(i)?i*7+2:-1,1.3
]);
