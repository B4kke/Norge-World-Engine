# 06 — Active task queue

This file is the **current execution queue**. Historical queue states remain in Git history and the archived Drive logs; do not append old status prose here.

## FORGE display follow-up

Measure the cost of the v6 material primitives and batching in the target
renderer before considering a production export. Keep per-building picking
and the three independent diagnostic layers intact.

## Priority rule

The next task must advance the Unreal Nannestad milestone in `docs/09-unreal-game-plan.md` unless it discovers a genuine hard dependency. Do not let unrelated whole-Norway, multi-tile, device or source research displace the active vertical slice.

## Known proven foundation — do not re-prove by default

- single-tile real Nannestad DTM1 compiler/runtime artifact: PASS;
- real compiled NVDB roads: PASS;
- real compiled OSM building footprints: PASS;
- runtime-verifiable world-artifact provenance in Node + real Chrome: PASS;
- world-artifact browser path with zero raw Kartverket/NVDB/OSM acquisition calls: PASS;
- module DedicatedWorker terrain mesh path: PASS;
- scheduler/cache/resource lifecycle roundtrip for the accepted terrain tile: PASS;
- high-precision Float64 world state + render-local Float32/origin invariants: PASS;
- deterministic verified NWE → UE Landscape/runtime package: PASS outside UE;
- UE 5.8 C++ project, explicit georeference, bootstrap and third-person character: IMPLEMENTED / WINDOWS EDITOR COMPILE OPEN;
- Three.js ground renderer adapter over renderer-neutral buffers: PASS in hosted Chrome/WebGL2; hosted WebGPU device evidence remains unavailable and is not claimed as performance proof;
- walking-distance renderer-only terrain PBR/detail over unchanged accepted DTM geometry: PASS / merged PR #70;
- connected renderer-side road surfaces over 246 accepted compiled NVDB paths: PASS / merged PR #73;
- polygon-safe batched building walls/roofs over 135 accepted footprints: PASS / merged PR #74;
- licensed animated KayKit Knight humanoid with fail-closed idle/walk state: PASS / merged PR #75;
- renderer-neutral character world-transform contract: PASS / merged ATLAS PR #72;
- ATLAS-backed character movement, accepted-DTM grounding, renderer pose binding, keyboard/touch controls and third-person follow camera: PASS / merged PR #77.

### Historical web renderer-asset network boundary

`P0-GROUND-05` currently loads the CC0 KayKit Knight from an immutable commit-pinned `raw.githubusercontent.com` URL. This is an explicit renderer-asset runtime dependency, **not** raw geodata acquisition. The existing injected world-artifact `fetchImpl` audit does not enumerate GLTFLoader's separate request, so do not claim that the seven audited world-artifact requests are the browser's entire network surface. Vendoring/promotion into an NWE asset pipeline is later hardening work, not a blocker for the current single-character P0.

## Historical agent capability maintenance

- `AGENT-SKILLS-GPU-01` — **COMPLETED / MERGED PR #76**: ten upstream Three.js skill concept areas were adapted into renderer-neutral NWE GPU skills. WebGPU is first-class, WebGL2 remains fallback/baseline, and Three.js/TSL stays presentation-only.

---

# P0 — UNREAL NANNESTAD

## UE5-FOUNDATION — Deterministic adapter and game scaffold
**Priority:** IMPLEMENTED / VALIDATION PARTIAL
**Owner:** LUMEN
**Status:** Python unit PASS + real pinned-snapshot package PASS; UE Editor unavailable in the current environment; PR #84 integration dependency repair complete, merge and CI pending; follow-up branch `agent/lumen-unreal-packet-integrity` adds fail-closed packet SHA-256 verification, a verified level-script enum fix and self-contained setup (PR dependency on #84)

**Implemented:** UE 5.8 C++ project; immutable Nannestad snapshot verification;
1009² Landscape derivative; 21 chunked runtime mesh packets; explicit
EPSG:25832/NN2000 mapping; third-person Quinn character; collision bootstrap;
Lumen/VSM atmosphere; Open World level and Windows setup automation.
Fail-closed hardening: every mesh packet is SHA-256-verified against the derived
package manifest before decoding (engine-bundled OpenSSL 1.1.1), and the level
script now uses the only group-driven `TextureFilter.TF_DEFAULT` value after
`TF_ANISOTROPIC` was confirmed absent from the UE enum surface.

**Truth guard:** road widths and most building heights/roofs remain visibly
classified presentation fallbacks. No photorealism or UE compile claim yet.

## UE5-RUN-01 — Windows compile, map creation and PIE evidence
**Priority:** 1 — ACTIVE / START HERE
**Owner:** LUMEN + SENTINEL
**Status:** WAITING FOR UE 5.8 WINDOWS RUNNER

**Acceptance:** clean setup script run; Editor target compiles; Open World map is
created; Quinn spawns/animates/moves/jumps; real terrain/building collision
works; 21 packets load; no raw geodata request occurs; frame/log/performance
evidence is retained.

