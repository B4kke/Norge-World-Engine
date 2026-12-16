// Paired social state; no teleport, path edits, or safety override.
const key=p=>'citizen:'+p.style;
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
export function beginConversation(a,b,time,duration){
  const first=a.style<b.style?a:b;
  const id=key(first)+':'+key(first===a?b:a)+':'+Math.floor(time*10);
  for(const [p,other] of [[a,b],[b,a]]){
    p.socialPartner=key(other);
    p.conversation={id,start:time,end:time+duration,first:key(first),turn:'listen'};
    p.activity='social-pause';p.timer=duration;
  }
}
export function endConversation(p){
  p.socialPartner=null;p.conversation=null;p.lookYaw=null;
  if(p.activity==='social-pause'){p.activity='look-around';p.timer=Math.min(p.timer,1);}
}
export function updateConversations(people,time,pose,blocked){
  const byId=new Map(people.map(p=>[key(p),p]));
  for(const p of people){
    if(!p.socialPartner)continue;
    const other=byId.get(p.socialPartner),state=p.conversation;
    const a=pose(p),b=other?pose(other):null;
    if(!other||other.socialPartner!==key(p)||!state||other.conversation?.id!==state.id||
      p.rag||other.rag||p.timer<=0||other.timer<=0||time>=state.end||
      p.brain?.attention?.kind==='traffic'||other.brain?.attention?.kind==='traffic'||
      distance(a,b)>2.8||blocked?.((a.x+b.x)/2,(a.z+b.z)/2,.05)){
      endConversation(p);if(other?.socialPartner===key(p))endConversation(other);continue;
    }
    const slot=Math.floor(Math.max(0,time-state.start)/2.2);
    state.turn=(slot%2===0)===(state.first===key(p))?'speak':'listen';
    p.lookYaw=Math.atan2(b.x-a.x,a.z-b.z);
  }
}
// Synthetic household identity is stable for a citizen and not a real family.
// No actual residence or relationship is inferred.
export function socialProfile(p){
  return {household:'synthetic-household:'+Math.floor(p.style/3),affinity:p.profile.sociability};
}

// Groups are opportunistic social pairs, not claims about real households.
// Only a destination both can reach on existing routes is admitted.
export function coordinateGroup(a,b,network,time){
  if(a.group||b.group||a.intent!==b.intent||!['social','retail','explore'].includes(a.intent))return false;
  const selected=network.choose(a,{});
  if(!selected||selected.goal.kind==='home'||!network.plan(b,selected.goal))return false;
  const id='group:'+Math.min(a.style,b.style)+':'+Math.max(a.style,b.style)+':'+Math.floor(time);
  for(const [p,other] of [[a,b],[b,a]])p.group={id,partner:key(other),goalId:selected.goal.id,until:time+180,arrived:false,intent:p.intent};
  return true;
}
export function updateGroups(people,time){
  const byId=new Map(people.map(p=>[key(p),p]));
  for(const p of people){
    const g=p.group;if(!g)continue;
    const other=byId.get(g.partner);
    if(!other||other.group?.id!==g.id||time>=g.until||p.rag||other.rag||
      p.intent!==g.intent||other.intent!==g.intent||p.brain?.attention?.kind==='traffic'||
      other.brain?.attention?.kind==='traffic'||(g.arrived&&other.group.arrived)){
      p.group=null;if(other?.group?.id===g.id)other.group=null;
    }
  }
}
