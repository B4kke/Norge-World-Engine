/** QA validation for NWE spatial debugger exports. */
import {readFile,open} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';

/** Run comprehensive QA checks on a debug export. */
export async function runQA(dataset, options={}){
  const {strict=false,checkTopology=true,checkUVs=true,checkMaterials=true}=options;
  const results={
    passed:[],
    warnings:[],
    errors:[],
    summary:{total:0,passed:0,warnings:0,errors:0},
  };

  function check(name,condition,message,level='error'){
    results.summary.total++;
    if(condition){
      results.passed.push({name,message});
      results.summary.passed++;
    }else{
      const entry={name,message};
      if(level==='warning'){
        results.warnings.push(entry);
        results.summary.warnings++;
      }else{
        results.errors.push(entry);
        results.summary.errors++;
      }
    }
  }

  const m=dataset.manifest;
  const glbPath=dataset.files['buildings.glb'].path;
  const terrainPath=dataset.files['terrain.bin'].path;

  // Manifest validation
  check('manifest_version',typeof m.version==='string'&&m.version.length>0,'Manifest has version');
  check('manifest_origin',Array.isArray(m.origin)&&m.origin.length===3,'Manifest has valid origin');
  check('manifest_bounds',Array.isArray(m.bounds)&&m.bounds.length===4,'Manifest has valid bounds');
  check('manifest_stride',Number.isFinite(m.stride)&&m.stride>0,'Manifest has valid stride');
  check('manifest_width',Number.isInteger(m.width)&&m.width>=2,'Manifest has valid width');
  check('manifest_coverage',Number.isFinite(m.coverage)&&m.coverage>=0&&m.coverage<=1,'Manifest has valid coverage');
  check('manifest_terrain_sha',/^[a-f0-9]{64}$/.test(m.terrainSha),'Manifest has valid terrain SHA');
  check('manifest_buildings_sha',/^[a-f0-9]{64}$/.test(m.buildingsSha),'Manifest has valid buildings SHA');

  // Bounds consistency
  const [w,s,e,n]=m.bounds;
  const expectedWidth=(e-w)/m.stride;
  const expectedHeight=(n-s)/m.stride;
  check('bounds_match_grid',Math.abs(expectedWidth-m.width)<0.001&&Math.abs(expectedHeight-m.width)<0.001,'Bounds match grid dimensions');

  // Terrain validation
  const terrainData=await readFile(terrainPath);
  const terrainFloats=new Float32Array(terrainData.buffer);
  check('terrain_size',terrainFloats.length===m.width*m.width,`Terrain has correct number of samples (${terrainFloats.length} vs ${m.width*m.width})`);

  let validTerrain=0, nanTerrain=0;
  let minElev=Infinity, maxElev=-Infinity;
  for(const v of terrainFloats){
    if(Number.isFinite(v)){validTerrain++; minElev=Math.min(minElev,v); maxElev=Math.max(maxElev,v);}
    else nanTerrain++;
  }
  check('terrain_coverage_match',Math.abs(validTerrain/terrainFloats.length-m.coverage)<0.01,`Terrain coverage matches manifest (${(validTerrain/terrainFloats.length*100).toFixed(1)}% vs ${(m.coverage*100).toFixed(1)}%)`);
  check('terrain_elevation_range',validTerrain>0&&minElev>-1000&&maxElev<5000,`Terrain elevation in reasonable range (${minElev.toFixed(1)} to ${maxElev.toFixed(1)}m)`);

  // Building validation
  check('building_count',Array.isArray(m.buildings)&&m.buildings.length<=50000,`Building count within limits (${m.buildings.length})`);

  const buildingIds=new Set();
  for(const b of m.buildings){
    check(`building_id_${b.id}`,typeof b.id==='string'&&b.id.length>0&&b.id.length<=256,`Building ${b.id} has valid ID`);
    check(`building_id_unique_${b.id}`,!buildingIds.has(b.id),`Building ${b.id} has unique ID`);
    buildingIds.add(b.id);
    check(`building_site_${b.id}`,typeof b.site==='string'&&b.site.length>0&&b.site.length<=120,`Building ${b.id} has valid site`);
    check(`building_faces_${b.id}`,Number.isSafeInteger(b.faces)&&b.faces>=0,`Building ${b.id} has valid face count`);
    check(`building_voids_${b.id}`,typeof b.voids==='number'||b.voids===undefined,`Building ${b.id} has valid voids`);
    check(`building_plysha_${b.id}`,/^[a-f0-9]{64}$/.test(b.plySha),`Building ${b.id} has valid PLY SHA`);
  }

  // GLB validation
  const file=await open(glbPath,'r');
  const header=Buffer.alloc(20);
  await file.read(header,0,20,0);
  const isGLB=header.toString('ascii',0,4)==='glTF'&&header.readUInt32LE(4)===2;
  check('glb_header',isGLB,'GLB has valid header');

  if(isGLB){
    const jsonSize=header.readUInt32LE(12);
    const buf=Buffer.alloc(jsonSize);
    await file.read(buf,0,jsonSize,20);
    const gltf=JSON.parse(buf.toString('utf8'));

    check('gltf_version',gltf.asset?.version==='2.0','glTF version is 2.0');
    check('gltf_no_external_resources',![...(gltf.buffers??[]),...(gltf.images??[])].some(a=>a.uri&&!a.uri.startsWith('data:')),'No external resources in GLB');

    // Mesh validation
    const meshes=gltf.meshes??[];
    const accessors=gltf.accessors??[];
    const bufferViews=gltf.bufferViews??[];
    const buffers=gltf.buffers??[];

    let totalTris=0;
    for(const mesh of meshes){
      for(const prim of mesh.primitives){
        const mode=prim.mode??4;
        check('mesh_primitive_triangles',mode===4,`Primitive uses triangles (mode=${mode})`);
        if(mode===4){
          const idx=prim.indices??prim.attributes.POSITION;
          const count=accessors[idx].count;
          check('mesh_index_count',count%3===0,`Index count divisible by 3 (${count})`);
          totalTris+=count/3;
        }

        if(checkTopology){
          // Check for required attributes
          check('mesh_has_position',!!prim.attributes.POSITION,'Primitive has POSITION attribute');
          check('mesh_has_normal',!!prim.attributes.NORMAL,'Primitive has NORMAL attribute');
          if(checkUVs){
            check('mesh_has_uv',!!prim.attributes.TEXCOORD_0,'Primitive has TEXCOORD_0 attribute');
          }
        }
      }
    }

    check('triangle_count_match',totalTris===m.buildings.reduce((s,b)=>s+b.faces,0),`GLB triangle count matches manifest (${totalTris} vs ${m.buildings.reduce((s,b)=>s+b.faces,0)})`);

    // Material validation
    if(checkMaterials){
      const materials=gltf.materials??[];
      for(const mat of materials){
        const pbr=mat.pbrMetallicRoughness??{};
        check('material_pbr',!!pbr.baseColorFactor||!!pbr.baseColorTexture,'Material has base color');
      }
    }
  }

  await file.close();

  // Cross-reference validation
  if(strict){
    // Verify terrain SHA
    const terrainHash=createHash('sha256');
    for await(const chunk of createReadStream(terrainPath))terrainHash.update(chunk);
    check('terrain_sha_match',terrainHash.digest('hex')===m.terrainSha,'Terrain SHA-256 matches manifest');

    // Verify buildings SHA
    const buildingsHash=createHash('sha256');
    for await(const chunk of createReadStream(glbPath))buildingsHash.update(chunk);
    check('buildings_sha_match',buildingsHash.digest('hex')===m.buildingsSha,'Buildings SHA-256 matches manifest');
  }

  return results;
}

/** Quick health check - returns true if export passes basic QA. */
export async function quickHealthCheck(dataset){
  const results=await runQA(dataset,{strict:false});
  return results.errors.length===0;
}