## UE5-LANDSCAPE-01 — Native Landscape/World Partition bake
**Priority:** 2 — after UE5-RUN-01
**Owner:** LUMEN + ATLAS
**Status:** DERIVATIVE READY / EDITOR IMPORT OPEN

**Acceptance:** generated `.r16` imports with the recorded scale/location and
north/south orientation; representative height samples match DTM1 within the
recorded quantization bound; native collision replaces bootstrap terrain only
after parity.

## UE5-VISUAL-01 — Production realism pass
**Priority:** 3 — after native terrain parity
**Owner:** LUMEN
**Status:** IMPLEMENTATION SLICE READY / UE FRAME ACCEPTANCE OPEN

**Acceptance:** licensed authored PBR surfaces, source-backed Norwegian
vegetation and measured daylight lighting produce a street-level frame that is
clearly beyond baseline materials without changing geometry truth.

**Implemented slice:** four pinned local Poly Haven CC0 1K surface sets with
diffuse/roughness/OpenGL+DirectX normals; deterministic Web/UE mapping; Unreal
Epic/Cinematic quality ceilings and 75,000 lux daylight. This is material and
configuration evidence, not a UE render or exact land-cover claim.

## UE5-GEO-01 — Road/building fidelity
**Priority:** 4
**Owner:** FORGE + LUMEN
**Status:** PARTIAL PASS — BUILDING HEIGHT ENRICHMENT PROVEN / ROAD WIDTH + ROOF SHAPE OPEN

**Building-height evidence — 2026-09-15:** Kartverket NHM DOM and DTM are admitted on the exact
1 m EPSG:25832 Nannestad grid and compile into the renderer-neutral
`nwe.building-surface-artifact/0.1-candidate`. The candidate is bound to the
accepted OSM building artifact and carries only per-footprint DOM-DTM
distributions; no raw raster or renderer geometry is promoted.

The active Unreal adapter now resolves the derived transport to one immutable
commit and fails closed on artifact SHA, semantic/config identity, building
artifact SHA and calibration. Height priority is: OSM source height first;
otherwise guarded DOM-DTM p90 with >=8 valid cells, >=2.2 m and conservative
building-type plausibility ceiling; otherwise explicit fallback.

**Exact current slice:** 135 footprints = **15 OSM source heights + 105 guarded
DOM-derived presentation heights + 15 explicit fallbacks**. Current OSM roof
shape/material coverage remains 0. Pitched presentation roofs may use DOM
p95-p25 relief only for rise magnitude; roof shape/ridge/eave direction remains
unproven.

**Evidence:** `nhm-dom-building-height-proof` run `34971239381` PASS;
baseline run `34971239525` passes the active Unreal real-snapshot integration
and deterministic `all -> build` byte comparison with 105 DOM heights,
15 fallback heights and 819 vegetation instances in both builds. Overall
baseline remains red only at the historical non-active Cesium prototype build.

**Acceptance remaining:** admitted road widths/lanes/surfaces; a measured
high-confidence roof-orientation/shape source or inference candidate; exact
missing values remain explicit.

**Truth guard:** p90 height selection, plausibility thresholds, DOM relief roof
rise and fallback roof shape are presentation policies, not surveyed building
geometry.

## UE5-PACKAGE-01 — Windows packaged-build gate
**Priority:** 5
**Owner:** SENTINEL
**Status:** WAITING

**Acceptance:** Development package repeats data identity, movement, collision,
visual and performance checks outside PIE.

---

# HISTORICAL P0 — THREE.JS PLAYABLE NANNESTAD

## P0-GROUND-01 — Three.js ground-level renderer adapter
**Priority:** COMPLETED
**Owner:** LUMEN
**Status:** MERGED / HOSTED CHROME WEBGL2 PASS / WEBGPU DEVICE EVIDENCE OPEN, NON-BLOCKING

**Acceptance evidence:** accepted Nannestad terrain/roads/buildings rendered through the Three adapter; production build, provenance/decode, terrain-resource lifecycle and browser gates pass.

## P0-GROUND-02 — Terrain mesh + walking-distance material
**Priority:** COMPLETED
**Owner:** LUMEN
**Status:** MERGED PR #70

**Implemented:** worker normals/UVs, renderer-only macro variation, generated detail textures, PBR roughness/bump response and no DTM displacement.

**Truth guard:** all material/detail variation is presentation-only; accepted DTM positions remain world truth.

## P0-GROUND-03 — Road-surface meshes
**Priority:** COMPLETED
**Owner:** LUMEN
**Status:** MERGED PR #73 / ALL FIVE HOSTED WORKFLOWS PASS ON INTEGRATED HEAD

**Implemented:** connected path strips, shared corner pairs, duplicate-point removal, capped miter joins, meter-based UVs, 0.06 m renderer-only surface lift and 3.2 m renderer-only visual width fallback.

**Truth guard:** current visual width is **not authoritative physical road width**.

