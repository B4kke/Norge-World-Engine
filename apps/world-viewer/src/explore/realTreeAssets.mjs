import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { foliageMap } from './foliageMaps.mjs';
import { WOODLAND } from './modelProofs.mjs';
const directory='/assets/real-trees/';
export async function loadRealTreeAssets(tier,wind,checked){
  if(tier==='low')return null;
  const [branch,spray]=await Promise.all(['branch','spray'].map(name=>foliageMap(checked,name)));
  const loader=new GLTFLoader();
  const read=async (id)=>{
    const proof=WOODLAND[id];
    const bytes=await checked(directory+id+'.glb',proof.sha256);
    if(bytes.byteLength!==proof.bytes)throw Error('NWE_TREE_ASSET_BYTE_COUNT '+id);
    const parsed=await loader.parseAsync(bytes,'');
    parsed.scene.updateMatrixWorld(true);
    const bounds=new T.Box3().setFromObject(parsed.scene);
    if(bounds.isEmpty()||Math.abs(bounds.max.y-proof.top)>.05)throw Error('NWE_TREE_ASSET_SCALE '+id);
    const meshes=[];
    const resources=new Set();
    let triangles=0;
    parsed.scene.traverse(node=>{
      if(!node.isMesh)return;
      if(Array.isArray(node.material))throw Error('NWE_TREE_ASSET_MATERIAL '+id);
      const geometry=node.geometry.clone().applyMatrix4(node.matrixWorld);
      const scale=1/bounds.max.y;
      geometry.scale(scale,scale,scale);
      triangles+=(geometry.index?.count??geometry.getAttribute('position').count)/3;
      const spruce=id==='spruce-tree';
      if(spruce&&node.material.name==='Needles'){
        node.material.transparent=false;
        node.material.depthWrite=true;
        node.material.alphaTest=.24;
      }
      const foliage=node.material.alphaTest>0;
      if(foliage){
        if(!spruce&&id!=='pine-tree'){
          node.material.map?.dispose();
          node.material.map=id==='birch-tree'?branch:spray;
        }
        // Continuous crown normals avoid flashing facets on individual cards.
        const {position,normal}=geometry.attributes;
        const n=new T.Vector3(),shades=new Float32Array(position.count*3);
        for(let i=0;i<position.count;i++){
          const x=position.getX(i),y=position.getY(i),z=position.getZ(i);
          const sunlit=Math.min(1,.3+y*.42+Math.hypot(x,z)*1.16);
          shades.fill(sunlit,i*3,i*3+3);
          n.set(x,.075+y*.11,z).normalize();
          normal.setXYZ(i,n.x,n.y,n.z);
        }
        geometry.setAttribute('color',new T.BufferAttribute(shades,3));
        node.material.vertexColors=true;
        node.material.roughness=.94;
      }
      if(!foliage&&id!=='round-bush'){
        const {position}=geometry.attributes;
        const colors=new Float32Array(position.count*3);
        for(let i=0;i<position.count;i++){
          const light=.24+.66*T.MathUtils.smoothstep(position.getY(i),0,.3);
          colors.fill(light,i*3,i*3+3);
        }
        geometry.setAttribute('color',new T.BufferAttribute(colors,3));
        node.material.vertexColors=true;
      }
      const material=wind?wind.tree(node.material):node.material;
      if(foliage){
        material.emissiveMap=material.map;
        material.emissive.setHex(0x41482f);
        if(spruce)material.color.setRGB(.24,.4,.33);
        else material.color.setRGB(.52,.67,.49);
      }
      // Thin needle clusters average to low alpha in distant mip levels.
      // Preserve their silhouette instead of dropping the crown at 30 m.
      if(material.alphaTest>0){
        material.alphaTest=spruce?.24:id==='pine-tree'?.18:.46;
        material.alphaToCoverage=false;
        material.side=T.DoubleSide;
      }
      for(const key of ['map','normalMap'])if(material[key])resources.add(material[key]);
      node.geometry.dispose();
      meshes.push({geometry,material});
    });
    if(meshes.length<2||triangles!==proof.triangles)throw Error('NWE_TREE_ASSET_TRIANGLES '+id);
    return {meshes,resources,triangles};
  };
  const names=Object.keys(WOODLAND);
  const loaded=await Promise.all(names.map(read));
  return new Map(names.map((name,i)=>[name,loaded[i]]));
}
