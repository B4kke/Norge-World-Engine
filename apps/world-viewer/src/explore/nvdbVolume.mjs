// Only homogeneous, complete coverage with explicitly bidirectional ÅDT.
import {speedIndex} from './nvdbSpeed.mjs';
const EPS=1e-9;
export function widthVolumes(rules,features){
  const index=speedIndex(rules),result=new Map(),conflict=new Set();
  function match(loc){
    const start=loc.start_position,end=loc.end_position;
    if(!Number.isFinite(start)||!Number.isFinite(end)||start<0||end>1||end<=start)return null;
    const candidates=(index.get(loc.sequence_id)??[]).filter(r=>r.end>start+EPS&&r.start<end-EPS);
    if(!candidates.length||candidates.some(r=>r.unrestricted!==true||!Number.isInteger(r.year)||!Number.isInteger(r.aadt)||r.aadt<0))return null;
    const {aadt,year}=candidates[0];
    if(candidates.some(r=>r.aadt!==aadt||r.year!==year))return null;
    let cursor=start;
    for(const r of candidates.slice().sort((a,b)=>a.start-b.start)){
      if(r.start>cursor+EPS)return null;
      cursor=Math.max(cursor,r.end);
    }
    return cursor>=end-EPS?{aadt,year}:null;
  }
  const equal=(a,b)=>a===b||Boolean(a&&b&&a.aadt===b.aadt&&a.year===b.year);
  for(const f of features??[]){
    if(f.source_object_id==null)continue;
    const key=String(f.source_object_id),values=(f.locations??[]).map(match);
    const v=values.length&&values.every(x=>x&&equal(x,values[0]))?values[0]:null;
    if(result.has(key)&&!equal(result.get(key),v))conflict.add(key);
    result.set(key,v);
  }
  for(const key of conflict)result.set(key,null);
  return result;
}
export function routeVolume(points,volumes){
  // Current paired demo routes only. Ignore non-source connector lengths,
  // but require every measured width segment to have homogeneous same-year
  // coverage; weighted mean is a simulation estimate, not a new ÅDT fact.
  let sum=0,length=0,year=null;
  for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i];
    if(a[4]==null||a[4]!==b[4])continue;
    const d=Math.hypot(a[0]-b[0],a[1]-b[1]);
    if(d<.005)continue;
    const value=volumes.get(a[4]);
    if(!value||year!==null&&value.year!==year)return null;
    year=value.year;length+=d;sum+=value.aadt*d;
  }
  return length?{aadt:sum/length,year,coveredLength:length}:null;
}
