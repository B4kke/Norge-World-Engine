import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { getLodSelection, natureBudget } from './src/explore/natureLod.mjs';
import { createFloorGeometry, createTreeGeometry, TREE_KINDS } from './src/explore/natureMeshes.mjs';
import { decodeNearFieldTreeResource } from './src/threeTreeAssetLOD.mjs';
const source=Array.from({length:1000},(_,id)=>({id,x:id-20,y:0,z:0,height:12}));
const cam={x:0,y:7.2,z:0};
const cfg=[95,17,200,51];
const membership=getLodSelection(source,cam,cfg);
assert.equal([...membership.values()].filter(x=>x==='near').length,17);
assert.equal([...membership.values()].filter(x=>x==='mid').length,51);
assert.equal(membership.get(20),'near');assert.equal(membership.get(450),undefined);
assert.equal(getLodSelection([{id:1,x:99,y:0,z:0,height:12}],cam,cfg,new Map([[1,'near']])).get(1),'near');
assert.equal(getLodSelection([{id:1,x:99,y:0,z:0,height:12}],cam,cfg).get(1),'mid');
assert.equal(getLodSelection(source,{...cam,y:1000},cfg).size,0);
assert.ok(natureBudget('ultra')[0]>natureBudget('high')[0] && natureBudget('ultra')[3]>natureBudget('high')[3]);
for(const kind of TREE_KINDS){
  const near=createTreeGeometry(kind,'near',1), mid=createTreeGeometry(kind,'mid');
  const b=near.boundingBox;
  assert.ok(b.max.x-b.min.x>.2&&b.max.z-b.min.z>.2&&b.max.y>.9);
  assert.ok(near.attributes.position.count>mid.attributes.position.count*3);
  assert.ok(near.attributes.position.count<25500);
  assert.equal(near.attributes.color.count,near.attributes.position.count);
  near.dispose();mid.dispose();
}
for(const kind of ['fern','shrub','boulder','deadwood']){
  const g=createFloorGeometry(kind);assert.ok(g.attributes.position.count>100);
  assert.ok(g.boundingBox.max.y>.15);g.dispose();
}
const dir=new URL('./public/nannestad-preview-1/realism/trees/',import.meta.url);
const report=JSON.parse(readFileSync(new URL('conifer-light-report.json',dir)));
const authored=await decodeNearFieldTreeResource({schema:report.schema,bytes:readFileSync(new URL('conifer-light-merged.glb',dir)),
  max_near_instances:report.runtime.max_near_instances,near_radius_m:report.runtime.near_radius_m,
  nominal_height_m:report.runtime.nominal_height_m,triangle_count:report.runtime.triangles,presentation_only:true});
assert.equal(authored.triangleCount,8792);authored.geometry.dispose();authored.material.dispose();
console.log('EXPLORE_NATURE_LOD_PASS');
