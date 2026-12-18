// Use the local #90 policy and #93 palette without copying either viewer into FORGE.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const {enrichBuildingsForWeb}=await import(pathToFileURL(process.argv[2]));
const {buildingPresentationPalette,buildingSurfaceStyle,buildingMaterialSlots}=await import(pathToFileURL(process.argv[3]));
const rows=JSON.parse(readFileSync(0,'utf8'));
const features=rows.map(r=>({source_id:r.id,polygon:r.outline,building:r.kind}));
const surfaces=rows.map(r=>({source_id:r.id,footprint_area_m2:r.area,sample_count:r.samples,
  height_delta_m:{p90:r.height},roof_relief_p95_p25_m:r.relief}));
const enriched=enrichBuildingsForWeb({features},{features:surfaces},{features:[]});
console.log(JSON.stringify(enriched.features.map(f=>({
  id:f.source_id, height:f.height_m??null, policy:f.presentation_roof_shape,
  palette:buildingPresentationPalette(f),surface:buildingSurfaceStyle(f),slots:buildingMaterialSlots(f)
}))));
