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
  RFC 8785 canonicalization and matched 18/18. The adapter recomputes this
  identity with the compiler's pinned `rfc8785==0.1.4` and fails closed on a
  mismatch.
- **Coordinate contract**: `horizontal_crs` EPSG:25832, `vertical_datum` NN2000,
  axes `X=east,Y=up,Z=-north`, `origin_enu_m` equal to the candidate grid
  west/north with height 0, and no node transforms. Vertices carry absolute
  NN2000 heights (Y 191-204 m in these samples).
- **Geometry**: for every material-ready GLB the sorted vertex payload and the
  triangle count equal the base GLB (e.g. F Nannestad 468 vertices, 156
  triangles; F Ramstad 780 vertices, 260 triangles). Material-ready only splits
  primitives by semantic role and adds metric UVs. Sorted payloads do not prove
  topology, so the adapter additionally compares oriented triangle
  connectivity per mesh.
- **Material contract**: `nwe.semantic-metric-uv/1`, `uv_unit_m: 1`,
  `textures_embedded: false`, roles `building.roof`, `building.facade`,
  `building.floor`, each `material_assignment: unassigned-semantic-role`.

## Adapter

[forge_material_adapter.py](../../tools/visual-data/forge_material_adapter.py)
emits `nwe.surface.forge-material-binding/1`. It is deterministic (sorted
payload order, canonical GLB JSON) and reads a contract v2 document plus the
verified local asset root.

Rules:

- Exact area/photo/variant identity, SHA-256 and byte size are bound for both
  the material-ready and the base GLB. A GLB whose hash is not recorded in the
  FORGE report, a missing expected model or an absent report fails the run.
- Invalid geometry, CRS or topology is rejected before any output is written.
- `building.roof` and `building.facade` have no observed material evidence in
  this artifact. The resolver returns `missing`; the adapter may then bind a
  clearly labelled **illustrative presentation** material. It never claims an
  observed material.
- `building.floor` is the shell underside, not an observed interior floor. It
  stays unassigned and is reported as unknown.
- FORGE UVs are metric, so the UV scale for a material patch is
  `1/extent_m` per axis and `KHR_texture_transform` is required. A material
  without a known provider extent is not bound illustratively; it stays
  unassigned.
- Texture byte and dimension budgets are verified. Bound maps are base color,
  GL normal, packed metallic/roughness (G/B, factors set to 1) and AO when
  present, chosen at most 1024 px from the verified variants. WebP sources are
  decoded to core glTF PNG, and all source hashes are retained.

## Results

- 6 material-ready models (C/E/F in both areas), 18 material slots.
- 12 bound as illustrative presentation (roof + facade per model), 6 unknown
  (`building.floor`).
- 48 embedded maps, 0 errors. Output 16 MB under `/tmp/opencode/forge-bound-v2`;
  report `/tmp/opencode/forge-binding-report-v2.json`.
- Deterministic illustrative choice: lowest material ID with a
  provider-declared extent in the role family.
  - roof `surface:ambientcg:roofingtiles006`, 3.2 m, UV scale 0.3125.
  - facade `surface:ambientcg:bricks105`, 2.4 x 1.2 m, UV scale 0.416667 x
    0.833333.
- Diagnostic counts include all campaign samples. They are not causal counts and
  not unique-object counts.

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
  --output /tmp/opencode/forge-bound-v2 \
  --report /tmp/opencode/forge-binding-report-v2.json
python3 -m unittest tools/visual-data/test_forge_material_adapter.py
```

`rfc8785==0.1.4` must be importable; it is already pinned by the compiler.

## Limits

- No LUMEN/browser render of the bound models and no LUMEN acceptance. A
  headless Blender render (not LUMEN) showed the bound brick texture with
  central-crop luminance stddev 12.89 versus 1.11 unbound; that is presentation
  evidence only.
- All roof/facade material choices are illustrative because the FORGE artifact
  carries no material observations. Only roles and metric UVs are observed.
- Provider extents are records, not calibrated measurements.
- The artifact contains no source archives, so the area archive SHA-256 values
  are recorded from the FORGE reports, not re-verified here.

## Review history

An independent integration review at head `af5620d` found that the first
adapter accepted hashes from arbitrary report fields, did not recompute
candidate identity and could emit GLBs after geometry/CRS errors. The corrections
are the rules above; prior local integration results are historical and were
rerun with the corrected adapter (same counts). See the worklog entry from
2026-12-16 for the review details.

## Next

- LUMEN: matched camera/light render of the bound GLBs for a visual check.
- FORGE: material evidence per building (facade/roof observations) so the
  resolver can return something better than `missing`.
- SURFACE: bind only after the acceptance area and GPU budgets are measured.
