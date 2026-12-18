import {open,readFile,realpath,stat} from 'node:fs/promises';
import {join,resolve,dirname} from 'node:path';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';

export const dataFiles=Object.freeze(['manifest.json','terrain.bin','buildings.glb']);
const hex=/^[a-f0-9]{64}$/;
const coordinates=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isFinite);
async function file(root,name,max){
 if(!dataFiles.includes(name)) throw Error('Ukjent datafil');
 const p=await realpath(join(root,name));
 if(dirname(p)!==root)throw Error('Datafil peker utenfor valgt mappe');
 const s=await stat(p);
 if(!s.isFile()||s.size>max)throw Error('Ugyldig fil eller størrelsesgrense');
 return {path:p,bytes:s.size};
}
export async function loadDataset(path){
 if(!path)throw Error('Sett NWE_DEBUG_DATA til en eksplisitt eksportmappe.');
 const root=await realpath(resolve(path));
 const {path:mp}=await file(root,'manifest.json',8<<20);
 const m=JSON.parse(await readFile(mp,'utf8'));
 if(typeof m.version!=='string'||m.version.length>200||!coordinates(m.bounds,4)||!coordinates(m.origin,3)
 ||!Number.isInteger(m.width)||m.width<2||m.width>4096||!Number.isFinite(m.stride)||m.stride<=0
 ||!Array.isArray(m.buildings)||m.buildings.length>50000||!hex.test(m.terrainSha)||!hex.test(m.buildingsSha)) throw Error('Ugyldig FORGE-manifest');
 const [w,s,e,n]=m.bounds;
 if(Math.abs(e-w-m.width*m.stride)>0.001||Math.abs(n-s-m.width*m.stride)>0.001)throw Error('Rutenettet stemmer ikke med utstrekningen');
 const ids=new Set();
 for(const b of m.buildings){
  if(typeof b.id!=='string'||!b.id||b.id.length>256||typeof b.site!=='string'||b.site.length>120||!Number.isSafeInteger(b.faces)||b.faces<0||ids.has(b.id)||!hex.test(b.plySha))throw Error('Ugyldig eller duplisert bygnings-ID');
  ids.add(b.id);
 }
 const terrain=await file(root,'terrain.bin',64<<20), glb=await file(root,'buildings.glb',256<<20);
 if(terrain.bytes!==4*m.width*m.width) throw Error('Terrengstørrelse stemmer ikke med manifest');
 return Object.freeze({manifest:m,files:{'manifest.json':{path:mp},'terrain.bin':terrain,'buildings.glb':glb}});
}
async function digest(path){
 const hash=createHash('sha256');for await(const chunk of createReadStream(path))hash.update(chunk);return hash.digest('hex');
}
export async function verifyDataset(d){
 const m=d.manifest,t=d.files['terrain.bin'],g=d.files['buildings.glb'];
 const [terrain,buildings]=await Promise.all([digest(t.path),digest(g.path)]);
 const fh=await open(g.path,'r');let glbHeader=false,modelTriangles=null;
 try{
  const header=Buffer.alloc(20);
  const res=await fh.read(header,0,20,0);
  const size=header.readUInt32LE(12);
  glbHeader=res.bytesRead===20&&header.toString('ascii',0,4)==='glTF'&&header.readUInt32LE(4)===2&&header.readUInt32LE(8)===g.bytes&&header.readUInt32LE(16)===0x4e4f534a&&size<=16<<20&&20+size<=g.bytes;
  if(glbHeader){
   const buf=Buffer.alloc(size);const got=await fh.read(buf,0,size,20);
   if(got.bytesRead!==size)throw Error('Ufullstendig GLB JSON');
   const j=JSON.parse(buf.toString('utf8'));
   if([...(j.buffers??[]),...(j.images??[])].some(a=>a.uri&&!a.uri.startsWith('data:')))throw Error('Eksterne GLB-ressurser er ikke tillatt');
   modelTriangles=0;
   for(const node of j.nodes??[]){
    if(node.mesh==null)continue;
    for(const p of j.meshes[node.mesh].primitives){
     if((p.mode??4)!==4)throw Error('Kun triangelmesh støttes i FORGE-formatet');
     const count=j.accessors[p.indices??p.attributes.POSITION].count;
     if(!Number.isSafeInteger(count)||count<0||count%3)throw Error('Ugyldig triangelantall');
     modelTriangles+=count/3;
    }
   }
  }
 }finally{await fh.close();}
 const manifestTriangles=m.buildings.reduce((a,b)=>a+b.faces,0);
 return {valid:terrain===m.terrainSha&&buildings===m.buildingsSha&&glbHeader&&modelTriangles===manifestTriangles,terrain:{sha256:terrain,expected:m.terrainSha,bytes:t.bytes},buildings:{sha256:buildings,expected:m.buildingsSha,bytes:g.bytes,glbHeader,modelTriangles,manifestTriangles}};
}
export async function coverage(d,tileSize){
 const m=d.manifest,r=await readFile(d.files['terrain.bin'].path),[west,south,east,north]=m.bounds;
 const cols=Math.ceil((east-west)/tileSize),rows=Math.ceil((north-south)/tileSize);
 if(cols*rows>4096)throw Error('For mange fliser; velg større flisestørrelse');
 const valid=new Uint32Array(cols*rows), total=new Uint32Array(cols*rows);
 for(let y=0;y<m.width;y++)for(let x=0;x<m.width;x++){
  const k=Math.min(rows-1,Math.floor((y+.5)*m.stride/tileSize))*cols+Math.min(cols-1,Math.floor((x+.5)*m.stride/tileSize));
  total[k]++;if(Number.isFinite(r.readFloatLE(4*(y*m.width+x))))valid[k]++;
 }
 const tiles=[...total].map((samples,i)=>({column:i%cols,row:Math.floor(i/cols),samples,valid:valid[i],fraction:samples?valid[i]/samples:null}));
 return {crs:'EPSG:25832',resolution_m:m.stride,tileSize_m:tileSize,rows,cols,fraction:valid.reduce((a,b)=>a+b,0)/m.width**2,tiles};
}
