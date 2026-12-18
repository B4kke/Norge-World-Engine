// Match only a complete, unambiguous NVDB linear-reference interval.
// Geometry proximity, guessed direction and lane-specific values are not evidence.
const EPS=1e-9;
function interval(sequence,start,end){
  return Number.isSafeInteger(sequence)&&sequence>0&&Number.isFinite(start)&&
    Number.isFinite(end)&&start>=0&&end<=1&&end-start>EPS;
}
export function speedIndex(rules=[]){
  const bySequence=new Map();
  for(const r of rules){
    if(!interval(r.sequence_id,r.start,r.end))continue;
    const list=bySequence.get(r.sequence_id)??[];
    list.push(r);bySequence.set(r.sequence_id,list);
  }
  return bySequence;
}
function speedForInterval(index,loc){
  const {sequence_id,start_position:start,end_position:end}=loc;
  if(!interval(sequence_id,start,end))return null;
  const candidates=(index.get(sequence_id)??[]).filter(r=>r.end>start+EPS&&r.start<end-EPS);
  // Any direction/lane-specific, unknown or contradictory overlapping record
  // makes this direction-independent lookup unsafe.
  if(!candidates.length||candidates.some(r=>r.unrestricted!==true||
    !Number.isInteger(r.kmh)||r.kmh<10||r.kmh>130))return null;
  const kmh=candidates[0].kmh;
  if(candidates.some(r=>r.kmh!==kmh))return null;
  let cursor=start;
  for(const r of candidates.slice().sort((a,b)=>a.start-b.start)){
    if(r.start>cursor+EPS)return null;
    cursor=Math.max(cursor,r.end);
  }
  return cursor>=end-EPS?kmh:null;
}
export function widthSpeedLimits(rules,widthFeatures){
  const index=speedIndex(rules),limits=new Map(),ambiguous=new Set();
  for(const f of widthFeatures??[]){
    if(f.source_object_id==null)continue;
    const id=String(f.source_object_id);
    const values=(f.locations??[]).map(loc=>speedForInterval(index,loc));
    const speed=values.length&&values.every(v=>v!==null&&v===values[0])?values[0]:null;
    if(limits.has(id)&&limits.get(id)!==speed)ambiguous.add(id);
    limits.set(id,speed);
  }
  for(const id of ambiguous)limits.set(id,null);
  return limits;
}
// Point tuples hold [x,z,lane,kmh,sourceWidthId]. Only intervals whose
// endpoints come from the same source object inherit its limit.
export function segmentSpeed(a,b){
  return a?.[4]!=null&&a[4]===b?.[4]&&Number.isInteger(a[3])&&a[3]===b[3]&&
    a[3]>=10&&a[3]<=130?a[3]:null;
}
