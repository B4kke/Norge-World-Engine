import test from 'node:test';
import assert from 'node:assert/strict';
import {Client} from '@modelcontextprotocol/sdk/client/index.js';
import {StdioClientTransport} from '@modelcontextprotocol/sdk/client/stdio.js';
import {mkdtemp,writeFile,rm,symlink} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {loadDataset,verifyDataset} from './dataset.mjs';
const sha=b=>createHash('sha256').update(b).digest('hex');
async function fixture(t){
  const dir=await mkdtemp(join(tmpdir(),'nwe-debug-test-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const terrain=Buffer.alloc(16);[10,NaN,12,14].forEach((n,i)=>terrain.writeFloatLE(n,i*4));
  const j=Buffer.from(JSON.stringify({asset:{version:'2.0'},nodes:[]}));
  const json=Buffer.concat([j,Buffer.alloc((4-j.length%4)%4,32)]);
  const head=Buffer.alloc(20);
  head.write('glTF');head.writeUInt32LE(2,4);head.writeUInt32LE(20+json.length,8);head.writeUInt32LE(json.length,12);head.writeUInt32LE(0x4e4f534a,16);
  const glb=Buffer.concat([head,json]);
  await writeFile(join(dir,'terrain.bin'),terrain);
  await writeFile(join(dir,'buildings.glb'),glb);
  await writeFile(join(dir,'manifest.json'),JSON.stringify({version:'test-fixture',bounds:[610000,6677000,610100,6677100],origin:[610050,6677050,0],stride:50,width:2,buildings:[],terrainSha:sha(terrain),buildingsSha:sha(glb)}));
  return dir;
}
test('MCP client lists and calls tools over real stdio',async t=>{
  const dir=await fixture(t), c=new Client({name:'debugger-test',version:'1.0.0'});
  await c.connect(new StdioClientTransport({command:process.execPath,args:[new URL('./mcp.mjs',import.meta.url).pathname],env:{...process.env,NWE_DEBUG_DATA:dir}}));
  t.after(()=>c.close());
  const names=(await c.listTools()).tools.map(t=>t.name).sort();
  assert.deepEqual(names,[
    'analyze_buildings_glb',
    'analyze_glb_performance',
    'analyze_terrain_performance',
    'compare_datasets',
    'cross_section',
    'dataset_info',
    'elevation_profile',
    'elevation_stats',
    'estimate_render_cost',
    'generate_evidence_report',
    'inspect_buildings',
    'laz_compare',
    'laz_density_grid',
    'laz_info',
    'list_buildings',
    'measure_offset',
    'quick_health_check',
    'run_qa',
    'terrain_coverage',
    'validate_geometry',
    'verify_dataset'
  ]);
  const call=async(name,args={})=>{const r=await c.callTool({name,arguments:args});assert.ok(!r.isError,JSON.stringify(r));return r.structuredContent;};
  assert.equal((await call('dataset_info')).rasterSpacing_m,50);
  assert.equal((await call('verify_dataset')).valid,true);
  assert.equal((await call('list_buildings')).total,0);
  assert.deepEqual(await call('measure_offset',{reference:{east:610000,north:6677000},model:{east:610003,north:6676996}}),{deltaE:3,deltaN:-4,meters:5,crs:'EPSG:25832'});
  const r=await call('terrain_coverage',{tileSize_m:50});
  assert.equal(r.fraction,0.75);assert.equal(r.tiles[1].fraction,0);
});
test('corrupt terrain and out-of-root data symlink fail closed',async t=>{
  const dir=await fixture(t), p=join(dir,'terrain.bin');
  await writeFile(p,Buffer.alloc(16));
  assert.equal((await verifyDataset(await loadDataset(dir))).valid,false);
  await rm(p);
  await symlink('/etc/passwd',p);
  await assert.rejects(loadDataset(dir),/utenfor valgt mappe/);
});test('compact MCP reads the configured dataset without arbitrary file tools',async t=>{
  const dir=await fixture(t), c=new Client({name:'compact-test',version:'1.0.0'});
  await c.connect(new StdioClientTransport({command:process.execPath,args:[new URL('./mcp.mjs',import.meta.url).pathname],env:{...process.env,NWE_DEBUG_DATA:dir,NWE_DEBUG_COMPACT:'1'}}));
  t.after(()=>c.close());
  const names=(await c.listTools()).tools.map(t=>t.name);
  assert.equal(names.length,6);
  assert.ok(!names.includes('laz_info'));
  const result=await c.callTool({name:'inspect_buildings',arguments:{filter:'estimate'}});
  assert.equal(result.structuredContent.total,0);
});
