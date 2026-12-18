# SURFACE-06 acquisition preflight — missing material families

Status: **admitted 2026-12-18** (fetch approved by continuation instruction;
evidence in worklog 2026-12-18). The preflight text below is retained as the
record of what was quoted and checked before admission. Expected outcome
confirmed: resolver missing went 7 → 2 (glass and water remain by design).

Evidence date: 2026-12-18. Base: `agent/surface-material-pipeline` @ `45da44b`.

## Evidence review — why the gaps are real

Resolver re-run against contract v2
(`python3 tools/visual-data/surface_resolver.py --contract material-contract-v2.json --coverage …`)
reproduces exactly 7 `missing` requests over 5 families:

| Request | Resolver gap text |
|---|---|
| `road.gravel`, `shoulder.gravel`, `nature.gravel` | unavailable material family: gravel |
| `marking.paint` | road marking paint |
| `building.glass` | glass |
| `building.roof_felt` | roof felt / bitumen |
| `nature.water` | water surface |

Levels: 22 documented, 3 probable, 0 fallback, 7 missing (32 requests).

The 229 registry entries span semantics classes `road, forest, facade,
paving, roof, metal, grass, soil, wood, detail, rock, winter`; subclasses
under `road` are only `road.asphalt` (23). No entry mentions glass, water,
gravel, felt, bitumen or marking in ID or semantics. Nearest false friends —
`rock*`, `pavingstones*`, `painted*` — are correctly refused by the strict
family match and must not be substituted. Model-embedded textures (reviewed
under SURFACE-05) carry no registry semantics or declared scale for these
families, so the gaps remain registry-level missing.

## Provider searches (2026-12-18)

- **Poly Haven** texture catalogue (`api.polyhaven.com/assets?t=textures`,
  877 assets): `felt|bitumen|…` → 1 hit (`bitumen`); `gravel|pebble|…` → 38
  hits (`gravel`, `clean_pebbles`, `dry_river_pebbles`, …); `glass` → 0;
  `water|wave` → 0; marking keywords → only `asphalt_pit_lane` (an asphalt
  texture, not a paint material).
- **ambientCG** (`api/v2/full_json?q=…`, CC0): `glass` → 28 hits, all
  `Facade*` building-facade textures, `Sign015`, one HDRI — no transparent
  glass PBR set. `water` → 52 hits, `Leaking*` wet-stain surfaces and HDRIs —
  no water-surface material. `felt` → only `Fabric034` (fabric, not roofing);
  `roofing felt` → 0. `gravel` → 71 hits (`Gravel043`, `Ground*`, …).
  `marking` → 11 hits, `RoadLines001`–`RoadLines011`, data type **Decal**,
  tags `lines, marking, marking…, road, street`.

Licences (primary sources, 2026-12-18): Poly Haven states all assets are
CC0/Public Domain (polyhaven.com/license). ambientCG states all assets are
CC0 (docs.ambientcg.com/license; also the RoadLines001 page footer). Both
match the licences already admitted in the verified library.

## Proposed fetch set — pending approval, nothing downloaded

Mirror the admitted library shape: 2K JPG working copy, roles
`base_color, normal_gl, normal_dx, roughness, ao, height` (Poly Haven sets
also publish packed `arm`, EXR/PNG and blend/glTF — not proposed).

| Gap(s) | Provider asset | Source page | Maps in variant | Expected source bytes (quoted 2026-12-18) |
|---|---|---|---|---|
| `building.roof_felt` | Poly Haven `bitumen` (category `roofing`; tags include bitumen/tar/roofing material) | polyhaven.com/a/bitumen | 2k JPG ×6 roles above | **11,099,221** (API `size` per file: 2,015,524 + 3,380,372 + 3,378,863 + 1,275,291 + 875,169 + 174,002) |
| `road.gravel`, `shoulder.gravel`, `nature.gravel` | Poly Haven `gravel` (category `floor, outdoor`; tags include driveway gravel) | polyhaven.com/a/gravel | 2k JPG ×6 roles above | **22,118,105** (API sizes: 3,449,100 + 5,709,278 + 5,707,778 + 1,706,183 + 3,429,847 + 2,115,919) |
| `marking.paint` | ambientCG `RoadLines001` (Decal; 1K/2K/4K/8K JPG zips) | ambientcg.com/a/RoadLines001 | 2K-JPG.zip: color, displacement, normal, roughness (normal conventions to verify at admission) | **4,519,530** (HEAD `Content-Length` of `RoadLines001_2K-JPG.zip`; page rounds to “4 MB”) |

**Total expected source bytes: 37,736,856 B (≈36.0 MiB).**
Peak temporary bytes (planning bound, labelled estimate): staged downloads
plus a verify copy ≈ 2× source ≈ 75 MB, plus the ambientCG zip extraction
(extracted total measured at admission; abort if it exceeds the bound).
Free disk at preflight: 169 GB — ample. 1K variants exist at the same
providers (bitumen 1K set 2,364,024 B; gravel 1K set 6,080,385 B; RoadLines
1K zip listed as 2 MB) but are not part of this proposal.

### Not proposed

- **Glass** (`building.glass`): no verified CC0 transparent-glass texture
  candidate on either provider (searches above). Glass appearance is
  normally a shader/material property over modelled geometry; leave the
  resolver gap `missing` and revisit only if a provider publishes a suitable
  asset or LUMEN defines a shader-parameter contract.
- **Water surface** (`nature.water`): same conclusion — no water-surface PBR
  candidate; `Leaking*` stains are not water. Gap stays `missing`.
- Alternates not measured: Poly Haven `clean_pebbles`, `dry_river_pebbles`
  and 35 further gravel hits; ambientCG `Gravel*`/`Ground*` (71 hits) and
  `RoadLines002`–`011`. One generic candidate per family is proposed
  (reuse discipline); alternates only if admission visual checks reject the
  primary.

## Caveats

- Sizes are provider-quoted on 2026-12-18 (API `size`, page listing, HEAD
  `Content-Length`); re-quote at fetch time — providers can repack files.
- Visual suitability was **not** verified (no download in preflight):
  Poly Haven `gravel` tags mention scattered leaves/debris, and
  RoadLines001's normal/height are provider-approximated from color
  (“Technique: Approximation”, creation method `PBRApproximated`). Both are
  admission checks, listed below.
- Poly Haven per-file MD5s are published in the same API responses used for
  sizes and must be verified at fetch; ambientCG publishes no per-file
  hashes, so SHA-256 is computed at admission and checked for internal
  consistency (zip listing vs expected maps).

## Admission checklist (when fetch is approved)

1. Re-quote sizes/hashes; abort if source total differs materially.
2. Download to the local cache outside Git (never into the repo); verify
   Poly Haven MD5s / ambientCG zip listing and map inventory.
3. SHA-256 every admitted file; decode header + bounded pixel checks
   (mode/channels/color space) and periodic-seam metric per SURFACE-05
   policy; visual suitability check (gravel debris, RoadLines line shapes,
   asphalt-vs-paint semantics in the decal color map).
4. Confirm normal convention(s) actually present in the ambientCG zip;
   admit only roles that match the contract semantics, reject surprises.
5. Regenerate contract + resolver coverage: expected `missing` 7 → 2
   (`building.glass`, `nature.water` remain, by design).
6. Update worklog/queue with admitted IDs, byte totals and digests; keep
   binaries and thumbnails out of Git.
