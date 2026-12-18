# SURFACE material contract v2

Production-facing material contract for Norge World Engine, projected from the
verified PR #92 registry. It is renderer-neutral and location-neutral: no
Nannestad constant, no Three.js object and no shader code enters the universal
core.

- Implementation: [surface_contract.py](../../tools/visual-data/surface_contract.py),
  [surface_resolver.py](../../tools/visual-data/surface_resolver.py),
  [surface_scale.py](../../tools/visual-data/surface_scale.py),
  [surface_model_repair.py](../../tools/visual-data/surface_model_repair.py),
  [surface_encode_compare.py](../../tools/visual-data/surface_encode_compare.py).
- Input: the v1 export from `surface_inventory.py` over the local PR #92 library.
- Status 2026-12-16: contract implemented, validated on 229 materials and
  offered to FORGE/LUMEN/STRØM. No consumer acceptance exists yet.

## Reproduce

```bash
python3 tools/visual-data/surface_inventory.py --source "$HOME/.cache/nwe92" \
  --output /tmp/nwe-surface-registry.json
python3 tools/visual-data/surface_contract.py --source /tmp/nwe-surface-registry.json \
  --output /tmp/material-contract-v2.json
python3 tools/visual-data/surface_contract.py --validate /tmp/material-contract-v2.json
python3 tools/visual-data/surface_scale.py --source /tmp/nwe-surface-registry.json \
  --assets "$HOME/.cache/nwe92" --output /tmp/nwe-surface-scale.json
python3 tools/visual-data/surface_scale_corrections.py \
  --output /tmp/nwe-scale-corrections.json
python3 tools/visual-data/surface_resolver.py --contract /tmp/material-contract-v2.json \
  --coverage /tmp/nwe-surface-coverage.json
python3 tools/visual-data/surface_model_repair.py \
  --models apps/world-viewer/public/assets/landmarks --output /tmp/opencode/repaired-landmarks
python3 tools/visual-data/surface_encode_compare.py --source /tmp/nwe-surface-registry.json \
  --assets "$HOME/.cache/nwe92" --output /tmp/nwe-encode-compare.json
```

Generated contracts, scale reports, coverage, repaired copies and encode
reports stay outside Git.

## Contract shape

`nwe.surface.material-contract/2`, one entry per stable ID
`surface:<provider>:<lowercase-provider-id>`, keyed identically.

| Field | Content |
|---|---|
| `id`, `source_id`, `provider`, `license`, `source_page` | Stable identity and provider provenance |
| `semantics` | Broad class from the registry category; provisional subclass from bounded name hints; `basis` and `confidence` |
| `provenance` | Source SHA-256, variant digests verified, provider receipt class, independent license check |
| `physical` | `extent_m` `[x, y]` in metres, `basis`, `uncertainty_m`, `evidence` |
| `maps` | Per role: required flag, color space, declared variant spaces, channel convention, texel density, GPU estimate, variant list with SHA-256 |
| `uv` | Orientation and repeat policy: `unknown` until the consumer supplies evidence |
| `lod` | Variants grouped by role and long edge |
| `compression` | Source formats; GPU candidate `null` until measured |
| `state_variants` | Season/weather/wear lists, only where the registry states them |
| `cost` | Source bytes, web-variant bytes, transfer bytes, estimated GPU bytes |
| `validation` | Status, executed checks, independent review flag |

### Value rules

- **verified**: recomputed from bytes or read from a provider record - identity,
  license, SHA-256, size, pixels, role, color space.
- **estimated**: produced by a documented rule and carrying its `*_basis`.
  Texel density and GPU residency are estimates, never measurements.
- **unknown**: `null` with an explicit basis. Never filled by a guess; a
  consumer may add its own evidence without changing the material ID.

`physical.extent_m` is the provider texture patch, not a world object. A
`provider-declared` extent has half-centimetre rounding uncertainty. An
`estimated` extent would require a documented structure prior and an
uncertainty range; the current scale report produces none that is credible
enough to write into the contract. `unknown` means no provider size and no
survey.

`cost.gpu_estimate_bytes` is decoded bytes for the largest variant with a full
mip chain at the role convention's bytes per pixel. It excludes compression,
padding, sampler overhead and driver residency. Across all 229 materials it is
33,221,683,324 B if every largest variant were resident at once - a bound, not
a working-set measurement.

### Layer stack (advanced capabilities)

`nwe.surface.layer-stack/1` describes macro/micro color, detail normals,
blending, wetness, puddles, snow, dirt, wear, aging, moss, season and decals as
bounded parameters over a material ID. Each layer has an integer seed; the
canonical digest makes the stack deterministic across tiles, sessions and
renderers. Layers may also declare a `blend` mode (`mix`, `multiply`, `overlay`,
`screen`, `add`), a `space` (`srgb`, `linear`), a unique `id` and a `mask`
(`source` in geometry/vertex_color/texture/slope/height/ao/curvature/noise,
optional `channel`, ordered `range` in [0,1]). The validator rejects unknown
kinds, missing material references, non-numeric or out-of-range parameters,
non-integer seeds, duplicate ids, invalid masks/blends and renderer-specific
keys. LUMEN owns the shader realization; SURFACE delivers only the description,
parameter bounds and fixtures.