## P0-GROUND-04 — Building meshes + roofs
**Priority:** COMPLETED
**Owner:** LUMEN
**Status:** MERGED PR #74 / ALL FIVE HOSTED WORKFLOWS PASS ON INTEGRATED HEAD

**Implemented:** polygon-safe Earcut roof triangulation, batched wall/roof buffers, separate source-backed/fallback PBR material classes and explicit unresolved-height semantics.

**Truth guard:** unresolved building height remains unresolved in world data; 5 m height and 0.08 m ground lift are renderer-only fallbacks.

## P0-GROUND-05 — Licensed humanoid glTF/GLB + animation
**Priority:** COMPLETED
**Owner:** LUMEN
**Status:** MERGED PR #75 / ALL FIVE HOSTED WORKFLOWS PASS

**Implemented:** CC0 KayKit Adventurers `Knight.glb`, commit-pinned upstream provenance, `GLTFLoader`, `AnimationMixer`, fail-closed idle/walk clip resolution, 1.75 m renderer normalization and in-browser `idle -> walk -> idle` state probe.

**Truth guard:** model pose/spawn is renderer state. ATLAS/world state remains authoritative for position/heading.

## P0-GROUND-06 — Character movement + terrain grounding + camera
**Priority:** COMPLETED
**Owner:** LUMEN + ATLAS
**Status:** MERGED PR #77 / ALL FIVE HOSTED WORKFLOWS PASS ON EXACT HEAD

**Implemented:**
- Preview 1 EPSG:25832 / NN2000 character world frame;
- ATLAS `WorldPosition` / character-transform authority rather than Three-owned world coordinates;
- accepted-DTM height grounding after authoritative planar movement;
- explicit ATLAS `[east,north,up]` -> Three `[east,up,-north]` adapter;
- canonical positive zero in derived renderer coordinates;
- render-origin-shift regression requiring unchanged authoritative character state;
- one-way renderer pose sink into the KayKit Knight with explicit 0.02 m presentation-only ground lift;
- renderer-neutral runtime composition mapping authoritative movement to pose + walk/idle state;
- W/S + A/D and arrow keyboard controls, plus separate non-conflicting touch overlay controls;
- 3.2 m/s movement budget, 1.9 rad/s turn budget and 50 ms input-delta clamp;
- third-person follow-orbit camera with 6.5 m initial distance and +1.2 m follow target height;
- exact Chrome 1.00 m movement probe validating authoritative distance, DTM grounding, walk -> idle, renderer pose agreement and camera follow.

**Acceptance evidence:** exact implementation head `4fd753767106e3d56957ff555d7069f0c4d7e5b4` passed `baseline` run 32302005719, `world-viewer-vite` run 32302005703, `viewer-benchmark` run 32302005752, `preview1-realdata-publish` run 32302005712 and `preview3-realdata-publish` run 32302005733; merged as `8971dff662f4743be8b48302c1b4f1b286ead858`.

**Truth guard:** Three/GLTF state remains presentation-only. Authoritative position/heading stays in ATLAS Float64 world state; the 0.02 m character lift and follow-camera parameters are renderer-only.

## P0-GROUND-07 — First graphics/shader pass
**Priority:** SUPERSEDED BY UE5-VISUAL-01
**Owner:** LUMEN
**Status:** HISTORICAL MILESTONE / REFERENCE VIEWER QUALITY REFRESH IMPLEMENTED

**Implement:** bounded near-player shadows, sun/directional light, sky/fog, tone mapping, material roughness/normal variation and conservative shader detail. Prefer batching/instancing and shared materials over unique draws/textures.

**Acceptance:** screenshot/video-level output is visibly beyond debug geometry while automated sample metrics show no obvious navigation-breaking regression.

**2026-09-04 refresh:** the reference viewer now has local pinned PBR surfaces,
meter-scaled road/building UVs, low/balanced/high/ultra profiles, profile-bounded
shadows/fog/DPR/anisotropy and high/ultra TSL GTAO + bloom. Production build and
local structural/hash tests pass; exact-commit hosted browser evidence remains
the push/CI gate.

## P0-GROUND-08 — Integrated acceptance + Preview
**Priority:** SUPERSEDED BY UE5-PACKAGE-01
**Owner:** SENTINEL
**Status:** HISTORICAL / NOT ACTIVE

**Run once for the milestone:** production build; touched provenance regressions; one browser smoke for terrain + roads + buildings + character spawn/movement; zero raw geodata acquisition; backend/first-visible/frame/draw metrics where available; exact-commit Preview when deployment tooling is available.

---

# P1 — NEXT VISIBLE QUALITY

## P1-BUILDINGS-01 — Better building truth
**Status:** DOM-DTM HEIGHT + STRONG ROOF-DIRECTION HANDOFF PASS / SOURCE ROOF-SHAPE STILL OPEN

