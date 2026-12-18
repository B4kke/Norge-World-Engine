import * as THREE from 'three/webgpu';
import { createProceduralBuildingTextures, BUILDING_MAP_SIZE } from './proceduralBuildingMaps.mjs';

export const GROUND_MATERIAL_CATALOG_SCHEMA = 'nwe.polyhaven-material-catalog/0.1';
export const GROUND_MATERIAL_LIBRARY_SCHEMA = 'nwe.ground-material-library/0.1';
export const GROUND_MATERIAL_CATALOG_PATH = 'assets/materials/polyhaven/manifest.json';
export const GROUND_MATERIAL_PRESENTATION = Object.freeze({
  roadAsphalt: Object.freeze({
    diffuseTint: 0xffffff,
    diffuseTintSrgb: '#ffffff',
    normalScale: 0.58,
    roughness: 0.94,
    rationale: 'preserve-pinned-cc0-diffuse-albedo-without-extra-darkening-tint',
  }),
});

const REQUIRED_SURFACES = Object.freeze([
  'terrain',
  'road_asphalt',
  'building_walls',
  'building_roofs',
]);
const REQUIRED_MAPS = Object.freeze(['diffuse', 'normal_gl', 'normal_dx', 'roughness']);

function catalogUrl() {
  const base = import.meta.env?.BASE_URL ?? '/';
  return new URL(GROUND_MATERIAL_CATALOG_PATH, new URL(base, globalThis.location?.href ?? 'http://localhost/')).href;
}

function assertDigest(value, algorithm, surfaceId, mapId) {
  const length = algorithm === 'sha256' ? 64 : 32;
  if (typeof value !== 'string' || !new RegExp(`^[a-f0-9]{${length}}$`).test(value)) {
    throw new Error(`GROUND_MATERIAL_${algorithm.toUpperCase()}_INVALID: ${surfaceId}/${mapId}`);
  }
}

export function validateGroundMaterialCatalog(catalog) {
  if (catalog?.schema !== GROUND_MATERIAL_CATALOG_SCHEMA) {
    throw new Error(`GROUND_MATERIAL_CATALOG_SCHEMA_INVALID: ${catalog?.schema ?? 'missing'}`);
  }
  if (catalog.license !== 'CC0-1.0' || catalog.runtime_policy !== 'same-origin-local-assets-only') {
    throw new Error('GROUND_MATERIAL_CATALOG_POLICY_INVALID');
  }
  for (const surfaceId of new Set([...REQUIRED_SURFACES, ...Object.keys(catalog.assets ?? {})])) {
    const surface = catalog.assets?.[surfaceId];
    if (!surface || typeof surface.asset_id !== 'string' || !surface.asset_id) {
      throw new Error(`GROUND_MATERIAL_SURFACE_MISSING: ${surfaceId}`);
    }
    if (!(Number.isFinite(surface.tile_size_m) && surface.tile_size_m > 0)) {
      throw new Error(`GROUND_MATERIAL_TILE_SIZE_INVALID: ${surfaceId}`);
    }
    for (const mapId of new Set([...REQUIRED_MAPS, ...Object.keys(surface.maps ?? {})])) {
      const map = surface.maps?.[mapId];
      if (!map || typeof map.path !== 'string' || !map.path.endsWith('.jpg')
        || map.path.includes('..') || map.path.startsWith('/') || map.path.includes('://')) {
        throw new Error(`GROUND_MATERIAL_MAP_INVALID: ${surfaceId}/${mapId}`);
      }
      if (!(Number.isInteger(map.byte_size) && map.byte_size > 0)) {
        throw new Error(`GROUND_MATERIAL_BYTE_SIZE_INVALID: ${surfaceId}/${mapId}`);
      }
      assertDigest(map.md5, 'md5', surfaceId, mapId);
      assertDigest(map.sha256, 'sha256', surfaceId, mapId);
    }
  }
  return catalog;
}

function configureTexture(texture, { color = false, repeat = [1, 1], anisotropy = 1 } = {}) {
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(repeat[0], repeat[1]);
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = anisotropy;
  texture.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  texture.needsUpdate = true;
  return texture;
}