Seven validated presets ship as examples: `wet-asphalt`, `snow-roof`,
`moss-stone`, `worn-facade`, `seasonal-grass`, `snow-ground` and `shop-decal`.
They reference verified material IDs but describe no specific world object.

```bash
python3 tools/visual-data/surface_contract.py --preset wet-asphalt
python3 tools/visual-data/surface_contract.py --presets /tmp/layer-presets
```

## Consumer handoff

| Owner | Contract | Status |
|---|---|---|
| FORGE | `nwe.surface.material-request/1` with object ID, class, subclass, attributes, evidence | Offered; #91 integration blocked because #91 artifacts are not in this worktree |
| LUMEN | Material ID plus per-map semantics, color space, GL/DX convention, UV orientation/repeat policy, layer stacks | Offered; no binding acceptance yet |
| STRØM | `lod`, `cost.transfer_bytes`, `gpu_estimate_bytes` with their basis, state variants | Offered; no residency/streaming acceptance yet |
| SENTINEL | Contract validator, resolver, repair manifest and scale report | Independent review pending |

FORGE keeps object and geometry truth. SURFACE never turns a material hint into
geographic truth; LUMEN never receives a renderer object from the registry.

## Measured results

### Registry projection (229 materials)

- 55 with a provider-declared extent; 174 unknown; 0 estimated.
- 229 with GL and DX normals, 32 with metallic, 14 with opacity.
- 440,386,918 B of web-variant transfer bytes.
- 33,221,683,324 B GPU-residency bound (largest variant, full mips).
- Validator: 0 errors.

### Map semantics (2,515 variants)

`surface_map_semantics.py` opens every variant header and checks its storage
mode and channel count against the role: 2,515 variants across 229 materials, 0
errors, 0 reviews. Base color is RGB in all 458 variants; GL and DX normals are
RGB (458 and 229); height, metallic and opacity are single-channel; roughness is
single-channel except 4 RGB files and AO is single-channel except 2 RGB files
(both allowed for scalar data). No variant has a mismatched color space or
recorded pixel size, and no material shares one payload between base color and
normal. This checks storage semantics, not visual quality or mipmaps.

### Map content (1,143 variants)

`surface_map_content.py` decodes the largest variant per material and role at
most 256 px and checks role-specific content: encoded normal-vector length and
blue channel, scalar RGB channel agreement, opacity variation. Result: 0 errors
and 19 review items in 11 materials. All 16 normal-map reviews are grass/moss
maps whose encoded vectors are mostly non-unit (mean length 0.653 with a high
blue mean, so not a color image used as a normal); 3 roof opacity maps are
constant 255 (fully opaque, therefore uninformative). These are QA leads, not
rejections; no map was changed.

### Physical scale calibration (174 undeclared)

Provider metadata was exhausted first: 55 declared sizes match the provider
record; the other 174 have none. Bounded base-color autocorrelation with
documented structure priors produced:

- 1 full `[x, y]` estimate with low confidence and an explicit range;
- 30 partial single-axis candidates;
- 143 unknown.

No estimate is written into the contract. The credible conclusion is that
absolute scale cannot be recovered reliably from these images: a period gives a
ratio, not metres, and the prior families (brick, tile, board) are exactly the
ambiguous cases. `unknown` remains the contract value.

### LUMEN scale-correction contract

[surface_scale_corrections.py](../../tools/visual-data/surface_scale_corrections.py)
turns the measured deviations into `nwe.surface.scale-correction-contract/1`.
It contains 8 bindings for 3 assets: 5 are LUMEN-fixable (UV transform or catalog
tile size) and 3 are embedded GLB maps that only the model owner can re-export.
Every binding keeps the building geometry unchanged.

| Binding | Location | Current tile | Recommended | Factor | Owner |
|---|---|---:|---:|---:|---|
| `rooflines.gabled_faces` | `roofLines.mjs:29` | 2.4 m | 8.0 m | 3.333 | LUMEN |
| `catalog.building_roofs` | `manifest.json:104` | 4.0 m | 8.0 m | 2.000 | SURFACE/LUMEN |
| `smedstuvegen.roof_embedded` | `build_smedstuvegen_housing.py:197` | 2.2 m | 8.0 m | 3.636 | model owner |
| `catalog.building_walls` | `manifest.json:73` | 4.0 m | 1.57 m | 0.393 | SURFACE/LUMEN |
| `smedstuvegen.wall_embedded` | `build_smedstuvegen_housing.py:200` | 1.1 m | 1.57 m | 1.427 | model owner |
| `smedstuvegen.accent_embedded` | `build_smedstuvegen_housing.py:203` | 1.1 m | 1.57 m | 1.427 | model owner |
| `landmarks.generic_masonry` | `landmarks.mjs:16` | 1.333 m | 3.0 m | 2.250 | LUMEN |
| `architecture.school_pale_brick` | `architecture.mjs:115` | 1.681 m | 3.0 m | 1.785 | LUMEN |

