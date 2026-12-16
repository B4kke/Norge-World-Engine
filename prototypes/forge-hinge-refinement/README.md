# FORGE phase 36 — bounded hinge refinement

Isolated prototype, based on PR #91 phase 35 head 1c8cb85. Do not merge into
FORGE while its K real-source comparison is queued. No compiler or runtime
behavior changes in this branch.

The existing segmented model uses a discrete direction/offset search. This
prototype refines existing hinge lines with fixed 3-level coordinate descent
(angle and metric offset), train fitting and validation ranking only. No
new hinge is invented, and final-test points are not accepted by the API.
Limit: 25 fits for one hinge, 73 for three. Existing topology, support,
per-region residual, ground and shell gates must remain unchanged if integrated.
The fixed minimum improvement of 2 mm and search levels are experimental.

## Reproduce
```bash
cd prototypes/forge-hinge-refinement
OPENBLAS_NUM_THREADS=1 python -m unittest -v
```
Local synthetic test on NumPy 2.3.5: 2 tests passed in 0.047 s. Three constructed
off-axis single-ridge cases (deliberately coarse initial line, least squares,
not the full compiler) gave untouched spatial-fold RMSE:

| Normal angle | Initial | Refined |
|---|---:|---:|
| 7 degrees | 0.2539 m | 0.0186 m |
| 22 degrees | 0.2541 m | 0.0219 m |
| 37 degrees | 0.2635 m | 0.0235 m |

Flat/no-hinge case unchanged; deterministic repeated fit; invalid cell rejected.
This demonstrates refinement potential only, not gain against the complete
existing coarse search, real-source roof coverage, or chimney recovery.
Next: compare actual coarse-search output with this refinement on the same
development folds (robust fit), choose the refined model before looking at the
final-test fold, and apply all existing geometry gates. Do not retry after
a failed test using the same test fold. Real matched J/K evidence takes
precedence; a separate future real arm needs a predeclared validation protocol.

## Full compiler comparison (follow-up)

On this isolated branch, `segmented_roof_preview(..., refine_hinges=True)`
selects a development-only refined model before its untouched final-test fold,
then executes the original gates. Default false; no runtime caller enabled.
`RefinedSegmentedRoofTests.test_paired_actual_coarse_search_and_refined` reports
`HINGE_REFINEMENT_MATRIX` for six fixed cases and verifies topology, the flat
control and rejection of a large interior gap. Run from repository root after
installing the compiler:
```bash
OPENBLAS_NUM_THREADS=1 python -m unittest discover -s engine/compiler/tests -p test_reconstruction_hybrid.py -v
```
Branch-specific CI also runs the existing multisource, terrain and TIN suites.
Results pending at publication; the earlier prototype numbers are not results
of this full comparison. Do not select a model based on the paired test scores
during a real validation run.
