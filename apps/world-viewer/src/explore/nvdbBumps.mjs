// Derive route-level speed-bump advisories only from compatible source
// road references AND explicit point geometry. No fabricated bump shape.
export function routeBumps(points,widthFeatures,features,origin){
  const widths=new Map();
  for(const f of widthFeatures??[]){
    const id=String(f.source_object_id),list=widths.get(id)??[];
    list.push(...(f.locations??[]));widths.set(id,list);
  }
  const results=[];
  for(const f of features??[]){
    if(f.type_id!==103||f.geometry?.type!=='Point'||f.geometry.coordinates?.length!==2)continue;
    const [e,n]=f.geometry.coordinates;
    if(!Number.isFinite(e)||!Number.isFinite(n))continue;
    const x=e-origin[0],z=origin[1]-n;
    const refs=(f.location?.stedfestinger??[]).filter(l=>Number.isSafeInteger(l.veglenkesekvensid)&&
      Number.isFinite(l.relativPosisjon)&&l.relativPosisjon>=0&&l.relativPosisjon<=1&&
      (l.retning==null||l.retning==='BEGGE')&&!l.kjørefelt?.length);
    if(!refs.length)continue;
    let distance=0,best=null;
    for(let i=1;i<points.length;i++){
      const a=points[i-1],b=points[i],dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz);
      if(len<.005)continue;
      if(a[4]!=null&&a[4]===b[4]&&(widths.get(a[4])??[]).some(w=>refs.some(r=>
        w.sequence_id===r.veglenkesekvensid&&r.relativPosisjon>=w.start_position&&r.relativPosisjon<=w.end_position))){
        const t=Math.max(0,Math.min(1,((x-a[0])*dx+(z-a[1])*dz)/(len*len)));
        const d=Math.hypot(x-a[0]-t*dx,z-a[1]-t*dz);
        if(d<=4&&(!best||d<best.d))best={m:distance+t*len,d};
      }
      distance+=len;
    }
    if(best)results.push({id:f.id,m:best.m,advisoryMps:5});
  }
  return results.sort((a,b)=>a.m-b.m||a.id-b.id);
}
