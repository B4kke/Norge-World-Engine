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
