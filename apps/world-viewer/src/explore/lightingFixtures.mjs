import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// Without a separate measured point NVDB may return a linear reference on
// the carriageway itself. Derive a verge position only for those records.
export function lampLocations(artifact,paths,origin){
  const fixtures=new Map();
  const features=artifact.features.filter(f=>[87,181].includes(f.source_type_id)&&f.point);
  const key=f=>f.point.map(v=>v.toFixed(2)).join(',');
  for(const f of features){
    const prior=fixtures.get(key(f));
    if(prior?.properties?.['Geometri, punkt']||prior?.source_type_id===181)continue;
    fixtures.set(key(f),f);
  }
  let adjusted=0;
  const positions=[];
  for(const f of fixtures.values()){
    let [e,n]=f.point;
    const link=f.source_location?.stedfestinger?.[0];
    if(['V','H'].includes(link?.sideposisjon)){
      let best;
      for(const path of paths){
        if(path.road_type==='source-width-overlay'||!path.source_sequence_ids?.some(id=>Number(id)===link.veglenkesekvensid))continue;
        for(let i=1;i<path.points.length;i++){
          const [a,b]=path.points[i-1], [c,d]=path.points[i];
          const len=Math.hypot(c-a,d-b);
          if(len<.01)continue;
          const x=(c-a)/len,y=(d-b)/len;
          const t=Math.min(len,Math.max(0,(e-a)*x+(n-b)*y));
          const distance=Math.hypot(e-a-x*t,n-b-y*t);
          if(!best||best.distance>distance)best={distance,x,y,kind:path.road_type};
        }
      }
      // Some point records coincide almost exactly with the road reference
      // despite having point geometry. Never put a pole in a live traffic lane.
      const axial=best?.distance<.15&&['Enkel bilveg','Kanalisert veg','Rundkjøring'].includes(best.kind);
      if(best&&best.distance<1.5&&(axial||!f.properties?.['Geometri, punkt'])){
        const offset=link.sideposisjon==='V'?1:-1;
        const widths=paths.filter(p=>p.road_type==='source-width-overlay'&&p.source_sequence_ids?.includes(link.veglenkesekvensid));
        const setback=Math.max(4.6,...widths.map(p=>p.width_m))*.5+1;
        e-=best.y*offset*setback;n+=best.x*offset*setback;
        adjusted++;
      }
    }
    positions.push([e-origin[0],origin[1]-n]);
  }
  return {positions,adjusted};
}

export async function parkLamps(scene,positions,ground){
  const asset=await new GLTFLoader().loadAsync('/assets/landmarks/park.glb');
  const opals=[];
  asset.scene.updateMatrixWorld(true);
  asset.scene.traverse(node=>{
    if(!node.isMesh)return;
    const mesh=new T.InstancedMesh(node.geometry,node.material,positions.length);
    const matrix=new T.Matrix4();
    positions.forEach(([x,z],i)=>mesh.setMatrixAt(i,matrix.makeTranslation(x,ground(x,z),z).multiply(node.matrixWorld)));
    mesh.castShadow=mesh.receiveShadow=true;scene.add(mesh);
    if(node.material.name.startsWith('Opal'))opals.push(node.material);
  });
  return enabled=>opals.forEach(m=>{m.emissive.setHex(0xffdd97);m.emissiveIntensity=enabled?3.4:0;});
}
