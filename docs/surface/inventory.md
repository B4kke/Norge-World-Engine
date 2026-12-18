# SURFACE: offline PBR inventory and export

PR #92 is the acquisition baseline. Run the following from the repository root with Python 3.11+ and a local copy of its library. The command does not contact providers, delete sources, or overwrite a previous registry:

```bash
python3 tools/visual-data/surface_inventory.py \
  --source "$HOME/.cache/nwe92" --output /tmp/nwe-surface-registry.json
python3 -m unittest discover -s tools/visual-data -p test_surface_inventory.py
```

The exporter checks source receipts and derivative bytes against SHA-256 and size,
rejects symlinks that resolve outside the input root, and checks the map roles,
dimensions and color spaces recorded by the importer. This does not re-decode
the dimensions, prove a license independently of the provider record, or certify
authentic appearance, seamlessness, measured physical scale or runtime use.
Failed entries are quarantined with a reason; an integrity failure returns
nonzero. Existing PR #92 pipeline failures are not reclassified as downloads.

## Registry v1 / handoff

- `surface:<provider>:<lowercase-provider-id>` is the stable semantic identifier;
  changing texture resolution or upgrading the encode does not change this ID.
- LUMEN can select a variant by role, resolution and checksum. Base color is sRGB;
  normal, AO, roughness, metallic, height and opacity are data (linear).
  Normal orientation is explicit: GL is not interchangeable with DX.
- Paths are relative to the local asset root. The renderer must get an intentionally
  staged package, never a provider URL. `runtime_ready: false` is deliberate:
  this export does not create renderer bindings or codec variants.
- FORGE may use a material ID as an optional presentation hint; no metadata in
  this registry implies geographic or geometric truth.
- STRØM should budget using derivative byte sizes and measured decoded residency
  (not source archive sizes). Provider receipt bytes omit some packaging/storage
  overhead. Exact base-color collisions are surfaced but are not sufficient to
  merge two complete PBR materials. Near-duplicate and seam detection remain open.

## Coverage baseline

PR #92 registered 229 processed sources (218 ambientCG and 11 Poly Haven) and
11 blocked candidates. Source resolutions recorded by the importer were 180
at 2K, 48 at 4K and one at 8K. Only 55 records specify a declared physical
size; a recorded scale is not a calibration result. The export includes exact
provider IDs, broad semantic counts, and explicitly provisional subcategory
hints based on name matches.

Prioritize roof felt/bitumen, physically plausible glazing, water, cultivated
earth, gravel, and verification of tactile paving and foundations. An empty
name match is a research lead, not proof of a gap; review thumbnails, receipts,
material roles and model-embedded textures before ordering anything. Sources
and PNG/GLB payloads stay local. Model-embedded maps, KTX2, Unreal variants, the
test scene and GPU measurements are separate follow-up gates.

### Verified local snapshot (15 December 2026)

`229 verified; 0 failed; 11 pre-blocked`. Verified original source payloads
total 9,599,079,266 bytes (9.60 GB decimal), excluding decals, skies, models and
derived variants. All 229 have at least base color + GL normal + roughness;
174 have no declared scale. Five focused verification tests passed.

| Broad material category | Count |
| --- | ---: |
| Wood | 29 |
| Roof | 24 |
| Road / forest / façade | 23 each |
| Grass / paving / soil | 19 each |
| Rock | 15 |
| Metal | 13 |
| Detail / winter | 11 each |

Name matching yielded 3 tactile-paving, 19 concrete/masonry, 12 seasonal and
1 forest-floor candidate. No named candidate was found for roof felt, glazing,
water, cultivated earth or natural gravel; this is not yet a visual or use-case
gap certification.

## Follow-up QA

[Scale, seam and lookalike audit](quality.md) reads all 2,515 variant headers
(0 dimension/format mismatches), joins the 55 declared scales against local
ambientCG detail pages (55/55 match, 0 conflicts), records 174 materials without
a provider-declared size, and reports three seam leads plus two lookalike
leads. It does not certify the corpus as seamless, calibrated or free of
near-duplicates.

Runtime consumption of the Nannestad scene is audited separately in
[nannestad-materials.md](nannestad-materials.md); this inventory covers the
shared library, not which textures the viewer samples.