function configureGeographicColorTexture(texture, { anisotropy = 1 } = {}) {
  texture.wrapS = THREE.ClampToEdgeWrapping;
  texture.wrapT = THREE.ClampToEdgeWrapping;
  texture.repeat.set(1, 1);
  texture.offset.set(0, 0);
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = anisotropy;
  texture.colorSpace = THREE.SRGBColorSpace;
  // Source rows are north-to-south and terrain UV v is south-to-north.
  // TextureLoader's image flip maps the north row to v=1.
  texture.flipY = true;
  texture.needsUpdate = true;
  return texture;
}

function maxSupportedAnisotropy(renderer, requested) {
  const supported = Number(
    renderer?.getMaxAnisotropy?.()
      ?? renderer?.capabilities?.getMaxAnisotropy?.(),
  );
  return Math.max(1, Math.min(requested, Number.isFinite(supported) && supported > 0 ? supported : 1));
}

async function loadSurfaceTextures(loader, manifestUrl, surface, options) {
  const entries = [
    ['diffuse', true],
    ...(options.normalMaps === false ? [] : [['normal_gl', false]]),
    ['roughness', false],
  ];
  const loaded = await Promise.all(entries.map(async ([mapId, color]) => {
    const textureUrl = new URL(surface.maps[mapId].path, manifestUrl).href;
    const texture = await loader.loadAsync(textureUrl);
    texture.name = `${surface.asset_id}:${mapId}`;
    return [mapId, configureTexture(texture, { ...options, color })];
  }));
  return Object.fromEntries(loaded);
}

function materialOptions(textures, profile, options = {}) {
  return {
    map: textures.diffuse,
    normalMap: profile.normalMaps === false ? null : textures.normal_gl,
    roughnessMap: textures.roughness,
    roughness: options.roughness ?? 1,
    metalness: options.metalness ?? 0,
    color: options.color ?? 0xffffff,
    normalScale: new THREE.Vector2(options.normalScale ?? 0.55, options.normalScale ?? 0.55),
    side: options.side ?? THREE.FrontSide,
    vertexColors: options.vertexColors === true,
  };
}

