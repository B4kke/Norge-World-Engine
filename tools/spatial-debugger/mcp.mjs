import {filters,report} from './inspection.mjs';
import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js';
import {z} from 'zod';
import {loadDataset,verifyDataset,coverage} from './dataset.mjs';
import {distanceBetween} from './fkb-review-geometry.mjs';
import {elevationStats,elevationProfile,crossSection,analyzeBuildingsGLB,validateGeometry,compareDatasets,generateEvidenceReport} from './analysis.mjs';
import {analyzeLaz,compareLaz,lazDensityGrid} from './laz-analysis.mjs';
import {analyzeGLBPerformance,estimateRenderCost,analyzeTerrainPerformance} from './performance.mjs';
import {runQA,quickHealthCheck} from './qa.mjs';

const server=new McpServer({name:'nwe-spatial-debugger',version:'0.2.0'});
const d=process.env.NWE_DEBUG_DATA;
const annotations={readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false};
const ok=x=>({content:[{type:'text',text:JSON.stringify(x)}],structuredContent:x});
const compactTools=new Set(['inspect_buildings','dataset_info','verify_dataset','quick_health_check','measure_offset','elevation_profile']);
function add(name,description,inputSchema,fn){
  if(process.env.NWE_DEBUG_COMPACT==='1'&&!compactTools.has(name))return;
  server.registerTool(name,{description,inputSchema,annotations},async args=>{
    try{return ok(await fn(args));}
    catch(e){return {isError:true,content:[{type:'text',text:e.message}]};}
  });
}

// --- Existing tools ---
add('dataset_info','Report CRS, bounds, raster spacing and diagnostic geometry provenance.',{},async()=>{
  const {manifest:m}=await loadDataset(d);
  return {version:m.version,crs:'EPSG:25832',verticalDatum:'NN2000',bounds:m.bounds,origin:m.origin,rasterSpacing_m:m.stride,buildingCount:m.buildings.length,productionApproved:false};
});

add('verify_dataset','Independently hash the terrain and GLB, check GLB structure and compare triangle counts.',{},async()=>verifyDataset(await loadDataset(d)));

add('inspect_buildings','Compact building details. Filter by estimated height, source, roof or feature. Coordinates in EPSG:25832. Display details are simulated.',{
  query:z.string().max(120).default(''),filter:z.enum(Object.keys(filters)).default('all'),
  offset:z.number().int().min(0).max(50000).default(0),limit:z.number().int().min(1).max(25).default(5)
},async args=>report((await loadDataset(d)).manifest.buildings,args));

add('list_buildings','List or select diagnostic building IDs and declared evidence; this does not approve geometry.',{id:z.string().max(256).optional(),site:z.string().max(120).optional(),offset:z.number().int().min(0).max(50000).default(0),limit:z.number().int().min(1).max(250).default(50)},async({id,site,offset,limit})=>{
  const {manifest:m}=await loadDataset(d);
  const rows=m.buildings.filter(b=>(!id||b.id===id)&&(!site||b.site===site));
  return {total:rows.length,offset,buildings:rows.slice(offset,offset+limit).map(({id,site,faces,voids,plySha})=>({id,site,faces,voids,plySha,status:'diagnostic'}))};
});

add('terrain_coverage','Count valid elevation samples per north-to-south tile, from the actual raster bytes.',{tileSize_m:z.number().int().min(25).max(10000).default(250)},async({tileSize_m})=>coverage(await loadDataset(d),tileSize_m));

const point=z.object({east:z.number().min(100000).max(999999),north:z.number().min(5000000).max(9999999)});
add('measure_offset','Measure signed model-minus-reference displacement in EPSG:25832; not a survey verdict.',{reference:point,model:point},({reference,model})=>({...distanceBetween([reference.east,reference.north],[model.east,model.north]),crs:'EPSG:25832'}));

// --- New advanced analysis tools ---
add('elevation_stats','Compute elevation statistics (min, max, mean, median, stddev, percentiles) for full tile or a sub-region.',{region:z.object({west:z.number(),south:z.number(),east:z.number(),north:z.number()}).optional()},async({region})=>elevationStats(await loadDataset(d),region));

add('elevation_profile','Extract elevation profile along a line between two EPSG:25832 points.',{start:point,end:point,samples:z.number().int().min(2).max(5000).default(500)},async({start,end,samples})=>elevationProfile(await loadDataset(d),[start.east,start.north],[end.east,end.north],samples));

add('cross_section','Extract cross-section at a constant easting or northing.',{axis:z.enum(['easting','northing']),coordinate:z.number(),samples:z.number().int().min(2).max(5000).default(1000)},async({axis,coordinate,samples})=>crossSection(await loadDataset(d),axis,coordinate,samples));

