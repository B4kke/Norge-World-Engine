export const kinds={house:'Enebolig',garage:'Garasje',apartments:'Boligblokk',terrace:'Rekkehus',garages:'Garasjer',civic:'Offentlig bygg',yes:'Bygg',retail:'Butikk',service:'Teknisk bygg',warehouse:'Lager',school:'Skole',office:'Kontor',barn:'Låve',farm:'Gård',kindergarten:'Barnehage',sports_centre:'Idrettshall',commercial:'Næring',semidetached_house:'Tomannsbolig',farm_auxiliary:'Driftsbygg'};
export const sources={'dom-416':'DOM / DTM 416','photo-5997':'Foto 5997',estimate:'Anslag'};
export const roofs={membrane:'Flatt tak',tile:'Takstein',sheet:'Platetak'};
export const filters={all:'Alle bygg',deviation:'Kildeavvik ≥ 2 m',estimate:'Anslått høyde','photo-5997':'Fotohøyde','dom-416':'DOM-høyde',membrane:'Flatt tak',tile:'Takstein',sheet:'Platetak',terrace:'Terrasse',chimney:'Pipe'};

export function matches(b,filter,query){
  const i=b.inspection;
  if(filter==='deviation'){
    if(!Object.values(differences(i?.profile)).some(x=>Math.abs(x)>=2))return false;
  }else if(filter!=='all'&&(!i||!(filter===i.height_source||filter===i.roof||i[filter]===true)))return false;
  return [b.id,b.site,i?.kind,kinds[i?.kind],roofs[i?.roof],sources[i?.height_source]]
    .join(' ').toLowerCase().includes(query.trim().toLowerCase());
}
export function report(buildings,{filter='all',query='',offset=0,limit=5}={}){
  const found=buildings.filter(b=>matches(b,filter,query));
  return {total:found.length,offset,displayOnly:true,buildings:found.slice(offset,offset+limit).map(b=>{
    const i=b.inspection;
    return {id:b.id,site:b.site,faces:b.faces,...(i&&{
      type:i.kind,medianSourceMinusRoof_m:differences(i.profile),center25832:i.center.map(n=>+n.toFixed(2)),height_m:+i.height.toFixed(2),
      heightSource:i.height_source,roof:i.roof,wallMaterial:i.wall_material,roofMaterial:i.roof_material,rise_m:+i.rise.toFixed(2),overhang_m:i.overhang,
      windows:i.windows,doors:i.doors,terrace:i.terrace,chimney:i.chimney
    })};
  })};
}

export function validRanges(ends,n){
  return Array.isArray(ends)&&ends.length===3&&ends[2]===n&&
    ends.every((x,i)=>Number.isSafeInteger(x)&&x>=(ends[i-1]??0));
}

export function visibleIndices(full,ends,show){
  if(!validRanges(ends,full.length/3))throw Error('Ugyldig laginndeling');
  const indices=new full.constructor(full.length);
  let count=0;
  ends.forEach((end,i)=>{
    if(!show[i])return;
    const slice=full.subarray((ends[i-1]??0)*3,end*3);
    indices.set(slice,count);count+=slice.length;
  });
  return indices.subarray(0,count);
}

// Positive values mean that the sampled surface is above the display roof.
export function differences(profile){
  const series=profile?.series;
  if(!series?.model)return {};
  const out={};
  for(const [key,values] of Object.entries(series)){
    if(key==='model'||key.startsWith('dtm-'))continue;
    const delta=values.flatMap((z,i)=>Number.isFinite(z)&&Number.isFinite(series.model[i])?[z-series.model[i]]:[]).sort((a,b)=>a-b);
    const n=delta.length;
    if(n>=5)out[key]=+((delta[Math.floor(n/2)]+delta[Math.floor((n-1)/2)])/2).toFixed(2);
  }
  return out;
}
