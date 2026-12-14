// Deterministic secondary detail, never collision truth. Run after compiling the ring.
import fs from 'node:fs';
import {createHash} from 'node:crypto';
const world='../../engine/world/nannestad/',dir='public/pilot/';
const digest=b=>createHash('sha256').update(b).digest('hex');
const raw=fs.readFileSync(world+'ring.json'),source=digest(raw);
if(source!==JSON.parse(fs.readFileSync(world+'ring.sha256.json')).json)throw Error('Uventet ytterringsdata');
const r=JSON.parse(raw);
fs.mkdirSync(dir,{recursive:true});
const tiles=new Map();
function tile(e,n){
  const a=Math.floor(e/250),b=Math.floor(n/250),id=a+'-'+b;
  if(!tiles.has(id))tiles.set(id,{id,e:a*250+125,n:b*250+125,windows:[],canopy:[]});
  return tiles.get(id);
}
for(const {polygon,building,height_m:h} of r.buildings){
  if(h<2.6||!['apartments','residential','house','detached','school','terrace','yes'].includes(building))continue;
  const levels=Math.max(1,Math.floor(h/2.86));
  for(let i=1;i<polygon.length;i++){
    const [e,n]=polygon[i-1],[x,y]=polygon[i],length=Math.hypot(x-e,y-n);
    const count=Math.floor(length/3.1);
    if(!count)continue;
    const t=tile((x+e)/2,(y+n)/2);
    for(let j=0;j<count;j++){
      const u=(j+.5)/count;
      t.windows.push([Math.round((e+(x-e)*u-t.e)*100),Math.round((n+(y-n)*u-t.n)*100),
        Math.round(Math.atan2(n-y,x-e)*10000),levels]);
    }
  }
}
for(const [e,n,h] of r.crowns){
  const t=tile(e,n);
  t.canopy.push([Math.round((e-t.e)*100),Math.round((n-t.n)*100),Math.round(h*100)]);
}
const manifest={source,crs:r.crs,level:1,span:250,tiles:[]};
for(const t of [...tiles.values()].sort((a,b)=>a.id.localeCompare(b.id))){
  const bytes=JSON.stringify(t);
  fs.writeFileSync(dir+t.id+'.json',bytes);
  manifest.tiles.push({id:t.id,centerE:t.e,centerN:t.n,sha256:digest(bytes)});
}
fs.writeFileSync(world+'pilot-tiles.json',JSON.stringify(manifest)+'\n');
console.log(manifest.tiles.length,'tiles');
