# 05 — Active agent worklog

This is the **current handoff log** from the ground-level plan reset onward. The previous long-form worklog is preserved in Git history and archived in Google Drive; do not copy historical status back into this file.

The goal is to let the next agent understand what changed in under a minute.

## Required entry format

Every completed work session appends exactly one entry using this structure:

```markdown
## YYYY-MM-DD HH:MM TZ — AGENT — TASK-ID

**What**
- What was actually implemented, changed or investigated.

**Why**
- Why this was the highest-value work for the active milestone.

**Result / evidence**
- Concrete result: build/test/browser output, artifact, metric or decision boundary.
- State FACT vs ASSUMPTION vs EXPERIMENT when relevant.

**Changed**
- Files, PR/branch, schemas, artifacts or Drive docs changed.

**Next**
- Exactly one highest-value follow-up task, with task ID when available.
```

## Logging rules

- Always record **date, local time/timezone, agent and task ID** in the heading.
- `What` says what changed, not what the agent intended to do.
- `Why` ties the work to the active queue in `docs/06-task-queue.md`.
- `Result / evidence` is concise. Link proof files rather than pasting full logs.
- `Next` is one concrete action, not a new backlog.
- Do not append repeated test attempts that produced no new information; summarize the final relevant evidence once.
- Do not mark a visual fallback as authoritative world truth.
- Historical Android/manual-device next steps are not automatically current; follow `docs/07-testing-policy.md`.

---

## 2026-08-19 18:28 CEST — SENTINEL — PLAN-RESET-GROUND-01

**What**
- Replaced the prior `3×3 residency → LOD → visual quality` execution order with a ground-level playable Nannestad milestone.
- Made Three.js/WebGPU-first the working graphics direction while preserving renderer-neutral world/compiler/runtime boundaries and a future Unreal adapter path.
- Rebuilt the active task queue around terrain, road meshes, building meshes, materials/shaders, a licensed humanoid asset, locomotion and one integrated browser acceptance gate.
- Added explicit anti-loop rules so multi-tile/source research and repeated test harnesses do not displace the playable slice.

**Why**
- The accepted single-tile Nannestad terrain/road/building foundation is already sufficient to build the first user-visible world. The project now needs proof that it works as a human-scale 3D place, not another round of broad infrastructure before gameplay exists.

**Result / evidence**
- FACT: canonical `main` already proves real single-tile terrain, roads/buildings, provenance verification, browser worker path and basic runtime resource lifecycle.
- PRODUCT DIRECTION: near-ground walking/driving and high graphics quality are the current renderer design center.
- ARCHITECTURE GUARDRAIL: Three.js is presentation; compiler/world/simulation contracts remain engine-neutral for later Unreal use.

**Changed**
- Draft PR #68 branch `agent/sentinel-revised-engine-chain`.
- `docs/03-roadmap.md`.
- `docs/05-worklog.md`.
- `docs/06-task-queue.md`.
- `docs/08-revised-engine-chain.md`.
- Drive active plan/log and archive migration are part of the same planning reset.

**Next**
- `P0-GROUND-01`: LUMEN implements the Three.js ground-level renderer adapter in `apps/world-viewer` without changing compiler/provenance semantics.

## 2026-08-19 19:34 CEST — LUMEN — P0-GROUND-01

**What**
- Added a thin Three.js ground renderer adapter over the accepted Preview 1 typed-array scene buffers instead of rebuilding loader/compiler/runtime logic.
- Pinned `three@0.185.0`; routed `createPreview1Renderer` through `three/webgpu` / `THREE.WebGPURenderer` with explicit WebGL2 fallback/baseline.
- Converted accepted terrain, road and building buffers to Three `BufferGeometry` after existing runtime verification and preserved terrain resource activate/deactivate lifecycle hooks.
- Added human-scale perspective startup at sampled terrain + 1.7 m eye height, basic lit materials/fog/light and made the root viewer target the accepted single-tile ground scene. Preview 3 remains separate.
- Added structural regressions and aligned the stale viewer CI root-entry assertion with the new ground-level root.

**Why**
- This was the shortest path from the already proven real-data/runtime foundation to a renderer suitable for walking-distance graphics while keeping world/compiler/provenance reusable by a future Unreal adapter.

**Result / evidence**
- FACT: `baseline`, `world-viewer-vite` and `viewer-benchmark` pass on the Three.js implementation head.
- FACT: hosted Chrome/WebGL2 rendered the accepted Nannestad tile with 16,641 terrain vertices / 32,768 triangles, 246 compiled road paths and 135 building footprints, 4 draw calls, 7 runtime requests and 0 raw-source runtime calls.
- FACT: production Vite build, browser provenance/decode profile, terrain resource lifecycle smoke and DedicatedWorker gate pass.
- LIMITATION: hosted WebGPU probe is unavailable (`A valid external Instance reference no longer exists.`), so no WebGPU performance comparison is claimed. This does not invalidate the proven Three renderer boundary or WebGL2 fallback.
- A cold source/compiler revalidation was automatically started because the viewer path changed, then cancelled when newer branch commits superseded it before the browser step. It is not counted as evidence and is deliberately not restarted solely to re-prove already accepted source/compiler facts for this renderer-only task.

**Changed**
- Branch `agent/lumen-ground-01`, draft PR #69.
- `apps/world-viewer/src/threeGroundRenderer.mjs`.
- `apps/world-viewer/src/preview1Renderer.mjs`.
- `apps/world-viewer/package.json`.
- `apps/world-viewer/index.html`.
- `apps/world-viewer/test_three_ground_renderer.mjs`.
- `apps/world-viewer/test_root_entrypoint.mjs`.
- `.github/workflows/world-viewer-vite.yml`.
- `docs/05-worklog.md` and `docs/06-task-queue.md`.

**Next**
- `P0-GROUND-02`: upgrade the proven Three terrain mesh from a basic lit material to walking-distance terrain materials/detail coordinates without changing accepted DTM geometry.

## 2026-08-19 21:30 CEST — ATLAS — P0-GROUND-06A

**What**
- Added the minimal renderer-neutral `nwe.character-world-transform/0.1-candidate` contract on top of the existing `WorldPosition` / `RenderOrigin` foundation.
- Defined stable character entity identity, authoritative Float64 world position, a renderer-neutral heading convention, heading-relative planar movement, explicit world-height updates for grounding consumers and render-local derivation scoped to render-origin series/epoch.
- Kept GLB/assets, animation, keyboard/touch input, Three.js object binding, terrain sampling/raycast implementation, third-person camera and physics-engine selection out of ATLAS ownership.
- Added six focused regressions and wired them into the existing repository baseline rather than creating another harness.

**Why**
- `P0-GROUND-05/06` needs a character transform that LUMEN can render without allowing `THREE.Object3D` or render-origin-local Float32 state to become world truth. This is the smallest ATLAS contribution that unblocks the playable character boundary without overlapping renderer work.

**Result / evidence**
- FACT: isolated local Node syntax/regression execution of the new contract logic passes.
- FACT: the exit-gate regression replays the same character commands with and without a render-origin shift and requires exactly equal authoritative transform values while allowing derived local coordinates to change.
- FACT: the contract rejects foreign world frames and non-finite movement/heading/height inputs.
- FACT: code-bearing GitHub head `f6b8ed3f480844e07e20cfd5a94d5cc64fba5e8d` passed GitHub `baseline` run `32292789347` and `atlas-rapier-physics` run `32292789343`.

**Changed**
- Branch `agent/atlas-ground-06a`, draft PR #72.
- `engine/world/character_transform_contract.mjs`.
- `engine/world/test_character_transform_contract.mjs`.
- `.github/workflows/baseline.yml`.
- `docs/05-worklog.md` and `docs/06-task-queue.md`.

**Next**
- `P0-GROUND-06`: LUMEN consumes the ATLAS transform boundary when character integration reaches movement/grounding; ATLAS should only adjust the contract if that integration exposes a concrete world-state mismatch.

## 2026-08-19 22:15 CEST — ATLAS — P0-GROUND-06A-OPT

**What**
- Optimized the character-transform hot path without expanding ATLAS ownership.
- Replaced validation-by-cloning with allocation-free validation for existing authoritative positions.
- Added no-op identity fast paths for zero movement, equivalent heading updates and unchanged grounding height.
- Reused the immutable authoritative `WorldPosition` for heading-only changes and kept physical movement/height changes as the only operations that create a new position.
- Canonicalized heading to `[0, 2π)` including a single positive zero representation, and fail-closed forged non-canonical character transforms.

**Why**
- Character movement will execute at simulation/frame cadence. Avoiding redundant immutable-object churn now makes the LUMEN integration cheaper while preserving the existing world/render-origin invariants and renderer-neutral boundary.

**Result / evidence**
- FACT: regression coverage increased from 6 to 7 cases, including strict object-identity checks for no-op updates and immutable-position reuse for heading-only updates.
- FACT: compared with the initial implementation, a changed heading update eliminates two redundant `WorldPosition` creations; a planar move/height update eliminates two redundant position creations; no-op updates return the existing transform.
- FACT: optimized code head `cce1b2367d33ef9a51a909cab0a61c95413c4d45` passed GitHub `baseline` run `32297774095` and `atlas-rapier-physics` run `32297774068`.
- No wall-clock speedup is claimed; this optimization is structurally proven allocation reduction plus unchanged correctness gates.

**Changed**
- Draft PR #72, branch `agent/atlas-ground-06a`.
- `engine/world/character_transform_contract.mjs`.
- `engine/world/test_character_transform_contract.mjs`.
- `docs/05-worklog.md` and `docs/06-task-queue.md`.

**Next**
- `P0-GROUND-06`: LUMEN consumes the optimized ATLAS transform boundary; ATLAS changes it again only if integration exposes a concrete world-state mismatch.

## 2026-08-19 22:24 CEST — LUMEN — AGENT-SKILLS-GPU-01

**What**
- Adapted all ten conceptual areas from `CloudAI-X/threejs-skills` into NWE-owned `nwe-gpu-*` skills instead of importing a Three.js-only bundle verbatim.
- Rewrote shader/material/post-processing guidance for WebGPU-first operation while preserving WebGL2 fallback and explicit WGSL-vs-GLSL truth.
- Made geometry, textures, animation, asset loading and interaction renderer-neutral first, with Three.js documented only as the current web adapter.
- Added source/license mapping and routed LUMEN/renderer instructions through the new skills without changing runtime code or the active P0 order.
- Rebased the skill-only branch onto current `main` after ATLAS PR #72 merged, preserving the newer character world-transform worklog/queue state.

**Why**
- The requested Three.js skill knowledge is useful, but a verbatim import would teach WebGL/Three implementation details as if they were NWE engine architecture and would undermine D-008 renderer replaceability.

**Result / evidence**
- FACT: the upstream bundle exposes ten source skill areas and declares MIT licensing; its draft WebGPU/TSL update targets Three r185 and corrects stale WebGPU/post-processing assumptions.
- FACT: native WebGPU and WebGL2 shader languages remain different; TSL is treated only as a Three-adapter bridge that can target both backends.
- ARCHITECTURE: no compiler/world/provenance/streaming/simulation contract or executable viewer path changed; Three/TSL/WebGPU objects remain presentation-only.
- FACT: GitHub Actions baseline run `32298564154` completed `Validate repo-local Agent Skills` successfully on skill-bearing head `be52402d4193a574574244c10513488f7c78d1d1`; the broader baseline was still running at handoff and is not claimed PASS here.

