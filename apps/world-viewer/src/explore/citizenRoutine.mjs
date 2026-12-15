// Synthetic routine policy; not actual Nannestad resident data or timetables.
// No renderer or wall-clock dependency. Time is simulation hours.
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const hash=n=>(Math.imul((n|0)+137,2654435761)>>>0)/4294967296;
export function normalizeHour(h){return Number.isFinite(h)?((h%24)+24)%24:12;}
export function worldClock(hour=null,rate=0){
  let elapsed=0;
  return {advance(dt){elapsed+=Math.max(0,Math.min(.15,dt));},hour(light='day'){
    return normalizeHour((Number.isFinite(hour)?hour:({day:12,cloudy:12,golden:17,dusk:21}[light]??12))+elapsed*clamp(rate,0,60)/3600);
  }};
}
export function initRoutine(p){
  const n=p.style;
  p.profile={chronotype:(hash(n*11)-.5)*1.5,patience:.65+hash(n*17)*.8,
    sociability:hash(n*23),fitness:.65+hash(n*31)*.7};
  p.needs={energy:.65+hash(n*7)*.35,social:hash(n*19),errand:hash(n*29)};
  p.intent='explore';p.home={id:'home:'+n,kind:'home',path:p.path,m:p.m};
  p.lastVisits={};p.acquaintances={};p.routineAge=0;
}
export function routineIntent(p,hour,rain=0){
  const h=normalizeHour(hour+p.profile.chronotype),n=p.needs;
  if(h<5.5||h>=22||n.energy<.22)return 'home';
  if(rain>.82&&p.role!=='commuter')return 'home';
  if(p.role==='commuter'&&((h>=6&&h<9.5)||(h>=15&&h<18.5)))return 'transit';
  if(p.role==='commuter'&&h>=9.5&&h<15)return 'work';
  if(p.role==='shopper'&&h>=9&&h<20)return 'retail';
  if(p.role==='jogger'&&rain<.7&&n.energy>.42&&((h>=6&&h<10)||(h>=15&&h<21)))return 'exercise';
  if((p.role==='social'||n.social>.8)&&h>=10&&h<21)return 'social';
  if(n.errand>.65&&h>=9&&h<20)return 'retail';
  return h>=20?'home':'explore';
}
export function updateNeeds(p,dt){
  const n=p.needs;if(!n)return;
  const moving=['walk','jog'].includes(p.activity);
  n.energy=clamp(n.energy+dt*(p.activity==='rest-home'?.014:p.activity==='recover'?.009:moving?-(p.activity==='jog'?.0028:.0009)/p.profile.fitness:.001),0,1);
  n.social=clamp(n.social+dt*(p.socialPartner?-.035:.0007),0,1);
  n.errand=clamp(n.errand+dt*(p.activity==='browse'?-.025:.0004),0,1);
}
export function recordVisit(p,goal){
  if(!goal)return;
  p.lastVisits[goal.id]=p.serial;
  const keys=Object.keys(p.lastVisits);if(keys.length>16)delete p.lastVisits[keys[0]];
}
export function rememberEncounter(p,other){
  const id='citizen:'+other.style;
  p.acquaintances[id]=(p.acquaintances[id]??0)+1;
  const keys=Object.keys(p.acquaintances);if(keys.length>16)delete p.acquaintances[keys[0]];
}
export function trafficDemand(hour){
  const h=normalizeHour(hour);
  const peak=(center,width)=>Math.exp(-.5*((h-center)/width)**2);
  return clamp(.22+.69*peak(8,1.45)+.4*peak(12,2.6)+.78*peak(16.5,1.7),.22,1);
}
