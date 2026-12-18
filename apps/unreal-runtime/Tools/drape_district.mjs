// Offline only. Clip surface triangles to the exact 505² Unreal terrain grid.
// This uses the same geometry routine and local east/south axes as the web view.
import { readFileSync } from 'node:fs';
import { drapeRoadOnTerrain } from '../../world-viewer/src/roadTerrainDrape.mjs';

const {heights,extent,street,parking}=JSON.parse(readFileSync(0,'utf8'));
const n=Math.sqrt(heights.length);
if(!Number.isInteger(n)||n<2)throw Error('Invalid height field');
const grid=new Float64Array(n*n*3);
heights.forEach((h,i)=>{
  grid[3*i]=(i%n/(n-1)-.5)*extent;
  grid[3*i+1]=h;
  grid[3*i+2]=(Math.floor(i/n)/(n-1)-.5)*extent;
});
const positions=[],indices=[],uvs=[];
for(const [path,period] of [[street,2],[parking,2]]){
  for(let i=0;i<path.length;i+=2){
    const x=path[i]*.01-extent*.5,z=path[i+1]*.01-extent*.5;
    indices.push(positions.length/3);
    positions.push(x,0,z);
    uvs.push(x/period,-z/period);
  }
}
const draped=drapeRoadOnTerrain({positions,uvs,indices},{positions:grid},.059);
const xyz=draped.positions,tri=draped.indices;
for(let i=0;i<xyz.length;i+=3){
  // Y-up to Z-up reverses handedness.
  const height=xyz[i+1];xyz[i+1]=xyz[i+2];xyz[i+2]=height;
}
for(let i=0;i<tri.length;i+=3){
  const second=tri[i+1];tri[i+1]=tri[i+2];tri[i+2]=second;
}
for(const a of [new Uint32Array([xyz.length/3,tri.length]),xyz,draped.uvs,tri]){
  process.stdout.write(Buffer.from(a.buffer));
}
