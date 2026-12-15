import assert from 'node:assert/strict';
import {buildRoadNetwork,networkTrips} from './src/explore/roadNetwork.mjs';
import {missingSidewalkDetails} from './src/explore/streetAlignment.mjs';
const road=(points,extra={})=>({road_type:'Enkel bilveg',width_m:6,points,...extra});
const paths=[road([[0,0],[100,0],[200,0]]),road([[100,0],[100,100],[200,100]]),
 road([[200,100],[200,0]]),road([[100,100],[100,150]],{oneway:true}),
 road([[200,0],[250,0]],{service:'parking_aisle'}),road([[300,0],[350,0]],{access:'private'}),
 {road_type:'Fortau',width_m:2,points:[[0,4],[95,4]]},
 {road_type:'source-width-overlay',width_m:6,points:[[0,0],[200,0]]}];
const g=buildRoadNetwork(paths,[0,0]);
assert.equal(g.edges.length,13);
assert.ok(g.edges.some(e=>e.parking&&e.advisory===10&&e.speed===null));
assert.ok(!g.edges.some(e=>e.a.point[0]>=300));
assert.ok(!g.edges.some(e=>e.a.point[1]===-150));
const trips=networkTrips(g,10);
assert.ok(trips.length>0);
for(const t of trips){
 for(let i=1;i<t.chain.length;i++)assert.equal(t.chain[i-1].b,t.chain[i].a);
 const next=t.continuation(99);
 if(next)assert.deepEqual(next.points[0].slice(0,2),t.points.at(-1).slice(0,2));
}
const repairs=missingSidewalkDetails(paths,[],[-1,-10,260,160]);
assert.ok(repairs.some(f=>f.source_type_id===48));
assert.ok(repairs.some(f=>f.source_type_id===9));
assert.ok(repairs.filter(f=>f.source_type_id===9).every(f=>f.points.every(p=>p[1]>=3-1e-8)));
console.log('road network and mapped sidewalk regression passed');
