import * as T from 'three/webgpu';
const LIMITS={low:[0,0,0,0],balanced:[55,48,145,132],high:[98,88,230,275],ultra:[148,140,300,460]};
export const natureBudget=tier=>LIMITS[tier]??LIMITS.balanced;
const temp=new T.Object3D(), tint=new T.Color();
export function getLodSelection(trees,camera,[nearR,nearMax,midR,midMax],previous=new Map()){
  const states=new Map(), candidates=[];
  const x=camera.x,z=camera.z,y=camera.y;
  for(const item of trees){
    const roughY=item.y+item.height*.6;
    const d=Math.hypot(item.x-x,item.z-z,(roughY-y)*.83);
    if(d>midR+18)continue;
    const old=previous.get(item.id);
    const near=d<nearR+(old==='near'?15:0);
    if(d<midR+(old==='mid'||old==='near'?18:0))candidates.push({item,d,near,rank:d-(old==='near'?7:0)});
  }
  candidates.sort((a,b)=>a.rank-b.rank||a.item.id-b.item.id);
  let near=0,mid=0;
  for(const {item,near:isNear} of candidates){
    if(isNear&&near<nearMax){states.set(item.id,'near');near++;}
    else if(mid<midMax){states.set(item.id,'mid');mid++;}
  }
  return states;
}
function makeMesh(scene,name,geometry,material,capacity,shadows){
  const mesh=new T.InstancedMesh(geometry,material,capacity);
  mesh.name=name;mesh.count=0;mesh.frustumCulled=false;mesh.castShadow=shadows;mesh.receiveShadow=true;
  mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);scene.add(mesh);
  return mesh;
}
function put(mesh,item,{scale,rot=item.yaw??0,y=item.y,tone=1,xscale=1,zscale=1}){
  temp.position.set(item.x,y,item.z);temp.rotation.set(0,rot,0);temp.scale.set(scale*xscale,scale,scale*zscale);temp.updateMatrix();
  mesh.setMatrixAt(mesh.count,temp.matrix);mesh.setColorAt(mesh.count++,tint.setRGB(tone,tone,tone));
}
function dirty(mesh){mesh.instanceMatrix.needsUpdate=true;if(mesh.instanceColor)mesh.instanceColor.needsUpdate=true;}
export function createNatureLod(scene,trees,profile,assets,onFar){
  const tier=profile.vegetationTier??profile.tier;
  const budget=natureBudget(tier),[nearR,nearMax,midR,midMax]=budget;
  const all=[], groups=new Map();
  const shadows=profile.shadowMapSize>0;
  for(const [key,asset] of assets??[]){
    if(key==='round-bush')continue;
    // Reuse the actual crown at medium range. Only change shadow casting.
    for(const level of ['near','mid']){
      const near=level==='near';
      const group=asset.meshes.map(({geometry,material},i)=>{
        const mesh=makeMesh(scene,key+'-'+level+'-'+i,geometry,material,near?nearMax:midMax,near&&shadows);
        all.push(mesh);return mesh;
      });
      groups.set(key+'-'+level,group);
    }
  }
  let membership=new Map(), last=[], built=false,view;
  let stats={near:0,mid:0,far:trees.length,authored:0,models:0};
  function updateTrees(s,turned){
    const next=getLodSelection(trees,s,assets?budget:[0,0,0,0],membership);
    if(!turned&&built&&next.size===membership.size&&[...next].every(([id,level])=>membership.get(id)===level))return;
    const changeFar=!built||next.size!==membership.size||[...next.keys()].some(id=>!membership.has(id));
    built=true;membership=next;
    for(const mesh of all)mesh.count=0;
    let near=0,mid=0;
    for(const t of trees){
      const lod=membership.get(t.id);if(!lod)continue;
      if(lod==='mid'&&view&&!view.contains(t.x-s.x,t.z-s.z,t.height+14))continue;
      if(lod==='near')near++;else mid++;
      const key=t.species+'-'+lod;
      for(const mesh of groups.get(key))put(mesh,t,{scale:t.height,tone:t.tone,xscale:t.width,zscale:t.width});
    }
    for(const mesh of all)dirty(mesh);
    if(changeFar)onFar(membership);
    stats={near,mid,far:trees.length-near-mid,authored:near+mid,models:new Set([...groups.keys()].map(key=>key.split('-')[0])).size};
  }
  return {
    update(s,current){
      const turned=current!==view;view=current;
      if(turned||!last.length||Math.hypot(s.x-last[0],s.y-last[1],s.z-last[2])>7){last=[s.x,s.y,s.z];updateTrees(s,turned);}
      return stats;
    },
    dispose(){
      const materials=new Set(),textures=new Set();
      for(const mesh of all){mesh.removeFromParent();mesh.geometry.dispose();mesh.dispose();materials.add(mesh.material);}
      for(const v of assets?.values()??[])for(const texture of v.resources)textures.add(texture);
      for(const m of materials)m.dispose();for(const t of textures)t.dispose();
    }
  };
}