**Changed**
- Branch `agent/lumen-gpu-skills`, draft PR #76.
- Ten new `.agents/skills/nwe-gpu-*/SKILL.md` files plus `.agents/skills/UPSTREAM-THREEJS-SKILLS.md`.
- `.agents/skills/nwe-renderer-platform/SKILL.md`.
- `.agents/roles/lumen-renderer.md`.
- `AGENTS.md`.
- `docs/05-worklog.md` and `docs/06-task-queue.md`.

**Next**
- Continue the active playable slice; when `P0-GROUND-05` is the next integrated LUMEN task, use `nwe-gpu-assets` + `nwe-gpu-animation` for the licensed humanoid integration.

## 2026-08-19 23:09 CEST — LUMEN — P0-GROUND-06

**What**
- Integrated the merged ATLAS character-transform contract into the normal Preview 1 runtime instead of letting Three own character world position.
- Added accepted-DTM grounding, explicit `[east,north,up] -> [east,up,-north]` render adaptation, signed-zero canonicalization and origin-shift invariance coverage.
- Bound the CC0 KayKit Knight as a one-way render-pose sink with walk/idle animation state, keyboard + touch movement controls and a third-person follow-orbit camera.
- Added a CI-only 1.00 m movement probe that checks authoritative world delta, DTM grounding, walk -> idle, renderer-pose agreement and camera follow in exact Chrome.
- Recovered the completed GROUND-02/03/04/05 status into canonical task memory; detailed GROUND-02/03/04 entries also remain in the Drive active log from the prior LUMEN recovery session.

**Why**
- `P0-GROUND-06` was the last gameplay/runtime blocker before the first bounded graphics pass. The milestone needed a character that can actually move over verified Nannestad terrain while preserving the world/render ownership boundary.

**Result / evidence**
- FACT: exact head `4fd753767106e3d56957ff555d7069f0c4d7e5b4` passed all five standard hosted workflows: `baseline` run 32302005719, `world-viewer-vite` run 32302005703, `viewer-benchmark` run 32302005752, `preview1-realdata-publish` run 32302005712 and `preview3-realdata-publish` run 32302005733.
- FACT: exact Preview 1 Chrome acceptance requires a 1.00 m authoritative movement, accepted-DTM/NN2000 grounding, walk -> idle animation transition, derived/render pose agreement and third-person camera target following the character.
- FACT: PR #77 merged to `main` as `8971dff662f4743be8b48302c1b4f1b286ead858`.
- TRUTH BOUNDARY: authoritative position/heading remains ATLAS Float64 world state; Three receives derived Float32 pose only. The 0.02 m character ground lift, 6.5 m follow distance and +1.2 m follow target height are renderer-only presentation parameters.

**Changed**
- Merged PR #77 / branch `agent/lumen-ground-06`.
- Character world controller, runtime compositor, input/touch controls, movement acceptance probe, humanoid render-pose sink and third-person camera integration under `apps/world-viewer`.
- Exact Preview 1 browser smoke and viewer build regressions.
- `docs/05-worklog.md` and `docs/06-task-queue.md`; Drive active log is synchronized in the same LUMEN session.

**Next**
- `P0-GROUND-07`: implement the first bounded lighting/shadow/atmosphere/tone-mapping pass without changing world truth or destroying the proven navigation budget.

## 2026-08-20 00:06 CEST — FORGE — P1-VEGETATION-01-SOURCE-AUDIT

**What**
- Recovered the existing vegetation source audit and re-verified it against current 2026 NIBIO/Geonorge/data.norge primary metadata instead of starting a new source plan.
- Refined the open baseline from a vague `AR5 + SR16` concept to `SR16R + AR50 + existing NWE road/building exclusion geometry`.
- Documented FKB-AR5 and Nasjonalt grunnkart for arealanalyse as capability-gated licensed enrichments rather than required public dependencies.
- Defined a bounded Nannestad real-sample admission gate before any vegetation source becomes canonical compiler input.

**Why**
- `P1-VEGETATION-01` is the next visible-quality data layer after the active playable P0. Establishing a legally reproducible source stack now avoids building tree placement around data the public NWE pipeline cannot lawfully acquire or redistribute, while not displacing active `P0-GROUND-07/08` renderer/integration work.

**Result / evidence**
- FACT: NIBIO's 30-Jan-2026 SR16 product sheet documents full Norwegian forest coverage, 16×16 m SR16R cells, ±1-pixel positional accuracy, dominant species, mean/overheight, tree counts per hectare, canopy cover, LAI, remote-sensing year and uncertainty estimates; SR16R also has harvesting-update semantics that are not yet implemented equivalently for SR16V segments.
- FACT: current SR16 download/Atom distributions are exposed with NLOD 1.0/open-license metadata; exact distribution metadata still belongs in each future SourceSnapshot.
- FACT: AR50 is nationwide and useful for coarse land-cover exclusion/classification, but its 1:50k generalization merges areas below 15 dekar and cannot be treated as exact vegetation-edge truth.
- FACT: NIBIO explicitly restricts FKB-AR5 download to Geovekst/Norge digitalt rights; current Nasjonalt grunnkart for arealanalyse distributions are likewise tied to a Norge digitalt license/restricted access.
- NOT YET PROVEN: no real Nannestad SR16R/AR50 source bytes were acquired in this audit, so neither source is promoted to an admitted compiler dependency yet.

**Changed**
- Branch `agent/forge-vegetation-sources`.
- `docs/data-licenses/visual-sources.md`.
- `docs/05-worklog.md` and `docs/06-task-queue.md`.

**Next**
- `P1-VEGETATION-01-SAMPLE`: when P0 milestone acceptance is complete, acquire and inventory one real Nannestad SR16R + AR50 sample through official download paths and prove cache/offline reproducibility before defining the vegetation runtime artifact.

## 2026-08-20 01:27 CEST — FORGE — P1-VEGETATION-01-SAMPLE

**What**
- Implemented a bounded real-source cache/materialization path for Nannestad vegetation, a source-network-free deterministic normalizer and an evidence verifier.
- Replaced the unproven mandatory `SR16R` assumption with the source path that actually passed license/access + real-byte validation: NIBIO `SR16V` Atom/SOSI + NIBIO `AR50` WFS.
- Added a strict decoder-only UTF-8 -> ISO8859-10 compatibility copy for hosted GDAL/FYBA while preserving the original provider SOSI bytes/hash as source truth.
- Kept the expensive real-byte materialize/decode/replay gate as explicit `workflow_dispatch`; ordinary PR source probing was restored to the lighter contract checks.

**Why**
- The source audit had reached the point where metadata claims were insufficient. The highest-value FORGE work was to prove or falsify one legally reproducible Nannestad vegetation path before any tree-placement/runtime schema is designed, without displacing active `P0-GROUND-07/08` renderer work.

**Result / evidence**
- FACT: code-bearing head `5594fe073edf0c20b03911c56f5b454a7aba4dc9` passed `baseline` run `32312909195` and heavy `visual-source-probe` run `32312909181`.
- FACT: exact 1 km EPSG:25832 sample normalized `124` SR16V polygons and `15` AR50 polygon/multipolygon features; same cached bytes replayed byte-identically.
- FACT: independent AR50 raw responses had different hashes, but normalized semantic content matched after excluding only request-time `kopidato`, which was independently proven volatile.
- FACT: provider SR16V SOSI SHA-256 is `09dc03637097c485d1b80a863eb1bd36a65ebc9b29c2505b0e95cc15a5533adf`; normalized candidate SHA-256 is `c275ddedaf06d6b509c90bf41fb54404d36cbc3457681a092eddcec77d44929c`; semantic SHA-256 is `76536346c39a5a731352ca00d86231d901e025f9a1a4b4b2097700a694534ec1`.
- FACT: SR16V provider bytes declare SOSI 5.0 / UTF-8 / EPSG:25832 source selection and NN2000 in the source header. Hosted FYBA could not open the valid UTF-8 file directly; strict ISO8859-10 compatibility transcode round-trip passed without replacing characters and does not alter source binding.
- FACT: current split SR16R metadata has unresolved license/distribution inconsistencies; it remains a higher-fidelity research candidate rather than the mandatory public baseline.
- TRUTH BOUNDARY: this proves source polygons/attributes and deterministic normalization only. No individual-tree positions, density policy, asset choice, LOD or renderer artifact has been promoted.

**Changed**
- Draft PR #79 / branch `agent/forge-vegetation-sources`.
- `tools/visual-data/materialize_vegetation_source_cache.py`.
- `tools/visual-data/normalize_vegetation_source_sample.py`.
- `tools/visual-data/verify_vegetation_source_sample.py` and supporting source probes.
- `.github/workflows/vegetation-source-sample.yml` and lightweight `.github/workflows/visual-source-probe.yml`.
- `docs/data-licenses/visual-sources.md`, `docs/05-worklog.md` and `docs/06-task-queue.md`.
- CI evidence artifact `9387116220`; raw/bulk provider geodata remains outside Git and was not uploaded as an artifact.

**Next**
- `P1-VEGETATION-01-ARTIFACT`: after P0 milestone acceptance, define and prove one tiny renderer-neutral deterministic vegetation artifact candidate from the admitted SR16V + AR50 normalized boundary, with source/config provenance and no renderer-owned semantics.

## 2026-08-20 01:51 CEST — FORGE — P1-VEGETATION-01-ARTIFACT

**What**
- Inspected LUMEN PR #80 and kept its Three.js/Poly Haven instancing, asset choice and visible-instance budget in renderer ownership while replacing the missing FORGE side of the handoff.
- Added `nwe.vegetation-representative-artifact/0.1-candidate`: a renderer-neutral deterministic compiler artifact over normalized SR16V + AR50 with source-backed segment semantics and explicitly procedural representative positions/yaw.
- Preserved SR16V tree class, modeled mean height, >=16 cm DBH tree density, uncertainty, canopy cover, remote-sensing year and update date; applied coarse AR50 non-forest exclusion only.
- Added real-sample compile/evidence/verifier tooling and extended the manual heavy source gate through artifact compilation; ordinary PR source probing was restored to lightweight mode after the materially new gate passed.

**Why**
- PR #80 already proved useful renderer infrastructure but still hard-required `nwe.synthetic-vegetation-placement/0.1`. The highest-value FORGE work was therefore the missing source-backed renderer-neutral input contract, not another renderer implementation or another vegetation-source research cycle.

**Result / evidence**
- FACT: `baseline` run `32314719926` PASS and heavy real-source `visual-source-probe` run `32314719935` PASS on code-bearing head `de91525ac45c4ca19eb5ed4b5fb470e2be1dbedd`.
- FACT: the real 1 km Nannestad sample compiled `92` usable SR16V segments into `828` deterministic representative points over `516753.05 m²`; coarse AR50 non-forest suppression removed `112923.69 m²`.
- FACT: source-backed `srtrean_ge16` semantics represented `23493.8875` modeled trees with DBH >=16 cm; representative weights sum to the same modeled aggregate within floating-point tolerance.
- FACT: same normalized A1/A2 input produced byte-identical RFC8785 artifact bytes; independent AR50 acquisition B produced the same semantic artifact hash. Artifact SHA-256 `9b20fdc38c8d672ab5d5e7c089905de477973f383caf2cc571c0e63d7ff75636`; semantic SHA-256 `320a7e8aadc00fce2ef3912e48f64e279962c5084a89210bca853f506a2f4f1f`; compiler-config ID `f3a3206a559c00196c2a8fc9c397697aae20bef98a25e5e598766fc4de5bd90e`.
- EXPERIMENT: `16` representatives/hectare is only the current bounded representation target. It is not source tree density or a selected production LOD policy; changing it changes compiler-config/artifact identity.
- TRUTH BOUNDARY: representative easting/northing/yaw are deterministic generated detail, not observed individual trees. The artifact contains no Three/WebGPU types, asset IDs, render origin or terrain Z and does not yet apply exact accepted road/building exclusion.

