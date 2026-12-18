import * as T from 'three/webgpu';
import {decodeOpenGeodata,EMPTY_GEO,ownManholes} from './openGeodata.mjs';
// Optional generated data is discovered at build time. No browser calls to
// providers, and no silent admission of a partial generated bundle.
const manifests=import.meta.glob('../../../../engine/world/nannestad/open-geodata/manifest.json',{eager:true,import:'default'});
const payloads=import.meta.glob('../../../../engine/world/nannestad/open-geodata/payload.json',{eager:true,query:'?url',import:'default'});
export async function loadOpenGeodata(read,bounds){
  const manifest=Object.values(manifests)[0],url=Object.values(payloads)[0];
  if(!manifest&&!url)return EMPTY_GEO;
  if(!manifest||!url||manifest.schema!=='nwe.open-geodata-manifest/1'||
     !/^[a-f0-9]{64}$/.test(manifest.sha256)||!Number.isInteger(manifest.bytes))
    throw Error('Incomplete open geodata bundle');
  const bytes=await read(url,manifest.sha256);
  if(bytes.byteLength!==manifest.bytes)throw Error('Open geodata length mismatch');
  return decodeOpenGeodata(JSON.parse(new TextDecoder().decode(bytes)),bounds);
}
export function addOpenRoadDetails(scene,geo,origin,ground,bounds){
  const points=ownManholes(geo.features,bounds);
  if(!points.length)return 0;
  // Generic cover dimensions are visual estimates. No collision or change
  // to the road graph; only explicitly own point geometry is accepted.
  const mesh=new T.InstancedMesh(new T.CylinderGeometry(.32,.32,.018,16),
    new T.MeshStandardMaterial({color:0x404247,roughness:.8,metalness:.25}),points.length);
  const item=new T.Object3D();
  points.forEach((f,i)=>{
    const [e,n]=f.geometry.coordinates,x=e-origin[0],z=origin[1]-n;
    item.position.set(x,ground(x,z)+.075,z);item.updateMatrix();mesh.setMatrixAt(i,item.matrix);
  });
  mesh.instanceMatrix.needsUpdate=true;mesh.computeBoundingSphere();mesh.receiveShadow=true;
  mesh.name='NWE_NVDB_83_own_geometry_visual_covers';scene.add(mesh);
  return points.length;
}
