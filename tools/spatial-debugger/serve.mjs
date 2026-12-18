import {networkInterfaces} from 'node:os';
import {gzipSync} from 'node:zlib';
import {allowedClient,privateLan} from './lan-policy.mjs';
import {createServer} from 'node:http';
import {createReadStream} from 'node:fs';
import {stat,readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {dataFiles,loadDataset,verifyDataset} from './dataset.mjs';

const dataA=process.env.NWE_DEBUG_DATA;
const dataB=process.env.NWE_DEBUG_DATA_B;
const mode=dataB?'compare':'single';

const datasetA=await loadDataset(dataA);
if(!(await verifyDataset(datasetA)).valid)throw Error('Kontroll av datasett A feilet');
let datasetB=null;
if(mode==='compare'){
  datasetB=await loadDataset(dataB);
  if(!(await verifyDataset(datasetB)).valid)throw Error('Kontroll av datasett B feilet');
}

const dist=process.env.NWE_DEBUG_DIST||fileURLToPath(new URL('./dist/',import.meta.url));
await stat(join(dist,'index.html'));
const port=Number(process.env.NWE_DEBUG_PORT??7871);
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Ugyldig port');

const address=process.env.NWE_DEBUG_LAN;
const lan=address&&Object.values(networkInterfaces()).flat().find(entry=>entry.address===address&&entry.family==='IPv4'&&!entry.internal);
if(address&&(!privateLan(address)||!lan))throw Error('NWE_DEBUG_LAN må være en privat IPv4-adresse på denne maskinen.');
const hosts=new Set(['localhost:'+port,'127.0.0.1:'+port]);
if(lan)hosts.add(lan.address+':'+port);
const gzipAssets=new Map();
const types={'html':'text/html; charset=utf-8','js':'text/javascript; charset=utf-8','css':'text/css; charset=utf-8','json':'application/json','bin':'application/octet-stream','glb':'model/gltf-binary'};
const handle=async(req,res)=>{
  if(!['GET','HEAD'].includes(req.method)){res.writeHead(405).end();return;}
  if(!hosts.has(req.headers.host)||!allowedClient(req.socket.remoteAddress,lan)){res.writeHead(403).end();return;}
  let url;try{url=new URL(req.url,'http://127.0.0.1');}catch{res.writeHead(400).end();return;}
  let p,k,asset=false;
  if(url.pathname==='/'||url.pathname==='/index.html'||url.pathname==='/compare.html'){p=join(dist,mode==='compare'&&url.searchParams.get('mode')!=='single'?'compare.html':'index.html');k='html';}
  else if(url.pathname.startsWith('/data/')&&dataFiles.includes(url.pathname.slice(6))){
    p=datasetA.files[url.pathname.slice(6)].path;k=url.pathname.slice(6).split('.').at(-1);
  }
  else if(mode==='compare'&&url.pathname.startsWith('/dataB/')&&dataFiles.includes(url.pathname.slice(7))){
    p=datasetB.files[url.pathname.slice(7)].path;k=url.pathname.slice(7).split('.').at(-1);
  }
  else if(/^\/assets\/[a-zA-Z0-9_.-]+\.(js|css)$/.test(url.pathname)){p=join(dist,url.pathname.slice(1));k=url.pathname.split('.').at(-1);asset=/-[A-Za-z0-9_-]{8}\.(js|css)$/.test(url.pathname);}
  else{res.writeHead(404).end();return;}
  try{
    const {size,mtimeMs}=await stat(p);
    let out;
    if(asset&&/(?:^|,)\s*gzip\s*(?:,|$)/i.test(req.headers['accept-encoding']??'')){
      const cached=gzipAssets.get(p);
      out=cached?.mtimeMs===mtimeMs?cached.bytes:gzipSync(await readFile(p));
      gzipAssets.set(p,{mtimeMs,bytes:out});
    }
    const extra=asset?{'vary':'Accept-Encoding'}:{};
    if(out)extra['content-encoding']='gzip';
    res.writeHead(200,{'content-type':types[k],'content-length':out?.length??size,'x-content-type-options':'nosniff','cache-control':asset?'public, max-age=31536000, immutable':'no-store','referrer-policy':'no-referrer',...extra,
      'content-security-policy':"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data: https://wms.geonorge.no; connect-src 'self' blob:; worker-src blob:; frame-ancestors 'none'; base-uri 'none'" });
    if(req.method==='HEAD')res.end();else if(out)res.end(out);else createReadStream(p).on('error',()=>res.destroy()).pipe(res);
  }catch{res.writeHead(404).end();}
};
for(const host of ['127.0.0.1',...(lan?[lan.address]:[])]){
  createServer(handle).listen(port,host,()=>console.log('NWE Spatial Debugger: http://'+host+':'+port+'/ ('+mode+')'));
}
