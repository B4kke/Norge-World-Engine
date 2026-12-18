import assert from 'node:assert/strict';
import {route} from './src/explore/traffic.mjs';
import {buildRoadNetwork,networkTrips,continuingEdges} from './src/explore/roadNetwork.mjs';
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

for(const [lo,hi] of [[45,55],[10,20]]){
 const overlay={road_type:'source-width-overlay',source_sequence_ids:[1],width_source_object_id:'width',width_m:7,points:[[lo,0],[hi,0]]};
 const g=buildRoadNetwork([road([[0,0],[100,0]],{source_sequence_ids:[1]}),overlay],[0,0],new Map([['width',30]]),new Map([['width','gravel']]));
 const covered=g.edges.filter(e=>e.source==='width');
 assert.equal(covered.length,2);assert.ok(covered.every(e=>e.length===10&&e.speed===30&&e.width===7&&e.surface==='gravel'));
 assert.ok(g.edges.filter(e=>e.source===null).every(e=>e.speed===null&&e.width===6&&e.surface===null));
 const trips=networkTrips(g,10);
 assert.ok(trips.length);
 for(const trip of trips){
   const p=route(trip.points);let m=0;
   for(const e of trip.chain){assert.equal(p.speedLimit(m+e.length/2),e.speed);assert.equal(p.surface(m+e.length/2),e.surface);m+=e.length;}
 }
 const conflict={...overlay,width_source_object_id:'other',width_m:8};
 assert.ok(buildRoadNetwork([road([[0,0],[100,0]],{source_sequence_ids:[1]}),overlay,conflict],[0,0]).edges.every(e=>e.source===null));
}
console.log('NVDB partial overlay extent and route interval regressions passed');

// A directed cycle with a dead-end spur; only the cycle can continue.
const loop=buildRoadNetwork([
 road([[0,0],[100,0],[100,100],[0,100],[0,0]],{oneway:true}),
 road([[100,0],[150,0],[200,0]],{oneway:true})
],[0,0]);
const viable=continuingEdges(loop);
assert.equal(viable.size,4);
assert.ok(loop.edges.filter(e=>e.b.point[0]>100).every(e=>!viable.has(e.id)));
const continuous=networkTrips(loop,1)[0];assert.ok(continuous.continuing);
let current=continuous;
for(let i=0;i<20;i++){
 assert.ok(current.chain.every(e=>viable.has(e.id)));
 const next=current.continuation(i);
 assert.ok(next?.continuing);assert.equal(current.chain.at(-1).b,next.chain[0].a);
 for(let j=1;j<next.chain.length;j++)assert.ok(next.chain[j].b!==next.chain[j-1].a);
 current={...current,...next};
}
const finite=buildRoadNetwork([road([[0,0],[100,0],[200,0]])],[0,0]);
assert.equal(continuingEdges(finite).size,0);
assert.equal(networkTrips(finite,1)[0].continuing,false);
console.log('NPC directed continuing routes and dead-end exclusion passed');
