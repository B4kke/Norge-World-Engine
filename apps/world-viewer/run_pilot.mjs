// node run_pilot.mjs http://127.0.0.1:4196 results [bench|shots|film|fault|drive|check] [webgl2|webgpu]
import {createRequire} from 'node:module';
import fs from 'node:fs';
const {chromium}=createRequire(import.meta.url)('playwright-core');
const [url,out,task='bench',renderer='webgl2']=process.argv.slice(2);
fs.mkdirSync(out,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/google-chrome',
  args:['--enable-gpu','--enable-features=Vulkan','--use-angle=vulkan','--ignore-gpu-blocklist','--disable-gpu-watchdog',
  '--enable-unsafe-webgpu','--enable-precise-memory-info','--no-first-run']});
const page=await browser.newPage({viewport:renderer==='webgpu'&&task==='check'?{width:680,height:464}:task==='film'?{width:1280,height:720}:{width:1920,height:1080}});
page.setDefaultTimeout(180000);
const errors=[];
page.on('pageerror',e=>{errors.push(e.stack||e.message);console.warn(e.stack||e.message)});
page.on('console',m=>{if(m.type()==='error')console.warn(m.text().slice(0,380))});
const cdp=await page.context().newCDPSession(page);
await cdp.send('Network.enable');
let wire=0;
cdp.on('Network.loadingFinished',e=>wire+=e.encodedDataLength);
const base=url+'/?graphics=high&res=1&renderer='+renderer+'&light=day&wet=0&rain=0&place=smedstuvegen'+(process.env.PILOT==='0'?'&pilot=0':'');
async function open(q){
  wire=0;
  await page.goto(q,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>document.querySelector('#app')?.dataset.backend||document.querySelector('#nwe-startup')?.dataset.state==='error');
  const status=await page.locator('#app').evaluate(el=>[el.dataset.backend,el.dataset.graphics,performance.now()]);
  if(!status[0])throw Error((await page.locator('body').innerText()).slice(-460));
  console.log(status);
  return status;
}
try{
 const clean=()=>page.addStyleTag({content:'#app>*:not(canvas){visibility:hidden!important} #app canvas:not([width="152"]){visibility:visible!important} #app .map canvas{display:none!important}'});
 if(task==='shots'||task==='check'){
   for(const [name,q] of (task==='check'?[['check','&route=smedstuvegen&metres=172']]:[
     ['day','&route=smedstuvegen&metres=220&view=street'],
     ['wet','&route=smedstuvegen&metres=220&view=street&light=dusk&wet=86'],
     ['car','&route=smedstuvegen&metres=38'],
     ['drone','&route=smedstuvegen&metres=885&view=drone'],
     ['field','&route=smedstuvegen&metres=1240'] ])){
     const target=new URL(base);
     for(const [k,v] of new URLSearchParams(q))target.searchParams.set(k,v);
     await open(target.href);
     if(task==='check')console.log('adapter',await page.evaluate(async()=>{
       const adapter=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'});
       return adapter&&[adapter.info.vendor,adapter.info.architecture,adapter.info.description,adapter.info.isFallbackAdapter];
     }));
     await clean();
     await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
     await page.screenshot({path:out+'/'+name+'.jpg',quality:96,timeout:120000});
     console.log(name,await page.locator('#app').evaluate(e=>[e.dataset.wetness,e.dataset.lighting]));
   }
 }
 if(task==='drive'){
   await open(base+'&route=smedstuvegen');
   await page.waitForFunction(()=>document.querySelector('#heading')?.textContent.startsWith('Rute'));
   await page.screenshot({path:out+'/demo.jpg',quality:93});
   console.log(await page.locator('#heading').innerText());
   await page.getByText('Kjør selv',{exact:true}).click();
   await page.keyboard.down('w');
   await page.waitForTimeout(1800);
   await page.keyboard.up('w');
   console.log(await page.locator('#value').innerText());
   await page.keyboard.press('3');
   await page.waitForSelector('.district[data-mode="walk"]');
   for(const n of [1,2]){
     await page.keyboard.press('v');
     await page.waitForTimeout(550);
     console.log(n,await page.locator('#app').evaluate(el=>el.dataset.walkCamera));
   }
   if(errors.length)throw Error(errors.join(' '));
 }
 if(task==='fault'){
   await page.addInitScript(()=>Object.defineProperty(navigator,'gpu',{value:undefined}));
   await page.route('**/assets/landmarks/smedhagen.glb',r=>r.abort(),{times:1});
   let attempts=0;
   await page.route('**/pilot/*.json',async r=>{
     const i=attempts++;
     await new Promise(resolve=>setTimeout(resolve,350));
     if(i===0)await r.fulfill({status:404,body:''});else await r.continue();
   });
   await page.goto(base+'&route=smedstuvegen&metres=1240',{waitUntil:'domcontentloaded'});
   await page.waitForSelector('#nwe-startup[data-state="error"]');
   console.log(await page.locator('#nwe-startup').innerText());
   await page.locator('#nwe-retry').click();
   await page.waitForFunction(()=>{
     const d=document.querySelector('#app')?.dataset;
     return d?.backend==='WebGL2'&&+d.tileErrors>0&&+d.tiles>0;
   });
   await page.getByText('Kjør selv',{exact:true}).click();
   for(const mode of ['car','walk','drone']){
     if(mode!=='car')await page.locator('button[data-mode='+mode+']').click();
     await page.waitForSelector('.district[data-mode='+mode+']');
     console.log('control',mode);
   }
   console.log('attempts',attempts,await page.locator('#app').evaluate(e=>[e.dataset.backend,e.dataset.tiles,e.dataset.tileErrors]));
   if(errors.length)throw Error(errors.join(' '));
 }
 if(task==='film'){
   await open(base+'&route=smedstuvegen');
   await clean();
   const movie=await page.evaluate(async()=>{
     const canvas=[...document.querySelectorAll('canvas')].sort((a,b)=>b.width-a.width)[0];
     const stream=canvas.captureStream(30),chunks=[];
     const recorder=new MediaRecorder(stream,{mimeType:'video/webm;codecs=vp8',videoBitsPerSecond:7500000});
     recorder.ondataavailable=e=>chunks.push(e.data);
     const stop=new Promise(r=>recorder.onstop=r);
     recorder.start();
     await new Promise(r=>setTimeout(r,17000));
     recorder.stop();await stop;
     return await new Promise(r=>{const file=new FileReader();file.onload=()=>r(file.result.split(',')[1]);file.readAsDataURL(new Blob(chunks))});
   });
   fs.writeFileSync(out+'/drive.webm',Buffer.from(movie,'base64'));
 }
 if(task==='bench'){
  for(const run of ['cold','warm']){
    errors.length=0;
    const status=await open(base+'&route=smedstuvegen&bench=1');
    await page.waitForFunction(()=>window.nwePilot?.done);
    const result=await page.evaluate(()=>window.nwePilot);
    const quant=(arr)=>{arr.sort((a,b)=>a-b);return [.5,.95,.99].map(q=>arr[Math.max(0,Math.ceil(q*arr.length)-1)])};
    const col=i=>result.samples.map(row=>row[i]);
    const summary={status,device:result.device,distance:result.distance,wire,first:result.first,frames:result.samples.length,
      frame:quant(col(0)),cpuWall:quant(col(1)),gpu:quant(result.gpu.map(x=>x[1])),gpuSamples:result.gpu.length,
      over50:col(0).filter(v=>v>50).length,over100:col(0).filter(v=>v>100).length,
      draws:quant(col(2)),triangles:quant(col(3)),laps:[result.samples.at(result.turnFrames*2),result.samples.at(-1)],
      blocked:result.blocked.length,errors};
    fs.writeFileSync(out+'/'+run+'.json',JSON.stringify({summary,result}));
    console.log(run,JSON.stringify(summary));
  }
 }
}finally{await browser.close()}
