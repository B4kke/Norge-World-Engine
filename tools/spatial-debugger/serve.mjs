import {createServer} from 'node:http';
import {createReadStream} from 'node:fs';
import {stat} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {dataFiles,loadDataset,verifyDataset} from './dataset.mjs';

const dataset=await loadDataset(process.env.NWE_DEBUG_DATA);
if(!(await verifyDataset(dataset)).valid)throw Error('Kontroll av valgt datasett feilet');
const dist=fileURLToPath(new URL('./dist/',import.meta.url));
await stat(join(dist,'index.html'));
const port=Number(process.env.NWE_DEBUG_PORT??7871);
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Ugyldig port');
const types={'html':'text/html; charset=utf-8','js':'text/javascript; charset=utf-8','json':'application/json','bin':'application/octet-stream','glb':'model/gltf-binary'};
const server=createServer(async(req,res)=>{
 if(!['GET','HEAD'].includes(req.method)){res.writeHead(405).end();return;}
 if(!['localhost:'+port,'127.0.0.1:'+port,'[::1]:'+port].includes(req.headers.host)){res.writeHead(403).end();return;}
 const url=new URL(req.url,'http://127.0.0.1');
 const name=url.pathname.slice(6);
 let p,k;
 if(url.pathname==='/'||url.pathname==='/index.html'){p=join(dist,'index.html');k='html';}
 else if(url.pathname.startsWith('/data/')&&dataFiles.includes(name)){p=dataset.files[name].path;k=name.split('.').at(-1);}
 else if(/^\/assets\/[a-zA-Z0-9_.-]+\.js$/.test(url.pathname)){p=join(dist,url.pathname.slice(1));k='js';}
 else{res.writeHead(404).end();return;}
 try{
  const {size}=await stat(p);
  res.writeHead(200,{'content-type':types[k],'content-length':size,'x-content-type-options':'nosniff','cache-control':'no-store','referrer-policy':'no-referrer'});
  if(req.method==='HEAD')res.end();else createReadStream(p).on('error',()=>res.destroy()).pipe(res);
 }catch{res.writeHead(404).end();}
});
server.listen(port,'127.0.0.1',()=>console.log('NWE Spatial Debugger: http://127.0.0.1:'+port+'/'));