Kartverket NHM DOM-DTM enrichment is proven for the accepted 1 km tile:
132/135 footprints have usable surface distributions; Unreal currently uses
15 OSM source heights + 105 guarded DOM-derived presentation heights + 15
explicit height fallbacks.

Spatial roof analysis is also admitted as a separately versioned derived
candidate. 118 buildings can be analyzed; 53 pass the broad gable-like model
and 30 pass the strict strong-direction gate. Candidate compiler config is
`325cd39feca447c9b1a8995d805525ee9abf37359d5089e9df81069c916b8682`;
artifact SHA-256 is
`0f6eedb225821da4e0760b96cb843ec01707f99478691c85c8304d847c7270d3`.
Repeated hosted compiles over identical source hashes are byte/semantic
identical after explicit 9-decimal fit-metric quantization.

The Unreal adapter applies 10 strong directions to existing presentation
gables. It applies **0** hipped ridge replacements because every strong
candidate in the current presentation-hipped class has a concave/complex OSM
footprint; convex-hull simplification is intentionally rejected.

**Evidence:** `nhm-dom-building-height-proof` run `34981973095` PASS.
Baseline run `34981973005` passes the active Unreal unit and real-package
integration gates with deterministic `all -> build` output.

**Remaining building gate:** source/admitted roof shape/ridge/eave geometry,
multipolygon/relations and façade semantics where legal sources permit. Do not
treat fitted DOM direction as FKB `Mønelinje` or surveyed roof truth.

**Truth guard:** DOM-DTM distributions and fitted direction are source-derived;
p90 height, roof-rise proxy, fitted direction and fallback roof shape remain
explicit downstream presentation policies.

## P1-ROADS-01 — Physical road semantics
Compile width/lane/surface/intersection fields that actually support those claims; progressively replace visual fallback width.

## P1-VEGETATION-01 — Norwegian vegetation layer
**Status:** REAL-SOURCE REPRESENTATIVE ARTIFACT PASS / RENDERER HANDOFF OPEN / CANDIDATE NOT PROMOTED
**Owner:** FORGE source/compiler + LUMEN presentation

**Proven public preprocessing baseline candidate:** NIBIO `SR16V` forest polygons + NIBIO `AR50` coarse nationwide area classification/exclusion. Existing accepted NWE terrain/road/building artifacts remain separate downstream inputs; do not pretend this first representative artifact already applies precise road/building suppression or authoritative ground height.

**Source admission evidence:** `P1-VEGETATION-01-SAMPLE` passed on code-bearing head `5594fe073edf0c20b03911c56f5b454a7aba4dc9`: `baseline` run `32312909195` PASS and heavy `visual-source-probe` run `32312909181` PASS. The 1 km EPSG:25832 tile normalized 124 SR16V polygons + 15 AR50 polygons, same-cache A1/A2 was byte-identical, independent AR50 acquisitions were semantically identical after excluding only proven volatile `kopidato`, and no provider network was required during normalization.

**Representative artifact evidence:** `P1-VEGETATION-01-ARTIFACT` passed on code-bearing head `de91525ac45c4ca19eb5ed4b5fb470e2be1dbedd`: `baseline` run `32314719926` PASS and heavy `visual-source-probe` run `32314719935` PASS. The real Nannestad sample compiled 92 usable SR16V segments into 828 deterministic representative points over 516,753.05 m² after 112,923.69 m² of coarse AR50 non-forest suppression. The compiled source semantics represent 23,493.8875 modeled trees/ha-derived trees with DBH >=16 cm through weighted representatives; the representative-weight sum matches that modeled aggregate. Same normalized cache input was byte-identical, and an independent AR50 acquisition produced the same artifact semantic hash. Artifact SHA-256 is `9b20fdc38c8d672ab5d5e7c089905de477973f383caf2cc571c0e63d7ff75636`; semantic SHA-256 is `320a7e8aadc00fce2ef3912e48f64e279962c5084a89210bca853f506a2f4f1f`; compiler-config identity is `f3a3206a559c00196c2a8fc9c397697aae20bef98a25e5e598766fc4de5bd90e`.

**Candidate representation policy, not world truth:** the current config targets 16 representatives/hectare to produce a bounded proof artifact. It is a versioned representation/LOD experiment, **not** a claim that Norway has 16 trees/hectare. Each representative carries a modeled-tree weight derived from source-backed `srtrean_ge16`; changing this target changes compiler-config identity and artifact identity.

**SR16V semantics preserved:** `srtreslagsam` source classes remain 1 spruce-dominated, 2 pine-dominated, 3 conifer-mixed, 4 mixed, 5 deciduous-dominated; `srhoydem` is converted from source decimetres to metres; `srtrean_ge16` remains modeled trees/hectare for DBH >=16 cm; available lower/upper uncertainty and standard-error percentage, canopy cover, remote-sensing year and source update date remain attached to the source segment. Representative easting/northing and yaw are explicitly deterministic procedural values, not observed individual-tree positions.

