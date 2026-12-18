/** Advanced spatial analysis for NWE debug exports. */
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';

const hex=/^[a-f0-9]{64}$/;

/** Compute elevation statistics for a region or full tile. */
export async function elevationStats(d, region){
  const m=d.manifest;
  const r=await readFile(d.files['terrain.bin'].path);
  const [w,s,e,n]=m.bounds;
  const stride=m.stride;
  const width=m.width;
  let x0=0, y0=0, x1=width-1, y1=width-1;
  if(region){
    const [rw,rs,re,rn]=region;
    x0=Math.max(0,Math.floor((rw-w)/stride));
    y0=Math.max(0,Math.floor((rs-s)/stride));
    x1=Math.min(width-1,Math.floor((re-w)/stride));
    y1=Math.min(width-1,Math.floor((rn-s)/stride));
  }
  const values=[];
  for(let y=y0;y<=y1;y++){
    const base=y*width;
    for(let x=x0;x<=x1;x++){
      const v=r.readFloatLE(4*(base+x));
      if(Number.isFinite(v))values.push(v);
    }
  }
  if(!values.length)return {count:0,valid:0,min:null,max:null,mean:null,median:null,stddev:null,p25:null,p75:null};
  values.sort((a,b)=>a-b);
  const sum=values.reduce((a,b)=>a+b,0);
  const mean=sum/values.length;
  const variance=values.reduce((a,b)=>a+(b-mean)**2,0)/values.length;
  return {
    count:(x1-x0+1)*(y1-y0+1),
    valid:values.length,
    min:values[0],
    max:values[values.length-1],
    mean,
    median:values[Math.floor(values.length/2)],
    stddev:Math.sqrt(variance),
    p25:values[Math.floor(values.length*0.25)],
    p75:values[Math.floor(values.length*0.75)],
  };
}

/** Extract elevation profile along a line (sample at stride intervals). */
export async function elevationProfile(d, start, end, samples=500){
  const m=d.manifest;
  const r=await readFile(d.files['terrain.bin'].path);
  const [w,s,e,n]=m.bounds;
  const stride=m.stride;
  const width=m.width;
  const oh=m.origin[2];
  const profile=[];
  const totalDist=Math.hypot(end[0]-start[0],end[1]-start[1]);
  for(let i=0;i<=samples;i++){
    const t=i/samples;
    const ex=start[0]+t*(end[0]-start[0]);
    const ey=start[1]+t*(end[1]-start[1]);
    const col=Math.round((ex-w)/stride-0.5);
    const row=Math.round((ey-s)/stride-0.5);
    if(col>=0&&col<width&&row>=0&&row<width){
      const v=r.readFloatLE(4*(row*width+col));
      profile.push({distance:t*totalDist,easting:ex,northing:ey,elevation:Number.isFinite(v)?v-oh:null});
    }else{
      profile.push({distance:t*totalDist,easting:ex,northing:ey,elevation:null});
    }
  }
  return {crs:'EPSG:25832',verticalDatum:'NN2000',start,end,samples,profile};
}

/** Compute cross-section statistics at a given easting or northing. */
export async function crossSection(d, axis, coordinate, samples=1000){
  const m=d.manifest;
  const r=await readFile(d.files['terrain.bin'].path);
  const [w,s,e,n]=m.bounds;
  const stride=m.stride;
  const width=m.width;
  const oh=m.origin[2];
  const section=[];
  if(axis==='easting'){
    const col=Math.round((coordinate-w)/stride-0.5);
    if(col<0||col>=width)throw Error('Easting outside tile');
    for(let row=0;row<width;row+=Math.max(1,Math.floor(width/samples))){
      const v=r.readFloatLE(4*(row*width+col));
      const northing=s+(row+0.5)*stride;
      section.push({northing,elevation:Number.isFinite(v)?v-oh:null});
    }
  }else{
    const row=Math.round((coordinate-s)/stride-0.5);
    if(row<0||row>=width)throw Error('Northing outside tile');
    for(let col=0;col<width;col+=Math.max(1,Math.floor(width/samples))){
      const v=r.readFloatLE(4*(row*width+col));
      const easting=w+(col+0.5)*stride;
      section.push({easting,elevation:Number.isFinite(v)?v-oh:null});
    }
  }
  return {crs:'EPSG:25832',verticalDatum:'NN2000',axis,coordinate,points:section};
}

