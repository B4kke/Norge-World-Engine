# FORGE — evidence-led reconstruction research (2026-12-15)

Status: research / proposed comparative experiment, not selected dependencies or production admission.
Baseline: PR #91 phase 25, exact replay run 49659869326, artifact 16937382846.
The 200 m selected cores contain 5/40 closed centre buildings and 7/13 Ramstad;
not a census, nor independent geometric ground truth. Donor fusion and native
TIN did not improve counts. Primary ground byte identity is a protected invariant.

## Code audit and first experiment
`reconstruction_release_building_probe.py` uses CELL=0.2m and declares nominal
photo densities 4 (5997) and 25 (5679) pts/m². Centre fine-grid median occupancy
14.47% is close to the homogeneous Poisson illustrative occupancy at 4 pts/m²:
1-exp(-4*0.2²)=14.79%. At 2 and 5 pts/m² the corresponding values are 7.69%
and 18.13%. This is not a sensor model or proof of full coverage: sampling is
not necessarily random, point classes and clipping matter, and nominal density
is not measured local density. Raw fine-grid occupancy is not actual roof
coverage. `reconstruction_cli.py` already uses density-aware fit support
(1.2/sqrt(nominal)); native TIN also has coarse support. The dense completion
and boundary gates still need an ablation; do not relax them indiscriminately.
Measure raw point spacing, supported area, largest empty region, edge-distance
and angular support per plane, using independent spatial folds and multiple
grid origins/resolutions. Retain native raw XYZ before raster p90 aggregation.

The actual A/B/C probe manifest does not set temporal_fusion=true, even though
the compiler contains opt-in local temporal controls. A/B/C is not a validation
of temporal arbitration; source fusion has its own epoch gates. Replay with a
separate opt-in D arm, record temporal-control sufficiency and changed/unchanged/
unknown, keep original A/B/C fixed. No hard global newer-wins policy.