**SR16V source binding:** official Nannestad municipality `3238` Atom/SOSI snapshot, source SHA-256 `09dc03637097c485d1b80a863eb1bd36a65ebc9b29c2505b0e95cc15a5533adf`. Provider UTF-8 bytes remain authoritative; a strict round-trip ISO8859-10 compatibility copy exists only because hosted GDAL/FYBA cannot open the valid UTF-8 SOSI directly.

**SR16R status:** technically attractive higher-fidelity candidate, but **not admitted as the required public baseline**. Current split-raster metadata mixes open-data and Norge digitalt license signals, while the tested legacy/open raster UUID exposes NLOD metadata but no working NIBIO capabilities endpoint. Re-evaluate only with a concrete unambiguous raster lineage + real-byte gate.

**Licensed enrichments, not baseline:** FKB-AR5 and Nasjonalt grunnkart for arealanalyse currently require Geovekst/Norge digitalt rights under the verified access model. NIBIO regional vegetation maps may enrich covered areas but are not nationwide.

**Truth guard:** SR16 does not provide authoritative individual-tree positions. The candidate artifact contains no Three.js/WebGPU object types, asset IDs, render origin or terrain Z. It also does not yet apply exact accepted road/building exclusion. Tree placement/yaw and representation density are deterministic procedural data; source class/height/density/uncertainty remain separately identifiable.

**Next integration gate — `P1-VEGETATION-01-RENDERER-HANDOFF`:** LUMEN may adapt PR #80's renderer to consume `nwe.vegetation-representative-artifact/0.1-candidate` instead of treating `nwe.synthetic-vegetation-placement/0.1` as the only accepted input. Render-local conversion, accepted-DTM grounding, road/building/spawn/slope presentation filtering, Poly Haven/other asset mapping, visible-instance budgets and LOD remain renderer/runtime concerns. PR #80's 48-visible-instance limit may remain a presentation budget; it must not overwrite source-modeled density or representative weights.

**Later compiler gate:** if vegetation positions themselves become authoritative simulation/collision state rather than visual representatives, integrate accepted road/building/water exclusion geometry into a separately versioned compiler transform and re-run provenance/determinism gates before promotion.

## P1-MATERIALS-01 — Renderer-neutral material semantics
Stable material IDs/parameters in world/runtime data; Unreal and reference adapters map them to PBR/shaders. Do not encode renderer material classes into compiled world artifacts.

## P1-IMAGERY-01 — Production imagery/orthophoto
Only after coverage, CRS, resolution, update cadence, license, attribution, preprocessing/cache and redistribution rights are proven. Runtime consumes compiled texture tiles, not raw provider services.

## P1-CHARACTER-01 — Formal locomotion/physics boundary
Entity/component movement state, animation state machine, building/road collision needs and a measured physics-library choice if required.

## P1-ASSETS-01 — Promote renderer assets into NWE pipeline
Vendor or reproducibly acquire licensed assets, retain source/license/hash provenance, and remove avoidable third-party runtime dependency where redistribution rights permit.

---

# P2 — LARGER WORLD

## P2-MULTITILE-TERRAIN-01 — Neighboring terrain source/seam gate
**Status:** OPEN / DEFERRED FROM ACTIVE CRITICAL PATH
Continue only when it becomes the active larger-world task; do not block the single-tile playable slice.

## P2-STREAMING-01 — 3×3 movement-driven residency + budgets
Reuse the existing scheduler/cache foundation. Prove bounded working set around a moving player after the player experience exists.

## P2-LOD-01 — Terrain/object LOD
Measure actual traversal and geometry pressure first; select the least expensive LOD representation meeting walking/driving error requirements.

## P2-SCALE-01 — 10×10 then 25×25
Prove RAM/GPU/network/cache costs follow active/retained working set rather than total world size.

---

# P3 — SIMULATION / ENGINE PORTABILITY

## P3-SIM-01 — Entity/simulation foundation
Deterministic tick/events, renderer-neutral dynamic entities, collision/physics boundary, vehicles/NPC-ready state.

## P3-UNREAL-01 — Minimal Unreal adapter spike
**Status:** SUPERSEDED BY UE5-FOUNDATION. The adapter is now the active runtime rather than a future spike.

---

# Explicitly not active now

- Cesium/globe UX as the primary renderer path;
- whole-Norway terrain format/LOD selection;
- repeated 3×3 terrain-source archaeology while the single-tile slice is sufficient;
- production orthophoto before license/cache rights are clear;
- full physics-engine selection before collision requirements demand it;
- networking/persistence;
- AI/NPC behavior;
- repeated manual handset validation.

# Task completion rule

A task closes when its stated acceptance passes. SENTINEL may add **one** cheap adversarial check when the claim is dangerous. Additional test/research cycles require a new failure, changed claim or materially different implementation; otherwise log the issue and move to the next priority.

### WEB-PRESENTATION-REPAIR — 2026-09-05
Atmospheric sky, terrain-triangle road draping and 1.70 m FPV implemented. Build/regressions pass; live visual/mobile acceptance and realistic building/vegetation assets remain open.

