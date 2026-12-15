# SURFACE worklog

Record date, exact code/input revision, decisions, measurements and failed checks. Distinguish downloaded, processed, runtime-loaded and independently validated. Store large evidence locally, not in Git.

## 2026-12-15 • Bootstrap

- Isolated worktree and branch from PR #92 `117be0211cc4c7232992ceb90b7f043dec32971e`.
- Reuse the 319-resource verified local inventory; no new library download. Keep #91, UE and the existing #92 checkout untouched.
- First gate: verify 229 PBR sources and registry export while a separate worker prepares the optimization pilot. Known dependency: existing #92 check treats JSON key order as semantic; reproduction belongs on the stacked branch.

- Inventory: 229/229 materials passed recorded local SHA-256 and size checks (9,599,079,266 source bytes). All include base color, GL normal and roughness; only 55 declare physical scale. See [inventory evidence](inventory.md). Embedded model textures are not yet covered by this baseline.
- Python inventory regressions: 5/5. Export writes a portable metadata snapshot; neither source nor derived texture files enter Git.
- #92 catalog regression: compare the four required role keys without imposing object serialization order. Original material test and real offline `--material-bindings` CLI overlay both reached `GROUND_MATERIAL_ASSETS_PASS`. No changes to #92 itself.