**Changed**
- Draft PR #79 / branch `agent/forge-vegetation-sources`.
- `engine/compiler/src/nwe_compiler/vegetation.py` and `engine/compiler/tests/test_vegetation.py`.
- `tools/visual-data/compile_vegetation_representative_sample.py` and `tools/visual-data/verify_vegetation_representative_sample.py`.
- `.github/workflows/vegetation-source-sample.yml` and temporary-then-restored `.github/workflows/visual-source-probe.yml`.
- `docs/05-worklog.md` and `docs/06-task-queue.md`.
- CI evidence artifact `9387699149`; raw/bulk provider geodata remains outside Git.

**Next**
- `P1-VEGETATION-01-RENDERER-HANDOFF`: LUMEN adapts PR #80 to consume the candidate FORGE artifact while keeping render-local conversion, accepted-DTM grounding, local road/building/spawn/slope filtering, asset mapping, visible-instance budgets and LOD as presentation/runtime concerns.

## 2026-09-03 23:26 UTC — LUMEN — UE5-FOUNDATION

**What**
- Replaced the stale web-runtime product direction with a real Unreal Engine 5.8 Windows game project for a third-person Nannestad vertical slice.
- Added a deterministic fail-closed adapter from the pinned, fully verified NWE snapshot to a 1009² Landscape `.r16`, chunked terrain, connected NVDB road strips and source/fallback-separated OSM building meshes.
- Added explicit EPSG:25832/NN2000 → UE coordinates, runtime collision/lighting bootstrap, Quinn-based human character, Open World level authoring automation and setup/CI coverage.

**Why**
- The explicit product requirement is Unreal Engine 5, real Nannestad geometry/topography and realistic human-scale presentation. Reusing the verified engine-neutral world truth avoids repeating the old prototype's renderer-bound architecture while preserving its valid data work.

**Result / evidence**
- FACT: snapshot commit `42f94b63a9172b345d4500473a0aa1aff785fa43` reconstructs terrain, roads and building provenance as `READY_FOR_RUNTIME`; normal gameplay requires zero raw Kartverket/NVDB/OSM calls.
- FACT: the real tile build emits 21 deterministic mesh packets (16 terrain, one connected road layer, four building source/fallback surface classes), 14,870,975 mesh bytes and a 2,036,162-byte Landscape heightmap.
- FACT: all 246 road paths become 2,372 connected surface segments with capped miter joins; all 135 building footprints are represented, with 15 source-backed and 120 fallback heights kept separately classified.
- FACT: independent package builds compare byte-identically. Package SHA-256 is `cda37d0c9a14daba65aa74645f989fc998c49ed84529bee6d6f0f535e3de9b37`; Landscape SHA-256 is `989b1d41d65e4f581c0ca5d5879e4b6553537e17f8d92c040a2d87d3b1db158c`; maximum declared height quantization error is 0.000218517 m.
- FACT: 22 repo skills validate, 177 combined compiler/Unreal tests pass, the 11-case runtime verifier passes, cross-language RFC 8785/JCS passes and `git diff --check` passes.
- NOT YET PROVEN: no Unreal installation exists in the current environment, so C++ Editor compilation, Python editor API execution, native Landscape import, Play-in-Editor, visual realism, performance and packaged Windows behavior remain open. Lumen/VSM settings and source checks are not substitutes for that evidence.

**Changed**
- `apps/unreal-runtime/**`: UE project/config/source, deterministic data tools, level/setup automation, tests and operator documentation.
- `.github/workflows/baseline.yml`, `.gitignore` and `.gitattributes`.
- `README.md`, `AGENTS.md`, LUMEN role, D-009, roadmap, active queue and `docs/09-unreal-game-plan.md`; the former web plan is marked historical.

**Next**
- `UE5-RUN-01`: run the clean setup on Windows with UE 5.8 + Third Person content, fix any compile/editor API failures, then retain PIE movement/collision/log/render/performance evidence before native Landscape authoring.

## 2026-09-04 22:02 UTC — LUMEN — UE5-VISUAL-01-WEBGPU-QUALITY

**What**
- Added four local, pinned Poly Haven CC0 PBR surface sets for terrain, asphalt,
  weathered timber walls and grey roof tiles, including separate OpenGL and
  DirectX normal maps plus diffuse/roughness maps.
- Replaced generated web detail textures with a hash-audited local material
  library, meter-scaled building UVs and profile-gated normal maps/anisotropy.
- Added low/balanced/high/ultra renderer profiles; high/ultra use Three TSL GTAO
  and restrained bloom, larger bounded shadow maps, longer view/fog ranges and
  higher terrain/DPR budgets.
- Added Unreal Editor import/material automation over the same catalog, a
  75,000 lux daylight baseline and Epic/Cinematic PC graphics configuration.

**Why**
- The existing world geometry was honest but visually baseline-grade. This is
  the smallest shared Web/UE quality slice that materially improves surfaces
  and light without inventing new geography or reviving rejected proxy trees.

**Result / evidence**
- FACT: all 16 retained JPG files match catalog byte size, official API MD5 and
  locally recorded SHA-256; direct inspection confirms the four expected
  photographic surface classes.
- FACT: the full world-viewer test chain and Vite production build pass with 73
  transformed modules; new profile, material, UV, visual-style and post-process
  regressions pass.
- FACT: Unreal Python syntax compilation and all five source/config contract
  tests pass, including catalog hash enforcement, DirectX normal mapping,
  generated material paths, renderer settings and daylight intensity.
- ENVIRONMENT LIMIT: this runner has neither Chrome/Chromium/agent-browser nor
  Unreal Engine 5.8, so live WebGPU/WebGL frames, Editor API execution, C++
  compile, PIE and UE visual/performance acceptance are not claimed locally.
- CI DIAGNOSIS: the first hosted visual-proof run exposed a stale
  `--manifest-url` invocation after the capture harness moved to the checked-in,
  same-origin snapshot; the workflow now supplies the required `--runtime-root`.
- PRE-EXISTING CI: the baseline Cesium prototype build already failed on the
  branch parent because Cesium 1.143 re-exports three shader symbols absent from
  its resolved `@cesium/engine`; this unrelated prototype dependency drift is
  not presented as a regression from this visual slice.
- TRUTH BOUNDARY: the PBR maps are generic licensed presentation surfaces;
  they are not source-backed claims about exact land cover, façade or roof at a
  coordinate.

**Changed**
- Draft PR #84 / branch `agent/lumen-unreal-nannestad-foundation`.
- `apps/world-viewer`: material catalog/assets, PBR loader, UVs, quality
  profiles, TSL post processing, UI evidence, tests and browser proof gate.
- `.github/workflows/preview1-visual-proof.yml`: exact checked-in runtime root
  for the hosted same-origin screenshot gate.
- `apps/unreal-runtime`: shared-catalog Editor import, generated PBR materials,
  daylight/render/scalability configuration, tests and operator documentation.
- `docs/05-worklog.md`, `docs/06-task-queue.md` and
  `docs/09-unreal-game-plan.md`.

**Next**
- `UE5-RUN-01`: run the exact branch on Windows UE 5.8, correct any Editor/C++
  integration issue, then retain a daylight PIE frame plus movement, collision,
  GPU and memory evidence before promoting native Landscape or vegetation.

## 2026-09-05 — LUMEN — WEB-PRESENTATION-REPAIR

**What**
- Added Three SkyMesh atmosphere with aligned sunlight and camera-following sky.
- Split road triangles against the actual rendered terrain grid before draping; preserved horizontal path and UV interpolation.
- Enabled first-person camera at 1.70 m with player mesh hidden and camera pan constrained to the player.

**Why**
- User reported road/terrain intersections and absent sky, and explicitly requested a mobile WebGPU first-person preview.

**Result / evidence**
- World-viewer regression chain and production build PASS. Ridge-crossing road regression PASS; source geometry remains unchanged.
- Browser visual acceptance and physical mobile performance remain unverified. Generic buildings and missing source-backed vegetation remain unresolved; this is not a photorealistic completion claim.

**Changed**
- Ground lighting, renderer, camera controls, road draping, browser smoke contract and regression chain.

**Next**
- Visually verify the exact preview on WebGPU and complete source-backed buildings/vegetation.

## 2026-09-15 — LUMEN — PREVIEW1-EXACT-VISUAL-GATE

**What**
- Repaired the exact Preview 1 screenshot workflow so it checks out the real PR head, materializes and re-verifies the pinned runtime snapshot, and uses explicit CI-only SwiftShader for trusted local WebGL2 visual evidence.
- Used the repaired proof to expose and fix road drape triangulation artifacts: generated road triangles now drop degenerate slivers and normalize to positive-Y winding before Three derives normals.
- Tested a road shadow-receiver workaround for the remaining dark asphalt, observed no material visual gain, and reverted it instead of keeping an unproven rendering tradeoff.

**Why**
- The previous “visual proof” failed before rendering because `/runtime/manifest.json` was absent and its checkout was GitHub's synthetic PR merge commit rather than the PR head.
- Structural tests alone had missed large black triangular/saw-tooth artifacts visible in the real ground-level frame.

**Result / evidence**
- Exact final implementation head before documentation: `7e58e6dc9a63ac861638851bde82fa2125c0a4e6`.
- `preview1-visual-proof` run `34907793193`: PASS; build, pinned snapshot/provenance verification, `REAL WORLD READY`, screenshot and artifact upload all passed.
- Artifact `10373132469`; extracted PNG SHA-256 `709b3c444a6ab009c0dfce82b085ff0068707b43f19fc833e043f99c052dc2ea`.
- `world-viewer-vite` run `34907793094`: PASS.
- `viewer-benchmark` run `34907793188`: PASS.
- Manual inspection confirms the former road-triangle artifacts are gone. Asphalt is still too dark in the high-profile WebGL2 proof; generic building presentation and missing source-backed rendered vegetation remain open.
- Baseline run `34907793138` still fails only at the Cesium 3D Tiles baseline build after all preceding compiler/Unreal/world/streaming/viewer-boundary steps pass. Old run `33963144232` failed at the same Cesium step, so this is not attributed to this session.

**Changed**
- `.github/workflows/preview1-visual-proof.yml`.
- `apps/world-viewer/capture_preview1_screenshot.mjs`.
- `apps/world-viewer/src/roadTerrainDrape.mjs`.
- `apps/world-viewer/test_road_terrain_drape.mjs`.
- `docs/proofs/2026-09-15-preview1-exact-visual-proof.md`.
- Project worklog/task queue.

**Next**
- Primary gate remains `UE5-RUN-01`: run the exact branch on Windows with Unreal Engine 5.8 and retain compile, PIE, collision, movement, frame, GPU and memory evidence.
- Web follow-up is presentation-only and secondary: calibrate the overly dark asphalt from measured screenshots, render the already-admitted source-backed vegetation, improve source-backed building semantics, then obtain real WebGPU/mobile evidence. Do not weaken world truth to improve appearance.

