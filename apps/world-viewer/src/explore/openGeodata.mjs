// Presentation-only environmental hints; source truth stays in the compiler.
export const EMPTY_GEO=Object.freeze({sample:()=>0,features:[],sources:[],speedRules:[],volumeRules:[],surfaceRules:[]});
export function decodeOpenGeodata(payload,bounds){
  if(payload.schema!=='nwe.open-geodata/1'||payload.crs!=='EPSG:25832'||
     !Array.isArray(payload.bounds)||payload.bounds.length!==4||!bounds.every((v,i)=>v===payload.bounds[i])||
     !Number.isInteger(payload.size)||payload.size!==300||!Array.isArray(payload.layers))
    throw Error('Invalid open geodata frame');
  const size=payload.size, grids=new Map(),sources=[];
  const max={species:3,moisture:3,landcover:6,geology:4};
  for(const layer of payload.layers){
    if(!Object.hasOwn(max,layer.kind)||grids.has(layer.kind)||!Array.isArray(layer.values)||
       layer.values.length!==size*size||layer.values.some(v=>!Number.isInteger(v)||v<0||v>max[layer.kind])||
       !layer.source?.attribution||!layer.source?.license)
      throw Error('Invalid open geodata layer');
    if(layer.values.filter(Boolean).length!==layer.known_cells)throw Error('Coverage count mismatch');
    grids.set(layer.kind,Uint8Array.from(layer.values));sources.push(layer.source);
  }
  const features=payload.nvdb?.features??[];
  if(!Array.isArray(features))throw Error('Invalid NVDB supplement');
  if(payload.nvdb){
    if(!payload.nvdb.attribution||!payload.nvdb.license)throw Error('Missing NVDB attribution');
    sources.push({source:'NVDB',attribution:payload.nvdb.attribution,license:payload.nvdb.license});
  }
  const speedRules=payload.nvdb?.speed_rules??[];
  if(!Array.isArray(speedRules))throw Error('Invalid NVDB speed rules');
  const volumeRules=payload.nvdb?.volume_rules??[];
  if(!Array.isArray(volumeRules))throw Error('Invalid NVDB volume rules');
  const surfaceRules=payload.nvdb?.surface_rules??[];
  if(!Array.isArray(surfaceRules))throw Error('Invalid NVDB surface rules');
  return {sources,features,speedRules,volumeRules,surfaceRules,sample(kind,e,n){
    const [w,s,r,t]=bounds;
    if(!Number.isFinite(e)||!Number.isFinite(n)||e<w||e>=r||n<=s||n>t)return 0;
    const col=Math.floor((e-w)/(r-w)*size),row=Math.floor((t-n)/(t-s)*size);
    return grids.get(kind)?.[row*size+col]??0;
  }};
}
export function treeKind(code,fallback,id){
  // SR16 describes dominant species in a cell, not observed individual trees.
  return code===1?3:code===2?2:code===3?(id%3===0?1:0):fallback;
}
export function groundTint(geo,e,n){
  const geology=geo.sample('geology',e,n),moisture=geo.sample('moisture',e,n),land=geo.sample('landcover',e,n);
  const tint=land===4?[.76,.87,.94]:land===3||geology===4?[.84,.88,.72]:
    land===5&&geology===1?[.95,.91,.86]:land===5&&geology===2?[1.04,.94,.81]:
    land===5&&geology===3?[1.02,.88,.76]:[1,1,1];
  const wet=moisture===3?.84:moisture===2?.93:1;
  return tint.map(v=>v*wet);
}
export function ownManholes(features,bounds){
  const [w,s,e,n]=bounds;
  return features.filter(f=>f.type_id===83&&f.own_geometry===true&&f.geometry?.type==='Point'&&
    Array.isArray(f.geometry.coordinates)&&f.geometry.coordinates.length===2&&
    f.geometry.coordinates.every(Number.isFinite)&&f.geometry.coordinates[0]>=w&&
    f.geometry.coordinates[0]<e&&f.geometry.coordinates[1]>s&&f.geometry.coordinates[1]<=n);
}
