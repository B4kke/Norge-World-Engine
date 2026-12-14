import { exploreQuality } from './quality.mjs';

export const SETTINGS_KEY='nwe.explore.settings.v1';
export const LIGHTING = Object.freeze({
  day: Object.freeze({label:'Klar dag', map:0xc0d5ea, sun:0xfff0d9, top:0xbcd6ff, ground:0xbea788, elevation:36, azimuth:183, direct:5.4, fill:.68, env:.92, sky:1.68, fog:.00108}),
  golden: Object.freeze({label:'Gylden time', map:0xf0b596, sun:0xffb464, top:0xaebbea, ground:0x77604a, elevation:12, azimuth:255, direct:4.05, fill:.52, env:.38, sky:.66, fog:.001}),
  cloudy: Object.freeze({label:'Overskyet', map:0xa7b6c4, sun:0xe4edf4, top:0xd9e5f0, ground:0x82796a, elevation:37, azimuth:212, direct:.55, fill:1.43, env:.8, sky:.43, fog:.00142}),
  dusk: Object.freeze({label:'Blåtime', map:0x32496c, sun:0xf29465, top:0x849cd6, ground:0x4e4553, elevation:5, azimuth:263, direct:.73, fill:.47, env:.29, sky:.25, fog:.0012}),
});
export const GRAPHICS_OPTIONS = Object.freeze({
  graphics:['low','balanced','high','ultra'],
  aa:['auto','0','2','4'],
  res:['auto','0.75','1','1.25','1.5','2'],
  shadows:['auto','0','512','1024','2048','4096'],
  textures:['auto','compact','full'],
  vegetation:['auto','low','balanced','high','ultra'],
  effects:['0','1'],
});
const LIGHT_KNOBS={exposure:[.55,1.7,1], fill:[.45,1.55,1], haze:[0,1.8,1]};
export const GRAPHICS_KEYS=Object.keys(GRAPHICS_OPTIONS);
export const LIGHT_KEYS=['light',...Object.keys(LIGHT_KNOBS)];
export function clampLight(key,value){
  const [min,max,base]=LIGHT_KNOBS[key];
  return (typeof value==='number'||typeof value==='string') && String(value).trim()!=='' && Number.isFinite(Number(value))
    ? Math.min(max,Math.max(min,Number(value))) : base;
}
export function exploreSettings(params,saved={},mobile=false) {
  if(!saved || typeof saved!=='object')saved={};
  const result={};
  for(const key of GRAPHICS_KEYS){
    const options=GRAPHICS_OPTIONS[key];
    const incoming=params.get(key)??(typeof saved[key]==='string'?saved[key]:'');
    result[key]=options.includes(incoming)?incoming:key==='graphics'?exploreQuality(null,mobile).tier:key==='effects'?'0':'auto';
  }
  const mode=params.get('light')??saved.light;
  result.light=typeof mode==='string' && Object.hasOwn(LIGHTING,mode)?mode:'day';
  for(const key of Object.keys(LIGHT_KNOBS))result[key]=clampLight(key,params.get(key)??saved[key]);
  return result;
}
export function buildExploreProfile(preset, opts) {
  const q=exploreQuality(opts.graphics);
  const vegetation=opts.vegetation==='auto'?q:exploreQuality(opts.vegetation);
  const shadowMapSize=opts.shadows==='auto'?preset.shadowMapSize:Number(opts.shadows);
  return {...preset,...q,vegetationTier:vegetation.tier,
    grassRadius:vegetation.grassRadius, grassPerCell:vegetation.grassPerCell,
    canopyPlanes:vegetation.canopyPlanes,trunkRadius:vegetation.trunkRadius,trunkBudget:vegetation.trunkBudget,
    samples:opts.aa==='auto'?q.samples:Number(opts.aa),
    renderScale:opts.res==='auto'?null:Number(opts.res),
    compact:opts.textures==='auto'?q.compact:opts.textures==='compact',
    shadowMapSize, terrainOutputSize:({low:129,balanced:257,high:513,ultra:1001})[q.tier],
  };
}
export function readStoredSettings(storage){
  try { return JSON.parse(storage.getItem(SETTINGS_KEY))??{}; }
  catch { return {}; }
}
export function storeSettings(storage,prefs){
  try { storage.setItem(SETTINGS_KEY,JSON.stringify(prefs)); } catch { /* URL still works */ }
}
