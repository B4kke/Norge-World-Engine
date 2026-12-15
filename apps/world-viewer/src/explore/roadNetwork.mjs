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
      const midpoint=[(a[0]+b[0])/2,(a[1]+b[1])/2];let match=null,best=1.5;
      for(const q of mapped)for(let j=1;j<q.points.length;j++){
        const u=q.points[j-1],v=q.points[j],dx=v[0]-u[0],dy=v[1]-u[1];
        const t=Math.max(0,Math.min(1,((midpoint[0]-u[0])*dx+(midpoint[1]-u[1])*dy)/(dx*dx+dy*dy||1)));
        const d=dist(midpoint,[u[0]+t*dx,u[1]+t*dy]);if(d<best){best=d;match=q;}
      }
      const width=Math.max(2.4,Math.min(12,Number(match?.width_m??p.width_m)||4.6));
      const source=match?.width_source_object_id==null?null:String(match.width_source_object_id);
      const n=node([a[0]-origin[0],origin[1]-a[1]]),m=node([b[0]-origin[0],origin[1]-b[1]]);
      if(direction!==-1)add(n,m,p,parking,width,source);
      if(direction!==1)add(m,n,p,parking,width,source);
    }
  }
  const neighbours=new Map(nodes.map(n=>[n.id,new Set()]));
  for(const e of edges){neighbours.get(e.a.id).add(e.b.id);neighbours.get(e.b.id).add(e.a.id);}
  for(const n of nodes)n.junction=neighbours.get(n.id).size>=3;
  return {nodes,edges};
}
const hash=n=>((Math.imul(n+17,2654435761)>>>0)/4294967296);
export function networkTrips(graph,limit=26){
  const used=new Set(),trips=[];
  // One seed per 110 m cell before choosing another; parking aisles have
  // much lower selection probability and never monopolize the actor budget.
  const cells=new Set();
  const order=graph.edges.filter(e=>e.b.out.some(x=>x.b!==e.a))
    .sort((a,b)=>(hash(a.id)+(a.parking?1.5:0))-(hash(b.id)+(b.parking?1.5:0)));
  function extend(first,seed,previous=[]){
    const chain=[first],seen=new Set(previous);seen.add(first.id);let length=first.length;
    while(length<420&&chain.length<180){
      const last=chain.at(-1);
      const choices=last.b.out.filter(e=>e.b!==last.a&&!seen.has(e.id));
      if(!choices.length)break;
      choices.sort((a,b)=>(hash(a.id+seed)+(a.parking?2:0))-(hash(b.id+seed)+(b.parking?2:0)));
      const e=choices[0];chain.push(e);seen.add(e.id);length+=e.length;
    }
    return {chain,length};
  }
  function points(chain){
    const tuple=(node,e)=>[...node.point,e.width>=5.6?e.width*.23:0,e.speed,e.source,null,e.surface,e.advisory,node.junction?node.id:null];
    return [tuple(chain[0].a,chain[0]),...chain.map(e=>tuple(e.b,e))];
  }
  for(const e of order){
    if(trips.length>=limit)break;
    const key=e.a.point.map(v=>Math.floor(v/110)).join(':');
    if(cells.has(key)||used.has(e.id)||e.parking&&hash(e.id+91)>.12)continue;
    const {chain,length}=extend(e,e.id);
    if(length<65)continue;
    cells.add(key);chain.forEach(x=>used.add(x.id));
    trips.push({points:points(chain),parking:chain.every(x=>x.parking),chain,
      continuation(seed){
        const last=this.chain.at(-1), choices=last.b.out.filter(x=>x.b!==last.a);
        if(!choices.length)return null;
        choices.sort((a,b)=>(hash(a.id+seed)+(a.parking?2:0))-(hash(b.id+seed)+(b.parking?2:0)));
        const next=extend(choices[0],seed,this.chain.map(x=>x.id));
        return {points:points(next.chain),chain:next.chain};
      }});
  }
  return trips;
}
