# Nannestad runtime materials

What the 1:1 Nannestad scene actually samples, where each texture comes from, how
its physical scale compares with the provider patch, and what remains
unresolved. The machine-readable table is
[nannestad-materials.json](../../tools/visual-data/nannestad-materials.json);
[nannestad_materials.py](../../tools/visual-data/nannestad_materials.py)
re-verifies it against the bytes and sources on the branch.

This is an audit, not a runtime catalog. It does not change renderer behaviour,
and it makes no GPU, frame-time or VRAM claim (see STRØM and LUMEN sections).

## Reproduce

```bash
cd tools/visual-data
python3 nannestad_materials.py --root ../..                    # verify table, sources, studies and GLBs
python3 nannestad_materials.py --root ../.. --registry EXPORT.json
python3 -m unittest test_surface_nannestad_materials -v
```

The optional `--registry` takes the portable SURFACE registry export from the
PR #92 baseline and checks each `in_verified_registry` claim. `--output` must
point outside the checkout; generated reports never enter Git.

## Summary (2026-12-15, branch `agent/surface-material-pipeline`)

| Measure | Value |
|---|---|
| Audited file rows | 44 (17 assets) |
| Runtime-sampled | 33 files, 40,497,861 B |
| Declared but unreferenced | 4 files, 12,287,456 B (`clean_asphalt`, `leafy_grass`) |
| Staged but unbound | 7 files, 5,758,517 B (`asphalt_02`, `patches_*`) |
| Study models | 36 entries, 36 SHA-256 verified, 45 textured materials |
| Unreferenced landmark GLBs | 14 files, 18,814,248 B |
| Same-image base/normal pairs | 30 images, 32 material instances, 17 models |

All 44 file rows match their recorded SHA-256, byte size and decoded pixel
dimensions. Every digest literal in `manifest.json`, `verge.json`,
`surfaceMaps.mjs` and `frontage.mjs` is represented in the table, and every
table row marked pinned is declared somewhere in runtime source.

## What the scene samples

Ground materials (`groundCover.mjs`, `landscape.mjs`, `roofLines.mjs`,
`frontage.mjs`, `landmarks.mjs`):

| Asset | Use | Runtime tile | Provider patch | Ratio |
|---|---|---|---|---|
| Poly Haven `asphalt_track` | street base, normal, roughness | 2.0 m | 2.0 m | 1.00 |
| Poly Haven `forest_ground_04` | terrain macro lookup | 1000 m sampler | 3.15 m | n/a (1.024 px/m) |
| Poly Haven `forest_ground_04` | preview1 terrain material | 4.0 m | 3.15 m | 1.27 |
| Poly Haven `weathered_plank_siding` | generic OSM walls | 4.0 m | 1.57 m | 2.55 |
| Poly Haven `weathered_plank_siding` | Smedstuvegen timber (embedded) | 1.1 m | 1.57 m | 0.70 |
| Poly Haven `grey_roof_01` | generic OSM roofs | 4.0 m | 8.0 m | 0.50 |
| Poly Haven `grey_roof_01` | fitted gabled roofs | 2.4 m | 8.0 m | 0.30 |
| Poly Haven `grey_roof_01` | Smedstuvegen roof (embedded) | 2.2 m | 8.0 m | 0.28 |
| Poly Haven `gravel_floor_04` | verge grit | 1.74 m | 2.46 m | 0.71 |
| Poly Haven `grass_ground` derivative | lawn/meadow | 2.96 m | 2.51 m | 1.18 |
| Poly Haven `brick_wall_001` | study masonry facade | 3.0 m | 3.0 m | 1.00 |
| Poly Haven `brick_wall_001` | generic masonry (`brickwork()`) | 1.33 m | 3.0 m | 0.44 |
| ambientCG `asphalt_floor` | aggregate detail | 2.35 m | 2.35 m | 1.00 |
| ambientCG `worn_asphalt` | edge/tar detail | 2.04 m | 2.0 m | 1.02 |
| ambientCG `Road015B` | repair bands | 8.6 m (author estimate) | undeclared | n/a |
| ambientCG `Grass004` | blade detail | 1.42 m (author estimate) | undeclared | n/a |

The four core Poly Haven sets are declared in
`materials/polyhaven/manifest.json`; `normal_dx` variants are also consumed by
`apps/unreal-runtime/Content/Python/create_nannestad_level.py`. The
`materials/nannestad/*` detail maps are pinned by `surfaceMaps.mjs`; the two
`brick_wall_001` maps and `frontage/interiors.jpg` are pinned by
`frontage.mjs`.

## Measured scale findings

Image autocorrelation gives a feature period in pixels; dividing by the patch
size gives an approximate physical period. These are image measurements, not
survey dimensions.

| Asset | Feature | Period | At provider patch | At runtime |
|---|---|---|---|---|
| `grey_roof_01` | tile rows | 38 px | 0.297 m | 0.089 m (2.4 m), 0.148 m (4 m), 0.082 m (2.2 m) |
| `weathered_plank_siding` | board rows | 147 px | 0.225 m | 0.574 m (4 m), 0.158 m (1.1 m) |
| `brick_wall_001` | brick columns | 70 px | 0.205 m | 0.205 m (3 m), 0.091 m (1.33 m) |