### WEB-VISUAL-PROOF-01 — 2026-09-15
**Status:** PARTIAL PASS — exact WebGL2 reference proof established; WebGPU/mobile acceptance still open.

Proven:
- exact PR-head checkout + pinned snapshot/provenance materialization in the screenshot gate;
- `REAL WORLD READY` and artifact upload pass on the exact implementation head;
- road drape triangles are normalized to positive-Y winding and the former large black triangular artifacts are removed.

Still open:
- current high-profile asphalt presentation is too dark and needs measured material/post-process calibration rather than arbitrary albedo hacks;
- source-backed vegetation is admitted by the compiler but not yet rendered in this reference frame;
- unresolved building heights/roof semantics remain visibly generic;
- physical WebGPU/mobile visual and performance evidence remains unproven.

This follow-up is **secondary to `UE5-RUN-01`** and must not block the current Unreal game-runtime acceptance gate.



## NWE-RECON-01 — Multisource reconstruction candidate (user-directed)
**Owner:** FORGE
**Status:** IMPLEMENTED EXPERIMENT / PHASE 24 BOUNDED ROOF FUSION / PRIOR 56-TEST CI PASS (b225cec) / REAL A/B/C 12 OF 53 / EXACT REPLAY PASS (c75cc6d, 6 candidates) / REAL GROUND CONFLICT RECOVERY 0 OF 16,850 / REAL DATA NOT ADMITTED
**Scope:** Direct LAS/LAZ and explicit UTM32/33 raster normalization; diagnostic LiDAR/photogeometry/DTM/DOM fusion; independently validated flat/shed/gable/hip/pyramid models and closed shells; watershed crown candidates; opt-in terrain inference and hashed grid export; composite gables/valleys, normalized photogeometry mesh rasterization and measured orthophoto footprint colour; vertical facade and cover evidence; raw 3D crown profiles and experimental GLB building/crown export; sub-metre density-aware analysis, native roof points, sparse crown support and halo tile planning; continuous error-bounded adaptive terrain mesh, protected terrain features and indexed lossless export; native classified ground TIN, spacing and gap rejection, spatial holdout and DTM discrepancy grids; hybrid per-tree asset deformation, building fidelity routing, native facade patches and source-based furniture clearance; adaptive completion, canopy inference, ground presentation masks and opt-in acquisition-aware building and canopy policy; object-local planar controls, native support coverage, shared tree validation and independently held-out piecewise roof-edge estimates; segmented roof previews, native class-0/1 roof hypotheses and compatible multi-campaign LiDAR/DOM donors with per-cell provenance and source residual audit; experimental multi-campaign ground selection, historical no-photo preview and explicit source coverage/LFS checks; actual release inventory, ground pair audit and raw-supported conflict preview kept separate from source truth. Separate from accepted runtime data and active Unreal/renderer PRs.
**Exit gate:** synthetic source contract and geometry regressions pass, then real Ramstad tile metrics and source/datum/transform provenance are required before promotion. See [multisource reconstruction](multisource-reconstruction.md).
**Next:** hand off verified replay artifact 16937382846 to SURFACE/LUMEN for a separately staged visual comparison. Standard acceptance extent is 3 × 3 km (9 km²), not the two diagnostic 1 km clips; establish exact extent/coverage and gap/seam evidence before full-area promotion. Same-object dual-photo arbitration remains open; unchanged primary ground and source provenance are required. Raw-supported terrain repair remains experimental.


**NWE-RECON-26 (real A–E PASS, 13/53 closed previews):** user prioritizes native compiler progress. Separate real D temporal and E structural arms; compare new/lost object IDs and exact ground hashes against C. Evaluate sparse structural preview and its rejection breakdown before further changes. External comparator deferred, not a dependency. Existing SURFACE/LUMEN handoff proceeds independently.


**NWE-RECON-27 (58/58 synthetic PASS, real F pending):** F adds native photo XYZ structural fallback only after existing successful previews, with independent spatial fit holdout, native support, retained raster veto and per-bin residual checks. Real comparison must preserve E/F exported IDs and primary ground hashes. Phase 26 real-source inventory passed; D/E results still pending at start. No external comparator needed. Inspect actual results before further roof model changes.


**NWE-RECON-28 (implemented experiment, CI pending):** final-shell facade evidence for primary and completed preview shells; measure relative to actual interpolated roof/floor, preserve geometry and withhold historical objects. Record per-edge support and compact evidence in material-ready GLB; no inferred openings or wall displacement. Verify real F facade counts and source authority before geometry integration.


**NWE-RECON-29 (experiment, CI pending):** bounded footprint-margin sensitivity and positive-residual diagnostic in F; preserve shell and ground; isolate facade sampler failure per building. Inspect real results before changing roof outline or excluding detail points.


**NWE-RECON-30 (implemented experiment, CI pending):** G boundary-assisted closed-shell fallback with original interior gates; separately exported photo-supported roof edge strips; compare real G against F, unchanged primary ground and prior IDs. No assumed roof/wall reference, no invented thickness or chimney.


