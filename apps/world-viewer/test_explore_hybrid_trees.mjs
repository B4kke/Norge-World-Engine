import assert from 'node:assert/strict';
import {createPavementClearance} from './src/signPlacement.mjs';
import {matchTreePlan,validateTreePlan,fitKind,sourceEnvelope,treeWarp} from './src/explore/hybridTrees.mjs';
const fit={crown_id:1,root_xy:[611000.1,6678000.1],anchor_xy:[611000,6678000],root_ground_z_m:99,
  anchor_ground_z_m:100,height_m:17,crown_base_m:4,crown_top_m:17,crown_diameter_major_m:4.5,trunk_radius_m:.36,
  shape_group:'narrow-tapered',sections:[{height_m:4,center_xy:[611000,6678000],radius_major_m:1.1,radius_minor_m:.8,azimuth_deg:179},
  {height_m:9,center_xy:[611000.2,6678000.2],radius_major_m:2.25,radius_minor_m:1.5,azimuth_deg:1},
  {height_m:15,center_xy:[611000.5,6678000.4],radius_major_m:.7,radius_minor_m:.5,azimuth_deg:5}]};
const plan={schema:'nwe.tree-runtime-plan/1',status:'EXPERIMENT_ONLY',horizontal_crs:'EPSG:25832',vertical_datum:'NN2000',trees:[fit]};
const opts={groundAt:()=>99,clear:()=>true};
const crowns=[[611000,6678000,12],[611010,6678000,7]];
assert.equal(matchTreePlan(crowns,plan,opts).fits.get(0),fit);
assert.equal(matchTreePlan(crowns,plan,{...opts,groundAt:()=>100}).stats.blocked,1);
assert.equal(matchTreePlan(crowns,plan,{...opts,clear:()=>false}).stats.blocked,1);
assert.equal(matchTreePlan([...crowns,[611000.2,6678000.2,8]],plan,opts).stats.ambiguous,1);
assert.equal(matchTreePlan(crowns,{...plan,trees:[fit,{...fit,crown_id:2}]},opts).stats.ambiguous,2);
assert.equal(matchTreePlan([],plan,opts).stats.unmatched,1);
assert.throws(()=>validateTreePlan({...plan,trees:[fit,fit]}),/RECORD/);
assert.throws(()=>validateTreePlan({...plan,trees:[{...fit,height_m:NaN}]}),/RECORD/);
assert.equal(fitKind(fit,0),3);
assert.equal(fitKind({...fit,shape_group:'unknown'},0),0);
const positions=[];
for(let i=0;i<16;i++){
  const y=(i+.5)/16,r=i<4?.02:i<10?.2:.09;
  for(let j=0;j<16;j++){const a=j*Math.PI/8;positions.push([r*Math.cos(a),y,r*Math.sin(a)]);}
}
const env=sourceEnvelope(positions),warp=treeWarp(fit,env);
assert.equal(warp.height,18);
const root=warp.point(0,0,0),stem=warp.point(.02,0,0);
assert.ok(Math.abs(root[1])<1e-12);
assert.ok(Math.abs(Math.hypot(stem[0],stem[2])*18-.36)<1e-10);
assert.ok(Math.abs(warp.point(0,1,0)[1]*18-18)<1e-10);
let previous=-1;
for(let i=0;i<=1024;i++){const p=warp.point(.1,i/1024,.1);assert.ok(p.every(Number.isFinite));assert.ok(p[1]>=previous-1e-12);previous=p[1];}
const wide=treeWarp({...fit,crown_diameter_major_m:9,sections:fit.sections.map(s=>({...s,radius_major_m:s.radius_major_m*2,radius_minor_m:s.radius_minor_m*2}))},env);
const y=.65;
const width=w=>Math.hypot(...[0,2].map(i=>w.point(.2,y,0)[i]-w.point(-.2,y,0)[i]));
assert.ok(Math.abs(width(wide)/width(warp)-2)<1e-10);
assert.ok(Math.abs(wide.point(.02,0,0)[0]-stem[0])<1e-12);
console.log('EXPLORE_HYBRID_TREES_PASS');

{
 const shifted={...fit,root_xy:[611000.7,6678000.1]};
 const parking={coords:[50,0,200,0,50,200],bounds:[611000,6677998,611002,6678001]};
 const clearance=createPavementClearance([parking]);
 assert.equal(matchTreePlan(crowns,{...plan,trees:[shifted]},opts).stats.matched,1);
 assert.equal(matchTreePlan(crowns,{...plan,trees:[shifted]},{...opts,clear:(e,n,r)=>clearance([e,n],r)}).stats.blocked,1);
}
console.log('Hybrid tree parking clearance regression passed');
