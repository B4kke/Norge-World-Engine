import {segmentSpeed} from './nvdbSpeed.mjs';
import {segmentSurface} from './nvdbSurface.mjs';

export function route(points){
  const line=[points[0]],lengths=[0];
  for(const p of points.slice(1)){
    const q=line.at(-1),d=Math.hypot(q[0]-p[0],q[1]-p[1]);
    if(d<.005)continue;
    line.push(p);lengths.push(lengths.at(-1)+d);
  }
  const length=lengths.at(-1);
  function segmentAt(m){
    if(m<=0)return 1;
    if(m>=length)return line.length-1;
    let i=1;while(lengths[i]<m)i++;return i;
  }
  function at(m){
    if(m<=0)return line[0];
    if(m>=length)return line.at(-1);
    let i=1;
    while(lengths[i]<m)i++;
    const t=(m-lengths[i-1])/(lengths[i]-lengths[i-1]);
    return line[i].slice(0,3).map((v,k)=>line[i-1][k]*(1-t)+t*v);
  }
  function pose(m,offset=0,span=1.6){
    const [a,b]=at(m-span),[c,d]=at(m+span);
    const [x,z,lane=0]=at(m),yaw=Math.atan2(c-a,b-d);
    return {x:x+(offset+lane)*Math.cos(yaw),z:z+(offset+lane)*Math.sin(yaw),yaw};
  }
  const ringIndices=line.map((p,i)=>p[5]==='ring'?i:-1).filter(i=>i>=0);
  const ring=ringIndices.length>1?{entry:lengths[Math.max(0,ringIndices[0]-1)],exit:lengths[Math.min(line.length-1,ringIndices.at(-1)+1)],arc: ringIndices.map(i=>line[i].slice(0,2))}:null;
  const junctions=line.flatMap((p,i)=>p[8]!=null?[{id:p[8],m:lengths[i],x:p[0],z:p[1]}]:[]);
  return {length,pose,ring,junctions,points:line,advisorySpeed(m){const i=segmentAt(m);return (line[i]?.[9]===true?(line[i]?.[7]??Infinity):Math.min(line[i-1]?.[7]??Infinity,line[i]?.[7]??Infinity))/3.6;},surface(m){const i=segmentAt(m);return line[i]?.[9]===true?segmentSurface(line[i],line[i]):segmentSurface(line[i-1],line[i]);},speedLimit(m){const i=segmentAt(m);return line[i]?.[9]===true?segmentSpeed(line[i],line[i]):segmentSpeed(line[i-1],line[i]);}};
}

