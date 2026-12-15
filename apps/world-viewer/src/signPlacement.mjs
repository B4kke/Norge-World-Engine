// Engine-independent placement on projected metre coordinates.
// A failed placement is explicit: never fall back to the road centreline.
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
export function projectSegment(p,a,b){
  const dx=b[0]-a[0],dy=b[1]-a[1],l2=dx*dx+dy*dy;
  if(l2<1e-9)return {point:a,distance:distance(p,a)};
  const t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/l2));
  const point=[a[0]+t*dx,a[1]+t*dy];
  return {point,distance:distance(p,point)};
}
function polygonDistance(p,ring){
  let inside=false,edge=Infinity;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
    const a=ring[j],b=ring[i];
    edge=Math.min(edge,projectSegment(p,a,b).distance);
    if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])inside=!inside;
  }
  return inside?0:edge;
}
// Broad-phase boxes keep candidate scoring independent of world size.
export function createSignClearance(roads,walks=[],buildings=[]){
  const grid=new Map(),size=24;
  function add(a,b,pad,kind,shape){
    if(![...a,...b,pad].every(Number.isFinite))return;
    const entry={kind,shape,pad};
    for(let x=Math.floor((Math.min(a[0],b[0])-pad-2)/size);x<=Math.floor((Math.max(a[0],b[0])+pad+2)/size);x++)
      for(let y=Math.floor((Math.min(a[1],b[1])-pad-2)/size);y<=Math.floor((Math.max(a[1],b[1])+pad+2)/size);y++){
        const key=x+':'+y;if(!grid.has(key))grid.set(key,[]);grid.get(key).push(entry);
      }
  }
  for(const s of roads)add(s.a,s.b,s.halfWidthM,'road',s);
  for(const s of walks)add(s.a,s.b,s.halfWidthM,'walk',s);
  for(const b of buildings){
    const ring=b.polygon??b;if(!Array.isArray(ring)||ring.length<3||!ring.every(p=>Array.isArray(p)&&p.slice(0,2).every(Number.isFinite)))continue;
    const xs=ring.map(p=>p[0]),ys=ring.map(p=>p[1]);
    add([Math.min(...xs),Math.min(...ys)],[Math.max(...xs),Math.max(...ys)],.25,'building',ring);
  }
  return (p,radius=.65)=>{
    let road=Infinity,walk=Infinity,building=Infinity;
    for(const e of grid.get(Math.floor(p[0]/size)+':'+Math.floor(p[1]/size))??[]){
      if(e.kind==='building')building=Math.min(building,polygonDistance(p,e.shape));
      else {
        const d=projectSegment(p,e.shape.a,e.shape.b).distance-e.pad;
        if(e.kind==='road')road=Math.min(road,d);else walk=Math.min(walk,d);
      }
    }
    return {safe:road>=radius&&building>=radius&&walk>=.22,road,walk,building};
  };
}
export function solveSignPlacement({point,axis,halfWidth=3.5,side=null,facing=[],clearance,radius=.65,valid=()=>true}){
  if(!axis?.tangentEN||!axis.closestEN)return {pointEN:point,clearanceUnresolved:!valid(point)||!clearance(point,radius).safe,movedM:0};
  const [tx,ty]=axis.tangentEN,left=[-ty,tx],signed=axis.signedLateralM;
  const sourceSide=side==='H'?-1:side==='V'?1:null;
  const facingSide=facing.join(' ').toLowerCase().includes('mot metreringsretning')?1:-1;
  const preferred=sourceSide??(Math.abs(signed)>=1.2?Math.sign(signed):facingSide);
  const target=halfWidth+Math.max(1,radius+.2);
  const candidate=(p,sign)=>({pointEN:p,movedM:distance(point,p),sideSign:sign,targetLateralM:target,keptSourceLateral:distance(point,p)<.01,clearanceUnresolved:false});
  // Keep a real roadside point rather than snapping it to an arbitrary offset.
  if(Math.abs(signed)>=target&&(!sourceSide||sourceSide===Math.sign(signed))&&valid(point)&&clearance(point,radius).safe)return candidate(point,Math.sign(signed));
  let best=null;
  const sides=sourceSide?[preferred]:[preferred,-preferred];
  for(const sign of sides)for(const along of [0,1,-1,2,-2,3,-3,4,-4,5,-5,6,-6])for(let out=0;out<=9;out+=.5){
    const p=[axis.closestEN[0]+tx*along+left[0]*sign*(target+out),axis.closestEN[1]+ty*along+left[1]*sign*(target+out)];
    if(!valid(p))continue;
    const c=clearance(p,radius);if(!c.safe)continue;
    const score=distance(point,p)+Math.abs(along)*1.7+out*.35+(sign!==preferred?12:0);
    if(!best||score<best.score)best={score,...candidate(p,sign)};
  }
  return best??{pointEN:point,movedM:0,sideSign:preferred,targetLateralM:target,keptSourceLateral:false,clearanceUnresolved:true};
}

// Test against the same projected triangles actually rendered as asphalt.
// A centreline width approximation alone misses irregular junction aprons.
export function createPavementClearance(layers){
  const cells=new Map(),size=12;
  for(const {coords,bounds} of layers){
    if(!Array.isArray(coords)||!bounds)continue;
    const [west,, ,north]=bounds;
    for(let i=0;i+5<coords.length;i+=6){
      const ring=[0,2,4].map(j=>[west+coords[i+j]*.01,north-coords[i+j+1]*.01]);
      if(!ring.flat().every(Number.isFinite))continue;
      const xs=ring.map(p=>p[0]),ys=ring.map(p=>p[1]);
      for(let x=Math.floor((Math.min(...xs)-3)/size);x<=Math.floor((Math.max(...xs)+3)/size);x++)
        for(let y=Math.floor((Math.min(...ys)-3)/size);y<=Math.floor((Math.max(...ys)+3)/size);y++){
          const k=x+':'+y;if(!cells.has(k))cells.set(k,[]);cells.get(k).push(ring);
        }
    }
  }
  return (p,r=.3)=>!(cells.get(Math.floor(p[0]/size)+':'+Math.floor(p[1]/size))??[]).some(ring=>polygonDistance(p,ring)<Math.min(3,r));
}