export async function createGroundMaterialLibrary({
  renderer,
  profile,
  terrainExtentM = [1000, 1000],
  groundImagery = null,
  fetchImpl = globalThis.fetch,
  textureLoader = new THREE.TextureLoader(),
  manifestUrl = catalogUrl(),
} = {}) {
  if (typeof fetchImpl !== 'function') throw new TypeError('fetchImpl is required');
  if (!profile?.id) throw new TypeError('graphics profile is required');
  const resolvedManifestUrl = new URL(manifestUrl, globalThis.location?.href ?? 'http://localhost/');
  if (globalThis.location?.origin && resolvedManifestUrl.origin !== globalThis.location.origin) {
    throw new Error('GROUND_MATERIAL_CATALOG_CROSS_ORIGIN_FORBIDDEN');
  }
  const response = await fetchImpl(resolvedManifestUrl.href, { cache: 'force-cache' });
  if (!response.ok) throw new Error(`GROUND_MATERIAL_CATALOG_FETCH_FAILED: HTTP ${response.status}`);
  if (response.url && new URL(response.url).origin !== resolvedManifestUrl.origin) {
    throw new Error('GROUND_MATERIAL_CATALOG_REDIRECT_FORBIDDEN');
  }
  const catalog = validateGroundMaterialCatalog(await response.json());
  const requestedAnisotropy = Math.max(1, Number(profile.textureAnisotropy) || 1);
  const anisotropy = maxSupportedAnisotropy(renderer, requestedAnisotropy);
  const terrain = catalog.assets.terrain;
  const terrainRepeat = [
    Math.max(1, terrainExtentM[0] / terrain.tile_size_m),
    Math.max(1, terrainExtentM[1] / terrain.tile_size_m),
  ];

  const [terrainTextures, roadTextures, wallTextures, roofTextures] = await Promise.all([
    loadSurfaceTextures(textureLoader, resolvedManifestUrl, terrain, { repeat: terrainRepeat, anisotropy, normalMaps: profile.normalMaps }),
    loadSurfaceTextures(textureLoader, resolvedManifestUrl, catalog.assets.road_asphalt, { anisotropy, normalMaps: profile.normalMaps }),
    loadSurfaceTextures(textureLoader, resolvedManifestUrl, catalog.assets.building_walls, { anisotropy, normalMaps: profile.normalMaps }),
    loadSurfaceTextures(textureLoader, resolvedManifestUrl, catalog.assets.building_roofs, { anisotropy, normalMaps: profile.normalMaps }),
  ]);

  let geographicGroundColor = null;
  if (groundImagery?.textureUrl) {
    try {
      geographicGroundColor = configureGeographicColorTexture(
        await textureLoader.loadAsync(groundImagery.textureUrl),
        { anisotropy },
      );
      geographicGroundColor.name = `NWE:ground-color:${groundImagery.textureSha256}`;
    } finally {
      groundImagery.release?.();
    }
  }

  const plasterTextures=createProceduralBuildingTextures('plaster',{anisotropy,normalMaps:profile.normalMaps!==false});
  const seamTextures=createProceduralBuildingTextures('standing-seam',{anisotropy,normalMaps:profile.normalMaps!==false});
  const terrainMaterialTextures = {
    ...terrainTextures,
    diffuse: geographicGroundColor ?? terrainTextures.diffuse,
  };
  const roadPresentation = GROUND_MATERIAL_PRESENTATION.roadAsphalt;
  const materials = {
    terrain: new THREE.MeshStandardMaterial(materialOptions(terrainMaterialTextures, profile, {
      normalScale: 0.42,
      roughness: 0.98,
      vertexColors: geographicGroundColor == null,
    })),
    roadAsphalt: new THREE.MeshStandardMaterial(materialOptions(roadTextures, profile, {
      normalScale: roadPresentation.normalScale,
      roughness: roadPresentation.roughness,
      color: roadPresentation.diffuseTint,
      side: THREE.DoubleSide,
    })),
    resolvedWall: new THREE.MeshStandardMaterial(materialOptions(wallTextures, profile, {
      normalScale: 0.62,
      roughness: 0.92,
      color: 0xffffff,
      vertexColors: true,
      side: THREE.DoubleSide,
    })),
    fallbackWall: new THREE.MeshStandardMaterial(materialOptions(wallTextures, profile, {
      normalScale: 0.48,
      roughness: 0.96,
      color: 0xffffff,
      vertexColors: true,
      side: THREE.DoubleSide,
    })),
    resolvedRoof: new THREE.MeshStandardMaterial(materialOptions(roofTextures, profile, {
      normalScale: 0.58,
      roughness: 0.92,
      color: 0xffffff,
      vertexColors: true,
      side: THREE.DoubleSide,
    })),
    fallbackRoof: new THREE.MeshStandardMaterial(materialOptions(roofTextures, profile, {
      normalScale: 0.44,
      roughness: 0.97,
      color: 0xffffff,
      vertexColors: true,
      side: THREE.DoubleSide,
    })),
  };
  materials.resolvedWallAlt=new THREE.MeshStandardMaterial(materialOptions(plasterTextures,profile,{vertexColors:true,side:THREE.DoubleSide,normalScale:.48}));
  materials.fallbackWallAlt=materials.resolvedWallAlt;
  materials.resolvedRoofAlt=new THREE.MeshStandardMaterial(materialOptions(seamTextures,profile,{vertexColors:true,side:THREE.DoubleSide,normalScale:.7,metalness:.18,roughness:.88}));
  materials.fallbackRoofAlt=materials.resolvedRoofAlt;
  for (const [id, material] of Object.entries(materials)) material.name = `NWE:${id}:${profile.id}`;

  // The geographic Sentinel-2 colour is the default whenever a verified,
  // redistribution-allowed tile was delivered. PBR-only is an explicit
  // renderer-only comparison mode: it never fetches raw imagery at runtime.
  let groundColorMode = geographicGroundColor ? 'satellite' : 'pbr';
  function setGroundColorMode(mode) {
    if (!['satellite', 'pbr'].includes(mode)) throw new Error('GROUND_COLOR_MODE_INVALID');
    if (mode === 'satellite' && !geographicGroundColor) throw new Error('GROUND_COLOR_SATELLITE_NOT_AVAILABLE');
    if (mode === groundColorMode) return groundColorMode;
    groundColorMode = mode;
    materials.terrain.map = mode === 'satellite' ? geographicGroundColor : terrainTextures.diffuse;
    materials.terrain.vertexColors = mode !== 'satellite';
    materials.terrain.needsUpdate = true;
    return groundColorMode;
  }

  const textures = [
    ...Object.values(terrainTextures),
    ...Object.values(roadTextures),
    ...Object.values(wallTextures),
    ...Object.values(roofTextures),
    ...Object.values(plasterTextures),
    ...Object.values(seamTextures),
    ...(geographicGroundColor ? [geographicGroundColor] : []),
  ];
  const localTextureBytes = REQUIRED_SURFACES.reduce((sum, surfaceId) => (
    sum + ['diffuse', ...(profile.normalMaps === false ? [] : ['normal_gl']), 'roughness'].reduce(
      (surfaceSum, mapId) => surfaceSum + catalog.assets[surfaceId].maps[mapId].byte_size,
      0,
    )
  ), 0);

  const stats = Object.freeze({
    schema: GROUND_MATERIAL_LIBRARY_SCHEMA,
    license: catalog.license,
    runtime_policy: catalog.runtime_policy,
    source: 'Poly Haven local pinned CC0 catalog',
    texture_resolution: catalog.texture_resolution,
    texture_count: textures.length,
    procedural_building_maps: Object.freeze({kinds:['plaster','standing-seam'],texture_size:BUILDING_MAP_SIZE,truth:'original-generated-presentation-only',texture_count:Object.keys(plasterTextures).length+Object.keys(seamTextures).length,network_bytes:0}),
    texture_rgba_base_bytes_estimate:textures.reduce((sum,t)=>sum+4*(t.image?.width??1024)*(t.image?.height??1024),0),
    local_compressed_texture_bytes: localTextureBytes,
    anisotropy_requested: requestedAnisotropy,
    anisotropy_active: anisotropy,
    normal_maps: profile.normalMaps !== false,
    normal_convention: 'OpenGL',
    terrain_repeat: Object.freeze(terrainRepeat),
    ground_color_default_mode: groundColorMode,
    ground_color_modes_supported: Object.freeze(geographicGroundColor ? ['satellite', 'pbr'] : ['pbr']),
    ground_color_resolution_policy: 'true-sentinel-2-10m-macro-colour-plus-licensed-cc0-sub-meter-pbr-normals-roughness-no-upsampled-geographic-detail',
    road_asphalt_presentation: Object.freeze({
      diffuse_tint_srgb: roadPresentation.diffuseTintSrgb,
      roughness: roadPresentation.roughness,
      normal_scale: roadPresentation.normalScale,
      rationale: roadPresentation.rationale,
      truth: 'renderer-only-material-calibration-no-road-geometry-or-source-semantics-change',
    }),
    ground_color: groundImagery ? Object.freeze({
      schema: groundImagery.schema,
      mode: 'source-derived-geographic-albedo',
      texture_sha256: groundImagery.textureSha256,
      texture_byte_size: groundImagery.textureByteSize,
      native_ground_sample_distance_m: groundImagery.nativeGroundSampleDistanceM,
      source_name: groundImagery.manifest?.source?.name ?? null,
      provider: groundImagery.manifest?.source?.provider ?? null,
      stac_item_id: groundImagery.manifest?.source?.stac_item_id ?? null,
      redistribution: groundImagery.manifest?.source?.redistribution ?? null,
      truth: groundImagery.truth,
      uv_semantics: groundImagery.manifest?.texture?.uv_semantics ?? null,
      pbr_microdetail: 'poly-haven-normal-and-roughness-only',
      geometry_displacement: false,
    }) : Object.freeze({
      mode: 'generic-pbr-diffuse-fallback',
      truth: 'presentation-only-no-geographic-ground-color',
      geometry_displacement: false,
    }),
    assets: Object.freeze(Object.fromEntries(REQUIRED_SURFACES.map((id) => [id, catalog.assets[id].asset_id]))),
  });

  return {
    materials,
    stats,
    getGroundColorMode() { return groundColorMode; },
    setGroundColorMode,
    dispose() {
      for (const material of new Set(Object.values(materials))) material.dispose();
      for (const texture of textures) texture.dispose();
    },
  };
}
