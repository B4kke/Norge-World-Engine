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
- FACT: code-bearing head `f6b8ed3f480844e07e20cfd5a94d5cc64fba5e8d` passed GitHub `baseline` run `32292789347` and `atlas-rapier-physics` run `32292789343`.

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


## 2026-10-31 11:36 CET — LUMEN — UE5-FOUNDATION-PACKET-INTEGRITY

**What**
- Completed and validated the in-progress UE runtime hardening: `FNweMeshPacketReader::Load` now requires a 64-hexadecimal expected SHA-256, validates the expected digest's shape, and hashes the exact buffer it decodes with engine-bundled OpenSSL 1.1.1 before any geometry interpretation, so a same-size payload change fails closed.
- Wired the digest check through `NweWorldBootstrap` (which already read `sha256` from the derived package manifest), added `AddEngineThirdPartyPrivateStaticDependencies(Target, "OpenSSL")` and made the missing JSON object field null-safe (`(*Source).IsValid()`).
- Made `SetupNannestad.ps1` self-contained: it installs the narrow `@nwe/schemas-js` Node workspace (RFC 8785 `canonicalize`) before data verification and documents this in the operator README.
- Fixed a latent level-creation crash: the level script used `unreal.TextureFilter.TF_ANISOTROPIC`, which does not exist in the UE `TextureFilter` enum (verified: engine source `TextureDefines.h` defines only Nearest/Bilinear/Trilinear/Default). It now uses `TF_DEFAULT`, which keeps texture-group filtering and scalability-bounded anisotropy.
- Added narrow structural regressions pinning all four contracts, including a negative test that the non-existent `TF_ANISOTROPIC` value does not return.

**Why**
- `UE5-RUN-01` is the active P0 gate but cannot run in this Linux environment (no Windows UE 5.8 runner). The highest-value adjacent work that advances that same gate is removing unverified runtime failure modes that would otherwise be discovered during the single Windows run.
- The setup script's Node verifier import previously depended on a pre-existing `node_modules`; a clean checkout would have failed in `SetupNannestad.ps1`.

**Result / evidence**
- FACT: hosted exact-head CI on PR #86 (`baseline` run `41193934133`, job `124516182278`) is fully green: `pytest -q apps/unreal-runtime/tests` → 32 passed, Preview 1 change-gate PASS, `engine/compiler/tests` → 179 passed, SMIA baseline PASS, world-coordinate/character/network/simulation contracts PASS, cross-language RFC 8785 PASS (`c07d22a6…`), and the real Nannestad package integration is deterministic for `all` and `build` (snapshot `e827b37f`, 25 mesh packets, 105 DOM heights, 15 fallbacks, 819 vegetation instances).
- FACT: `pytest -q apps/unreal-runtime/tests` → 32 passed (30 pre-existing + 2 new contract tests), Python 3.13 container with `requirements-dev.txt` + `engine/compiler`.
- FACT: `pytest -q engine/compiler/tests` → 179 passed; `scripts/validate_agent_skills.py` → PASS (22 skills).
- FACT: without `node_modules/canonicalize` the Node verifier fails with `ERR_MODULE_NOT_FOUND`; `npm install --workspace @nwe/schemas-js --include-workspace-root=false --package-lock=false` exits 0, restores resolution, and `engine/schemas/js/test/canonical.test.mjs` PASS (`expectedSha c07d22a6…`) and `engine/streaming/test_runtime_verifier.mjs` PASS (11 cases, browser parity 11, webcrypto 1).
- FACT (API verification against primary engine sources): UE 5.x bundles OpenSSL 1.1.1t as third-party module `OpenSSL`; `AddEngineThirdPartyPrivateStaticDependencies(Target, "OpenSSL")` is the standard consumer pattern; `FString BytesToHex` is a global uppercase-hex helper, compared case-insensitively.
- FACT: the Python pipeline already wrote `sha256` into every mesh packet descriptor (`nwe_unreal_pipeline.py` `_sha256_bytes`), so the C++ check verifies an identity the pipeline guarantees.
- LIMITATION: no UE 5.8 Windows compile/PIE evidence is produced or claimed here; `UE5-RUN-01` remains open.

