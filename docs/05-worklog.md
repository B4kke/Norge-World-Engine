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
## 2026-12-12 20:44 CET — LUMEN — NANNESTAD-EXPLORE-GRAPHICS

**What**
- Explore now selects compact HDR/foliage assets on Low/Balanced, dispatches vegetation/material work together, uses 0/2/4/4 configured MSAA samples by tier, and adds lit crown cards, distance-limited 3D trunks and tiered grass.
- Optional High/Ultra WebGPU post-processing reuses ground contact shadows and bloom; Ultra can additionally try screen-space reflections. WebGPU device loss switches to Balanced WebGL2. This is not hardware ray tracing.

**Why**
- Preserve the playable single-tile presentation on phones while providing a higher-detail PC profile. Appearance changes do not alter source geodata.

**Result / evidence**
- Viewer build and 35 regression scripts passed in the isolated copy. The same-origin Chrome mobile smoke on Balanced rendered, accepted touch, and changed drone/car/walk modes. Compact sky, turf and vegetation assets total 858,413 versus 9,610,510 bytes (91% less for that set).
- The local software WebGPU Ultra trial reported a device error. Effects remain opt-in; no native hardware or Unreal result claimed.

**Changed**
- apps/world-viewer explore renderer, asset derivatives from the existing nature set, quality regression and build wiring. No Git push, production deployment or Unreal config change.

**Next**
- Verify the optional effects on a physical WebGPU adapter before making any of them a default.

## 2026-12-12 20:49 CET — LUMEN — NANNESTAD-EXPLORE-LIGHTING-SETTINGS

**What**
- Added a separate mobile-friendly graphics panel with independent MSAA, render scale, shadow map resolution, texture quality and vegetation. Day, golden hour, overcast and blue hour select a sun direction, exposure palette, sky fill, fog and reflection intensity.
- Lighting and exposure update without reload. GPU resource selections are applied together on reload and saved, with safe defaults and renderer-loss fallback.

**Why**
- The playable 1×1 km viewer needs separate visual and GPU cost controls without changing measured terrain, buildings or road truth.

**Result / evidence**
- All 36 build checks passed. The Chrome mobile-size fixture showed a mean pixel difference of 20.1 (0–255) after switching lighting and exposure, with an unchanged document time origin.
- The lighting is an artistic presentation, not an astronomical forecast or a hardware ray-tracing implementation.

**Changed**
- Explore renderer/lighting/UI and settings checks. No deployment to Vercel, Git push or Unreal changes.

**Next**
- Gather a physical-device performance readout for custom high-cost settings before adjusting defaults.

## 2026-12-12 20:57 CET — LUMEN — NANNESTAD-EXPLORE-NATURE-LOD

**What**
- Added near branch/leaf meshes for spruce, pine, birch and rowan, a medium 3D proxy, and distant canopy sprites. Hysteresis and one representation per source crown prevent rapid switching and double rendering. Ultra budgets up to 140 near meshes within 145 m and 650 medium meshes within 335 m. The verified CC0 conifer is reused with its original 36-instance ceiling.
- Added procedural ferns, shrubs, mossy boulders and fallen wood, only where the local mask allows, and removed the previous 1.5× blanket clamp on screen pixel density.

**Why**
- Improve the ground-scale scene while keeping appearance and inferred species separate from terrain/vegetation source claims.

**Result / evidence**
- 37 build checks passed; budget, single-tier accounting, hysteresis, real geometry depth and exact CC0 GLB decode covered. Initial mobile-size Chrome smoke showed 83 near, 576 medium, 1781 far, 11 admitted conifers, four tree variants and 62 props from a single start point. Final foliage visual test is separate from these counts.
- Trees and decoration are visual reconstructions, not surveyed species or object locations. Browser emulation does not measure performance on the owner's phone.

**Changed**
- Explore renderer/LOD models and repeatable test. No Git push, external runtime asset requests, or Vercel rollout.

**Next**
- Measure Ultra on the owner's physical phone across walking and flying to tune the frame-time budget if needed.

## 2026-12-12 21:29 CET — LUMEN — NANNESTAD-EXPLORE-WIND-AUDIO

**What**
- Added spatial gusts from the northwest and shader bending for verified 3D trees, distant canopy and grass. Wind speed and audio volume are independently adjustable and saved.
- Local Web Audio mixes wind/foliage, movement-fed footsteps, cabin engine/road noise and a drone rotor tone. Sound starts only after a deliberate click.

**Why**
- Make the navigable single-tile presentation feel less static without changing source geodata, physics, or the ability to run locally.

**Result / evidence**
- Weather regression and full viewer build passed. Chrome rendered both WebGL2 and NVIDIA WebGPU. Fixed-camera wind-on frames differed measurably from each other; still-air frames did not. Both contexts produced a measured audio signal after activation and went silent on mute.
- The wind is simulated and the sounds are synthesized. Browser audio was measured with the automated test output muted.

**Changed**
- Local viewer wind/audio, cockpit controls and regression. No third-party audio assets or external deployment.

**Next**
- Adjust spatial mix and wind strength after listening and exploring varied surfaces on physical hardware.

## 2026-12-13 08:45 CET — LUMEN — NANNESTAD-EXPLORE-DETAIL

**What**

Updated the browser fleet, trees, grass and asphalt on the local Nannestad branch based on 7859450.

**Why**

The old grass field snapped every three metres. The bus, car and tree silhouettes lost detail at street level.

**Result / evidence**

The viewer build passed including test_explore_detail.mjs. Across a diagonal cell crossing and a teleport back, 29,360 blade groups and 30,201 tuft roots kept their transforms and fade limits on a synthetic fully covered high-quality patch. In a local Node microbenchmark with constant ground and mask, 22 warm six-metre steps took about 3 ms each after caching typed arrays, previously 12–20 ms. This excludes rendering, real height sampling and first load. Desktop Chrome reached WebGL2 high in drone, car and pedestrian modes and WebGPU balanced with 70% rain using SwiftShader. Compared Teievegen, the roundabout and the bus stop. Facades and pedestrians still look simplified. No hardware FPS or Unreal result claimed.

**Changed**

apps/world-viewer explore adapter, local CC BY 4.0 models and credits, rendered tree and meadow textures, pavement material, Blender generation scripts, camera bookmark, regression and NANNESTAD.md. No new authoritative geographic records or external deployment.

**Next**

Measure hardware frame times and visible transitions on one fixed drive down Teievegen.

## 2026-12-13 10:10 CET — LUMEN — NANNESTAD-HUMANS-CC0

**What**