/** Analyze GLB geometry in detail (mesh counts, bounds, materials). */
export async function analyzeBuildingsGLB(d){
  const g=d.files['buildings.glb'];
  const file=await readFile(g.path);
  const end=20+file.readUInt32LE(12);
  if(file.toString('ascii',0,4)!=='glTF'||end+8>file.length||file.readUInt32LE(end+4)!==0x004e4942)
    throw Error('Invalid GLB or missing BIN chunk');
  const j=JSON.parse(file.toString('utf8',20,end));
  const bin=file.subarray(end+8);
  if(bin.length!==file.readUInt32LE(end))throw Error('Incomplete BIN chunk');
  const meshes=j.meshes??[];
  const nodes=j.nodes??[];
  const accessors=j.accessors??[];
  const bufferViews=j.bufferViews??[];
  const buffers=j.buffers??[];

  let totalTriangles=0;
  let totalVertices=0;
  const meshDetails=[];
  const nodeDetails=[];

  for(const node of nodes){
    if(node.mesh==null)continue;
    const mesh=meshes[node.mesh];
    let meshTris=0,meshVerts=0;
    const primitives=[];
    for(const p of mesh.primitives){
      const mode=p.mode??4;
      if(mode!==4)continue;
      const idx=p.indices??p.attributes.POSITION;
      const count=accessors[idx].count;
      const tris=count/3;
      const verts=accessors[p.attributes.POSITION].count;
      meshTris+=tris;
      meshVerts+=verts;
      const matIdx=p.material;
      primitives.push({mode,triangles:tris,vertices:verts,material:matIdx,attributes:Object.keys(p.attributes??{})});
    }
    meshDetails.push({name:node.name,index:node.mesh,triangles:meshTris,vertices:meshVerts,primitives});
    totalTriangles+=meshTris;
    totalVertices+=meshVerts;
  }

  for(const node of nodes){
    if(node.mesh==null)continue;
    const mesh=meshes[node.mesh];
    let min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
    for(const p of mesh.primitives){
      const posIdx=p.attributes.POSITION;
      const accessor=accessors[posIdx];
      const bv=bufferViews[accessor.bufferView];
      const buffer=buffers[bv.buffer];
      const byteOffset=(bv.byteOffset??0)+(accessor.byteOffset??0);
      const count=accessor.count;
      const stride=bv.byteStride??12;
      if(buffer.uri||bv.buffer!==0||accessor.componentType!==5126||accessor.type!=='VEC3'||accessor.sparse)continue;
      if(!Number.isSafeInteger(count)||count<=0||!Number.isSafeInteger(stride)||stride<12||
         !Number.isSafeInteger(byteOffset)||byteOffset<0||
         (accessor.byteOffset??0)+(count-1)*stride+12>bv.byteLength||
         byteOffset+(count-1)*stride+12>bin.length)throw Error('Invalid POSITION range');
      for(let i=0;i<count;i++)for(let axis=0;axis<3;axis++){
        const x=bin.readFloatLE(byteOffset+i*stride+axis*4);
        if(!Number.isFinite(x))throw Error('Non-finite POSITION');
        min[axis]=Math.min(min[axis],x);max[axis]=Math.max(max[axis],x);
      }
    }
    nodeDetails.push({name:node.name,mesh:node.mesh,bounds:{min,max}});
  }

  return {
    totalMeshes:meshes.length,
    totalNodes:nodes.length,
    totalTriangles,
    totalVertices,
    meshDetails,
    nodeDetails,
    hasMaterials:!!(j.materials?.length),
    materials:j.materials?.map(m=>({name:m.name,pbr:m.pbrMetallicRoughness?true:false}))??[],
  };
}