## 2026-09-15 14:43 CEST — LUMEN — P1-BUILDINGS-01-DOM-HANDOFF

**What**
- Added a fail-closed Kartverket NHM DOM source probe and exact 1 m Nannestad DOM-DTM calibration over the accepted 135 OSM building footprints.
- Compiled the measured per-footprint DOM-DTM distributions into the renderer-neutral candidate `nwe.building-surface-artifact/0.1-candidate` and published only the derived measurements/provenance on `building-surface-runtime`; raw DOM/DTM raster bytes remain outside Git/runtime transport.
- Integrated the verified candidate into the Unreal adapter. OSM source height always wins; otherwise guarded DOM-DTM p90 may replace the old class fallback. DOM p95-p25 relief may drive presentation roof rise, but roof shape/ridge/eave direction remains explicitly non-authoritative.
- Fixed the Unreal CLI derived-layer determinism regression: `all` materializes vegetation + building surface, and subsequent `build` reuses the verified local derivatives instead of silently dropping vegetation.

**Why**
- The active Nannestad slice still looked generic because 120/135 buildings used fixed presentation heights and the current OSM snapshot contains zero roof-shape/material fields.
- NHM DOM provides a public 1 m surface model on the exact EPSG:25832 tile grid, allowing a measurable source-derived improvement without pretending FKB access or inventing world truth.

**Result / evidence**
- FACT: live Kartverket WCS advertises raw surface coverage `nhm_dom_topo_25832` separately from hillshade; `nhm-dom-source-probe` passes.
- FACT: DTM and DOM align exactly as 1000 × 1000 1 m EPSG:25832 grids for the accepted Nannestad tile.
- FACT: the candidate is bound to building artifact SHA-256 `678c59603fba2b66d93e7a2252a3c3260a3d80d6a1da0db2c235b9c71423f7cd`, compiler-config `d80cb89ff57170f0bfd6b341c5c6072654919dc29f81954b7eb52753e6477f15`, artifact SHA-256 `7b07c587cbbf3e42685cc53d9751fa04471d247e2ab9601daa26e75a2e13721a` and semantic SHA-256 `c3297f444d8227ca09897a712d5e34b780fc3999df6f4d4674e529a7b6384488`.
- FACT: 132/135 buildings have usable DOM-DTM measurements. The 15 existing OSM `building:levels × 3 m` heights provide the only current coarse calibration reference; p90 has MAE 1.048 m, p90 absolute error 1.816 m and 93.3% within 2 m.
- FACT: guarded Unreal policy yields **15 OSM source heights + 105 DOM-derived presentation heights + 15 explicit fallbacks**, versus the previous 15 + 120 fallbacks.
- FACT: exact code head `d4dcfb77850e13eff0d276498657c65988795ece` passes `nhm-dom-building-height-proof` run `34971239381` and the active Unreal integration step inside baseline run `34971239525`.
- FACT: baseline `all` and subsequent `build` both report 105 DOM heights, 15 fallbacks, 819 vegetation instances and 25 mesh packets; `diff -qr` passes.
- PRE-EXISTING/NON-ACTIVE: the overall baseline workflow remains red only at the historical Cesium 3D Tiles prototype dependency build after the active compiler/Unreal/world/streaming gates pass.
- TRUTH BOUNDARY: DOM-DTM distributions are source-derived measurements. Choosing p90, plausibility ceilings, p95-p25 roof rise and fallback roof shape is renderer presentation policy. No surveyed ridge/eave/roof-shape claim is made.

**Changed**
- `engine/compiler/src/nwe_compiler/nhm_dom_wcs_source_candidate.py` and tests.
- `tools/geo/probe_nhm_dom_wcs.py`, `probe_nhm_dom_building_heights.py`, `compile_nhm_dom_building_surface.py`.
- `.github/workflows/nhm-dom-source-probe.yml` and `nhm-dom-building-height-proof.yml`.
- `apps/unreal-runtime/Tools/nwe_unreal_pipeline.py` and Unreal adapter regressions.
- `building-surface-runtime` replaceable derived transport; current publish commit `1d2aaada9ccead75e22c4fd1ed2f85a79ad16207`.
- `docs/proofs/2026-09-15-nhm-dom-building-surface-unreal.md`.

**Next**
- `P1-BUILDINGS-01-ROOF-SURFACE`: measure whether the spatial NHM DOM samples inside high-confidence footprints can support a conservative renderer-neutral ridge/orientation candidate; fail closed to the existing presentation roof profile when the signal is ambiguous.

## 2026-09-15 16:20 CEST — LUMEN — P1-BUILDINGS-01-ROOF-SURFACE

**What**
- Measured spatial NHM DOM-DTM roof-direction signal across the accepted Nannestad building footprints with a bounded tent-vs-plane experiment.
- Added a separately versioned strong roof-direction candidate and immutable derived transport bound to the exact OSM building, DTM and DOM hashes.
- Integrated only strong direction evidence into Unreal presentation pitched roofs. Source roof shape always wins; flat presentation roofs remain flat; complex/concave hipped footprints fail closed to the existing apex fallback.
- Fixed candidate determinism after detecting machine-epsilon `np.linalg.lstsq` drift: fit metrics are now quantized to 9 decimals before admission and RFC8785 artifact hashing.

**Why**
- Height enrichment materially reduced box-height fallback, but roof orientation remained generic.
- A renderer-visible improvement is useful only if the fitted direction is reproducible and cannot silently turn inferred geometry into world truth.

**Result / evidence**
- FACT: 118/135 buildings provide enough spatial DOM samples for orientation analysis; broad fit accepts 53 gable-like signals and the strict compiler admits 30 strong direction candidates.
- FACT: two independent hosted compiles over identical source hashes now produce identical roof candidate artifact SHA-256 `0f6eedb225821da4e0760b96cb843ec01707f99478691c85c8304d847c7270d3` and semantic SHA-256 `87b54808e77a62e52b4f8dce2d3c584679922daccdf5df89dc505bbeb384dce6`.
- FACT: compiler config is `325cd39feca447c9b1a8995d805525ee9abf37359d5089e9df81069c916b8682`.
- FACT: exact head `88fba398a08b632d253fd5c53030d2ca1ce7dfe6` passes Unreal deterministic unit regressions and real Nannestad package integration in baseline run `34981973005`; `all` and `build` both report 105 DOM heights, 15 height fallbacks, 10 applied DOM roof orientations, 0 hipped ridge replacements and 819 vegetation instances.
- FACT: all 11 strong candidates currently falling into the presentation-hipped class have concave/complex OSM footprints; forcing a convex-hull ridge roof was rejected as invented geometry.
- FACT: exact Web reference screenshot run `34981972867` PASS; artifact `10401029189`; screenshot SHA-256 `c3d36f082d7cd448e0f29a0b92f8dcaad59c9e423745b0e9ce79f003cef77f1c`.
- PRE-EXISTING/NON-ACTIVE: overall baseline remains red only at the historical Cesium 3D Tiles prototype dependency build after the active Unreal/world/streaming gates pass.
- TRUTH BOUNDARY: roof directions are fitted source-derived presentation evidence, not surveyed ridge/roof-shape/eave truth.

**Changed**
- `tools/geo/probe_nhm_dom_roof_orientation.py`.
- `tools/geo/compile_nhm_dom_roof_orientation.py` and compiler regressions.
- `.github/workflows/nhm-dom-building-height-proof.yml`.
- `apps/unreal-runtime/Tools/nwe_unreal_pipeline.py` and Unreal regressions.
- `building-surface-runtime` now transports the verified roof-direction candidate alongside building-surface measurements.
- DOM building proof, worklog, queue and Unreal plan.

**Next**
- `P1-IMAGERY-01`: prove one license-safe imagery/orthophoto ingestion path for the same Nannestad tile and bake it into a renderer-neutral ground-texture derivative; do not ship private/token-gated imagery publicly.

## 2026-09-16 23:40 CEST — SENTINEL — PR84-INTEGRATION

**What**
- Continued PR #84 at the user's explicit merge request, keeping LUMEN's runtime work intact and narrowing integration changes to dependency repair and evidence calibration.
- Pinned the historical Cesium prototype's engine/widgets dependency family through scoped npm overrides; kept its existing CI build enabled.

**Why**
- The reproducible Cesium build failure was preventing a clean integration baseline for the Unreal foundation. More source/visual expansion would not resolve the active Windows game-runtime gate.

**Result / evidence**
- FACT: clean baseline workspace install reproduced three missing shader exports with Cesium 1.143.0 / engine 26.3.0 / widgets 16.2.0.
- FACT: npm publisher metadata declares engine ^26.1.0 and widgets ^16.1.0; clean installation with exact 26.1.0 / 16.1.0 overrides passes `npm ls` and the unchanged Vite baseline build (1,445 modules). No build check was removed or weakened.
- Hosted exact-head CI and merge status are recorded in PR #84 after publication; a local build alone is not hosted acceptance.
- LIMITATION: the repository runner API lists no self-hosted runners. This Linux environment cannot establish the Windows UE Editor compile/PIE/package claims. `UE5-RUN-01` remains open; merging the foundation is not delivery of the finished game.

**Changed**
- PR #84: root `package.json`, `prototypes/cesium-baseline/README.md`, worklog and active queue.

**Next**
- `UE5-RUN-01`: execute the integrated foundation on a UE 5.8 Windows runner and retain compile, map creation, movement/collision and frame/performance evidence.

## 2026-10-09 00:10 CEST — LUMEN — WEB-REALISM-04/06

**What**
- Repaired the exact Preview 1 browser composition gate for the current `REAL_COMPILED_WITH_DERIVED_REALISM` snapshot instead of weakening the runtime.
- Replaced stale hard-coded material/request-count assumptions with a manifest-driven resource contract, required `?requireRealism=1`, SHA-checked all five staged realism layers in Chrome and required the source-backed street-detail layer to reach the renderer.
- Inspected the exact hosted screenshot and the accepted road geometry before classifying the remaining dark near-field asphalt as a presentation problem rather than a proven runaway road-triangulation error.
- Advanced the active queue: source-backed street detail is closed; procedural façade presentation is recorded as implemented but explicitly non-source-backed; integrated WebUI acceptance remains open on visual/performance quality.

**Why**
- `WEB-REALISM-04` was the highest-priority open WebUI gate. The implementation already contained the real street-detail and façade work, but stale browser assertions were preventing exact acceptance and hiding which remaining problems were technical versus visual.

