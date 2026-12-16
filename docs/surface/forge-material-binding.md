# FORGE x SURFACE material binding (experimental)

First real integration of a verified FORGE reconstruction artifact with the
SURFACE material contract. Status 2026-12-16: experiment only, no production
promotion.

## Artifact identity

| Field | Value |
|---|---|
| GitHub Actions run | [49672157352](https://github.com/B4kke/Norge-World-Engine/actions/runs/49672157352) |
| Artifact | `real-building-reconstruction-evidence`, id 16942933422, 1,139,653 B |
| Artifact ZIP SHA-256 | `5a4f447e292e95a9e314c9e83a3dceae06b1668fd2137e2e815761badd34ab2c` (verified) |
| Contents | 49 files, 11 MB, two areas |
| Nannestad area | `nannestad-sentrum-kartverket-1km`, archive `f9b65841...55b0f0`, `EXPERIMENT_ONLY`, execution complete |
| Ramstad area | `ramstad-kartverket-1km`, archive `a9061ac0...171ab6`, `EXPERIMENT_ONLY`, execution complete |

Final F variant exports: Nannestad 6/40 buildings, Ramstad 8/13, total 14/53.

## Verification performed

- **GLB hashes**: all 18 GLBs in the artifact have their SHA-256 recorded in the
  area reports (and the top-level `report.json`). Each file was re-hashed and
  matched.
- **Candidate canonical hashes**: all 18 `candidate_canonical_sha256` values in
  the GLB extras were recomputed from the corresponding `*-candidate.json` with
  RFC 8785 canonicalization (the repo's pinned `canonicalize` 3.0.0) and matched
  18/18. The Python adapter records the value but does not recompute it because
  `rfc8785` is not installed in this environment.
- **Coordinate contract**: `horizontal_crs` EPSG:25832, `vertical_datum` NN2000,
  axes `X=east,Y=up,Z=-north`, `origin_enu_m` equal to the candidate grid
  west/north with height 0, and no node transforms. Vertices carry absolute
  NN2000 heights (Y 191-204 m in these samples).
- **Geometry**: for every material-ready GLB the sorted vertex payload and the
  triangle count equal the base GLB (e.g. F Nannestad 468 vertices, 156
  triangles; F Ramstad 780 vertices, 260 triangles). Material-ready only splits
  primitives by semantic role and adds metric UVs.
- **Material contract**: `nwe.semantic-metric-uv/1`, `uv_unit_m: 1`,
  `textures_embedded: false`, roles `building.roof`, `building.facade`,
  `building.floor`, each `material_assignment: unassigned-semantic-role`.

## Adapter

[forge_material_adapter.py](../../tools/visual-data/forge_material_adapter.py)
emits `nwe.surface.forge-material-binding/1`. It is deterministic (sorted
payload order, canonical GLB JSON) and reads a contract v2 document plus the
verified local asset root.

Rules:

- A GLB whose hash is not recorded in the FORGE report is rejected.
- `building.roof` and `building.facade` have no observed material evidence in
  this artifact. The resolver returns `missing`; the adapter may then bind a
  clearly labelled **illustrative presentation** material. It never claims an
  observed material.
- `building.floor` is the shell underside, not an observed interior floor. It
  stays unassigned and is reported as unknown.
- FORGE UVs are metric, so the UV scale for a material patch is
  `1/extent_m` per axis (`KHR_texture_transform`). A material without a
  provider extent gets no transform and is marked `physical-scale-unknown`.
- Bound maps are base color, GL normal, packed metallic/roughness (G/B) and AO
  when present, chosen at most 1024 px from the verified variants.

## Results

- 6 material-ready models (C/E/F in both areas), 18 material slots.
- 12 bound as illustrative presentation (roof + facade per model), 6 unknown
  (`building.floor`).
- 48 embedded maps, 0 errors. Output 16 MB under `/tmp/opencode/forge-bound`;
  report `/tmp/opencode/forge-binding-report.json`.
- Deterministic illustrative choice: lowest material ID with a
  provider-declared extent in the role family.
  - roof `surface:ambientcg:roofingtiles006`, 3.2 m, UV scale 0.3125.
  - facade `surface:ambientcg:bricks105`, 2.4 x 1.2 m, UV scale 0.416667 x
    0.833333.

## Reproduce

```bash
gh api repos/B4kke/Norge-World-Engine/actions/artifacts/16942933422/zip \
  > /tmp/opencode/forge-evidence/artifact.zip
sha256sum /tmp/opencode/forge-evidence/artifact.zip   # must be 5a4f447e...
unzip -q artifact.zip -d /tmp/opencode/forge-evidence/extracted
python3 tools/visual-data/forge_material_adapter.py \
  --artifact /tmp/opencode/forge-evidence/extracted \
  --contract /tmp/opencode/material-contract-v2.json \
  --assets "$HOME/.cache/nwe92" \
  --output /tmp/opencode/forge-bound \
  --report /tmp/opencode/forge-binding-report.json
python3 -m unittest tools/visual-data/test_forge_material_adapter.py
```

## Limits

- No browser/GPU render of the bound models; no before/after image and no LUMEN
  acceptance. The binding is verified structurally, not visually.
- All roof/facade material choices are illustrative because the FORGE artifact
  carries no material observations. Only roles and metric UVs are observed.
- Provider extents are records, not calibrated measurements.
- The artifact contains no source archives, so the area archive SHA-256 values
  are recorded from the FORGE reports, not re-verified here.
- Canonical hash recomputation depends on the pinned Node canonicalize package;
  it is not part of the Python adapter.

## Next

- LUMEN: matched camera/light render of the bound GLBs for a visual check.
- FORGE: material evidence per building (facade/roof observations) so the
  resolver can return something better than `missing`.
- SURFACE: bind only after the acceptance area and GPU budgets are measured.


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
