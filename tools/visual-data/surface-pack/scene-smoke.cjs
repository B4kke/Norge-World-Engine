const {chromium}=require(process.env.PLAYWRIGHT_ENTRY || 'playwright');
const a=require('node:assert/strict');
(async()=>{const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--use-angle=vulkan','--enable-features=Vulkan,VulkanFromANGLE,DefaultANGLEVulkan','--ignore-gpu-blocklist','--disable-vulkan-surface']});
try{const p=await browser.newPage({viewport:{width:1000,height:665}});await p.route('**/*',r=>new URL(r.request().url()).origin==='http://127.0.0.1:8173'?r.continue():r.abort());
for(const mode of ['jpeg','ktx2']){await p.goto('http://127.0.0.1:8173/?mode='+mode);await p.waitForFunction(()=>window.result,null,{timeout:25000});const d=await p.evaluate(()=>window.result);console.log(JSON.stringify(d));a.ok(!d.error,d.error);if(mode==='ktx2'){a.ok(d.compressed.every(Boolean));a.ok(d.mips.every(x=>x===11));}await p.screenshot({path:mode+'.png'});}
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1});
