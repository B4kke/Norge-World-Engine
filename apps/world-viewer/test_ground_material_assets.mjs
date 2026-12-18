import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import * as THREE from 'three/webgpu';
import { readFileSync } from 'node:fs';
import { resolve, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  GROUND_MATERIAL_CATALOG_SCHEMA,
  GROUND_MATERIAL_PRESENTATION,
  validateGroundMaterialCatalog,
  createGroundMaterialLibrary,
} from './src/groundMaterialAssets.mjs';

const localOverlay = process.env.NWE_GROUND_MATERIAL_TEST_OVERLAY;
const root = localOverlay ? pathToFileURL(resolve(localOverlay) + sep) : new URL('./public/assets/materials/polyhaven/', import.meta.url);
const catalog = JSON.parse(readFileSync(new URL(localOverlay ? 'ground-material-manifest.json' : 'manifest.json', root), 'utf8'));
assert.equal(validateGroundMaterialCatalog(catalog), catalog);
assert.equal(catalog.schema, GROUND_MATERIAL_CATALOG_SCHEMA);
assert.equal(catalog.license, 'CC0-1.0');
assert.equal(catalog.runtime_policy, 'same-origin-local-assets-only');
const required = ['building_roofs', 'building_walls', 'road_asphalt', 'terrain'];
const optional = {roof_bitumen: 6, paving_gravel: 6, road_marking: 5};
for (const key of required) assert.ok(catalog.assets[key]);
for (const key of Object.keys(catalog.assets)) assert.ok(required.includes(key) || Object.hasOwn(optional, key));

assert.equal(GROUND_MATERIAL_PRESENTATION.roadAsphalt.diffuseTint, 0xffffff);
assert.equal(GROUND_MATERIAL_PRESENTATION.roadAsphalt.diffuseTintSrgb, '#ffffff');
assert.equal(GROUND_MATERIAL_PRESENTATION.roadAsphalt.roughness, 0.94);
assert.equal(GROUND_MATERIAL_PRESENTATION.roadAsphalt.normalScale, 0.58);
assert.match(GROUND_MATERIAL_PRESENTATION.roadAsphalt.rationale, /without-extra-darkening-tint/);

let fileCount = 0;
for (const [surfaceId, surface] of Object.entries(catalog.assets)) {
  if (surfaceId === 'road_marking') assert.equal(surface.source_page, 'https://ambientcg.com/a/RoadLines001');
  else assert.match(surface.source_page, /^https:\/\/polyhaven\.com\/a\//);
  for (const [mapId, descriptor] of Object.entries(surface.maps)) {
    assert.ok(!descriptor.path.includes('://'), `${surfaceId}/${mapId} must be a local path`);
    const bytes = readFileSync(new URL(descriptor.path, root));
    assert.equal(bytes.byteLength, descriptor.byte_size, `${surfaceId}/${mapId} byte size`);
    assert.equal(createHash('md5').update(bytes).digest('hex'), descriptor.md5, `${surfaceId}/${mapId} MD5`);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), descriptor.sha256, `${surfaceId}/${mapId} SHA-256`);
    fileCount += 1;
  }
}
assert.equal(fileCount, 16 + Object.keys(catalog.assets).reduce((n,key) => n + (optional[key] ?? 0), 0));
const extended = structuredClone(catalog);
extended.assets.roof_bitumen = structuredClone(catalog.assets.building_roofs);
extended.assets.roof_bitumen.maps.ao = {...extended.assets.roof_bitumen.maps.diffuse, sha256: 'invalid'};
assert.throws(() => validateGroundMaterialCatalog(extended), /SHA256_INVALID/);

assert.throws(
  () => validateGroundMaterialCatalog({ ...catalog, license: 'unknown' }),
  /POLICY_INVALID/,
);
const unsafeCatalog = structuredClone(catalog);
unsafeCatalog.assets.terrain.maps.diffuse.path = 'https://example.invalid/texture.jpg';
assert.throws(() => validateGroundMaterialCatalog(unsafeCatalog), /MAP_INVALID/);

