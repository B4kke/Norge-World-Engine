/** Performance profiling utilities for NWE spatial debugger. */
import {readFile,open} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';

/** Analyze GLB for GPU performance characteristics. */
export async function analyzeGLBPerformance(glbPath){
  const file=await open(glbPath,'r');
  const header=Buffer.alloc(20);
  await file.read(header,0,20,0);
  const jsonSize=header.readUInt32LE(12);
  const buf=Buffer.alloc(jsonSize);
  await file.read(buf,0,jsonSize,20);
  await file.close();

  const gltf=JSON.parse(buf.toString('utf8'));
  const buffers=gltf.buffers??[];
  const bufferViews=gltf.bufferViews??[];
  const accessors=gltf.accessors??[];
  const meshes=gltf.meshes??[];
  const materials=gltf.materials??[];
  const images=gltf.images??[];
  const textures=gltf.textures??[];

  let totalVertices=0, totalTriangles=0;
  let totalVertexBytes=0, totalIndexBytes=0;
  const meshDetails=[];
  const materialDetails=[];
  const textureDetails=[];

  for(const mesh of meshes){
    let meshVerts=0, meshTris=0, meshVertexBytes=0, meshIndexBytes=0;
    const primitives=[];
    for(const prim of mesh.primitives){
      const mode=prim.mode??4;
      if(mode!==4)continue;
      const idx=prim.indices??prim.attributes.POSITION;
      const count=accessors[idx].count;
      const tris=count/3;
      const verts=accessors[prim.attributes.POSITION].count;

      const posAccessor=accessors[prim.attributes.POSITION];
      const posView=bufferViews[posAccessor.bufferView];
      const posBuffer=buffers[posView.buffer];
      const vertexStride=posView.byteStride||12;
      const vertexBytes=verts*vertexStride;

      let indexBytes=0;
      if(prim.indices!=null){
        const idxAccessor=accessors[prim.indices];
        const idxView=bufferViews[idxAccessor.bufferView];
        const idxType=idxAccessor.componentType;
        const bytesPerIndex=idxType===5123?2:idxType===5125?4:2;
        indexBytes=count*bytesPerIndex;
      }

      meshVerts+=verts;
      meshTris+=tris;
      meshVertexBytes+=vertexBytes;
      meshIndexBytes+=indexBytes;

      primitives.push({
        triangles:tris,
        vertices:verts,
        vertexBytes,
        indexBytes,
        material:prim.material,
        attributes:Object.keys(prim.attributes??{}),
        mode,
      });
    }
    meshDetails.push({
      triangles:meshTris,
      vertices:meshVerts,
      vertexBytes:meshVertexBytes,
      indexBytes:meshIndexBytes,
      drawCalls:primitives.length,
      primitives,
    });
    totalVertices+=meshVerts;
    totalTriangles+=meshTris;
    totalVertexBytes+=meshVertexBytes;
    totalIndexBytes+=meshIndexBytes;
  }

  for(const mat of materials){
    const pbr=mat.pbrMetallicRoughness??{};
    materialDetails.push({
      name:mat.name,
      baseColorTexture:pbr.baseColorTexture?.index!=null,
      metallicRoughnessTexture:pbr.metallicRoughnessTexture?.index!=null,
      normalTexture:mat.normalTexture?.index!=null,
      occlusionTexture:mat.occlusionTexture?.index!=null,
      emissiveTexture:mat.emissiveTexture?.index!=null,
      alphaMode:mat.alphaMode??'OPAQUE',
      doubleSided:mat.doubleSided??false,
    });
  }

  for(const tex of textures){
    const img=images[tex.source];
    textureDetails.push({
      source:tex.source,
      mimeType:img.mimeType,
      uri:img.uri?.startsWith('data:')?'embedded':'external',
      width:img.width, // may not be present
      height:img.height,
    });
  }

  const totalGeometryBytes=totalVertexBytes+totalIndexBytes;
  const estimatedGPUMemory=totalGeometryBytes + (textureDetails.reduce((sum,t)=>sum+(t.width*t.height*4||0),0));

  return {
    totalMeshes:meshes.length,
    totalMaterials:materials.length,
    totalTextures:textures.length,
    totalTriangles,
    totalVertices,
    totalGeometryBytes,
    estimatedGPUMemoryBytes:estimatedGPUMemory,
    meshDetails,
    materialDetails,
    textureDetails,
    recommendations:generateRecommendations(meshDetails,materialDetails,totalTriangles,estimatedGPUMemory),
  };
}