The factor is recommended/current tile; `uv_multiplier` is current/recommended
(multiply existing UVs). `frontage.mjs:160` already uses the 3 m scan and is
recorded as compliant. The contract is validated (`--check`) and makes no claim
that LUMEN has applied it.

SURFACE applied the catalog sizes it owns on 2026-12-16: `building_walls`
4.0 -> 1.57 m and `building_roofs` 4.0 -> 8.0 m in `manifest.json`; the ground
material JS test passes. The remaining UV and embedded-model changes are text
patches in [patches/](patches/README.md), verified with `git apply --check` and
not applied.

### Semantic resolver coverage (32 requests)

| Level | Count |
|---|---:|
| `documented` (named source rule) | 22 |
| `probable` (class + family words) | 5 |
| `fallback` (class only) | 1 |
| `missing` (no verified material) | 4 |

Missing families: road marking paint, glass, natural gravel and water surface.
These are name/rule-based gaps, not proof that no thumbnail could serve; they
need review before any acquisition. Roof felt is also a named gap in the rules
when requested. Newer dated evidence supersedes older values without deleting
them (`evidence_used` / `evidence_superseded`).

#### Update 2026-12-18 — SURFACE-06 admission (232 materials)

The preflight in [acquisition-preflight-06.md](acquisition-preflight-06.md) was
executed: Poly Haven `bitumen` (roof class), Poly Haven `gravel` (paving
class) and ambientCG `RoadLines001` (road class) were downloaded outside Git,
MD5/size-verified, decoded and seam-checked, and admitted to the local
registry. Contract v3 validates with 0 errors over **232 materials**:
476,797,096 B web-variant transfer bytes; 33,416,368,930 B estimated GPU
residency bound; 55 provider-declared extents, 177 unknown (the three new
materials declare none). In `surface_resolver.py` the gap rules for
`nature.gravel`, `building.roof_felt` and `road.marking` became strict family
rules (and `paving` joined the nature domain candidates), with fixture tests.
Coverage (32 requests): **27 documented / 3 probable / 0 fallback / 2
missing**. Remaining gaps by design: `building.glass` and `nature.water` —
no verified CC0 texture candidate exists on either admitted provider.

### Embedded model repair (56 landmark GLBs)

- 17 models with repairs, 32 repairs, 0 review findings, 0 errors.
- The only automatic repair is dropping a `normalTexture` that references the
  base-color image. No normal map is synthesized.
- 10 image payloads are shared across models (reported, not deduplicated).
- Applied copies: 17 files under `/tmp/opencode/repaired-landmarks` with a
  manifest of source/output SHA-256. Source models are unchanged.

### Encode comparison (JPEG q90 vs WebP q90)

WebP/JPEG byte ratio at 2048 px, one representative per class: metal 0.50, facade
0.72, roof 0.77, road 0.81, rock 0.98, wood 1.01, grass 1.03. WebP is not
uniformly smaller, and grass/wood are larger at 512-1024 px. This is transfer
size only: no visual review, no GPU upload, no VRAM and no frame time. No format
is promoted.

### GPU optimization

Blocked in this environment: no KTX2 encoder (`toktx`/`basisu`) is installed, no
matched renderer backend is running, and no GPU timing/VRAM harness is available
here. The RTX 2080 Super reference must be used through Frank/LUMEN/STRØM
coordination. The existing Asphalt007 KTX2 pilot remains unpromoted; its package
was larger than the JPEG set.

## Acceptance area

The standard acceptance area is 3 x 3 km (9 km2). This worktree stages one
1 km x 1 km Nannestad tile (`EPSG:25832`, NN2000), so the runtime material audit
and coverage checks exercise 1 km2. The area is not expanded, and no claim is
made for the remaining 8 km2, for before/after browser images or for GPU
residency. Those require the staged neighbouring tiles and the LUMEN capture
harness.

## Remaining uncertainty

- Scale: 174 materials remain `unknown`; provider metadata offers nothing more.
- Provenance: several runtime assets sit outside the verified 229 registry
  (`brick_wall_001`, ambientCG detail layers), and the nature grass derivatives
  are unpinned. See [nannestad-materials.md](nannestad-materials.md).
- Semantics: subclasses are provisional name hints, not surveys.
- GPU: all memory, upload and frame-time numbers are estimates until STRØM/LUMEN
  provide matched measurements.
- Handoff: FORGE/LUMEN/STRØM acceptance is still pending; the contract is an
  offer with tests, not an agreed integration.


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
