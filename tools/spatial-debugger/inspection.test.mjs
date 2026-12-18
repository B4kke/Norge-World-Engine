import test from 'node:test';
import assert from 'node:assert/strict';
import {report,visibleIndices} from './inspection.mjs';
const row={id:'osm:way:123',site:'Nannestad',faces:12,inspection:{height_source:'estimate',kind:'house',height:5.1,rise:1.9,roof:'tile',center:[610000,6677000]}};
test('compact inspection separates source, feature, type and ID',()=>{
  const data=[{id:'old',site:'Ramstad'},row];
  for(const query of ['123','ENEbolig','house','anslag'])assert.equal(report(data,{query}).total,1);
  assert.equal(report(data,{filter:'estimate'}).buildings[0].heightSource,'estimate');
  assert.equal(report(data,{filter:'photo-5997'}).total,0);
  assert.equal(report(data,{limit:1,offset:1}).buildings[0].id,row.id);
});
test('toggle parts without modifying original index buffer',()=>{
  const full=Uint16Array.from({length:12},(_,i)=>i);
  assert.deepEqual([...visibleIndices(full,[1,3,4],[true,false,true])],[0,1,2,9,10,11]);
  assert.deepEqual(visibleIndices(full,[1,3,4],[true,true,true]),full);
  assert.throws(()=>visibleIndices(full,[3,1,4],[true,true,true]));
});
test('height differences ignore gaps, ground and sparse sources',()=>{
  const profile={series:{model:[10,10,10,10,10,null],'dom-416':[8,8,8,8,12,30],
    'dtm-416':[0,0,0,0,0,0],'photo-5997':[10,null,null,null,null,9]}};
  const r=report([{...row,inspection:{...row.inspection,profile}}],{filter:'deviation'});
  assert.equal(r.total,1);
  assert.deepEqual(r.buildings[0].medianSourceMinusRoof_m,{'dom-416':-2});
});