## Primary research and reusable tools
| Candidate | Evidence and limits | License / disposition |
| --- | --- | --- |
| Roofer / 3DBAG | https://github.com/3DBAG/roofer ; https://repository.tudelft.nl/record/uuid%3A2f82cab7-8626-4ae0-a4b7-44c5503ed70f ; production-scale 10 million building workflow; region-growing planes, line arrangement, graph-cut labelling, extrusion, multiple LoDs. Requires aligned roofprints, classified ground/building points, recommends ~10 pts/m² and few holes: https://innovation.3dbag.nl/roofer/data_requirements.html . CLI output CityJSONSeq; built-in density and nodata metrics, multi-cloud selection: https://innovation.3dbag.nl/roofer/cli_application.html . 2026 changelog describes improved validity and deterministic cutoffs: https://github.com/3DBAG/roofer/blob/main/CHANGELOG.md | GPLv3; first isolated offline CLI benchmark, pin version/digest and review distribution obligations; no copy into NWE core. |
| 3DBAG temporal selection | https://docs.3dbag.nl/en/overview/release_notes/ ; https://docs.3dbag.nl/en/overview/sources/ ; older AHN3 selected for ~8.5% in documented release if no mutation and better coverage. Prefer per-object selection before local donor blending. | Study method; no Dutch data required for Norwegian production. |
| City3D / PolyFit | https://www.mdpi.com/2072-4292/14/9/2254 ; https://github.com/tudelft3d/City3D ; https://github.com/LiangliangNan/PolyFit ; hypothesis-selection with inferred vertical walls; robust topology constraints; independent 2025 benchmark shows severe outliers and failure on commercial test area. | Secondary comparator; audit code and solver licenses before use. |
| GEOBENCH 2025 | https://doi.org/10.5194/isprs-archives-XLVIII-1-W6-2025-83-2025 ; 4 areas, at least 10 pulses/m², high-quality manual reference, Roofer and SimpliCity-B 1.49m roof Z RMSE, TerraScan 1.67m, City3D 9.65m with P2 failure. Different from NWE local holdout; no target performance claim. Metrics include under/oversegmentation and elevation. | https://github.com/IGNF/pyscoring for external scoring; check license before embedding. |
| Roofline extraction | https://repository.tudelft.nl/record/uuid%3A93091ce0-2aa5-4b71-854e-43cb9ed37e07 ; https://github.com/tudelft3d/Roofline-extraction-from-orthophotos ; roofline proposals from true orthophotos, partition then fit heights using 3D measurements, no model training required. Ordinary ortho may have roof displacement; no image-derived roofline authority without rights/registration. | GPLv3; later offline test with rights-cleared true ortho. |
| py4dgeo / M3C2-EP | https://github.com/3dgeo-heidelberg/py4dgeo ; https://www.geog.uni-heidelberg.de/en/3dgeo/projects-of-the-3dgeo-research-group/m3c2-ep ; stable-area registration and statistical change detection, account for alignment uncertainty; full EP requires adequate uncertainty metadata. | MIT (package; review bundled exceptions); optional diagnostic comparator, no unconditional corrections. |
| LiDAR-guided dense matching | https://www.sciencedirect.com/science/article/pii/S0924271620300393 (2020) ; preserve older LiDAR in unchanged areas, photogrammetry in changed ones; requires image inputs for original method. https://www.mdpi.com/2072-4292/11/20/2417 (2019) multimodal change detection with imperfect precision/recall. https://doi.org/10.1007/s12518-026-00748-5 (2026) TLS/UAV fusion, 86.9% completeness not transferable to airborne-only data. | Conceptual evidence; no assumption of available raw imagery or ground scans. |
| NTNU Nordig | https://www.ntnu.edu/nordig-ai-lab/automatic-3d-building-reconstruction ; https://onlinelibrary.wiley.com/doi/full/10.1111/phor.12420 ; RoofNTNU 930 annotated roofs, Trondheim 2018 ALS 12–20 pts/m²; https://www.tandfonline.com/doi/full/10.1080/17538947.2023.2283486 ; local architectural relevance but higher density, dataset/weights access and rights unverified. | Research/contact candidate, not admitted. |
| Point2Roof / Point2Building / Para-Roof | https://github.com/Li-Li-Whu/Point2Roof ; https://doi.org/10.1016/j.isprsjprs.2024.07.012 ; https://github.com/prs-eth/point2building ; https://www.sciencedirect.com/science/article/pii/S0957417425043751 ; https://github.com/YuncongLiu-666/Pararoof ; neural wireframe/mesh proposals and parametric roof primitive optimization. Can invent unobserved structure; test only after classical comparator. | Point2Roof code MIT; other code, data and weights rights need verification. Building3D https://building3d.ucalgary.ca/ dataset/benchmark CC BY-NC-SA, research-only pending rights review. |
| City4CFD / 3dfier | https://github.com/tudelft3d/City4CFD ; https://www.sciencedirect.com/science/article/pii/S0360132324008205 ; terrain/roads/water/buildings seamless geometry; 95% NL / 90% US geometrical validity, not surveyed accuracy. https://github.com/tudelft3d/3dfier GPLv3, semantic elevation and stitched surfaces. | Reference for terrain integration, not replacement of accepted terrain. Review all code licenses. |
| val3dity / CityJSON | https://github.com/tudelft3d/val3dity GPLv3; ISO19107 validation. https://www.cityjson.org/specs/ ; CityJSON exchange preserves semantics and transform; separate from GLB rendering. | Isolated validator; retain NWE source IDs and exact transform. |

Recent research watch: https://doi.org/10.3390/ijgi15020092 (2026 adaptive
supervoxels/graph-cut); https://isprs-annals.copernicus.org/articles/XII-4-W1-2026/285/2026/
(2026 Mumford-Shah segmentation/global roof planes); research not benchmarked in NWE.

