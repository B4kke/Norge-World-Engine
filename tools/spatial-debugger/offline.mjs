import {pathToFileURL} from 'node:url';
import {readFileSync,writeFileSync,readdirSync} from 'node:fs';
import {gzipSync} from 'node:zlib';
import {join} from 'node:path';
import {loadDataset,verifyDataset,dataFiles} from './dataset.mjs';
const root=process.argv[2];
if(!(await verifyDataset(await loadDataset(root))).valid)throw Error('Invalid dataset');
const dist=process.env.NWE_DEBUG_DIST?new URL('./',pathToFileURL(join(process.env.NWE_DEBUG_DIST,'index.html'))):new URL('./dist/',import.meta.url);
const asset=ext=>readFileSync(new URL('assets/'+readdirSync(new URL('assets/',dist)).find(f=>f.endsWith(ext)),dist),'utf8');
const html=readFileSync(new URL('index.html',dist),'utf8');
const data=Object.fromEntries(dataFiles.map(key=>[key,gzipSync(readFileSync(join(root,key))).toString('base64')]));
const loader=`
const embeddedFiles=${JSON.stringify(data)};
const fetch=async (input,init)=>{
  const url=new URL(input,location.href);
  const file=url.pathname.split('/').pop();
  if(url.protocol==='file:'&&Object.hasOwn(embeddedFiles,file)){
    const zipped=Uint8Array.from(atob(embeddedFiles[file]),c=>c.charCodeAt(0));
    return new Response(new Blob([zipped]).stream().pipeThrough(new DecompressionStream('gzip')));
  }
  return globalThis.fetch(input,init);
};
`;
const page=html.replace(/<script type="module"[^>]*><\/script>/,()=>'<script type="module">'+loader+asset('.js').replaceAll('</script','<\\/script')+'</script>').replace(/<link rel="stylesheet"[^>]*>/,()=>'<style>'+asset('.css')+'</style>');
writeFileSync(join(root,'spatial.html'),page,{flag:'wx'});