const textureByUrl = new Map();
const textureLoader = {
  async loadAsync(url) {
    const texture = new THREE.Texture();
    textureByUrl.set(url, texture);
    return texture;
  },
};
let satelliteBlobReleased = 0;
const satelliteUrl = 'blob:http://localhost/accepted-sentinel-2-verified';
const testManifest = 'http://localhost/assets/materials/polyhaven/manifest.json';
const materialOptions = {
  renderer: { getMaxAnisotropy() { return 4; } },
  profile: { id: 'high', normalMaps: true, textureAnisotropy: 4 },
  terrainExtentM: [1000, 1000],
  textureLoader,
  manifestUrl: testManifest,
  fetchImpl: async () => ({ ok: true, url: testManifest, async json() { return catalog; } }),
};
const satelliteLibrary = await createGroundMaterialLibrary({
  ...materialOptions,
  groundImagery: {
    schema: 'nwe.private-ground-imagery/0.1',
    textureUrl: satelliteUrl,
    textureSha256: 'a'.repeat(64),
    textureByteSize: 1234,
    nativeGroundSampleDistanceM: 10,
    manifest: { source: { name: 'Sentinel-2', provider: 'Copernicus Sentinel-2 via Earth Search',
      redistribution: 'allowed-by-license' }, texture: { uv_semantics: 'u-west-to-east-v-north-to-south' } },
    release() { satelliteBlobReleased += 1; },
  },
});
assert.equal(satelliteLibrary.getGroundColorMode(), 'satellite');
assert.equal(satelliteLibrary.stats.ground_color_default_mode, 'satellite');
assert.deepEqual(satelliteLibrary.stats.ground_color_modes_supported, ['satellite', 'pbr']);
assert.equal(satelliteLibrary.materials.terrain.map, textureByUrl.get(satelliteUrl));
assert.equal(satelliteLibrary.materials.terrain.vertexColors, false);
for (const name of ['resolvedWall', 'resolvedRoof', 'fallbackWall', 'fallbackRoof']) {
  assert.equal(satelliteLibrary.materials[name].vertexColors, true, name + ' must use source-stable per-building tint');
  assert.equal(satelliteLibrary.materials[name].color.getHex(), 0xffffff, name + ' must not double-darken vertex color');
}
assert.equal(satelliteBlobReleased, 1, 'verified satellite byte URL must be released after texture upload');
assert.equal(satelliteLibrary.setGroundColorMode('pbr'), 'pbr');
assert.equal(satelliteLibrary.materials.terrain.vertexColors, true);
assert.notEqual(satelliteLibrary.materials.terrain.map, textureByUrl.get(satelliteUrl));
assert.equal(satelliteLibrary.setGroundColorMode('satellite'), 'satellite');
assert.equal(satelliteLibrary.materials.terrain.map, textureByUrl.get(satelliteUrl));
assert.equal(satelliteLibrary.materials.terrain.vertexColors, false);
assert.throws(() => satelliteLibrary.setGroundColorMode('ortofoto'), /GROUND_COLOR_MODE_INVALID/);
const releasedTextures = [
  textureByUrl.get(satelliteUrl),
  ...['resolvedWallAlt', 'resolvedRoofAlt'].flatMap(
    (name) => ['map', 'normalMap', 'roughnessMap'].map((kind) => satelliteLibrary.materials[name][kind]),
  ),
];
assert.equal(new Set(releasedTextures).size, 7, 'fixture must use seven distinct textures');
const disposeEvents = releasedTextures.map((texture) => {
  assert.ok(texture?.isTexture, 'fixture must provide a real texture');
  const events = [];
  texture.addEventListener('dispose', (event) => events.push(event.type));
  return events;
});
satelliteLibrary.dispose();
for (const events of disposeEvents) assert.deepEqual(events, ['dispose']);

const syntheticLoadError = new Error('synthetic satellite load failure');
const syntheticBlobUrl = 'blob:synthetic-satellite';
let syntheticBlobLoadCount = 0;
let syntheticReleaseCount = 0;
const rejectingTextureLoader = {
  async loadAsync(url) {
    if (url === syntheticBlobUrl) {
      syntheticBlobLoadCount++;
      throw syntheticLoadError;
    }
    return new THREE.Texture();
  },
};
await assert.rejects(
  createGroundMaterialLibrary({
    ...materialOptions,
    textureLoader: rejectingTextureLoader,
    groundImagery: {
      textureUrl: syntheticBlobUrl,
      textureSha256: 'synthetic',
      release() { syntheticReleaseCount++; },
    },
  }),
  error => error === syntheticLoadError,
);
assert.equal(syntheticBlobLoadCount, 1);
assert.equal(syntheticReleaseCount, 1);

const fallbackLibrary = await createGroundMaterialLibrary(materialOptions);
assert.equal(fallbackLibrary.getGroundColorMode(), 'pbr');
assert.deepEqual(fallbackLibrary.stats.ground_color_modes_supported, ['pbr']);
assert.equal(fallbackLibrary.materials.terrain.vertexColors, true);
assert.throws(() => fallbackLibrary.setGroundColorMode('satellite'), /GROUND_COLOR_SATELLITE_NOT_AVAILABLE/);
fallbackLibrary.dispose();

console.log('GROUND_MATERIAL_ASSETS_PASS');

const {generateBuildingMaps,BUILDING_MAP_SIZE}=await import('./src/proceduralBuildingMaps.mjs');
const plaster=generateBuildingMaps('plaster'),seam=generateBuildingMaps('standing-seam');
assert.deepEqual(plaster,generateBuildingMaps('plaster'));assert.notDeepEqual(plaster.normal_gl,seam.normal_gl);assert.notDeepEqual(plaster.roughness,seam.roughness);assert.equal(plaster.diffuse.length,BUILDING_MAP_SIZE**2*4);assert.throws(()=>generateBuildingMaps('unknown'),/INVALID/);
const low=await createGroundMaterialLibrary({...materialOptions,profile:{id:'low',normalMaps:false,textureAnisotropy:1}});
assert.equal(low.materials.resolvedWallAlt.normalMap,null);assert.equal(low.materials.resolvedRoofAlt.normalMap,null);assert.notEqual(low.materials.resolvedWallAlt.map,low.materials.resolvedWall.map);assert.notEqual(low.materials.resolvedRoofAlt.map,low.materials.resolvedRoof.map);assert.equal(low.stats.procedural_building_maps.network_bytes,0);assert.equal(low.stats.procedural_building_maps.texture_count,4);low.dispose();