`grey_roof_01` is the largest deviation: every roof binding repeats the 8 m scan
over 2.2-4 m, so tile courses are 2.0-3.6x too small. Generic walls make timber
boards 2.55x too tall, while the Smedstuvegen embedded maps are close to the
scan. The 3 m brick facade preserves the scan; generic masonry compresses bricks
by 2.25x. Fixing these belongs to LUMEN (UV/shading) and the model owners; this
branch changes no runtime scale.

## Realism verdicts

Presentation evidence only: a dated reference photo can confirm material class
and colour, not a scan or a surveyed dimension.

| Material | Verdict | Basis and caveat |
|---|---|---|
| Asphalt street | plausible generic | Aggregate and tone fit a 2 m patch; not a Nannestad scan; wetness and markings are shader effects. |
| Lawn/meadow | plausible generic | 1K derivative of verified `grass_ground`; mown green matches the torg/vgs photos; no runtime pin and no credit entry. |
| Gravel verge | plausible generic | Granular grit at 0.71x patch size; outside the verified registry. |
| Roof tiles | plausible with scale caveat | Grey concrete tiles suit Nannestad roofs; courses are compressed at every binding. |
| Timber cladding | plausible with scale caveat | Grey boards match the timber slat bay in the 2012 vgs photo; generic walls are 2.55x. |
| Brick masonry | plausible with scale caveat | Red brick fits the ungdomsskole low wall, but the 2012 vgs facade is pale yellow-beige; tinting is presentation. |
| Facade panels/signs | generated presentation | 128-200 px/m panel tints and sign artwork; not surveys. |
| Window interiors | fictional by design | Offline Blender renders of invented rooms, not Nannestad interiors. |
| Forest ground | macro-only | 1.024 px/m colour lookup in explore; close-up ground comes from other assets. |

Reference photos (not committed, not baked into any texture):

- Nannestad torg, Tommy Gildseth, 2012-08-23, CC BY-SA 4.0,
  <https://commons.wikimedia.org/wiki/File:Nannestad_torg.JPG>
- Nannestad videregående skole, Tommy Gildseth, 2012-08-23, CC BY-SA 4.0,
  <https://commons.wikimedia.org/wiki/File:Nannestad_videreg%C3%A5ende_skole.JPG>
- Nannestad ungdomsskole, Ssu, 2021-08-15, CC BY-SA 4.0,
  <https://commons.wikimedia.org/wiki/File:Nannestad_ungdomsskole_2021.jpg>

## Embedded model textures

`engine/world/nannestad/studies.json` pins 36 GLBs. Their area-weighted base
colour density is 64-465 texels/m. Only `nannestad_ungdomsskole.glb` material
`brick` falls below the provisional 96 texels/m floor (64), and `facadeFinish`
replaces it with `brick_wall_001` at runtime. The floor is a SURFACE heuristic,
not a LUMEN acceptance test.

Seventeen landmark GLBs bind one charcoal image as both base colour and GL
normal (30 images, 32 material instances; 11 images and 13 instances among the
36 studies). `architecture.mjs` nulls a same-image normal before upload. Of the
13 study instances, 12 are facade/brick materials replaced by `facadeFinish`;
`panel_orange` keeps its base colour and loses only the invalid normal. Other
affected materials live in models outside `studies.json` and are not fixed
here.

## Unresolved provenance and documentation mismatches

- `nature/Diffuse.jpg`, `Diffuse-mobile.webp` and `nor_gl.jpg` are loaded with no
  digest pin and no credit. They match a 1K derivative of verified `grass_ground`
  (diffuse MAE 1.66/255 after a BOX resize; normal is the closest cached normal),
  but the derivative is not itself pinned.
- `brick_wall_001` is outside the verified 229 registry: local digests only, no
  provider byte receipt, and it is absent from `ASSET.md` and `CREDITS.md`.
- `clean_asphalt` and `leafy_grass` are declared in `verge.json` but not sampled.
  `materials/polyhaven/ASSET.md` says the viewer blends/uses them; it does not.
- `asphalt_02` is staged and unbound, yet `run_preview1_browser_smoke.mjs:178`
  still asserts an `asphalt_02` id in a library that exposes four role ids.
- `patches_*` in `materials/local` are referenced by nothing; provenance and
  license are unresolved.
- Fourteen landmark GLBs are referenced by no source or manifest (including
  `bus.glb`, `teiealleen_8/10/12.glb` and legacy `nannestad_b*` files).

## Limits

- The audit inspects files and source, not a browser frame; GPU state, backend,
  frame time and VRAM are out of scope.
- Provider extents and authors come from the local Poly Haven API snapshot
  (`~/.cache/nwe92/polyhaven.json`); no live provider call was made. ambientCG
  declares no physical size for `Road015B` and `Grass004`, so their tiles are
  author estimates.
- Feature periods are autocorrelation estimates, not calibrated survey.
- Reference photos are dated, uncalibrated and used only for material class,
  colour and coarse appearance.
- Runtime use is recorded as found; LUMEN owns renderer/shading, FORGE owns
  geometry and geographic truth, STRØM owns budgets, SENTINEL reviews.

Cross-references: [inventory.md](inventory.md), [model-textures.md](model-textures.md),
[quality.md](quality.md).