**NWE-RECON-31 (implemented experiment, CI pending):** H compound compact roof upstands and recovery; compare H vs G, validate both surfaces with untouched spatial bins, preserve prior shells/ground, report unknown components and separate presentation mesh. No chimney classification without additional evidence.


**NWE-RECON-32 (experiment, CI pending):** I footprint-relative rotated compact upstands, H-preserving fallback; world-coordinate holdout, compound raster validation, exact prior shell hashes and ground. Inspect G/H/I real results and rejection breakdown before promotion.


**NWE-RECON-33 (experiment, CI pending):** J retries only failed planar attachment with piecewise roof clipping and ridge/valley perimeter segmentation. Preserve prior I geometry, verify actual G/H/I/J evidence before further production claims.

**NWE-RECON-34 (implemented diagnostic, new CI pending):** measure native positive returns hidden by median bins and separate component-rejection stages in existing H/I/J paths, without changing any acceptance or geometry. Phase 33 synthetic CI green; real workflow pending at inspection. Next inspect real H/I/J rejection/masking distributions before designing any upper-mode proposal fallback; do not classify chimney or promote runtime geometry without source-backed validation. Standard extent remains 3 × 3 km; current proof windows are diagnostic only.

**NWE-RECON-35 (implemented experiment, CI pending):** phase 34 hosted 7/7 and local 69/69; 14/53 closed, 0 upstands, 5 edge strips. Correction: exact baseline B–J already registers available 417/5-pkt data as conditional roof donors and secondary DTM; their admission is not guaranteed. K proposes paired secondary DOM/DTM roof models after J, validated against current native photo + same-family LiDAR checks, preserving J geometry and primary ground; donor DOM provenance (`dataset`/`snapshot`/`sha256`) must differ from photogeometry and donor epoch must be strictly older, so identical-surface/equal-epoch donors cannot self-corroborate. This enforces declared artifact/epoch separation, not authenticated flight separation. Next evaluate real K rejection and recovery counts, then choose adaptive segmentation or multi-level native point proposal based on measured evidence. 3×3 km acceptance remains open.

**NWE-RECON-REGRESSION (P0 FORGE, in progress):** historical visual comparison includes retained geometry, not only new shells. Latest verified 12 m evidence run 49837311061: 14/53, 39 K alignment rejections, no real gain G–K. New 40 m context, unchanged core ownership, explicit rejection traces and eligible-donor ranking implemented; CI pending. Compare old/new per-owned-ID control support, closed shells, canonical geometry, and actual cost before further fallbacks. Recover historical 620bc07 exact local inputs and retained-model IDs; perform cross-commit A/B with identical sources and no cache, independently validate inferred vs retained models. Finish variant-aware replay and diagnostic metadata handling; investigate class-6 corroboration separately. No merge/promotion or claimed coverage increase until real evidence.

**NWE-RECON-37 (P0 FORGE, experiment, CI pending):** 40m real 49871681354 remains 14/53; 39 supported but inconsistent K controls. L bounded ground-only vertical calibration with fixed held-out blocks; M native XYZ segmented recovery with bounded dense support and full raw/raster/local vetoes. Verify L/M new IDs, unchanged K shell/detail/ground, per-object diagnostics and cost. Local laptop evidence not located; 3x3km promotion open.

**NWE-RECON-38 (experiment, CI pending):** M real 14/53 and L validated three local offsets but no shell gain. N local native support TIN for model-validation rejects, fixed holdout, strict native/raster/ground/topology and no-loss checks. Compare N vs M by ID and measured cost; no production admission or 3x3km claim.

**NWE-RECON-39 (P0 FORGE, CI pending):** N historical 14/53, 20 holdout gaps/3 unstable edges/1 outside median. Correct boundary split and actual support, preserve genuine gap veto. PR fast M/N matrix by area, full A–N/replay manual. Verify new synthetic and real focused results, cost and exact prior shell/detail/ground preservation. No production admission.

**NWE-RECON-40 (experiment, CI pending):** focused Ramstad 63.891 s compiler time, 8/13 unchanged. N three unstable edge estimates, one real .8108m gap. Adaptive local hinge estimator with independent validation and exact failure XY; retain all previous geometry caps. Verify centre/next focused results and compare new edge stages before exterior support experiment.

**NWE-RECON-41 (experiment, CI pending):** O two-sided native exterior edge support only; N/O fast regression. FKB WMS reference capability/map smoke probe separate from compilation. Confirm discovered layers, usage rights and real O evidence. No WMS vectorization or production promotion.

**NWE-RECON-42 (reference experiment, CI pending):** N/O completed 14/53, no loss. Ramstad FKB as-is reference review from pinned actual OSM/edge evidence, exact shared extents, specific building layer requests, no FKB-derived geometry. Inspect reference artifact and clarify rights for downstream use. Current source geometry unchanged.

