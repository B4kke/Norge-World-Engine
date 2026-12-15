// NVDB can supply a reference along a road instead of surveyed stripe geometry.
// Keep the source intact. Work in projected east/north metres throughout.
export function roadEdges(paths){
  const bySequence=new Map();
  for(const path of paths){
    for(const id of path.source_sequence_ids??[]){
      const key=Number(id);
      if(!bySequence.has(key))bySequence.set(key,[]);
      bySequence.get(key).push(path);
    }
  }
  const measured=paths.filter(p=>p.road_type==='source-width-overlay');
  function axis(point,link){
    let best;
    for(const path of [...(bySequence.get(Number(link?.veglenkesekvensid))??[]),...measured]){
      for(let i=1;i<path.points.length;i++){
        const [x,y]=path.points[i-1],[a,b]=path.points[i];
        const length=Math.hypot(a-x,b-y);
        if(length<.01)continue;
        const dx=(a-x)/length,dy=(b-y)/length;
        const along=Math.min(length,Math.max(0,(point[0]-x)*dx+(point[1]-y)*dy));
        const e=x+along*dx,n=y+along*dy;
        const distance=Math.hypot(e-point[0],n-point[1]);
        const score=distance+(path.road_type==='source-width-overlay'?0:1);
        if(distance<8&&(!best||score<best.score))
          best={dx,dy,e,n,score,width:path.width_m??(path.road_type==='Rundkjøring'?6:4.6)};
      }
    }
    return best;
  }
  return (features,bounds)=>features.flatMap(f=>{
    const props=f.properties,link=f.source_location?.stedfestinger?.[0];
    const side=link?.sideposisjon;
    const curb=f.source_type_id===9;
    const busLane=f.source_type_id===99&&props.Bruksområde==='Skillelinje, kollektivfelt';
    const edge=f.source_type_id===99&&(busLane||props.Type?.startsWith('Kantlinje'));
    if((curb||edge)&&f.points&&!props['Geometri, linje']&&['H','V','MH','MV'].includes(side)){
      const points=f.points.map((p,i)=>{
        const a=axis(p,link);
        if(!a)return p;
        const offset=(side.endsWith('H')?1:-1)*(side.startsWith('M')?.38:busLane?Math.min(3.05,a.width*.41):a.width*.5-(edge?.19:.04));
        const before=f.points[Math.max(0,i-1)],after=f.points[Math.min(i+1,f.points.length-1)];
        const dx=after[0]-before[0],dy=after[1]-before[1],length=Math.hypot(dx,dy);
        if(length<.01)return p;
        return [p[0]+offset*dy/length,p[1]-offset*dx/length];
      });
      if(points.every((p,i)=>p===f.points[i]))return f;
      return {...f,points,placement:'estimated-width-offset'};
    }
    if(f.source_type_id!==174&&!(f.source_type_id===519&&props.Type?.startsWith('Gangfelt')))return f;
    const point=f.point??f.points[0];
    const a=axis(point,link);
    if(!a||a.width<4)return f;
    // Separate records for each half of a divided crossing. Zebra stripes run
    // along the direction of travel, with the short dimension across the road.
    const half=a.width*.5;
    const low=side==='H'?0:-half,high=side==='V'?0:half;
    const count=Math.max(1,Math.round((high-low)/.95)),step=(high-low)/count;
    const center=f.points?[ (point[0]+f.points.at(-1)[0])*.5,(point[1]+f.points.at(-1)[1])*.5 ]:[a.e,a.n];
    return Array.from({length:count},(_,index)=>{
      const delta=low+step*(index+.5);
      const points=[-1.55,1.55].map(d=>[center[0]+d*a.dx+delta*a.dy,center[1]+d*a.dy-delta*a.dx]);
      return {...f,source_type_id:519,geometry_type:'line',points,placement:'estimated-zebra',
        properties:{...props,Type:'Gangfelt (1024)',Farge:'Hvit','Bredde, enkeltlinje':step*.51}};
    });
  }).map(f=>{
    if(!f.placement||!bounds)return f;
    const [west,south,east,north]=bounds;
    return {...f,points:f.points.map(([e,n])=>[Math.min(east,Math.max(west,e)),Math.min(north,Math.max(south,n))])};
  });
}

// For short, nearly straight island references, infer two solid refuge ends.
// Leave surveyed edges and ambiguous or multiple crossings alone.
export function refugeEnds(f,features){
  if(f.source_type_id!==9||!f.points?.length||f.properties['Geometri, linje']||
      f.source_location?.stedfestinger?.[0]?.sideposisjon!=='M'||
      !f.relations?.foreldre?.some(parent=>parent.type?.id===49))return null;
  const [e,n]=f.points[0],[x,y]=f.points.at(-1);
  const length=Math.hypot(x-e,y-n);
  if(length<5||length>20)return null;
  const dx=(x-e)/length,dy=(y-n)/length;
  const across=([a,b])=>(b-n)*dx-(a-e)*dy;
  if(f.points.some(p=>Math.abs(across(p))>.22))return null;
  const stripes=features.filter(g=>g.placement==='estimated-zebra'&&
    g.points.every(p=>Math.abs(across(p))<1.3&&Math.hypot(p[0]-e,p[1]-n)<length));
  if(!stripes.length)return null;
  const offsets=stripes.flatMap(g=>g.points.map(([a,b])=>(a-e)*dx+(b-n)*dy));
  const start=Math.min(...offsets)-.23,end=Math.max(...offsets)+.23;
  if(start<.7||end>length-.7||end-start>4.6)return null;
  const point=(along,side)=>[e+dx*along-dy*side,n+dy*along+dx*side];
  return [[0,start],[end,length]].flatMap(([a,b])=>
    [-.34,-.17,0,.17,.34].map(side=>({...f,placement:'estimated-refuge',
      points:[point(a,side),point(b,side)]})));
}

