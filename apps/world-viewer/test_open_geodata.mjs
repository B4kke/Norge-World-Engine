import assert from 'node:assert/strict';
import {decodeOpenGeodata,treeKind,groundTint,ownManholes,EMPTY_GEO} from './src/explore/openGeodata.mjs';
const bounds=[610000,6676000,613000,6679000];
const values=Array(90000).fill(0);values[0]=2;
const payload={schema:'nwe.open-geodata/1',crs:'EPSG:25832',bounds,size:300,
  layers:[{kind:'species',values,known_cells:1,source:{attribution:'fixture',license:'NLOD-1.0'}}]};
const geo=decodeOpenGeodata(payload,bounds);
assert.equal(geo.sample('species',610005,6678995),2);
assert.equal(geo.sample('species',609999,6678995),0);
assert.equal(geo.sample('species',613000,6678995),0);
assert.equal(geo.sample('species',610005,6676000),0);
assert.equal(treeKind(2,3,0),2);assert.equal(treeKind(0,3,0),3);
assert.deepEqual(groundTint(EMPTY_GEO,0,0),[1,1,1]);
assert.throws(()=>decodeOpenGeodata({...payload,crs:'EPSG:25833'},bounds));
assert.throws(()=>decodeOpenGeodata({...payload,layers:[{...payload.layers[0],known_cells:9}]},bounds));
const f={type_id:83,own_geometry:true,geometry:{type:'Point',coordinates:[611000,6677000]}};
assert.equal(ownManholes([f,{...f,own_geometry:false},{...f,geometry:{type:'LineString'}}],bounds).length,1);
console.log('OPEN_GEODATA_CONTRACT_PASS');