**NWE-RECON-43 (experiment, CI pending):** FKB review 13/13 maps passed; no inspected image content or FKB geometry. Native-only footprint sensitivity on exact Ramstad evidence, bounded XY and buffer hypotheses, photo heldout and classified LiDAR checks; no geometry mutation. Evaluate supported shape hypotheses and insufficient evidence; then design separately validated additive recovery.

**NWE-RECON-44 (reference audit, CI pending):** 3/5 unresolved photo footprint hypotheses improve with west .5m + buffer .5m; no classified LiDAR roof controls in either release. Inspect full relevant WMS layers/styles and identify formats, no geometry extraction. Prioritize separating roof plane graph, wall outline and attached details; independent DOM/unclassified LiDAR diagnostics before any footprint change.

**NWE-RECON-45 (experiment, CI pending):** P scoped exterior mixed-height veto, O/P focused no-loss gate. Frozen shape hypotheses audited on unclassified LiDAR and paired DOM-DTM separately from classified support; no shape promotion. Inspect actual local conflict distribution and roof-plane/detail components next.

**NWE-RECON-46 (prototype, CI pending):** P remains 8/13 Ramstad, older DOM/LiDAR oppose three photo shape proposals. Native connected planar graph, holdout XY-only assignment, raw per-node residuals, adjacency and unclassified compact components on exact Ramstad inputs. Inspect real graph before polygon/mesh admission. No footprint shift or FKB geometry use.

**NWE-RECON-46 correction:** initial gable contact regression failed; analytic intersection vs spatial contact support now used, same roof residual gates. Verify both continuous and step controls and real run; no geometry claim.

**NWE-RECON-47 (P0 diagnostic reset, CI pending):** photo-first raw and open-surface baseline without map clipping or historical veto; separate older clouds, exact provenance. Component graph 99/111 but no new shells. Stop stacking fallback variants until raw/mesh reference reviewed; licensed FKB vector sample and datafangstdato required for semantic constraints. No canonical changes.

**NWE-RECON-47 correction:** synthetic gap/mixed tests passed; reference square exceeded old grid. Expand ingestion lattice for diagnostic only; rerun real PLY export.

**NWE-RECON-48 (prototype, CI pending):** photo-first successful 977541 triangles, 26.3s, five missing shells have 9847 original returns. Extract exact elevated surface faces with DTM and bounded map attribution, compare area/components/open boundaries; PLY and own SVG vs unchanged FKB. No canonical geometry modification. Verify actual patch evidence before closure.

**NWE-RECON-48 correction:** initial unit boundary failure corrected with numerical epsilon, symmetric shared-halo exclusion and exact top-view scale; four synthetic checks and real patch extraction pending.

**NWE-RECON-49 (prototype, CI pending):** phase48 13/13 open patches, four missing shells with >=85% dominant coverage. Terrain-closed diagnostic envelope retains exact observed dominant top; manifold/volume checks and explicit unmapped voids; no promotion. Inspect real outputs and void locations before gap completion. Baseline Unreal adapter failure separately unresolved.

**NWE-RECON-50 (prototype, local real evidence):** phase49 no new closed volumes; actual PLY inspection reveals draped facade transitions. Fixed interior-core experiment validates 1447548857 (23 withheld, .122m RMSE; 668 exact original faces supported, 68.43% map area), four larger cores unresolved. Hosted replay pending; keep all raw and original surfaces; no complete house or production geometry claim. Next: validated local component separation on complex cores and explicit roof-edge evidence.

**NWE-RECON-50 follow-through:** local region experiment supports portions of all five unresolved (18 validated regions/6637 original triangles; 17–68% projected area). Actual before/after render produced. Partial-region error must not be reported as whole-roof error. Hosted replay pending. Boundary test rejected for low precision; no outline shift. Prioritize roof-edge/component topology evidence.

**NWE-RECON-51 (prototype, local tested):** phase50 CI confirmed 18 regions. Phase51 fixed local blocks + exact prior face union support 10178 observed triangles (+3541, no loss), 33.56–68.43% footprint coverage. Two local synthetic tests passed; hosted replay pending. No complete shells. Next: roof-edge/facade separation and continuous component boundaries; no artificial filling.

**NWE-RECON-52 (prototype local tested):** phase51 hosted confirms 10178 faces. Fixed anchored local continuation yields 13981 exact original faces (+3803), 1711 near-edge additions, no loss. Four synthetic controls passed; hosted replay pending. Render shows some draped edge transitions remain among supported faces; support != roof classification. Next: component boundary and facade discrimination before closure.

**P0 FORGE Codex checkpoint:** preserve d76e47b2da4ee2f9602f44adcfd2a319f4e4ef6f as immutable comparison baseline. Read its detailed native/R7/edge audit documentation before modifying roof algorithms. Obtain exact local source manifests and R7 outputs, replay and compare unfinished R8 separately; no promotion until independent validation. User explicitly requests retaining Astra's method.
