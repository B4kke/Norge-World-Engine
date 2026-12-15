# SURFACE worklog

Record date, exact code/input revision, decisions, measurements and failed checks. Distinguish downloaded, processed, runtime-loaded and independently validated. Store large evidence locally, not in Git.

## 2026-12-15 • Bootstrap

- Isolated worktree and branch from PR #92 `117be0211cc4c7232992ceb90b7f043dec32971e`.
- Reuse the 319-resource verified local inventory; no new library download. Keep #91, UE and the existing #92 checkout untouched.
- First gate: verify 229 PBR sources and registry export while a separate worker prepares the optimization pilot. Known dependency: existing #92 check treats JSON key order as semantic; reproduction belongs on the stacked branch.

- Inventory: 229/229 materials passed recorded local SHA-256 and size checks (9,599,079,266 source bytes). All include base color, GL normal and roughness; only 55 declare physical scale. See [inventory evidence](inventory.md). Embedded model textures are not yet covered by this baseline.
- Python inventory regressions: 5/5. Export writes a portable metadata snapshot; neither source nor derived texture files enter Git.
- #92 catalog regression: compare the four required role keys without imposing object serialization order. Original material test and real offline `--material-bindings` CLI overlay both reached `GROUND_MATERIAL_ASSETS_PASS`. No changes to #92 itself.

## 2026-12-15 • First texture QA and export pilot

- The second inventory pass still reports 229 verified, zero failed and 11 pre-blocked. Reused source/variant paths now reject inconsistent SHA-256 or size declarations; SENTINEL reproduced the original false acceptance and checked the corrected behavior.
- [Model texture scan](model-textures.md): 100 web GLBs, 16 source glTFs and 44 generated prop GLBs, zero scan failures. The web build has 37 image entries shared by sRGB and linear roles; inspect renderer bindings before changing them.
- [Asphalt007 pilot](../../tools/visual-data/surface-pack/README.md): five correctly labeled KTX2 files with 11 mips each, validated and decoded in an isolated WebGL2 scene on RTX 2080 Super. The KTX2 maps cost 4,265,133 bytes on disk vs 2,431,139 for the source web JPEGs; not a transfer saving. 6,990,640 bytes is compressed GPU upload payload, not measured VRAM; the two timing samples do not establish a speedup. Same-camera screenshots and exact artifacts are preserved locally.
- Separate Unreal import package: five SHA-256-verified 2K maps, 17,515,540 source bytes, DX normal and declared color spaces; no editor, cooking or runtime claim.
- Do not promote these variants to the app yet. Next, calibrate physical units and visual QA, resolve role conflicts, test channel packing/encoding against transfer and quality budgets, and run matched-backend GPU timing and VRAM checks with LUMEN/STRØM. Keep FORGE untouched.

- OpenCode profile: `.opencode/agents/SURFACE.md` is a selectable primary agent. Open the `NWE-SURFACE` worktree in OpenCode, select SURFACE and tell it to resume the queue. No default agent or model is forced. Persistence comes from the branch, queue and worklog; OpenCode must have a running session to execute work.

## 2026-12-15 • Scale, seam and lookalike audit

- Inputs: portable export from PR #92 head `117be0211cc4c7232992ceb90b7f043dec32971e` (229 verified, 0 failed, 11 pre-blocked) and 30 local ambientCG detail pages. No provider calls, source writes or new downloads.
- New read-only [surface_quality.py](../../tools/visual-data/surface_quality.py) consumes that export, checks every variant header, joins provider scale metadata, measures periodic edges and compares perceptual hashes. Output and contact sheet stayed in `/tmp/opencode/surface-qa/`; neither enters Git. The optional contact sheet is a local visual aid.
- Headers: 2,515 variant headers checked; 0 dimension/format mismatches.
- Scale: 55 declared sizes; 55/55 match the local provider record; 0 conflicts; 0 provider scales missing from the registry. 174/229 remain undeclared (163 ambientCG, 11 Poly Haven). Derived source x-axis density is 3.793–54.613 px/cm (median 14.124); web x-axis 1.896–22.756 px/cm (median 5.120).
- Uncertain scale/aspect: `pavingstones150` is 2048×1024 (web 1024×512) against a provider-declared 90×90 cm, so density is anisotropic. This is not a provider conflict; it needs an explicit per-axis tiling or render check before 1:1 use.
- Seams: three advisory flags at a bounded 256 px base-color decode: `planks040` horizontal (0.086505, threshold 0.080514), `roofingtiles006` vertical (0.021169, threshold 0.018365) and `roofingtiles009` vertical (0.010830, threshold 0.010000). 2×2 local previews at 256 and 512 px showed the wraps as plank/tile boundaries rather than a torn texture; `planks040` is the most visible. This does not replace a tiled renderer/mip check. No material was rejected.
- Duplicates: 0 exact base-color groups. Two leads: `roofingtiles014a`/`014b` (lookalike, base 8, normal 18, histogram 0.8291, layout 0.8629) and `roofingtiles001`/`003` (structural family, base 14, normal 4). The nearest pHash pair (`roofingtiles001`/`002`, distance 6) failed the combined histogram/layout test, so pHash alone was not used. No merge, delete or relabel.
- Tests: 13/13 `test_surface_quality.py`; 24/24 `test_surface*.py` including the existing inventory and model-texture suites. The inventory role parser was extracted without changing its behavior and now has direct coverage for web and Poly Haven names.
- Limits recorded in [quality.md](quality.md): headers are not a full decode; scale is provider metadata, not calibration; seam analysis is base-color-only at 256 px and can hide a one-pixel crack; perceptual thresholds are provisional and corpus-specific.
- Queue effect: SURFACE-01 is verified with explicit limits; the automated part of SURFACE-05 is recorded, while model-embedded texture provenance/semantics remain. SURFACE-02 and SURFACE-03 remain handoff/coordination-blocked. No push or merge without separate approval.
