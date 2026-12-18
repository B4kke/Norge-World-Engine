// Optional PR91 bridge. No renderer dependency; same data can feed Unreal.
const finite=Number.isFinite;
const pair=a=>Array.isArray(a)&&a.length===2&&a.every(finite);
export function validateTreePlan(plan){
  if(plan?.schema!=='nwe.tree-runtime-plan/1'||plan.status!=='EXPERIMENT_ONLY'||plan.horizontal_crs!=='EPSG:25832'||plan.vertical_datum!=='NN2000'||!Array.isArray(plan.trees)||plan.trees.length>200000)throw Error('NWE_TREE_PLAN_CONTRACT');
  const ids=new Set();
  for(const f of plan.trees){
    if(!Number.isSafeInteger(f.crown_id)||f.crown_id<=0||ids.has(f.crown_id)||!pair(f.root_xy)||!pair(f.anchor_xy)||
       ![f.root_ground_z_m,f.anchor_ground_z_m,f.height_m,f.crown_base_m,f.crown_top_m,f.crown_diameter_major_m,f.trunk_radius_m].every(finite)||
       f.height_m<2.5||f.height_m>60||f.crown_base_m<=0||f.crown_top_m<=f.crown_base_m||f.crown_top_m>70||f.crown_diameter_major_m<.5||f.crown_diameter_major_m>45||f.trunk_radius_m<=0||f.trunk_radius_m>1||f.anchor_ground_z_m+f.crown_base_m<=f.root_ground_z_m||
       !['narrow-tapered','raised-crown','broad-crown','unknown'].includes(f.shape_group)||!Array.isArray(f.sections)||f.sections.length<3||f.sections.length>10||
       !f.sections.every((s,i,a)=>pair(s.center_xy)&&[s.height_m,s.radius_major_m,s.radius_minor_m,s.azimuth_deg].every(finite)&&s.radius_major_m>0&&s.radius_minor_m>0&&s.radius_minor_m<=s.radius_major_m&&s.radius_major_m<=22.5&&s.height_m>0&&s.height_m<=f.crown_top_m&&Math.hypot(s.center_xy[0]-f.anchor_xy[0],s.center_xy[1]-f.anchor_xy[1])<=30&&(!i||s.height_m>a[i-1].height_m)))throw Error('NWE_TREE_PLAN_RECORD');
    ids.add(f.crown_id);
  }
  return plan;
}
// Only replace a mutually unambiguous existing crown. Never add unverified
// trees or delete unmatched trees. No nearest-neighbour guessing across gaps.
export function matchTreePlan(crowns,plan,{groundAt,clear,limit=1.5,maxGroundDelta=.35}){
  validateTreePlan(plan);
  const cells=new Map(),key=(x,y)=>Math.floor(x/limit)+':'+Math.floor(y/limit);
  crowns.forEach(([x,y],id)=>{const k=key(x,y);if(!cells.has(k))cells.set(k,[]);cells.get(k).push(id);});
  const requests=new Map();let ambiguous=0,blocked=0,unmatched=0;
  for(const f of plan.trees){
    const [x,y]=f.anchor_xy, candidates=[];
    const a=Math.floor(x/limit),b=Math.floor(y/limit);
    for(let i=a-1;i<=a+1;i++)for(let j=b-1;j<=b+1;j++)for(const id of cells.get(i+':'+j)??[]){
      const c=crowns[id];if(Math.hypot(c[0]-x,c[1]-y)<=limit)candidates.push(id);
    }
    if(candidates.length!==1){if(candidates.length)ambiguous++;else unmatched++;continue;}
    const [e,n]=f.root_xy,z=groundAt(e,n);
    if(!finite(z)||Math.abs(z-f.root_ground_z_m)>maxGroundDelta||Math.hypot(e-x,n-y)>limit||!clear(e,n,f.trunk_radius_m)){blocked++;continue;}
    const id=candidates[0];if(!requests.has(id))requests.set(id,[]);requests.get(id).push(f);
  }
  const fits=new Map();
  for(const [id,a] of requests){if(a.length===1)fits.set(id,a[0]);else ambiguous+=a.length;}
  return {fits,stats:{input:plan.trees.length,matched:fits.size,ambiguous,blocked,unmatched}};
}
export const fitKind=(f,fallback)=>f.shape_group==='narrow-tapered'?3:f.shape_group==='raised-crown'?2:f.shape_group==='broad-crown'?(fallback===0||fallback===1?fallback:0):fallback;
const lerp=(a,b,t)=>a+(b-a)*t;
function at(sections,h){
  let i=sections.findIndex(s=>s.height_m>=h);
  if(i===0)return sections[0];if(i<0)return sections.at(-1);
  const a=sections[i-1],b=sections[i],t=(h-a.height_m)/(b.height_m-a.height_m);
  const delta=((b.azimuth_deg-a.azimuth_deg+270)%180)-90;
  return {center_xy:[lerp(a.center_xy[0],b.center_xy[0],t),lerp(a.center_xy[1],b.center_xy[1],t)],
    radius_major_m:lerp(a.radius_major_m,b.radius_major_m,t),radius_minor_m:lerp(a.radius_minor_m,b.radius_minor_m,t),azimuth_deg:a.azimuth_deg+delta*t};
}
// Normalized GLB uses Y-up. Source radial envelope is sampled per height
// from existing asset vertices. Warp all meshes continuously together,
// avoiding disconnected branches; independent lower-stem radius proxy.
export function sourceEnvelope(positions){
  const bins=Array(16).fill(0);let max=0;
  for(const [x,y,z] of positions){if(![x,y,z].every(finite))throw Error('NWE_TREE_SOURCE');const r=Math.hypot(x,z);const i=Math.max(0,Math.min(15,Math.floor(y*16)));bins[i]=Math.max(bins[i],r);max=Math.max(max,r);}
  if(max<=0)throw Error('NWE_TREE_SOURCE_EMPTY');
  const stem=Math.max(.002,bins[0]);const crownBase=Math.max(.12,Math.min(.75,(bins.findIndex(r=>r>=max*.35)+.5)/16));
  return {bins:bins.map(r=>Math.max(r,max*.025)),stem,crownBase,max};
}
export function treeWarp(fit,env){
  const h=Math.max(fit.height_m,fit.anchor_ground_z_m+fit.crown_top_m-fit.root_ground_z_m);
  const [e,n]=fit.root_xy,base=fit.anchor_ground_z_m-fit.root_ground_z_m+fit.crown_base_m;
  const top=fit.anchor_ground_z_m-fit.root_ground_z_m+fit.crown_top_m;
  if(!finite(h)||base<=0||top<=base)throw Error('NWE_TREE_WARP_HEIGHT');
  // Precompute a dense, continuous 1D warp table. Every mesh and vertex
  // uses identical coefficients, preserving connected source geometry.
  const table=Array.from({length:129},(_,i)=>{
    const y=i/128, t=Math.max(0,Math.min(1,(y-env.crownBase)/(1-env.crownBase)));
    const s=at(fit.sections,lerp(fit.crown_base_m,fit.crown_top_m,t));
    const b=Math.max(0,Math.min(15,y*16-.5)),j=Math.floor(b),rad=lerp(env.bins[j],env.bins[Math.min(15,j+1)],b-j);
    const blend=Math.max(0,Math.min(1,y/env.crownBase));
    const k=blend*blend*(3-2*blend);
    const stem=fit.trunk_radius_m*(1-.45*blend)/env.stem;
    const rx=lerp(stem,s.radius_major_m/rad,k),rz=lerp(stem,s.radius_minor_m/rad,k);
    const cx=(s.center_xy[0]-e)*k,cz=(n-s.center_xy[1])*k;
    const a=s.azimuth_deg*Math.PI/180;
    // Symmetric anisotropic matrix: unoriented major axis, no 180-degree flips.
    const u=Math.sin(a),v=-Math.cos(a);
    return [cx/h,cz/h,(y<env.crownBase?base*blend:lerp(base,top,t))/h,
      (rx*u*u+rz*v*v)/h,(rx-rz)*u*v/h,(rx*v*v+rz*u*u)/h];
  });
  return {height:h,point(x,y,z){
    const k=Math.max(0,Math.min(128,y*128)),i=Math.floor(k),a=table[i],b=table[Math.min(i+1,128)],t=k-i;
    return [lerp(a[0],b[0],t)+lerp(a[3],b[3],t)*x+lerp(a[4],b[4],t)*z,lerp(a[2],b[2],t),lerp(a[1],b[1],t)+lerp(a[4],b[4],t)*x+lerp(a[5],b[5],t)*z];
  }};
}
