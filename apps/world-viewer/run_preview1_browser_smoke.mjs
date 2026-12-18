import { execFileSync, spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { resolveGraphicsProfile } from './src/graphicsProfiles.mjs';

const APP_ROOT = resolve(fileURLToPath(new URL('.', import.meta.url)));
const DEFAULT_DIST_ROOT = resolve(APP_ROOT, 'dist');
const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.nwehgt': 'application/vnd.nwe.terrain-height-grid',
};

function parseArgs(argv) {
  const result = {};
  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (!token.startsWith('--')) throw new Error(`unexpected argument: ${token}`);
    const value = argv[index + 1];
    if (!value || value.startsWith('--')) throw new Error(`missing value for ${token}`);
    result[token.slice(2)] = value;
    index += 1;
  }
  return result;
}

function findChrome() {
  if (process.env.CHROME_BIN) return process.env.CHROME_BIN;
  for (const candidate of ['google-chrome-stable', 'google-chrome', 'chromium', 'chromium-browser']) {
    try {
      const found = execFileSync('sh', ['-lc', `command -v ${candidate}`], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
      if (found) return found;
    } catch {}
  }
  throw new Error('Chrome/Chromium not found; set CHROME_BIN');
}

function safePath(root, relative) {
  const normalized = decodeURIComponent(relative).replace(/^\/+/, '');
  const target = resolve(root, normalized || 'index.html');
  const prefix = root.endsWith(sep) ? root : `${root}${sep}`;
  if (target !== root && !target.startsWith(prefix)) return null;
  return target;
}

function readManifest(runtimeRoot) {
  const manifest = JSON.parse(readFileSync(resolve(runtimeRoot, 'manifest.json'), 'utf8'));
  if (manifest.schema !== 'nwe.world-preview-manifest/0.1' || !['REAL_COMPILED', 'REAL_COMPILED_WITH_DERIVED_REALISM'].includes(manifest.status)) throw new Error(`unexpected Preview 1 manifest ${manifest.schema}/${manifest.status}`);
  return manifest;
}

function numericComponent(value, index) {
  const component = Number(value?.[index]);
  if (!Number.isFinite(component)) throw new Error(`character render component ${index} is not finite: ${JSON.stringify(value)}`);
  return component;
}

function runtimePath(relativePath) {
  if (typeof relativePath !== 'string' || !relativePath) return null;
  return `/runtime/${relativePath.replace(/^\.\//, '')}`;
}

function expectedRuntimePaths(manifest) {
  const expected = new Set(['/runtime/manifest.json']);
  for (const layerName of ['terrain', 'roads', 'buildings']) {
    const layer = manifest[layerName];
    for (const field of ['bundle', 'compiled_path']) {
      const path = runtimePath(layer?.[field]);
      if (!path) throw new Error(`${layerName}.${field} missing from Preview 1 manifest`);
      expected.add(path);
    }
  }
  if (manifest.ground_imagery) {
    for (const field of ['manifest', 'texture']) {
      const path = runtimePath(manifest.ground_imagery[field]);
      if (!path) throw new Error(`ground_imagery.${field} missing from Preview 1 manifest`);
      expected.add(path);
    }
  }
  for (const [name, descriptor] of Object.entries(manifest.realism_layers ?? {})) {
    const path = runtimePath(descriptor?.path);
    if (!path) throw new Error(`realism_layers.${name}.path missing from Preview 1 manifest`);
    expected.add(path);
    // A baked tree is accompanied by independently SHA-verified source and
    // derivative provenance; its report is an explicit runtime manifest field.
    if (name === 'tree_asset') {
      const reportPath = runtimePath(descriptor?.report_path);
      if (!reportPath) throw new Error('realism_layers.tree_asset.report_path missing from Preview 1 manifest');
      expected.add(reportPath);
    }
  }
  return expected;
}

function assertBrowserResult(report, manifest, serverRequests) {
  if (!report || report.schema !== 'nwe.world-preview-browser-smoke/0.1') throw new Error(`browser report schema missing: ${report?.schema ?? 'none'}`);
  if (report.status !== 'PASS') throw new Error(`browser report failed: ${report.error ?? 'unknown'}`);
  if (report.phase !== 'REAL WORLD READY') throw new Error(`viewer phase was ${report.phase}`);
  const result = report.result;
  if (result?.schema !== 'nwe.world-preview-runtime/0.1' || result.status !== 'PASS') throw new Error(`runtime result invalid: ${result?.schema}/${result?.status}`);
  if (result.tile_id !== manifest.tile.id) throw new Error(`tile mismatch ${result.tile_id} != ${manifest.tile.id}`);

  const expected = { terrain: manifest.terrain.artifact_sha256, roads: manifest.roads.artifact_sha256, buildings: manifest.buildings.artifact_sha256 };
  for (const [layer, sha256] of Object.entries(expected)) {
    if (result[layer]?.artifact_sha256 !== sha256) throw new Error(`${layer} SHA mismatch ${result[layer]?.artifact_sha256} != ${sha256}`);
    if (result[layer]?.verification_code !== 'RUNTIME_VERIFICATION_PASS') throw new Error(`${layer} browser verification failed: ${result[layer]?.verification_code}`);
  }
  if (result.roads.count !== manifest.roads.compiled_count) throw new Error(`road count mismatch ${result.roads.count} != ${manifest.roads.compiled_count}`);
  if (result.buildings.count !== manifest.buildings.compiled_count) throw new Error(`building count mismatch ${result.buildings.count} != ${manifest.buildings.compiled_count}`);
  const expectedProfile = resolveGraphicsProfile(result.graphics_profile);
  const expectedTerrainVertices = expectedProfile.terrainOutputSize ** 2;
  const expectedTerrainTriangles = (expectedProfile.terrainOutputSize - 1) ** 2 * 2;
  if (result.renderer?.terrain_vertices !== expectedTerrainVertices || result.renderer?.terrain_triangles !== expectedTerrainTriangles) throw new Error(`unexpected terrain mesh ${JSON.stringify(result.renderer)}`);
  if (result.renderer?.road_paths !== manifest.roads.compiled_count) throw new Error(`rendered road count mismatch ${result.renderer?.road_paths}`);
  if (result.renderer?.building_footprints !== manifest.buildings.compiled_count) throw new Error(`rendered building count mismatch ${result.renderer?.building_footprints}`);
  if ((result.renderer?.source_backed_building_heights ?? 0) + (result.renderer?.unresolved_building_heights ?? 0) !== manifest.buildings.compiled_count) throw new Error('building height provenance counts do not close over rendered footprints');
  if (result.terrain?.resolver_calls !== 1 || result.terrain?.scheduler?.loadsCompleted !== 1 || result.terrain?.scheduler?.loadsFailed !== 0) throw new Error(`terrain scheduler mismatch ${JSON.stringify(result.terrain?.scheduler)}`);

  const characterRuntime = result.character;
  const characterWorld = characterRuntime?.character;
  if (characterRuntime?.schema !== 'nwe.preview1-character-runtime-state/0.1' || characterWorld?.schema !== 'nwe.preview1-character-world-controller/0.1') throw new Error(`character runtime/world proof missing: ${JSON.stringify(characterRuntime)}`);
  if (characterWorld.grounding?.source !== 'accepted-dtm-grid' || characterWorld.grounding?.verticalDatum !== 'NN2000') throw new Error(`character grounding semantics invalid: ${JSON.stringify(characterWorld.grounding)}`);
  const authoritativePosition = characterWorld.worldTransform?.position;
  for (const key of ['easting', 'northing', 'height']) {
    if (!Number.isFinite(Number(authoritativePosition?.[key]))) throw new Error(`character authoritative ${key} missing: ${JSON.stringify(authoritativePosition)}`);
  }
  if (characterWorld.worldTransform?.worldFrameId !== 'nwe.preview1.epsg25832-nn2000/0.1') throw new Error(`character world frame invalid: ${characterWorld.worldTransform?.worldFrameId}`);
  const threePose = characterWorld.threePose;
  if (threePose?.coordinateAdapter !== 'atlas-east-north-up -> three-east-up-minus-north') throw new Error(`character coordinate adapter invalid: ${threePose?.coordinateAdapter}`);

  const rendererCharacter = result.renderer?.character;
  const rendererPose = rendererCharacter?.render_pose;
  if (rendererCharacter?.state !== 'idle' || !rendererPose) throw new Error(`renderer character binding missing: ${JSON.stringify(rendererCharacter)}`);
  if (rendererCharacter?.license !== 'CC0-1.0' || rendererCharacter?.runtime_dependency !== 'commit-pinned-renderer-asset') throw new Error(`renderer character provenance invalid: ${JSON.stringify(rendererCharacter)}`);
  const worldLocalX = numericComponent(threePose.position, 0);
  const worldLocalY = numericComponent(threePose.position, 1);
  const worldLocalZ = numericComponent(threePose.position, 2);
  const renderedX = numericComponent(rendererPose.position, 0);
  const renderedY = numericComponent(rendererPose.position, 1);
  const renderedZ = numericComponent(rendererPose.position, 2);
  if (Math.abs(renderedX - worldLocalX) > 1e-5 || Math.abs(renderedZ - worldLocalZ) > 1e-5 || Math.abs((renderedY - worldLocalY) - 0.02) > 1e-5) throw new Error(`renderer character pose diverged from ATLAS-derived pose: ${JSON.stringify({ threePose, rendererPose })}`);
  if (rendererPose.heading_radians !== characterWorld.worldTransform.headingRadians) throw new Error(`renderer/world heading mismatch: ${rendererPose.heading_radians}/${characterWorld.worldTransform.headingRadians}`);

  const characterProbe = result.character_movement_probe;
  if (characterProbe?.schema !== 'nwe.preview1-character-movement-probe/0.1' || characterProbe.status !== 'PASS') throw new Error(`character movement proof missing: ${JSON.stringify(characterProbe)}`);
  if (Math.abs(Number(characterProbe.world_delta?.planar_m) - 1) > 1e-9) throw new Error(`character movement distance invalid: ${JSON.stringify(characterProbe.world_delta)}`);
  if (characterProbe.grounding?.source !== 'accepted-dtm-grid' || characterProbe.walk_state_observed !== 'walk' || characterProbe.idle_state_observed_after_stop !== 'idle') throw new Error(`character movement state/grounding invalid: ${JSON.stringify(characterProbe)}`);
  if (characterProbe.renderer_pose_matches_derived !== true || characterProbe.camera_follow?.status !== 'PASS') throw new Error(`character renderer/camera movement proof invalid: ${JSON.stringify(characterProbe)}`);
  if (result.renderer?.camera_mode !== 'first-person') throw new Error(`character camera mode invalid: ${result.renderer?.camera_mode}`);
  const cameraTarget = result.renderer?.camera?.target;
  if (!Array.isArray(cameraTarget) || Math.abs(Number(cameraTarget[0]) - worldLocalX) > 1e-5 || Math.abs(Number(cameraTarget[1]) - (worldLocalY + 1.7)) > 1e-5 || Math.abs(Number(cameraTarget[2]) - worldLocalZ) > 1e-5) throw new Error(`live camera target diverged from character: ${JSON.stringify({ cameraTarget, threePose: [...threePose.position] })}`);

  const controls = result.character_controls;
  if (controls?.schema !== 'nwe.preview1-character-controls/0.1' || controls.touch !== 'separate overlay buttons' || !String(controls.keyboard).includes('W/S')) throw new Error(`character controls proof missing: ${JSON.stringify(controls)}`);

  const firstFrame = result.renderer?.first_frame;
  if (!firstFrame || !['webgpu', 'webgl2'].includes(firstFrame.backend)) throw new Error(`renderer first-frame proof missing: ${JSON.stringify(firstFrame)}`);
  if (firstFrame.backend !== result.renderer?.backend) throw new Error(`renderer backend/first-frame mismatch: ${result.renderer?.backend}/${firstFrame.backend}`);

  const materialLibrary = result.renderer?.material_library;
  if (materialLibrary?.license !== 'CC0-1.0' || materialLibrary.runtime_policy !== 'same-origin-local-assets-only') throw new Error(`local PBR material proof missing: ${JSON.stringify(materialLibrary)}`);
  const procedural = materialLibrary.procedural_building_maps;
  const kinds = procedural?.kinds;
  if (!Array.isArray(kinds) || kinds.length !== 2 || !kinds.includes('plaster') || !kinds.includes('standing-seam')
      || procedural.texture_count !== 6 || procedural.network_bytes !== 0
      || procedural.truth !== 'original-generated-presentation-only') {
    throw new Error(`procedural building map evidence invalid: ${JSON.stringify(procedural)}`);
  }
  const baseMaterialTextureCount = 4 * 3;
  const expectedProceduralTextureCount = 2 * 3;
  const geographicTextureCount = materialLibrary.ground_color?.mode === 'source-derived-geographic-albedo' ? 1 : 0;
  const expectedMaterialTextureCount = baseMaterialTextureCount + expectedProceduralTextureCount + geographicTextureCount;
  if (materialLibrary.texture_count !== expectedMaterialTextureCount || materialLibrary.normal_maps !== true) throw new Error(`high-profile material maps missing: ${JSON.stringify(materialLibrary)}`);
  if (!Object.values(materialLibrary.assets ?? {}).includes('asphalt_02')) throw new Error(`asphalt asset identity missing: ${JSON.stringify(materialLibrary.assets)}`);
  const post = result.renderer?.post_processing;
  if (result.graphics_profile === 'high' && !(post?.enabled && post.ambient_occlusion && post.bloom)) throw new Error(`high-profile post effects missing: ${JSON.stringify(post)}`);

  const webRealism = result.renderer?.web_realism;
  if (manifest.status === 'REAL_COMPILED_WITH_DERIVED_REALISM') {
    if (webRealism?.status !== 'READY') throw new Error(`required web realism did not reach READY: ${JSON.stringify(webRealism)}`);
    for (const name of ['building_surface', 'roof_orientation', 'vegetation', 'road_realism', 'street_detail']) {
      const descriptor = manifest.realism_layers?.[name];
      if (!descriptor?.artifact_sha256) throw new Error(`required realism descriptor missing: ${name}`);
      if (webRealism.transport?.[name]?.sha256 !== descriptor.artifact_sha256) throw new Error(`browser realism SHA mismatch for ${name}: ${webRealism.transport?.[name]?.sha256} != ${descriptor.artifact_sha256}`);
    }
    const tree = manifest.realism_layers?.tree_asset;
    if (tree) {
      if (webRealism.near_tree_asset?.status !== 'VERIFIED_PRESENTATION_ONLY'
          || webRealism.near_tree_asset.runtime_sha256 !== tree.sha256
          || webRealism.near_tree_asset.source_sha256 !== tree.source_sha256
          || webRealism.near_tree_asset.triangles !== tree.triangles
          || webRealism.near_tree_asset.instance_cap !== tree.max_near_instances) {
        throw new Error('browser near-tree source/derivative identity mismatch');
      }
      const visualTrees = result.renderer?.vegetation;
      if (visualTrees?.near_field_authored_asset !== true
          || visualTrees.near_field_source_sha256 !== tree.source_sha256
          || visualTrees.near_field_triangles_per_tree !== tree.triangles
          || visualTrees.near_field_max_instances !== tree.max_near_instances) {
        throw new Error('browser near-tree integration not active');
      }
    }
    if (!(webRealism.street_detail?.feature_part_count > 0)) throw new Error(`required street detail source geometry missing: ${JSON.stringify(webRealism.street_detail)}`);
    if (result.renderer?.street_detail?.source_feature_part_count !== webRealism.street_detail.feature_part_count) throw new Error(`street detail renderer/source count mismatch: ${result.renderer?.street_detail?.source_feature_part_count} != ${webRealism.street_detail.feature_part_count}`);
  }

  const runtimeRequests = report.runtime_requests ?? [];
  if (!Array.isArray(runtimeRequests) || runtimeRequests.length === 0) throw new Error('runtime request audit is empty');
  if (runtimeRequests.some((url) => new URL(url).origin !== serverRequests.origin)) throw new Error(`runtime escaped same-origin snapshot: ${JSON.stringify(runtimeRequests)}`);
  const expectedPaths = expectedRuntimePaths(manifest);
  const actualPaths = new Set(runtimeRequests.map((url) => new URL(url).pathname));
  const missingPaths = [...expectedPaths].filter((path) => !actualPaths.has(path));
  const unexpectedPaths = [...actualPaths].filter((path) => !expectedPaths.has(path));
  if (missingPaths.length || unexpectedPaths.length) throw new Error(`runtime request set diverged from manifest: ${JSON.stringify({ missingPaths, unexpectedPaths, runtimeRequests })}`);

  const browserPaths = serverRequests.paths.map((request) => request.split(' ')[1]);
  if (!browserPaths.includes('/assets/materials/polyhaven/manifest.json')) throw new Error('local material manifest was not requested');
  if (browserPaths.filter((path) => path.endsWith('.jpg')).length < 12) throw new Error(`expected twelve local PBR JPG requests: ${JSON.stringify(browserPaths)}`);

  return {
    schema: 'nwe.world-preview-browser-proof/0.1', status: 'PASS', tile_id: result.tile_id, phase: report.phase,
    runtime_request_count: runtimeRequests.length, runtime_unique_path_count: actualPaths.size, runtime_manifest_path_count: expectedPaths.size, raw_source_runtime_calls: 0,
    renderer: { backend: result.renderer.backend, preference: result.renderer_preference, graphics_profile: result.graphics_profile, fallback: result.renderer.fallback ?? null, first_frame: firstFrame, camera_mode: result.renderer.camera_mode, camera: result.renderer.camera, material_library: materialLibrary, post_processing: post, web_realism: webRealism, street_detail: result.renderer.street_detail, building_facades: result.renderer.building_facades },
    character: { world_frame_id: characterWorld.worldTransform.worldFrameId, grounding: characterWorld.grounding, authoritative_position: authoritativePosition, renderer_state: rendererCharacter.state, renderer_pose: rendererPose, movement_probe: characterProbe, controls, presentation_ground_lift_m: 0.02 },
    terrain: { sha256: result.terrain.artifact_sha256, retained_bytes: result.terrain.retained_bytes, vertices: result.renderer.terrain_vertices, triangles: result.renderer.terrain_triangles, timing_ms: result.terrain.timing_ms },
    roads: { sha256: result.roads.artifact_sha256, count: result.roads.count },
    buildings: { sha256: result.buildings.artifact_sha256, count: result.buildings.count, source_backed_heights: result.renderer.source_backed_building_heights, unresolved_heights: result.renderer.unresolved_building_heights },
    browser_requests: serverRequests.paths,
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const runtimeRoot = resolve(args['runtime-root'] ?? '');
  const distRoot = resolve(args['dist-root'] ?? DEFAULT_DIST_ROOT);
  const output = resolve(args.output ?? 'preview1-browser-smoke.json');
  const timeoutMs = Number(args['timeout-ms'] ?? '90000');
  if (!args['runtime-root']) throw new Error('--runtime-root is required');
  if (!Number.isInteger(timeoutMs) || timeoutMs <= 0) throw new Error('--timeout-ms must be a positive integer');
  const manifest = readManifest(runtimeRoot);
  const chrome = findChrome();

  let resolveResult;
  let rejectResult;
  const resultPromise = new Promise((resolvePromise, rejectPromise) => { resolveResult = resolvePromise; rejectResult = rejectPromise; });
  const requestPaths = [];
  const server = createServer((req, res) => {
    try {
      const url = new URL(req.url, 'http://127.0.0.1');
      requestPaths.push(`${req.method} ${url.pathname}`);
      if (req.method === 'POST' && url.pathname === '/__preview_report') {
        const chunks = [];
        req.on('data', (chunk) => chunks.push(chunk));
        req.on('end', () => {
          try {
            const report = JSON.parse(Buffer.concat(chunks).toString('utf8'));
            res.writeHead(204).end();
            resolveResult(report);
          } catch (error) {
            res.writeHead(400).end(String(error));
            rejectResult(error);
          }
        });
        return;
      }

      let filePath;
      if (url.pathname.startsWith('/runtime/')) filePath = safePath(runtimeRoot, url.pathname.slice('/runtime/'.length));
      else filePath = safePath(distRoot, url.pathname === '/' ? 'index.html' : url.pathname);
      if (!filePath) { res.writeHead(403).end('forbidden'); return; }
      let bytes;
      try { bytes = readFileSync(filePath); } catch { res.writeHead(404).end('not found'); return; }
      const extension = extname(filePath);
      res.writeHead(200, { 'content-type': MIME[extension] ?? 'application/octet-stream', 'cache-control': extension === '.nwehgt' ? 'public, max-age=3600, immutable' : 'no-store' });
      res.end(bytes);
    } catch (error) {
      res.writeHead(500).end(error instanceof Error ? error.stack : String(error));
    }
  });

  await new Promise((resolvePromise, rejectPromise) => { server.once('error', rejectPromise); server.listen(0, '127.0.0.1', resolvePromise); });
  const address = server.address();
  const port = typeof address === 'object' && address ? address.port : null;
  if (!port) throw new Error('browser smoke server did not expose a port');
  const origin = `http://127.0.0.1:${port}`;

  const profile = mkdtempSync(resolve(tmpdir(), `nwe-preview1-browser-${Date.now()}-`));
  const query = new URLSearchParams({
    previewManifest: `${origin}/runtime/manifest.json`,
    previewReport: `${origin}/__preview_report`,
    previewAuditOrigin: '1',
    previewCharacterMovementProbe: '1',
    requireRealism: '1',
    graphics: 'high',
  });
  const url = `${origin}/?${query}`;
  const chromeArgs = [
    '--headless=new', '--no-first-run', '--no-default-browser-check', '--no-sandbox', '--disable-dev-shm-usage',
    '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
    '--ignore-gpu-blocklist', '--enable-webgl', '--use-gl=angle', '--use-angle=swiftshader', '--window-size=1280,800',
    `--user-data-dir=${profile}`, url,
  ];
  const child = spawn(chrome, chromeArgs, { stdio: ['ignore', 'pipe', 'pipe'], detached: true });
  let chromeLog = '';
  child.stdout.on('data', (chunk) => { chromeLog += chunk.toString(); });
  child.stderr.on('data', (chunk) => { chromeLog += chunk.toString(); });
  const timeout = setTimeout(() => { rejectResult(new Error(`Preview 1 browser smoke timed out after ${timeoutMs} ms\n${chromeLog.slice(-5000)}`)); }, timeoutMs);

  try {
    const report = await resultPromise;
    const proof = assertBrowserResult(report, manifest, { origin, paths: requestPaths });
    writeFileSync(output, `${JSON.stringify(proof, null, 2)}\n`);
    console.log(JSON.stringify(proof, null, 2));
  } finally {
    clearTimeout(timeout);
    try { process.kill(-child.pid, 'SIGTERM'); } catch {}
    await new Promise((resolvePromise) => server.close(resolvePromise));
    try { rmSync(profile, { recursive: true, force: true, maxRetries: 20, retryDelay: 250 }); }
    catch (error) {
      if (!['ENOTEMPTY', 'EBUSY', 'EPERM'].includes(error?.code)) throw error;
      console.warn(`Preview 1 browser profile cleanup deferred: ${error.code}`);
    }
  }
}

main().catch((error) => { console.error(error instanceof Error ? error.stack : String(error)); process.exitCode = 1; });