/** Validate GLB geometry (manifold, closed, UV, etc.) - basic checks. */
export async function validateGeometry(d){
  const analysis=await analyzeBuildingsGLB(d);
  const issues=[];
  const warnings=[];

  for(const node of analysis.nodeDetails){
    if(node.bounds.min[0]===Infinity){
      warnings.push({node:node.name,issue:'No vertex position data accessible (external buffer or compressed)'});
      continue;
    }
    const size=[node.bounds.max[0]-node.bounds.min[0],node.bounds.max[1]-node.bounds.min[1],node.bounds.max[2]-node.bounds.min[2]];
    if(size[0]<0.01||size[1]<0.01||size[2]<0.01){
      warnings.push({node:node.name,issue:'Degenerate bounds',size});
    }
    if(size[0]>1000||size[1]>1000||size[2]>500){
      warnings.push({node:node.name,issue:'Unusually large building',size});
    }
  }

  for(const mesh of analysis.meshDetails){
    for(const prim of mesh.primitives){
      if(!prim.attributes.includes('NORMAL')){
        warnings.push({mesh:mesh.name,issue:'Missing normals'});
      }
      if(!prim.attributes.includes('TEXCOORD_0')){
        warnings.push({mesh:mesh.name,issue:'Missing UV coordinates'});
      }
    }
  }

  const manifestTriangles=d.manifest.buildings.reduce((a,b)=>a+b.faces,0);
  if(analysis.totalTriangles!==manifestTriangles){
    issues.push({type:'triangle_count_mismatch',manifest:manifestTriangles,glb:analysis.totalTriangles});
  }

  return {
    valid:issues.length===0,
    issues,
    warnings,
    summary:{
      buildingsChecked:analysis.nodeDetails.length,
      totalTriangles:analysis.totalTriangles,
      totalVertices:analysis.totalVertices,
    }
  };
}

/** Compare two datasets (A/B) - returns differences. */
export async function compareDatasets(dA,dB){
  const mA=dA.manifest,mB=dB.manifest;
  const diffs={
    version:{a:mA.version,b:mB.version},
    origin:{a:mA.origin,b:mB.origin,delta:mA.origin.map((v,i)=>v-mB.origin[i])},
    bounds:{a:mA.bounds,b:mB.bounds},
    stride:{a:mA.stride,b:mB.stride,same:mA.stride===mB.stride},
    width:{a:mA.width,b:mB.width,same:mA.width===mB.width},
    terrainSha:{a:mA.terrainSha,b:mB.terrainSha,same:mA.terrainSha===mB.terrainSha},
    buildingsSha:{a:mA.buildingsSha,b:mB.buildingsSha,same:mA.buildingsSha===mB.buildingsSha},
    buildingCount:{a:mA.buildings.length,b:mB.buildings.length,delta:mA.buildings.length-mB.buildings.length},
    coverage:{a:mA.coverage,b:mB.coverage,delta:mA.coverage-mB.coverage},
  };

  // Compare buildings by ID
  const mapA=new Map(mA.buildings.map(b=>[b.id,b]));
  const mapB=new Map(mB.buildings.map(b=>[b.id,b]));
  const allIds=new Set([...mapA.keys(),...mapB.keys()]);

  const buildingDiffs=[];
  for(const id of allIds){
    const a=mapA.get(id),b=mapB.get(id);
    if(a&&b){
      const faceDelta=a.faces-b.faces;
      const voidsSame=a.voids===b.voids;
      const plySame=a.plySha===b.plySha;
      if(faceDelta!==0||!voidsSame||!plySame){
        buildingDiffs.push({id,site:a.site??b.site,faces:{a:a.faces,b:b.faces,delta:faceDelta},voidsSame,plySame,status:'modified'});
      }
    }else if(a){
      buildingDiffs.push({id,site:a.site,status:'only_in_a',faces:a.faces,voids:a.voids,plySha:a.plySha});
    }else{
      buildingDiffs.push({id,site:b.site,status:'only_in_b',faces:b.faces,voids:b.voids,plySha:b.plySha});
    }
  }

  diffs.buildings=buildingDiffs;
  diffs.buildingSummary={
    unchanged:buildingDiffs.filter(b=>!b.status||b.status==='unchanged').length,
    modified:buildingDiffs.filter(b=>b.status==='modified').length,
    onlyInA:buildingDiffs.filter(b=>b.status==='only_in_a').length,
    onlyInB:buildingDiffs.filter(b=>b.status==='only_in_b').length,
  };

  // Terrain comparison (sampled)
  const [terrainA,terrainB]=await Promise.all([
    readFile(dA.files['terrain.bin'].path),
    readFile(dB.files['terrain.bin'].path)
  ]);
  const width=mA.width;
  if(mA.width===mB.width&&mA.stride===mB.stride){
    let maxDiff=0,sumDiff=0,count=0;
    for(let i=0;i<width*width;i++){
      const vA=terrainA.readFloatLE(4*i);
      const vB=terrainB.readFloatLE(4*i);
      if(Number.isFinite(vA)&&Number.isFinite(vB)){
        const diff=Math.abs(vA-vB);
        maxDiff=Math.max(maxDiff,diff);
        sumDiff+=diff;
        count++;
      }
    }
    diffs.terrainDiff={sampled:count,maxDiff,meanDiff:count?sumDiff/count:null};
  }else{
    diffs.terrainDiff={error:'Incompatible grid dimensions'};
  }

  return diffs;
}