add('analyze_buildings_glb','Detailed GLB mesh analysis: triangle counts, vertex counts, bounds, materials, primitives per building.',{},async()=>analyzeBuildingsGLB(await loadDataset(d)));

add('validate_geometry','Basic geometric validation: degenerate bounds, missing normals/UVs, triangle count vs manifest.',{},async()=>validateGeometry(await loadDataset(d)));

const regionSchema=z.object({west:z.number(),south:z.number(),east:z.number(),north:z.number()});
add('compare_datasets','Compare two debug exports (A/B): manifest, terrain, buildings. Provide second dataset path via NWE_DEBUG_DATA_B env var.',{},async()=>{
  const datasetA=await loadDataset(d);
  const datasetB=await loadDataset(process.env.NWE_DEBUG_DATA_B);
  if(!process.env.NWE_DEBUG_DATA_B)throw Error('Set NWE_DEBUG_DATA_B to the second export directory');
  return compareDatasets(datasetA,datasetB);
});

add('generate_evidence_report','Generate comprehensive evidence report with verification, stats, geometry analysis, and validation.',{includeGeometryDetails:z.boolean().default(true)},async({includeGeometryDetails})=>{
  const dataset=await loadDataset(d);
  const report=await generateEvidenceReport(dataset,{includeGeometryDetails});
  if(!includeGeometryDetails){
    delete report.geometryAnalysis;
    delete report.geometryValidation;
  }
  return report;
});

// --- LAZ point cloud tools ---
const lazPath=z.string().min(1);
add('laz_info','Analyze LAZ file: header, point count, bounds, classification counts, intensity stats.',{path:lazPath,maxPoints:z.number().int().min(1).max(10000000).default(100000),region:regionSchema.optional()},async({path,maxPoints,region})=>analyzeLaz(path,{maxPoints,region}));

add('laz_compare','Compare two LAZ files: point counts, bounds, classification, intensity.',{pathA:lazPath,pathB:lazPath},async({pathA,pathB})=>compareLaz(pathA,pathB));

add('laz_density_grid','Compute point density grid from LAZ file.',{path:lazPath,cellSize:z.number().int().min(1).max(1000).default(10),maxPoints:z.number().int().min(1).max(10000000).default(500000)},async({path,cellSize,maxPoints})=>lazDensityGrid(path,cellSize,maxPoints));

// --- Performance profiling tools ---
add('analyze_glb_performance','Analyze GLB for GPU performance: triangle counts, draw calls, texture usage, estimated GPU memory.',{},async()=>{
  const dataset=await loadDataset(d);
  return analyzeGLBPerformance(dataset.files['buildings.glb'].path);
});

add('estimate_render_cost','Estimate render cost for current scene based on geometry stats.',{targetFPS:z.number().int().min(30).max(144).default(60),gpuTier:z.enum(['high','mid','low']).default('mid')},async({targetFPS,gpuTier})=>{
  const dataset=await loadDataset(d);
  const glbPerf=await analyzeGLBPerformance(dataset.files['buildings.glb'].path);
  const terrainPerf=await analyzeTerrainPerformance(dataset.files['terrain.bin'].path,dataset.manifest);
  const sceneStats={
    totalTriangles:glbPerf.totalTriangles+terrainPerf.triangles,
    drawCalls:glbPerf.meshDetails.reduce((s,m)=>s+m.drawCalls,0)+1, // +1 for terrain
    totalTextures:glbPerf.totalTextures,
    totalMaterials:glbPerf.totalMaterials,
  };
  return estimateRenderCost(sceneStats,{targetFPS,gpuTier});
});

add('analyze_terrain_performance','Analyze terrain.bin for rendering performance: triangles, vertices, buffer sizes, LOD recommendation.',{},async()=>{
  const dataset=await loadDataset(d);
  return analyzeTerrainPerformance(dataset.files['terrain.bin'].path,dataset.manifest);
});

// --- QA validation tools ---
add('run_qa','Run comprehensive QA checks on the debug export.',{strict:z.boolean().default(false),checkTopology:z.boolean().default(true),checkUVs:z.boolean().default(true),checkMaterials:z.boolean().default(true)},async({strict,checkTopology,checkUVs,checkMaterials})=>{
  const dataset=await loadDataset(d);
  return runQA(dataset,{strict,checkTopology,checkUVs,checkMaterials});
});

add('quick_health_check','Quick health check - returns true if export passes basic QA.',{},async()=>{
  const dataset=await loadDataset(d);
  return {healthy:await quickHealthCheck(dataset)};
});

await server.connect(new StdioServerTransport());