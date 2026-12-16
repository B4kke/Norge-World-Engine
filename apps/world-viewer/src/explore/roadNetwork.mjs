// Runtime routing over admitted centreline geometry, not width overlays.
// Only coincident vertices connect; geometric crossings alone never create junctions.
// Direction/access fields are optional in the current pinned artefact.
const ROAD=new Set(['Enkel bilveg','Kanalisert veg','Parkeringsveg','Parkeringsområde']);
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
export function buildRoadNetwork(paths,origin,limits=new Map(),surfaces=new Map(),restrictions=[]){
  const nodes=[],edges=[],cells=new Map(),seen=new Set(),widths=new Map();
  const cell=p=>[Math.floor(p[0]/.3),Math.floor(p[1]/.3)];
  const restricted=new Set();
  function visit(o){if(!o||typeof o!=='object')return;for(const [k,v] of Object.entries(o)){
    if(k.toLowerCase()==='veglenkesekvensid'||k==='sequence_id')restricted.add(String(v));
    else visit(v);
  }}
  for(const f of restrictions)if([573,977,856].includes(f.type_id))visit(f.location);
  for(const p of paths)if(p.road_type==='source-width-overlay')for(const s of p.source_sequence_ids??[]){
    const k=String(s);if(!widths.has(k))widths.set(k,[]);widths.get(k).push(p);
  }
  function node(p){
    const [a,b]=cell(p);let best=null;
    for(let x=a-1;x<=a+1;x++)for(let z=b-1;z<=b+1;z++)for(const n of cells.get(x+':'+z)??[])
      if(dist(n.point,p)<=.3&&(!best||dist(n.point,p)<dist(best.point,p)))best=n;
    if(best)return best;
    const n={id:nodes.length,point:p,out:[]},key=a+':'+b;
    nodes.push(n);if(!cells.has(key))cells.set(key,[]);cells.get(key).push(n);return n;
  }
  function add(a,b,p,parking,width,source){
    if(a===b||dist(a.point,b.point)<.05)return;
    const key=a.id+':'+b.id;if(seen.has(key))return;seen.add(key);
    const e={id:edges.length,a,b,length:dist(a.point,b.point),parking,width,source,
      speed:limits.get(source)??null,advisory:parking?10:width<4?20:null,surface:surfaces.get(source)??null};
    edges.push(e);a.out.push(e);
  }
  for(const p of paths){
    if(!ROAD.has(p.road_type)||!Array.isArray(p.points)||p.points.length<2||
       p.access==='no'||p.access==='private'||p.motor_vehicle==='no'||
       (p.source_sequence_ids??[]).some(s=>restricted.has(String(s))))continue;
    const direction=p.oneway===true||p.oneway==='yes'||p.oneway==='1'?1:p.oneway===-1||p.oneway==='-1'?-1:0;
    const parking=/parker/i.test(p.road_type+' '+(p.service??'')+' '+(p.highway??''))||p.service==='parking_aisle';
    const mapped=(p.source_sequence_ids??[]).flatMap(s=>widths.get(String(s))??[]);
    for(let i=1;i<p.points.length;i++){
      const a=p.points[i-1],b=p.points[i];if(!a?.slice(0,2).every(Number.isFinite)||!b?.slice(0,2).every(Number.isFinite))continue;
      // Project only near-parallel, nearby overlay segments onto this
      // centreline segment. Split at coverage endpoints, not at a midpoint
      // chosen for the entire source segment. No extrapolation past coverage.
      const dx=b[0]-a[0],dy=b[1]-a[1],length=Math.hypot(dx,dy);
      if(length<.05)continue;
      const along=p=>((p[0]-a[0])*dx+(p[1]-a[1])*dy)/length;
      const cross=p=>((p[0]-a[0])*dy-(p[1]-a[1])*dx)/length;
      const coverage=[],cuts=[0,length];
      for(const q of mapped)for(let j=1;j<(q.points?.length??0);j++){
        const u=q.points[j-1],v=q.points[j];
        if(!u?.slice(0,2).every(Number.isFinite)||!v?.slice(0,2).every(Number.isFinite))continue;
        const seg=dist(u,v),x=along(u),y=along(v);
        if(seg<.05||Math.abs(y-x)/seg<.95||Math.max(Math.abs(cross(u)),Math.abs(cross(v)))>1.5)continue;
        const lo=Math.max(0,Math.min(x,y)),hi=Math.min(length,Math.max(x,y));
        if(hi-lo<.35)continue;
        coverage.push({lo,hi,q});cuts.push(lo,hi);
      }
      // Avoid manufacturing sub-weld-length edges. Such tiny slivers are
      // conservative unknown rather than extending an admitted interval.
      const split=[0];
      for(const x of cuts.sort((a,b)=>a-b))if(x-split.at(-1)>=.35&&length-x>=.35)split.push(x);
      split.push(length);
      const point=x=>[a[0]+dx*x/length-origin[0],origin[1]-a[1]-dy*x/length];
      for(let j=1;j<split.length;j++){
        const lo=split[j-1],hi=split[j];
        const overlaps=coverage.filter(x=>x.hi>lo+1e-6&&x.lo<hi-1e-6);
        // Merge adjacent fragments from the same overlay object before
        // testing full coverage; conflicting source objects stay unknown.
        const candidates=[...new Set(overlaps.map(x=>x.q))];
        let match=null;
        if(candidates.length===1){
          let cursor=lo;
          for(const x of overlaps.sort((a,b)=>a.lo-b.lo)){
            if(x.lo>cursor+1e-6)break;cursor=Math.max(cursor,x.hi);
          }
          if(cursor>=hi-1e-6)match=candidates[0];
        }
        const width=Math.max(2.4,Math.min(12,Number(match?.width_m??p.width_m)||4.6));
        const source=match?.width_source_object_id==null?null:String(match.width_source_object_id);
        const n=node(point(lo)),m=node(point(hi));
        if(direction!==-1)add(n,m,p,parking,width,source);
        if(direction!==1)add(m,n,p,parking,width,source);
      }
    }
  }
  const neighbours=new Map(nodes.map(n=>[n.id,new Set()]));
  for(const e of edges){neighbours.get(e.a.id).add(e.b.id);neighbours.get(e.b.id).add(e.a.id);}
  for(const n of nodes)n.junction=neighbours.get(n.id).size>=3;
  return {nodes,edges};
}
const hash=n=>((Math.imul(n+17,2654435761)>>>0)/4294967296);
// Directed non-backtracking viability. Repeatedly remove edges with no
// legal forward successor. Surviving edges can reach a directed cycle;
// no inferred U-turn, private road, or geometric crossing is introduced.
export function continuingEdges(graph){
  const active=new Set(graph.edges.map(e=>e.id)),remaining=new Map(),incoming=new Map(),queue=[];
  for(const e of graph.edges){
    const count=e.b.out.filter(x=>x.b!==e.a).length;
    remaining.set(e.id,count);if(!count)queue.push(e);
    if(!incoming.has(e.b))incoming.set(e.b,[]);incoming.get(e.b).push(e);
  }
  for(let i=0;i<queue.length;i++){
    const e=queue[i];if(!active.delete(e.id))continue;
    for(const prior of incoming.get(e.a)??[]){
      if(!active.has(prior.id)||prior.a===e.b)continue;
      const count=remaining.get(prior.id)-1;remaining.set(prior.id,count);
      if(!count)queue.push(prior);
    }
  }
  return active;
}
export function networkTrips(graph,limit=26){
  const viable=continuingEdges(graph);
  const used=new Set(),trips=[];
  // One seed per 110 m cell before choosing another; parking aisles have
  // much lower selection probability and never monopolize the actor budget.
  const cells=new Set();
  const order=graph.edges.filter(e=>e.b.out.some(x=>x.b!==e.a))
    .sort((a,b)=>Number(!viable.has(a.id))-Number(!viable.has(b.id))||(hash(a.id)+(a.parking?1.5:0))-(hash(b.id)+(b.parking?1.5:0)));
  function successors(last,seed,seen){
    const all=last.b.out.filter(e=>e.b!==last.a);
    const forward=all.filter(e=>viable.has(e.id));
    // Prefer continuing routes; revisiting a real directed cycle is valid.
    // Finite routes still use unused edges only and stop safely at the end.
    const choices=forward.length?forward:all.filter(e=>!seen.has(e.id));
    return choices.sort((a,b)=>(Number(seen.has(a.id))-Number(seen.has(b.id)))||
      (hash(a.id+seed)+(a.parking?2:0))-(hash(b.id+seed)+(b.parking?2:0)));
  }
  function extend(first,seed,previous=[]){
    const chain=[first],seen=new Set(previous);seen.add(first.id);let length=first.length;
    while(length<420&&chain.length<180){
      const last=chain.at(-1);
      const choices=successors(last,seed,seen);
      if(!choices.length)break;
      const e=choices[0];chain.push(e);seen.add(e.id);length+=e.length;
    }
    return {chain,length};
  }
  function points(chain){
    const tuple=(node,e)=>[...node.point,e.width>=5.6?e.width*.23:0,e.speed,e.source,null,e.surface,e.advisory,node.junction?node.id:null,true];
    return [tuple(chain[0].a,chain[0]),...chain.map(e=>tuple(e.b,e))];
  }
  for(const e of order){
    if(trips.length>=limit)break;
    const key=e.a.point.map(v=>Math.floor(v/110)).join(':');
    if(cells.has(key)||used.has(e.id)||e.parking&&hash(e.id+91)>.12)continue;
    const {chain,length}=extend(e,e.id);
    if(length<65)continue;
    cells.add(key);chain.forEach(x=>used.add(x.id));
    trips.push({points:points(chain),parking:chain.every(x=>x.parking),chain,continuing:viable.has(chain.at(-1).id),
      continuation(seed){
        const last=this.chain.at(-1),previous=new Set(this.chain.map(x=>x.id)),choices=successors(last,seed,previous);
        if(!choices.length)return null;
        const next=extend(choices[0],seed,this.chain.map(x=>x.id));
        return {points:points(next.chain),chain:next.chain,continuing:viable.has(next.chain.at(-1).id)};
      }});
  }
  return trips;
}