**Changed**
- `apps/unreal-runtime/Source/Nannestad/{Nannestad.Build.cs,Private/NweMeshPacket.cpp,Public/NweMeshPacket.h,Private/NweWorldBootstrap.cpp}`.
- `apps/unreal-runtime/SetupNannestad.ps1`, `apps/unreal-runtime/README.md`.
- `apps/unreal-runtime/Content/Python/create_nannestad_level.py`.
- `apps/unreal-runtime/tests/test_unreal_source_contracts.py`.
- `docs/06-task-queue.md`, `docs/09-unreal-game-plan.md`, `docs/05-worklog.md`.
- Branch `agent/lumen-unreal-packet-integrity` (draft PR, dependency on #84).

**Next**
- `UE5-RUN-01` (still the only open P0 gate): run the exact branch on a Windows UE 5.8 machine, capture compile/map/PIE/collision/packet-load/frame evidence, then fold the hardening into the UE5-FOUNDATION merge.


## 2026-12-15 12:04 CET — FORGE — NWE-RECON-01

**What**
- Implemented experimental aligned multisource grid fusion, classified point aggregation, robust independently fitted roof models, closed candidate shells and canopy components.

**Why**
- User requested algorithm development while new DTM/DOM downloads are incomplete; existing NHM analysis does not reconstruct explicit roof surfaces. Retain accepted data and avoid parallel Unreal changes.

**Result / evidence**
- EXPERIMENT: synthetic unittest suite and dedicated CI workflow authored. CI execution and real source validation pending at this entry; no accuracy, render or promotion claim.

**Changed**
- Branch agent/forge-multisource-reconstruction, reconstruction_* compiler modules, tests, workflow and docs/multisource-reconstruction.md.

**Next**
- NWE-RECON-01: normalize and evaluate a real Ramstad tile with explicit source provenance.


## 2026-12-15 12:18 CET — FORGE — NWE-RECON-01

**What**
- Fixed NumPy planar orientation failure; added chunked LAS/LAZ reader and explicit nodata-aware UTM32/33 raster alignment, independent roof selection/validation/test folds, hip/pyramid lower-envelope models, watershed crowns, bounded local terrain inference and hashed NPY grid output.

**Why**
- User requested exceptional reconstruction quality; prioritize testable geometry and evidence over arbitrary surface hallucination while actual files are unavailable.

**Result / evidence**
- FACT: fix-only reconstruction and baseline CI passed (7e3817f); expanded eight-test reconstruction and baseline CI passed (e01fec7). Final nine-test reconstruction and baseline CI passed on 4378db9, including terrain inference/export. EXPERIMENT: no real Ramstad data, renderer or measured accuracy proof.

**Changed**
- PR #91, reconstruction_ingest.py and updated grid/roof/vegetation/CLI modules, dependency pins, regression tests and reconstruction documentation.

**Next**
- NWE-RECON-01: normalize and process a real Ramstad tile, measuring independent residuals and coverage before any promotion.


## 2026-12-15 12:34 CET — FORGE — NWE-RECON-01

**What**
- Added deterministic consensus plane discovery, continuous crossing-gable/valley envelopes, independent holdout rejection, local-coordinate roof topology, georeferenced triangle mesh rasterization with overlap diagnostics, and robust orthophoto footprint colour sampling.

**Why**
- User requested continued high-fidelity reconstruction work while actual input files remain unavailable. Increase representable roof topology and admit normalized photogeometry directly without inventing facade appearance.

**Result / evidence**
- FACT: 13 synthetic reconstruction tests passed on 4043f3c (run 49530477429, 2.231 s reported unittest duration). Earlier composite/mesh baseline passed on d0805ae. Final baseline pending at this entry. Prior preview3 external source HTTP 504, not a geometry test failure. EXPERIMENT: no real Ramstad coverage, accuracy, rendering or performance claim.

**Changed**
- PR #91; reconstruction_composite.py, reconstruction_photogeometry.py, reconstruction_appearance.py, roof/CLI integration, tests and docs.

**Next**
- Normalize and process actual Ramstad source package and quantify independent geometry residuals, coverage and conflicts before runtime admission.


## 2026-12-15 — FORGE — NWE-RECON-01 — phases 4–5

**What**
- Phase 4: near-vertical mesh facade support, source-preserving cover raster, RGB validity and independent appearance/height evidence.
- Phase 5: raw classified LiDAR return attribution, ten-slice crown morphology, ground provenance, lower-column stem hypotheses, deterministic GLB export of inferred building shells and illustrative crown envelopes at three resolutions.

**Result / evidence**
- Phase 4 final commit ddf6f22 passed all five CI workflows. Phase 5 commit edfbd6e passed 17 synthetic reconstruction tests (run 49532929782, 3.775 s unittest duration), including complete tree attribution, manifold crown topology, GLB structure and unit normals. Earlier test-only BIN chunk expectation was corrected. Baseline status on phase 5 checked separately.
- Actual Ramstad data and renderer import not evaluated. No surveyed tree species, stem diameter, materials or production promotion claimed.

**Next**
- Run real-data candidate compilation; evaluate errors and coverage, then import an experimental scene with explicit georeference before considering runtime admission.


## 2026-12-15 — FORGE — NWE-RECON-01 — phase 6

**What**
- User requested finer than 1 m reconstruction given nominal 2/5 point LiDAR and 25 point photogeometry; retain detail now and optimize runtime later.
- Added density plan (20 cm recommended for 25 points/m²), native classified LiDAR roof-point index, single-return preservation on fine grids, native raster resolution metadata, LAS/LAZ photogeometry import, independent crown support scale, and exact integer core/halo planning.

**Result / evidence**
- 20 synthetic reconstruction tests passed on 3c11526 (run 49534290384, unittest duration 4.057 s), including 20 cm grid, 10,000 compressed photogeometry returns, sparse LiDAR, native 1 m DTM metadata, crown segmentation and exclusive core ownership.
- Native point spacing is not accuracy. No real Ramstad validation, full multi-file mosaic, automatic tile execution or runtime optimization.

**Next**
- Run actual datasets on fine lattice, compare source coverage, error and memory; implement tile orchestration and error-bounded runtime LOD without discarding native observations.


## 2026-12-15 — FORGE — NWE-RECON-01 — phase 7

Research-informed adaptive terrain subdivision with continuous vertical residual-range bound, shared-edge conformity, native edge locking, invalid-quad exclusion, break protection and hash-verified compressed NPZ export. 25 synthetic tests passed (ba8242e, run 49561325832). Planar 8192 -> 256 triangles, smooth surface 2040 -> 496 triangles, sampled continuous deviation 0.01164 m, protected ditch/step 5000 -> 2402 triangles. All compare against synthetic reference raster, not Ramstad or survey accuracy. Baseline at handoff: success. Real-data multi-tile orchestration and renderer integration remain open.


## 2026-12-15 — FORGE — NWE-RECON-01 — phase 8

Native ground Delaunay TIN preserves actual XYZ, rejects conflicting duplicates, large edges and circumradii, and exports separate support and DTM disagreement rasters. 29 synthetic reconstruction tests passed (8589289, run 49563061600). Initial holdout coverage assertion failed: strict default supported 75/187 points; explicit relaxed spacing factor 5 supported 176/187 on a synthetic affine plane. Both had numerical-roundoff height residuals only on supported samples; no real terrain accuracy inference. Defaults unchanged. A synthetic 961-return LAZ generated 1800 triangles covering 144 m², with 3600 of 4900 fine raster cells supported and a deliberately introduced 0.5 m DTM bias detected. Baseline at handoff: in_progress. Native breakline constraints, multi-tile orchestration, independent survey and runtime admission remain open.


## 2026-12-15 — FORGE — NWE-RECON-01 — phase 9

Implemented opt-in hybrid fitting, independently sampled tree roots and crown-slice deformation, licensed normalized tree library mesh export preserving UV/material slots, source object dimensions and clearance, landmark routing and diagnostic proxy export gate. Native facade patch retention keeps fully supported source triangle coordinates and RGB unchanged. Initial integration CI found a 2D clearance datum contract error; fixed on 10ccb52, both CI gates passed there. Final 32 synthetic tests passed on 94101a7 (run 49567560194); baseline at handoff: in_progress. No actual production tree assets, curated building imports, native NVDB adapter or visual verification; runtime remains unchanged. Next: bind real assets and consume hybrid output in real-data preview without replacing curated assets.


## 2026-12-15 17:21 Europe/Oslo — FORGE — NWE-RECON-01 phase 13
- **What:** adaptive perimeter foundation and roof-edge fit fallbacks; opt-in PBR replacement masks and semantic material roles.
- **Why:** local report showed five of six Ramstad buildings unresolved, missing vegetation classes, and baked roof/shadow imagery. User requested follow-up and Poly Haven.
- **Result / evidence:** 39 reconstruction tests passed on 43f3b15, run 49588757848; broader baseline failed on GitHub HTTP 403 rate limit (49588757807). Ground mask tests added separately on 74fcdaa. No real-data or GPU validation.
- **Changed:** reconstruction_completion, reconstruction_cli, reconstruction_cover, hybrid tests, docs. PR92 is a separate asset acquisition draft based on PR90.
- **Next:** run fresh local Ramstad compile with adaptive flags and compare rejected-building reasons, inferred tree profiles and mask grids against the actual data.


## 2026-12-15 17:50 Europe/Oslo — FORGE — NWE-RECON-01 phase 14
- **What:** acquisition intervals and feature-specific temporal selection, preserving original conflict grids, source fits and export provenance. Historical canopy fits require newer height corroboration when dates are comparable.
- **Why:** user identified unequal acquisition epochs as a potential cause of local building rejection; previous fixed conflict handling ignored acquisition dates.
- **Result / evidence:** 42 reconstruction tests passed at f3c5bd7 (run 49594183405); prior baseline passed at 320a110 (49593668700); final baseline status at handoff: success. Review hardened native support scale, historical roof evidence requirement, GLB conflict provenance and historical tree export gates. No real acquisition metadata or local GPU validation, no calibrated change classifier or runtime promotion.
- **Changed:** reconstruction_temporal.py, reconstruction_cli.py, reconstruction_scene.py, reconstruction_runtime_plan.py, synthetic tests, documentation.
- **Next:** verify source acquisition intervals on Frank's local data and measure actual Ramstad temporal decisions against original evidence.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 15
- **What:** spatially adaptive ground-control hypotheses and object-local decisions, native source support metadata and coverage, shared tree geometry contract with per-record quarantine, independent test fold for two-plane roof-edge candidates, georeferenced rejection diagnostics.
- **Why:** local A/B report at 060ca88 identified broad control contamination, zero epoch selections and a 71.55m aggregate crown blocking export. No site-specific exceptions.
- **Result / evidence:** 46 reconstruction tests passed on final reviewed code 1afdf07 (49606806678); DTM multi-tile plan passed (49606806609); baseline success at handoff. The first crop test removed required controls; test revised to retain relevant support and explicitly distinguish incomplete halos. No actual data validation, registration correction, calibrated uncertainty, or claim of complete roof reconstruction.
- **Changed:** reconstruction_spatial_control.py, reconstruction_temporal.py, reconstruction_cli.py, reconstruction_tree_contract.py, reconstruction_asset_fit.py, reconstruction_runtime_plan.py, reconstruction_completion.py, tests, docs.
- **Next:** real-data A/B with source-native metadata and sufficient halo across test areas; verify independent stable controls and compare object decisions.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 17
- **What:** local roof fusion with native-scale geometry hypotheses for LAS classes 0/1, independent donor plane matching, per-cell source provenance, independent supplemental LiDAR/DOM/DTM source contracts, source-pair height diagnostics and per-source residual audit retained in GLB.
- **Why:** previous completion depended on photo only and excluded raw LiDAR without class 6; one-source-per-type manifest blocked multiple campaign identities.
- **Result / evidence:** 49 reconstruction tests and baseline passed at 4c16b9a (49632621348 / 49632621277); per-source audit code passed reconstruction CI at 9c7790b (49632722388). Additional assertions at 3731614, run 49633095178. Earlier 4m-gap fixture still exceeded the 1.5m gate; positive fixture uses a supported 3.2m initial gap, larger gap remains an explicit negative test. Synthetic evidence only. Supplemental DTM/ground/vegetation are not fused into canonical candidates. No runtime promotion.
- **Changed:** reconstruction_roof_fusion.py, reconstruction_cli.py, reconstruction_segmented_roof.py, reconstruction_scene.py, test_multisource_reconstruction.py, test_reconstruction_hybrid.py, docs.
- **Next:** local A/B with both verified LiDAR/DOM/DTM campaigns separately declared, compare actual donor contributions and completed-preview geometry against source observations.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 18
- **What:** opt-in multi-campaign terrain selection from class-2 raw LiDAR and DTM; baseline and per-source coverage/conflict evidence; separate historical roof preview without photo coverage; typed photo no-coverage handling and LFS pointer rejection.
- **Why:** phase 17 supplemental ground was diagnostic only, and photo-dependent roof completion could not exploit unclassified historical LiDAR where newer observations were absent.
- **Result / evidence:** 50 reconstruction tests and baseline passed at 7b1e90c (49640735034 / 49640734427), including raw class-1 LiDAR-only and supplemental DOM roof volumes, additional terrain coverage, unresolved conflicts and incompatible rival rejection. Empty photo tile regression added at 9101cc8 (49641078125). No actual survey data or renderer validation. No multi-campaign vegetation authority or canonical promotion.
- **Changed:** reconstruction_ground_fusion.py, reconstruction_roof_fusion.py, reconstruction_cli.py, reconstruction_ingest.py, test_multisource_reconstruction.py, docs.
- **Next:** when the real uploaded source package is available, verify actual binary hashes, native resolution, CRS/datum and acquisition metadata, then run A/B with explicit ground and roof source contribution reports.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 19
- **What:** read-only CI inventory and four real-input terrain probes, release and member digest validation, compound GeoTIFF CRS compatibility fix with regression.
- **Why:** actual 1km release clips now available; first real raster probe failed on GDAL EPSG:5972 WKT (49643759667).
- **Result / evidence:** 47,779,333 point records, eight height rasters; zero classified roof/vegetation points in four LiDAR clouds. Actual terrain probe passed at 7f4e01e (49644553408), 51 reconstruction tests (49644553423) and baseline (49644553400) passed. Four 100m tiles at 20cm: 16,839 new ground conflicts and 64,947 cells selected from secondary class-2 LiDAR, no new valid coverage; primary DTM already near complete. No full-area or building/vegetation reconstruction claim. No original native raster resolution or exact acquisition intervals verified from release alone.
- **Changed:** release inventory and probe modules/workflow, reconstruction_ingest, reconstruction_cli, tests, documentation. Raw data remain release assets.
- **Next:** identify causes of local ground disagreement without erasing evidence, resolve source-native metadata, supply verified footprint geometry and implement dual-photo campaign handling before full reconstruction.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 20
- **What:** reviewed existing pairwise/original-XY audit at 2020387; implemented opt-in raw-supported ground conflict preview with separate campaign fits, held-out bins, hull/nearest-distance gates, unique original raster selection and separate output grids; added real release probe and campaign-level rejection counts.
- **Why:** 16,839 additional real conflict cells after multi-campaign fusion; DTM differences exceed raw class-2 same-cell differences. Avoid false confidence and unvalidated terrain repair.
- **Result / evidence:** 53 reconstruction regressions passed (4edf02b, 49649125076; explicit campaign identity and full compiler non-mutation checks at 985976b, 49649306513). Actual release probe 49649124968 passed execution but selected 0/16,850 combined-conflict cells (all overlap failures lack sufficient local dual-campaign support). No geometric terrain improvement demonstrated. No new tolerance relaxation, canonical change, rendering or promotion. Latest diagnostic-only rejection breakdown at ccfceb2 has separate CI 49649466404 / 49649466442. Baseline at prior 2020387 failed GitHub API 403; do not report unverified later baseline as green.
- **Changed:** reconstruction_ground_conflict.py, reconstruction_release_ground_probe.py, reconstruction_cli.py, reconstruction tests, real-data workflow, technical docs and queue.
- **Next:** run real building reconstruction using hash-bound actual footprints and separate photo campaign identities over unchanged primary terrain; compare per-object source contributions, closed volumes and rejected objects.

Review follow-up: at ccfceb2 all 53 reconstruction regressions (49649466442)
and baseline (49649466670) passed; actual release QA (49649466404)
failed during JSON serialization of a NumPy int64 rejection count.
Conversion to native integer counters was fixed at dad00e5, with strict
JSON regression at 2343703. This was a reporting defect; the previously
verified 0/16,850 real conflict selection is unchanged by design.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 21
- **What:** shared release extraction, real OSM footprint acquisition/normalization, deterministic photo-coverage-selected cores with halo, per-campaign A/B building compiler and GLB evidence workflow, exact primary ground NPY hash comparison.
- **Why:** previous reconstruction improvements were validated synthetically; measure actual closed-building output and per-object donor support before adding further model heuristics.
- **Result / evidence:** 54 reconstruction tests passed at b6ab3d9 (49650910682); real workflow 49650910716 verified release download and entered building compilation, no completed geometry result verified yet. Phase 20 final real ground QA and baseline at 2343703 passed. Prior ground conflicts remain unresolved. Exact native raster metadata and independently surveyed footprints remain open; project-year intervals and conservative 416 support scale are explicitly limited.
- **Changed:** reconstruction_release_layers.py, reconstruction_release_ground_probe.py, reconstruction_release_building_probe.py, real-source-building-reconstruction.yml, test_multisource_reconstruction.py, docs.
- **Next:** inspect completed real A/B artifact and address the dominant measured rejection mechanism; only after that introduce same-object multi-photo arbitration. No promotion or merge.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 22
- **What:** bounded roof-model search matrix retention, explicit BLAS thread budget for real runner, atomic variant checkpoints, per-source fit/shell diagnostics, compile timing and offline OSM snapshot replay with exact hash/request binding.
- **Why:** phase 21 real building run was still active without intermediate metrics; reduce resource risk and make failures and reproducibility measurable before changing geometry algorithms.
- **Result / evidence:** code at 72533b9, previous 54 regressions/baseline at b6ab3d9 passed; new reconstruction CI 49652610070, real building CI 49652610287, baseline 49652610117 initiated. Original real building run 49650910716 retained. No measured geometry improvement, RSS saving or speedup yet. No merge/promotion.
- **Changed:** reconstruction_roof.py, reconstruction_release_building_probe.py, test_multisource_reconstruction.py, real-source-building-reconstruction.yml, docs.
- **Next:** inspect per-variant actual geometry and timing, identify dominant rejection reason, then address it and replay exact sources for A/B.

Phase 22 follow-up: all 55 reconstruction regressions passed at 72533b9 (49652610070), including checkpoint/replay. Real building A/B output remains unverified at this review. No measured performance claim.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 23
- **What:** inspected actual phase21 artifact, implemented native-support validated sparse photo TIN fallback, independent held-out spatial bins and topology/gap gates; added C comparison and material-ready GLB semantic surface roles/metric planar UV.
- **Evidence:** 5/40 centre, 7/13 Ramstad exported, no A/B increase. Centre raw median coverage 14.47%; 23/35 segmented failures holdout. Native TIN synthetic 56 tests passed at 3c92d85 (49653942939); final UV/export and real C runs 49654160392 / 49654160480. No demonstrated real C gain or rendered photorealism yet.
- **Changed:** reconstruction_native_roof.py, reconstruction_completion.py, reconstruction_cli.py, reconstruction_scene.py, reconstruction_release_building_probe.py, test_reconstruction_hybrid.py, docs.
- **Next:** read actual C results and hand off experimental material-ready GLB to SURFACE/LUMEN; retain verified curated assets for visual vertical slice, not automatic replacement of accepted world. Resolve PR92 binding validation independently; no merge/promotion.

Phase 23 review: combined UV regression at d2d792d failed at the final diagnostic print because the test fixture variable `a` was shadowed by a UV ndarray. Assertions before that print passed. Fixed test variable at b225cec; final CI must be verified. Real C workflow 49654160480 was active at review. No measured real C gain yet.


## 2026-12-15 — FORGE — NWE-RECON-01 phase 24
- **What:** verified Phase 23 real A/B/C evidence and native TIN rejection breakdown; bounded anchor-plane reuse, early unchanged donor gates, fit-work counters and exact-source replay comparison.
- **Why:** actual centre B cost 264.389s vs A 15.896s, no additional buildings. Avoid further geometry tolerance changes while SURFACE works independently.
- **Result / evidence:** Phase 23 56 tests/baseline/real run passed; 12/53 buildings unchanged A/B/C. Optimized code 79fb626, test 9eca514, exact replay c75cc6d (49659869326), reconstruction 49659869329. New run status must be checked; no speedup or geometry-equivalence claim yet. Replay optional for later ordinary CI (0787973); no merge or renderer change.
- **Changed:** reconstruction_roof_fusion.py, test_reconstruction_hybrid.py, real-source-building-reconstruction.yml, docs.
- **Next:** compare real replay with pinned artifact and supply existing material-ready GLB to SURFACE/LUMEN visual slice.

Phase 24 review: all 56 reconstruction regressions passed at 9eca514 (49659833202), including cache reuse/incompatible donor rejection. Baseline at c75cc6d (49659869346) passed. Exact-input replay 49659869326 entered compilation; geometry equivalence and measured speedup remain open at review. Ordinary CI replay input change at 0787973 is not separately execution-validated yet.


## 2026-12-15 23:28 CET — FORGE — NWE-RECON-01 phase 25

- **What:** inspected completed exact-input replay, documented material-ready handoff and 3 × 3 km acceptance boundary, broadened both real-source workflow filters to cover reconstruction modules.
- **Why:** close the measured performance gate and Frank's grid-trigger review before attempting full-area integration.
- **Result / evidence:** replay 49659869326 success, six equivalent candidates; centre B 264.389 -> 175.729 s; 12/53 closed buildings unchanged. Artifact 16937382846 is experimental. No full 9 km² coverage, renderer integration or new geometry claim. New workflow execution pending.
- **Changed:** real-source-release-inventory.yml, real-source-building-reconstruction.yml, multisource-reconstruction.md, worklog and task queue.
- **Next:** SURFACE/LUMEN consume the hash-verified experimental GLBs for matched visual acceptance, retaining accepted geometry.


## 2026-12-15 — FORGE — NWE-RECON-26 research

- **What:** surveyed production-scale Roofer/3DBAG, independent 2025 benchmark, multi-epoch research, Norwegian NTNU/Kartverket evidence and candidate tools. Audited real A/B/C manifest and coverage metric.
- **Why:** no gain in 12/53 closed buildings from current fusion/native TIN; external comparison before more bespoke algorithms.
- **Result / evidence:** research dossier records sources and limitations. Nominal 4 pts/m² at 0.2 m grid gives illustrative Poisson occupancy 14.79% vs measured 14.47%; hypothesis, not proof of completeness. Current A/B/C does not enable opt-in temporal_fusion. Roofer comparator and temporal D arm proposed; no code or software execution, no new decision/promotion.
- **Changed:** docs/forge-reconstruction-research.md, docs/05-worklog.md, docs/06-task-queue.md, docs/multisource-reconstruction.md.
- **Next:** isolated native-point Roofer comparison against pinned real A/B/C inputs, with native density QA and no ground changes.


## 2026-12-15 — FORGE — NWE-RECON-26 native structural preview

- **What:** implemented opt-in single-photo structural fallback using existing spatially held-out roof fit, bounded interior/perimeter distances, low-surface and residual checks, exact footprint coverage and closed-shell checks. Added separate real D (temporal) and E (structural) arms, original A/B/C retained, ground hashes checked.
- **Why:** user prioritizes native progress over external repository benchmarking; sparse source samples need a structural alternative to dense TIN.
- **Result / evidence:** experimental implementation and adversarial fixture; actual CI pending. No coverage gain or new source authority claimed. Structural predictions and walls/floor remain inferred. Nominal support scale is not measured accuracy.
- **Changed:** reconstruction_structural_roof.py, reconstruction_cli.py, reconstruction_release_building_probe.py, hybrid tests, real-source workflow and docs.
- **Next:** inspect D/E real results and address dominant measured rejection; retain accepted assets and primary ground.

Phase 26 self-review: moved the structural fallback after existing compatible multisource and historical preview attempts. E must not replace a successful D candidate merely because the new method runs earlier. Removed unused import. CI required on final head.


## 2026-12-15 — FORGE — NWE-RECON-27 native photogeometry fallback

- **What:** preserve original valid photo class 0/1/6 XYZ via existing RoofPointIndex; fit unresolved buildings from raw points after all previous preview methods. Apply original low-surface/raster vetoes plus native nearest-neighbour support and equal-bin residual checks. Add separate F arm, ensure E/F cannot lose prior exported IDs and preserve ground hashes. Do not cancel an in-progress real-source job.
- **Why:** raster p90 and centroid quantization can discard useful roof geometry; exploit original points without replacing accepted candidates or claiming raw photo classes are measured roof classes.
- **Result / evidence:** phase 26 real-source-release-inventory 49668869549 passed; phase 26 building and synthetic results still pending at start. Phase 27 implementation and raw-coordinate/negative-gap fixture added; CI pending. No measured coverage improvement claimed.
- **Changed:** compiler, structural preview, real probe, hybrid tests, workflow and docs.
- **Next:** inspect actual D/E/F result and classify remaining failures, with unchanged ground and original accepted geometry.


## 2026-12-16 — FORGE — NWE-RECON-28 completed-shell facade evidence

- **What:** verified phase 26 real A-E results: centre 5->6/40 (new osm:way:617976785), Ramstad 7/13 unchanged; no lost IDs, primary ground checks passed. Phase 27 synthetic 58/58 and baseline passed. Implemented opt-in final-shell facade sampler with per-edge compact evidence, material-ready GLB metadata, and F report counts.
- **Why:** earlier facade measurement depended on the original parametric fit and skipped later successful completion hypotheses. Use actual final shell roof/floor interpolation and preserve raw source authority, without warping shell geometry or inferring windows.
- **Result / evidence:** phase 26 run 49668869558 success (13/53 closed previews, not surveyed accuracy); phase 27 run 49669305720 success, actual F run 49669305689 still active at start. New facade code/regression pending CI; no real facade improvement or render claim.
- **Changed:** reconstruction_completed_facade.py, compiler, point facade, scene exporter, real probe, hybrid tests and docs.
- **Next:** inspect actual F results and facade evidence coverage before any wall replacement or detail geometry; retain curated assets.


## 2026-12-16 — FORGE phase 29: boundary and roof detail diagnostic

Phase 28 real F passed 14/53 (centre 6/40, Ramstad 8/13), 0 lost previews, unchanged primary ground hashes, 0/78 facade edges supported. User hypothesis: eaves outside footprint and chimney residuals. Code confirms strict footprint clipping in fit_roof, raw index query, completion and roof detail. Add opt-in original XYZ boundary diagnostic (1 m margin, original courtyard holes, exclude points in other known footprints, require complete halo, bounded count). Compare same fitting routine/thresholds on original and expanded domains for unresolved candidates; report outside model agreement and positive residuals as descriptive, not classified chimneys. No automatic enlargement, roof geometry or quality gate change. F reports counts. Frank P2: catch expected shell sampler validation per object; optional facade failure cannot abort otherwise valid shell. New fixtures and CI pending. Next: inspect measured comparisons, then design evidence-supported separate roof outline / detail geometry; no claim of coverage gain.


## 2026-12-16 — FORGE phase 30: construction preview

Phase 29 all 7 workflows passed; 61 tests. Real 49744851830: 9,237 exterior return counts (not unique/roof-labelled), 34 comparisons, one expanded-only inferred model in centre; F 14/53 unchanged, no lost IDs, 0/78 supported facade edges. Add G: boundary-assisted recovery only for expanded-only validated model, retain original interior/raw/raster/ground/topology gates; never enlarge original shell. Separate roof-edge strips follow actual final roof face plane, require full along-edge coverage in two radial bands and low residual, reject neighbour intersections and overlaps; corners, thickness, windows, chimneys not fabricated. Only photo-selected shells; original footprint reference unknown; open presentation surfaces, not collision. G-construction.glb separately hash-bound, no SURFACE-ready G or production promotion. G must retain F IDs and ground hashes. Experimental thresholds not calibrated; new fixtures and real CI pending. Next: inspect real G and residual clusters before proposing classified chimney geometry or full roof outline.

Phase 30 review: require exterior-band support close to the proposed strip edge in every tangential bin; rename width as supported strip hypothesis, not a surveyed lower bound. G now also compares exact vertex/triangle hashes of all previously exported F shells. No claim of engineering/load-bearing design. CI pending.

Fixture review: synthetic exterior returns now explicitly include samples near each tested strip boundary (0.5/0.75/1m), consistent with the tightened support rule. This is synthetic evidence only.


## 2026-12-16 — FORGE phase 31: hierarchical compact roof upstands

Phase 30 synthetic CI passed; real G queued at start. H uses a proposal-only relaxed seed on development spatial bins, compact positive residual components, bounded rectangle/height/area, surrounding main-roof support, strict original base refit and a separate mod-5 spatial holdout of both main roof and each top. Full raw and original raster residual gates evaluate the compound surface; distance support is from main roof points only. No removed source points, no threshold relaxation for final acceptance, no mutation of prior shells/ground. Existing photo-selected shell can receive separately validated detail hypotheses with explicit non-independent base caveat. Export top/side surfaces only if base is planar across actual shell triangles; unknown upstand, not classified chimney, no collision/structural admission. H compares exact G shell hashes and reports detail counts. Axis-aligned compact geometry and conservative limits experimental, likely sparse data rejections; no real gain claimed. New synthetic fixtures and CI pending.

Phase 31 self-review: empty spatial splits now explicitly reject, rather than indexing empty samples. Integration fixture uses compact 1m², 3.5m-high local raised component; requires original single-surface fit to fail while compound result passes, preserving the original main-roof gap gate. CI must validate this adversarial fixture.


## 2026-12-16 — FORGE phase 32: footprint-oriented roof upstands

Phase 31 synthetic 65/65 passed (49755881107), including single-surface rejection and compound recovery. Real G/H jobs still queued at start; no measured real improvement. I adds a fallback only when H upstand proposal/recovery fails: deterministic minimum rotated footprint rectangle axis (modulo 90 degrees), local metric bins for component shape, transform proposed corners back to original EPSG:25832, unchanged world-coordinate holdout and full compound gates. Oriented membership is shared by raw/raster and main-roof support checks; planar base attachment uses actual world-space corner slope and shell triangles. Prior H details and shells retained, exact prior shell hashes and ground required. No arbitrary angle search against holdout, no inferred classification. Fixture tests a 33-degree rotated component with sloping base at UTM-scale coordinates, holdout failure on contradictory heights. One orientation only, not necessarily pipe orientation; conservative axis-aligned H retained. Real acceptance pending. I adds compile cost; workflow budget 65 min, no new dependencies.


## 2026-12-16 — FORGE phase 33: piecewise roof attachment

Phase 32 synthetic 66/66 passed (49756857583); real G/H/I jobs still pending at start. J retries only prior detail-base-not-planar-or-supported failures, after all H/I successes. Intersect compact upstand polygon with actual roof triangles in local metre coordinates; reject positive-area overlap, missing coverage, ambiguous heights or less than 0.5m top clearance anywhere in clipped polygons. Split each perimeter segment at roof triangle boundaries and check linear midpoint continuity. Export upward top fan with matching perimeter vertices and outward side faces, original roof shell untouched, open bottom presentation only. Existing detection, raw/raster residual, holdout and main roof gates unchanged. J compares exact I shell hashes and primary ground; reports piecewise buildings and construction GLB. Fixtures cover ridge, valley, internal ridge clearance, outside roof, boundary connectivity and end-to-end existing-shell upstand validation. No claim of chimney identity, surveyed accuracy or real coverage gain. CI pending. Workflow budget 75 min; backlog of real runs remains the blocker; do not treat additional synthetic cases as measured coverage.

Phase 33 review follow-up: compare canonical hashes of previously accepted roof-edge and upstand meshes at each G/H/I/J step, not only the enclosing shell. Existing detail geometry must remain byte-equivalent in canonical vertex/triangle data. This guards additive fallbacks against silent loss. Real source jobs remain unverified; no runtime or accuracy claim.

## 2026-12-16 09:55 CET — FORGE NWE-RECON-34: native roof-detail evidence audit

**What / Why:** phase 33 synthetic workflow 49757745256 succeeded; real-source workflow 49757745095 was pending at inspection. Before introducing another reconstruction arm, instrument existing H/I/J proposal paths: raw elevated returns and occupied bins vs median-elevated bins, bins lost to the median, candidate rejection reasons and stop budgets. This targets mixed main-roof/upstand returns and separates sparse evidence from component size, fill, top planarity, boundary and surrounding-roof failures. Counts are relative to the current proposal base and are not classified chimneys; oriented/world bins and method retries must not be pooled as unique observations. Report stage totals separately by attempt field in the existing real probe; no new variant or threshold change. Reuse exact base evaluation for identical XY. Extra diagnostic cost not yet measured.
**Result / evidence:** synthetic regression includes 16 elevated bins masked by three low returns per bin and a broad raised patch rejected by size; CI on new head pending. No geometry, holdout, source, ground, runtime admission, or shell policy changes intended. No real coverage improvement claimed.
**Changed:** reconstruction_roof_upstands.py, reconstruction_release_building_probe.py, test_reconstruction_hybrid.py and queue/log.
**Next:** inspect existing H/I/J real outputs and native-vs-median counts on the exact diagnostic head; only propose a bounded upper-mode fallback if mixed-bin masking is actually material and independent evidence can validate it.

## 2026-12-16 — FORGE NWE-RECON-35: independent secondary DOM proposal

**What / Why:** phase 34 local REPORT.md and hosted 49758554516 agree on 14/53 closed previews (6/40 centre, 8/13 Ramstad), zero upstands, five supported Ramstad edge strips (10.349 m²); 69 tests and all seven hosted workflows green. Local report claims 417/5-pkt layers were not compiled, but inspection of exact 9e73ddb source shows B through J already add available roof_lidar_secondary, roof_dom_secondary and roof_dtm_secondary. These are conditional donors (DTM not a roof donor), not unconditional use of every point. Do not mistake their presence in the archive or manifest for successful admission. Local measured H recovery median masking 88/1021 centre and 24/616 Ramstad; component-size 47 and too-few bins 27 across disjoint area recovery attempts. Main roof coverage/segmented holdout remains higher priority than chimney classification.
**Changed:** opt-in K fallback after J, only unresolved objects; one deterministic secondary DOM proposal, paired same-dataset/epoch DTM, primary ground unchanged, conservative 0.5m donor support floor (assumption, not native resolution), explicit epoch and photo ground-control checks. Fit donor using existing segmented model gates, validate independently on distributed native current photo, every modeled region and all observed photo raster cells, reject nonroof contradictions, secondary DTM disagreement and supported same-project unclassified LiDAR disagreement. Same-project LiDAR is not independent corroboration; sparse/no LiDAR explicitly reported. No source-grid blending, no relaxed existing gates, no geometry for pipes or historical overrides. K exports separate experimental GLB and compares J shell/detail/ground hashes. Source metadata retains experiment flag.
**Result / evidence:** new regression exercises consistent donor, shifted photo, conflicting LiDAR, sparse photo, low photo, ground shift, temporal reversal and missing LiDAR/control; CI on new head pending. No new real coverage claimed. Local report did not include actual GLB/images; visual comparison not inspected.
**Next:** inspect K per-object outcomes and exact J/K geometry hashes on real release data, especially how many failures are attributable to current-photo spatial support vs donor model quality; no additional arm until measured.


## 2026-12-16 — FORGE NWE-RECON-35 review: enforce donor artifact/epoch separation

**What / Why:** QA F2 found that K's "independent" donor validation accepted a donor with identical epoch interval and surface identical to the validating photo, because `_epoch_compatible` permits equal intervals and the CLI only checked donor DOM↔DTM parity, never donor provenance against photogeometry. Harden the opt-in experiment: `donor_provenance_independent` requires donor `dataset`, `snapshot` and `sha256` to all differ from the validating photogeometry before K candidacy (otherwise the attempt reports `secondary-donor-not-independent-of-photogeometry`); `secondary_roof_preview` rejects donor intervals that are not strictly older than the photo interval (donor end < photo start; `donor-epoch-not-strictly-older`). This enforces declared source-artifact and epoch separation from release metadata; it does not authenticate actual flight separation. No thresholds relaxed, no geometry/ground policy change, K remains opt-in experiment-only.
**Result / evidence:** `test_reconstruction_hybrid.py` 31/31 OK (20.766 s) including the new strict-epoch assertion and provenance helper test; QA adversarial `test_equal_epoch_surface_identical_donor_is_not_independent` and `test_k_does_not_mutate_ground_or_ground_the_shell_on_dtm` passed against lead code in an isolated copy. Real K run 49808963444 was still `in_progress` at check (head `1c8cb85`, started 2026-12-16T14:09:41Z); no K result claimed.
**Changed:** `reconstruction_secondary_roof.py`, `reconstruction_cli.py`, `test_reconstruction_hybrid.py`, `docs/multisource-reconstruction.md`, queue/worklog. No thresholds, ground, geometry or production admission changed; no push/merge.
**Next:** QA verifies the F2 commit; then read the finished real K run 49808963444 and compare J/K hashes and rejection reasons against the predicted gate-2 block before any further phase-35 arm.

## 2026-12-16 — FORGE regression investigation: historical previews, control context and rejection evidence

**Evidence:** exact head `6c6e81f`, real run 49837311061: A–D 12/53, E 13/53, F–K 14/53 (centre 6/40, Ramstad 8/13); no lost closed IDs across these variants. All 39 K proposals rejected at unverified-photo-ground-alignment, before donor fitting. H unresolved attempts: centre 88/1021 and Ramstad 24/616 positive bins lost to median; these are not classified chimneys. Historical user-library screenshot named NWE-620bc07-Ramstad-tun.png was created 2026-12-15 15:05:53 UTC, near commit 620bc07 (15:02:41 UTC); the earlier before/after image explicitly labels two replaced and four retained buildings. Visual completeness is not equivalent to new source-validated reconstruction. Historical Phase 15 local report used 45 m context; release probe used 12 m while local spatial control queries 35 m and uses 5 m blocks. This is a context-truncation risk, not yet an established cause of the 39 K rejections.
**Implemented:** 4192a34 spatial control reason/counter diagnostics without gate relaxation; 01e1fbd per-building rejection traces; 8fae2ca + 42d148a strict donor epoch eligibility before deterministic ranking, regression 497cac0; dfe2e95 + 8b7755b + 6da5269 expanded control context with fixed historical selection/ownership, 40 m PR evidence and original halo for replay. Replay now keeps extended mode and compares construction GLBs; exact historical A–C/A–J variant replay and diagnostic-only metadata comparison remain unresolved. No production admission or change to acceptance thresholds.
**Validation:** source review and targeted tests added; current synthetic and real runs not complete at inspection. Latest full real baseline above is historical, not a measurement of the new 40 m experiment. No host GPU render or exact old local manifest/artifact replay executed.
**Next:** compare 12 m vs 40 m with identical source hashes, OSM bytes and owned IDs; inspect local support/rejection reasons and geometry/no-loss per building. Recover exact 620bc07 local manifest and retained-model IDs separately; replay historical and current compiler on identical source data, distinct retained/observed/inferred states. Do not change median/roof thresholds before the measured failure breakdown. Keep standard 3×3 km target; diagnostic windows are not production acceptance.

## 2026-12-16 — FORGE phase 37: measured failure recovery L/M

**Evidence:** hosted 49871681354 exact 7daa7ba, 40 m: 14/53 unchanged, all 39 K attempts have spatial support but fail residual checks. Centre median of per-building median offsets -0.055 m, median P90 .795 m; Ramstad five medians +.22–.26 m, median P90 .35 m. Native structural failures: 32 no validated model, 3 incompatible observations, 3 point budget, 1 interior gap. Local laptop artifact not located in Git.
**Implemented:** L retries only K alignment rejections, learns scalar from footprint-excluded planar control blocks with fixed global checkerboard train/test, independent quadrant checks, nearest block, equal block weight and held-out improvement. Bounded 0.05–0.5 m experimental offset; subtract from temporary validating photo XYZ/raster only; all original secondary donor validation and primary ground retained. M after L uses native XYZ spatial-bin piecewise model, up to 250k original returns and 100k bins, existing holdout/topology/support gates plus full raw-bin, raw-return, raster and per-region residual vetoes. A–K unchanged by default; --recovery enables L/M, hosted workflow enables it, historical variant limit derived for replay. L/M require identical previous shell/detail/ground hashes. No surveyed registration, XY correction, chimney classification or guaranteed recovery.
**Validation:** targeted fixtures added, CI pending; no local execution or new real coverage claimed. Point cap is not a measured 3x3km resource budget.
**Next:** inspect exact L/M real evidence and no-loss gates; distinguish validated translation from donor-fit/current-photo disagreement and native segmented model failures.

## 2026-12-16 — FORGE phase 38: local native support TIN

**Evidence:** exact 7b65366 hosted 49889995668 and 49889995603: 7/7 workflows, 75/75 synthetic, A–M 14/53, zero lost. L validates three Ramstad ground offsets .225/.24/.23 m; remaining donor gates reject secondary ground disagreement, DOM fit and nonroof respectively. M rejects 22 global holdout, 10 nonroof, 5 sparse, 1 local holdout, 1 edge holdout. Many failed global roofs have 78–98% support; no point-budget rejection. Phase36 hinge refinement remains separate; no duplicate angle search.
**Implemented:** N retries only global/local/edge model-validation failures, using native equal-area bins and locally triangulated height field. Fixed spatial fold rebuilds the entire roof including edge estimates without held-out bins; full domain, local holdout, raw/raster, slope, ground and shell checks. No unsupported holes, no source conflict overwrite or inferred discontinuity. A–M paths unchanged; exact no-loss shell/detail/ground checks include N. Recovery option now A–N; replay supports historical limits. Test fixture for smooth local roof and negative cases. No new source or geometry claim. Local TIN is an experimental height-field preview, not a semantic roof-plane or chimney model. Internal fold is not independent acquisition and previous M failure selected the objects.
**Validation:** tests queued on new head, no measured new real coverage yet; per-object resource cap 12k bins, 250k raw, 4k boundary; not a measured 3x3km budget.
**Next:** read N outcomes; if edge or topology rejects, inspect actual triangles and source support rather than widening gates. Separately obtain historical exact local artifact.

## 2026-12-17 — FORGE phase 39: focused real regression and TIN boundary correction

**Evidence:** exact e86ffef, hosted 49918191147 and 49918191242: 76/76, 7/7, 14/53 unchanged; N 24 attempts: 20 holdout boundary gaps, 3 unstable holdout edges, 1 median outside footprint. Full compile ~51 min. Repeated cumulative historical arms dominate runtime, not N itself.
**Implemented:** PR real-source workflow now fresh M/N only, two independent area jobs in parallel, identical in-job inputs and full owned-ID/shell/detail/ground comparison; cumulative flags A–L applied but not recompiled. Full A–N and exact replay remain manual workflow_dispatch, no claim focused equals full validation. Cancel superseded PR runs; dependency cache only, no geometry cache. Focused --first-variant M --last-variant N also usable locally; expected speedup from 28 area-arm compiles to four, parallel areas; actual wall-time pending. N fixes concave median by actual same-bin XY/Z return, preserves perimeter bins in interior holdout, locally withholds bins for boundary plane, computes actual raw support distances (unchanged .75m cap) and reports full vs held-out gaps; no invented outline, no loosened geometry error limits. Added negative true-edge-hole and focused no-loss tests. Existing full workflow retains previous acceptance criteria. No XY registration or chimney recovery in this task.
**Validation:** targeted tests and real focused CI pending; no new real coverage or speed measurement claimed. Focused runs fetch current OSM once per area; exact across-commit replay requires archived OSM, and full comparison remains required before promotion. Standard extent 3x3km unchanged.
**Next:** inspect focused timings and N per-object observed-vs-withheld boundary gaps; only then address actual footprint/roof alignment.

## 2026-12-17 — FORGE phase 40: adaptive local edge model

**Evidence:** 46c3f4a focused run 49929570474, 77/77 synthetic, Ramstad M 32.148 s + N 31.743 s = 63.891 s compiler time, 8/13 unchanged, no loss. N Ramstad: one genuine measured boundary gap 0.8108 m (two samples) and three unstable boundary fits despite raw max gaps 0.677/0.221/0.352 m. Centre was still running at inspection; no claim about its outcome or overall speed.
**Implemented:** bounded local continuous hinge candidate after existing edge estimators fail. Fixed independent local spatial train/validation/test; training-derived ridge positions, training-only candidate screen, separate validation and untouched final test, all-bin residual, gradients and nearest support height checks. No changed gap cap (.75 m), residual cap (.35 m), shell or terrain gates. Failed edge world XY and actual nearest distances reported; real gaps remain unresolved. Only N changes, M/N focused jobs retained. Added positive local hinge, contradictory observations and missing support test. No exterior-point adoption, XY registration or chimney classification yet.
**Validation:** targeted CI pending, no newly recovered building claimed. Standard 3x3 km still unchanged; full regression required before merge.
**Next:** inspect centre and new N results; if actual boundary gaps dominate, test neighbour-excluded exterior support or footprint provenance independently rather than widen gap thresholds.

## 2026-12-17 — FORGE phase 41: two-sided edge support and FKB reference gate

**Evidence:** 417267a, 78/78 synthetic; focused Ramstad run 49932299741 8/13 unchanged, N genuine gap plus nearest-height, independent holdout and no-model rejection. Centre still running at inspection. Official FKB WMS metadata 84178e68-f40d-4bb4-b9f6-9bfdee2bcc7a: daily, PNG/JPEG, CC BY 4.0, scales larger than 1:12000. Underlying FKB-Bygning 8b4304ea-4fb0-479c-a24d-fa225e2c6e97: 2.5D roof edges/ridges/breaks, restricted vector access, updated 14 Dec 2026. Kartverket terms updated 23 Nov 2026: Geovekst WMS as-is display allowed; other use/copy requires rightsholder permission. Live capabilities unavailable from chat web and container DNS; do not claim layer IDs or map content retrieved.
**Implemented:** O retries N edge failures with native same-campaign exterior bins within 1m, excluding holes, neighbours + .25m, shared interior bins and mixed-height cells. Fit local plane with disjoint per-side holdout and all-bin, gradient, nearest-height checks. Only boundary estimates use exterior; interior mesh, coverage, raw/raster, terrain, shell and prior geometry gates retained. Focused N/O CI; full A–O manual. Separate WMS probe runs GetCapabilities then a bounded GetMap smoke test on a discovered building layer, produces metadata only, no map image persisted or used for geometry. WMS visual reference only pending rights confirmation; no vector reconstruction from WMS.
**Validation:** new tests and hosted probe pending; no new buildings or actual FKB imagery verified. No production promotion; standard 3x3km unchanged.
**Next:** check WMS capability/map response and O no-loss results. Obtain permission or licensed vector sample before using FKB geometry as compiler input.

## 2026-12-17 — Ramstad FKB reference comparison

**Evidence:** c2ff979 N/O run 49934374741 success: Ramstad 8/13 unchanged (46.04+46.01s), centre 6/40 unchanged (208.671+205.806s). Ramstad O: 3 mixed-height exterior-bin, 1 exterior point budget. All eight workflows green. Prior WMS smoke 49934374624 verified a PNG response, but selected fkb_bygningsmessigeanlegg, not the building layer. Official WMS catalogue 84178e68-f40d-4bb4-b9f6-9bfdee2bcc7a lists open CC BY 4.0 map service, daily, PNG/JPEG; Kartverket terms https://www.kartverket.no/api-og-data/vilkar-for-bruk (23 Nov 2026) specify Geovekst WMS as-is display, permission for other copying/use. FKB 5.0 photogrammetric registration instructions distinguish roof outline from wall/other delineation. No WMS digitization authorized by this work.
**Implemented:** pin exact previous successful Ramstad artifact (run 49934374741, head c2ff979), verify OSM and normalized footprint hashes, ownership, unchanged ground. Generate identical metric square extents for all owned buildings and each unresolved building; request actual fkb_bygning, bygning, bygningsavgrensning maps; record PNG dimensions, response hash, URL only. Generate side-by-side HTML showing unchanged remote live WMS images and own OSM outlines/failed-edge markers, no WMS image persisted or vectorized. No geometry modifications. Separate CI job with targeted unit checks and artifact. Raw native-point overlays not included; recorded edge failures are not raw point cloud. Map content requires visual inspection; HTTP/PNG success does not establish coverage or correspondence. Exact reference run available for 7 days.
**Next:** inspect reference comparison, distinguish potential footprint reference mismatch from height conflict; obtain permission or open vector data before geometry extraction/production use. Do not modify canonical footprint on visual assumption alone.

## 2026-12-17 — FORGE phase 43: native footprint sensitivity against FKB reference

**Evidence:** FKB review run 50059663286 passed 2 tests and 13/13 PNG requests (three overview and ten detailed), 13 owned, eight exported. Image content not inspected; WMS not used as geometry. N/O remains 14/53. **Implemented:** separate fast native sensitivity experiment pins actual Ramstad release/OSM/owned IDs, extracts verified sources, compares fixed translations up to 1m and +/-0.5m buffer against equal-area photo high/low proxy bins, fixed spatial training/holdout, separate older classified LiDAR 416/417 checks; no neighbour expansion, no altered geometry. Unknown/vegetation/ambiguous height bins do not vote, and insufficient classified controls remain unresolved. Existing FKB reference is unchanged. Source years/epoch differences can confound comparison; not wall/roof survey. This diagnostic does not modify compiler, runtime or source. **Validation:** synthetic shift/conflict/mixed tests and real focused workflow pending; no results claimed. **Next:** inspect per-building evidence, only consider additive geometry proposal if supported; avoid treating classification disagreement as coordinate shift proof. O global mixed-bin veto is separately open.

## 2026-12-17 — FORGE phase 44: semantic FKB audit

**Evidence:** native sensitivity 50060924234 passed; 3.87s analysis, 8/13 photo hypotheses improve >=5 percentage points in both folds; 3/5 unresolved share -0.5m west and +0.5m buffer, heldout gains 6.71/7.23/8.45 pp. Both 416/417 have zero eligible class-6 high bins for all 13. Absence of class 6 is not absence of roofs; previous control is incomplete. Two other unresolved photo hypotheses fail heldout. Do not adopt offsets. FKB 5.1.1 product model distinguishes roof boundary, wall/foundation, descriptive roof lines, attached objects including veranda; no dedicated chimney type found. Source https://dokument.geonorge.no/produktspesifikasjoner/fkb-bygning/Versjon%205.1.1/index.html and https://www.kartverket.no/api-og-data/vilkar-for-bruk .
**Implemented:** live capabilities hierarchy/style/CRS/queryability audit, all relevant layer PNG response checks over identical Ramstad bounds, reference-only gallery and bounded public identify metadata test (field names/types only, no coordinates or attribute values saved). No WMS pixels persisted or traced. Fixed previous WMS review test discovery inadvertently picking compiler-dependent sensitivity test without compiler install. No canonical geometry changes. CI pending; actual visual content still not inspected.
**Next:** verify actual advertised layers; use separately licensed native DOM and unclassified LiDAR as explicit nonsemantic geometric support, not class-6 substitute. Build semantic roof-plane graph with attached detail separately, not a single global height field. FKB use beyond unchanged map reference needs clarified rights.

## 2026-12-17 — FORGE phase 45: scoped surface conflict and independent-source diagnostics

**Evidence:** fcf8bd5 FKB audit verified 9/9 map responses; native N/O real tests and sensitivity successful. Preview3 failed upstream HTTP504 then missing manifest, not proven geometry regression. Prior Ramstad O 3 global mixed-height vetoes; a mixed cell anywhere in the exterior halo can reject an unrelated supported roof edge. **Implemented:** additive P retry only on O mixed-cell failure. Preserve original mixed-return XY and refuse any used exterior edge estimate with mixed returns in its local fit radius. Do not median-collapse mixed cells or change O, interior support, geometry tolerances, ground or prior shell/detail hashes. Focused O/P, full A–P manual. Separate sensitivity experiment audits the frozen photo-selected shape against unclassified elevated LiDAR proxies and paired DOM-DTM at conservative >=1m support. Keep classified control separate; same-project LiDAR and DOM not independent, no automatic shape admission. Unit tests for near/far mixed conflicts and DOM proxy. **Validation:** new CI pending; no geometry gain claimed. FKB remains reference-only; no new source licensing assumption. **Next:** evaluate P actual outcomes and source proxy results; advance component graph/roof-break segmentation based on those measured conflicts, not another global tolerance adjustment.

## 2026-12-17 — FORGE phase 46: connected native roof component graph

**Evidence:** 6fbdc9e Ramstad O/P 8/13, 31.027+31.149s, no loss; three global mixed-cell rejects now reach genuine local fit failures (insufficient exterior support, interior P90 .373, local mixed returns). 79/79 synthetic, previous preview3 HTTP504 resolved. Native sensitivity 50070194937: all four older LiDAR/DOM proxy scores decrease for each of the three photo-favoured unresolved shape hypotheses; no shift/buffer adopted. Survey epoch/representation remains a confounder. **Implemented:** standalone native roof graph on pinned Ramstad release and OSM; train-only local robust planar seed, connected spatial support, greedy bounded plane extraction, XY-only assignment (never height-selected holdout), independent spatial bin and all original raw return residual audit, per-component scores, contact pairs classified as possible continuous break, height step or ambiguous contact, compact elevated component hypotheses without chimney labels. Own-source SVG support visualization and JSON, no mesh or source modification. Separate quick workflow and gable/step/contradiction/determinism tests. FKB remains separate as-is reference; no map-derived geometry. **Validation:** pending new CI; .24m bin is an experiment, not measured survey precision, sample coverage not footprint coverage. Components are not closed roofs or authoritative breaklines. **Next:** inspect real component coverage and local residuals; derive supported polygon partitions and shared-boundary topology only after graph evidence, with additive shell regression.

**Phase 46 synthetic correction:** f83b77c run 50071362078: 2/3 tests passed; gable plane extraction succeeded but contact classification failed, so real stage was skipped. Contact midpoint differences are not necessarily roof step heights; compute analytic intersection of neighbouring planes, require P90 XY distance to training contacts <= min(.5m,2 cells) and supported line span >=2 cells. Keep residual and sample coverage limits unchanged. Report inferred line segment and distance, not surveyed breakline. Step negative control must not be called continuous. Retest pending.

## 2026-12-17 — FORGE phase 47: reset baseline, photo-first observed surface

**Evidence:** fe79c3c component run 50071734313 3/3 synthetic, 8.982s real, 99 planar hypotheses/111 contacts; only one of 13 supported overall, all five unresolved remain unresolved. O/P remains 8/13 (46.127+46.364s), no loss. Earlier older source proxy scores oppose photo-favoured footprint hypotheses; do not treat historical disagreement as proof current roof is wrong. Source_record uses release-declared project year intervals 2015 (416/417), 2022 (5679/5997), exact local acquisition dates not verified. FKB datafangstdato refers to acquisition, not update date; FKB 5.1.1 and Kartverket terms checked 2026-12-17, restricted vector access and separate permission for copying/other use of Geovekst WMS. No verified FKB local acquisition date or XYZ lines. **Audit:** roof_epoch_decision requires consistent cross-sensor ground control and an already inferred roof before preferring newer photo. Existing roof alternatives are clipped to map outline before fitting; observed geometry vs closed-shell admission conflated in user-visible count. **Implemented:** isolated photo-first open-surface baseline over identical Ramstad reference bounds, no footprint clipping, no historical roof veto, no WMS-derived geometry. Raw original XYZ point cloud plus actual observed representative per .2m bin triangulated with .65m edge and slope limits, mixed-height bins as barriers, disjoint bin holdout with coverage and residual; separate 2015 clouds. PLY local ENU and explicit origin/provenance, per-building OSM reporting only after mesh. No canonical changes; open mesh not building or survey. Tests for gap, mixed-height barrier and original vertices. **Validation:** CI pending. **Next:** inspect raw photo/mesh against FKB as-is reference before adding topology/closure; seek licensed FKB vector sample and per-object dates. No further A-P fallback stacking until baseline reviewed.

**Phase 47 correction:** 50073653800 passed 2/2 unit tests; real ingest rejected the square review extent outside the old reconstruction grid. Expand the read-only ingestion grid on the same metric lattice, bounded to 3000 cells per axis; no fabricated coverage or changed output bounds. New hosted test pending.

## 2026-12-17 — FORGE phase 48: extract observed building-area surface patches

**Evidence:** b71b668 run 50073897748 success, 2/2 tests, 505235 raw photo returns, 501549 vertices/977541 triangles, same-campaign holdout coverage 96.27%, RMSE .0849m/P90 .01216m, 26.289s; five unresolved have 9847 raw returns/18291 triangle centres inside map outline. No general data shortage established, no semantic roof classification. All eleven workflows green, O/P remains 14/53. **Implemented:** exact successful mesh reuse (run/head checked), source/archive/OSM identity and PLY count checks, DTM-only relative-height selection of existing elevated triangles, bounded .8m attribution margin, preserve holes and exclude neighbouring footprints + .15m, whole face coverage rather than centroid, original face ownership disjoint. Compute projected area intersection, edge-connected components and open-boundary lengths. Per-building open PLY, own-source orthographic/oblique SVG and live unmodified FKB side-by-side at same top extent. No refit, no walls, no historical roof veto, no FKB extraction or semantic roof label. **Validation:** focused synthetic tests and hosted run pending. **Next:** inspect actual patch components and gaps, use observed surface as basis for supported boundary/closure experiment; never equate open patch with closed building.

**Phase 48 correction:** initial 50086906780 synthetic suite 2/3; exact .15m neighbour boundary was excluded by floating-point rounding. Add 1e-8m predicate tolerance only. Exclude shared halo area symmetrically except own core; exclude neighbour core + .15m as before; expand neighbour search to 1.8m, test disjoint ownership. Correct top-view scale to exact WMS extent and RGB serialization. Real run was skipped; retest pending.

## 2026-12-17 — FORGE phase 49: diagnostic closure of observed photo patches

**Evidence:** 12441ad phase 48 run 50087196569, 4/4 unit tests, 2.915s, 13/13 patches, 19616 faces on five unresolved. Dominant core coverage 86.715%, 94.157%, 95.971%, 90.732%, 61.225%. Baseline failed Unreal adapter real Nannestad package integration; cause not yet established, other 11 workflows green. **Implemented:** exact phase48 PLY/hash/owned IDs verified; choose dominant connected top by core intersection, require >=85% observed area (experimental selection, not quality promotion), keep top XYZ/triangles unchanged except orientation. DTM sample at each retained vertex, bottom reversed, oriented boundary walls; reject overlapping projected faces, pinched boundaries, invalid ground, edge incidence or vertex link failures, disconnected shells and volume-integral mismatch. Interior holes remain explicit vertical voids, disqualify building review rather than invent roofs. Export diagnostic PLY only, no collision or canonical admission; report retained/discarded faces, voids and inferred walls. FKB reference remains separate. **Validation:** four synthetic tests and real run pending. **Next:** inspect actual closure/void evidence and plan source-supported small gap completion, with distinct wall and roof boundary semantics.

## 2026-12-17 — FORGE phase 50: actual local geometry inspection and roof-core evidence

**Evidence:** phase49 run 50091695539 4/4 tests, five diagnostic volumes for already exported buildings only; all five unresolved remain. Four fail pinched boundary (8/8/4/7 holes, total areas 2.369/1.054/.292/2.461m2), fifth fails dominant area. Baseline now green. Downloaded exact phase47/48 and prior O artifacts into local analysis container and rendered five real PLY surfaces. They show draped edge transitions, local holes and mixed roof/facade surfaces; not a shortage of all roof measurements. **Implemented/tested locally:** fixed .8m XY inset, disjoint spatial folds, robust train-only planar and asymmetric gable candidate selection on validation, final test and per-side residual gates. Preserve every edge/interior residual as evidence; model-supported original triangles selected only after frozen validated core, no new vertices or walls. Real replay five unresolved: 1447548857 validated plane, 150 interior observations, 23 held-out, RMSE .121831m/P90 .151393m, 149/150 interior within .35m, boundary RMSE .633m. 668/1091 original faces retained, 68.43% OSM footprint projected coverage; 423 excluded but original patch preserved. Other four core RMSE .772/.564/.789/1.015m, unresolved. Plane synthetic passed and contradictory core rejected locally. Added independent hosted replay on pinned artifacts with face-preservation unit test and actual SVG outputs; pending. No canonical shell admission, no FKB extraction, no surveyed accuracy claim; core validation is same-source interpolation hypothesis. **Next:** use validated plane as local component evidence and segment remaining complex cores with explicit independent per-component coverage, not extrapolate model across unsupported boundaries.

**Phase 50 follow-through:** local exact artifact replay with bounded XY binary planar partitions (max12 leaves, train/validation selected, test XY only for support counts, test Z untouched until evaluation; local test-block P90 gate). Five unresolved now have 4/5/1/3/5 individually supported planar regions respectively; 2536/1157/668/725/1551 exact observed faces retained (40.05/17.22/68.43/20.63/41.16% projected map area); accepted-region held-out RMSE .1274/.1123/.1218/.1139/.1476m. These errors apply only to accepted regions; all unsupported portions remain explicitly unresolved. Synthetic two-plane step passed, mixed-height negative rejected. Rendered actual original vs supported faces, no geometry fabricated. Additional local plane-compatible rectangle boundary experiment for 1447548857 increased heldout balanced accuracy .808 to .851 but precision only .766; no change to map outline or roof domain admitted. Not publishing that optimization as geometry. Hosted region replay pending. Next: use independent roof boundary and per-component continuity evidence to improve coverage; no new complete shells.

## 2026-12-17 18:52 CET — FORGE phase 51: additive local roof support

**Why:** phase 50 hosted 50094958175 confirmed 3/3 tests, 18 supported regions, 6637 original faces. Fixed global partitions discard locally smooth measured areas. **What:** fixed 1.6m XY blocks, training only within .8m inset, robust plane with separate spatial validation/test and full core residual, edge-band observations separate, .65m nearest training support. Existing .35m residual limits retained; cross-block faces require all touched planes agree within .2m and each vertex is supported. Exact prior face lineage and union; no removal or invented triangles. **Result:** local replay on exact downloaded phase47/48/50 artifacts (five unresolved): 20/29/3/9/15 supported blocks, added 653/2142/0/436/310 faces, total 10178 vs 6637 (+53.36%); projected coverage 51.59/51.07/68.43/33.56/49.89%. Two synthetic tests passed locally (plane and conflicting returns; exact lineage). Actual before/after renders produced. This is post-selection support on the same 2022 source; not independent survey accuracy, not classified roof, no wall/closed/collision admission. Local block sizes and seam threshold are experimental choices; no FKB-derived geometry. Hosted replay pending. Prior preview1 failed network unreachable; baseline Unreal adapter failed GitHub 403 rate limit; other 12 workflows green. **Changed:** new local support module, runner, tests, dedicated workflow and docs. **Next:** distinguish roof-edge geometry from facade transition using independently supported boundary segments, then connect continuous regions without covering genuine steps.

## 2026-12-17 22:55 CET — FORGE phase 52: anchored measured-face continuation

**Why:** 50120008112 phase51 hosted pass confirmed 2/2 tests, 10178 faces, no loss, .653s. Phase51 masks omit many continuous local surface patches. **What:** fixed .8m-spaced local windows, 1.2m radius, train-only robust planes; validation/test and complete-window residual <=.35m, separate edge-band test, <=.5m train support distance, exact source faces and shared-edge graph connectivity to frozen phase51 anchor faces (>=3, local gradient agreement <=.35). No recursive propagation, no extrapolated faces, no changed footprint. **Result:** local replay exact downloaded prior artifact 17147647473 and phase47/48 PLY: 13981 vs 10178 original faces (+3803, +37.36%, 1711 new edge-band faces), per-building 4049/4989/743/2056/2144; projected coverage 66.80/77.79/77.92/60.08/57.85%; no prior loss. Four local synthetic tests passed (continuation, conflicting observations, step, missing anchor). Actual oblique before/after PNG rendered. Visual inspection shows residual draped fascia/edge transitions even among newly supported faces; these are locally supported measured surfaces, NOT verified roof semantics. Same-source holdouts reused during development; no independent survey claim. Experimental spacing/radius/gradient choices. Phase51 prior preview3 failed WCS capabilities empty, baseline and 13 other workflows green. **Changed:** separate phase52 prototype, hosted replay and docs. **Next:** classify observed edge transitions using supported roof/side planes and explicit uncertainty; do not close shell from these masks alone.

## 2026-12-18 — Codex Astra 6.3 preservation checkpoint
User identifies Codex work as breakthrough. Preserve exact checkpoint d76e47b2da4ee2f9602f44adcfd2a319f4e4ef6f (parent b9abef7324460917f5f2b906502dad6d13c82902), including all 32 changed files; detailed commands and metrics in docs/multisource-reconstruction.md at that SHA. Do not replace this with phase52 face-count optimization. Key changes: shared 20cm phase47 grid; bounded pinch fan trimming with original face IDs, coverage/manifold/volume rechecks; native five-order inventory with CRC/SHA and additional photo-5997; photo-5679 primary, project-specific DTM/DOM and LiDAR 416/417 corroboration; R7 bounded moving planes and historical ridge proposals refit to photo; separate photo-era domain hypotheses, step support and shell residual experiments (R8 unfinished); live FKB reference only. Reported local closure 5/13 -> 11/13, R7 12/13 + 7/7 separate address sample, nine + two pass elevated-point diagnostic criterion, five + zero all-point criterion. No runtime approval. Edge errors dominate; 488144987 temporal conflict remains unresolved. Preserve R7 baseline and replay exact source inputs, compare R8 independently, no Ramstad-specific production rules. These are Codex-reported results read from committed documentation, not independently rerun in this session.

### 2026-12-18 · Local PR 91 review

Reviewed da6e1f5 and corrected TIN edge sampling, additive detail comparisons, disconnected edge support and absent photo handling. Focused O and P replay each exported 8/13 at Ramstad and 6/40 on the centre subset. Regenerating R7 and R8 preserved the PLY and input reports. See multisource-reconstruction.md for the separate 228-building display candidate and 1 km measurement experiment. Local checks passed for 261 compiler tests and 68 prototype tests. No hosted result or publication for these changes.

### 2026-12-18 · FORGE display materials

Connected the Nannestad diagnostic export to the local #92 registry and #93
palette and procedural maps. The display candidate preserves 228 IDs in Blender
and passed 7096 structural checks. Chrome inspection included layer toggles,
a live FKB comparison and an offline view. See multisource-reconstruction.md.