// At the west approach, the ring reference is transverse to the island.
// Align its inferred lip to the refuge instead of laying a second, isolated
// granite strip across both lanes. The end treatment is a visual estimate.
export function curbLayout(features){
  const caps=new Map();
  const layout=features.flatMap(f=>{
    const ends=refugeEnds(f,features);
    if(!ends)return f;
    if(f.source_object_id===909908662){
      const [a,b]=[ends[5],ends[9]].map(edge=>edge.points.at(-1));
      const dx=b[0]-a[0],dy=b[1]-a[1];
      const point=t=>[a[0]+dx*t+dy*.122,a[1]+dy*t-dx*.122];
      caps.set(179233657,[point(-.12),point(1.12)]);
    }
    return ends;
  });
  return layout.map(f=>f.source_type_id===9&&f.placement==='estimated-width-offset'&&caps.has(f.source_object_id)
    ?{...f,points:caps.get(f.source_object_id),placement:'estimated-refuge-cap'}:f);
}

// Derive missing pavement/kerb only along a mapped Fortau centreline.
// No inference from a bare road or a detached cycleway. Source kerbs win.
export function missingSidewalkDetails(paths,features,bounds){
  const roads=[],curbs=[],walks=[],result=[];
  const [w,s,e,n]=bounds;
  const add=(target,points,width=0)=>{for(let i=1;i<(points?.length??0);i++){
    const a=points[i-1],b=points[i],dx=b[0]-a[0],dy=b[1]-a[1],length=Math.hypot(dx,dy);
    if(length>.05)target.push({a,b,dx:dx/length,dy:dy/length,length,width});
  }};
  const distance=(p,q)=>{
    const t=Math.max(0,Math.min(q.length,(p[0]-q.a[0])*q.dx+(p[1]-q.a[1])*q.dy));
    return Math.hypot(p[0]-q.a[0]-t*q.dx,p[1]-q.a[1]-t*q.dy);
  };
  for(const p of paths)if(['Enkel bilveg','Kanalisert veg','Rundkjøring','source-width-overlay'].includes(p.road_type))
    add(roads,p.points,Math.max(2,Math.min(12,Number(p.width_m)||4.6)));
  for(const f of features){
    if(f.source_type_id===9)add(curbs,f.points);
    if(f.source_type_id===48)add(walks,f.points);
  }
  const inside=p=>p[0]>=w+.2&&p[0]<=e-.2&&p[1]>=s+.2&&p[1]<=n-.2;
  for(const path of paths){
    if(path.road_type!=='Fortau')continue;
    const width=Math.max(1,Math.min(4,Number(path.width_m)||1.8));
    const segments=[];add(segments,path.points,width);
    for(const q of segments){
      // Subdivision also prevents a long source segment from bridging a junction.
      const count=Math.ceil(q.length/3);
      for(let i=0;i<count;i++){
        const a=[q.a[0]+q.dx*q.length*i/count,q.a[1]+q.dy*q.length*i/count];
        const b=[q.a[0]+q.dx*q.length*(i+1)/count,q.a[1]+q.dy*q.length*(i+1)/count];
        const mid=[(a[0]+b[0])/2,(a[1]+b[1])/2];
        if(!inside(a)||!inside(b))continue;
        // Do not elevate a mapped footway crossing a vehicle carriageway.
        if([a,mid,b].some(p=>roads.some(r=>distance(p,r)<r.width/2+.12)))continue;
        if(!walks.some(r=>distance(mid,r)<.8)){
          result.push({source_type_id:48,geometry_type:'line',points:[a,b],
            properties:{Bredde:width},placement:'derived-mapped-sidewalk'});
        }
        const adjacent=roads.filter(r=>Math.abs(q.dx*r.dx+q.dy*r.dy)>.82&&
          distance(mid,r)<r.width/2+width/2+1.25).sort((a,b)=>distance(mid,a)-distance(mid,b))[0];
        if(!adjacent)continue;
        const side=distance([mid[0]-q.dy,mid[1]+q.dx],adjacent)<distance([mid[0]+q.dy,mid[1]-q.dx],adjacent)?1:-1;
        const offset=p=>[p[0]-q.dy*side*width/2,p[1]+q.dx*side*width/2];
        const edge=[offset(a),offset(b)],center=offset(mid);
        if(!edge.every(inside)||curbs.some(r=>distance(center,r)<.75)||
          [...edge,center].some(p=>roads.some(r=>distance(p,r)<r.width/2-.08)))continue;
        result.push({source_type_id:9,geometry_type:'line',points:edge,
          properties:{Materialtype:'Betong'},placement:'derived-mapped-sidewalk-kerb'});
      }
    }
  }
  return result;
}
