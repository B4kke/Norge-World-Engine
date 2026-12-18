import {buildTerrainMeshBuffers} from '../../../../engine/streaming/terrain_mesh_buffers.mjs';
import trial from '../../../../engine/world/nannestad/dtm-comparison.json' with {type:'json'};

// Preserve the verified input and its source ID. All rendered surfaces, road
// draping, collision sampling and vegetation use this same derived mesh.
export function terrainTrial(base,buffer){
  const {bounds,origin,outputSize}=base.mesh.metadata;
  if(base.artifact.sha256!==trial.base||trial.crs!=='EPSG:25832'||
     !bounds.every((v,i)=>v===trial.bounds[i])||base.elevations.length!==1e6||buffer.byteLength!==2e6)
    throw Error('Høydeprøven passer ikke til sentrum');
  const elevations=base.elevations.slice(),view=new DataView(buffer);
  for(let j=0;j<1000;j++)for(let i=0;i<1000;i++){
    const k=j*1000+i;
    const t=Math.min(1,Math.min(i,j,999-i,999-j)/20);
    elevations[k]+=view.getInt16(k*2,true)*.001*t*t*(3-2*t);
  }
  const mesh=buildTerrainMeshBuffers({elevations,bounds,sourceWidth:1000,sourceHeight:1000,
    outputSize,originE:origin[0],originN:origin[1],originH:origin[2],pixelSizeMeters:1,nodata:-32767});
  return {...base,elevations,mesh,derivedFrom:[trial.base,trial.sha256]};
}