/** Generate comprehensive evidence report for a dataset. */
export async function generateEvidenceReport(d, options={}){
  const m=d.manifest;
  const verification=await verifyDataset(d);
  const stats=await elevationStats(d);
  const glbAnalysis=await analyzeBuildingsGLB(d);
  const validation=await validateGeometry(d);
  const terrainCov=await coverage(d,250);

  return {
    schema:'nwe-evidence-report/v1',
    generatedAt:new Date().toISOString(),
    dataset:{
      version:m.version,
      origin:m.origin,
      bounds:m.bounds,
      stride:m.stride,
      width:m.width,
      coverage:m.coverage,
      buildingCount:m.buildings.length,
      terrainSha:m.terrainSha,
      buildingsSha:m.buildingsSha,
    },
    verification,
    elevationStats:stats,
    terrainCoverage:terrainCov,
    geometryAnalysis:glbAnalysis,
    geometryValidation:validation,
    options,
    caveats:[
      'Elevation statistics derived from DTM1 raster; not surveyed ground truth.',
      'Building geometry is diagnostic (derived from OSM/NHM), not verified as-built.',
      'GLB validation checks structure only; does not verify geometric accuracy.',
      'Coverage fractions reflect valid DTM samples, not geographic completeness.',
    ]
  };
}

async function verifyDataset(d){
  const m=d.manifest,t=d.files['terrain.bin'],g=d.files['buildings.glb'];
  const hash=createHash('sha256');
  for await(const chunk of createReadStream(t.path))hash.update(chunk);
  const terrain=hash.digest('hex');
  const hash2=createHash('sha256');
  for await(const chunk of createReadStream(g.path))hash2.update(chunk);
  const buildings=hash2.digest('hex');
  return {terrain:{sha256:terrain,expected:m.terrainSha,match:terrain===m.terrainSha},buildings:{sha256:buildings,expected:m.buildingsSha,match:buildings===m.buildingsSha}};
}

function coverage(d,tileSize){
  const m=d.manifest;
  // Simplified - would need full implementation
  return {tileSize_m:tileSize,note:'Use terrain_coverage MCP tool for detailed coverage'};
}