function generateRecommendations(meshes,materials,triangles,gpuMem){
  const recs=[];
  if(triangles>1000000)recs.push({level:'warning',message:`High triangle count (${triangles.toLocaleString()}) - consider LOD or instancing`});
  if(gpuMem>100*1024*1024)recs.push({level:'warning',message:`Estimated GPU memory >100MB (${(gpuMem/1024/1024).toFixed(1)}MB)`});
  if(gpuMem>500*1024*1024)recs.push({level:'error',message:`Estimated GPU memory >500MB (${(gpuMem/1024/1024).toFixed(1)}MB) - may exceed mobile limits`});

  const drawCalls=meshes.reduce((sum,m)=>sum+m.drawCalls,0);
  if(drawCalls>100)recs.push({level:'warning',message:`High draw call count (${drawCalls}) - consider batching/instancing`});
  if(drawCalls>500)recs.push({level:'error',message:`Very high draw call count (${drawCalls}) - severe performance impact`});

  const transparentMaterials=materials.filter(m=>m.alphaMode!=='OPAQUE').length;
  if(transparentMaterials>0)recs.push({level:'info',message:`${transparentMaterials} transparent materials - ensure correct render order`});

  const texturesWithoutMipmaps=materials.filter(m=>m.baseColorTexture||m.normalTexture||m.metallicRoughnessTexture).length;
  if(texturesWithoutMipmaps>20)recs.push({level:'info',message:`Many textures (${texturesWithoutMipmaps}) - consider texture atlasing`});

  return recs;
}

/** Estimate render cost for a scene. */
export function estimateRenderCost(sceneStats, options={}){
  const {targetFPS=60,gpuTier='mid'}=options;
  const frameBudget=1000/targetFPS;

  const triangleCost=sceneStats.totalTriangles*0.00001; // ms per triangle (rough estimate)
  const drawCallCost=sceneStats.drawCalls*0.05; // ms per draw call
  const textureCost=sceneStats.totalTextures*0.02;
  const materialCost=sceneStats.totalMaterials*0.01;

  const baseCost=triangleCost+drawCallCost+textureCost+materialCost;
  const tierMultiplier={high:0.5,mid:1,low:2}[gpuTier]||1;
  const estimatedFrameTime=baseCost*tierMultiplier;

  return {
    frameBudget_ms:frameBudget,
    estimatedFrameTime_ms:estimatedFrameTime,
    headroom_ms:frameBudget-estimatedFrameTime,
    headroomPercent:((frameBudget-estimatedFrameTime)/frameBudget*100).toFixed(1),
    breakdown:{
      triangles:triangleCost.toFixed(2),
      drawCalls:drawCallCost.toFixed(2),
      textures:textureCost.toFixed(2),
      materials:materialCost.toFixed(2),
    },
    gpuTier,
    meetsTarget:estimatedFrameTime<frameBudget,
  };
}

/** Analyze terrain.bin for rendering performance. */
export async function analyzeTerrainPerformance(terrainPath, manifest){
  const data=await readFile(terrainPath);
  const floats=new Float32Array(data.buffer);
  const width=manifest.width;
  const stride=manifest.stride;

  let validCount=0, nanCount=0;
  let min=Infinity, max=-Infinity;
  for(const v of floats){
    if(Number.isFinite(v)){
      validCount++; min=Math.min(min,v); max=Math.max(max,v);
    }else nanCount++;
  }

  const triangles=(width-1)*(width-1)*2;
  const vertices=width*width;
  const vertexBufferSize=vertices*3*4; // Float32 positions
  const indexBufferSize=triangles*3*2; // Uint16 indices (if <65535 vertices)
  const colorBufferSize=vertices*3*4; // Float32 colors (if per-vertex)

  return {
    width,
    stride,
    validSamples:validCount,
    nanSamples:nanCount,
    coverage:validCount/floats.length,
    elevationRange:[min,max],
    triangles,
    vertices,
    estimatedBuffers:{
      vertex:vertexBufferSize,
      index:indexBufferSize,
      color:colorBufferSize,
      total:vertexBufferSize+indexBufferSize+colorBufferSize,
    },
    recommendedLOD:width>512?'required':width>256?'recommended':'optional',
  };
}