**Result / evidence**
- FACT: implementation head `feec1cc6b5d263a29444dc8c3a3e13acda84cfd0` passes `preview1-realdata-publish` run `37850767271`, exact visual-proof run `37850767344`, `world-viewer-vite` run `37850767346`, `viewer-benchmark` run `37850767341`, `baseline` run `37850767420` and `nvdb-road-semantics-proof` run `37850767279`.
- FACT: exact Chrome proof reports `REAL WORLD READY`, `web_realism=READY`, 15 runtime requests / 14 unique manifest-backed runtime paths / 14 expected paths and zero raw-source runtime calls.
- FACT: all five realism payloads SHA-match the snapshot manifest. Street detail contributes 252 source feature parts and reaches the renderer as 5 line meshes + 4 instanced meshes / 9 draw calls. The façade layer renders 3,000 procedural window instances + 127 door instances in 2 draw calls with an explicit renderer-only truth guard.
- FACT: the published `preview-runtime` manifest is generated from the same exact implementation head and contains terrain, roads, buildings, Sentinel-2 ground color and all five realism descriptors. Publish commit is `23e23ce`.
- FACT: exact visual-proof artifact `11581119975` has artifact digest `sha256:ba13a9f19d75ae4b9c564ef48e03515b0e50e1b43ddb59ff7f26ebd990a40cfb`; extracted screenshot SHA-256 is `ca0c478de5633fb3e5011a9fa9f08ee7707c363e0e893c6e08e0194ac87e8e4b`.
- FACT: exact browser proof artifact is `11582505180`.
- VISUAL LIMITATION: the exact screenshot is materially beyond debug geometry, but near-field asphalt is still much too dark, vegetation remains proxy-like and distant building presentation remains generic. These are not hidden by the green technical gates.
- PERFORMANCE LIMITATION: hosted SwiftShader/WebGL2 first-frame timing is not evidence of real WebGPU/mobile gameplay performance; no such claim is made.

**Changed**
- PR #85 / branch `agent/lumen-web-nannestad-1to1`.
- `apps/world-viewer/run_preview1_browser_smoke.mjs` through commits `0942deb`, `42dde15` and `feec1cc`.
- `preview-runtime` replaceable snapshot generated from `feec1cc`.
- `docs/06-task-queue.md` and `docs/05-worklog.md`.

**Next**
- `WEB-REALISM-06`: perform a measured renderer-only asphalt presentation calibration against the exact screenshot, retain source geometry/provenance unchanged, and keep or revert the change based on exact visual improvement plus bounded browser/resource evidence.

## 2026-10-14 01:16 CEST — LUMEN — WEB-REALISM-06-DEVICE-EVIDENCE

**What**
- Confirmed that the previously quota-blocked exact `91b82196...` Vercel Preview is now `READY`, then advanced the device-evidence path rather than reopening already-passed visual/source work.
- Added a separate milestone assessment `nwe.webgpu-milestone-evidence-assessment/0.1` so a valid runtime/provenance capture cannot be mistaken for a completed WebGPU/mobile milestone.
- Wired the existing deterministic counterpart URL into the device page so the same capture session/workload can be rerun WebGL2 ↔ WebGPU.
- Added explicit operator physical-device attestation (`physical=1`) and optional expected viewer/runtime SHA bindings. No FPS threshold or synthetic performance target was invented.

**Why**
- `WEB-REALISM-06` had one remaining P0 question: genuine WebGPU/mobile evidence. The existing page could display `DEVICE EVIDENCE PASS` on WebGL2 because that status only described provenance/runtime validity. Tightening the acceptance semantics prevents fallback/headless evidence from being misreported as the physical-device milestone.

**Result / evidence**
- FACT: code-bearing head `e57f574d195c474c493acd2f59ddd8dab5488493` passed `world-viewer-vite` run `38482495892`, `baseline` run `38482496004`, `viewer-benchmark` run `38482495838`, `nvdb-road-semantics-proof` run `38482495981`, exact `preview1-visual-proof` run `38482495969` and exact `preview1-realdata-publish` run `38482495877`.
- FACT: Vercel deployment `dpl_DtzoLD1AbzEjEqbBADTe6BQ7L1xs` is `READY` and serves the updated `device-evidence.html` from the exact code SHA.
- FACT: published `preview-runtime` now reports `generated_from_commit=e57f574d195c474c493acd2f59ddd8dab5488493`; accepted terrain/roads/buildings and staged realism artifact identities remain unchanged.
- FACT: `READY_FOR_REVIEW` requires bound build/session identity, Android Chrome browser signals, explicit operator physical-device attestation, requested+active WebGPU with no fallback, `web_realism=READY`, provenance/raw-source/strict streaming lifecycle PASS, complete >=90-frame measurements, first-visible, frame-gap + draw-CPU summaries, draw/resource metrics and recorded timestamp-query capability.
- FACT: timestamp-query support may be `false`; capability absence is recorded rather than turned into a false failure.
- BOUNDARY: `READY_FOR_REVIEW` means the evidence package is complete enough for performance review. It does not claim an acceptable FPS/frame-time target, and browser APIs still cannot independently prove the physical handset identity.

**Changed**
- Draft PR #85 / branch `agent/lumen-web-nannestad-1to1`.
- `apps/world-viewer/src/deviceMilestoneEvidence.mjs`.
- `apps/world-viewer/test_device_milestone_evidence.mjs`.
- `apps/world-viewer/src/deviceEvidenceEntry.mjs`.
- `apps/world-viewer/device-evidence.html`.
- `apps/world-viewer/package.json`.
- `docs/05-worklog.md` and `docs/06-task-queue.md`.

**Next**
- `WEB-REALISM-06`: run the exact `e57f574...` device-evidence page on one genuine physical Android Chrome device with `renderer=webgpu&target=android-chrome&physical=1&frames=90`, retain the generated JSON and judge the recorded real-device metrics before closing P0.

## 2026-10-31 19:42 CET — LUMEN — WEB-REALISM-07

**What**
- Added sky image-based lighting to the ground renderer: a one-time PMREM capture of the same physical sky that is visible now feeds `scene.environment` / `environmentIntensity`, and the hemisphere fill light is scaled by the environment intensity so ambient light is never double-counted.
- Rebuilt the post-processing stack as an ordered, fail-closed TSL graph (`nwe.ground-post-processing/0.2` over `nwe.ground-visual-style/0.3`): screen-space reflections → GTAO → god rays (bilateral-blurred, depth-aware composite) → bokeh depth of field → bloom → chromatic aberration → film grain. Each effect is profile-gated and reports itself in the renderer stats; the UI label is now data-driven from that effect list.
- Added a software-rasterizer guard: the PMREM capture is skipped with an explicit `skip_reason` instead of stalling a headless/software first frame.
- Split the profiles from measurement: `high` keeps GTAO + bloom + subtle lens passes; `ultra` carries SSR, god rays and bokeh; `low`/`balanced` get IBL plus the cheap paths.
- Added regressions: environment rasterizer detection + fail-closed skip, profile gating, texture-node input contracts for the depth-aware/DOF nodes, and negative assertions that non-existent enum/flag combinations never half-wire.

**Why**
- The user asked for a photorealistic Three.js web representation using the advanced graphics the engine offers; the queue already treats the WebUI as the active Nannestad delivery surface.
- IBL from the visible sky is the correct physical foundation for a PBR scene, and the ordered post graph replaces the bare GTAO+bloom pair with the full three r185 TSL capability set (SSR, god rays, bokeh, lens, grain) without touching world truth.

**Result / evidence**
- FACT: all 37 `apps/world-viewer` structural tests PASS locally, including the new environment/post contracts.
- FACT: exact-head headless SwiftShader capture at `high` on this branch reaches `REAL WORLD READY`, produces a healthy 759,097-byte frame in ~53 s (CI screenshot budget 90 s), with the scene, GTAO+bloom+lens passes and no black frame.
- FACT (negative, measured): the ultra SSR + god-ray + bokeh stack cannot finish inside a software capture window (>10 min), so those passes are ultra-gated; the software PMREM capture alone also stalls, hence the rasterizer guard.
- FACT (debugging evidence): three addons in r185.0 required texture-node inputs (`convertToTexture`), an explicit `metalnessNode`/`roughnessNode` for SSR, an explicit chromatic-aberration center and `getTextureNode()` for the bilateral-blur result; these are now pinned by structural tests.
- LIMITATION: no real-GPU frame evidence yet; the ultra stack image/frame cost still needs the exact-hosted browser proof on hardware.

**Changed**
- `apps/world-viewer/src/graphicsProfiles.mjs` (advanced effect knobs + gating).
- `apps/world-viewer/src/threeGroundVisualStyle.mjs` (IBL environment, rasterizer guard, stats, schema 0.3).
- `apps/world-viewer/src/threeGroundPostProcessing.mjs` (ordered TSL stack, schema 0.2).
- `apps/world-viewer/src/threeGroundRenderer.mjs` (renderer/light wiring for IBL + god rays).
- `apps/world-viewer/src/main.ts` (data-driven post-effects label).
- `apps/world-viewer/test_three_ground_visual_style.mjs`, `test_three_ground_post_processing.mjs`.
- `docs/06-task-queue.md`, `docs/05-worklog.md`.

**Infrastructure classification (SENTINEL rule)**
- `preview1-visual-proof` and `preview1-realdata-publish` fail on this branch at the **snapshot-staging step, before any rendering**: the freshly compiled OSM building artifact no longer matches the pinned `BUILDING_ARTIFACT_SHA256` on the GitHub runner. A workflow re-run on the parent commit `38d1515` fails identically, so this is **infrastructure/live-source drift, not an implementation failure** of this change. A fresh local staging on this exact head still compiles the pinned `678c5960…` building artifact and passes.
- Hosted green on this head: `baseline`, `world-viewer-vite`, `viewer-benchmark`, `nvdb-road-semantics-proof`, `visual-source-probe`, both asset inventories.

**Next**
- `WEB-REALISM-07` real-GPU gate: once the CI staging blocker is resolved (recalibrate the pinned building SHA or restore the upstream snapshot), capture the exact deployed branch on hardware (WebGPU first) with `device-evidence.html`/visual proof, judge the IBL + ultra SSR/god-ray image and frame cost, and only then consider moving heavier passes down to `high`.

## 2026-11-01 14:10 CET — LUMEN + FORGE + SENTINEL — P0-HYPERREAL-LIDAR-01

**What**
- Replaced the token-dependent Høydedata `projectMetadata.ashx` source-discovery path with Kartverket/Geonorge's public Høydedata Metadata prosjekt WFS for the exact accepted Nannestad tile.
- Fixed the first probe so provider/auth error payloads can never be misreported as `NO_CANDIDATE`, and exposed provider-declared WFS features that lack requested admission metadata instead of silently accepting or discarding them.
- Selected `NDH Akershus 5pkt 2015` / `LACH0002` as the first bounded gold-tile acquisition hypothesis: published, `TILGANG=1`, 5 pkt/m², EPSG:25832 + EPSG:5941/NN2000. Rejected the newer `LACHVI04` 2020 candidate as the open default because current WFS says `TILGANG=2`.
- Added a fail-closed exact-tile LAZ export request builder and a chunked/NumPy-vectorized exact-byte LAS/LAZ inspector; raw source bytes remain outside Git/runtime.
- Restored the provider call to manual-only CI after collecting the live source evidence.

**Why**
- Source-derived roof/canopy/near-field terrain fidelity is now the highest-value realism unknown. More renderer proxy/post-processing work cannot answer whether available source geometry materially improves the 1×1 km world.

**Result / evidence**
- FACT: legacy live metadata call returned `499: Token Required`; this is now classified as provider/auth failure, not missing coverage.
- FACT: public exact-tile WFS reported `numberMatched=9` / `numberReturned=9`; six metadata-bearing laser records were returned and three provider-declared features without requested admission metadata are surfaced as unresolved.
- FACT: diagnostic run `41308978719` passed both contract and live-provider jobs; source-field artifact `13084781636` was retained.
- FACT: code head `ba40c08604232fbb71ce5c4885a548d9288e54fd` passed `nannestad-lidar-source-probe` run `41309741805`, baseline `41309741814`, `world-viewer-vite` `41309741822` and viewer-benchmark `41309741806`.
- EXPERIMENT: `NDH Akershus 5pkt 2015` is selected only as the first acquisition hypothesis. Full 1 km² coverage, actual density/classes, roof reconstructability and individual-tree evidence remain unproven until delivered LAZ bytes pass the exact-byte gate.
- LIMITATION: no export was submitted because Kartverket's documented `ProjectProduct` requirement is ambiguous for `Format=1` point-cloud LAZ and anonymous export also requires an explicit operator delivery identity. Neither value is guessed.

