# SURFACE queue

Base: PR #92, branch `agent/forge-polyhaven-library`, initial verified head `117be0211cc4c7232992ceb90b7f043dec32971e`. See [role](../../.agents/roles/surface-materials.md) and [worklog](worklog.md). The list is ordered; after evidence is written, move to the first actionable item. Keep state in this file and cross-project coordination with Frank. Do not redo verified work or hide blockers.

| ID | State | Acceptance |
|---|---|---|
| SURFACE-01 | PBR and model scans verified; provenance/physical scale and coverage QA ongoing | Verify all 229 PBR entries against local sources; inventory modeled texture dependencies separately; report missing and uncertain metadata plus semantic gaps. |
| SURFACE-02 | Pilot export verified; integration pending | Versioned portable export with stable IDs and strict local provenance, license and map semantics. Offer sample independently to LUMEN/FORGE. |
| SURFACE-03 | Pilot rendered; runtime QA pending | Local KTX2/Basis pilot with mips and separate Unreal assets; matched captures, disk bytes, GPU/cost and backend evidence. No generated binaries in Git. |
| SURFACE-04 | Fixed on stack; review pending | Coordinate #92 order-dependent catalog regression without touching its worktree or FORGE #91; test original and CLI export. |
| SURFACE-05 | Ready after 01–03 | Finish model texture provenance and semantics; add perceptual dedupe, seam detection and variant/packing policy; record limitations on corpus and thresholds. |
| SURFACE-06 | Ready after 05 | Propose only verified gaps; quote source, rights and actual expected source/peak disk bytes before incremental fetch. |
| SURFACE-07 | Review gate | SENTINEL independently checks provenance, rejected fixtures, visual and timing evidence. Frank coordinates documented handoff and next queue item; no automatic merge/deploy. |
