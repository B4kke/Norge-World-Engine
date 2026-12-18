export const widths=Object.freeze([50,100,250,500]);
export const points=Object.freeze({sentrum:[611500,6677500],ramstad:[610778,6671070]});
const bounds=[[-300000,6000000],[1500000,8100000]];
export function validCenter(center){
  return Array.isArray(center)&&center.length===2&&center.every((v,i)=>Number.isFinite(v)&&v>=bounds[0][i]&&v<=bounds[1][i]);
}
export function positionFromSearch(params){
  const keys=['fkbE','fkbN','fkbM'];
  if(!keys.every(k=>params.has(k)&&params.get(k).trim()))return null;
  const values=keys.map(k=>Number(params.get(k))),center=values.slice(0,2),size=values[2];
  return validCenter(center)&&widths.includes(size)?{center,size}:null;
}
export function pointAt(center,size,x,y){
  return [center[0]+size*(x-.5),center[1]+size*(.5-y)];
}
export function pixelAt(center,size,[e,n]){
  return [(e-center[0])/size+.5,.5-(n-center[1])/size];
}
export function distanceBetween(a,b){
  const deltaE=b[0]-a[0],deltaN=b[1]-a[1];
  return {deltaE,deltaN,meters:Math.hypot(deltaE,deltaN)};
}
export function boundingBox(center,size){
  const a=pointAt(center,size,0,1),b=pointAt(center,size,1,0);
  return [...a,...b];
}
