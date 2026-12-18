# SURFACE worklog

Record date, exact code/input revision, decisions, measurements and failed checks. Distinguish downloaded, processed, runtime-loaded and independently validated. Store large evidence locally, not in Git.

## 2026-12-15 • Bootstrap

- Isolated worktree and branch from PR #92 `117be0211cc4c7232992ceb90b7f043dec32971e`.
- Reuse the 319-resource verified local inventory; no new library download. Keep #91, UE and the existing #92 checkout untouched.
- First gate: verify 229 PBR sources and registry export while a separate worker prepares the optimization pilot. Known dependency: existing #92 check treats JSON key order as semantic; reproduction belongs on the stacked branch.

- Inventory: 229/229 materials passed recorded local SHA-256 and size checks (9,599,079,266 source bytes). All include base color, GL normal and roughness; only 55 declare physical scale. See [inventory evidence](inventory.md). Embedded model textures are not yet covered by this baseline.
- Python inventory regressions: 5/5. Export writes a portable metadata snapshot; neither source nor derived texture files enter Git.
- #92 catalog regression: compare the four required role keys without imposing object serialization order. Original material test and real offline `--material-bindings` CLI overlay both reached `GROUND_MATERIAL_ASSETS_PASS`. No changes to #92 itself.

## 2026-12-15 • First texture QA and export pilot

- The second inventory pass still reports 229 verified, zero failed and 11 pre-blocked. Reused source/variant paths now reject inconsistent SHA-256 or size declarations; SENTINEL reproduced the original false acceptance and checked the corrected behavior.
- [Model texture scan](model-textures.md): 100 web GLBs, 16 source glTFs and 44 generated prop GLBs, zero scan failures. The web build has 37 image entries shared by sRGB and linear roles; inspect renderer bindings before changing them.
- [Asphalt007 pilot](../../tools/visual-data/surface-pack/README.md): five correctly labeled KTX2 files with 11 mips each, validated and decoded in an isolated WebGL2 scene on RTX 2080 Super. The KTX2 maps cost 4,265,133 bytes on disk vs 2,431,139 for the source web JPEGs; not a transfer saving. 6,990,640 bytes is compressed GPU upload payload, not measured VRAM; the two timing samples do not establish a speedup. Same-camera screenshots and exact artifacts are preserved locally.
- Separate Unreal import package: five SHA-256-verified 2K maps, 17,515,540 source bytes, DX normal and declared color spaces; no editor, cooking or runtime claim.
- Do not promote these variants to the app yet. Next, calibrate physical units and visual QA, resolve role conflicts, test channel packing/encoding against transfer and quality budgets, and run matched-backend GPU timing and VRAM checks with LUMEN/STRØM. Keep FORGE untouched.

- OpenCode profile: `.opencode/agents/SURFACE.md` is a selectable primary agent. Open the `NWE-SURFACE` worktree in OpenCode, select SURFACE and tell it to resume the queue. No default agent or model is forced. Persistence comes from the branch, queue and worklog; OpenCode must have a running session to execute work.

## 2026-12-15 • Scale, seam and lookalike audit

- Inputs: portable export from PR #92 head `117be0211cc4c7232992ceb90b7f043dec32971e` (229 verified, 0 failed, 11 pre-blocked) and 30 local ambientCG detail pages. No provider calls, source writes or new downloads.
- New read-only [surface_quality.py](../../tools/visual-data/surface_quality.py) consumes that export, checks every variant header, joins provider scale metadata, measures periodic edges and compares perceptual hashes. Output and contact sheet stayed in `/tmp/opencode/surface-qa/`; neither enters Git. The optional contact sheet is a local visual aid.
- Headers: 2,515 variant headers checked; 0 dimension/format mismatches.
- Scale: 55 declared sizes; 55/55 match the local provider record; 0 conflicts; 0 provider scales missing from the registry. 174/229 remain undeclared (163 ambientCG, 11 Poly Haven). Derived source x-axis density is 3.793–54.613 px/cm (median 14.124); web x-axis 1.896–22.756 px/cm (median 5.120).
- Uncertain scale/aspect: `pavingstones150` is 2048×1024 (web 1024×512) against a provider-declared 90×90 cm, so density is anisotropic. This is not a provider conflict; it needs an explicit per-axis tiling or render check before 1:1 use.
- Seams: three advisory flags at a bounded 256 px base-color decode: `planks040` horizontal (0.086505, threshold 0.080514), `roofingtiles006` vertical (0.021169, threshold 0.018365) and `roofingtiles009` vertical (0.010830, threshold 0.010000). 2×2 local previews at 256 and 512 px showed the wraps as plank/tile boundaries rather than a torn texture; `planks040` is the most visible. This does not replace a tiled renderer/mip check. No material was rejected.
- Duplicates: 0 exact base-color groups. Two leads: `roofingtiles014a`/`014b` (lookalike, base 8, normal 18, histogram 0.8291, layout 0.8629) and `roofingtiles001`/`003` (structural family, base 14, normal 4). The nearest pHash pair (`roofingtiles001`/`002`, distance 6) failed the combined histogram/layout test, so pHash alone was not used. No merge, delete or relabel.
- Tests: 13/13 `test_surface_quality.py`; 24/24 `test_surface*.py` including the existing inventory and model-texture suites. The inventory role parser was extracted without changing its behavior and now has direct coverage for web and Poly Haven names.
- Limits recorded in [quality.md](quality.md): headers are not a full decode; scale is provider metadata, not calibration; seam analysis is base-color-only at 256 px and can hide a one-pixel crack; perceptual thresholds are provisional and corpus-specific.
- Queue effect: SURFACE-01 is verified with explicit limits; the automated part of SURFACE-05 is recorded, while model-embedded texture provenance/semantics remain. SURFACE-02 and SURFACE-03 remain handoff/coordination-blocked. No push or merge without separate approval.

## 2026-12-15 • Nannestad runtime material audit

