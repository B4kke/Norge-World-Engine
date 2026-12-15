# SURFACE queue

Base: PR #92, branch `agent/forge-polyhaven-library`, initial verified head `117be0211cc4c7232992ceb90b7f043dec32971e`. See [role](../../.agents/roles/surface-materials.md) and [worklog](worklog.md). The list is ordered; after evidence is written, move to the first actionable item. Keep state in this file and cross-project coordination with Frank. Do not redo verified work or hide blockers.

| ID | State | Acceptance |
|---|---|---|
| SURFACE-01 | Verified with explicit limits: 2,515 variant headers match (0 mismatches); 55/55 declared scales match the local provider record; 174 have no provider-declared scale and none are locally fillable. No measured calibration claimed. | Verify all 229 PBR entries against local sources; inventory modeled texture dependencies separately; report missing and uncertain metadata plus semantic gaps. |
| SURFACE-02 | Export verified; handoff to LUMEN/FORGE pending | Versioned portable export with stable IDs and strict local provenance, license and map semantics. Offer sample independently to LUMEN/FORGE. |
| SURFACE-03 | Blocked on LUMEN/STRØM matched-backend and VRAM evidence; pilot capture exists, no promotion | Local KTX2/Basis pilot with mips and separate Unreal assets; matched captures, disk bytes, GPU/cost and backend evidence. No generated binaries in Git. |
| SURFACE-04 | Fixed on stack; independent review pending | Coordinate #92 order-dependent catalog regression without touching its worktree or FORGE #91; test original and CLI export. |
| SURFACE-05 | Verified with limits: seam/lookalike/variant policy in [quality.md](quality.md); runtime material provenance, physical scale and realism audit in [nannestad-materials.md](nannestad-materials.md). Independent review pending (SURFACE-07). | Finish model texture provenance and semantics; add perceptual dedupe, seam detection and variant/packing policy; record limitations on corpus and thresholds. |
| SURFACE-06 | Ready after 05 | Propose only verified gaps; quote source, rights and actual expected source/peak disk bytes before incremental fetch. |
| SURFACE-07 | Review gate | SENTINEL independently checks provenance, rejected fixtures, visual and timing evidence. Frank coordinates documented handoff and next queue item; no automatic merge/deploy. |

Current blockers (2026-12-15): SURFACE-02 needs an actual LUMEN/FORGE consumer
offer; SURFACE-03 needs matched-backend capture, GPU timing and VRAM evidence
from LUMEN/STRØM; SURFACE-04 and SURFACE-07 need independent review. The
automated part of SURFACE-05 is unblocked and recorded in
[quality.md](quality.md); model-embedded texture semantics remain.
