import assert from 'node:assert/strict';
import {weatherSettings,windAt,audioMix,footstepCounter} from './src/explore/weather-state.mjs';
assert.deepEqual(weatherSettings(null,undefined),{wind:5,volume:.58});
assert.deepEqual(weatherSettings(-1,1.8),{wind:0,volume:1});
assert.deepEqual(weatherSettings('1e99',{}),{wind:18,volume:.58});
assert.equal(windAt(90,7,-9,0),0);
const speeds=Array.from({length:100},(_,i)=>windAt(i/3,7,-9,12));
assert.ok(Math.min(...speeds)>=12*.45 && Math.max(...speeds)<=12 && new Set(speeds).size===100);
const car=audioMix('car',5,0,18), walk=audioMix('walk',5,0,1.7), flight=audioMix('drone',5,60,15);
assert.ok(car.engine>0 && car.road>0 && car.rotor===0 && car.wind<walk.wind);
assert.ok(flight.rotor>0 && flight.wind>walk.wind && flight.rustle<walk.rustle);
assert.equal(walk.engine,0);
const step=footstepCounter();
assert.deepEqual([0,.99,1,1,1.9,2.1].map(n=>step('walk',n)),[false,false,true,false,false,true]);
assert.equal(step('car',42),false);
assert.equal(step('walk',0),false);
console.log('EXPLORE_WEATHER_PASS');

const {bindWeather}=await import('./src/explore/weather-audio.mjs');
const fields=new Map();
const app={querySelector(key){
  if(!fields.has(key))fields.set(key,Object.assign(new EventTarget(),{setAttribute(){}}));
  return fields.get(key);
}};
let prefs;
bindWeather(app,{setVolume(){}},new URLSearchParams('rain=0&wet=72'),p=>{prefs=p;});
assert.equal(prefs.rain,0);
assert.equal(prefs.wet,.72);
function slide(name,value){
  const slider=app.querySelector('[data-'+name+']');
  slider.value=String(value);
  slider.dispatchEvent(new Event('input'));
}
slide('wind-speed',8);
assert.equal(prefs.wet,.72);
slide('rain',25);
assert.equal(prefs.rain,.25);
assert.equal(prefs.wet,null);
slide('wet',0);
assert.equal(prefs.wet,0);
assert.equal(prefs.rain,.25);
console.log('INDEPENDENT_ROAD_WETNESS_PASS');