**Changed**
- PR #85 / branch `agent/lumen-web-nannestad-1to1`.
- `tools/geo/probe_nannestad_lidar.py` + regressions.
- `tools/geo/prepare_nannestad_laz_export.py` + regressions.
- `tools/geo/inspect_nannestad_laz.py`, `requirements-lidar.txt` + regressions.
- `.github/workflows/nannestad-lidar-source-probe.yml`.
- `docs/proofs/2026-11-01-nannestad-lidar-source-admission.md`.
- `docs/04-decisions.md` D-011 and `docs/06-task-queue.md`.

**Next**
- Resolve the official `ProjectProduct` semantics for a project-backed LAZ export, then perform one explicit `NDH Akershus 5pkt 2015` exact-tile delivery with an operator-supplied destination and run `inspect_nannestad_laz.py` before beginning `P0-HYPERREAL-LIDAR-02` reconstruction A/B.

## 2026-11-03 — FORGE/SENTINEL — NVDB sign-source completeness gate

**Gjort:** Hardened `compile_nvdb_street_detail.py` so a paginated NVDB V4 response cannot silently produce a seemingly complete sign/roadside inventory. Explicit `metadata.neste` or a full 1000-object page now fails closed. Added an adversarial regression and CI step; compiler algorithm version is now v0.4.

**Bevist:** Static review confirms the former single-page request could return a partial inventory without an error. The new regression covers a small complete page, a declared next page, and an ambiguous full page. Live provider validation is pending CI; no exact-sign identity or appearance is claimed.

**Neste:** Replace the fail-closed guard with deterministic multi-page acquisition, page-wise SHA provenance, cycle/duplicate detection and exact-tile type-95/type-96 relation validation; only then map real sign faces to assets.

## 2026-11-11 00:35 CET — LUMEN/FORGE/SENTINEL — P1-RENDER-SURFACE-ALIGNMENT + P1-SIGN-PAGINATION

**What**
- Fixed an actual renderer/DTM level-of-detail mismatch: visible asphalt draped onto rendered terrain triangles while road markings, curb/ditch strips, signs, lighting and trees were grounded to the independently sampled higher-resolution DTM. All disposable presentation positions now follow the **same visible triangle** where appropriate; authoritative geodata is untouched.
- Preserved per-vertex NVDB source-width overlay 5 mm presentation offset and source marking thickness through road-triangle subdivision. Made paint visible above the supported width overlay, eliminated stale lift arrays on subdivided geometry, and released unused material buckets.
- Added a triangle-exact O(1) presentation-ground sampler, aligned tree trunks/sign posts/lamp posts, and adjusted façade windows/doors to interpolated sloped wall edges with outward visual offset. No observed exact windows or individual trees are claimed.
- Completed deterministic NVDB V4 collection pagination: v0.5 follows provider opaque `start` cursors, preserves request BBOX/CRS/source type, snapshots SHA-256 and bytes of every page, guards duplicates, cursor loops and bounded page count. A live provider check showed `metadata.neste.href` may differ from the original URL; when `start` is present, the compiler ignores that link and reconstructs requests only on the trusted source URL.
- Fixed an unrelated volatile solar-shadow test that expected daytime shadow-map updates at Oslo midnight, without changing nighttime runtime lighting.

**Why**
- Floating/buried roadside details and vegetation and façade openings displaced on slopes are visibly implausible even when the accepted source data is correct. Previously incomplete NVDB pagination could silently omit physical signs and roadside geometry.

**Result / evidence**
- FACT: `world-viewer-vite` PASS on `4c7e7b3920090af379751fc1bf58f3a98198528c` (run `42926218885`), with the new triangle, sloped façade, tree-grounding, road and sign regressions. `baseline` run `42926218847` and `viewer-benchmark` run `42926218870` also PASS.
- FACT: `world-viewer-vite` PASS again on `ba3ab7af9b2157d69643c60f2c36cd59f9896537` (run `42927199346`); baseline and benchmark also green at that head. A preceding live NVDB gate correctly failed after discovering real `metadata.neste` pagination. A subsequent run surfaced routing-href variance and motivated the cursor-first fix.
- FACT: adversarial offline pagination tests cover trusted URL/BBOX and type preservation, repeated/empty terminal cursor, SHA page counts, source IDs, cycle/duplicate rejection, page-budget rejection and malicious href.
- FACT: the cursor-first live NVDB gate PASS on `b95e28897725087cefef2c4c0e93da5f90edb6de`, run `42927733620`, compiling 367 explicit parts: 67 sign points + 115 sign plates, all with relation/location evidence, SHA-256 `351cfcbd3a7504fa361231eb6b7363e9e6691ee12af144e8d4576af907b66dfa`. `world-viewer-vite` run `42927733608` PASS on the same head. Later final clockwise facade regression viewer run `42927938481` PASS, baseline run `42927938541` PASS and NVDB gate `42927938167` PASS on head `9c108c7a564da5f44198f930e898b557aa69c17c`.
- LIMITATION: exact new screenshot staging still fails before render due to **OSM building artifact SHA drift** (`f7546353...` recalculated versus accepted pin `678c5960...`), independent of these renderer corrections. Do not repin silently or claim new visual acceptance. Exact LAZ bytes remain unavailable, so actual LoD2 roofs and observed trees are unresolved. Exact LAZ bytes are still unavailable, so actual LoD2 roofs and observed trees remain unresolved.

**Changed**
- PR #85 remains draft; source: `tools/geo/compile_nvdb_street_detail.py`, `tools/geo/test_nvdb_street_detail_pagination.py`, `.github/workflows/nvdb-road-semantics-proof.yml`.
- Renderer: `apps/world-viewer/src/roadTerrainDrape.mjs`, `roadSurfaceGeometry.mjs`, `renderedTerrainHeight.mjs`, `threeStreetDetailLayer.mjs`, `threeTrafficSignLayer.mjs`, `threeVegetationLayer.mjs`, `threeBuildingFacadeLayer.mjs`, `threeGroundRenderer.mjs` plus dedicated regressions and `package.json`.
- `docs/05-worklog.md`, `docs/06-task-queue.md`.

**Next**
- Verify the exact-head live type-95/type-96 NVDB multi-page gate; inspect actual skiltplate/parent relation coverage and stage an SHA-pinned browser A/B before promoting sign art or newly gathered roadside objects.

## 2026-11-11 01:27 CET — SENTINEL / LUMEN — P0-VISUAL-DAYLIGHT-SNAPSHOT

**What**
- Found and corrected the visual-proof source drift without weakening any admitted source SHA. `tools/preview/accepted_world_snapshot.py` stages pinned, content-addressed terrain/roads/buildings from immutable `preview-runtime` transport commit `a47b8920fb2a72078734cd3fba56c9cafa6344d5`; exact accepted producer commit, file roles/paths/byte sizes/SHA-256 and full verifier-bundle provenance remain checked. `stage_preview1_snapshot.py` defaults to accepted A/B; explicit `--base-source live` still compiles live sources and fails the incompatible OSM base-SHA gate until separate promotion.
- Added offline adversarial accepted-source tests, wired into both screenshot and real browser publishing workflows. Aligned stale `street_detail` v0.3 contract checks in staging, GitHub screenshot and runtime loader to the actual source-proven v0.5.
- Inspected the actual screenshot ZIP from the former green run: 3D viewport was nearly black because sun followed real Norwegian midnight. Added opt-in strictly parsed `?solarTime=2026-07-23T11:00:00Z` as a fixed UTC **presentation-only** render clock for screenshot A/B; ordinary UI remains live-time. Added browser-native Image/Canvas luminance gate for the world ROI so a black scene can no longer be classified as a successful visual proof.
- Inspected a new daylight screenshot: source geometry displays, but visibly stylized tree proxies, blocky buildings and dark broad road bands remain. No false photoreal claim.

**Why**
- The old staging pipeline mixed fresh/live OSM geometry with a previously accepted DOM building-height/roof derivative; it blocked real visual comparison. Green-but-black screenshots hid whether details improved.

**Result / evidence**
- FACT: exact code head `d7e097200240de508f437186490aaae2381762f9` passes `preview1-visual-proof` run `42931242230`; world ROI mean luminance **177.4388/255**, bright-pixel share **0.9402**, with 32,640 sampled pixels.
- FACT: `preview1-realdata-publish` run `42931242287` PASS including Chrome real-data composition; `world-viewer-vite` run `42931242202`, `baseline` `42931242358`, `viewer-benchmark` `42931242232` and `nvdb-road-semantics-proof` `42931242179` PASS.
- FACT: immutable accepted base building SHA remains `678c59603fba2b66d93e7a2252a3c3260a3d80d6a1da0db2c235b9c71423f7cd`; incompatible live OSM SHA has **not** been accepted or silently repinned.
- LIMITATION: daylight/luminance test proves visibility, not photorealism. Current SR16V vegetation representatives do not encode observed individual tree location. Better actual tree geometry, surveyed roofs and road near-field remain open.
- Proof: `docs/proofs/2026-11-11-immutable-daylight-visual-acceptance.md`.

**Changed**
- `tools/preview/accepted_world_snapshot.py`, `tools/preview/test_accepted_world_snapshot.py`, `tools/preview/stage_preview1_snapshot.py`, `tools/preview/stage_nvdb_street_detail.py`.
- `.github/workflows/preview1-visual-proof.yml`, `.github/workflows/preview1-realdata-publish.yml`.
- `apps/world-viewer/src/nannestadRealismRuntime.mjs`, `threeWeatherModel.mjs`, `threeGroundVisualStyle.mjs`, `capture_preview1_screenshot.mjs`, and solar tests.
- `docs/proofs/2026-11-11-immutable-daylight-visual-acceptance.md`, `docs/06-task-queue.md`.

**Next**
- `P1-NEAR-FIELD-TREES`: acquire one CC0 source-verified Norway-appropriate tree asset, pin all source bytes and build bounded near/mid/far LOD; benchmark and screenshot A/B against the accepted daylight scene without changing SR16V truth.

## 2026-11-11 02:40 CET — LUMEN — P1-NEAR-FIELD-TREES

**What**
- Converted a real CC0 licensed conifer visual model into a source-byte-verified, deterministic near-field GLB derivative. Innerscene `conifer_light`: 517,112-byte source SHA-256 `812f691eb68119681038aed7f45dd80bff0a152afe1fc8160ea5cbeeae9143da`, 365 meshes, 8,792 triangles, no textures. Pinned offline `numpy==2.5.3` and `trimesh==4.11.1`; baked original PBR foliage/trunk colors explicitly into vertex `COLOR_0`, flattened to one 232,160-byte mesh, SHA-256 `77705f017031ac8d7f7a31d78d5b24268eecd56da93bd051cfadee16230be3ba`. The first 200,532-byte uncolored attempt was rejected by actual Chrome and superseded.
- Added a short-lived verified tree GLB/report snapshot and source-hash/byte/CC0/triangle/scale gates in both production preview and screenshot CI, plus `set -o pipefail` to avoid masking failed preprocessing commands.
- Verified optional GLB+report via WebCrypto on the **same accepted runtime manifest origin**; dynamically instantiated max 36 conifers within 125 m of camera (balanced 18, low 0). Hidden near conifer proxies are restored as camera moves. SR16 representative coordinates, IDs and tree category remain unchanged; broadleaf fallback untouched.
- Added an adversarial offline source bake test plus near-field/low/far/camera-movement regression. Extended Chrome browser audit to include the tree's own provenance report and assert CC0 resource source and derivative identity and active instanced renderer status, without allowing provider runtime requests.