## Norway-specific source guard
Kartverket https://www.kartverket.no/geodataarbeid/nasjonal-detaljert-hoydemodell/status-hoydemodell
describes NDH minimum 2 pts/m², local 5, and image matching primarily above
treeline with weaker elevation accuracy. https://kartverket.no/api-og-data/terrengdata
describes LAZ and DTM/DOM GeoTIFF and download services. For every actual
campaign verify point classes, density, date, CRS/datum, coverage, rights and
byte hash. DOM/DTM derivatives of the same point cloud are correlated evidence,
not independent votes. DOM maximum-bin estimator can contain vegetation and
roof-edge mixing: https://kartkatalog.geonorge.no/no/metadata/35e66707-942c-4aa2-9945-d769c2aeba35 .
FKB rooflines/ridges/steps would help https://dokument.geonorge.no/nasjonale-standarder-og-veiledere/kartleggingsinstrukser/registreringsinstruks-fotogrammetrisk-fkb-bygning/5.0%20-%202024-01-01/index.html .
Kartverket's 2025 feasibility study https://www.kartverket.no/en/about-kartverket/nyheter/forskning-og-utvikling/2025/november/rapport-om-forprosjekt-volumgeometri-i-norsk-geodataforvalting/
recommends derived volumes/CityGML. FKB-Building metadata identifies Norge digitalt
license https://kartkatalog.geonorge.no/no/metadata/8b4304ea-4fb0-479c-a24d-fa225e2c6e97 ;
do not assume free acquisition/redistribution. Open building points omit
extensions and demolished buildings https://data.norge.no/nb/datasets/1709665c-99c0-30bf-8d16-bb821ebdc0bc/matrikkelen-bygningspunkt .
OSM footprints are not necessarily roofprints; measure lateral offset and
roof overhang vs wall footprints; do not mutate accepted footprint silently.

## Proposed next task: NWE-RECON-26 external comparator
1. Pin and preserve original A/B/C artifact, input archives, source IDs and
   OSM snapshot; run the upstream Roofer demo as environment check.
2. Per building export each source separately as native XYZ/classified LAS
   with explicit measured vs inferred classifications, stable ID, same CRS
   and bounds; no false class 6 or duplicated raster cells. Test LiDAR
   campaigns individually first, then photo only with documented classification.
   Pass fixed DTM floor where available; disable arbitrary tile-min fallback,
   clipping or record clipping as a distinct geometry hypothesis.
3. Run Roofer CLI in isolated preprocessing, emit CityJSONSeq and logs. Compare
   per-object count, no-data radius/fraction, signed bias, spatial holdout RMSE/
   P90, topology, LoD, CPU/RSS and triangles. Independent withheld campaign or
   surveyed reference separately where licensed; same-source holdout is not
   absolute accuracy. Validate with val3dity. Count misses and incorrect
   successes, not just conditional errors on exported objects.
4. Add opt-in temporal D arm and native-density occupancy analysis independent
   of backend. Treat changed/unknown as distinct from unchanged; compare
   campaigns before allowing donor contribution. Hold-out source must not
   contribute to training or selection; do not count correlated DOM/DTM as
   independent.
5. Proposed evidence gate: improvement in usable geometry over 12/53 with no
   unreported failures or primary ground hash change; preserve prior accepted
   buildings and quantify accuracy tradeoffs on the same common subset. Separate
   closed/valid from evidence-backed; fall back to documented LoD1 or existing
   curated assets, never promote fabricated geometry. Report Pareto metrics
   rather than force a coverage target through threshold relaxation.
6. Scale only after isolated pass: deterministic 3 x 3 km (9 km²) acceptance
   extent, source coverage masks, tile halo and ownership/seam tests; do not
   run full fine-grid world allocation. Continue SURFACE/LUMEN handoff separately.

No new dependencies, code copies, dataset acquisitions or architecture choices
approved. No third-party software installed or run during this research.


User-directed follow-up: external comparator deferred; prioritize native structural completion and temporal D/E ablation using existing algorithms. See phase 26 in multisource-reconstruction.md.
