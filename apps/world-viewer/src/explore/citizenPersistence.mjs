// Synthetic, local-only profile state. No position/route restore or actual
// money, personal data, real ownership, network, or credentials.
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
export function initLivelihood(p){
  p.livelihood={credits:100+(p.style%11)*10,earned:0,spent:0,visits:0,workVisits:0};
}
export function completeActivity(p){
  const a=p.livelihood;if(!a)return;
  if(p.activity==='work-break'){
    a.credits=Math.min(100000,a.credits+12);a.earned=Math.min(100000,a.earned+12);a.workVisits=Math.min(100000,a.workVisits+1);
  }else if(p.activity==='browse'&&a.credits>=4){
    a.credits-=4;a.spent=Math.min(100000,a.spent+4);
  }
  if(['work-break','browse','wait-bus','rest-home','recover','look-around'].includes(p.activity))
    a.visits=Math.min(100000,a.visits+1);
}
export function profileScope(routes,namespace=''){
  // Non-cryptographic cache namespace, not authority for world geometry.
  // Include ordered geometry rather than relying on a location name.
  let a=2166136261,b=2246822519;
  function mix(v){const s=String(v);for(let i=0;i<s.length;i++){
    a=Math.imul(a^s.charCodeAt(i),16777619);b=Math.imul(b^s.charCodeAt(i),3266489917);
  }a=Math.imul(a^255,16777619);b=Math.imul(b^255,3266489917);}
  mix(namespace);
  for(const r of routes){
    mix(r.length);mix(r.walkWidth??0);
    if(Array.isArray(r.points))for(const point of r.points){mix(point[0]);mix(point[1]);}
    else for(let i=0;i<=8;i++){const v=r.pose(r.length*i/8);mix(v.x);mix(v.z);}
  }
  return 'nwe.npc.profile.v1:'+(a>>>0).toString(16)+':'+(b>>>0).toString(16)+':'+routes.length;
}
function counters(obj,limit=16,max=100000){
  if(!obj||typeof obj!=='object'||Array.isArray(obj))return {};
  return Object.fromEntries(Object.entries(obj).filter(([k,v])=>k.length<=100&&k!=='__proto__'&&k!=='constructor'&&Number.isSafeInteger(v)&&v>=0)
    .slice(-limit).map(([k,v])=>[k,Math.min(max,v)]));
}
export function encodeProfiles(people){
  return JSON.stringify({schema:1,actors:people.slice(0,256).map(p=>({id:p.style,role:p.role,
    needs:{...p.needs},acquaintances:counters(p.acquaintances),lastVisits:counters(p.lastVisits,16,100000000),
    serial:p.serial,livelihood:{...p.livelihood}}))});
}
export function restoreProfiles(people,raw){
  if(typeof raw!=='string'||raw.length>512000)return 0;
  let value;try{value=JSON.parse(raw);}catch{return 0;}
  if(value?.schema!==1||!Array.isArray(value.actors)||value.actors.length>256)return 0;
  const byId=new Map();for(const a of value.actors){
    if(!a||!Number.isSafeInteger(a.id)||byId.has(a.id))return 0;byId.set(a.id,a);
  }
  let restored=0;
  for(const p of people){
    const s=byId.get(p.style);if(!s||s.role!==p.role)continue;
    for(const k of ['energy','social','errand'])if(Number.isFinite(s.needs?.[k]))p.needs[k]=clamp(s.needs[k],0,1);
    for(const k of Object.keys(p.livelihood))if(Number.isSafeInteger(s.livelihood?.[k]))p.livelihood[k]=clamp(s.livelihood[k],0,100000);
    if(Number.isSafeInteger(s.serial))p.serial=clamp(s.serial,0,100000000);
    p.acquaintances=counters(s.acquaintances);p.lastVisits=counters(s.lastVisits,16,100000000);restored++;
  }
  return restored;
}
export function localProfileStore(routes,storage,namespace=''){
  const key=profileScope(routes,namespace);
  return {key,load(people){try{return restoreProfiles(people,storage.getItem(key));}catch{return 0;}},
    save(people){try{storage.setItem(key,encodeProfiles(people));return true;}catch{return false;}}};
}
