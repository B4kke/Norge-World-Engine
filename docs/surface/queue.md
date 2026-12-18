# SURFACE queue

Base: PR #92, branch `agent/forge-polyhaven-library`, initial verified head `117be0211cc4c7232992ceb90b7f043dec32971e`. See [role](../../.agents/roles/surface-materials.md) and [worklog](worklog.md). The list is ordered; after evidence is written, move to the first actionable item. Keep state in this file and cross-project coordination with Frank. Do not redo verified work or hide blockers.

| ID | State | Acceptance |
|---|---|---|
| SURFACE-01 | Verified with explicit limits: 2,515 variant headers match (0 mismatches); 55/55 declared scales match the local provider record; 174 have no provider-declared scale and none are locally fillable. No measured calibration claimed. | Verify all 229 PBR entries against local sources; inventory modeled texture dependencies separately; report missing and uncertain metadata plus semantic gaps. |
| SURFACE-02 | Contract v2 implemented and validated on 229 materials (0 errors); LUMEN scale-correction contract (8 bindings, 5 LUMEN-fixable); catalog sizes applied (walls 1.57 m, roofs 8 m); LUMEN/model patches verified but unapplied; handoff offer in [contract-v2.md](contract-v2.md); FORGE/LUMEN/STRØM acceptance pending | Versioned portable export with stable IDs and strict local provenance, license and map semantics. Offer sample independently to LUMEN/FORGE. |
| SURFACE-03 | Capture/VRAM harness exists (2026-12-18): separate headed Chrome on the RTX 2080 Super presents WebGPU natively when Vulkan enumeration is restricted to the NVIDIA ICD (`VK_ICD_FILENAMES`); observed scene VRAM high baseline 1686 MiB (repeats 1686-1722), per-category at high: shadows=0 −201 MiB, vegetation=low −60 MiB, textures=compact −29 MiB, res=0.75 −30 MiB (one knob at a time; terrain not URL-isolable). Frame intervals attempted 2026-12-18: rAF never ticked in the CDP-headed harness (0 callbacks in 7 scans despite visible+focused document; app loop is rAF-driven) — not measurable here, needs a focused user session. Transient black presentation seen intermittently (may partly be harness BeginFrame/occlusion starvation; hypotheses labelled in worklog). Still blocked on a KTX2 encoder; offline JPEG/WebP comparison recorded, no format promoted | Local KTX2/Basis pilot with mips and separate Unreal assets; matched captures, disk bytes, GPU/cost and backend evidence. No generated binaries in Git. |
| SURFACE-04 | Fixed on stack; independent review pending | Coordinate #92 order-dependent catalog regression without touching its worktree or FORGE #91; test original and CLI export. |
| SURFACE-05 | Verified with limits: seam/lookalike/variant policy in [quality.md](quality.md); runtime audit in [nannestad-materials.md](nannestad-materials.md); non-destructive GLB repair pipeline (32 repairs in 17 copies, sources unchanged); independent review pending (SURFACE-07) | Finish model texture provenance and semantics; add perceptual dedupe, seam detection and variant/packing policy; record limitations on corpus and thresholds. |
| SURFACE-06 | Admitted 2026-12-18 ([acquisition-preflight-06.md](acquisition-preflight-06.md)): Poly Haven `bitumen` + `gravel` 2K JPG sets (MD5-verified) and ambientCG `RoadLines001` 2K-JPG decal downloaded outside Git, decoded/seam-checked and admitted to the local registry (232 materials, contract PASS); resolver gap rules for nature gravel, roof felt and marking paint converted to strict family rules — coverage 27 documented / 3 probable / 2 missing. Glass and water remain missing by design (no verified CC0 candidate). Binaries stay in local cache only | Propose only verified gaps; quote source, rights and actual expected source/peak disk bytes before incremental fetch. |
| SURFACE-07 | Review gate | SENTINEL independently checks provenance, rejected fixtures, visual and timing evidence. Frank coordinates documented handoff and next queue item; no automatic merge/deploy. |
| SURFACE-08 | Experimental FORGE binding verified: artifact 16942933422, 18/18 GLB and canonical hashes, 6 bound models, 12 illustrative materials, 6 unknown floors, 0 errors; no promotion | Consume verified FORGE material-ready GLBs through a versioned adapter; verify hashes, CRS, datum, origin and geometry; bind materials without claiming observed evidence. |

Current blockers (2026-12-18): SURFACE-02 has an implemented contract but
needs actual FORGE/LUMEN/STRØM acceptance; SURFACE-03 has a working
matched-backend capture/VRAM harness on the RTX 2080 Super (WebGPU presents
with the NVIDIA ICD restricted; see worklog 2026-12-18) but still needs a
KTX2 encoder and per-resource GPU evidence from LUMEN/STRØM;
LUMEN handoff open: lowest graphics tier presents black in WebGPU at
`samples:0` (`aa=4` presents; power preference exonerated). Desktop shortcut
fixed 2026-12-18 (`launch-nwe-webgpu`: `aa=off`→`aa=4`, `VK_ICD_FILENAMES`
added beside `VK_DRIVER_FILES`); cold-start recipe verified RTX + visible
WebGPU but held only 3/5 at low (2/2 at high) — intermittent black
presentation remains open.
SURFACE-04 and SURFACE-07 need independent review. SURFACE-05 evidence is
complete; SURFACE-06 is admitted (2026-12-18) and glass / water stay missing
for lack of a verified candidate.
SURFACE-08 is structurally verified but has no visual/GPU validation and no
observed material evidence from FORGE.


FORGE/Frank review: family/role-safe resolver implemented; targeted CI and refreshed 229-material coverage pending. Previous coverage counts are historical. Consumer artifact acceptance and LUMEN scale changes remain separate.


Independent review: adapter fail-closed identity/topology/material fixes and multi-campaign diagnostic counting implemented; CI and actual artifact rerun pending. No production admission.


Review follow-up: normal-mode and budget-aware selection fixes implemented; CI and actual library rerun pending.
