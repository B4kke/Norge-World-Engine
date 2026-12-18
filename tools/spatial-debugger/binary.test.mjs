import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {analyzeBuildingsGLB} from './analysis.mjs';
test('reads strided binary GLB positions and refuses truncated buffer views',async t=>{
  const dir=await mkdtemp(join(tmpdir(),'spatial-'));
  t.after(()=>rm(dir,{recursive:true,force:true}));
  const path=join(dir,'buildings.glb');
  const d={files:{'buildings.glb':{path}}};
  async function fixture(length){
    const doc={meshes:[{primitives:[{attributes:{POSITION:0}}]}],nodes:[{mesh:0}],
      buffers:[{byteLength:48}],bufferViews:[{buffer:0,byteLength:length,byteStride:16}],
      accessors:[{type:'VEC3',componentType:5126,bufferView:0,byteOffset:4,count:3}]};
    const text=JSON.stringify(doc);
    const payload=Buffer.from(text.padEnd(Math.ceil(text.length/4)*4));
    const bytes=Buffer.alloc(28+payload.length+48);
    bytes.write('glTF');bytes.writeUInt32LE(2,4);bytes.writeUInt32LE(bytes.length,8);
    bytes.writeUInt32LE(payload.length,12);bytes.write('JSON',16);payload.copy(bytes,20);
    bytes.writeUInt32LE(48,20+payload.length);bytes.writeUInt32LE(0x004e4942,24+payload.length);
    [999,2,-3,4,999,-6,7,1,999,4,2,-2].forEach((v,i)=>bytes.writeFloatLE(v,28+payload.length+i*4));
    await writeFile(path,bytes);
  }
  await fixture(48);
  assert.deepEqual((await analyzeBuildingsGLB(d)).nodeDetails[0].bounds,{min:[-6,-3,-2],max:[4,7,4]});
  await fixture(47);
  await assert.rejects(analyzeBuildingsGLB(d),/POSITION range/);
});
