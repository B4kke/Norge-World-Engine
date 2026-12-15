# SURFACE: scale, seam and lookalike audit

This is the follow-up audit to the [verified inventory](inventory.md). It keeps
the canonical material registry unchanged and writes only local JSON evidence.
It does not re-hash source bytes; it consumes the portable export from
`surface_inventory.py`, which has already verified source and derivative
SHA-256, byte size, map roles, recorded dimensions and color spaces.

```sh
python3 tools/visual-data/surface_quality.py \
  --registry /tmp/nwe-surface-registry.json \
  --source "$HOME/.cache/nwe92" \
  --provider-details "$HOME/.cache/nwe92/ambient-details-*.json" \
  --output /tmp/nwe-surface-quality.json \
  --contact-sheet /tmp/nwe-surface-lookalikes.png
python3 -m unittest discover -s tools/visual-data -p test_surface_quality.py
```

The output must stay outside the source root and outside Git. The optional
contact sheet is a local visual aid, not a shipped asset.

## What is checked

| Gate | Method | Result on the verified 229-material corpus |
| --- | --- | --- |
| Image headers | Read 2,515 variant headers; compare dimensions and container format with the registry receipt. No full decode. | 2,515 checked, 0 mismatches. |
| Declared scale | Join 55 declared sizes against local ambientCG detail pages. Poly Haven exposes no physical size in the local texture record. | 55/55 match the provider record; 0 conflicts; 0 provider records missing from the registry. |
| Missing scale | Count every material without a provider-declared size. | 174/229 undeclared: 163 ambientCG + 11 Poly Haven. No local record can fill them. |
| Texel density | Derived `pixels / declared_cm` for declared base-color variants, both axes. | Source x-axis: 3.793–54.613 px/cm, median 14.124. Web x-axis: 1.896–22.756 px/cm, median 5.120. The y-axis matches for 54/55 materials; `pavingstones150` is anisotropic. |
| Seams | Compare opposite edges with adjacent interior strips on a bounded 256 px base-color decode, in linear RGB. Flag when the edge difference is at least `max(0.01, 3 × interior p95)`. | 3 flagged materials; 226 did not exceed the advisory threshold. |
| Exact duplicates | SHA-256 of the base-color payload. | 0 duplicate base-color groups. |
| Perceptual lookalikes | 63-bit DCT pHash, 4×4×4 sRGB histogram, 16×16 layout correlation, plus normal-map pHash. | 2 candidates for inspection; no automatic merge. |

The three seam flags are advisory, not rejects:

| Material | Axis | Edge difference | Interior median | Interior p95 | Threshold |
| --- | --- | ---: | ---: | ---: | ---: |
| `surface:ambientcg:planks040` | horizontal | 0.086505 | 0.013881 | 0.026838 | 0.080514 |
| `surface:ambientcg:roofingtiles006` | vertical | 0.021169 | 0.002034 | 0.006122 | 0.018365 |
| `surface:ambientcg:roofingtiles009` | vertical | 0.010830 | 0.000847 | 0.002542 | 0.010000 |

A 2×2 tiled preview of each flag at 256 and 512 px showed the wrap as a plank
or tile boundary rather than an obvious texture tear; `planks040` is the most
visible. A seam can still be objectionable at a grazing angle, with anisotropic
filtering, or at a different mip level. These three are inspection leads, not a
pass/fail verdict. The two marginal cases (`roofingtiles006` and
`roofingtiles009`) sit close to the absolute floor; a renderer-level tiled test
is the next evidence class.

The two lookalike candidates are also leads:

| Pair | Reason | Base pHash | Normal pHash | Histogram | Layout |
| --- | --- | ---: | ---: | ---: | ---: |
| `roofingtiles014a` / `roofingtiles014b` | lookalike | 8 | 18 | 0.8291 | 0.8629 |
| `roofingtiles001` / `roofingtiles003` | structural family | 14 | 4 | 0.5044 | 0.7557 |

These are expected variant-family shapes (same roof-tile structure, different
tone/weathering), not duplicate bytes. Keep both materials and link them as
variants if a later renderer package needs to avoid repeated map transfer. The
closest base-color test pair, `roofingtiles001` / `roofingtiles002` (distance 6),
did not meet the combined histogram/layout threshold. `diamondplate009` /
`moss002` ties at distance 6 but has zero histogram overlap and different
categories, another reminder that pHash alone is not a duplicate decision.

### Uncertain scale/aspect: PavingStones150

`surface:ambientcg:pavingstones150` matches its provider record (90 × 90 cm), but
the image is 2048 × 1024 and the web variant is 1024 × 512. Derived density is
therefore anisotropic: 22.756 × 11.378 px/cm source and 11.378 × 5.689 px/cm web.
This is not a scale conflict; it is an unresolved mapping question. The source
may represent two horizontal repeats, a half-height tile, or a provider metadata
error. Do not silently stretch it to a square. LUMEN needs either an explicit
per-axis tiling decision or a tiled render check before using this material at
1:1.

## Variant and channel-packing policy

1. **Exact duplicate:** one payload may be referenced by multiple stable material
   IDs only when the bytes, license and map semantics are identical. Keep a
   variant link, not a second copy.
2. **Lookalike or structural family:** never merge or delete automatically.
   Compare category, map roles, scale and a visual render. Color, scale and
   seasonal variants are legitimate library content.
3. **Seam flag:** verify with a tiled render at the intended viewing distance and
   mip level before rejecting. A seam is a visual finding, not a source-integrity
   failure.
4. **Scale:** a provider-declared size is metadata, not a calibration result.
   Undeclared stays `null`; never infer a scale from a material name or a
   screenshot. Measured calibration needs an independent reference.
5. **Channel packing:** no automatic packing in this gate. If LUMEN proposes an
   ORM-style or other packed map, preserve declared channel semantics and color
   space, keep base color separate, prove the source channels are complete, and
   measure compressed bytes, decoded residency, GPU upload and visual difference
   before promotion. Packing must not hide `missing_required_maps`.
6. **Resolution:** keep the existing 2K–4K admission rule. An 8K variant is not a
   promoted tier merely because it exists; it needs a measured improvement.

## Limits

- Header checks use the image container, not a full pixel decode or ICC audit.
- Physical sizes come from ambientCG detail pages; Poly Haven has no equivalent
  local field. Absence is recorded, not guessed.
- Texel density is arithmetic from the declared size. It is not a measured
  texture-to-surface calibration and says nothing about UV mapping in the viewer.
- Seam measurement covers base color at a bounded decode. It can hide a
  one-pixel crack in a 4K source and does not yet audit normal, roughness or
  height tiling.
- Perceptual thresholds are corpus-specific and provisional. They are designed
  to produce a short inspection list, not an admission verdict.
- The tool trusts the inventory export for SHA-256 and source integrity. Run the
  inventory first on a changed corpus; do not run this audit against an
  unverified directory.

## Current conclusion

The verified corpus has no exact base-color duplicates, no conflicting or
missing provider scales, and no variant-header mismatches. Three seam leads and
two lookalike leads remain for renderer-level or visual inspection. The corpus is
not certified seamless or physically calibrated by this report.

Physical scale and realism of the materials the Nannestad scene actually
samples are audited in [nannestad-materials.md](nannestad-materials.md); the
provider-scale checks here are library-wide.