Built a five-person cast of European/Norwegian-appearance humans in `asset-workspace/humans/final/` with MPFB2 on CC0-only assets: hero male, young woman, older man, young man, middle-aged woman. Each has a Cycles portrait, full-body and posed renders, an unposed master `.blend`, a `standing02`-posed `.blend`, and a 2.4–3.1 MB GLB runtime export. Builder: `build_cast.py` over `nwe_human.py` (adds a refit pass that repairs MPFB's stale-rig fit, upgraded skin shader, matte alpha-clipped hair cards, cloth solidify).

**Why**

User requested free, hyper-realistic European/Norwegian human models for Nannestad. No redistributable photoreal scan source was found; CC0 MakeHuman/MPFB assets are the honest free ceiling. Strand-curve hair experiments were tested and rejected (thin, unconvincing at the hairline); matte textured cards render more reliably.

**Result / evidence**

All five built and rendered (Cycles GPU OptiX portrait + full body). GLBs validated (magic, meshes, 1 skin each, WebP textures ≤1024px). Heights 1.62–1.90 m, 42k–63k tris. Licenses verified per asset header (MakeHuman system CC0, Toigo CC0, Cortu CC0, suits CC0); CC-BY assets excluded from the final cast. Claim calibration: believable realistic game figures, not photoreal scanned humans. No viewer/Unreal integration claimed.

**Changed**

`asset-workspace/humans/` (builder, labs, final cast, manifest, README). No tracked viewer code changed.

**Next**

Import `hero_male.glb` into the web viewer walkthrough and compare scale/lighting against the world at pedestrian height.

## 2026-12-13 11:25 CET — LUMEN — NANNESTAD-CAR-FASTBACK

**What**

Built one detailed modern electric fastback procedurally in Blender (`asset-workspace/cars/build_car.py`): lofted body and glasshouse from station profiles, boolean wheel arches with trim, bounded roof-panel shell, panel shut-lines/creases, chrome beltline, B-pillars, wipers, shark-fin antenna, detailed wheels (10-spoke rims, brake discs/calipers), LED light bars, charge-port flap, diffuser, mirrors, plates/sensors, and a simple interior behind tinted glass. Iterated through 11 render cycles, working part by part from front/side/rear/detail views.

**Why**

User requested one super-detailed realistic modern car. Existing fleet cars are CC-BY vinish.dev conversions; this is an own CC0 hero asset with higher detail for close inspection.

**Result / evidence**

Cycles studio renders (front 3/4, side, rear 3/4, front detail) inspected each round; fixed roof-cap overflow, seats poking through glass, floating mirrors/arch trim, blown-out light bars, milky glass and a floating hood-seam tick. Master `modern_fastback.blend` (148 car objects, opens clean) and validated `modern_fastback.glb` (1.9 MB, 148 meshes) saved under `asset-workspace/cars/modern_fastback/` with README. Claim calibration: convincing realistic modelled car at normal viewing distances, not a scanned photoreal replica of a real vehicle.

**Changed**

`asset-workspace/cars/` (builder + outputs + README). No tracked viewer code changed.

**Next**

Place the fastback GLB in the viewer street scene next to the CC-BY fleet cars and compare scale, paint and lighting at pedestrian distance.

## 2026-12-13 12:00 CET — LUMEN — NANNESTAD-CAR-VS-REAL

**What**

User judged the procedural fastback not close to a real car. Downloaded Tesla Model 3 reference photos (Wikimedia Commons, local `asset-workspace/cars/ref/` only) and built side-by-side comparison sheets (front/side/rear). Rebuilt the car against them over v12–v18: cab-forward proportions, rear glass merged into the deck, haunch/shoulder surfacing, tucked lower-door profile, body-colour bumpers (removed slab panels), flush smoked headlights and taillight units, painted cantrails, flush handles, tread-block tires, toned rims, sky-gradient environment and asphalt floor.

**Why**

Procedural loft v1 was a generic smooth slab: long hood, rear-set cabin, drawn-on lines, slab skirts/panels. The reference pass fixes the largest silhouette and surfacing deltas measurable from photos.

**Result / evidence**

Comparison sheets `ref/compare_side6.png`, `compare_front6.png`, `compare_rear6.png` (v17) plus v18 front detail inspected. Silhouette, panel lines, lights and wheels now read as a modern EV fastback at normal distance. Remaining honest gaps: surface finish smoothness, real glass transmission, tire/rim micro-detail and paint flake — a procedural loft cannot match scanned/production assets. Final master `modern_fastback.blend` (265 car objects, opens clean) and GLB (2.9 MB, validated) saved; not committed.

**Changed**

`asset-workspace/cars/build_car.py` (v12–v18), `modern_fastback/` outputs + README, local `ref/` comparison sheets. No tracked viewer code changed.

**Next**

Decide in the viewer whether CC0 procedural realism suffices or the CC-BY fleet sedan (real-car-based) should be the close-up hero car.

## 2026-12-13 12:20 CET — LUMEN — NANNESTAD-HERO-SEDAN

**What**

User rejected the procedural car as unrealistic and asked for NVIDIA VL image analysis. No NVIDIA NIM key or local VLM was available (a local-model install was started and deleted on user instruction). Instead: direct visual comparison against Model 3 reference photos, plus rendering the detailed CC-BY executive sedan (vinish.dev) in the same studio. Delivered that model as the realistic hero car in `asset-workspace/cars/hero_sedan/`: normalized to 4.80 m, front toward −X, gradient-sky studio, four Cycles renders, master blend and re-exported GLB with embedded CC BY 4.0 copyright. License/attribution verified in parallel by a subagent against fleet CREDITS.md; procedural outputs independently verified by another subagent (GLB valid, 265 meshes).

**Why**

The lofted procedural car cannot reach production-model surfacing/glass realism; the original fleet sedan (59 materials, detailed interior/wheels) is far closer to a real car and already CC-BY-adapted in this repo.

**Result / evidence**

Studio renders inspected (front 3/4, side, rear 3/4, detail): correct orientation, plate text readable, realistic surfacing/panel gaps/wheels/interior. GLB validated (4.2 MB, 3 meshes/59 materials, `asset.copyright` present). README carries full CC BY 4.0 attribution. Procedural CC0 car retained as alternative in `modern_fastback/`. Nothing committed.

**Changed**

`asset-workspace/cars/hero_sedan/` (blend, GLB, renders, README), `build_hero_sedan.py`. No tracked viewer code changed.

**Next**

Place `hero_sedan.glb` in the viewer street at pedestrian height and check paint/lighting against the simplified fleet cars.

## 2026-12-13 12:45 CET — LUMEN — NANNESTAD-CAR-SUBAGENT-V19

**What**

Improved the procedural CC0 fastback with three parallel Blender subagents plus main-thread surfacing work, integrated into one reproducible chain (`asset-workspace/cars/build_final.py`): base surfacing v19 (fuller nose, rear haunch, hood crown, tucked lower-door profile) -> front fascia rebuilt with surface-sampled flush headlamps/DRL/projectors/intake/plate -> wheels rebuilt (turbine split-spokes, polished lip, grooved brake discs, red calipers, flush tread patches, sidewall ring) -> glasshouse trim (painted C-pillar sails, raycast-seated black window borders, cantrails) -> final 96-sample renders + GLB.

**Why**

User asked to use subagents at max parallelism to model in Blender and improve the car after the v18 comparison still read as unrealistic in details.

**Result / evidence**

Each subsystem verified from its own renders before integration; integrated v19 compared side-by-side with Model 3 photos (`ref/compare_*7.png`): lamps flush/dark, wheels detailed, glasshouse defined with painted sail, panel lines subtle. Final master blend + GLB (216 car meshes, 4.9 MB) in `modern_fastback/`. Remaining honest gaps: glass canopy still reads darker/heavier than the real car's painted pillars, surfacing banding, projector cores as faint dots, no tire lettering. The CC-BY hero sedan remains the closest to a real car at close range; this CC0 car is now credible at normal viewing distance. Nothing committed.

**Changed**

`asset-workspace/cars/build_car.py`, `build_final.py`, `final_render.py`, `improve/{front,wheels,glasshouse}/`, refreshed `modern_fastback/` outputs + README. No tracked viewer code changed.

**Next**

Render the integrated car outdoors (HDRI sky + asphalt) instead of the dark studio to judge it against the reference photos in matching light.

## 2026-12-13 11:08 CET — LUMEN — WEB-VEHICLE-PHYSICS-01

**What**

- Replaced the kinematic car model in `explore/travel.mjs` (constant accel, speed clamp, tan-steer yaw) with a renderer-neutral dynamic bicycle model in `apps/world-viewer/src/explore/vehiclePhysics.mjs`: internal state (u, v, yaw rate), slip-angle tire forces with load-sensitive cornering stiffness, post-peak falloff and a combined-slip friction ellipse per axle, longitudinal load transfer, aero/rolling resistance, DTM grade force (sampled in travel along the heading), surface table (asphalt/wet/gravel/offroad/snow μ and rolling resistance).
- Powertrain per vehicle model (`electric-fastback`, `executive-sedan`, `hot-hatchback`, `luxury-suv`): ICE torque curve, clutch launch, 7-speed automatic with shift cut/hysteresis, redline and reverse limiters, engine braking; EV torque/power limits, motor limiter and lift-off regen; driven-axle traction caps. Service brakes are per-axle capped (ABS ceiling), handbrake locks the rear axle inside the friction ellipse, ESC damps yaw-rate error against a friction-capped understeer reference, and steering lock is speed- and friction-sensitive (never demands more than ~0.72·μ·g steady lateral accel). Fixed 240 Hz substeps make runs deterministic; kinematic blend handles parking speeds and reverse.
- Body pitch/roll are now sprung-mass responses to longitudinal/lateral acceleration, added to the terrain-slope pose in `car.mjs`; brake lamps follow actual brake/regen force from the physics state.
- Mobile driving: analog steering wheel (drag sideways, springs to centre), analog gas/brake pedals (press depth = pedal value, multi-touch with one captured pointer per control), hold-to-engage handbrake button, safe-area insets and ≥44 px targets. In car mode only, the D-pad is hidden and arrow keys drive (↑/↓/←/→) instead of moving the camera; keyboard pedals/steering are ramped analog values; HUD shows gear. Reuse check: Rapier remains the ATLAS rigid-body frame prototype only (documented Float32/rebase non-invariance, not selected) and gives no tire/terrain vehicle model, so the custom bicycle model is used for this slice; no physics library is selected by this entry.

**Why**

User requested maximally realistic car physics and better mobile/browser steering than arrow keys. The previous model had no slip, gears, load transfer, grade or surface friction, and mobile had only a 46 px binary D-pad with no brake pedal.

**Result / evidence**

- FACT (Node, `test_explore_vehicle_physics.mjs` PASS): 0–100 km/h EV 4.0 s, sedan 7.5 s, hatch 7.8 s, SUV 6.6 s; braking 100–0 dry asphalt 44.9 m, wet 68.2 m, offroad 78.5 m, handbrake-only 106.2 m; steady corner and 28 m/s step-steer lateral slip bounded (β < 0.12 rad in the step test), SUV body roll > sedan; 10% grade rollback −1.4 m/s after 2 s unbraked, held at exactly 0 with brake; reverse limited and gear-labelled, same pedal brakes then drives forward; EV lift-off regen slows 20 → <16.5 m/s in 3 s; identical input sequences give byte-identical state.
- FACT: all six existing `test_explore_*.mjs` pass unchanged (including district travel/collision expectations), Vite production build passes.
- FACT (headless Chrome, SwiftShader WebGL2, `?mode=car&graphics=low`): app reaches `data-backend="WebGL2"`, loading overlay removed, DOM contains the wheel/pedals/handbrake controls, district dataset mode is `car`, HUD renders physics gear/speed (`D 0 km/t` for the default EV at standstill).
- EXPERIMENT/estimate: per-model mass, torque, gearing, μ and stiffness values are representative estimates for feel, not surveyed data for the specific GLB vehicles; no hardware frame-rate, physical-device or on-road vehicle validation is claimed.

**Changed**

- `apps/world-viewer/src/explore/vehiclePhysics.mjs` (new), `travel.mjs`, `cockpit.mjs`, `cockpit.css`, `car.mjs`, `viewer.mjs`.
- `apps/world-viewer/test_explore_vehicle_physics.mjs` (new, wired into the workspace build chain in `package.json`).
- `docs/05-worklog.md`, `docs/06-task-queue.md`. No world-truth, artifact, provenance or compiler changes; the physics module imports no three.js.

**Next**

- `WEB-VEHICLE-WET-01`: wire existing viewer rain state to the `wet-asphalt` surface (travel input override when on road) and verify wet braking distance in the browser weather preset.

## 2026-12-13 11:21 CET — LUMEN — WEB-VEHICLE-PHYSICS-02

**What**

- Replaced the axle-aggregated bicycle model with a four-wheel model in `vehiclePhysics.mjs`, following Pacejka references reviewed this session (Magic Formula shape `D·sin{C·atan[Bx−E(Bx−atan(Bx))]}`, relaxation length of order wheel radius, load-transfer/lateral-transfer formulations, Ackermann geometry): per-wheel state (spin ω with reflected driveline inertia, slip ratio κ, lateral/longitudinal tire-force states with relaxation lag 0.32/0.45 m), Magic-Formula-shaped lateral (C=2.0, E=0.85) and longitudinal (C=2.0, E=0.95) curves with load-sensitive peak μ, combined-slip ellipse per wheel, open-differential equal-torque split per driven axle (AWD torque split, EV per-axle motors), traction control on mean driven slip, latching EDL brake intervention on a single spinning driven wheel, per-wheel ABS (slip bands + wheel-deceleration feedforward), EBD demand cap, brake-pressure lag, turbo boost lag for turbo models, aero downforce distribution.
- Sprung-mass suspension: per-corner springs/dampers (ride-rate tuned per model) plus anti-roll bars give emergent heave/pitch/roll under load transfer and terrain, with per-wheel normal loads from spring/ARB deflection; Ackermann steering split (partial at speed) per front wheel.
- `travel.mjs` now samples terrain height at all four contact patches (relative to the centre) for suspension and grade; `car.mjs` poses each wheel with its own spin angle, Ackermann angle and suspension displacement, and uses physics heave/pitch/roll when present (traffic actors keep the previous look).

**Why**

User requested further development of the car physics engine based on how real car physics engines are built, including all moving parts. The v1 axle model had no wheel spin, differential, ABS/EBD/EDL behaviour, per-wheel loads, suspension travel or Ackermann geometry.

**Result / evidence**

- FACT (Node `test_explore_vehicle_physics.mjs` PASS, extended): 0–100 km/h EV 4.7 s, sedan 8.6 s, hatch 8.4 s, SUV 7.7 s; braking 100–0 dry 54.4 m (κ ≥ −0.29), wet 82.1 m (κ ≥ −0.37), offroad 93.0 m, handbrake-only 116.4 m; Ackermann inner/outer split 0.494/0.413 rad at parking lock; cruise wheel-speed deviation < 0.45 rad/s per wheel; braking load transfer front axle > 1.15× static; split-μ launch (RR ice) reaches 49% of dry 3 s speed with EDL holding the spinning wheel; 0.1 m front-axle bump gives 0.074 m heave and settles to < 0.01 m; hill rollback/hold, reverse limiter, EV regen and exact determinism retained; travel ridge test confirms per-wheel terrain drives heave in the integrated loop.
- FACT: all six pre-existing `test_explore_*.mjs` pass unchanged; Vite production build passes; headless Chrome (fresh profile, SwiftShader WebGL2, `?mode=car&graphics=low`) reaches `data-backend="WebGL2"`, loading overlay removed, HUD shows physics gear/speed. Two earlier headless attempts stalled on a stale Chrome profile lock (no JS errors in console log) and passed with a fresh `--user-data-dir`.
- EXPERIMENT/estimate: Pacejka coefficients are shape-equivalents derived from cornering stiffness and peak μ (no measured tire data); unsprung-mass/wheel-hop dynamics, tire temperature/pressure, camber/toe compliance and aligning-torque steering feedback are not modelled; split-μ, EDL and bump inputs are simulation inputs, not sensed world truth.

**Changed**

- `apps/world-viewer/src/explore/vehiclePhysics.mjs` (four-wheel model), `travel.mjs` (per-wheel terrain sampling, state sync), `car.mjs` (per-wheel pose).
- `apps/world-viewer/test_explore_vehicle_physics.mjs` (v3 ranges + Ackermann/ABS/transfer/split-μ/suspension/ridge tests).
- `docs/05-worklog.md`, `docs/06-task-queue.md`.

**Next**

- `WEB-VEHICLE-WET-01`: wire existing viewer rain state to the `wet-asphalt` surface (travel input override when on road) and verify wet braking distance in the browser weather preset.

## 2026-12-13 11:25 CET · Frank / LUMEN · NWE-FOLKELIV-20261213

- **What:** Five licensed skinned characters; denser pedestrian routes; random playable character with model-height FPV and full third person; layered procedural audio; four-wheel dynamics with wet asphalt.
- **Why:** Ship the mobile demo with richer street life and realistic runtime behavior rather than leaving new assets unused or publishing a protected preview.
- **Result / evidence:** Full world-viewer build checks passed. Chromium 390×844 executed the exact release: 256 total pedestrians (118 previously), 10 nearby, first-person skinned body hit, third-person same character, new character on reentry, 12→0 km/h with touch brake on wet asphalt, Web Audio RMS 0.0322 and two observed footfalls. Manually inspected both screenshots after correcting accidental GLB transparency. Public HTML, bundles and all five character files matched exact local SHA-256 via anonymous HTTPS with no redirects or cookies.
- **Changed:** Web viewer only (pedestrians, cockpit, sound, car integration and tests). Static release promoted only to the separate public demo; main Vercel project untouched.
- **Next:** Profile frame time on a physical Android handset, beginning with the standard Balanced profile.

## 2026-12-13 11:38 CET — LUMEN — WEB-VEHICLE-PHYSICS-03 (steering authority fix)

**What**

- User report after PHYSICS-02: steering felt extremely weird / impossible to turn. Diagnosis by reproduction in Node (physics direct + integrated `travel`): the road-wheel angle was capped by a friction term demanding ≤ ~0.72·μ·g steady lateral acceleration, giving δ ≈ 0.042 rad and ~45 m turn radius at 12 m/s on full lock — the rack felt dead at road speeds even though the underlying tire/yaw model turned correctly.
- Replaced the limit with a speed-sensitive geometric lock (EPS-style, exp(-u/13)) plus a much higher friction ceiling (1.6·μ·g equivalent): tires now saturate naturally at full lock and ESC (gain/clamp slightly raised) bounds yaw/slip. Rack lag raised (10→14/s, rate 2.4→3.2 rad/s) and keyboard steer ramp raised (3.4→5/s) to cut perceived delay.
- Handbrake test scenario changed to a realistic 0.5 s pulse (holding full lock + handbrake indefinitely spins the car, β≈69° in probe — physically expected, now documented in the test).

**Why**

A stability-oriented steering cap must not remove steering authority at town/road speeds; real cars let the tires saturate and use ESC/TCS to bound the result.

**Result / evidence**

- FACT (probes + extended `test_explore_vehicle_physics.mjs` PASS): sedan at 12 m/s full lock δ=0.185 rad, yaw rate 0.56 rad/s (≈25 m radius, was ~45 m); at 20 m/s βmax 0.091, at 28 m/s βmax 0.092 with ESC active and bounded yaw; lane-change pulse returns to straight; new regression guards assert steering authority (δ>0.15, r>0.45 at 12 m/s) and a travel-level junction turn (>0.9 rad yaw in 2 s from ~6 m/s, assist off).
- FACT: district/explore tests pass; Vite build passes; headless Chrome WebGL2 car mode ready (physics HUD `D 0 km/t`) on the reused profile (fresh-profile first runs intermittently exceed the virtual-time budget in this environment).
- LIMITATION: no human-in-the-loop feel assessment is claimed; junction behaviour on real NVDB geometry with the road assist on still depends on approach speed (radius is physics, not a script).

**Changed**

- `apps/world-viewer/src/explore/vehiclePhysics.mjs` (steering limit, rack rates, ESC gain/clamp), `cockpit.mjs` (keyboard steer ramp), `test_explore_vehicle_physics.mjs` (authority + junction guards, drift pulse scenario).
- `docs/05-worklog.md`, `docs/06-task-queue.md`.

**Next**

- `WEB-VEHICLE-WET-01`: wire existing viewer rain state to the `wet-asphalt` surface (travel input override when on road) and verify wet braking distance in the browser weather preset.


## 2026-12-13 12:38 CET · Frank / LUMEN · NWE-BILFYSIKK-20261213

- **What:** Fast 60 Hz spilltakt (240 Hz delsteg for dekk), retningsriktig ABS i revers, sveipede kontakter med glid og dempet sprett, inkl. bil og buss i trafikken.
- **Why:** Samme input ved ulike skjermfrekvenser skal gi samme spor, ABS skal fungere i revers, og treff skal ikke bare nullstille fart eller slippe gjennom trafikken.
- **Result / evidence:** Lokal fysikksuite og full produksjonsbuild bestod. Identiske simuleringsspor ved 30/60/90/120/144 Hz og ujevne bilder; kontrollert tørr/våt reversbrems, tynn vegg, skråtreff og trafikk. Chromium 390×844: mobilpedaler 14 km/t til 0, gangmodus og lyd, 270 vellykkede HTTP-kall og ingen appfeil. Kolliderte objekter er fortsatt enkle fotavtrykk, og NPC-er følger ruter.
- **Changed:** Seks avgrensede kilde-/testfiler. Patch og logger i lokal leveranse. Ingen commit, push eller deploy.
- **Next:** Ta patchen inn i PR når basis for Nannestad-webvisningen ligger i Git.

## 2026-12-13 13:02 CET · LUMEN · WEB-TRAVEL-04

- **What** — Added continuous asphalt grip and world-axis player momentum, braking and wall sliding to Explore.
- **Why** — Rain already reached travel locally but switched traction abruptly. Walking changed velocity instantly and a blocked step cancelled lateral motion.
- **Result / evidence** — Local test_explore_vehicle_physics.mjs passed. Sedan stops from 20 m/s at 0/50/100% rain measured 29.98/35.34/43.17 m in simulation. Running stops from 4.6 m/s measured 1.28/1.73 m dry/wet. Dry stopping matched at 30 and 144 Hz. Wall clearance and mode reset passed. Vite built with chunk warnings. Headless Chromium WebGL2 loaded walk and wet car at 50% rain before the final wall tangent adjustment. No real-world calibration or subjective assessment. Explore sources were already untracked, so this evidence applies to the local workspace only.
- **Changed** — Explore travel.mjs, vehiclePhysics.mjs, test_explore_vehicle_physics.mjs and task queue.
- **Next** — WEB-TRAVEL-05: share accumulated ground wetness with both controllers during drying.

## 2026-12-13 13:25 CET · LUMEN · WEB-TRAVEL-05

- **What** — Moved wetting and drying into travel ticks and connected ground shading, traction, tire sound and foot spray. Shared stride timing across walking, running and audio.
- **Why** — Grip recovered immediately while roads looked wet. Frame-based motion and a separate sound counter drifted apart.
- **Result / evidence** — Vehicle physics, weather, soundscape and pedestrian tests passed locally, including 30/144 Hz trace equality and five running rigs. Vite built with chunk warnings. Headless Chromium WebGL2 recorded five footfalls, audio level 0.0101 and wetness 0.8816 after rain went to zero. No listening assessment. Wetness is global and simulated. Changes depend on the existing untracked Explore workspace.
- **Changed** — Explore travel, gait, rain, viewer, pedestrians, personMotion, weather-state, weather-audio, soundscape, four regression files and task queue.
- **Next** — WEB-TRAVEL-06: align lateral and reverse foot motion with actual velocity independently of camera yaw.

## 2026-12-13 13:30 CET · LUMEN · WEB-CAST-03

- **What** — Used Blender MCP with separate background Blender instances to refine five CC0 characters. Saved packed portrait scenes, hair fibres, renders and skinned GLBs. Connected pore detail and material changes to Explore.
- **Why** — Angular hair and lost skin detail were apparent at portrait scale.
- **Result / evidence** — Inspected five Cycles portraits and a local Chromium WebGL2 third-person capture at the school (hero_male, 10 visible pedestrians). Vite built with chunk warnings. Pedestrian tests verified SHA-256, triangle counts, 2K skin, rigs and walking/running/seated poses. GLBs total about 17 MiB. No performance or photorealism claim. Hair fibres are static in the Blender portraits only. Work depends on untracked local source assets.
- **Changed** — tools/visual-data/{refine_cast,cast_skin}.py, asset-workspace/humans/portrait-v3, viewer pedestrian assets, material loader, checksums, regression and queue.
- **Next** — WEB-CAST-04: refine corneal reflections and lid contact in matched WebUI close-ups.

## 2026-12-13 13:37 CET · LUMEN · WEB-NANNESTAD-13

- **What**. Utvidet lys, asfalt og vegetasjon i nettvisningen. Tilpasset skolen og Torget etter foto. Lagt til parkerte biler, oppdatert personbevegelser og skrevet nye prosjektinstrukser.
- **Why**. Gatebildene viste flate skygger, ensartede vinduer, svak bakkekontakt og tomme parkeringsområder.
- **Result / evidence**. Nettbygget og testene bestod. Chrome viste sju steder i WebGL2 og regn i WebGPU. Bytte mellom drone, bil og gange ble prøvd. Testen kontrollerte 370 anslåtte plasser, 197 bilhindringer og kobling til terrengdata. Det foreligger ingen måling av bildefrekvens på fysisk enhet eller bevis for fotorealistisk samsvar.
- **Changed**. AGENTS.md, NANNESTAD.md, apps/world-viewer, engine/world/nannestad, tools/visual-data og Blender-modellen av skolen.
- **Next**. Kalibrer kameraet ved Smedstuvegen 2 mot skolefotoet og mål avvik i gesimser, vindusakser og gangveikanter.

## 2026-12-13 13:57 CET · LUMEN · WEB-CAST-05

- **What** — Built Eirik in a separate empty Blender background scene via Blender MCP using newly authored mesh sections, a 15-bone rig and synthetic orthographic references. Made him the initial walking character. Retained the earlier five background characters and added portrait and selection controls.
- **Why** — User requested a fresh model after the prior cast fell short in close-up.
- **Result / evidence** — Packed Blender file reopened with all three images embedded. GLB has 197420 triangles, 8082856 bytes and one 4K atlas. SHA-256 2b8cb20eb85fd144328456ec69ae2625cc3a47614f63dda6281be18da523d680. Pedestrian regression and Vite build passed with a bundle warning. Inspected Cycles portraits and local Chromium WebGL2 captures at the school. Corrected false normal maps on export. Static facial expression, individual beard curves only in Blender. No measured frame budget or photorealism claim. Local untracked authoring and Explore workspace only.
- **Changed** — tools/visual-data/eirik.py, asset-workspace/humans/eirik, viewer assets, player rig adapter, camera and controls, pedestrian regression, credits, earlier face_cast.py and task queue.
- **Next** — Add eyelid deformation and blink timing to Eirik.

## 2026-12-13 — Bus stops at Nannestad sykehjem built from Street View reference

- **What** — Rebuilt both Preståsvegen shelters (quays 6270/6271) as a reproducible Blender asset: dark frame, barrel roof, glass back with 0.9/1.5 m bands, poster lightbox in the downstream end, seat-only bench, concrete pad, bin. No sign pole in the asset (NVDB 512 is rendered by the sign layer; no pole stands by either shelter in the panoramas).
- **Why** — User asked to build the Nannestad bus stop from as many reference images as possible, with exact camera points. Four sub-agents mapped OSM/NSR/NVDB stops, hunted Commons/Finn references and inventoried the existing blank-sign BusShelter.glb; Street View in the real browser then supplied direct aug-2026 photos of both shelters.
- **Result / evidence** — `tools/visual-data/build_bus_shelter.py` runs headless in Blender 4.5.17; GLB SHA-256 4d225046… (400348 bytes, 8 nodes, Glass BLEND alpha 0.20). Cycles QA renders (front/SW three-quarter/interior) in a separate Blender scene; school scene untouched. `npm run build:world-viewer` passed; Chrome captures at `?place=holdeplass&graphics=high` and `rain=70&renderer=webgl2` show both shelters facing the road with pads behind the cycle paths. Length 4.80 m and centre offset (+3.4 m from the OSM node) are estimates, not surveyed geometry — see docs/bussholdeplass-sykehjemmet.md for pano IDs, camera points and headings.
- **Changed** — tools/visual-data/build_bus_shelter.py, asset-workspace/Nannestad-Bussholdeplass.blend, apps/world-viewer/public/assets/landmarks/BusShelter.glb, apps/world-viewer/src/explore/traffic.mjs (pad offset, glass shadow), docs/bussholdeplass-sykehjemmet.md, NANNESTAD.md.
- **Next** — Verify shelter centre/length by site measurement if access allows; check NVDB 512 pole position separately from Street View panos listed in the doc.

## 2026-12-13 — New skill: nwe-site-reference

- **What** — Added `.agents/skills/nwe-site-reference/SKILL.md`: the full reference-hunt procedure behind the sykehjem bus-shelter build (coordinate decoding, OSM/NSR/NVDB triangulation, systematic photo hunt incl. negatives, Street View in the real browser with pano IDs/headings, angular-size measurement, standards, Blender/viewer QA angles, per-object evidence doc). Hooked it into `nwe-project-start` step 6 so modelling tasks load it before building.
- **Result / evidence** — `python scripts/validate_agent_skills.py` PASS (23 skills); skill loads by id `nwe-site-reference` and is now in the available-skills catalog.
- **Changed** — .agents/skills/nwe-site-reference/SKILL.md, .agents/skills/nwe-project-start/SKILL.md, docs/05-worklog.md, docs/06-task-queue.md.
- **Next** — Apply on the next Blender/viewer modelling task and tighten from any gaps found.

## 2026-12-13 — REMA 1000 Nannestad and Nannestad Torg bus shelter built

- **What** — Built both objects following nwe-site-reference with parallel sub-agents (registry, photo hunts, savants) plus main-agent Street View. REMA 1000 (Ekervegen 2A) sits in the ground floor of block osm:way:413990963 facing SOUTH (photo/Mapillary/Street View falsified the east-facade assumption); whole block remodelled from the registered footprint. Torg quay-1 shelter is the blue-tile service building (way 668694968, 24.8x6.6 m canopy footprint, hall in northern 2/3, open bike-rack south end).
- **Result / evidence** — build_rema_nannestad.py -> rema_nannestad.glb (sha256 56437620..., replaces generic block GLB under same studies key/anchor/datum, x_axis_en [0.9659,-0.2588]); build_torg_service_building.py -> nannestad_torg_quay1.glb (sha256 85edccc2..., new studies key osm:way:668694968). Axes note: azimuth pairs (15deg,105deg) are left-handed in plan — models built in right-handed (+X=105deg,+Y=15deg) frames to avoid mirroring. Viewer merge crash fixed by ensure_uv() on custom meshes (prisms/barrel/gables/text). Cycles QA from Street View angles both objects; Chrome ?place=rema and ?place=torgshelter (new presets) confirm orientation/no mirroring and SHA checks. Build + full regressions passed.
- **Changed** — tools/visual-data/build_rema_nannestad.py, build_torg_service_building.py, asset-workspace/Nannestad-REMA.blend, Nannestad-Torgshelter.blend, landmarks/rema_nannestad.glb, nannestad_torg_quay1.glb, engine/world/nannestad/studies.json, landmarks.json (rema/torgshelter presets), docs/bussholdeplass-nannestad-torg.md, NANNESTAD.md.
- **Next** — Site-measure REMA eaves height and torg datum/opening positions; confirm torg west facade from a close photo.

## 2026-12-13 — Savant approval rounds for REMA + torg shelter

- **What** — Blender-savant sub-agent reviewed both models adversarially against Street View/Mapillary/photo references with QA renders served per-object. Round 1: both NOT APPROVED (floating north windows/delivery door/terrace/west windows on REMA; buried entrance/small window/WC liner on torg). All KRITISK/STØRRE fixes executed (geometry on registered footprint segments, entrance niche + jambs, tile-grid grout, banner/postbox, sign corrections: wordmark to brown wall z4.35 with red outline layer, tower sign to east face horizontal, west-bay vertical kept). Round 2: REMA still not approved (SW long wall windows missing) — fixed with segment-centred pairs; torg approved with minor notes (PA326 liner split). Round 3: both GODKJENT MED MINDRE ANMERKNINGER; remaining items documentation/estimate-level only (heights, rhythms, west facade, H1).
- **Result / evidence** — Final GLB SHA-256 rema 16b9337b..., torg ba9f6adb...; new QA renders rema7-sw, rema6-north, torg5-ne, torg5-interior_lit; build + regressions passed; Chrome ?place=rema / ?place=torgshelter confirm parking, containers, signs, apron, bike racks, donut seats in viewer.
- **Changed** — both build scripts (geometry fixes), both GLBs/.blends, studies.json hashes, docs/bussholdeplass-nannestad-torg.md, docs/05-worklog.md.
- **Next** — Site measurements as before; no further modelling blockers from savant.

## 2026-12-13 — REMA/torg corrections: parking, containers, signs, terrain datum

- **What** — User flagged missing asphalt/seating/bike racks at torg shelter and, for REMA, missing parking and waste containers plus wrong REMA 1000 lettering and broader facade errors from the SW Street View (`uJphiiqK…`). DTM heights decoded from the `.nwehgt` grid: REMA datum sits 0.2-0.5 m below terrain at corners, parking area +0.05..+0.34; torg centre terrain 194.84 vs datum 194.3 (+0.54).
- **Result / evidence** — REMA: raised forecourt parking slab (top z=+0.22) with bay markings, plant crates, corner waste containers + rear dumpsters; paired narrow south/west windows; thin fascia; wordmark moved to brown wall (blue face + red outline layer); tower rebuilt as white corner tower with horizontal REMA/1000 + 7-23 signs on its EAST face (pano `1lDOUDLp…` heading 278); vertical bottom-to-top sign kept on west bay; terrace rail moved to west end. Torg: datum 194.3 -> 194.84, thickened apron/paving/play-mat slabs, 12 bicycle hoops, donut seats + picnic table + hopscotch tiles (SV aUew.../EbMi...). New SHAs rema d79113db..., torg a513aefb...; build + regressions passed; Cycles QA from SW/E/SE angles matches SV; Chrome ?place=rema and ?place=torgshelter confirm parking, containers, signs and orientation in viewer.
- **Changed** — tools/visual-data/build_rema_nannestad.py, build_torg_service_building.py, both GLBs + .blends, engine/world/nannestad/studies.json (hashes + torg datum), docs/bussholdeplass-nannestad-torg.md, docs/05-worklog.md.
- **Next** — Site-measure REMA eaves height and torg opening positions; red play mat may sit partly below viewer terrain at SW corner.

## 2026-12-13 15:53 CET — LUMEN — WEB-PEOPLE-PHYSICS-01

**What**

- Gangbevegelsen på de skinnede CC0-figurene (`personMotion.mjs`) målt på ekte rigg før endring: hendene svingte bare 0,19 m med nesten stive albuer (høydevariasjon 0,02 m) og konstant skulderrull — derfor robotinntrykket. Nå: skuldersving 0,28→0,68 rad (mot­sving mot samme sides bein, målt), albuefleksjon som topper når armen bærer fram (fleksjonsledd 0,38·varElbow), redusert konst­ant skulderrull (0,57→0,22 rad), overkropp med stegpulse (+0,02·cos2φ), større rotasjon (−0,13·twist) og hode­motrulling, bein­rull som varierer med stegfasen, fottrilling med fortegns­riktig hælstrike (tå opp) og tåavspark (plantarfleksjon), lavere bob-amplitude, pust/vekt­skifte i ro, og deterministisk per-person variasjon (svingamplitude, albue, lean, bob) via `variation`-parameteren i `makeMotion`.
- Ny renderer-nøytral verlet-ragdoll (`peoplePhysics.mjs`, 17 partikler, beinkonstraints målt fra utgangsposen, bakkekontakt med friksjon, 240 Hz substeps). `personMotion.ragdollPose()` orienterer beinene etter partikkelretningene (verdens­ramme-delta som i `grip()`), og `pedestrians.mjs` utløser ragdoll ved bilkontakt (spillerbil eller trafikkbiler via `traffic.contacts()`), med kastimpuls fra bilhastigheten, og lar figuren reise seg med rotblending tilbake til gangbanen når den har lagt seg til ro. Viewer sender spiller­tilstand og bilkontakter inn i `stepCrowd`.

**Why**

Bruker: «Forbedre fysikken, rag-doll og generelt personer. De ser ut som roboter.» Parallelt arbeid har allerede koblet våt asfalt i `travel.mjs` (setRain/wetness), så den delen trengtes ikke å gjøres på nytt.

**Result / evidence**

- FACT (målt på hero_male-riggen i Node, før→etter): håndsving 0,19→0,37 m (sentrert), albuehøyde-variasjon 0,02→0,07 m, tå−ankle ved hælstrike −0,060→+0,007 m og ved tåavspark +0,029→−0,093 m.
- FACT: `test_explore_people_physics.mjs` PASS (ny, i byggelisten): ren ragdoll legger seg til ro med beinlengdefeil <5 % og ingen bakke­penetrasjon, impuls kaster kroppen >0,9 m med heving og fall, deterministisk; rigg-testene over + ragdollPose på ekte rigg (hodet faller >0,25 m og forskyves sideveis). Eksisterende `test_explore_pedestrians.mjs` PASS uendret (5 GLB-er, gang/løp/sitte).
- FACT: Vite-bygg PASS. Skjermbilder (headless Chrome SwiftShader, gjenbrukt profil) `?place=holdeplass&rain=70` og `?mode=walk&place=holdeplass`: scenen rendrer uten JS-feil i konsollen og ingen ødelagte/oppblåste figurer i bildet; ingen person var nær nok kameraet til å bedømme gangen visuelt — gang­kvalitet er derfor bevist tallmessig på riggen, ikke visuelt. Ragdoll-utløsning ved påkjørsel er ikke kjørt visuelt (krever kjøring mot en fotgjenger); den er bevist via partikkel-/rigg-testene over.
- ASSUMPTION: albue-/skulderparametrene er skjønns­messige gang­verdier, ikke målt biomekanikk fra referanseopptak; ragdoll har ingen leddbegrensninger (stive ledd kan overbøyes i ekstreme fall).

**Changed**

- `apps/world-viewer/src/explore/personMotion.mjs` (gang + variasjon + anchors/ragdollPose), `peoplePhysics.mjs` (ny), `pedestrians.mjs` (variasjon per slot, ragdoll-tilstand i crowd), `viewer.mjs` (spiller/biler inn i stepCrowd).
- `apps/world-viewer/test_explore_people_physics.mjs` (ny, i byggelisten), `docs/05-worklog.md`, `docs/06-task-queue.md`.

**Next**

- Kjør en bevisst påkjørsel mot en fotgjenger i nettleseren (bilmodus, gangbane-kryssing) og ta bilde før/etter for å verifisere ragdoll-avspilling og reising visuelt, jf. `apps/world-viewer/AGENTS.md`.

## 2026-12-13 — Savant independent rebuild + approval (REMA + torg shelter)

- **What** — Independent savant re-review of REMA 1000 Nannestad and the Nannestad Torg quay-1 service building: own Street View captures in the real browser (panos wmQNtCmk…/uJphiiqK…/1lDOUDLp…/aUewYLYL…/EbMi5Uav… + wsgNfCgw…), OSM API + REMA.no + Commons checks, headless rebuilds, and Cycles QA renders from exact pano cameras (UTM→model coords). School scene untouched; no live-Blender save.
- **Why** — Main agent delegated full research/build/approve authority; verdicts had to be evidence-backed, with fixes executed by the savant, not proposed.
- **Result / evidence** — Exact-pano renders: REMA wmQN/uJph/1lDOU and torg aUew/EbMi/wsgN in /tmp/opencode/savant-r2_*.png. Both objects GODKJENT MED MINDRE ANMERKNINGER; no blocking deviations remain. Fixes: REMA east wing now continuous balcony galleries + pale balcony doors (was isolated boxes), one east garage door north of the SKANN & BETAL banner, waste bins triangulated to the SE parking island (absent in wmQN…, central in uJph…), A-board actually modelled, glass entrance doors, terrace pulled to fascia line; torg donut seats + red mat moved from SW to the EAST/SE apron and picnic table north of the canopy — both triangulated from two-pano bearings with exact UTM positions (old SW picnic/donut spots were 10–41° off in bearing); canopy posts out to ±3.15 m in darker steel, missing grout around east-wall openings added, grey entrance leaf. GLB node rotations baked (Signs group carried a 90° node rotation). studies anchors/datum unchanged. GLB export is not byte-deterministic (same size, tiny float diffs per rebuild) — hashes recorded from the final build: rema_nannestad.glb c4afd45d… (5453656 B), nannestad_torg_quay1.glb b431f4c4… (1459092 B).
- **Changed** — tools/visual-data/build_rema_nannestad.py, tools/visual-data/build_torg_service_building.py, asset-workspace/Nannestad-REMA.blend, asset-workspace/Nannestad-Torgshelter.blend, apps/world-viewer/public/assets/landmarks/rema_nannestad.glb, nannestad_torg_quay1.glb, engine/world/nannestad/studies.json (hashes only), docs/bussholdeplass-nannestad-torg.md (hashes + savant verdict section), docs/05-worklog.md.
- **Next** — Site measurements (REMA eaves height, torg openings/post spacing/donut+table positions, west facade photo); re-measure GLB SHA after any future rebuild (export non-deterministic).

## 2026-12-13 — KIWI Nannestad rebuilt (2025 renovation) by savant, approved

- **What** — Full rebuild of KIWI Nannestad (Teie Gården) in Blender headless per `tools/visual-data/build_kiwi_nannestad.py` (new), 2025-renovation state: two registered retail wings (1006508940 + 617695492) in right-handed local (u=az120.85°, v=az30.92°) axes, text-geometry signs (KIWI/mini pris/7-23 front + east, TEIE-GAARDEN west), timber band + solid timber section with abstract arrow poster, Storefront_glass/Entrance_door_glass thin-box glass with frosted dot rows, parking plate exported to GLB, SW-wing east wall roller shutter + timber doors (from own SV h40 reopen). Master `asset-workspace/Nannestad-KIWI-2025.blend`; old `Nannestad-KIWI.blend` untouched. `studies.json` key `osm:way:1006508940`: only sha256 + `x_axis_en=[0.8585,-0.5128]` changed (anchor/datum/`also` kept). Evidence doc `docs/kiwi-nannestad.md`.
- **Why** — Existing GLB was EN-aligned (`x_axis_en=[1,0]`, wrong axes), PNG-plan signs, no parking exported, interior product clutter; main agent delegated verify+build+approve fully.
- **Result / evidence** — Own verification: footprints recomputed from compiled artifact 678c5960… (≤0.02 m vs supplied (u,v)); OSM node/ways via API XML; old GLB parsed (124 nodes → entrance u≈25.6, roof units converted); Google SV pano `PdF0_ijIx2qO4jY4LcjuCw` reopened in real Chrome (h40/h85/h345), Finn 475524068 img16 + user/EUB photos re-read. 4 Cycles-QA rounds in /tmp/opencode/kiwi_qa_*.png (+wide pano, wingeast): fixed black entrance void (portal + lighter GlassDoor), removed sign backing plates/enlarged letters, removed west planter standing in HC bay, HC symbol z-fight, lightened timber (deviation from brief value, documented), added wing-east panel seams. GLB parsed: 13 identity nodes, all UVs, 0 textures. `npm run build:world-viewer` PASS (dist GLB sha matches). GLB sha256 `da86a08f10b4e03bb0c22fae831dceff799622523e54cd2cdd10ba1076f56562` (2812276 B), blend sha256 `00e5a493…` (3429216 B). Verdicts in doc: whole/sides/parking/signs GODKJENT (sides+parking with minor notes; no north/rear photo — delivery is [anslag]).
- **Changed** — `tools/visual-data/build_kiwi_nannestad.py` (new), `asset-workspace/Nannestad-KIWI-2025.blend` (new), `apps/world-viewer/public/assets/landmarks/kiwi_nannestad.glb` (rebuilt), `engine/world/nannestad/studies.json` (kiwi sha + x_axis_en only), `docs/kiwi-nannestad.md` (new), `docs/05-worklog.md`. No viewer code changes; old kiwi blend untouched.
- **Next** — Viewer visual check (no `?place=kiwi` preset yet; add preset + WebGPU/WebGL2 shots from SV/Finn angles, sink/float vs DTM), site photo of north/rear delivery + east roofline, trehus-øy identification, re-hash GLB after any rebuild (export not byte-deterministic).

## 2026-12-13 — Teiealleen 8/10/12/14 built (savant)

- **What** — Built all four Teiealleen apartment buildings in Blender headless (`tools/visual-data/build_teiealleen_housing.py`, one script, four builds): no.8 = osm:way:617695499 (dark timber, frosted individual balconies), no.10 = 1006509993 (dark), no.12 = 1006509779 (light timber, continuous glass galleries, blank plaster gable with "12" entrance), no.14 = 1006509696 (brown timber, glass balconies). Registered footprints as prisms (levels=4 [R]), edge-based facade dressing, text-geometry house numbers. Replaces generic `nannestad_b<way>.glb` on the existing studies keys (anchors/datum kept; file/sha/x_axis_en updated per building, az 38.5/38.8/46.5/24.0). Masters `asset-workspace/Nannestad-Teiealleen{8,10,12,14}.blend`, GLBs `teiealleen_{8,10,12,14}.glb`. Doc: `docs/teiealleen-8-10-12-14.md`.
- **Why** — User: "Bygg teiealleen 8,10,12 & 14." OSM ways carry no addr tags; mapping derived own-hand: addr2osm nodes + Google place geocodes TM-converted and matched to compiled footprints (NE→SW order 617695499/1006509993/1006509779/1006509696, all SE of the street), confirmed by Finn 475524068 "12" entrance photos and own Street View reopen captures (panos fE5ZNwLo…, 96Mkq7b1…, xw6VgEGS…, i2GlD9C9…, sep 2023).
- **Result / evidence** — 3 build rounds; Cycles QA (gate/bakside/luft/gavler per building) in `asset-workspace/qa-teie/` (repo workspace due to /tmp quota): penthouse slabs shrunk, floor bands toned down on dark facades, no.12 entrance moved from footprint vertex to flat west gable, no.12 gable windows removed (blank plaster in Finn). GLBs parsed: 8–9 identity nodes, all UVs, 0 textures. `npm run build:world-viewer` PASS, staged sha match. SHAs: 8 `5aa6f923…`, 10 `208c5944…`, 12 `ca396a83…`, 14 `d9405535…`. Verdicts: 12 GODKJENT; 8/10/14 GODKJENT MED MINDRE ANMERKNINGER (rear facades [anslag] mirrored dressing — only no.12 rear has photo evidence).
- **Changed** — `tools/visual-data/build_teiealleen_housing.py` (new), 4× `asset-workspace/Nannestad-Teiealleen*.blend` (new), 4× `apps/world-viewer/public/assets/landmarks/teiealleen_*.glb` (new), `engine/world/nannestad/studies.json` (4 entries: file/sha/x_axis_en), `docs/teiealleen-8-10-12-14.md` (new), `docs/05-worklog.md`, QA renders+script under `asset-workspace/qa-teie/` (untracked workspace). No viewer code changes.
- **Next** — Viewer visual check (no ?place= presets yet; WebGPU/WebGL2 + sink/float vs per-building datum), courtyard-side photos for 8/10/14 rears, Kartverket matrikkel confirmation of the address→way mapping, site heights (eaves 11.85 m is [anslag]).

## 2026-12-13 18:31 CET · LUMEN · WEB-SMEDSTUVEGEN-14

- **What**. Tilpasset fotovinkel med 13 punkter, revidert skolefløy i Blender, kantstein, sluk, lys og separat veifuktighet.
- **Why**. Den gamle kameravinkelen skjulte avvik ved fortauet. Klar himmel var fortsatt synlig ved overskyet vær.
- **Result / evidence**. 2,86 piksler gjennomsnittlig tilpasningsfeil i 640 × 427. Chrome gjenga WebGL2 og WebGPU ved 72 prosent veifuktighet uten regn. Nettbygget bestod etter rettelse av maske ved enden av fortauet.
- **Changed**. Nettvisning, landemerkekamera, Blender-studie og verktøy i tools/visual-data. Se NANNESTAD.md.
- **Next**. Kontroller inngang, tak og vindusakser mot en annen vinkel som ikke inngikk i kameratilpasningen.

## 2026-12-13 18:42 CET · LUMEN · WEB-TORG-15

- **What**. Bygget hovedinngangen på Nannestad Torg i Blender 4.5.17. Tilpasset belegg, kollisjon, busker og vestre trafikkøy.
- **Why**. Den gamle modellen hadde gul inngangsfasade og butikkhyller i døra. En midtre NVDB-referanse ga hevet kantstein gjennom gangfeltet.
- **Result / evidence**. Arbeidstre på 7859450. Nettbygget og TORG_ENTRANCE_AND_REFUGE_PASS bestod. Chrome viste inngangen i WebGL2 høy og WebGPU balansert. WebGPU høy ble avbrutt før bilde. WebGL2 viste også åpningen i gangfeltet. Ingen ytelsesmåling eller ny oppmåling. GLB SHA-256 2946e172312c61a2dfce4bff2c68bb10c116d875ba4e30fdff69788640cdc327.
- **Changed**. build_torg_entry.py, Blender- og GLB-modell, nettvisning, kameravalg, distriktstest, NANNESTAD.md og oppgavekø.
- **Next**. Kontroller og rett høydeovergangen fra plattform til fortau ved holdeplassen Nannestad Torg.

## 2026-12-13 20:47 CET — LUMEN — WEB-VEHICLE-PHYSICS-04 (advanced systems)

**What**

- Research this round (Wikipedia/Pacejka lineage): camber angle & camber thrust, caster trail + pneumatic trail (~30 mm starting point), double-wishbone/SLA camber gain in jounce and roll, weight-transfer load sensitivity. Kontinuerlig våthed (`roadConditions`) var allerede på plass fra parallelt arbeid og ble ikke duplisert.
- Dekk/fjæring: per-hjul camber (statisk −0,018 rad + reise-gain −0,35…−0,6 rad/m etter modell + rullkompensasjon 0,3·φ + caster-gevinst i sving) med camber thrust uten relaksasjonslag (forsknings­støttet), bump steer fra frontens gjennomsnitts­vandring, dekk-enveloping (relEff lag over ~0,18 m rulleavstand) på terrenghøyder per hjul.
- Styring: aligning torque (caster+pneumatisk trail 0,065 m × FyF, scrub-radius × FxF) som torsjons­komplians-feedback på mål­vinkelen (K≈22000 Nm/rad, tak ±0,02 rad) — selv­sentrering uten å ofre ratt­myndighet.
- ESC via ekte hjulbrems: momentet omgjøres til bremse­moment på ett hjul (front-ytter ved overstyring, bak-inner ved understyring) i stedet for et rent momenttilskudd; motor­kutt beholdt.
- LSD (viskøs): moment­overføring fra raskere til saktere drivhjul per aksel, kappet (hatch 260 Nm per rad/s, maks 1400 Nm; SUV 160/1000; sedan/EV åpen).
- Temperaturer: dekktemperatur per hjul (slip + rulle­fleksjons­varme, kjøling mot omgivelse; gripefaktor 0,80 kald → 1,08 ved ~115 °C → fall ved overoppheting) og bremseskive­temperatur per hjul med fade over ~520 °C (servicebrems; håndbrems upåvirket).

**Why**

Bruker: «Jobb grundigere med bilfysikken. Den skal være avansert, finn inspirasjon fra andre kilder.» Etter styrings­fiksen (PHYSICS-03) var dekkets camber/temperatur, styrings­tilbakekobling, ESC-aktuering og differensial­type de største gjenstående forenklingene.

**Result / evidence**

- FACT (prober på repo-modulen): sving ved 14 m/s gir ytre forhjul camber −0,048 rad vs indre +0,008 rad (SLA-tegn riktig), aligning torque −424 Nm (selv­sentrende, δ droppet 0,132→0,114 mot taket); trappestyring ved 28 m/s bruker ESC-bremse på bak-inner (hjul 3) i understyrings­fasen og front-ytter (hjul 0) i overstyrings­fasen, βmaks 0,076; split-μ (venstre forhjul is) hatch-akselerasjon 4,5 m/s etter 3 s med LSD vs 2,5 uten (1,8×); dekk varmes 42→70 °C på 60 s landeveiskjøring, bremsing 100–0 med 95 °C-dekk 51,6 m vs 60,2 m med 25 °C; fade ved 650 °C-skiver 54,4 m vs 51,6 m ferske (varme dekk isolert); bump-steer ±0,006 rad ved 10 cm steg med enveloping som setter seg til 0,100 m.
- FACT: `test_explore_vehicle_physics.mjs` PASS inkludert nye avanserte påstander (camber-tegn, droop, ESC-hjul, LSD-forhold, varm/kald bremsing, fade, bump steer/enveloping) og upåvirkede 0–100/bremserekkevidder (EV 4,8 / sedan 8,7 / hatch 8,5 / SUV 7,7 s; tørr bremsing 56,8 m); `test_explore_district` og `test_explore_pedestrians` PASS; Vite-bygg PASS.
- FACT: headless Chrome-skjermbilde `?mode=car&place=teievegen&graphics=low&renderer=webgl2` (SwiftShader): scenen rendrer i bilmodus med HUD «D 0 km/t», førerfigur i bilen synlig, ingen konsollfeil utover WebGL-skjerm­driverstøy. Stillbildet beviser ikke dynamikk — tallprobe­ne over er dynamikk­beviset.
- ASSUMPTION: camber-/temperatur-/LSD-koeffisienter er representative startverdier (ingen målt dekk- eller kjøretøydata for disse GLB-klassene); /tmp er nesten full (16G tmpfs, annen prosess­data) — profiler/bilder ble flyttet til ~/.cache/opencode og probeskript i workspace som ble slettet etterpå.

**Changed**

- `apps/world-viewer/src/explore/vehiclePhysics.mjs` (camber/bump steer/enveloping, aligning feedback, ESC-hjulbrems, LSD, dekk-/bremsetemperatur) og modell­parametere (lsd/camberGain per bil).
- `apps/world-viewer/test_explore_vehicle_physics.mjs` (avanserte påstander), `docs/05-worklog.md`, `docs/06-task-queue.md`.

**Next**

- Måloppfølging: kjør samme trappestyring/bremsesegmenter på vått underlag med wetness-sweep (0→1) i nettleseren og sammenlign stopplengder mot fysikk­testene, så våt­modellen er verifisert i målmotoren — eller, hvis kjørefølelsen skal prioriteres først, finjuster ESC-inngrepsterskel etter tilbakemelding fra kjøring.

## 2026-12-13 21:27 CET · SAVANT · WEB-SMEDSTUVEGEN-16

- **What** — Bygget alle 23 hovedbygg langs Smedstuvegen i Nannestad sentrum i Blender 4.5.17 (headless): fire 4-etasjes blokker på østsiden (617695500/501, 1006510363, næringsbygget 617695502), ni mindre leilighetsbygg (1006509397/8307/8308/8309/8310/7884/7733/9815/9816), seks terrasser (1006508016–19, 8120, 8122), tre hus (1006505738/5741/6005) og ett lavt volum (1006505754). Ett reproduserbart skript (`tools/visual-data/build_smedstuvegen_housing.py`) leser `engine/world/nannestad/smedstuvegen.json`; 23 GLB-er og 23 .blend-mastere. Seks eksisterende `studies.json`-nøkler ble erstattet, 17 nye lagt til. Nye kameraforhåndsvalg `smedstuvegen` og `smedstuvegen-sor` i `landmarks.json`.
- **Why** — Bruker: «Bygg samtlige av byggene langs Smedstuvegen. Sørg for 1:1 detaljnivå, lag i blender.» Omfang avklart med bruker: hele gaten, alle hovedbygg, garasjer/uthus utelatt.
- **Result / evidence** — Fotavtrykk fra kompilert OSM-artefakt 678c5960… `[R]`; høyder og takform fra Kartverket NHM DOM−DTM 1 m (WCS DOM hentet, DTM fra kompilert rutenett) med 1 m kant-erosjon `[A]`; tent-tilpasning for møneretning (R² lagret per bygg) med 10°-tvang mot langaksen. Alle 23 GLB-er programmatisk kontrollert: 4–8 noder, alle primitiver med UV, 0 teksturer, grenser innenfor fotavtrykk + overheng, høyde ≤ møne + 2,5 m; Glass-materialer med alphaMode BLEND. `npm run build:world-viewer` PASS; Chrome WebGPU høy på `?place=smedstuvegen` uten konsollfeil. Blender-QA i egen factory-scene (`asset-workspace/qa-smedstuvegen/`). Dokumentasjon: `docs/smedstuvegen-byggene.md`.
- **Changed** — `tools/visual-data/build_smedstuvegen_housing.py` (ny), `engine/world/nannestad/smedstuvegen.json` (ny), `engine/world/nannestad/studies.json` (23 nøkler), `engine/world/nannestad/landmarks.json` (2 forhåndsvalg), `apps/world-viewer/public/assets/landmarks/smedstuvegen_*.glb` (23 nye), `asset-workspace/Nannestad-Smedstuvegen-*.blend` (23 nye), `docs/smedstuvegen-byggene.md` (ny), `NANNESTAD.md`, `docs/05-worklog.md`, `docs/06-task-queue.md`. Ingen endring i nettvisningskoden.
- **Next** — Visuell sammenligning mot Street View fra samme kamerapunkter; matrikkeloppslag for adresser/etasjetall; kontroll av datum mot oppmålt gulv. Fasadedetaljer er familiebaserte anslag, ikke 1:1-oppmåling.

## 2026-12-13 21:56 CET · SAVANT · WEB-SMEDSTUVEGEN-17

- **What** — Andre, strengere runde på Smedstuvegen-pakken: takflatene er rekonstruert fra NHM DOM-laserskanningen med en mønetilpasset tent-modell per bygg (møneretning, møneforskyvning, helning, mønehøyde, `R²`), og takgeometrien i Blender er bygget som plane flater på hver side av den tilpassede mønelinjen klippet mot eave-linjene. Taktegl og trepanel bruker Poly Haven CC0-sett (grey_roof_01, weathered_plank_siding) med metriske UV-er og 512 px innebygde kart. Byggene har fått 4×4 verdens-til-lokal- og lokal-til-glTF-matriser og adressenoder i spec-en.
- **Why** — Bruker: «Sørg for så nær fotogeometri og laserscan som overhodet mulig, innhent matriser, materialer alt sammen. Fortsett ekstremt nøye.»
- **Result / evidence** — DOM hentet på nytt via WCS (1 m, EPSG:25832). 13 saltak tilpasset: `R²` 0,64–0,99, helning 0,33–0,99, møneforskyvning −1,7…+1,4 m (bare aksepterte). Rå LAZ er ikke hentet: Høydedata-eksporten krever operatørtilgang og Potree-lagringen svarer 401; dette er dokumentert som åpen operatørproblemstilling i repoet. GLB-validering: alle 23 har UV, 0 ulovlige grenser, teksturer som JPEG, glass med alphaMode BLEND; totalt 9,1 MB. `npm run build:world-viewer` PASS.
- **Changed** — `tools/visual-data/build_smedstuvegen_housing.py` (tent-tak, teksturer, metriske UV-er), `engine/world/nannestad/smedstuvegen.json` (ny takmodell, matriser, adresser), 23 GLB-er og .blend-mastere, `engine/world/nannestad/studies.json` (SHA-er), `docs/smedstuvegen-byggene.md`, `docs/05-worklog.md`, `docs/06-task-queue.md`.
- **Next** — Visuell kontroll mot Street View fra samme kamerapunkter; matrikkelkobling. Fasader er fortsatt familiebaserte anslag, og rå lasersky er ikke tilgjengelig uten operatørtilgang.

## 2026-12-14 00:45 CET · SAVANT · WEB-HUD-JOYSTICK-01

- **What** — Oppstartsskjermen bruker nå samme mørke NWE-språk som landingssiden (aurora-aksent, serif-tittel, mono-etiketter, glasspanel og tynn fremdriftslinje). HUD-en er ryddet: toppraden har bare stedsvelger, reisemåte og én meny­knapp; reset, fullskjerm, grafikk, lyd, kart, hjelp, kameravinkel og «neste person» ligger i menyen. Tastaturhintene er flyttet til hjelpedialogen, og kartet kan slås av/på. Til fots på berøringsskjerm er D-pad-en erstattet av en analog joystick; figuren snur seg mot bevegelsesretningen, mens kameraets yaw ikke endres av joysticken.
- **Why** — Bruker: «Endre loadingen … til samme stil som landingsiden, endre UI i world til å være mindre bloated, ha flere funksjoner bak åpningsmenyer, implementer joystick til fots, og karakteren endrer posisjon på retning men ikke kamera.»
- **Result / evidence** — `npm run build:world-viewer` PASS: alle eksisterende viewer-tester (inkl. district, pedestrians, people physics og vehicle physics) og Vite-bygg. Faktisk Chrome, mobil emulering 390×844: joystick vises bare i gangmodus, bil viser ratt/pedaler, drone viser D-pad; syntetiske pekerdrag gir «walking» for både fremover og sideveis, og heading er uendret (`SØ · 152°` før/etter). Menyen åpnes/lukkes, kart-toggle holder menyen åpen, og grafikkvalg/kameravinkel åpner riktig dialog uten nye appfeil. Oppstartsskjermen ble kontrollert separat i samme nettleser: bakgrunn ~#05080b og aurora-aksent i panelet.
- **Changed** — `apps/world-viewer/index.html` (oppstartsskjerm), `apps/world-viewer/src/explore/cockpit.mjs` (meny, joystick, kart, readout), `cockpit.css` (ny HUD-stil), `pedestrians.mjs` (kroppsføring uavhengig av kamera), `NANNESTAD.md`, `docs/05-worklog.md`. Ingen endring i verdensdata eller kompilator.
- **Next** — Fysisk mobiltest av joystick-ergonomi og trykkflater; juster deadzone/radius etter tilbakemelding.

## 2026-12-14 01:08 CET · LUMEN · PUBLISH-STACKED-PR89

- **What** — Publisert lokal arbeidskopi-kode (bygget på `agent/lumen-web-nannestad-1to1`, aldri pushet før) som stacked draft-PR #89 mot #85-branchen: ny branch `agent/lumen-nannestad-explore-runtime` fra #85-head `86b1d56`, start-commit `782d94d4c3611de165fde6dba8288877b46c0a3d` (473 filer, ~231 MB). Innhold: explore-renderer, pilot/district-skript, geo/visual-data-byggere, engine/world/nannestad, Unreal-oppdateringer, landing, docs/skills/.opencode og runtime-assets i `apps/world-viewer/public/` (~212 MB).
- **Why** — Bruker: «Ny pr til github med vår lokale kode.» Omfang avklart med bruker før push: stacked PR på #85, uten `asset-workspace/`.
- **Result / evidence** — `npm run build:world-viewer` PASS på treet før commit (stage-world, full regresjonskjede inkl. `test_explore_*`/`test_pilot`, vite build). Staged-omfang verifisert: 0 filer fra `asset-workspace/`, største enkeltfil 10,7 MB, hemmelighetsskanning ren. `asset-workspace/` (~1 GB Blender-kandidater inkl. `.blend1`) er nå gitignored og forblir lokal; `opencode.json` (maskinlokal MCP-config) er bevisst ikke tatt med. Worklog-konflikt mot #85-head løst med begge innlegg bevart kronologisk. Draft-PR: https://github.com/B4kke/Norge-World-Engine/pull/89
- **Changed** — Publiseringscommit `782d94d` på ny branch + dette worklog-innlegget. Ingen runtime-endring utover det som allerede lå lokalt.
- **Next** — Uavhengig review av eksakt PR-head; avgjørelse om #85 før #89 merges/re-targetes mot main. Blender-kildene i `asset-workspace/` må enten versjoneres separat (f.eks. LFS/eget arkiv) eller regenereres fra `tools/visual-data/`-skriptene.

### 2026-12-15 — NPC-JUNCTION-PROGRESS-01 (PR #90)

- Changed: queue-head eligibility and revocation for junction and roundabout grants; moved route continuation before admission; added regression cases for queue inversion, occupancy, release, separate trips and adjacent/opposing lanes.
- Evidence: 15 focused pure-function assertions evaluated on the edited module source in JS; traffic adapter syntax parsed. Full repository Node/CI and browser evidence not yet obtained.
- Scope: no collision bypass, source/world changes, merge or deployment. 12 m eligibility and local lane corridor are provisional heuristic parameters; no full right-of-way claim.
- Next: sustained 3×3 km real-map NPC regression, stop-reason instrumentation, downstream storage and adjacent junction coordination; distinguish legitimate waiting from deadlock.

### 2026-12-15 — NPC-GAIT-CONTINUITY-01 (PR #90)

- Changed: logical-tick gait and idle blending, stable per-citizen animation profile, stationary stall detection and additive diagnostics. Existing player and vehicle interfaces retained.
- Evidence: existing renderer-neutral citizen/sign suite plus gait tests executed against edited module text in JS (14828 assertions including per-tick checks); rig/adapter source syntax parsed. Node/Vite/full-rig/browser CI not executed here.
- Next: exact-head CI and browser captures for gait, stop, social and LOD transitions, terrain foot contact and sustained crowd performance on the 3×3 km world.

### 2026-12-15 — NPC-BRAIN-01 (PR #90)

- Added renderer-neutral citizenBrain with staggered nearby perception, bounded attention and failed-goal memory, cautious speed preference, utility intent and fatigue hysteresis. Integrated in logical citizen step independently of render slots; no changes to safety guards.
- Evidence: existing citizen/sign/gait suite and new brain scenarios evaluated from edited source in JS (14845 assertions); adapter syntax parsed. Full Node/CI/browser performance pending.
- Next: real-map diagnostics and profiling, genuine occlusion-aware perception, conversation lifecycle and route-level obstacle memory. No production merge.

### 2026-12-16 — NPC-SENSES-02
Added bounded visual/occlusion and synthetic auditory perception; fixed relative velocity reset and stale/occluded bus observation. Review: planar proxy cannot prove eye-height visibility or acoustic fidelity; collision logic unchanged. 14852 JS assertions passed including previous suite; adapter syntax passed. CI/browser pending.

### 2026-12-16 — NPC-SOCIAL-03
Added reciprocal social state and interruption checks, speaking/listening turns and independent crowd clock. Review: no walking-path override, bounded social familiarity score, synthetic household identity only. 14861 JS assertions passed; adapter syntax passed. Browser/CI pending.

### 2026-12-16 — NPC-LIFE-04
Implemented opt-in local profile persistence and synthetic activity economy, versioned bounded validation and failure handling. Review: never restore geometry or position from untrusted storage; no real currency or external calls. 14874 JS assertions passed; adapter syntax passed. Browser/storage validation pending.

### 2026-12-16 — NPC-MOTION-05
Added stationary turn and phase, near-only opt-in NPC terrain IK and actual cast finite-joint test. Review: no change to route displacement or collision authority; approximate soles and visual transition require rig/browser proof. 14880 JS assertions passed; adapter/IK syntax passed. Real GLB test added but not run.

### 2026-12-16 — NPC-GROUP-DIALOG-06
Added shared reachable destinations, group cancellation, local player dialogue and diagnostic export; reviewed decision cadence and lazy IK construction. 14888 JS assertions passed; pedestrian adapter syntax passed. Viewer UI, provider integration, full CI and real-rig/browser verification outstanding. No LLM connected.

### 2026-12-16 — NPC-FINAL-REVIEW-07
Reviewed all five preceding candidate commits and their interactions. Corrected cache namespace/counter bounds, dialogue provider fallback/timeout and one-in-flight adapter behavior, added async test to build. 14891 pure JS assertions passed, adapter syntax parsed. Prior exact head 067a8bf: GitHub Vite build and NPC/GLB tests passed (run 49680188829), browser gate failed PROFILE_SMOKE_SHA: roads. Prior head 89eb34e: visual materialization failed TREE_STAGE_BAKE_FAILED / HTTP 403 (run 49679961648). These are not waived. Current exact head CI pending. Draft, no merge, no deployment. Remaining: real-map stress/visual acceptance, mocap/face/props, boarding/driving behavior, full household/job/property and authoritative persistence, actual local LLM provider.

### 2026-12-16 — NPC-ADMISSION-STRESS-08
Added final sequential movement admission, rotating contention priority and reusable headless stress diagnostic. Latest previous CI 7f420f4: Node dialogue-provider, Vite and five GLB rigs passed; exact-real road SHA and tree staging gates still red. 14901 source-evaluated JS assertions passed including synthetic stress; actual walkway stress added to existing GLB test, pending CI. No geometry/provenance changes, merge or deploy.

### 2026-12-16 — NPC-ADMISSION-REVIEW-09
Cross-module review of 6578b07 found incomplete route handoff rollback/accounting and frame-rate-dependent priority rotation. Fixed both; vehicle admission broad phase retains footprint and motion margin. 14906 source-evaluated assertions passed, including handoff rejection/acceptance and 8-agent 30 s stress (217.36 m travel, 0 new overlaps, 0 stalled at end). Actual-map test/CI pending. No approval.

### 2026-12-16 — PR90-REVIEW-10
Addressed review findings: NVDB overlay coverage split at projected near-parallel intervals, ambiguous or incomplete coverage unknown, network route tuples carry incoming-edge semantics; isolated outward endpoint fallback turns around; tree/sign clearance includes mapped district parking. Road/tree JS source regression checks: 2111; pedestrian regression added to Node suite. Prior exact head bd8ffb4 CI: 256 actors/30s/30Hz real walkway geometry, 0 new overlaps, 7 stalled at end, 8572.53 m travel; Vite and actual rigs pass, road SHA and tree staging still fail. No provenance waiver, no merge.

### 2026-12-16 — NPC-WAIT-DIAGNOSTICS-11
Fixed emergency lateral drift and mutable-bucket admission lookup; separated continuous waiting from retry cooldown and added causes, replans, longest wait and per-actor evidence. Headless stress accepts scripted vehicles and measures contact samples; not full vehicle AI. 14922 source-evaluated assertions passed. Prior exact cf785a6 CI: real 256-agent walkways stress 0 new overlaps/7 waiting, all NPC/road/GLB/build checks pass, road SHA and tree HTTP 403 gates remain. New CI pending.

### 2026-12-16 — NPC-VEHICLE-ADMISSION-12
Added final sampled oriented vehicle/pedestrian clearance gate on actual route movement, checking observed and predicted pedestrian positions, allowing non-worsening escape from existing overlap. Exposed pedestrian stop counter and fallen actor radius; matched padded pedestrian query in runtime. 643 pure driving assertions passed; adapter syntax parsed. Real GLB lamp test and full CI pending. No claim of collision-free physics; sampled horizontal approximation, stale snapshots and player-controlled impacts remain limitations.

### 2026-12-16 — NPC-MAPPED-RETREAT-13
Prior 525da29 actual walkway CI: 256 citizens, 0 new overlaps, 8 waiting at end, 516 pedestrian denials, longest wait 14.47 s, 4 replans; paired waits on paths 337/212/246/79. Added bounded opposing-pedestrian retreat candidate using mapped adjacent route behind actor, deterministic tie break, no vehicle/static override. 14931 source assertions pass including denied retreat movement, no alternate path and vehicle exclusion. Real-map before/after not yet verified; no claim of deadlock elimination.

### 2026-12-16 — NPC-REFUGE-LONG-14
Exact c2c34f1 CI 256-agent 30 s: 2 waiting vs 8, longest 4.97 vs 14.47 s, 448 vs 516 denials, 0 new overlaps, 4 retreats. Added distributed ordinary walking goals, bounded lateral refuge for one side-by-side waiting actor, actual acceleration in immediate candidate check, richer diagnostics and 120 s real-map test. 14935 source assertions passed. New exact-head CI pending; no claim of improvement until compared. Existing SHA/tree blockers remain.

### 2026-12-16 — NPC-COUPLED-15
Exact 6059ecc CI: 30s 256 NPCs 0 waiting/0 new overlaps, 120s 3 waiting/0 new overlaps, max wait 66.03s, 34.71 km total. Extracted existing traffic loop/route into renderer-neutral modules shared by runtime and tests, add vehicle wait diagnostics and 40s bus/pedestrian fixture plus 60s actual-map coupled run. Syntax checked; runtime regression and actual-map CI pending. Headless map uses synthetic fleet placement, flat ground and no scene colliders or real schedule. Existing roads SHA/tree HTTP403 remain; baseline also failed GitHub rate limit on Unreal package.

### 2026-12-16 — NPC-COUPLED-REVIEW-16
40 s source-evaluated coupled bus fixture passed 5 assertions: 100 m vehicle, 34.35 m pedestrian, 151 dwell ticks, no sampled contact. Review found duplicate test graph binding, fixed; added zero-new-overlap assertions on both actual walkway runs and a two-car junction fixture. Reservation cap now holds a nonadmitted car even in the narrow gap past stop line before conflict-zone occupancy. New junction fixture and exact-head CI still need execution.

### 2026-12-16 — NPC-CONTINUING-ROUTES-17
Exact ac51560 CI 60s actual-map coupled: 256 walkers/37 vehicles, 17.41km walked/9.17km driven, 0 new pedestrian overlaps/0 sampled car-car and vehicle-person contacts, 19 terminals, 6 waiting vehicles, 29.9s maximum vehicle wait. Added directed non-backtracking viability pruning, preference for graph routes reaching a cycle, continuation allowing real cycle revisits, terminal and extension diagnostics. 190 road assertions passed in source evaluation; added 180s synthetic continuing-route fixture, execution pending. Finite routes remain safe terminal stops; no invented U-turn, no map edits. Long pedestrian waits remain open; road SHA/tree staging still red; baseline recovered.

### 2026-12-16 — NPC-EXIT-SPACE-18
180s actual shared traffic loop synthetic directed circuit passed 4 assertions: 1091.71m, 2 extensions, 0 terminals. Added per-approach downstream exit-space admission via oriented vehicle footprints and blocked-exit counters, retaining clearance for occupied zones. 7 source assertions passed for blocked east exit, independent north approach, release and both terminal arrivals with zero sampled overlap. Exact map CI pending. This is conservative, may hold vehicles when a route ends inside a zone; no inferred turn or right-of-way.

### 2026-12-18 — Consolidated runtime PR
Verified #85/#89 ancestry and main comparison (468 ahead, zero behind). Retargeted #90 to main; GitHub confirmed mergeable, 621 changed files before documentation updates. Closed #85/#89, retained branches and history. No code changes, runtime tests or production merge. Consolidated CI and physical GPU evidence remain pending.
