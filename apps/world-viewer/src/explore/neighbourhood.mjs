import * as T from 'three/webgpu';
import dataUrl from '../../../../engine/world/nannestad/ring.json?url';
import heightsUrl from '../../../../engine/world/nannestad/ring.bin?url';
import coverUrl from '../../../../engine/world/nannestad/ring.png?url';
import hashes from '../../../../engine/world/nannestad/ring.sha256.json';
import { sampleRenderedTerrainY } from '../renderedTerrainHeight.mjs';
import { buildBuildingSurfaceGeometry } from '../buildingSurfaceGeometry.mjs';
import { geometry } from './architecture.mjs';

export async function neighbourhood(checked,core){
  const [raw,heights,image]=await Promise.all([checked(dataUrl,hashes.json),checked(heightsUrl,hashes.bin),checked(coverUrl,hashes.png)]);
  const ring=JSON.parse(new TextDecoder().decode(raw));
  const origin=core.mesh.metadata.origin;
  const side=751;
  if(ring.schema!=='nwe.ring/1'||ring.core!==core.artifact.header.tile_id||ring.crs!=='EPSG:25832'||
    ring.bounds.some((v,i)=>v!==origin[i%2]+(i<2?-1500:1500))||heights.byteLength!==side*side*2)
    throw Error('Ugyldig terreng rundt sentrum');
  const url=URL.createObjectURL(new Blob([image],{type:'image/png'}));
  ring.cover=await new T.TextureLoader().loadAsync(url).finally(()=>URL.revokeObjectURL(url));
  const view=new DataView(heights);
  const positions=new Float32Array(side*side*3),uvs=new Float32Array(side*side*2);
  const elevations=new Float32Array(side*side),indices=[];
  const central=(x,z)=>sampleRenderedTerrainY(core.mesh,T.MathUtils.clamp(x,-499,499),T.MathUtils.clamp(z,-499,499));
  for(let j=0;j<side;j++)for(let i=0;i<side;i++){
    const k=j*side+i,x=4*i-1500,z=4*j-1500;
    const h=Math.max(Math.abs(x),Math.abs(z))===500?central(x,z):view.getUint16(k*2,true)*.01-origin[2];
    positions.set([x,h,z],k*3);
    elevations[k]=h+origin[2];
    uvs.set([x,-z],k*2);
    if(i===750||j===750||(i>=250&&i<500&&j>=250&&j<500))continue;
    indices.push(k,k+side,k+1,k+1,k+side,k+side+1);
  }
  const mesh={metadata:{origin,bounds:ring.bounds},positions,uvs,indices:new Uint32Array(indices)};
  ring.terrain={mesh,elevations,artifact:{header:{tile_id:ring.tile_id,width:side,height:side,
    bounds:[ring.bounds[0]-2,ring.bounds[1]-2,ring.bounds[2]+2,ring.bounds[3]+2],pixel_size_m:4,nodata:-9999}}};
  ring.ground=(x,z)=>Math.max(Math.abs(x),Math.abs(z))<500?central(x,z):
    sampleRenderedTerrainY(mesh,T.MathUtils.clamp(x,-1500,1500),T.MathUtils.clamp(z,-1500,1500));
  return ring;
}

export function outerBuildings(scene,ring,materials){
  const [east,north]=ring.terrain.mesh.metadata.origin;
  const projectPoint=([e,n])=>[e-east,ring.ground(e-east,north-n),north-n];
  const data=buildBuildingSurfaceGeometry({features:ring.buildings},{projectPoint,resolved:true});
  for(const [key,mat] of [['walls','resolvedWall'],['roofs','resolvedRoof']]){
    const mesh=new T.Mesh(geometry(data[key]),[materials[mat],materials[mat+'Alt']]);
    mesh.castShadow=mesh.receiveShadow=true;
    scene.add(mesh);
  }
}
