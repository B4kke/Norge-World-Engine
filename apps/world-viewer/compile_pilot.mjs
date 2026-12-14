import fs from 'node:fs';
import {createHash} from 'node:crypto';
const world='../../engine/world/nannestad/',p='./public/nannestad-preview-1/';
function read(path,hash){
  const b=fs.readFileSync(path);
  if(hash&&createHash('sha256').update(b).digest('hex')!==hash)throw Error(path);
  return JSON.parse(b);
}
const m=read(p+'manifest.json'),source=[m.roads.artifact_sha256,read(world+'ring.sha256.json').json];
const core=read(p+m.roads.compiled_path,source[0]),ring=read(world+'ring.json',source[1]);
const points=[];
for(const [paths,ids] of [[core.paths,[5,6,55,-105,-104,-103,-102,-101,-88,-233,-96]],
  [ring.paths,[-135,-122,-119,-110,-108,-106,-101,-93,-72,-64,-42,-41]]]){
  for(const i of ids){
    let a=paths[Math.abs(i)].points.map(([x,y])=>[+(x-611500).toFixed(3),+(6677500-y).toFixed(3)]);
    if(i<0)a.reverse();
    if(i===-88)a=a.slice(0,5);
    if(points.length&&Math.hypot(...a[0].map((x,k)=>x-points.at(-1)[k]))>.05)throw Error('Brudd ved '+i);
    points.push(...a.slice(points.length?1:0));
  }
}
fs.writeFileSync(world+'pilot.json',JSON.stringify({origin:[611500,6677500],crs:'EPSG:25832',axes:'east,south (m)',source,points})+'\n');
