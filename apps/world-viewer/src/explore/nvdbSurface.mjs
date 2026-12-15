import {speedIndex} from './nvdbSpeed.mjs';
const EPS=1e-9;
export function widthSurfaces(rules,features){
  const index=speedIndex(rules),result=new Map(),conflicts=new Set();
  function match(loc){
    const start=loc.start_position,end=loc.end_position;
    if(!Number.isFinite(start)||!Number.isFinite(end)||start<0||end>1||end<=start)return null;
    const relevant=(index.get(loc.sequence_id)??[]).filter(r=>r.end>start+EPS&&r.start<end-EPS);
    if(!relevant.length||relevant.some(r=>r.unrestricted!==true||!['asphalt','gravel'].includes(r.surface)))return null;
    const material=relevant[0].surface;
    if(relevant.some(r=>r.surface!==material))return null;
    let cursor=start;
    for(const r of relevant.slice().sort((a,b)=>a.start-b.start)){
      if(r.start>cursor+EPS)return null;
      cursor=Math.max(cursor,r.end);
    }
    return cursor>=end-EPS?material:null;
  }
  for(const f of features??[]){
    if(f.source_object_id==null)continue;
    const key=String(f.source_object_id),values=(f.locations??[]).map(match);
    const value=values.length&&values.every(v=>v!==null&&v===values[0])?values[0]:null;
    if(result.has(key)&&result.get(key)!==value)conflicts.add(key);
    result.set(key,value);
  }
  for(const key of conflicts)result.set(key,null);
  return result;
}
export function segmentSurface(a,b){
  return a?.[4]!=null&&a[4]===b?.[4]&&a[6]===b[6]&&['asphalt','gravel'].includes(a[6])?a[6]:null;
}
