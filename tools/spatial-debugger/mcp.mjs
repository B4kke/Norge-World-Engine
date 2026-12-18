import {McpServer} from '@modelcontextprotocol/sdk/server/mcp.js';
import {StdioServerTransport} from '@modelcontextprotocol/sdk/server/stdio.js';
import {z} from 'zod';
import {loadDataset,verifyDataset,coverage} from './dataset.mjs';
import {distanceBetween} from './fkb-review-geometry.mjs';

const server=new McpServer({name:'nwe-spatial-debugger',version:'0.1.0'});
const d=process.env.NWE_DEBUG_DATA;
const annotations={readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false};
const ok=x=>({content:[{type:'text',text:JSON.stringify(x)}],structuredContent:x});
function add(name,description,inputSchema,fn){
 server.registerTool(name,{description,inputSchema,annotations},async args=>{
  try{return ok(await fn(args));}
  catch(e){return {isError:true,content:[{type:'text',text:e.message}]};}
 });
}
add('dataset_info','Report CRS, bounds, raster spacing and diagnostic geometry provenance.',{},async()=>{
 const {manifest:m}=await loadDataset(d);
 return {version:m.version,crs:'EPSG:25832',verticalDatum:'NN2000',bounds:m.bounds,origin:m.origin,rasterSpacing_m:m.stride,buildingCount:m.buildings.length,productionApproved:false};
});
add('verify_dataset','Independently hash the terrain and GLB, check GLB structure and compare triangle counts.',{},async()=>verifyDataset(await loadDataset(d)));
add('list_buildings','List or select diagnostic building IDs and declared evidence; this does not approve geometry.',{id:z.string().max(256).optional(),site:z.string().max(120).optional(),offset:z.number().int().min(0).max(50000).default(0),limit:z.number().int().min(1).max(250).default(50)},async({id,site,offset,limit})=>{
 const {manifest:m}=await loadDataset(d);
 const rows=m.buildings.filter(b=>(!id||b.id===id)&&(!site||b.site===site));
 return {total:rows.length,offset,buildings:rows.slice(offset,offset+limit).map(({id,site,faces,voids,plySha})=>({id,site,faces,voids,plySha,status:'diagnostic'}))};
});
add('terrain_coverage','Count valid elevation samples per north-to-south tile, from the actual raster bytes.',{tileSize_m:z.number().int().min(25).max(10000).default(250)},async({tileSize_m})=>coverage(await loadDataset(d),tileSize_m));
const point=z.object({east:z.number().min(100000).max(999999),north:z.number().min(5000000).max(9999999)});
add('measure_offset','Measure signed model-minus-reference displacement in EPSG:25832; not a survey verdict.',{reference:point,model:point},({reference,model})=>({...distanceBetween([reference.east,reference.north],[model.east,model.north]),crs:'EPSG:25832'}));
await server.connect(new StdioServerTransport());