**Why**
- The first verified daylight screenshot clearly exposed overly simple conical/dodecahedral tree crowns. Better real-asset silhouettes need low draw-call budgets and immutable model identity; source group != actual surveyed tree.

**Result / evidence**
- FACT: independent visual and preview-publish runs for code head `d0ad34b2256f299bc88f93360abafaa0c87b058c` yielded identical final derivative SHA `77705f017031ac8d7f7a31d78d5b24268eecd56da93bd051cfadee16230be3ba`; 1 mesh, 7,856 vertices, 8,792 triangles, 232,160 bytes and explicit `COLOR_0` (checked from Actions artifact). The previous 201k candidate lost `COLOR_0` in generic concatenation; a fail-closed real browser check caught it. Fixed by deliberate per-material vertex-color baking.
- FACT: `world-viewer-vite` run [42940360341](https://github.com/B4kke/Norge-World-Engine/actions/runs/42940360341) **PASS** with targeted near-tree swap and world tests. `preview1-visual-proof` run [42940360475](https://github.com/B4kke/Norge-World-Engine/actions/runs/42940360475) **PASS** with the color-preserving model loaded and screenshot produced. `preview1-realdata-publish` run [42940360220](https://github.com/B4kke/Norge-World-Engine/actions/runs/42940360220) **PASS** including actual real-world Chrome browser composition, identical source/GLB identity and zero extra unmapped runtime requests. The browser audit initially failed because the new report path was not whitelisted, corrected to specifically require `tree_asset.report_path` while retaining strict manifest request-set control.
- FACT: daylight screenshot inspected manually. General Nannestad view still contains visibly low-poly *deciduous* representatives and basic building/road proxies. The default camera is not a close-up of an admitted conifer; the near-field visual quality improvement at a conifer is therefore **NOT YET VISUALLY PROVEN** by this screenshot.
- LIMITATION: current generic CC0 conifer is not a surveyed individual Nannestad tree. Up to 316,512 near-field triangles can be present at max budget; full physical-device GPU stress under continuous camera movement remains unmeasured.
- Source evidence and inspection: `docs/proofs/2026-11-11-cc0-near-field-conifer-lod.md`.

**Changed**
- `tools/visual-data/build_nannestad_tree_lod.py`, `test_build_nannestad_tree_lod.py`, `requirements-tree-runtime.txt`, `tools/preview/stage_nannestad_tree_asset.py`.
- `apps/world-viewer/src/threeTreeAssetLOD.mjs`, `nannestadRealismRuntime.mjs`, `threeVegetationLayer.mjs`, `threeGroundRenderer.mjs`, `preview1Renderer.mjs`, `run_preview1_browser_smoke.mjs`, `test_three_tree_asset_lod.mjs`, `test_three_ground_renderer.mjs`, `package.json`.
- `.github/workflows/preview1-visual-proof.yml`, `.github/workflows/preview1-realdata-publish.yml`; `docs/proofs/2026-11-11-cc0-near-field-conifer-lod.md`, `docs/06-task-queue.md`.

**Next**
- `P1-NEAR-FIELD-TREES-CAMERA-AB`: capture a deterministic source-tree-targeted daylight camera view and compare image/triangle/frame evidence with proxy-only baseline before promoting measured visual quality. Preserve distant proxies and source truth.

## 2026-11-13 13:08 CET — LUMEN — WEB-REALISM-CLOCK-01

**What**
- Continued active PR #85 from its latest WebUI renderer state, rather than modifying the historical Unreal-only clock.
- Added a visible Oslo-local time slider, noon shortcut, live reset and persistence across page reloads. Fixed UTC `?solarTime=` retains deterministic screenshot priority.
- Reused the existing solar model for sky, sun, shadows and atmospheric fill; deferred PMREM/IBL refresh until a manual clock change is committed to avoid recapturing on every slider tick.

**Why**
- Real browser time caused the normal Nannestad view to be black after sunset even when the user wanted to explore the world in daylight.

**Result / evidence**
- Code-level regression coverage added for winter-midnight to manual-noon transition, live reset, fixed screenshot time, UTC+1/+2 and DST gap. Hosted exact-head build and graphical validation remain pending until CI readback.
- Presentation-only semantics: geography, artifact identities, entity world state and authoritative simulation clock are unchanged.

**Changed**
- `apps/world-viewer/src/threeWeatherModel.mjs`, `threeGroundVisualStyle.mjs`, two associated regression tests and viewer README.
- `docs/06-task-queue.md`, this worklog entry. PR #85 remains draft.

**Next**
- `P1-NEAR-FIELD-TREES-CAMERA-AB`: stage a deterministic near-conifer daylight screenshot and compare its triangles, frame and image quality against proxy-only baseline.

## 2026-11-13 13:22 CET — SENTINEL / LUMEN — WEB-REALISM-CLOCK-01-BROWSER-GATE

**What**
- Repaired one new test-isolation failure (manual clock test inherited fixed A/B URL) without changing production clock code.
- Confirmed all 12 hosted workflows passed against code-bearing SHA `8dce4fb5dd88fb6666bcf163507840465f723e46`.
- Added a native Chrome DevTools DOM smoke after the existing accepted daylight screenshot: 12:00, slider input/commit to 05:15, saved preference and live reset; enabled single-minute slider precision (23:59 reachable).

**Why**
- Unit tests of the solar model alone cannot prove the user-facing controls actually respond in Chrome. The screenshot remains fixed before UI interaction to retain A/B comparability.

**Result / evidence**
- Hosted `world-viewer-vite` run `43424157894`, `preview1-visual-proof` run `43424157864`, `baseline` run `43424157879`, `preview1-realdata-publish` run `43424157923` and eight additional workflows are all green on the corrected code-bearing head.
- The newly added CDP interaction test requires a separate exact-head CI result before it can be called PASS. It preserves the pre-click screenshot and source/provenance acceptance boundary.

**Changed**
- `apps/world-viewer/src/threeGroundVisualStyle.mjs`, `capture_preview1_screenshot.mjs`, this worklog and active queue.

**Next**
- `P1-NEAR-FIELD-TREES-CAMERA-AB`: deterministic near-conifer targeted daylight A/B, not another unmeasured proxy pass.

## 2026-11-13 13:26 CET — SENTINEL — WEB-REALISM-CLOCK-01-ACCEPTANCE

**What**
- Read back the exact final code-head build and actual Chrome UI smoke from GitHub Actions.
- Closed the user-facing daylight/time-control task in the active queue while keeping the source-fidelity/near-tree work independent and the PR unmerged.

**Why**
- The new real-browser control gate must be proven, not inferred from unit tests or a fixed screenshot.

**Result / evidence**
- FACT: exact commit `0119b31cb76b0cd330be726df0f926ddcdb7c344` has 12/12 hosted workflows PASS: `preview1-visual-proof` `43424723509`, `world-viewer-vite` `43424723602`, `baseline` `43424723586`, `preview1-realdata-publish` `43424723449`, `viewer-benchmark` `43424723429` and all seven other applicable jobs green.
- FACT: visual-proof job `131883225783` logged `solar_clock_ui.status=PASS`. It observed `min=0/max=1439/step=1`, initial URL-fixed mode, manual noon output `12:00` persisted minutes 720, slider input/commit `05:15` persisted minutes 315, and `Nå` restored `Faktisk tid` while removing storage.
- FACT: exact accepted Nannestad daylight screenshot and world-viewport luminance gate PASS; visual capture precedes UI interaction, preserving fixed A/B conditions.
- LIMITATION: this is an accepted *browser time-control feature*, not a claim that all source geometry or world-game realism is complete. No Unreal Windows/UE 5.8 editor gate is inferred from this WebUI success.

**Changed**
- `docs/06-task-queue.md`, `docs/05-worklog.md` (this documentation-only evidence closeout); production code remains that exact tested code head.

**Next**
- `P1-NEAR-FIELD-TREES-CAMERA-AB`: prove the source-verified near-conifer asset on a deterministic daylight target camera against the earlier proxy-only rendering, with frame/triangle/image evidence.

## 2026-11-15 15:32 CET — LUMEN / SENTINEL — P1-NEAR-FIELD-TREES-CAMERA-AB

**What**
- Built an opt-in source-representative-targeted free-fly camera for a same-scene proxy versus verified CC0 authored conifer A/B.
- Added deterministic target selection, strict mode parsing, a renderer-only camera framing method, live near-tree triangle/buffer and draw-CPU observables, and a native Chrome dual-screenshot comparison under the existing real-data visual-proof workflow.
- Both modes use identical accepted runtime artifacts and fixed 2026-07-23 11:00 UTC daylight with clear-weather presentation; the proxy mode skips GLB GPU upload without bypassing byte-level source transport verification.

**Why**
- Earlier CI images confirmed general Nannestad visibility but not an actual close-up improvement at an admitted conifer.

**Result / evidence**
- Implementation and narrow negative regressions committed to PR #85. Exact browser A/B CI and visual image comparison remain an open gate until hosted result is read back; no performance uplift or photorealism is asserted before that evidence.
- Browser software WebGL2 frame measurements are CPU-side draw samples only, not physical GPU measurements. SR16 representatives are not observed individual tree positions.

**Changed**
- `apps/world-viewer/src/threeTreeAssetLOD.mjs`, `threeVegetationLayer.mjs`, `threePreviewCameraControls.mjs`, `threeGroundRenderer.mjs`, `main.ts` plus camera/tree/renderer regression tests.
- `apps/world-viewer/capture_preview1_screenshot.mjs`, `.github/workflows/preview1-visual-proof.yml`, viewer README, active queue and worklog.

**Next**
- Evaluate the exact A/B screenshot and browser metrics, then verify an exact-commit Vercel Preview without promoting the draft PR.

## 2026-11-15 15:40 CET — SENTINEL — P1-NEAR-FIELD-TREES-CAMERA-AB-ACCEPTANCE

**What**
- Read back GitHub Actions real-Chrome A/B results for exact code-bearing SHA `4f4bf4da1631598af5bff3c4027052c085011b22`.
- Diagnosed and corrected a missing `Float32Array` position admission at the near-tree renderer boundary, alongside a proof-camera yaw regression.
- Scoped Vercel's Ignored Build Step to keep `preview-runtime` excluded but always build the active WebUI PR branch, then explicitly deployed the verified SHA to the existing Vercel Preview project.

**Why**
- Historical CI screenshots never established near-camera authored-tree visual difference, and Vercel skipped real code changes as CANCELED.

**Result / evidence**
- FACT: `preview1-visual-proof` run `43724737720`, job `132844121224`, PASS with immutable real Nannestad source, strict Chrome camera/target equality and source-hash equality.
- FACT: one source-representative spruce at local `[-53.1356964, 17.8324194, -198.1552582]` (10.2 m presentation height) was selected; near-tree layer loads 34 authored instances × 8,792 triangles = 298,928 triangles at one instanced draw candidate and 325,472 estimated geometry buffer bytes.
- FACT: 41,053 sampled ROI pixels show mean absolute RGB delta 3.064/255 and 4.70% pixels changed >18/255. This is a *detectable* visual difference, not accepted photorealism or subjective quality uplift.
- FACT: CI passes `world-viewer-vite` `43724737878`, `baseline` `43724737890`, `preview1-realdata-publish` `43724737742` and relevant source/benchmark gates. Provider-dependent `preview3-realdata-publish` run `43724737839` fails at NHM WCS DescribeCoverage with HTTP 504 and remains independent of the accepted 1×1 WebUI scene.
- FACT: Vercel deployment `dpl_Hf2o4txg4yMQyY2pqj51v3oGRHh8` READY for exact SHA at https://norge-world-engine-viewer-qkbhsonhx-b4kkes-projects.vercel.app/. Preview remains under existing Vercel SSO protection, no production promotion or PR merge.
- LIMITATION: only five headless SwiftShader/WebGL2 draw-CPU samples per mode, with very large p95 stalls. No hardware GPU/FPS comparison is valid. SR16 tree representatives are not observed individual trees.

**Changed**
- Web renderer camera/LOD and browser A/B automation, tests, documentation and Vercel project build-skip setting.
- `docs/proofs/2026-11-15-nannestad-conifer-camera-ab.md`, active queue and this worklog closeout.

**Next**
- Review targeted near-conifer screenshots qualitatively and measure a repeatable moving-camera frame/GPU budget on actual hardware before changing the visual LOD policy.

## 2026-11-17 17:32 CET — SENTINEL — P0-HYPERREAL-LIDAR-01-EXACT-BYTE-GATE

**What**
- Continued draft PR #85 without a new branch; rechecked Kartverket's current public Høydedata export PDF and the 2026 NN2000 reference update.
- Hardened `tools/geo/inspect_nannestad_laz.py` to count ground/vegetation/building LAS classes **only inside** exact Nannestad 1 km tile rather than the whole LAZ dataset.
- Added explicit horizontal/vertical CRS identity checks, 10×10 ground occupancy sampling, header-versus-decoded-bounds checks and `--require-candidate` fail-closed CLI status while retaining JSON evidence.
- Added real synthetic compressed-LAZ regression fixtures using pinned laspy/lazrs/numpy/pyproj; kept live provider diagnostics under manual `workflow_dispatch` instead of making ordinary PR checks depend on source availability.

**Why**
- An intersecting project tile could appear roof-/forest-ready merely because it contained classes **outside** the exact target area. The accepted Nannestad source is still not delivered, so a wrong admission claim would poison downstream reconstruction.

**Result / evidence**
- FACT: hosted `nannestad-lidar-source-probe` [run 44126370072](https://github.com/B4kke/Norge-World-Engine/actions/runs/44126370072), contract job `134191159228`, **21/21 Python regressions PASS** against exact code-bearing commit `8b927dfc6dd5236d9af55e22d6cea8d0df843422`.
- FACT: two distinct class histograms, coarse ground presence and mismatched/unknown CRS rejection are exercised using compressed synthetic LAZ bytes. The CLI emits the blocking reason and preserves the diagnostic JSON on failure.
- FACT: Kartverket's published API document still leaves `ProjectProduct` interpretation ambiguous for `Format=1` LAZ, and Kartverket now distinguishes NN2000:2018 (source-era EPSG:5941) from NN2000:2025. Neither is silently substituted.
- LIMITATION: no actual Norwegian LAZ bytes acquired, no real point density measured, no sampled tree/roof truth established. CI is contract evidence, **not** a successful gold-tile acquisition. 
- Proof: `docs/proofs/2026-11-01-nannestad-lidar-source-admission.md` (2026-11-17 addendum).

**Changed**
- `tools/geo/inspect_nannestad_laz.py`, `tools/geo/test_inspect_nannestad_laz.py`, `tools/geo/requirements-lidar.txt`, `.github/workflows/nannestad-lidar-source-probe.yml`.
- `docs/04-decisions.md`, `docs/05-worklog.md`, `docs/06-task-queue.md`, and the LiDAR admission proof.

**Next**
- `P0-HYPERREAL-LIDAR-01`: obtain an unambiguous official `ProjectProduct` interpretation for point-cloud export, then perform one operator-authorized exact-tile export of the already selected open `NDH Akershus 5pkt 2015` source and run the new candidate inspection on genuine delivered bytes.

## 2026-11-21 07:35 CET — LUMEN / SENTINEL — WEB-BUILDING-SATELLITE-PBR-VARIATION-01

**What**
- Continued existing draft PR #85 on its LUMEN Nannestad 1×1 WebUI branch. Implemented source-ID-keyed, type-aware Norwegian wall/roof color variance on batched PBR building meshes, safe rectangular presentation gables, and instance-colored door/window frames without adding per-house draw calls.
- Made the already verified/redistibution-admitted Sentinel-2 10m RGB macro ground color the **explicit visible default** with an accessible PBR comparison toggle. Kept existing local pinned CC0 PBR maps (diffuse, normal, roughness) and unchanged authoritative terrain/building artifacts.
- Added new negative/structural/material tests and real Chrome UI proof of satellite toggle, SHA source invariants and type-wise building style distribution. Corrected the old gable-count test to separately assert DOM-derived orientation and pure render-only fallback.

**Why**
- Explicit request to improve building variety and building material appearance while using satellite-derived ground texture when legal, not to fabricate roof truth or contact raw providers in the browser.

**Result / evidence**
- FACT: immutable code-bearing SHA `6e126ca95500881f8541430baadcfd8690dabd13`, [GitHub Actions exact-real-data Chrome run 44875977840](https://github.com/B4kke/Norge-World-Engine/actions/runs/44875977840) **PASS**, `building_satellite_ui.status=PASS`; 135 actual compiled footprint buildings, wall palette keys 25+9, roof palette keys 19+8 across resolved/fallback, 16 gables (10 DOM-oriented, 6 visual-only); Sentinel RGB 10m verified SHA `0bbe8079f2fb2eedffaec3612f7cdb9724b12b061613b74751db388af1f2e55a`, satellite default/PBR toggle/satellite restore PASS and source SHA identity maintained. Same run verifies daylight, UI clock and tree A/B. Screenshot evidence in artifact `14695818501`.
- FACT: [world-viewer-vite run 44875977770](https://github.com/B4kke/Norge-World-Engine/actions/runs/44875977770) **PASS**, [baseline 44875977798](https://github.com/B4kke/Norge-World-Engine/actions/runs/44875977798) **PASS**, [viewer-benchmark 44875977772](https://github.com/B4kke/Norge-World-Engine/actions/runs/44875977772) **PASS**.
- FACT: exact code SHA Vercel Preview `dpl_9vs6BZccD4eH2cRpPVoLSQEaYGUp` [READY](https://norge-world-engine-viewer-1r8az4h6q-b4kkes-projects.vercel.app/); preview remains under Vercel access protection, no production promotion.
- LIMITATION: image color and all new non-DOM gables are renderer-only and not surveyed; Sentinel-2 10m is source-color macro texture, not high-res aerial photography; one pinned wall and roof material asset each remains the source PBR library. GPU/FPS improvements on physical hardware and photorealism are **not** claimed. P0 genuine LiDAR bytes and provider `ProjectProduct` decision still open.
- Proof: `docs/proofs/2026-11-21-nannestad-buildings-and-satellite-ground.md`.

**Changed**
- New `apps/world-viewer/src/buildingPresentationPalette.mjs`; updated building geometry, facade, grounded Three renderer, CC0 material library, diagnostic surface hook, screenshot capture, narrow unit tests and existing gable expectation; `apps/world-viewer/README.md`.
- New proof document, this worklog entry, active queue and roadmap note. Same draft PR #85.

**Next**
- Perform a bounded source-backed/rights-checked evaluation for higher-quality building-specific materials and ground-color resolution while measuring same-view real-hardware GPU/memory/network budgets; do not claim a photoreal production world or replace the existing provenance-safe 10m Sentinel base prematurely.

## 2026-11-21 08:45 CET — LUMEN — WEB-BUILDING-MATERIAL-02

**What**
- Previous commit da919b0 verified: all 12 reported workflows completed successfully, including visual proof 44881146261 and Vite 44881146148.
- Added original deterministic 256² neutral plaster and standing-seam PBR maps (diffuse, roughness, optional tangent-space normal). Reuses existing CC0 plank and roof maps. Type-aware source-ID variation partitions existing indices into at most two material groups per surface, without changing vertex positions or world data. Counts, base texture byte estimates and group-aware draw estimates exposed.
- Fixed generated normals to use installed indexed topology; added hosted browser assertions for both actual material slots, complete building counts, draw-candidate limit and zero procedural texture downloads.
- Retained verified 10 m Sentinel-2 default. Reviewed current https://www.geonorge.no/nib and https://www.geonorge.no/kartdata/datasett-i-geonorge/flyfoto/ : open WMTS retired/being phased out, Norge digitalt access required for new service; individual open datasets may exist but no exact Nannestad high-resolution redistribution grant established. No new ortho downloaded.

**Why**
- Explicit user continuation of building/satellite appearance; true material response rather than tint-only variation. P0 LiDAR remains blocked on provider/operator.

**Result / evidence**
- New deterministic map/partition/profile and browser regressions included; exact-head hosted acceptance pending at commit creation. Procedural materials are synthetic, not photographs or surveyed facade truth. No physical GPU performance claim.

**Changed**
- Web viewer palette, geometry, renderer, material library, new procedural map module, tests and visual proof; decisions and task queue.

**Next**
- Review exact-head browser proof for this material change and benchmark group-aware cost before adding more material classes.

## 2026-12-10 20:04 CET — OpenCode (Muse Ember) — PR #85 review fix: tree-bake paths in visual-proof trigger

**What**
- Addressed the Frank review finding on draft PR #85 (`agent/lumen-web-nannestad-1to1`): the `exact-preview-screenshot` job installs `tools/visual-data/requirements-tree-runtime.txt` and runs `tools/visual-data/test_build_nannestad_tree_lod.py`, but `pull_request.paths` in `preview1-visual-proof.yml` did not list that requirements file, the tree-bake test, or `build_nannestad_tree_lod.py` (imported by the test). A later PR touching only those files would have skipped the visual proof.
- Added all three paths to `pull_request.paths`. No workflow steps, runtime code or world data changed.

**Why**
- Review finding on PR #85 asked for the three paths under `pull_request.paths` so tree-baking changes cannot silently skip the screenshot test.

**Result / evidence**
- FACT: all three files exist in the tree (`tools/visual-data/requirements-tree-runtime.txt`, `build_nannestad_tree_lod.py`, `test_build_nannestad_tree_lod.py`); YAML parses and the parsed `pull_request.paths` list now contains all three (verified locally).
- LIMITATION: this push touches only the workflow file itself, which was already a trigger path, so the hosted `exact-preview-screenshot` run on the new head is itself the regression evidence. A tree-bake-only follow-up PR should still be used to prove the new trigger paths fire.

**Changed**
- `.github/workflows/preview1-visual-proof.yml` (+3 trigger paths); this worklog entry.

**Next**
- On the next tree-bake-only change, confirm `preview1-visual-proof` triggers from the new paths; keep PR #85 draft until the branch owner decides on readiness/merge.