- Inputs: this branch at `b0b03fd` (the verified PR #92 library is reused in place), runtime source under `apps/world-viewer/src`, `engine/world/nannestad/studies.json`, and the local Poly Haven API snapshot for provider extents and authors. No provider call, no runtime API call, no new download and no binary in Git.
- New table [nannestad-materials.json](../../tools/visual-data/nannestad-materials.json): 44 file rows across 17 assets, each with SHA-256, byte size, decoded pixels, declaration source, runtime consumer and status. 33 runtime files (40,497,861 B), 4 declared-unused (12,287,456 B), 7 staged-unbound (5,758,517 B).
- New read-only verifier [nannestad_materials.py](../../tools/visual-data/nannestad_materials.py) re-checks the table against the bytes and sources: file digests/dimensions, every digest literal in `manifest.json`, `verge.json`, `surfaceMaps.mjs` and `frontage.mjs` (and rejects unaudited pins), runtime versus unused/unbound status, `studies.json` digests, same-image base/normal pairs, area-weighted texel density and the `architecture.mjs` guard. Optional `--registry` checks the `in_verified_registry` claims against the PR #92 export. Reports stay outside Git.
- Verified: 44/44 rows match; all declared pins are audited; 36/36 study GLB digests match. 45 textured study materials in 20 models, 64-465 texels/m; only `brick` (64) is below the provisional 96 floor and it is replaced at runtime.
- Same-image base/normal: 30 images, 32 material instances in 17 landmark GLBs; 11 images/13 instances in the 36 studies, of which 12 materials are replaced by `facadeFinish`; `panel_orange` keeps its colour and loses the invalid normal through the runtime guard.
- Physical scale against provider extents: `grey_roof_01` (8.0 m) is repeated over 2.4/4.0/2.2 m = 0.30/0.50/0.28x; `weathered_plank_siding` (1.57 m) over 4.0 m = 2.55x, and 1.1 m embedded = 0.70x; `brick_wall_001` (3.0 m) is correct on the facade but 0.44x in generic `brickwork()`; `grass_ground` 2.96 vs 2.51 m = 1.18x; `gravel_floor_04` 1.74 vs 2.46 m = 0.71x. Autocorrelation periods (roof rows 38 px, plank rows 147 px, brick columns 70 px) are image estimates, not survey. No runtime scale was changed; roof/plank/brick fixes belong to LUMEN and the model owners.
- Realism: asphalt, gravel, lawn and generic detail layers are plausible-generic; roofs, timber and brick are plausible with a measured scale caveat; panels/signs and window interiors are generated presentation, not surveys; `forest_ground_04` is only a macro colour lookup in explore. Dated Commons references (CC BY-SA 4.0) were used visually only and are not committed or baked in.
- Unresolved findings: `nature/Diffuse.jpg`, `Diffuse-mobile.webp` and `nor_gl.jpg` are loaded without a digest pin or credit although they match a 1K derivative of verified `grass_ground`; `brick_wall_001` is outside the verified 229 registry (no provider byte receipt, absent from `ASSET.md`/`CREDITS.md`); `clean_asphalt` and `leafy_grass` are declared in `verge.json` and described in `ASSET.md` but not sampled; `asphalt_02` is staged yet `run_preview1_browser_smoke.mjs:178` still asserts it; `patches_*` is unbound with unresolved provenance; 14 landmark GLBs (18,814,248 B) are unreferenced.
- Tests: 8/8 new `test_surface_nannestad_materials.py`; 32/32 `test_surface*.py` including the existing inventory, model-texture and quality suites.
- Limits: files and source only, no browser frame, GPU state, backend, frame time or VRAM; provider extents are a local snapshot; feature periods are not calibrated; the density floor is a SURFACE heuristic.
- Queue effect: SURFACE-05 evidence is complete with these limits; SURFACE-07 independent review remains. Coordination is through draft #93 stacked on #92; the SURFACE branch is pushed to #93 and a status comment is posted on #92, whose FORGE-owned branch is not modified.

## 2026-12-15 • Pine Forest 2k working copy

- The request named "Pinewood collection", which does not exist. The live Poly Haven collection index has 8 collections; the only pine collection is `pine_forest` (Pine Forest, 15 assets: 12 models and 3 textures, published 2023-10-04). The user confirmed Pine Forest.
- Preflight from the provider file index: the whole collection is 67.62 GB; the scene zip is 2,746,288,533 B. Chosen scope after correction: `blend/2k` plus its 97 referenced textures, 1,855,025,614 B. Free disk was 220 GB, and staging is atomic, so peak temporary bytes equal the final size.
- Acquired with `polyhaven_library.py` into `~/.cache/nwe92/collections/pine_forest/2k-blend`: 112 files, 15 asset variants, MD5 verified per file and SHA-256 recorded in `manifest.json`. One 4,529,321 B texture was reused from the verified `forest_ground_04` library instead of being downloaded again.
- The adapter gained an optional verified `reuse` map (local file replaces a planned download, checked by size and MD5) with a regression test.
- Not fetched: glTF (its `.bin` and textures would add 2.73 GB), the flat JPG set (0.427 GB), other formats and resolutions, and the scene zip. All Pine Forest assets are CC0-1.0. No runtime API call and no binary in Git.

## 2026-12-16 • Phase 2: contract v2, scale, resolver, repair

- Inputs: this branch at `ba91c34`, the verified PR #92 local library, a fresh v1 export (`229 verified; 0 failed; 11 pre-blocked`, generated read-only from `~/.cache/nwe92`), and the live Poly Haven collection index only to resolve the collection name. No new asset download, no runtime API call and no binary in Git.
- SURFACE-02 [contract v2](../../docs/surface/contract-v2.md): `surface_contract.py` projects the v1 export into `nwe.surface.material-contract/2` with identity, semantics, provenance, physical extent and basis, per-map color space/channels/texel density/GPU estimate, LOD, compression state, state variants, costs and validation. 229 materials, 0 validation errors; 55 provider-declared extents, 174 unknown, 0 estimated; 32 metallic and 14 opacity maps; 440,386,918 B web transfer; 33,221,683,324 B GPU-residency bound (largest variants with mips, an estimate, not VRAM). The validator rejects unlabelled extents, wrong color spaces, missing required roles, renderer-specific values and location constants. `nwe.surface.layer-stack/1` covers macro/micro, detail normals, blending, wetness, puddles, snow, dirt, wear, aging, moss, season and decals with bounded params and deterministic seed/digest.
- Physical scale: `surface_scale.py` exhausted provider metadata first, then measured bounded base-color autocorrelation with documented structure priors on the 174 undeclared materials. Result: 55 provider-declared, 1 full low-confidence estimate, 30 partial single-axis candidates, 143 unknown. No estimate was written into the contract; absolute scale cannot be recovered credibly from a period without a survey anchor. `grey_roof_01`, `weathered_plank_siding` and `brick_wall_001` corrections remain a LUMEN/model-owner contract.
- Semantic resolver: `surface_resolver.py` implements `nwe.surface.material-request/1` and deterministic selection with documented/probable/fallback/missing levels, newest-evidence-wins with retained provenance, and a 32-request coverage battery. Coverage: 22 documented, 5 probable, 1 fallback, 4 missing (road marking paint, glass, natural gravel, water surface); roof felt is also a named gap. Rules contain no location or renderer constants.
- Model repair: `surface_model_repair.py` is non-destructive. Over 56 landmark GLBs it found 17 models needing repair, 32 same-image base/normal material instances, 0 further review findings and 0 errors; 10 image payloads are shared across models. Applied copies (17 GLBs + manifest with source/output SHA-256) are in `/tmp/opencode/repaired-landmarks`; originals are byte-identical. No normal map is synthesized.
- GPU optimization: `surface_encode_compare.py` measured JPEG q90 vs WebP q90 for one representative of each of 7 classes. WebP/JPEG byte ratios at 2048 px: metal 0.50, facade 0.72, roof 0.77, road 0.81, rock 0.98, wood 1.01, grass 1.03; grass and wood are larger at 512-1024 px. Transfer size only, no visual review. KTX2/UASTC/ETC1S, GPU upload, VRAM, frame time and streaming are blocked: no encoder is installed and no matched backend or GPU harness is available here. The Asphalt007 pilot stays unpromoted.
- Acceptance area: only one 1 km x 1 km Nannestad tile is staged, so material checks cover 1 km2 of the 3 x 3 km standard. No browser before/after images were produced (no capture harness in this session); the area was not expanded.
- Integration with #91: contract fixtures and the request schema are ready, but no #91 artifact is present in this worktree, so no real integration test was possible. FORGE/LUMEN/STRØM acceptance remains pending.
- Tests: new `test_surface_contract.py` (7), `test_surface_scale.py` (6), `test_surface_resolver.py` (8), `test_surface_model_repair.py` (5) and `test_surface_encode_compare.py` (2); all `test_surface*.py` pass.
- Limits: no GPU/VRAM/frame-time measurement, no visual quality comparison, no consumer acceptance, no #91 artifacts, and scale/semantic estimates are heuristics with explicit uncertainty.
- Queue effect: SURFACE-02 implemented with handoff pending; SURFACE-03 still blocked; SURFACE-05 evidence complete; SURFACE-06 ready with a gap list but no download.

## 2026-12-16 • Scale-correction contract for LUMEN

- Added `surface_scale_corrections.py` (`nwe.surface.scale-correction-contract/1`) with 8 bindings for the three measured deviations: 5 LUMEN-fixable UV/catalog bindings and 3 embedded-GLB bindings owned by the model owner. No geometry is changed; each binding records current tile, provider patch as the recommended tile, correction factor, UV multiplier, current/recommended feature size and owner.
- Bindings: `grey_roof_01` rooflines 2.4→8.0 m (3.333x), catalog roof 4.0→8.0 m, Smedstuvegen roof 2.2→8.0 m; `weathered_plank_siding` catalog wall 4.0→1.57 m (0.393x), Smedstuvegen wall/accent 1.1→1.57 m; `brick_wall_001` generic masonry 1.333→3.0 m (2.25x), school pale brick 1.681→3.0 m. `frontage.mjs:160` is recorded as already compliant at 3.0 m.
- Validator rejects a recommended tile that differs from the provider patch, a geometry change, a LUMEN owner on a model-only binding, or renderer-specific instructions. 5/5 new tests pass; contract validates with 0 errors.
- Limits: tile sizes are provider records plus image measurements, not survey; the contract states the correction but does not prove LUMEN applied it, and SURFACE does not edit the embedded models.


## 2026-12-16 — FORGE consumer review / resolver safety

Frank P2: broad category matches no longer qualify as documented. A named rule
requires an explicit provider family name; NVDB grus cannot select pavingstones.
Missing family is returned as null with an explicit reason. Explicit building
roles constrain candidate families; shell underside and unknown materials are
unassigned. Geometry metadata is not material evidence. Normalized aliases and
explicit material-field precedence avoid stale generic hints. Unknown physical
scale stays null. Prior coverage counts refer to the old resolver and must be
regenerated against the local library. Added targeted fixtures and CI; no asset
download, geometry edit or production binding. LUMEN scale correction remains
separate. CI pending.

## 2026-12-16 • FORGE artifact integration and resolver family fix

- Synced #93: remote advanced `44e6575..2333cd2` ("require material family match and constrain FORGE building roles"); local was an ancestor, so the worktree fast-forwarded without rewriting anything. #91 head remains `2a36be0`.
- Fetched artifact 16942933422 (`real-building-reconstruction-evidence`, 1,139,653 B) for run 49672157352 into `/tmp/opencode/forge-evidence`. The ZIP SHA-256 is `5a4f447e292e95a9e314c9e83a3dceae06b1668fd2137e2e815761badd34ab2c`, exactly the stated value. It holds 49 files in two areas.
- Artifact verification: all 18 GLB SHA-256 values are recorded in the area reports and were re-hashed; 18/18 `candidate_canonical_sha256` extras match RFC 8785 canonicalization of the corresponding candidate JSON (recomputed with the repo's pinned `canonicalize` 3.0.0); EPSG:25832, NN2000, axes X=east/Y=up/Z=-north, origin equal to the candidate grid west/north at height 0, no node transforms; material-ready and base GLBs have identical sorted vertex payloads and triangle counts. Final F variant: Nannestad 6/40, Ramstad 8/13, 14/53.
- Material-ready GLBs use `nwe.semantic-metric-uv/1` with metre UVs, roles `building.roof`, `building.facade`, `building.floor`, `textures_embedded: false` and `material_assignment: unassigned-semantic-role`.
- New [forge_material_adapter.py](../../tools/visual-data/forge_material_adapter.py) (`nwe.surface.forge-material-binding/1`): verifies the artifact, rejects unrecorded GLB hashes and geometry changes, binds base color, normal, packed metallic/roughness and AO at most 1024 px, applies `KHR_texture_transform` scale `1/extent_m` for metric UVs, keeps `building.floor` unknown (shell underside), and labels roof/facade choices as illustrative presentation with no observed evidence. Deterministic output (byte-identical across two runs).
- Real run: 2 areas, 6 material-ready models, 18 material slots, 12 illustrative bindings, 6 unknown floors, 48 embedded maps, 0 errors, 16 MB under `/tmp/opencode/forge-bound`; report `/tmp/opencode/forge-binding-report.json`. Illustrative choices: roof `surface:ambientcg:roofingtiles006` (3.2 m, UV 0.3125), facade `surface:ambientcg:bricks105` (2.4 x 1.2 m, UV 0.4167 x 0.8333).
- Resolver correction: `normalize` now splits camel case and `family_matches` matches complete token sequences or compound tokens (RoofingTiles = roofing + tiles). This removes false negatives such as PaintedPlaster and CorrugatedSteel while keeping the strict family gate. Regenerated coverage with the 229-material contract: 22 documented, 3 probable, 0 fallback, 7 missing (road gravel, shoulder gravel, road marking paint, glass, roof felt/bitumen, natural gravel, water). 14/14 resolver tests pass (11 existing + 3 new).
- Building failure breakdown from the F area reports (39/53 not exported): 35 `insufficient-roof-coverage`, 2 `unstable-boundary-height`, 1 `roof-boundary-gap`, 1 `insufficient-local-boundary-support`; LiDAR fit is `insufficient-points` for all 53, DOM is `complex-or-unsupported` for 34. This is a diagnosis from FORGE's own report, not a change to FORGE's algorithm.
- Docs: new [forge-material-binding.md](forge-material-binding.md); queue adds SURFACE-08.
- Limits: no browser/GPU render or before/after image, no LUMEN acceptance, no observed material evidence, and the source archives are absent so area archive hashes were not re-verified.

## 2026-12-16 • Applied material-library scale corrections

- Applied the SURFACE-owned catalog sizes from the scale-correction contract in `apps/world-viewer/public/assets/materials/polyhaven/manifest.json`: `building_walls` 4.0 -> 1.57 m and `building_roofs` 4.0 -> 8.0 m. `terrain` (4 m) and `road_asphalt` (2 m) are unchanged because they are not part of the documented correction set.
- `node apps/world-viewer/test_ground_material_assets.mjs` passes (`GROUND_MATERIAL_ASSETS_PASS`) with the pinned three 0.187.0 from the main checkout, reached through a temporary `apps/world-viewer/node_modules` symlink that was removed immediately. No other worktree was modified and no dependency was installed.
- Generated two reviewable text patches instead of editing files SURFACE does not own: `docs/surface/patches/lumen-material-scale.patch` (roofLines UV divisor 2.4 -> 8.0, landmarks brick repeat 4/3 -> 1, architecture school brick multiplier 2.38 -> 4/3) and `docs/surface/patches/model-embedded-material-scale.patch` (Smedstuvegen bake scales 2.2 -> 8.0, 1.1 -> 1.57). Both pass `git apply --check` and neither is applied.
- No renderer source, model GLB, collision, world coordinate or material source identity was changed. The two patches are the reviewable handoff; the catalog change is the only applied correction.
- Limits: no visual render after the catalog change, so the physical correction is not yet visually accepted; LUMEN and the model owner must apply and validate their patches.

## 2026-12-16 • Layer-stack presets and validation

- Extended `nwe.surface.layer-stack/1` validation: `blend` enum (mix/multiply/overlay/screen/add), `space` (srgb/linear), unique layer `id`, and `mask` with source (geometry/vertex_color/texture/slope/height/ao/curvature/noise), optional RGBA channel and an ordered [0,1] range.
- Added seven renderer-neutral presets: wet-asphalt, snow-roof, moss-stone, worn-facade, seasonal-grass, snow-ground and shop-decal. All validate with zero errors and stable canonical digests; `--preset NAME` prints one and `--presets DIR` writes all. They reference verified material IDs but make no world-object claim.
- 9/9 contract tests (7 existing + 2 new), including rejection of an unknown blend, an invalid mask source/range and a duplicate layer id.
- Limits: these are material descriptions and fixtures, not shader code or visual evidence; LUMEN owns realization and no GPU/VRAM measurement is involved.

## 2026-12-16 • FORGE failure-cause analysis

- Added `forge_failure_analysis.py` (`nwe.surface.forge-failure-analysis/1`), a read-only classifier for FORGE area reports. It separates data-limited, algorithmic/complexity, conflicting-source, boundary/topology and unstable-fit cases using recorded statuses, preview reasons, coverage and fit metrics; it never re-runs FORGE or changes thresholds.
- Result on the verified artifact, F variant (53 buildings, 14 exported, 39 not): complex-roof-or-algorithm 26, insufficient-roof-coverage 35, source-conflict 29, lidar-density 39, photogeometry-coverage 2, photogeometry-density 3, boundary-support 2, unstable-fit 2. Assessments for the 39: 22 algorithmic-or-complexity, 13 mixed, 2 algorithmic, 2 geometry-or-topology.
- Per area: Nannestad 6/40 (21 complex, 34 roof coverage, 34 LiDAR density, 25 source conflict); Ramstad 8/13 (5 complex, 1 roof coverage, 5 LiDAR density, 4 source conflict, 2 boundary support, 2 unstable fit).
- Each building gets a recommendation aimed at FORGE (extend piecewise roofs, temporal fusion, boundary/foundation checks); no FORGE code, branch or threshold was touched.
- 8/8 tool tests pass. Limits: the classification follows FORGE's recorded fields, not new geospatial evidence; a category count is multi-label, not a single root cause.


## 2026-12-16 — independent integration review

At Savant head af5620d the adapter accepted hashes from arbitrary report fields,
never recomputed candidate identity and emitted GLBs even after geometry/CRS
errors. Sorted vertex multisets did not prove topology. The fix binds exact
area/photo/variant hashes and byte sizes for both input GLBs, checks RFC 8785
candidate identity with the compiler's pinned rfc8785==0.1.4, refuses invalid
models before output and compares oriented triangle connectivity per mesh.
Missing expected models and absent reports fail. Metric UVs are checked, known
scale required for illustrative texture binding, texture byte/dimension budgets
verified, WebP decoded to core glTF PNG, packed metallic/roughness factors set
to 1, source hashes retained, KHR_texture_transform required. Diagnostic counts
include all campaign samples and explicitly are not causal or unique-object
counts. Added CI and negative fixtures. Prior local integration results remain
historical; rerun with actual artifact and local material library required.
## 2026-12-16 • Headless Blender render check of bound FORGE GLBs

At `af5620d`; the adapter was revised by the independent integration review above, so these bound outputs are historical and must be rerun with the corrected adapter.

- Used the installed Blender 4.5.17 LTS in background mode with a factory-empty scene, Cycles on CPU at 48 samples and 720x540. No live Blender session, add-on or user scene was touched.
- Rendered the Nannestad F-material-ready GLB before and after SURFACE binding from identical cameras: a facade close-up at 1.7 m eye height and an overview. Target building `osm:way:1006509048`, 16.43 x 17.76 x 7.66 m.
- Quantitative check of the central image crop (luminance stddev, bound vs unbound): close-up 12.91 vs 1.11, overview 29.87 vs 19.38. The bound brick texture is actually visible; the unbound neutral material is nearly flat.
- Images are at `/tmp/opencode/render` and stay outside Git. This is presentation evidence from Blender, not a LUMEN/browser match, not GPU timing or VRAM, and not a photorealism claim.
- Rerun after the independent review commit `39daf19` with the corrected adapter (head `448b6e1`; `rfc8785` 0.1.4 taken from the existing uv cache on `PYTHONPATH`, nothing installed): 6 bound models, 12 illustrative bindings, 6 unknown floors, 48 embedded maps, 0 errors. The bound Nannestad F render again shows the texture (central-crop stddev: close-up 12.89 vs 1.11 unbound; overview 30.29 vs 19.38).

## 2026-12-16 • Map mode and channel semantics across the 229 materials

- Added `surface_map_semantics.py` (`nwe.surface.map-semantics/1`): it opens every registry variant header and checks the actual storage mode and channel count against the role, plus the recorded color space, recorded pixel dimensions, and whether one material shares a payload between base color and normal.
- Result on the verified library: 2,515 variants, 0 errors, 0 reviews. Base color is RGB in all 458 variants; normal GL 458 RGB and normal DX 229 RGB; height 458 L, metallic 64 L, opacity 28 L; roughness 454 L + 4 RGB; AO 360 L + 2 RGB. No shared base/normal payload, no color-space mismatch and no pixel mismatch.
- 8/8 new tests pass. Limits: header mode only - this does not prove sRGB encoding, mipmap chains, channel *content* (for example whether roughness really sits in R), visual quality or GPU cost.

## 2026-12-16 • Decoded map-content checks

- Added `surface_map_content.py` (`nwe.surface.map-content/1`): bounded 256 px RGB decode of the largest variant per material and role, then role-specific statistics (normal vector length, blue channel, scalar RGB channel agreement, opacity variation). Review-only; no map is changed or rejected.
- Result: 1,143 variants analyzed, 0 errors, 19 reviews in 11 materials. 16 reviews are grass/moss normal maps with mostly non-unit encoded vectors (mean length 0.653, blue mean 209 - not a color image used as a normal). 3 roof opacity maps are constant 255 and carry no information. No normal map has a low blue mean, and no scalar map shows conflicting RGB channels.
- 7/7 new tests; all `test_surface*.py` pass. Limits: content heuristics need visual confirmation; a non-unit vector can come from authoring or JPEG compression, and a constant opacity map is useless rather than harmful.


## 2026-12-16 — Review follow-up

Frank P2: explicitly require RGB/RGBA normal vectors; CMYK is not a normal map. Apply same normal-mode gate at export. Select the first role-compatible material with known provider scale AND required variants within budget; if none exists leave neutral. Actual digest/decode failures still reject the model, not silently select another asset. Added positive/negative fixtures and map semantics CI. Prior library reports and Blender captures remain historical evidence, not rerun here. No renderer promotion.


Independent content review: opacity audit previously converted RGBA to RGB and could falsely flag a varying alpha-only map as constant. Now preserve separate alpha statistics and flag ambiguous red/alpha semantics; report actual decoded dimensions, validate source dimensions and refuse unsupported vector/scalar conversion. Added alpha/aspect fixtures and CI. Header/content heuristics do not establish provider channel truth or calibrated quality.
## 2026-12-16 • LUMEN-side blockers: tree source 403 and road pin

- Confirmed the tree-stage failure: `https://files.innerscene.com/.../conifer-light.glb` returns HTTP 403 (Cloudflare) for the project user agent. No cached copy of the source exists locally. The user agent is not spoofed and no access control is bypassed.
- Added an offline source path to `build_nannestad_tree_lod.py`: `--source-glb` and `--source-page` read a verified local pair, enforce the pinned SHA-256 and byte size, cap the page, and the provider path now fails with `TREE_ASSET_SOURCE_HTTP_<code>` plus the offline alternative. Existing source-gate, license, height-axis and bake regressions pass in an isolated `/tmp` venv with the pinned `numpy==2.5.3` and `trimesh==4.11.1` from `requirements-tree-runtime.txt`; no user environment was changed (`NANNESTAD_TREE_GLB_BAKE_PASS`).
- Checked the road pin instead of assuming it was stale: the pinned snapshot commit `ca5287b866c99e7e054377dd2908f69802538ab9` serves `road-network/34b9cd....json` hashing exactly to `34b9cd4594230df111f4563ee79e6d0a919c1c33be3502dbbcadf1afa5a6db8a`, and the building footprint file to `678c5960...23f7cd`, matching `snapshot.lock.json` and the smoke constants. No pin was changed, and `PROFILE_SMOKE_SHA: roads` could not be reproduced without staging the full snapshot and running the Chrome smoke.
- `tools/preview/stage_nannestad_tree_asset.py` still calls the provider path; a passthrough for the offline options is a LUMEN/preview-owned follow-up.
- Limits: the offline path is tested with synthetic pinned source data; the real pinned source is unavailable, so no real tree asset was baked. No browser/GPU run was made.

## 2026-12-16 • FORGE binding documentation reconciled with the reviewed adapter

- Rewrote `forge-material-binding.md` so the body matches the reviewed adapter at `39daf19` instead of contradicting its appendix: exact area/photo/variant identity and byte sizes, fail-closed on missing models or reports, oriented topology comparison, RFC 8785 candidate identity with the pinned `rfc8785==0.1.4`, known-scale requirement for illustrative binding, texture byte/dimension budgets, WebP to core glTF PNG, packed metallic/roughness factors set to 1, retained source hashes and required `KHR_texture_transform`.
- Recorded the corrected rerun counts (6 bound models, 12 illustrative materials, 6 unknown floors, 48 maps, 0 errors) and kept a short review history rather than a contradictory appendix. Added the headless Blender presentation evidence as explicitly non-LUMEN.
- Docs only; no code or runtime behavior changed.

## 2026-12-16 • Browser rendering check of the Nannestad explore viewer

- Ran the current stacked branch in the in-app browser through Vite 8.2.0 on 127.0.0.1:5173. A temporary `node_modules` symlink pointed at the main checkout's pinned three 0.187.0; it was removed afterwards. The snapshot was already staged and verified by `stage-world.mjs`.
- Backend: WebGL2. The console warns `No available adapters.` (no WebGPU adapter in this Chrome) and then logs `Nannestad WebGL2 ...` from `viewer.mjs:461`. No console errors.
- Rendered `?place=torg&graphics=high` and `?place=teievegen&graphics=high`: both show terrain, roads, buildings, vegetation and the full UI. The UI lists all places and controls. Waiting for document load is not enough because the app runs its own 15-step loader; wait for `Laster spillkoden` to disappear.
- Screenshots are in `/tmp/opencode-browser-*` and stay outside Git.
- Limits: WebGL2 only in this environment, no WebGPU comparison, no frame-time or GPU-memory capture, and the screenshots are 960 px at JPEG quality 60. No code was changed.

## 2026-12-16 • WebGPU/WebGL2 rendering investigation on the RTX 2080 Super

- Hardware: NVIDIA GeForce RTX 2080 Super, 8,192 MiB, driver 620.73.04; Chrome 159.0.8154.58; the in-app browser is Electron/Chrome 152.
- In-app browser: `navigator.gpu` is absent (no WebGPU), WebGL2 works. The viewer rendered `?place=torg` and `?place=teievegen` at `graphics=high` with backend WebGL2 and no console errors.
- Stock Chrome via CDP: WebGPU adapter and device were obtained from NVIDIA Turing (2080 Super) only with `--enable-unsafe-webgpu --enable-features=Vulkan`. Default Chrome exposes no WebGL in this setup; `--use-angle=gl` gives WebGL2 on the Intel UHD iGPU (Mesa), not the NVIDIA card.
- With `--use-angle=gl` the viewer loads in headed Chrome: `renderer=webgl2&graphics=high` logs `Nannestad WebGL2` and renders (mean RGB 119.6/118.1/128.7).
- WebGPU: `renderer=webgpu` logs `Nannestad WebGPU`, but `graphics=high` and `graphics=balanced` end in `THREE.WebGPURenderer: WebGPU Device Lost: vkAllocateMemory failed with VK_ERROR_OUT_OF_DEVICE_MEMORY` (Dawn/Vulkan). `graphics=low` initializes without an error, but CDP screenshots stay black (mean RGB 6.9/11.5/15.2 after 12 s) against WebGL2 low (117.0/122.5/130.9), so no visible WebGPU frame is proven.
- Profiles: low shadow 512, anisotropy 2, DPR 1; balanced 1024/4/1.5; high 2048/8/2; ultra 4096/16/2.5. Failing already at balanced points at texture/material residency rather than the shadow map alone - this is an inference, not a per-resource measurement.
- No repository code was changed. The Vite server was stopped and the temporary `node_modules` symlink removed; screenshots and CDP scripts are in `/tmp/opencode/render` and `/tmp/opencode`.
- Limits: WebGPU output could not be visually verified; no per-resource VRAM measurement; the WebGL path ran on the Intel iGPU and WebGPU on the NVIDIA card; the WebGPU flags are non-default.

## 2026-12-16 • WebGPU presentation isolation on the RTX 2080 Super

- Follow-up to `347a823`. The named NWE fixes (`9abd929`, `25f736f`, `cd0222c`, `71ca742`, `a8c70eb`, `e57f574`) were used as regression references only; the current three/WebGPURenderer code was exercised directly instead of cherry-picking old preview1 code.
- Setup: Chrome 159 headed with a separate profile on localhost; RTX 2080 Super, 8,192 MiB, driver 620.73.04; WebGPU needs `--enable-unsafe-webgpu --enable-features=Vulkan`. Adapter reported nvidia/turing.
- Minimal WebGPU triangle page (own localhost server, 640x480):
  - Offscreen render + `copyTextureToBuffer` + `mapAsync`: PASS. Readback mean RGB [49,55,53], `device_lost: null` after 1.5 s. The NVIDIA WebGPU device renders correctly offscreen.
  - Canvas presentation: FAIL. Device lost at `ImportMemory` (`external_memory/MemoryServiceImplementationOpaqueFD.cpp:132`): "Requested allocation size (1228800) is smaller than the image requires (1310720)". 640x480 RGBA8 is 1,228,800 B; the driver requires 1,310,720 B (= 640x512x4). At canvas height 512 the sizes match, but `vkAllocateMemory` then fails with `VK_ERROR_OUT_OF_DEVICE_MEMORY`.
  - The same import error occurs with `--use-angle=vulkan`, with PRIME offload environment variables and with `--ozone-platform=x11`. The display/compositor GPU likely remains the Intel iGPU while Dawn uses the NVIDIA Vulkan device; that cross-device opaque-FD mismatch is the working explanation, not a confirmed driver root cause.
  - Blitting the NVIDIA readback into a 2D canvas produces a visible triangle in the screenshot (mean RGB 17.0/21.1/25.5). The pixels are NVIDIA-rendered; native WebGPU canvas presentation is still broken.
- NWE scene:
  - WebGPU `graphics=high`: backend `Nannestad WebGPU`, device lost with `vkAllocateMemory ... VK_ERROR_OUT_OF_DEVICE_MEMORY`; `nvidia-smi` VRAM baseline 6 MiB, maximum 23 MiB. This is not VRAM exhaustion on an 8 GB card.
  - WebGPU `graphics=low`: backend `Nannestad WebGPU`, no logged error, VRAM maximum 6 MiB (nothing allocated), screenshot black. Canvas 1256x632, client 1256x632, DPR 1.
  - WebGL2 `graphics=high` control: renders correctly on the Intel UHD iGPU (ANGLE GL), mean RGB 119.6/118.1/128.7.
- Conclusion: the NWE WebGPU failure is in the canvas/swapchain presentation path, not in material, texture, shadow-map, terrain or vegetation residency. Per-category VRAM isolation would measure the wrong subsystem until presentation works; a smaller initial upload or streaming budget is not supported by this evidence as the fix. A real fix belongs to LUMEN plus Chrome/Dawn (or running where the display GPU is the NVIDIA device).
- Artifacts and CDP scripts are in `/tmp/opencode`; no repository code changed. This entry was committed locally but not pushed, per instruction.
- Limits: no native visible WebGPU canvas frame; the visible triangle is a 2D blit of a readback. VRAM is sampled at 250 ms and can miss short peaks. The WebGL control ran on the Intel iGPU. The WebGPU flags are non-default.

## 2026-12-18 • WebGPU presentation works on the 2080 Super with the Vulkan ICD restricted to NVIDIA; low-tier black frame isolated to samples=0

- Continuation of the 2026-12-16 isolation below (`347a823`, local-only `7bb2dfa`). Separate headed Chrome 159 profile on localhost; RTX 2080 Super 8,192 MiB, driver 620.73.04; flags `--enable-unsafe-webgpu --enable-features=Vulkan`. No repository code changed; two handoff facts for LUMEN, no viewer defaults altered.
- Minimal triangle page without ICD restriction: 8/8 canvas presentations failed — `ImportMemory` size mismatch at height 480 (`rgba8unorm` and `bgra8unorm`), `vkAllocateMemory`/`VK_ERROR_OUT_OF_DEVICE_MEMORY` at heights 512/1024 across formats and alpha modes. Identical failures with `--use-angle=vulkan`, explicit Wayland/X11 ozone, headless Chrome and PRIME offload env. `--in-process-gpu` and `--single-process` runs exceeded a 300 s harness timeout without completing; inconclusive and not pursued.
- Single-variable fix: `VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json`, restricting Vulkan enumeration to the NVIDIA device. The same minimal runs then present natively: 640x480 `rgba8unorm`, 640x512 `bgra8unorm`, 1256x632 `rgba8unorm` — readback mean RGB and screenshot canvas-region mean agree ([49,55,53] class), `device_lost: null`, VRAM max 69-75 MiB over a 6 MiB baseline. A 120-frame rAF-loop screenshot shows the presented triangle, but the page completion log was not captured inside the settle window in those two runs, so sustained-loop evidence rests on the screenshot. Mechanism is a hypothesis (Dawn device and presentation import align when only one Vulkan device is visible); the flip itself is measured, with PRIME env making no difference (74 vs 75 MiB).
- NWE scene, `?place=torg`, same harness: with the ICD restriction, `graphics=high` WebGPU presents visibly (VRAM max 1722 MiB) and `graphics=balanced` presents visibly (1359 MiB). High vs the WebGL2-high control (Intel UHD via ANGLE GL, same camera): mean abs diff [1.88, 2.23, 1.86], 5.29% of pixels differ by more than 8.
- `graphics=low` with the ICD restriction and `aa=auto`: resources upload (VRAM max about 1100 MiB) but the canvas presents black, still black after a 20 s settle, with no logged error. One of three low runs differed: device lost during load at step 9/15 ("A valid external Instance reference no longer exists"), after which the app showed its graphics-loss dialog; treat that run as a flake, the other two agreed.
- Single-variable isolation on low, no code change: `&aa=4` (URL knob; `settings.mjs` maps it to WebGPURenderer `samples`, `viewer.mjs:130-131`) presents visibly, VRAM max 1127 MiB, screenshot mean [116.8, 122.0, 131.4] against WebGL2-low control [117.0, 122.5, 131.0]. Low tier otherwise differs by `samples:0`/`antialias:false` (`quality.mjs` [0,2,4,4]), `powerPreference:'low-power'`, compact textures and smaller shadow/vegetation budgets. The `aa=4` run kept `low-power` and compact textures, so samples/antialias handling at 0 is implicated; balanced is also compact and passes. The fix itself belongs to LUMEN's renderer adapter; SURFACE did not change it.
- Observed VRAM (nvidia-smi, 250 ms sampling, baseline 6 MiB, sampled maxima can miss short peaks): scene residency low about 1.10-1.13 GiB, balanced 1.36 GiB, high 1.72 GiB. These are observed scene numbers, not the contract's all-materials residency bound.
- Limits: evidence class is real desktop Chrome/CDP; WebGL2 controls ran on the Intel iGPU (`--use-angle=gl`), WebGPU on the NVIDIA card; camera framing can drift between runs (the high pair matched closely; low `aa=4` framed a different facade angle); no per-texture VRAM breakdown; the KTX2 encoder for SURFACE-03 is still unavailable, but the capture/VRAM harness now exists.
- Artifacts in `/tmp/opencode` (runners `run-variants*.py`, `run-scene*.py`; screenshots `render/`), outside Git. Handoff to LUMEN via draft #93: (1) on PRIME laptops, Chrome's Vulkan layer must see only the NVIDIA device (or await a Dawn fix) for WebGPU presentation; (2) lowest tier `samples:0` presents black in the WebGPU path. PR #92 untouched.

## 2026-12-18 • SURFACE-06 acquisition preflight for the five missing families (no fetch)

- Evidence review re-run: `surface_resolver.py` on contract v2 reproduces 22 documented / 3 probable / 0 fallback / 7 missing. Missing requests: `road.gravel`, `shoulder.gravel`, `nature.gravel`, `marking.paint`, `building.glass`, `building.roof_felt`, `nature.water`. No registry entry mentions glass/water/gravel/felt/bitumen/marking; `rock*`/`pavingstones*`/`painted*` remain correctly refused lookalikes.
- Provider searches (metadata only, downloaded to `/tmp`, nothing admitted): Poly Haven's 877-texture catalogue yields `bitumen` (roofing) and 38 gravel hits, but 0 glass and 0 water textures. ambientCG search yields no transparent-glass set (28 hits are `Facade*`/Sign/HDRI), no water-surface material (52 hits are `Leaking*`/HDRI), no roofing felt (`Fabric034` only), and `RoadLines001`–`011` decals for markings (71 gravel hits as alternates).
- Preflight written to `docs/surface/acquisition-preflight-06.md`. Proposed pending approval: Poly Haven `bitumen` 2K JPG six-role set 11,099,221 B, Poly Haven `gravel` 2K JPG six-role set 22,118,105 B (sizes from provider API `size` fields, 2026-12-18), ambientCG `RoadLines001` 2K-JPG zip 4,519,530 B (HEAD Content-Length). Total expected source 37,736,856 B; peak-temp planning bound ~75 MB against 169 GB free. Both providers state CC0 on primary licence pages.
- Glass and water are explicitly **not** proposed: no verified CC0 texture candidate exists on either provider, so both resolver gaps stay `missing` by design rather than being filled with `Facade*` or `Leaking*` lookalikes.
- Caveats recorded in the preflight: visual suitability unverified (PH `gravel` tags mention leaves/debris; RoadLines normal/height are provider-approximated from color); sizes must be re-quoted at fetch; ambientCG publishes no per-file hashes (SHA-256 computed at admission).
- No asset bytes were downloaded into the library, cache admission or Git. Fetch awaits explicit approval; expected resolver result after admission: missing 7 → 2.

## 2026-12-18 • SURFACE-03 per-category VRAM isolation on the matched harness (local test only)

- Same harness as the WebGPU entries (separate headed Chrome profile, `VK_ICD_FILENAMES` NVIDIA restriction, `?place=torg&renderer=webgpu&graphics=high`, `nvidia-smi` 250 ms sampling, baseline 6 MiB). One category at a time via existing viewer URL knobs; no code changed, no defaults altered. Knob fields per `settings.mjs`/`buildExploreProfile`: `shadows` overrides only shadow map size, `vegetation` only the vegetation tier fields, `textures` only the compact flag, `res` only render scale.
- Results (sampled VRAM maximum; baseline repeats 1722 / 1686 / 1686 MiB across sessions, so run variance is 0-36 MiB in this batch):
  - high baseline: **1686 MiB**, visible.
  - `shadows=0`: **1485 MiB** (−201 vs batch baseline), visible. Shadow maps at high (2048² PCF) are the only isolated category well above run variance.
  - `vegetation=low`: **1626 MiB** (−60), visible.
  - `textures=compact`: **1657 MiB** visible on repeat (−29; first attempt 1646 MiB with black presentation, see flake note). Compact textures save little at this scene size.
  - `res=0.75`: **1656 MiB** visible on repeat (−30; first attempt 1661 MiB black). Backing canvas 942x474; render-target share at 1256x632 is tens of MiB.
- Flake note: in batch order, the compact and res=0.75 first attempts presented black with no logged error (same signature as the low-tier samples=0 runs) and both passed visibly on immediate repeat, as did a closing baseline repeat (1686 MiB). So transient black presentation still occurs occasionally at high even with the ICD restriction (2 of 8 high runs in this batch sequence); the low-tier `samples=0` black remains the deterministic, single-variable-isolated case from the previous entry. VRAM maxima from the black attempts (1646/1661) agree with their visible repeats, consistent with uploads completing and presentation alone failing.
- Terrain residency could not be isolated by URL knob (terrain output size is tier-bound in `buildExploreProfile`); tier totals from the previous entry (low ~1.10 GiB, balanced 1.36 GiB, high 1.69-1.72 GiB sampled) bound the combined tier effect instead. Frame intervals were not measured in this batch.
- Conclusion for STRØM/LUMEN: at this scene/camera, residency is dominated by uploaded scene content (~1.65 GiB class), shadow maps second (~0.2 GiB); vegetation tier and compact textures are small levers, and render scale is smaller still. KTX2 encoding remains the missing lever for texture bytes, and still has no encoder in this environment.
- Artifacts in `/tmp/opencode` (`run-categories.py`, `run-categories2.py`, screenshots `render/cat-*`), outside Git. Servers stopped, temporary `node_modules` symlink removed.

## 2026-12-18 • Shortcut recipe cold-start verification; launcher fixed (aa=off → aa=4, VK_ICD_FILENAMES added)

- Recipe as instructed: normal Chrome, visible window, separate fresh profile per start, localhost; `VK_DRIVER_FILES` and `VK_ICD_FILENAMES` both set to `/usr/share/vulkan/icd.d/nvidia_icd.json` for that Chrome process only; URL `?renderer=webgpu&graphics=low&aa=4&effects=0` (default landing view, no place param). WebGPU line, adapter and screenshot required — readback/WebGL fallback not counted.
- RTX use verified directly: in-page `requestAdapter({powerPreference:'high-performance'})` reports `{"vendor":"nvidia","architecture":"turing"}` and sampled NVIDIA VRAM rises from 6 MiB baseline to ~1.1 GiB during the runs.
- Cold starts at low (fresh profile each, worktree vite on 5173): **3 of 5 presented visibly** (screenshot mean [142.1, 148.4, 153.4] in all passes, screenshots viewed; backend `Nannestad WebGPU`, no errors, VRAM 1075/1112/1114 MiB). **2 of 5 presented black** with full upload (1068/1111 MiB) and no logged error; the 20 s-settle black run stayed black, so it is stuck presentation, not a slow first frame. Including the earlier aa=4 pass: 4 of 6 low `aa=4` starts visible. Honest verdict: recipe works and uses the RTX, holds in a majority of cold starts, but does **not** hold on every cold start — transient black presentation remains open (same signature as before; uploads complete, presentation alone fails intermittently).
- High tested separately afterwards with the same recipe shape (`graphics=high&aa=4&effects=0`): **2 of 2 visible**, VRAM 1480/1481 MiB (effects off; cf. 1686 with effects at auto in the category batch).
- Shortcut located and fixed (outside the repo; not committed): `~/.local/share/applications/nwe-local-webgpu.desktop` execs `/home/marius/.nwe-lan-ssd.gi0oxk/launch-nwe-webgpu`. Changes: added `export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json` (`VK_DRIVER_FILES` was already set), and URL `aa=off` → `aa=4`. Note `aa=off` is not a valid `GRAPHICS_OPTIONS` value (`auto|0|2|4`), so it fell back to `auto` → tier `samples:0` at low, the deterministic black case isolated earlier. All other launcher flags/env untouched. `sh -n` passes.
- Launcher flag-set smoke: the launcher's exact Chrome flag set (`--use-angle=vulkan`, Wayland ozone, VulkanFromANGLE features, `--disable-zero-copy`, Dawn `allow_unsafe_apis`, PRIME env, both VK vars) in a headed visible window presented the scene visibly (backend WebGPU, adapter nvidia/turing, VRAM max 1136 MiB, screenshot viewed). Limits: port 7848 was already occupied by a pre-existing python3 static server (pid observed, left untouched; our vite fell back to 7849 and was stopped), so that run hit the pre-existing server build, not the worktree vite — the 5173 cold-start runs above are the worktree-code evidence. The `--app` window itself could not be CDP-screenshotted: under the launcher config the DevTools HTTP endpoint never listened within 45 s (Chrome processes alive; no desktop-screenshot tool installed), so app-mode presentation specifically remains unverified while the flag set is.
- No repository code changed and no viewer defaults altered. Implication for LUMEN unchanged: `samples:0` deterministic black at low + intermittent black presentation even at `aa=4`/high remain renderer-adapter/Dawn-side issues; the environment recipe (both VK vars restricted to the NVIDIA ICD, `aa=4` at low) is the current best-known launch config and is now what the desktop shortcut uses.

## 2026-12-18 • SURFACE-03 frame-interval attempt: rAF starved in the CDP-headed harness (not measurable here)

- Added a `--framescan` mode to the local CDP harness (in-page rAF delta collector, 10 s window, after load+settle; `Page.bringToFront` before scanning in the second batch). Runs used the verified recipe (both VK vars = NVIDIA ICD, separate headed profile, worktree vite): low `aa=4` ×5 (plus earlier batches) and high ×2.
- Result: **rAF callback count 0 in every scan run (7 runs)**, including runs whose screenshots visibly show the scene. Later runs report `visibilityState: "visible"`, `hasFocus: true`, `hidden: false`, yet still zero callbacks. The app renders via `renderer.setAnimationLoop` (`viewer.mjs:453`), i.e. rAF-driven, so no steady-state frame cadence exists to measure once callbacks stop.
- Interpretation (hypothesis, labelled as such): under CDP-driven headed Chrome on this shared Wayland desktop, compositor BeginFrame ticks only briefly around startup/load and then starves (surface occlusion without a user-gesture activation; `bringToFront` did not restore ticking). Frames submitted before starvation remain as the last presented surface in CDP screenshots; runs where starvation wins before the first app frame present black. This may explain part of the intermittent-black flake rate in this harness and the minimal-page loop logs never completing. It does not replace the earlier single-variable findings (`samples:0` deterministic black at low vs `aa=4`; ICD restriction flipping minimal presentation 8/8 → pass), which were measured under the same harness conditions.
- Consequence: frame intervals are **not measurable** with this harness; they need a genuinely focused user session (e.g. the desktop shortcut with the window in front of the user) or a non-rAF timing source. SURFACE-03 therefore remains blocked on (a) a KTX2 encoder and (b) a frame-timing environment, with VRAM/category evidence complete for now. No claim of measured frame times is made.
- Artifacts in `/tmp/opencode` (`run-framescan.py`, `run-framescan2.py`, screenshots `render/frame*`), outside Git. Servers stopped, symlink removed, pre-existing 7848 server untouched.

## 2026-12-18 • SURFACE-06 admission executed: bitumen, gravel, RoadLines001 (missing 7 → 2)

- Fetch proceeded by continuation instruction after the preflight. Downloads went only to the local cache (`~/.cache/nwe92`), staged under `.staging06/`, verified, then admitted; no binaries in Git. Poly Haven: 12/12 files match provider API MD5 and byte sizes. ambientCG `RoadLines001_2K-JPG.zip`: 4,519,530 B (matches preflight HEAD), sha256 `1caf42e6…c5769964`; zip contains Color/Displacement/NormalDX/NormalGL/Roughness JPGs plus preview/blend/usdc extras (extras not admitted).
- Decode/visual checks: bitumen and gravel base maps are 2048x2048 RGB; wrap-edge vs interior gradient means 2.12/2.13 (ratio 0.99) and 5.71/5.59 (1.02) — no seam flag. Viewed images: bitumen is dark roofing felt with horizontal strip bands (consistent with takpapp); gravel is brown mixed pebble/grus with sparse scattered leaves (preflight caveat confirmed, minor at scale); RoadLines001 color is a 2048x384 asphalt strip with three worn white painted dashes — a marking strip including its asphalt background (runtime decal masking/blending is a LUMEN integration concern, recorded here not hidden). RoadLines maps are 2048x384.
- Admission layout mirrors existing registry conventions: PH originals under `roof/bitumen/2k/` and `paving/gravel/2k/` (categories roof/paving), also listed as their own variants (no web derivatives in this admission); ambientCG zip at `ambientcg/RoadLines001-2K/source.zip` (category road) with extracted maps renamed under `bundles/RoadLines001-2K/`. Registry backup at `registry.json.bak-20261218`. `surface_inventory.py` re-verified everything: **232 verified, 0 failed, 11 pre-blocked**. Contract v3 validates PASS (0 errors): 232 materials, 476,797,096 B transfer, 33,416,368,930 B estimated residency bound, 55 declared extents (new three unknown, stated as such).
- Resolver: with old rules the new contract already resolved `road.gravel`/`shoulder.gravel` (documented 24, missing 5). The three remaining gap rules were then converted to strict family rules (`nature.gravel` → paving+gravel hints with `paving` added to nature domain candidates; `building.roof_felt` → roof+bitumen; `road.marking` → road+roadlines) and fixture tests added. Final coverage: **27 documented / 3 probable / 0 fallback / 2 missing** — only `building.glass` and `nature.water` remain, by design. All 91 `test_surface*` tests pass (resolver suite now 17 tests) and the FORGE adapter suite passes (11 tests, with `rfc8785` from the uv cache on PYTHONPATH — a pre-existing environment dependency, unrelated to this change).
- Docs updated: preflight status, contract-v2.md 2026-12-18 update, queue. Commit contains text only (resolver, tests, docs); registry and binaries remain in local cache. PR #92 untouched.

## 2026-12-18 · Verify the optional viewer overlay

The local 2K overlay for bitumen, gravel and RoadLines001 had 17 stale SHA-256
entries. Each file matched the independent processed variant in the #92 registry.
Run tools/visual-data/surface_viewer_catalog.py with --registry and --manifest
to check the three local slots. Add --write to regenerate those entries only
after all 17 files pass. This does not acquire textures or add them to Git.
The viewer validates additional slots and map descriptors while retaining the
four required surfaces. Both the 16-file base and 33-file local catalog passed
test_ground_material_assets.mjs. The viewer workspace build passed.
