# Multisource reconstruction — experimental offline candidate

FORGE / NWE-RECON-01. Extends, does not replace, existing NHM height and roof-direction experiments. No pinned runtime data is changed.

## Run

Install the existing compiler with Python 3.12+:
```sh
python -m pip install ./engine/compiler
python -m unittest discover -s engine/compiler/tests -p test_multisource_reconstruction.py -v
python -m nwe_compiler.reconstruction_cli /path/to/manifest.json /path/to/candidate.json
```

The manifest provides horizontal_crs EPSG:25832, vertical_datum NN2000, grid
{west,north,cell,width,height}, and sources keyed by dtm, dom, lidar,
photogeometry, footprints. Each source has path, sha256, dataset, snapshot,
license, attribution, horizontal_crs and vertical_datum (except footprints).
Footprints are a GeoJSON FeatureCollection with unique IDs in explicitly
declared projected coordinates. DTM/DOM and photogeometry are single-band absolute-elevation GeoTIFFs.
Without an alignment policy they must exactly match the target north-up grid.
With explicit alignment nearest or bilinear, source EPSG:25832/25833 raster
windows are warped to the target; a separate support mask excludes nodata
contamination. Direct LAS/LAZ uses laspy/lazrs, scans in 500k chunks, excludes
withheld points and clips in target CRS, rejecting tiles above 8M retained
points. Alternatively use normalized NPZ with xyz/classification, EPSG:25832.
Source CRS metadata is checked against declarations for LAS and rasters.
No vertical transform: embedded compound heights must be EPSG:5941; other
vertical systems/realizations require a separate documented transform. A
horizontal-only header still needs independently verified NN2000 metadata.
Photogrammetric mesh/point-cloud conversion is not implemented. Do not assume
that a file name proves its datum.
Raw bulk data and candidate output belong outside Git.

## Implemented

- Vectorized per-cell robust quantiles and sample counts, separate LAS
  ground/building/vegetation/generic surface layers.
- Explicit candidate selection by declared priority with NaN for missing or
  conflicting cells; DOM-DTM heights only where both are valid. These are
  diagnostic rules, not authoritative seam decisions.
- Independent robust flat, single-plane, asymmetric gable and rectangular
  hip/pyramid roof fitting per source, disjoint spatial train/validation/test
  cells, coverage, inlier fraction and RMSE. Contradictory
  overlapping roof observations and divergent accepted models reject the
  building candidate. Complex roofs remain unresolved, not falsely flattened.
- Ridge splitting and constrained triangulation including footprint holes;
  closed shell only when every base vertex has valid terrain height and
  oriented manifold-edge checks pass. Walls/floor are illustrative, not
  surveyed. Non-manifold output is rejected.
- Classified LiDAR canopy components with p95 height and mapped extent.
  A component may contain multiple trees. Prominence-filtered watershed and
  spatial non-maximum suppression additionally emit individual crown hypotheses;
  species and actual stem count remain unknown.
- Canonical JSON candidate, input hashes and explicit experimental status.
  Optional --grid-output DIRECTORY exports deterministic little-endian NPY
  arrays with hashes, byte counts, dtype, dimensions and source code legend.
  Observed ground is separate from candidate ground. Optional manifest boolean
  infer_local_ground uses bounded local plane fits (6 m radius, 20 nearest
  samples, surrounding support, 0.20 m RMSE and 0.9 slope limits); conflicts
  and extrapolation remain unfilled. The inference mask and residual map are
  exported. No runtime promotion.

## Acceptance gate

Synthetic tests cover actual compressed LAZ roundtrip and clipping, bad CRS,
nodata-aware raster alignment, missing/conflicting cells, gable/flat/hip/pyramid/
noisy/sparse roofs, mesh area and closure, watershed crown separation, local
terrain recovery and byte-identical repeated candidate/grid compilation. Thresholds
are provisional. A real Ramstad tile is required to quantify absolute
accuracy, coverage, conflicting cells, roof rejection, and mesh quality.
Real-data ingestion evidence, native photogrammetric format conversion, multiple-file
source mosaics, arbitrary complex roofs, tree species, textures, seams, LOD
and web/Unreal consumption remain follow-up work. Do not claim photorealism
or production validity before the real-data and renderer gates.


## Library and evidence notes

Use existing Rasterio, pyproj, Shapely and canonical serialization; new
pinned laspy/lazrs and scikit-image reuse mature decoding and watershed
implementations instead of reinventing formats. References:
https://laspy.readthedocs.io/en/latest/basic.html
https://scikit-image.org/docs/stable/auto_examples/segmentation/plot_watershed.html
https://epsg.io/5941

The initial CI failure was NumPy's removed 2D cross product; replaced by
an explicit planar determinant. Fix-only reconstruction and baseline CI
passed (7e3817f). Expanded eight-test synthetic reconstruction CI passed
(e01fec7); the later nine-test reconstruction and baseline CI also passed (4378db9),
including optional terrain interpolation and grid export. No actual Ramstad coverage or performance evidence yet.


## Composite roofs and photogeometry (phase 3)

When simpler roof models have poor validation scores, deterministic seeded
consensus identifies up to eight plane candidates using training cells.
All four-plane combinations and three pairings are ranked for two continuous
envelopes: max(min(A,B),min(C,D)) for crossing gables, and
min(max(A,B),max(C,D)) for crossing valleys. Each plane must have measurable
support. Model selection uses validation, not final holdout; an accepted
selection that fails its final holdout is rejected, not replaced using
the test score. These are two additional model families, not arbitrary
roof topology. Plane fits are provisional. Limit: 100,000 sampled roof
cells; larger roofs require explicit subdivision. Plane intersections
and constrained triangulation operate in local projected coordinates to
reduce precision errors at large UTM offsets.

Photogeometry can now also be an NPZ with float vertices Nx3 and integer
triangles Mx3. Declare mesh_axes "east,north,up", mesh_units "m",
horizontal_crs EPSG:25832 or EPSG:25833, vertical_datum NN2000, and optional
mesh_origin [east,north,height] applied before horizontal reprojection.
No implicit scale or axis conversion. Rasterization uses barycentric
interpolation at target cell centres, picks the uppermost covered triangle,
and exports triangle count and vertical spread diagnostics with --grid-output.
Vertical/degenerate triangles are excluded; holes remain NaN. Limit 2 million
triangles and 100 million bounding-box cell tests. This is a normalized mesh
interchange, not a native proprietary photogrammetry reader or façade texture
extractor. Source mesh CRS and datum must be verified externally.

Optional orthophoto source: 8-bit RGB GeoTIFF in UTM32/33, explicit
image_geometry "true-ortho" or "conventional-ortho", color_encoding "sRGB",
optional rgb_bands [1,2,3]. No vertical datum needed for imagery. An eroded
footprint and mask constrain sampling, with minimum 65% coverage and 20
pixels. Median sRGB and channel MAD are reported after luminance trimming.
Conventional ortho can displace roofs; the output is only observed image
colour, not physical albedo, material class, or façade texture.

Evidence: composite gable and mesh rasterization tests plus baseline passed
on d0805ae; expanded orthophoto test suite passed on 1238996. Final UTM-offset topology, valley and full mesh compiler regressions passed
on 4043f3c (13 tests, reported unittest duration 2.231 s, run 49530477429).
Existing preview3 real-data workflow had HTTP 504 during external source
acquisition on 8ebad66, independently of the synthetic compiler tests.
No actual Ramstad reconstruction, web rendering, or runtime promotion.


## Phase 4: observed façade and surface evidence

Set manifest `measure_facades: true` with the normalized photogeometry NPZ.
The compiler retains a spatial index of near-vertical triangles (absolute
vertical normal component <=0.28), queries each oriented footprint edge
including courtyard rings, rejects normals misaligned with the wall and
vertices more than 0.65 m off that wall. It clips projected triangles
in local wall coordinates (distance from edge start, absolute NN2000 Z)
to a ground/roof profile sampled every <=0.25 m. Exact union area prevents
duplicate or overlapping triangles from exaggerating coverage. At least
55% coverage is required for the observed-wall-support label. Per-edge
coverage polygon, measured area, source-triangle count and median normal
offset are exported. Missing coverage never establishes doors/windows.
Wall edges remain inferred footprint references; this is a support
analysis, not a surveyed 3D façade reconstruction or mesh replacement.

Optionally set photogeometry `vertex_color_encoding: "sRGB"` and provide
`vertex_rgb` as Nx3 uint8 array matching vertices. The per-wall colour
is a clipped-area-weighted median of triangle vertex colours (overlap
may affect colour weights even though it cannot inflate coverage).
It is observed colour, not calibrated albedo, material or texture atlas.
Vertical-only meshes still require roof/surface evidence elsewhere;
the current mesh input must contain at least one covered raster cell.

Optional source `landcover`: projected EPSG:25832 GeoJSON FeatureCollection
with unique IDs and explicit properties.surface values: asphalt, gravel,
grass, soil, rock, water, forest, paved, building, wetland. Source contract
requires dataset, snapshot, licence, attribution and digest as usual.
Overlapping different labels produce -1, no label 0; same-label overlap
does not conflict. Unknown labels remain unresolved and are reported.

Set `measure_surface_evidence: true` to export independent evidence even
without landcover. Ground cover products include source codes, distinct
label counts, low/tall surface bits, elevated classified vegetation and
green appearance from optional aligned RGB. A tall surface over a road
or other low cover label is diagnostic (canopy/overpass possible), never
an automatic reclassification. Image RGB and validity export separately.
No asphalt/gravel discrimination from RGB alone, no claim of exact grass
or tree species, no material promotion. Image resampling is nearest
neighbour, not a new texture or invented detail.


## Phase 5: raw 3D tree profiles and portable scene export

Enable `profile_trees_3d: true` in the manifest. The watershed returns
a labelled crown raster (zero is unassigned), restricted to accepted
crown components. Raw classified LiDAR returns (3/4/5 only) are attributed
by cell membership and valid candidate ground. No attribution across gaps
or to nearest tree; this can omit lower branches and stems in unlabelled
cells. Limit 8M raw input points, including normalized NPZ.

Each crown with at least 40 eligible returns exports ten relative-height
slices, robust p98 height, p50/p10 height, observed absolute/relative slice
median elevations, p90 radial spread, trimmed covariance principal axes
and support quadrants. At least eight returns per slice; four supported
slices for a profiled crown. Record returns over inferred ground and
anchor provenance explicitly. Narrow consistent lower columns across
three supported slices are stem hypotheses only; DBH and species remain
unknown. Return density and taper ratio are descriptive, not a calibrated
classifier or biological tree height guarantee.

A separate deterministic GLB exporter consumes the experimental JSON:
```sh
python -m nwe_compiler.reconstruction_cli manifest.json candidate.json --grid-output grids
python -m nwe_compiler.reconstruction_scene candidate.json scene.glb --crown-sides 12
```
Building candidate shells retain their triangle topology. Roof colour
may use observed true-ortho median sRGB converted to linear glTF factors;
walls/floor are neutral, not calibrated materials. Crown proxies use
the longest contiguous run of at least three supported, radially
distributed slices, approximate ellipses and actual median absolute Z.
Non-monotonic, partial or tile-edge profiles are omitted. End caps,
canopy material and envelopes are illustrative, not surveyed leaf or
branch surfaces. 6, 12 or 24 sides produce three fixed resolutions
(not a runtime LOD switch). No fabricated stem mesh or species asset.
For a ten-ring crown these settings yield 116, 236 or 476 triangles.

The GLB uses right-handed Y-up local metres (X=east, Y=up, Z=-north)
relative to [grid west, grid north, 0 NN2000] with exact origin and source
candidate canonical digest in extras. POSITION and NORMAL are float32,
flat-shaded triangles; geometry calculations use float64 before local
conversion. Limit 1M exported triangles, no overwrite. No terrain, road,
UV/texture, runtime collision or Unreal import automation in this file.
GLB byte structure and normals are tested synthetically; no actual
renderer import or real Ramstad evaluation has been conducted.

Phase 4 evidence recovered: 15 reconstruction tests and baseline passed
on 322fff5, runs 49531440607 and 49531440802. The final phase 4 commit
ddf6f22 also passed all five workflows (including both real-data preview
publish workflows). Phase 5 CI evidence is recorded separately.


## Phase 6: native samples and sub-metre reconstruction

One metre is not a global reconstruction target. For the user-declared
nominal densities of 2, 5 and 25 points/m², nominal spacings are 0.707,
0.447 and 0.200 m. These are average spacing estimates, not horizontal
or vertical accuracy or a promise of uniform point distribution.

A 0.20 m common analysis lattice is recommended by the density planner
for these inputs, with 0.10 m or other explicit finer cells possible for
local studies (not automatically higher accuracy). Manifest grid is still
explicit; no hidden change to existing runtime files. Add
`nominal_point_densities_m2: {"lidar": 5, "photogeometry": 25}`
using the density of the actual admitted LiDAR dataset, not the sum
of multiple nominal surveys. The resolution report flags a coarser-than-
recommended grid. The raw LAZ/NPZ file is retained externally unchanged.

At <=0.25 m (or explicit preserve_sparse_returns), one valid classified
return can populate a cell. Per-class exact return count rasters are
exported; missing cells remain missing, not fabricated samples. Roof
fitting can query original classified LiDAR XYZ using a spatial index
instead of quantizing XY to cell centres. Roof statistical support bins
remain separate from the fine lattice, with width at least 1.2/sqrt(density)
for declared point densities and at least native pixel width for rasters.
They are estimates, not independent measurements of a resampled raster.
Photogeometry also accepts explicitly georeferenced LAS/LAZ point clouds:
generic non-noise returns, p90 elevation per occupied fine cell, independent
return counts. No assumed roof classes or facade recovery from this point
format. The normalized mesh path retains original triangles for facade
analysis.

Raster normalization reports source pixel size and upsampling. A 1 m DTM
sampled onto a 20 cm lattice does not become measured 20 cm terrain.
For sparse vegetation, normalize each raw point against fine ground then
segment crowns on a support lattice of integer multiples of the fine cell
width (target at least 1.5/sqrt(density)). Label expansion is a segmentation
hypothesis, not observed fine coverage; raw point profiles still require
actual returns. Geometry is clipped to the actual tile bounds.

Plan a large fine grid without reducing cell resolution:
```sh
python -m nwe_compiler.reconstruction_cli manifest.json tile-plan.json --plan-tiles --halo-m 8
```
The planner partitions integer global row/column ranges into exclusive cores
and clipped read halos, with at most 4M cells per read window. At 0.20 m,
a 400 m square fits without halo; with 8 m halo on each side, core width
is 384 m. The plan is not automatic tile execution, seam reconciliation,
or runtime LOD. No source downsampling or aggressive mesh simplification
is introduced here. Later LOD, encoding, compression and asset streaming
must be evaluated against the retained high-resolution reference.


## Phase 7: research-informed adaptive terrain mesh

References and design choices:
- Garland & Heckbert (1995), Fast Polygonal Approximation of Terrains and
  Height Fields: https://publications.ri.cmu.edu/fast-polygonal-approximation-of-terrains-and-height-fields
  motivates terrain-specific error bounds rather than arbitrary triangle targets.
- Lindstrom & Pascucci (2002), Terrain Simplification Simplified: A General
  Framework for View-Dependent Out-of-Core Visualization, motivates spatial
  hierarchy and independent runtime refinement. This phase does not implement
  their out-of-core renderer.
- Cesium quantized mesh specification:
  https://github.com/CesiumGS/quantized-mesh
  motivates explicit edge contracts. NWE currently locks native boundary
  samples, not Cesium-style skirts or quantized mesh encoding.

The new adaptive_terrain algorithm recursively partitions rectangular
raster patches, retaining full resolution around protected features and
invalid data. It is not the cited greedy Delaunay insertion algorithm.
On each fully valid patch, subtract an affine plane P from the reference
samples. Let residual range R=max(z-P)-min(z-P). Both the NW-SE piecewise
linear reference surface and any triangle interpolated from patch samples
have residuals in that interval, including a convex-combination centre
vertex. Therefore the continuous vertical deviation is bounded by R over
that patch (up to floating point roundoff), not merely sampled at vertices.
Reject patches with R greater than the chosen tolerance. At native unit
quads use the identical reference triangulation. The reference is a
derived raster, not ground truth or measured survey accuracy.

All leaf corners along shared edge intervals are included as vertices;
this avoids T-junctions across unequal subdivisions. Native outer boundary
samples are locked by default. Cross-tile matching requires identical
shared sample rows/columns and heights. Current core/halo tile planner
does not yet orchestrate that sample overlap or reconcile source conflicts.
Invalid quads (any corner missing) are omitted without bridging holes.

Second-difference break protection is optional in the API and enabled in
the CLI: at each finite 3-sample stencil, abs(z0-2*z1+z2)>=0.08 m by
default protects all three sample positions. It detects geometric changes,
not semantic roads/curbs. User-supplied protected raster masks can instead
preserve actual feature boundaries. Default max vertical approximation
error is 0.03 m, independent from 0.20 m raster spacing. Neither is a
guarantee of absolute survey accuracy.

```sh
python -m nwe_compiler.reconstruction_terrain candidate.json grids terrain-output --tolerance-m 0.03 --break-step-m 0.08
```

Input candidate and ground raster hash are checked; the compressed indexed
NPZ contains absolute float64 ENU coordinates and int32 triangles. Report
records source and mesh digests, counts, error bound, protection and omitted
quads. The original candidate/grid is immutable. The mesh is a separate
experimental export, not runtime GLB, collision or material integration.
Triangle budget defaults to 2M; no automatic tolerance relaxation.
Further work: independent real-data validation, actual multi-tile seam
orchestration, source-native ground TIN, mesh streaming, material boundaries
and renderer integration.


## Phase 8: native classified-ground TIN

Research basis: Delaunay/Qhull simplex construction and barycentric
interpolation (https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.Delaunay.html);
Accuracy Assessment of LiDAR-Derived Digital Elevation Models Based on
Approximation Theory (Remote Sensing 2015, 7, 7062–7089,
https://www.mdpi.com/2072-4292/7/6/7062). The latter motivates evaluating
point spacing, terrain curvature and interpolation error separately.
This implementation uses existing SciPy, not a new triangulation library.

The native TIN is a separate representation of classified ground (LAS
class 2 only). XY is triangulated in local float64 coordinates. At exact
duplicate XY select the actual lower-median observed Z; if the Z spread
exceeds 0.15 m, mark the vertex conflicting and reject incident triangles.
No rounding of XY to raster cells. No manufactured extra samples.
Reject triangles exceeding the absolute longest-edge threshold (3 m),
three times the smallest of their vertices' local median neighbour
spacings (up to four neighbours), circumradius threshold (2 m), or invalid
transforms/degeneracy. These provisional thresholds are tunable, not
calibrated acceptance criteria. Rejection counts may overlap. Vertices
without supported incident triangles remain in the evidence archive.
The result is an unconstrained Delaunay candidate with holes, not a
breakline-constrained TIN; it does not prove every gap was detected.

Barycentric queries interpolate only inside accepted triangles. No
extrapolation or gap fill. Query grids retain longest edge and
circumradius as support indicators, not calibrated uncertainties.
Spatial block holdout removes deterministic groups of ground points
before refitting, reports supported fraction and RMSE, bias, p95 and max
absolute error on supported checkpoints. It is same-survey internal
validation, not an independent ground survey or absolute accuracy.
An optional DTM is aligned using an explicit nearest/bilinear policy,
then compared with the TIN; difference and conflict maps are kept
separately, no automatic elevation adjustment or source promotion.

```sh
python -m nwe_compiler.reconstruction_tin manifest.json native-tin --max-edge-m 3 --max-radius-m 2 --spacing-factor 3 --holdout-block-m 2
```

Uses the existing reconstruction manifest with lidar LAS/LAZ or
normalized NPZ and optional dtm source. DTM alignment must be explicitly
declared for this command. Checks file SHA-256, declared dataset,
license, attribution, projected CRS and NN2000. Limits: 500,000 ground
returns per TIN, 4M raster cells; partition without decimation if
exceeded. Produces compressed indexed float64 XYZ/int32 triangles,
conflicting vertex mask, hashed diagnostic NPY grids and report.
The 20 cm raster is now optional as the geometry representation, not
a bottleneck for native TIN vertices. Output remains experimental:
no constrained road/ditch breaklines, independent survey validation,
multi-tile native TIN seam handling, or renderer admission yet.


## Phase 9: hybrid fidelity and individually fitted assets

Enable `hybrid_asset_fitting: true` in the existing compiler manifest
(automatically enables raw tree profiling). The candidate contains
hybrid_assets.tree_fits, building_fidelity and object_candidates.
This is an offline experimental plan, not a runtime asset replacement.

Tree fitting uses supported crown slices, independently sampled stem/root
terrain, major/minor crown radii, orientation, center drift and absolute
elevation. A lower-column stem hypothesis is preferred; otherwise the
apex projection is an explicitly uncertain root hypothesis. Trunk radius
is an illustrative bounded allometric proxy, never measured DBH. Shape
groups narrow-tapered, raised-crown, broad-crown and unknown are simple
heuristics, not species identification. Partial/tile-edge/unsupported
profiles remain unresolved. The crown deformation interpolates supported
ellipses and their axes; the trunk tapers independently and bends toward
the lowest crown center. The continuous geometry between observed slices
is illustrative. Crown top extends to the p98 height or last supported
slice, whichever is higher. No foliage mesh is invented by this compiler.

Licensed external template library schema nwe.tree-template-library/0.1:
assets array with asset_id, shape_group, path (relative to catalog),
sha256, license and attribution. NPZ has vertices Nx3 (metric normalized
XY unit disk, Z 0..1), part N (0 trunk, 1 crown), triangles Mx3 integer,
uv Nx2, face_material M integer. Normalize trunk and crown separately.
Every face belongs to one part; no UV seam welding. Catalog picks only
matching shape groups and stable variant selection. Output preserves
triangle topology, UV coordinates and material slots; recompute normals
after deformation in the consumer. Original textures/material definitions
remain external and must be licensed and bound separately. No matching
asset is an explicit unexported crown, never substituted by a random
species. No production template library included.

```sh
python -m nwe_compiler.reconstruction_cli manifest.json candidate.json --grid-output grids
python -m nwe_compiler.reconstruction_asset_library candidate.json catalog.json fitted-trees
```

Object inputs: optional sources objects and object_clearance, each
projected EPSG:25832 GeoJSON with standard source hash/provenance;
no vertical datum required for 2D vectors. Objects need unique source ID,
point geometry, object_type (traffic_sign, light_pole, bench, bus_shelter,
bollard, waste_bin, utility_cabinet), explicit height_m, width_m, depth_m,
and azimuth_deg for oriented objects. Ground must be available.
Clearance features are Polygon/MultiPolygon with role coverage or
exclusion. Entire conservative bounding disk must lie in declared
coverage and not touch exclusion. Uncovered or conflicting objects
are not admitted, moved or silently repaired. Object templates can
be deformed with deform_object (XY [-.5,.5], Z [0,1], +Y forward).
No automatic NVDB conversion or detection of objects absent from source.

Building footprint properties.landmark=true routes that building to a
specific validated asset. All existing shell geometry is diagnostic;
non-landmark candidates with incomplete facade evidence are marked
needs-facade-evidence; even >=80% measured support and every evaluated
edge supported is geometry-candidate, not photorealistic admission.
No existing curated building model is removed or overwritten. The
legacy GLB exporter explicitly refuses hybrid candidates unless
--allow-diagnostic is supplied; its proxy geometry is labelled as such.
The viewer/Unreal runtime still needs a consumer of these plans and
actual assets. No actual Ramstad/Nannestad rendering or visual validation
performed in this phase.


Optional retain_facade_patches=true enables vertical mesh analysis and
retains whole source triangles whose projected face is fully covered
by the candidate wall domain. Original ENU coordinates, source triangle
IDs and optional RGB are preserved; no flattening or synthetic clipping.
Partial triangles are not exported, and overlapping source triangles
may remain. Limit 50,000 retained triangles per building; this is evidence
geometry, not a completed textured facade or a replacement for a curated
asset. Do not render over the proxy shell without resolving overlap.

Evidence: hybrid compiler, normalized template fitting, source clearance
and explicit diagnostic GLB gate passed reconstruction and baseline CI
on 10ccb52 (runs 49567100711 and 49567100748). Native facade patch tests and all 32 synthetic reconstruction tests passed
on 94101a7 (run 49567560194). Real-world assets and renderer admission
remain open.


## Phase 10: empty-tree diagnosis and source building detail (2026-12-15)

User's real RTX 2080 Super preview at 620bc07 reported zero exported tree
placements. Actual raw files and candidate reports were not available to
this agent. Prior strict profiling required >=40 classified vegetation
returns and >=4 supported vertical slices, which can reject valid
upper-canopy-only airborne data. It is a plausible cause, not a confirmed
diagnosis of that run.

The compiler and runtime plan now include tree_diagnostics: input LAS
class counts, vegetation return count, ground-supported vegetation cells,
component/crown counts, attributed returns, profile statuses and rejection
reasons, fit statuses/modes and rejection reasons. The runtime exporter
prints the same funnel even if no trees survive. If classes 3/4/5 are
absent, the compiler does not silently reinterpret unclassified points
or DOM heights as trees. Fine-grid segmentation uses an explicit nominal
density when supplied, otherwise a bounded tile-average all-return
density heuristic; this does not imply uniform coverage.

Hybrid mode defaults allow_sparse_tree_fits=true unless explicitly
disabled. A partial profile with >=8 upper-canopy returns, >=3 quadrants
and nondegenerate horizontal covariance can size a candidate from the
horizontal return extent. Vertical three-section envelope is explicitly
illustrative, fit_mode=sparse-envelope-proxy, shape_group=unknown.
Detailed profiles retain measured-slices mode. Both modes retain
separate root ground, estimated trunk radius, source descriptors and
reject edge crowns or inconsistent root elevations. The runtime schema
remains /1 and adds fit_mode and section_authority; older viewers may
ignore these metadata fields. This is not a species, trunk or full crown
measurement and does not solve an absence of classified vegetation.

Set retain_roof_detail=true to retain fine photogeometry surface samples
within building footprints. No bridge across missing quads, maximum 0.6 m
height range, conservative footprint erosion, max 100k
triangles per building. This is an open evidence surface, not a closed
roof. Native source normalization metadata is retained (a resampled
raster is not new measured detail). Connected positive/negative model
residuals >=0.25 m and >=0.5 m² are anomaly candidates, not confirmed
chimneys, HVAC or roof extensions. Works even if parametric fitting fails.

For LAS/LAZ photogeometry, measure_facades=true or retain_facade_patches=true
also enables raw point facade analysis for classes 0/1/6. Select points
near perimeter, between ground and fitted roof, dominant coherent
wall offset and vertical/horizontal occupancy at 0.3 m support scale.
Retain original XYZ under point_facade_support; occupancy is not measured
triangle area. This evidence does not establish wall material, windows
or doors. Requires a supported roof fit and ground along the wall.
The existing NPZ mesh facade extraction is unchanged.

Suggested manifest flags:
```json
{
  "hybrid_asset_fitting": true,
  "allow_sparse_tree_fits": true,
  "retain_roof_detail": true,
  "measure_facades": true,
  "retain_facade_patches": true
}
```

Compile and export in a fresh output directory:
```sh
python -m nwe_compiler.reconstruction_cli manifest.json candidate.json --grid-output grids
python -m nwe_compiler.reconstruction_runtime_plan candidate.json trees.json
python -m nwe_compiler.reconstruction_scene candidate.json observed-building-evidence.glb --evidence-only
```
Evidence GLB exports retained roof and original mesh facade patches only,
neutral materials, no shell/crown overlays. Point-only facade evidence
remains JSON, not triangle surfaces. No overwrite of existing assets.
If there is no mesh evidence the exporter fails explicitly.
No PR89/90 runtime changes, production promotion or real-data screenshots
in this phase. Actual local candidate tree_diagnostics and runtime
matching diagnostics are required to confirm root cause and visualize
improvements. Synthetic tests and baseline passed on 368d041
(run 49575290523 and 49575290776), 36 tests. Final 36 reconstruction tests including LAZ compiler and evidence-only GLB integration passed on 675a33f (run 49575594849). Baseline on that commit: success.


## Phase 11: closed preview alternatives instead of floating roofs

User's local Ramstad preview at 8b4fc7d showed two closed shells and four
yellow open observed roof patches. Those patches are diagnostic evidence,
not finished buildings. The actual six building records and raw data were
not available to this agent.

Set complete_building_previews=true in the manifest to attempt a separate
single-source completion for each footprint without a valid shell.
The photogeometry fine surface is the explicit source; all original
source conflicts, selected sources, and building statuses remain unchanged.
Ground is a robust plane fitted only to a narrow exterior perimeter band,
with distributed perimeter support, p95 residual <=0.35 m and slope <=0.6.
It is an inferred foundation, not a measurement under the building.
Roof coverage must be >=75%, at least 20 samples, and no boundary gap
>0.75 m. Original interior cell elevations are preserved; boundary
elevations are bounded local robust plane estimates. Local XY Delaunay
triangulation is clipped by whole-triangle footprint containment and
must cover the entire footprint, including exclusion of holes. Reject
long edges (>1.5 m), unsupported triangle centers, excessive elevation
jumps, unstable boundary planes, and non-manifold shells. This is not
a constrained triangulation algorithm; concave footprints can be rejected.
Walls and floor remain inferred. Stepped or occluded roofs can still fail;
no arbitrary flat roof or generic volume is substituted.

The candidate records preview_completion, including original status,
source, normalization, rejection reason or closed shell. A preview
alternative is not admission into the production scene.

```sh
python -m nwe_compiler.reconstruction_cli manifest.json candidate.json --grid-output grids
python -m nwe_compiler.reconstruction_scene candidate.json closed-building-preview.glb --completed-preview
```

The completed-preview export includes existing valid shells and explicit
completion alternatives, but no floating roof/facade evidence patches,
canopy envelopes or terrain. It retains the original building status and
completion_hypothesis in mesh metadata; neutral materials are illustrative.
Use the previous tree runtime plan separately, and keep the same viewer
and camera. The legacy exporter and approved asset path remain unchanged.
If no building passes the gates, the exporter fails rather than inventing
a complete town. Real Ramstad coverage and appearance remain unverified.


## Phase 12: unclassified canopy evidence (local render feedback)

Frank's local report for 7ba1970 confirmed zero LAS class 3/4/5
returns in both tile sets, so sparse tree fitting alone cannot help.
Set infer_unclassified_canopy=true to enable a separate hypothesis mask
for classes 0/1. Original class arrays and source files remain unchanged.
Require valid candidate ground, elevation >=2 m and <=60 m, exclusion
from valid buffered building footprints (0.75 m), at least eight
neighbouring elevated returns within a 2 m horizontal radius, spatial
spread in both horizontal axes and nonplanarity relative to a local
least-squares plane. Tests include synthetic irregular crown, sloping
plane, narrow linear structure and building exclusion. The metre cells
are evaluation units, not geometric output resolution. Limit 250k
occupied neighbourhoods; at most 256 samples per neighbourhood for
the local test. These are provisional heuristics: nonplanar structures
and trees with planar/sparse crowns may still be misclassified.
No claim of species, real-world precision/recall or survey accuracy.

The separate mask feeds crown segmentation and profile attribution
without altering the classified vegetation evidence raster. Profiles,
fits and runtime exports carry separate classified/inferred counts
and canopy_return_authority. The original LAS class counts remain
unchanged in tree_diagnostics, alongside canopy_inference counts
and attributed_inferred_returns. Existing renderer matching/clearance
requirements still apply; the old renderer need not be changed to
read the additive runtime schema metadata.

This only addresses the missing vegetation class dependency. Ramstad
building rejections remain: unstable boundary heights (1/2) and
nonplanar or steep perimeter ground (4/5/6); use local perimeter
foundation models and roof edge evidence in a subsequent phase,
not blanket threshold relaxation. No local source data or real GPU
validation performed by this agent.


## Phase 13: adaptive foundations, roof edges and material preparation

Manifest additions (explicit experimental opt-in):
```json
{
  "infer_unclassified_canopy": true,
  "complete_building_previews": true,
  "adaptive_building_foundations": true,
  "adaptive_roof_edges": true,
  "prepare_ground_materials": true
}
```
When the existing single perimeter plane fails, estimate each boundary
height independently using local linear or quadratic robust fits, at
most 48 returns and radius max(1m,3 cells), <=0.35m residual gate,
local gradient <=1.5, condition-number and interleaved point holdout
checks. Interpolate the inferred underside from boundary values;
no survey under the building. Unsupported perimeter still rejects.
When a roof edge fit fails, try local linear/quadratic candidates within
the existing gap radius and residual limit; no wholesale relaxation.
The original source conflict status remains. Synthetic curved terrain
test passed, including a missing perimeter rejection (43f3b15,
39 tests, CI 49588757848). Actual Ramstad data not yet rerun.

Ground presentation exports ground_pbr_mask_flags, ground_pbr_replace_weight,
and ground_material_role as separate grids. Flags are footprint, crown
candidate, elevated surface and possible adjacent shadow. Shadow
heuristic requires RGB and known same-class neighborhood; uncertain
appearance remains a hypothesis. Unknown or conflicting landcover roles
remain 0. Blend weight fades over 0.6m outside mask. No source imagery
is modified, no true albedo recovered. Without aligned RGB, geometry
mask still exists; Frank can use it against the locally aligned
photogeometry RGB texture. Renderer integration required. Poly Haven
acquisition is separate PR92; material roles are presentation-only.


## Phase 14: acquisition-aware multisource fusion (experimental)

The old default is unchanged unless temporal_fusion=true. Snapshot names,
file dates, download dates and dataset labels are not acquisition dates.
Supply an explicitly verified acquisition interval for each actual source
file or homogeneous tile, not a guessed year for an entire municipality.
Example ONLY (synthetic dates, not verified Ramstad metadata):

```json
{
  "temporal_fusion": true,
  "sources": {
    "lidar": {
      "acquisition": {
        "start": "2015-01-01",
        "end": "2015-12-31",
        "evidence": "Synthetic example: replace with actual acquisition metadata reference"
      }
    },
    "photogeometry": {
      "acquisition": {
        "start": "2023-01-01",
        "end": "2023-12-31",
        "evidence": "Synthetic example: replace with actual acquisition metadata reference"
      }
    }
  }
}
```

Merge these fields into the existing source records; do not replace the
required path/hash/CRS/datum/license fields. DOM needs its own acquisition
interval, reflecting its underlying observations, if it contributes rival
surface evidence. A composite interval must encompass every contributing
survey. The compiler validates interval syntax/order and preserves the
evidence reference but does not independently authenticate its claim.
Unknown, overlapping or less than 365 days separated periods cannot grant
photo priority. No automatic assumption of 2015/2023.

Ground selection, conflict masks, local ground inference and native TIN
remain unchanged. A conservative tile-wide cross-sensor consistency gate
uses classified LiDAR ground and photo surface outside buffered building
footprints (2m), no residual prefilter, median residual per spatial bin
(at least 1m, and at least native raster cell size), >=20 bins and >=4
spatial blocks. Absolute median <=0.15m, absolute p90 <=0.35m. This is not
georegistration, survey accuracy or a proof of local alignment; real
vegetation/terrain changes can cause legitimate rejection. No automatic
vertical offset correction.

Building epoch selection is restricted to existing complete footprints.
Every meaningful competing surface source must be demonstrably older.
Require >=75% of footprint covered by valid photo roof evidence and an
independently accepted photo roof fit with holdout RMSE <=0.35m. Keep
earlier source fits, disagreements, original status, acquisition and
source digests. The photo may be selected even if the old model fits
better; only supported photo cells within that footprint resolve original
surface conflicts. No date-only overwrite of terrain or outside-footprint
surface. A newer groundlike surface covering >=85% of a footprint, with
strong negative discrepancy against an older accepted roof, withholds
the historical shell; it does not establish demolition. No automatic
creation of missing footprints. Complex roofs can still need the separate
existing opt-in preview completion hypothesis.

Historical LiDAR canopy profiles stay in the candidate. If photo is
demonstrably newer, compare supported photo p95 height in each crown:
>=65% coverage, >=8 valid cells, difference <=max(1m,15% of historical
height). Failed consistency, insufficient coverage or height disagreement
withholds the new fitted-asset export; it does not delete existing viewer
vegetation, infer a felled tree, update its measured stem or discover
newly planted trees. Unknown/noncomparable dates preserve the legacy
behavior, explicitly marked not-comparable. Height agreement does not
prove tree identity or current morphology.

New diagnostic grids: surface_original_conflict and
surface_temporal_selection; surface_source/height describe the selected
experimental candidate, while source counts/spread remain unchanged.
Candidate temporal_fusion report includes intervals, ground consistency,
decision counts and resolved cells. GLB extras and tree runtime plan retain
epoch decisions and original conflict status. Withheld historical roofs
cannot be restored through completed-preview mode. Still EXPERIMENT_ONLY:
no runtime promotion or modification of original sources.

Evidence: initial 42 reconstruction regressions and baseline passed
at 320a110 (runs 49593668565 / 49593668700). Synthetic full compiler
selects the supported newer 10m roof instead of the older 6m roof,
preserves terrain byte values and raw conflict mask, rejects unknown/newer
rival and vertical bias, and withholds historical roof with newer
groundlike evidence. Additional export tests at f3c5bd7 verify conflict
provenance and historical asset exclusion. Real metadata, local spatial
registration, new tree detection, calibrated uncertainty and real-data
validation remain open.


## Phase 15: spatially adaptive temporal fusion and universal source support

Real-data A/B report at 060ca88 found broad ground-control contamination,
zero temporal selections, and an oversized crown that stopped an export.
These are generic compiler issues, not site-specific exceptions. No
coordinates, building IDs, campaign years or geographic names participate
in any new selection rule.

### Local consistency
With temporal_fusion=true, spatial_temporal_control defaults to true.
Set it false only to reproduce the phase 14 broad-control experiment.
The original broad ground_control report is still available, but object
decisions now use local ground_control attached to temporal_selection
or temporal_check. The new spatial_ground_control summary and separate
ground_control_mask / ground_control_residual NPY grids describe accepted
controls, not corrected terrain.

Candidate controls use common finite photo and classified LiDAR ground
cells outside a 2m mapped-building buffer. Historical elevated surface
evidence (>0.5m relative to classified ground, dilated 0.5m) is excluded.
World-aligned blocks (at least 5m) contain at least six spatial support
bins. Each sensor independently must fit a plane, with horizontal slope
<=0.35 and absolute residual p90 <=0.15m. No selection by photo-minus-LiDAR
height residual, no datum/bias correction. An object queries controls
within 35m of its centroid or crown apex: at least 20 bins, four blocks,
three quadrants, nearest control <=15m. Original median <=0.15m and abs
p90 <=0.35m gates apply to all nearby support, the nearest block, and
leave-one-quadrant-out evaluations. The residual map and fold statistics
provide uncertainty diagnostics, not calibrated confidence or independent
survey control. Flat unidentified structures and changed flat terrain may
still contaminate a control; changed/bad regions may conservatively
block nearby objects. No global acceptance fallback.

Use sufficient halo (at least the query radius plus a control block for
full neighborhoods) and a shared aligned source grid when comparing tiles.
A cropped tile that removes controls may legitimately give a different
decision. Synthetic test checks invariance only where relevant support
is retained. The same thresholds apply everywhere. These are experimental
metric-scale defaults, not calibrated national policy.

### Native support
A source raster that was aligned before ingest can now declare:
```json
"native_resolution": {
  "pixel_size_m": [0.5, 0.5],
  "evidence": "Actual original raster metadata reference"
}
```
Do not invent original resolution. The header pixel size and declared
original size are separate; use the coarser per-axis value for model
support. For point sources use the existing declared nominal densities
and 1.2/sqrt(density) support heuristic, not the fine grid as nominal
precision. Temporal roof and crown coverage uses equal-area footprint
support bins at that scale and reports raw fine-cell coverage separately.
Minimum 20 supported bins for roof selection, eight for crown comparison.
A supported bin is not an observed surface at every pixel. No new Z is
written into unsampled fine cells. Terrain and acquisition interval
authority rules unchanged.

### Universal object geometry
Shared tree fit/export contract rejects oversized or malformed individual
geometry (including a 71.55m aggregate crown) before runtime admission.
Keep measured descriptors and rejection reason in the candidate; older
candidate files with invalid geometry are individually quarantined in
trees.json. Duplicate/invalid IDs and historical-control contract errors
remain fail-closed. No silent clipping or claim of botanical bounds.

Adaptive roof-edge fallback also tests continuous two-plane hinge
hypotheses. Select orientation/offset on development samples and reserve
separate spatially ordered test samples when enough support exists.
Keep the existing gradient, distance, residual and manifold gates.
Emit bounded, georeferenced unsupported-boundary samples and distance
quantiles, even on rejection. This is not a complete constrained
triangulation or reconstruction of missing roof parts; unsupported
perimeter gaps are still rejected rather than invented.

Synthetic regressions: separated consistent/biased neighborhoods with
nonplanar canopy, uniform bias, one-sided support, tile crop with retained
controls, sparse photo coverage, oversized component isolation and
roof ridge/gap diagnostics. 46 tests passed at 3c0ac28 and c836847.
First crop test failed because it removed relevant control blocks;
the corrected test preserves the query neighborhood and explicitly
checks that removing support may change a decision. Independent roof
holdout review at 1afdf07 passed all 46 tests (49606806678). Final code baseline: success. Real-data A/B, independent
control truth, true native metadata, global footprint completeness,
multi-epoch terrain/vegetation change and renderer admission remain open.


## Phase 16: globally supported segmented roof preview

When complete_building_previews is enabled, the original surface-preserving
completion remains first choice. If it rejects, segmented_roof_previews
enables a separate continuous piecewise planar hypothesis (defaults to
adaptive_roof_edges). No source conflict or temporal decision is erased.
The hypothesis is not attempted for historical-roof-withheld records.

Fit equal-area support bins using source scale, not the number of fine
pixels. Require at least 75% support coverage and 40 bins. Use bounded
deterministic spatial sampling, training/validation/test folds, robust
regression, up to three continuous hinge breaklines and footprint-edge
orientation hypotheses. Each active roof region needs development and
held-out observations. Fit RMSE and absolute p90 <=0.35m; check all support
bins again after refit. Triangulate footprint regions with constrained
Delaunay, check projected area and manifold shell. No missing roof detail
is described as observed; original measured roof evidence remains separate.

Allow a bounded model-supported gap up to min(1.5m, 15% of the shorter
footprint bounding-box span), not a general relaxation of the strict
surface completion. Check every fine-grid interior cell and perimeter
sample against all support bins. Beyond 0.75m, reserve edge strip test
samples and refit coefficients on the development area excluding that
strip. This validates the extrapolation of the selected model, not the
unknown real roof edge. Discontinuous heights, poorly supported regions
and larger gaps still reject. Roof model has at most three hinges; complex
stepped roofs, facade observations, dormers, material truth and actual
roof-versus-wall outline offsets remain unresolved.

Use perimeter-supported ground plane or validated local boundary estimates
interpolated to the inferred underside; no observed floor claim. First
synthetic integration found missing floor elevations at interior ridge
intersections (3cf0a0d); fixed at 48b2491, reconstruction CI passed.
Review at 19ba851 checks full support and interior coverage, not just the
bounded fitting subset. Full compiler/GLB regression added at b2223b2.
No named location, special building ID, year or source-specific exception
in selection. Real-data validation required before any promotion.


## Phase 17: measurement-backed roof completion and supplemental campaigns

Set `multisource_roof_previews: true` alongside the existing
`complete_building_previews` setting. This enables diagnostic local
roof fusion, followed by the existing segmented roof preview only when
neither the canonical shell nor earlier completion succeeded. It does
not promote an inferred model or change the canonical ground/surface
grids, conflict status, temporal decision, or original LAS classes.

### Independent source inputs
The existing `lidar`, `dom`, `dtm`, `photogeometry` source contracts
remain required where applicable. In addition, up to six supplemental
source records can use the names `roof_lidar_<campaign>`,
`roof_dom_<campaign>`, and `roof_dtm_<campaign>` (lowercase alphanumeric
or underscore suffix of 1–32 characters). These are examples of arbitrary
caller-chosen identifiers, not provider names, geographic rules, or a
requirement to combine two campaigns. Each source needs its own path,
hash, CRS, datum, dataset, snapshot, license, attribution and verified
acquisition interval, and native-resolution metadata if previously
resampled. Declare its actual nominal point density under that exact
source key in `nominal_point_densities_m2` where available. No automatic
directory scan, dataset download, or merging of surveys. Supplemental
point sources retain separate classification counts and return counts.
No coverage is recorded explicitly; wrong CRS, checksum and other
ingestion errors still fail. Eight million supplemental point budget
per tile, plus the existing primary source budgets.

Supplemental LiDAR/DOM participate in roof donor selection. Supplemental
DTM is currently diagnostic only, not included in canonical terrain
selection. `roof_dom_<campaign>_minus_roof_dtm_<campaign>` and equivalent
LiDAR pairs are caller-declared spatial height differences; matching
suffixes are not proof of common acquisition lineage. The primary
`dom_minus_dtm`, `lidar_minus_dtm`, and `photogeometry_minus_dtm`
are calculated before canonical source selection, with separate negative
height flags. No claim that these are all same-epoch heights. DOM and
its parent LiDAR cannot be counted as independent surveys.

### Geometry admission
For each footprint, independently identify class 0/1 elevated LiDAR
returns compatible with local planes, without reclassifying the source.
Use native-scale bins, 8+ neighbouring bins, bounded neighbourhood
radius, 0.25m spatial holdout residual and individual raw XYZ residual,
and slopes <=2.5. The tested bin is excluded from its neighbour fit.
Planarity is a geometric hypothesis, not semantic proof of a roof.

Original photogeometry is the anchor. Only actually missing anchor
cells may receive donor measurements; observed groundlike or other
finite anchor cells are never replaced. Require at least 20 anchor bins,
verified identical or non-overlapping older donor acquisition intervals,
local planes independently fitted to each source, offset difference
<=0.35m, gradient difference <=0.20, cross-prediction residual p90
<=0.35m, and bounded distances from original anchor support (<=1.5m).
No recursive donor chaining. Select the finest eligible donor in a
deterministic order; incompatible admitted donors with spread >0.35m
leave the cell unresolved. No datum correction or claim of actual
unchanged surfaces between acquisitions. The selected roof is still a
preview hypothesis. The segmented algorithm applies its existing
coverage, topology, spatial holdout and gap gates at the coarsest
contributing support scale; an additional final per-source residual
audit prevents a good pooled fit from hiding a poor minority source.
This audit is descriptive, not an additional independent holdout.

### Auditable output
`roof_fusion_source`, `roof_fusion_height`, `roof_fusion_overlap`
are separate diagnostics; overlapping footprint cells are masked.
Consult `multisource_roof_fusion.source_codes` for the exact mapping
(1=photo, 2=classified primary LiDAR, 3=primary DOM, 4=inferred
unclassified primary LiDAR, supplemental codes are deterministic).
Per-object `roof_source_evidence`, `multisource_roof_evidence`,
`preview_completion.source_contributions` and `source_residual_audit`
separate available evidence, admitted measurements and actually used
preview geometry. GLB extras carry the completion method, contributions
and per-source audit. Do not treat diagnostic grids as final roof meshes.

### Evidence and limitations
Synthetic full compiler fixture: a photo-only reconstruction rejects a
gap, but compatible raw class-1 LiDAR and DOM fill enough support for a
closed, GLB-exportable multisource roof, while original source-conflict
status and canonical grids remain unchanged. Wider gaps still reject.
Unknown acquisition dates and incompatible historic heights do not
authorize filling. Additional campaign fixture verifies simultaneous
contributions from two LiDAR and two DOM source records, distinct
source codes, paired supplemental DTM and explicit zero coverage.
Initial 49-test pass at e08a858; multi-campaign pass at 4c16b9a
(49632621348) and baseline pass (49632621277). Real source files,
registration accuracy, genuinely changed buildings, semantic roof
classification, full multi-campaign terrain/vegetation fusion and
runtime verification remain open.


## Phase 18: multi-campaign ground candidates and photo-independent roofs

Enable `multisource_ground_fusion: true` together with
`multisource_roof_previews: true` to allow supplemental class-2 LiDAR
and DTM measurements into the experimental ground candidate, not only
the diagnostic height differences from phase 17. The existing primary
terrain candidate remains the comparison baseline. The combined source
list is ordered by classified raw ground versus raster estimates, then
documented support scale, primary role and deterministic identity. These
are experimental selection heuristics, not national terrain authority.
No height averaging, datum correction, epoch preference or conflict
erasure. If any pair differs by more than 0.35m, the cell stays unresolved
and cannot be filled through the existing optional local interpolation.
Compatible extra sources can extend coverage or supply a finer direct
measurement. All downstream experimental ground consumers use the
combined candidate only when this option is enabled.

The report `multisource_ground_fusion` lists each source's available,
selected, conflicting and newly covered cells, plus primary/combined
coverage and conflict counts. The grids `ground_primary_candidate`,
`ground_primary_conflict`, `ground_combined_conflict`,
`ground_combined_added`, `ground_combined_lost` preserve the actual
comparison. The normal ground source-code mapping now enumerates all
selected candidate sources. These changes do not authorize a promotion
or establish survey accuracy.

With `historical_roof_previews: true` (also requires
`multisource_roof_previews` and `complete_building_previews`), a building
without any finite photo measurement in its footprint may try a separate
LiDAR/DOM roof preview if earlier shell/preview methods failed. Every
observed historical surface needs declared acquisition metadata. Reject
rival cell discrepancies >0.8m, then independently fit each eligible
source using the existing segmented roof, holdout, coverage, gap,
foundation and topology gates. Compare its model against every finite
rival surface observation, including low surfaces, with maximum absolute
residual <=0.8m. Select the finest compatible successful source; do not
blend non-overlapping historical surfaces or assume current existence.
Unclassified LiDAR is admitted only through the existing local geometry
hypothesis, retaining its actual XYZ values and separate authority.
The historical fallback cannot override any finite photo observation or
a historical-roof-withheld decision. Existing canonical shell decisions
are not retroactively changed by this fallback. It is conservative:
sparse outliers, unresolved ground, old footprint changes and missing
epoch metadata may prevent a result.

A photo source may explicitly set `allow_empty_tile: true`. Genuine
no-coverage conditions (no overlap, no valid aligned raster/point/mesh
measurements) skip that photo source and record `tile_coverage: none`.
Malformed files, invalid CRS/datum, bad digests and other input errors
are not treated as coverage gaps. This option does not imply that missing
primary LiDAR or DTM can be ignored. All declared paths are checked for
unmaterialized Git LFS pointer files before hashing. The actual binary
object is required; a checksum of a pointer is not acceptable input.

Synthetic integration proves increased terrain coverage, retained
conflicts, immutable primary baseline, historical supplemental DOM
and raw class-1 LiDAR-only closed volumes, rejection of incompatible
rivals and newer groundlike photo observations, and rejection of
unmaterialized LFS inputs. At 7b1e90c, all 50 reconstruction tests
and baseline passed (49640735034 / 49640734427). Empty-photo coverage
regression added at 9101cc8, run 49641078125. No actual dataset ingestion
or rendered verification in this phase. Multiple campaign vegetation
fusion, actual density estimation and independent validation against
real data remain open.


## Phase 19: actual release source inventory and terrain probe

The real-input QA workflow downloads the two explicit release assets from
`kartverket-klipp-1km-2026-12-15` using read-only repository access,
checks archive size and GitHub SHA-256, and inventories the actual
members. No raw assets are committed. Inventory scans LAS classifications
and raster band-1 validity in bounded chunks. It records header creation
dates as creation dates only. Initial inventory passed (49643043334);
full classification/validity scan passed (49643140696).

The release contains 47,779,333 point records across seven LAZ files and
eight delivered 4000x4000 height rasters (0.25m cells, originally mosaicked
with nearest neighbour). This is not evidence of original 0.25m resolution.
All four LiDAR files have zero class-6 or class-3/4/5 observations; about
17.89M class-1 returns. The 5pt DTM/DOM pair has 6,441,783 valid cells
in sentrum and 3,009,180 in Ramstad out of 16M. The two photo campaigns
have very unequal coverage. The release does not include building
footprints, original survey metadata sufficient to establish exact
native raster resolution, facade photos or compiled geometry.

The real ground probe checks each binary layer against the included
manifest checksum, selects highest and lowest secondary-DTM coverage
100m windows per package and runs the actual ingestion / class-2
gridding / multi-campaign ground selection / relative-height functions
on 0.2m grids. Raster selection scales are equal conservative placeholders
(1m) because native resolution is not stated; no survey accuracy claim.
It does not invoke full building or vegetation reconstruction, and
creates no synthetic footprints. Its first run (49643759667) exposed
a real EPSG:5972 compound GeoTIFF issue: GDAL's WKT representation of the
horizontal component can lose the EPSG:25832 identity. Fix preserves
the recognized Rasterio EPSG authority for both horizontal and vertical
validation and accepts the compound CRS in exactly aligned loading.
Regression checks actual GeoTIFF serialization and rejects mismatched
horizontal CRS and vertical declaration. Actual probe passed at 7f4e01e (49644553408), with 51 reconstruction tests (49644553423) and baseline (49644553400). The two overlapping 100m samples exposed 13,197 and 3,642 new conflicts respectively, with 64,947 combined cells selected from secondary class-2 LiDAR. No new valid ground coverage; primary DTM was already near complete. Non-overlap samples were unchanged. The data prove ingestion and selection, not improved terrain accuracy. Independent real-data roof/vegetation and multi-photo fusion remain open.


## Phase 20: raw-supported terrain conflict preview

The preceding pairwise ground audit (2020387, real run 49647378578)
found that the two DTM surfaces differ more than the overlapping
class-2 LiDAR gridded values in both overlap samples. DTM-to-DTM absolute
P90: 0.196m / 0.110m; raw-to-raw same-cell absolute P90: 0.120m / 0.100m
(centre / Ramstad). Original-XY comparison to own DTM has absolute P90
0.034m / 0.036m for 416, 0.013m / 0.015m for 417. Parent/derived
agreement is not independent accuracy evidence. The cause of the
raster disagreements is not yet established.

Set `raw_supported_ground_preview: true` with
`multisource_ground_fusion: true`. Each participating raw LiDAR source
must declare an explicit, distinct `ground_campaign` string; duplicate
campaign identifiers and identical file digests fail closed. Callers
must verify this identity; the compiler cannot authenticate whether
two differently named surveys share original observations or control.
The raw source files are not altered. There is no new datum or epoch rule.

For disputed cells only, build separate local class-2 models on
globally anchored 1m patches from 0.5m spatial bins at original XY.
Search radius 2.5m, at least 16 bins, rank/conditioning checks,
robust development fit, reserved spatially ordered holdout P90 <=0.12m,
all-bin P90 <=0.12m, slope <=1.0. Each queried cell must be inside the
training convex hull and within 0.85m of a supported bin. Require
two or more supported campaigns agreeing within 0.15m and a unique
existing DTM value within 0.12m of every supported model. Reject
ambiguous choices, missing support, or conflicting campaign estimates.
The metric defaults are experimental, not nationally calibrated.
The held-out bins are within each survey, not independent field truth.
No fitted offsets, averaging, extrapolation, or recursive recovery.

The exported grids `ground_conflict_preview_height`,
`ground_conflict_preview_source`, `ground_conflict_preview_reason`
are separate diagnostics (NaN/0 outside a selected conflict). Reasons:
0 not disputed, 1 insufficient support, 2 campaign disagreement,
3 no supported DTM, 4 ambiguous DTM, 5 uniquely supported DTM.
Source codes are listed under
`multisource_ground_fusion.raw_supported_preview.source_codes`.
Original ground candidate, source/conflict grids, buildings and runtime
exports are not changed. The diagnostic is not automatically consumed
by the renderer. Use sufficient halo; patch support near incomplete
tile boundaries can be rejected.

The real release probe now runs the same method on the four existing
100m windows, with separate original class-2 points per release campaign.
At 4edf02b, real run 49649124968 passed but selected zero of 16,850
combined-conflict cells (13,197 centre overlap, 3,652 Ramstad overlap,
1 Ramstad non-overlap). The previous 16,839 figure counted newly
introduced conflicts, not all combined conflicts. The two overlap
samples failed local dual-campaign support. This is a negative
geometric result, not a successful terrain repair. Synthetic positive,
bias, ambiguity, missing-support, determinism and immutable-mask
regressions passed (53 tests, 49649125076). Later review adds explicit
campaign identity validation, end-to-end non-mutation assertions and
campaign-level rejection counts (ccfceb2). Do not relax the thresholds
merely to raise coverage. Next gate: use actual footprint geometry
and separate photo campaign identities in building reconstruction
against the unchanged primary terrain, recording per-object evidence.

Review follow-up: at ccfceb2 all 53 reconstruction regressions (49649466442)
and baseline (49649466670) passed; actual release QA (49649466404)
failed during JSON serialization of a NumPy int64 rejection count.
Conversion to native integer counters was fixed at dad00e5, with strict
JSON regression at 2343703. This was a reporting defect; the previously
verified 0/16,850 real conflict selection is unchanged by design.


## Phase 21: real building reconstruction gate

The new read-only workflow `real-source-building-reconstruction`
runs `reconstruction_release_building_probe` on the two actual
Kartverket release archives. Release digest/size and every declared
member hash are checked. The common bounded extraction code is shared
with the ground probe.

Reuse the existing OSM map API acquisition and projected polygon
normalizer for each archive extent. Persist the exact fetched raw JSON
and SHA-256 and the normalized footprint context used by each compile.
Unclosed ways, clipped source-boundary polygons and unsupported building
relations are excluded/reported; OSM outline and existence dates are
not independently verified wall measurements. OSM ODbL attribution
and Kartverket/Geovekst CC BY 4.0 remain distinct; no production
redistribution approval or runtime promotion is inferred.

Select one 200m core with up to 12m halo per available photo campaign
by the number of actual footprint centroids in occupied 10m photo cells
(tie-break: number of owned buildings, stable grid order). Do not
select based on reconstruction success. Only fully covered outlines
whose centroids lie in the core are evaluated/exported. Neighboring
footprints provide context. The 20cm grid is an analysis grid, not
native survey accuracy. Project-year intervals are coarse metadata
from release README; exact local flight dates remain unverified.
A 0.5m minimum support scale for 416 raster data is a conservative
assumption from prior local metadata, not a verified original header.

A uses primary 416 DTM/DOM/LiDAR and one photo campaign with existing
completion/segmented methods. B enables multisource roof previews and
supplemental 417 sources; no terrain fusion or temporal promotion is
enabled. Exported ground observed/candidate/source NPY hashes must
match byte-for-byte between A and B. Compare actual GLB mesh source
IDs, not mere model candidate counts; preserve every owned rejection,
source evidence and completion failure. The photo campaigns are
separate anchors, not yet a single combined multi-photo model.

Artifacts include raw OSM snapshot, exact per-variant manifest,
footprints, canonical candidate JSON, closed-building GLB if available,
and per-object A/B report. All tagged EXPERIMENT_ONLY. At b6ab3d9,
54 reconstruction tests passed (49650910682). Real building workflow
49650910716 downloaded and validated both source releases and entered
compilation; completed building counts are not yet verified. No
render or admission claim. The earlier real ground report serialization
fix is confirmed at 2343703 (49649826197, 49649826073, 49649826194).


## Phase 22: bounded roof search and reproducible real-building QA

The phase 21 workflow 49650910716 remained active at review; no
completed building count was available. Do not infer a geometric
rejection mechanism from the wall-clock delay.

`fit_roof` now retains only the current best model design matrix
instead of all evaluated candidate matrices. The score and candidate
enumeration, strict first-minimum tie break, training/validation/test
folds and residual gates are unchanged. This removes storage
proportional to the number of candidate models; no measured RSS or
speedup is claimed yet. The profiled CI workflow limits BLAS/OpenMP
threads to one per process (an experimental runner setting, not a
universal runtime recommendation). Its distinct concurrency group
preserves the previous active run.

The real-building probe writes atomic per-area `area-report.json`
checkpoints before compilation and after every finished variant.
It logs input footprint counts, variant starts/completions and measured
compile seconds, and adds per-source fit quality and shell rejection
details. The report explicitly distinguishes an in-progress area from
a complete area. The existing exact ground-grid hash comparison is
unchanged. `--osm-replay <prior-evidence-directory>` consumes the
prior raw OSM bytes and validates archive hash, request URL and OSM
digest before reusing them, without contacting the map API. This
supports repeatable local/CI reruns given a downloaded evidence
artifact; it is not automatic checkpoint-resume and does not preserve
partial outputs if the entire runner is forcibly terminated.

At 72533b9 the profiled real workflow is 49652610287 and reconstruction
CI is 49652610070. Regression covers strict JSON checkpoint replacement
and replay hash/request mismatches. Baseline and measured real output
must be read from the completed runs, not assumed from initiation.
No new geometry, tolerance change or admission claim.


## Phase 23: native-support roof TIN and material-ready export

Real phase 21 artifact 16932287208 (run 49650910716, b6ab3d9)
contains 12 closed building GLB meshes across 53 evaluated outlines:
5/40 centre (photo-5997), 7/13 Ramstad (photo-5679).
No A/B gains from supplemental donors. The small photo-5679 centre
coverage produced no eligible sample. Inspection of B candidate JSON:
all 35 centre rejects first fail fine-grid occupancy (median 14.47%);
23 segmented fallback failures are holdout residual, 5 insufficient
support, 5 insufficient observations, 2 insufficient edge holdout.
Ramstad: 5/6 rejected segmented hypotheses fail holdout, one support.
These are selected samples, not a full 1km census or surveyed truth.

Opt-in `native_roof_tin_previews: true` after the prior completion
and segmented fallbacks, using original photo occupied-cell estimates
and source-native support scale (not raw point XYZ). Evaluate weighted
footprint support bins (>=75%, 24 bins), hold out entire spatial bins,
test bounded Delaunay interpolation within the footprint and require
>=80% tested bins and points supported, >=5 validated bins, per-bin
P90 and RMSE <=0.35m. No synthetic fill or relaxation of existing
boundary, gap, step, slope, foundation or closed-shell checks. More
than 10% finite groundlike photo observations rejects this hypothesis.
Preserve original candidate and prior rejection. These experimental
thresholds do not prove true roof geometry. The native-scale gate
is not a measured area fraction; held-out occupied cells share
survey lineage. A/B/C uses same primary terrain, C adds native TIN,
checks exact ground hashes and records per-object results.

Material handoff: `reconstruction_scene ... --completed-preview
--material-ready` emits semantic material slots
`building.roof`, `building.facade`, `building.floor`, metric planar
TEXCOORD_0 with building-local anchor and separated floor/roof/wall
primitives. Geometry, original source/conflict metadata and diagnostic
status survive. The UV mapping is horizontal for roof/floor, vertical
for facades; steep roofs may need triplanar mapping or slope-corrected
UV. No facade windows, texture inference, PBR textures, physical
material identity or render admission claimed. Consumer binding:
SURFACE registry should resolve building.roof -> building_roofs and
building.facade -> building_walls role families (not a fixed texture
ID); use physical material repeat size, correct colour space and
normal convention, fallback explicitly illustrative. Do not assign
observed material type solely from a semantic surface role.
C-material-ready.glb is an additional preview artifact, not a
replacement of the standard geometry A/B/C export.

56 reconstruction tests passed at 3c92d85 (49653942939), including
sparse complex roof closure and negative gaps/noise/low evidence.
Material-ready regression and combined real A/B/C run at d2d792d
(49654160392 / 49654160480) require completion verification.
PR92 local inventory comment reports 229 PBR sets, 60 decals,
18 models, 12 HDRIs; not integrated, and review identifies a
JSON key-order dependent web test. No changes to PR92 or renderer.


## Phase 24: bounded roof fusion work and exact-input replay

Phase 23 final CI at b225cec passed 56 reconstruction tests
(49654417123), baseline (49654416931) and real A/B/C
(49654417097, artifact 16933148684). A/B/C closed geometry remains
5/40 centre and 7/13 Ramstad. Inspection of actual C candidates shows
centre native TIN rejection reasons: 14 roof-boundary-gap,
8 insufficient-native-holdout-support, 6 insufficient-native-roof-support,
4 incompatible-low-surface-evidence, 2 native-roof-holdout-failed,
1 insufficient-native-holdout. Ramstad: 3 unstable-boundary-height,
1 roof-boundary-gap, 1 insufficient-local-boundary-support,
1 insufficient-native-roof-support. No geographic accuracy or
photorealism claim.

Real baseline compile times (seconds), A/B/C:
centre 15.896/264.389/263.240; Ramstad 8.459/19.975/20.744.
The local donor fusion loop repeatedly fits anchor planes for the
same cell and radius, and previously computed donor fits even when
mandatory anchor-to-donor height/cross-prediction gates already failed.
At 79fb626, a per-building 4096-entry LRU reuses immutable anchor
neighborhood/fit results keyed by row, column and radius. Existing
height and donor-support cross-prediction gates run before donor
regression. No source choice, thresholds, coordinate transform or
canonical grid policy changes are intended. Counters in fit_work
record actual anchor fits, cache hits, donor fits and early rejects.
Regression with overlapping incompatible donor checks unchanged
admitted geometry/source codes and cache hits (9eca514).

The exact-input experiment at c75cc6d replays the prior raw OSM
snapshot via artifact 16933148684 and the original release members.
It compares complete per-building candidate records, metrics, exact
ground hashes and GLB JSON/binary geometry, excluding only fit_work
and candidate canonical digest. Timing output is a runner-level
comparison, not a physical-device benchmark. Real replay
49659869326 and reconstruction CI 49659869329 initiated.
No measured speedup or equivalence claimed until completion.
Follow-up 0787973 makes replay optional via workflow_dispatch
replay_run_id, preventing an expired seven-day artifact from becoming
a permanent dependency of ordinary PR CI. Its workflow change is
not part of the already running pinned benchmark.

SURFACE draft PR #93 reports inventory verification of 229 PBR sets,
174 without declared physical scale, and correction of #92's key-order
test on the stacked branch. No edits to SURFACE, asset binaries, or
renderer; no integration or promotion. Next: verify replay and hand
off C-material-ready GLB for the visual slice.


## Phase 25: exact replay result and experimental material handoff

Run [49659869326](https://github.com/B4kke/Norge-World-Engine/actions/runs/49659869326)
completed successfully at c75cc6d. The comparison confirmed six candidate
records and GLB geometry/metadata unchanged apart from fit_work and candidate
hash. Timings A/B/C (seconds): centre 15.896/264.389/263.240 ->
17.840/175.729/175.700; Ramstad 8.459/19.975/20.744 ->
9.223/17.648/18.241. Centre B was 33.5% faster in this single replay;
A was slower. No improvement in coverage: 5/40 centre and 7/13 Ramstad.

Artifact [16937382846](https://github.com/B4kke/Norge-World-Engine/actions/runs/49659869326/artifacts/16937382846)
contains the two material-ready GLBs and paired candidate/area reports.
Artifact SHA-256: 0abc2b5d978cbb3a4a6dc7696fba729191089dcfe7192c314719c65427a1eafc;
expires 2026-12-22. Consumer must independently verify the extracted GLB
size/SHA-256 in the C summary, the candidate digest in GLB extras, and the
EPSG:25832 / NN2000 origin; use X=east, Y=up, Z=-north. Material roles
building.roof, building.facade and building.floor are unassigned semantic
roles, not observed materials. Do not replace curated/accepted buildings.

The user requires a 3 x 3 km (9 km²) standard acceptance extent. This is
an area requirement, not a single raster or a change to the tile size.
The two 1 km release clips and selected 200 m cores are diagnostic samples,
not evidence of coverage of that extent. Before full acceptance require an
explicit shared 3 km extent, source coverage per layer, gap/overlap reports,
consistent CRS/datum, deterministic tile ownership and boundary checks.
Do not extrapolate missing source data or automatically promote the preview.

Real-source workflow path filters now cover all reconstruction modules,
including grid, scene, native TIN and upstream dependencies. This closes
Frank's grid-trigger review finding; actual post-change trigger/execution
must still be checked. No geometry algorithm or renderer changed.


## Phase 26 research (proposed)
See [evidence-led reconstruction research](forge-reconstruction-research.md) for Roofer, temporal arbitration, density coverage audit and an isolated benchmark plan. No production architecture change.


## Phase 26: native structural roof preview

Opt-in structural_roof_previews reuses a separately spatially held-out photo
fit when the existing shell and completion paths fail. A structural surface
can span normal source spacing but must have >=95% fine domain cells within a
bounded support distance, no gap beyond 1.5m (scale-dependent smaller cap),
perimeter support, <=10% observed nonroof cells, <=0.45m in-sample P90 residual,
valid primary ground, exact projected footprint and closed shell. These are
experimental gates, not calibrated survey uncertainty. Original source conflict
remains intact, and historical-withheld objects cannot re-enter. No invented
observations or changes to primary ground. D enables temporal arbitration; E
adds the structural path. Ordinary real-source CI includes D/E, exact old
A/B/C replay mode remains unchanged. Report per-object additions and losses,
separate evidence, and material-ready E geometry only as an experiment.


## Phase 27: native photogeometry structural fallback

Opt-in native_photo_roof_previews indexes original valid photo class 0/1/6 XYZ,
queries elevated points inside the exact footprint and uses existing fit_roof
at native support scale with its train/validation/holdout contract. Generic
photo points are not relabelled class 6. The raw candidate runs only after all
prior preview paths fail, never for a historical-withheld building. Support
uses original XY, observed residuals use original Z and equally weighted
spatial bins; the original raster low-surface and P90 residual checks remain
as separate vetoes. Same-survey observations are not independent validation.
Existing footprint, foundation and closed-shell checks remain; no primary
raster change. F compares to E, rejects loss of prior exported IDs, exports
material-ready F geometry only as experiment. Ordinary CI includes A–F;
legacy exact A/B/C replay remains available. Real-source workflow no longer
cancels active evidence on a subsequent push; 45-minute budget. No new
external dependency, threshold calibration or runtime admission.


## Phase 28: completed-shell facade support

Phase 26 real A–E run 49668869558 passed: centre 5->6/40, Ramstad
7/13 unchanged, new osm:way:617976785, no lost previews, primary ground
hash checks passed. Phase 27 synthetic run 49669305720 passed all 58
tests and baseline 49669305718 passed; real F still active at start.

Opt-in measure_completed_facades builds the existing photo point/mesh index
and measures only the final selected closed shell, including completion
fallbacks. Roof and reversed floor face correspondence is checked; a local
STRtree and barycentric interpolation sample actual shell heights on each
facade edge, with sub-micrometre rounding tolerance and refusal of ambiguous
heights. Existing wall support logic is reused; point support does not
serialize raw point arrays in the compact report. Edge coverage, observed
offset, source counts and unresolved height are evidence relative to an
inferred shell, not surveyed wall geometry or openings. F emits counts and
adds compact evidence to material-ready GLB extras; no mesh geometry change.
No new external dependency; no renderer or production admission. Synthetic
fixture tests fallback shell, sloped floor/roof, facade points, historical
withholding and no mutation; new CI pending.


## 2026-12-16 — FORGE phase 29: boundary and roof detail diagnostic

Phase 28 real F passed 14/53 (centre 6/40, Ramstad 8/13), 0 lost previews, unchanged primary ground hashes, 0/78 facade edges supported. User hypothesis: eaves outside footprint and chimney residuals. Code confirms strict footprint clipping in fit_roof, raw index query, completion and roof detail. Add opt-in original XYZ boundary diagnostic (1 m margin, original courtyard holes, exclude points in other known footprints, require complete halo, bounded count). Compare same fitting routine/thresholds on original and expanded domains for unresolved candidates; report outside model agreement and positive residuals as descriptive, not classified chimneys. No automatic enlargement, roof geometry or quality gate change. F reports counts. Frank P2: catch expected shell sampler validation per object; optional facade failure cannot abort otherwise valid shell. New fixtures and CI pending. Next: inspect measured comparisons, then design evidence-supported separate roof outline / detail geometry; no claim of coverage gain.


## 2026-12-16 — FORGE phase 30: construction preview

Phase 29 all 7 workflows passed; 61 tests. Real 49744851830: 9,237 exterior return counts (not unique/roof-labelled), 34 comparisons, one expanded-only inferred model in centre; F 14/53 unchanged, no lost IDs, 0/78 supported facade edges. Add G: boundary-assisted recovery only for expanded-only validated model, retain original interior/raw/raster/ground/topology gates; never enlarge original shell. Separate roof-edge strips follow actual final roof face plane, require full along-edge coverage in two radial bands and low residual, reject neighbour intersections and overlaps; corners, thickness, windows, chimneys not fabricated. Only photo-selected shells; original footprint reference unknown; open presentation surfaces, not collision. G-construction.glb separately hash-bound, no SURFACE-ready G or production promotion. G must retain F IDs and ground hashes. Experimental thresholds not calibrated; new fixtures and real CI pending. Next: inspect real G and residual clusters before proposing classified chimney geometry or full roof outline.

Phase 30 review: require exterior-band support close to the proposed strip edge in every tangential bin; rename width as supported strip hypothesis, not a surveyed lower bound. G now also compares exact vertex/triangle hashes of all previously exported F shells. No claim of engineering/load-bearing design. CI pending.


## 2026-12-16 — FORGE phase 31: hierarchical compact roof upstands

Phase 30 synthetic CI passed; real G queued at start. H uses a proposal-only relaxed seed on development spatial bins, compact positive residual components, bounded rectangle/height/area, surrounding main-roof support, strict original base refit and a separate mod-5 spatial holdout of both main roof and each top. Full raw and original raster residual gates evaluate the compound surface; distance support is from main roof points only. No removed source points, no threshold relaxation for final acceptance, no mutation of prior shells/ground. Existing photo-selected shell can receive separately validated detail hypotheses with explicit non-independent base caveat. Export top/side surfaces only if base is planar across actual shell triangles; unknown upstand, not classified chimney, no collision/structural admission. H compares exact G shell hashes and reports detail counts. Axis-aligned compact geometry and conservative limits experimental, likely sparse data rejections; no real gain claimed. New synthetic fixtures and CI pending.


## 2026-12-16 — FORGE phase 32: footprint-oriented roof upstands

Phase 31 synthetic 65/65 passed (49755881107), including single-surface rejection and compound recovery. Real G/H jobs still queued at start; no measured real improvement. I adds a fallback only when H upstand proposal/recovery fails: deterministic minimum rotated footprint rectangle axis (modulo 90 degrees), local metric bins for component shape, transform proposed corners back to original EPSG:25832, unchanged world-coordinate holdout and full compound gates. Oriented membership is shared by raw/raster and main-roof support checks; planar base attachment uses actual world-space corner slope and shell triangles. Prior H details and shells retained, exact prior shell hashes and ground required. No arbitrary angle search against holdout, no inferred classification. Fixture tests a 33-degree rotated component with sloping base at UTM-scale coordinates, holdout failure on contradictory heights. One orientation only, not necessarily pipe orientation; conservative axis-aligned H retained. Real acceptance pending. I adds compile cost; workflow budget 65 min, no new dependencies.


## 2026-12-16 — FORGE phase 33: piecewise roof attachment

Phase 32 synthetic 66/66 passed (49756857583); real G/H/I jobs still pending at start. J retries only prior detail-base-not-planar-or-supported failures, after all H/I successes. Intersect compact upstand polygon with actual roof triangles in local metre coordinates; reject positive-area overlap, missing coverage, ambiguous heights or less than 0.5m top clearance anywhere in clipped polygons. Split each perimeter segment at roof triangle boundaries and check linear midpoint continuity. Export upward top fan with matching perimeter vertices and outward side faces, original roof shell untouched, open bottom presentation only. Existing detection, raw/raster residual, holdout and main roof gates unchanged. J compares exact I shell hashes and primary ground; reports piecewise buildings and construction GLB. Fixtures cover ridge, valley, internal ridge clearance, outside roof, boundary connectivity and end-to-end existing-shell upstand validation. No claim of chimney identity, surveyed accuracy or real coverage gain. CI pending. Workflow budget 75 min; backlog of real runs remains the blocker; do not treat additional synthetic cases as measured coverage.

Phase 33 review follow-up: compare canonical hashes of previously accepted roof-edge and upstand meshes at each G/H/I/J step, not only the enclosing shell. Existing detail geometry must remain byte-equivalent in canonical vertex/triangle data. This guards additive fallbacks against silent loss. Real source jobs remain unverified; no runtime or accuracy claim.

### Phase 35 — independent secondary DOM roof experiment (K)

The extended release probe retains A–J and adds K. Earlier B–J already ingest available secondary LiDAR/DOM/DTM, with conditional local donor admission; K does not claim these sources were absent. K only attempts previously unresolved buildings with paired same-dataset/epoch secondary DOM/DTM, no historical withholding, and current native photo available. Before candidacy, the donor DOM provenance (`dataset`, `snapshot`, `sha256`) must all differ from the validating `photogeometry`, and the donor acquisition interval must end strictly before the photo interval starts; same-artifact or same-vintage donors are rejected (`secondary-donor-not-independent-of-photogeometry`, `donor-epoch-not-strictly-older`). This enforces declared source-artifact and epoch separation from coarse release metadata; it cannot authenticate actual flight separation. Choose one donor by conservative support scale/name before photo validation; fit donor alone with existing segmented roof gates. Require explicit compatible epochs, consistent local photo ground control, secondary DTM perimeter overlap and residual checks, distributed native current photo support and per-roof-region residual checks, original raster/low-return veto, and same-family unclassified LiDAR consistency when sufficient. No ground replacement, existing shell/detail changes, chimney classification or runtime admission. Thresholds are experimental, not surveyed precision. Report per-building outcomes and J/K geometry hashes; this is not a 3×3 km production proof.

### Regression investigation — bounded local control context

The previous real release probe selected a 200 m core with 12 m halo; local ground control requires a 35 m search and 5 m blocks. The experiment now allows expanded analysis context (40 m in ordinary PR real runs) without changing the original 12 m core-selection rule, owned building IDs or acceptance thresholds. Coverage remains clipped to release bounds; this does not guarantee valid control at archive edges. Report selection bounds, IDs and control halo for reproducibility. Detailed per-building failure logs distinguish missing paired observations, nonplanar blocks, insufficient spatial coverage and actual cross-source residual failure. The strict donor epoch rule is shared between eligibility/ranking and K acceptance. Donor ranking cannot be influenced by current-photo residuals. Prior real result 14/53 with 39 K alignment rejections is the comparison baseline, not proof that expanded context fixes those failures. Replay preserves reported halo (12 m for legacy reports) and includes construction GLBs; A–C/A–J historical variant compatibility still requires explicit support. A rendered building that was retained from an earlier scene is not evidence of reconstruction by the current compiler. Preserve source/retained provenance and compare geometry separately from presentation coverage.

### Phase 37 experimental L/M recovery

Use `--extended --recovery --control-halo 40` for A–M evidence. Default extended A–K retained; `--last-variant` reproduces supported historical variant sets. L retries K alignment rejections using bounded ground-only vertical translation fitted on alternating globally aligned control blocks, tested on separate blocks and quadrants. No canonical source or terrain correction. M fits continuous piecewise planar roofs on native XYZ, equal-area bins, existing spatial holdout and bounded search, with all original returns and raster checked for contradictions. Up to 250k points per footprint; no production resource claim. Earlier shell/detail geometry stays unchanged. Local vertical consistency is not survey authority; native/raster from same source are not independent campaigns.

### Phase 38 local native support TIN

`--recovery` now adds L/M/N; `--last-variant M` retains prior sequence. N only retries earlier model-validation failures with a native support-bin TIN, not globally continuous hinge planes. Rebuild training mesh including boundary estimates without holdout bins; check local errors, full observed raster, raw returns, bin residuals, terrain, slopes and watertight shell. No promotion, no independent survey claim, no extrapolation across unsupported gaps. Local TIN cannot describe overhangs or true vertical roof breaks.

### Phase 39 fast feedback

PR real-data validation uses two parallel area jobs, each running fresh cumulative M then N on identical acquired OSM and verified release bytes. Use `--first-variant M --last-variant N --control-halo 40` locally; optionally `--osm-replay PATH` to freeze OSM across commits. Earlier flags still accumulate but earlier variants are not compiled. Full `--recovery --control-halo 40` A–N remains manual, as does exact replay. Fast mode requires no loss or changes of prior shell/detail/ground hashes. It is not full historical regression proof. N preserves the perimeter in its interior holdout and validates boundary estimation locally; raw measured support at unchanged .75m distance replaces binned distance as the gap criterion. True boundary gaps still reject.

### Phase 40 local edge adaptation

N retries a failed local boundary estimate using a bounded continuous hinge or plane in a geometry-defined neighbourhood. Separate local training, validation and test bins, training-derived hinge positions, all-bin audit, nearest-height and slope checks. No gap-cap increase. Exact failed-edge world coordinates and raw gap locations are reported for further source inspection. This remains an inferred roof-edge hypothesis, not a surveyed eave or proven XY correction.

### Phase 41 exterior edge support and FKB reference

O is an additive retry of N edge failures. Uses native returns up to 1m outside exterior outline, excludes courtyard holes and nearby buildings, disjoint support bins, independently checks interior and exterior plane residuals, nearest heights and gradients. No expansion of shell or interior support. `--first-variant N --last-variant O --control-halo 40` is the fast comparison. WMS metadata and map smoke test are separate reference tooling, not geometry. Catalog: https://kartkatalog.geonorge.no/no/metadata/84178e68-f40d-4bb4-b9f6-9bfdee2bcc7a ; vector dataset: https://kartkatalog.geonorge.no/no/metadata/8b4304ea-4fb0-479c-a24d-fa225e2c6e97 ; terms: https://www.kartverket.no/api-og-data/vilkar-for-bruk . Do not extract vector or production geometry from Geovekst map images without clarified rights.

### Ramstad FKB reference inspection

`prototypes/fkb-wms-reference/ramstad_review.py --evidence PATH --output PATH` consumes the exact Ramstad evidence from 49934374741. It verifies archived source and ownership, builds a reference overview and per-unresolved-building views using identical EPSG:25832 bounds, and requests the actual building and delineation WMS layers. HTML embeds original live map images beside independently sourced OSM/diagnostic geometry; no WMS pixels saved or processed for reconstruction. JSON records response metadata, not feature coordinates from FKB. A verified PNG is not proof of map content. Full rights clarification required for vector extraction.

### Phase 43 native footprint sensitivity

Separate prototype uses verified prior Ramstad evidence and raw release points to compare fixed bounded translation/buffer hypotheses on spatially withheld photo elevated/low support and independent older classified LiDAR. No FKB pixels/coordinates enter the computation; existing FKB reference remains view-only. The result is a shape sensitivity hypothesis, not proof of wall/roof reference or registration. Canonical footprint unchanged.

### Semantic roof reconstruction direction (experiment)
FKB 5.1.1 vocabulary distinguishes roof boundary (Takkant), wall/foundation (Fasadeliv/Grunnmur), roof breaks (Mønelinje/Taksprang/Bygningslinje), auxiliary lines and attachments (Veranda/TrappBygg/Låvebru). Do not interpret an arbitrary map line as a chimney. Phase 44 enumerates live WMS layer hierarchy/styles and verifies reference responses. The source map stays separate from compiler geometry; no extraction rights assumed. Photo sensitivity 50060924234 has no classified roof-bin LiDAR corroboration in the tested windows; evaluate DOM and unclassified native evidence independently instead of treating missing class as contradiction.

### Phase 45 scoped exterior conflict
P only retries O global mixed-height failures. Retains all conflicting exterior return positions, vetoes a used two-sided edge fit if any such return lies within its radius, and preserves all O geometry and interior gates. Shape sensitivity separately reports the already selected photo hypothesis against unclassified LiDAR and DOM-DTM proxies, not semantic building labels. No FKB geometry enters either path.

### Phase 46 component graph prototype
The native-only experimental graph uses local training planar hypotheses with connected support, spatial holdout assigned by XY (not height), per-region and raw residual checks, and train-only adjacency. Contact types are hypotheses, not surveyed roof breaklines or chimney labels. The own-source support map and JSON do not represent closed roof surfaces. Older source proxies oppose all three photo-favoured unresolved outline hypotheses, so canonical OSM geometry stays unchanged. No WMS-derived coordinates are used.

### Phase 47 diagnostic reset
Observed native photo geometry is a separate deliverable from a closed building shell. Build open surface directly from original return representatives with short supported triangles, preserve raw points and mixed-height barriers. OSM identifies reporting areas only after meshing, historical 2015 clouds remain separate. FKB remains unchanged reference pending permission and per-object date/geometry evidence. PLY coordinate origin is recorded in report.json (EPSG:25832/NN2000). This is not a new runtime format or production decision.

### Phase 48 observed surface patches
Reuse pinned phase 47 PLY, preserve native triangles, select elevated whole faces within a bounded attribution domain with neighbour and hole exclusions. Report exact footprint intersection area, edge-connected components and open boundaries. Individual PLY and own-source SVG permit direct visual comparison with unmodified live FKB. These are open elevated surfaces, not classified roof or surveyed wall geometry, and no WMS geometry is imported.

### Phase 49 observed-top diagnostic closure
The largest edge-connected surface patch is kept unchanged, projected onto sampled DTM for the bottom and connected by inferred vertical boundary walls. Require >=85% dominant footprint intersection in this experimental branch, verify projected non-overlap, manifold edge and vertex links, orientation, positive volume and independent height integral. Interior holes remain artificial voids and block further building review. This does not establish true facade positions, roof semantics, collision or canonical geometry. No FKB geometry used.

### Phase 50 local roof-core experiment
A fixed 0.8m inward map-domain erosion separates interior validation from ambiguous boundary observations; it is not a wall offset or roof boundary. Robust plane/continuous asymmetric gable hypotheses are selected on spatial training/validation only, and frozen against heldout raw core and per-side residuals. All remaining raw discrepancies are reported. Original patch triangles are selected only if all their vertices agree within .35m with the frozen model; no inferred fill or wall. Local Ramstad replay validated one of five missing cores, not five roofs. This prototype is not admitted to the compiler or collision.

The bounded regional follow-up permits independent local planar validation instead of whole-core rejection. It uses train/validation split selection and test-only final residuals, per-region spatial block audits, and preserves only faces wholly supported by one validated region; faces crossing partitions are not inferred. Partial support is not building completeness, and the original patches are retained.

### Phase 51 additive local support
Fixed local XY blocks fit only training core observations and use validation, acceptance and edge-band measurements for selection. A triangle may span blocks only when all involved planes agree within .2m and all vertices pass existing .35m residual and .65m support limits. The union with phase50 faces uses exact measured vertex/triangle lineage. Partial observed support increases without claiming independent roof semantics, closed volumes or new canonical geometry.

### Phase 52 measured-face continuation
Fixed overlapping .8m-spaced, 1.2m-radius local windows fit training returns; validation, acceptance and all-window residual checks and separate edge-band audit. Candidate original faces require bounded training proximity, agreement with the local plane, shared-edge connectivity to fixed phase51 faces and compatible aggregate anchor normal. No iterative propagation, inferred triangles or outline changes. Local replay increases partial observed support but visual evidence still contains facade transitions. No geometry or collision admission; same-source validation is not independent surveying.

### Ramstad diagnostic replay from b9abef7

Extraction and closure share the 20 cm grid from the phase 47 bounds in EPSG:25832, NN2000. The closure CLI now requires `--photo-first` pointing to the same artifact as extraction. The new patch report records the grid and finite cell count. For older patches the verified photo input supplies the bounds. Moving the patch extent no longer shifts terrain sampling.

Where a vertical extrusion would share a single edge between two walls on each side of a pinch, keep the largest projected edge-connected fan at that vertex. Recheck connectivity and repeat within eight passes. Record excluded zero-based source face indices and projected area. Reapply the 85% floor, manifold and volume checks to the subset. Preserve the complete input PLY. Trimmed shells remain diagnostic even when a gap now opens to the exterior.

Local replay used runs 49934374741, 50073897748 and 50087196569 and the matching Kartverket release. Compared with 50167808491, closure went from 5/13 to 11/13. One recovery came from terrain alignment and five from pinch handling. Four of the five previously unexported buildings now close with 17 triangles excluded across those four. None qualify for building review. Both 1006506069 and 488144987 fail dominant area coverage. For the latter, 570 of 613 original returns in the uncovered 30.30 m² lie at or below 1.8 m above the DTM. The observation alone cannot distinguish map extent, acquisition date or building use.

Phases 51 and 52 now report every attempted block/window with status. The acceptance and edge acceptance residuals affect selection. They measure same-source agreement only. All five phase 52 output PLY hashes match run 50167808552.

### Native Ramstad cross-check, 2026-12-18

Run from prototypes/fkb-wms-reference with the compiler installed. The local evidence directory is the unpacked focused-building-evidence-ramstad artifact from 49934374741.

```sh
python ramstad_native.py --root "$KARTVERKET_LOCAL" --archives "$ORDER_ZIP_DIRECTORY" \
  --evidence "$EVIDENCE" --address "$RAMSTAD/geodata/vector/building_footprints.json" \
  --output "$OUTPUT"
```

The 161 m PR sample and 215 m address sample are distinct. The latter includes seven complete local OSM outlines around [Åsvegen 159](https://ws.geonorge.no/adresser/v1/sok?kommunenummer=3238&adressenavn=%C3%85svegen&nummer=159&utkoordsys=25832). North up, EPSG:25832, NN2000 per project metadata, metres. The diagnostic PLY uses east, north, up from the JSON origin. HTML requests live FKB Bygning WMS at matching bounds. Map content is neither stored nor traced. The northwestern small OSM outline beside the large northern building at the address needs reconciliation against FKB before counting reference buildings.

The five order directories were checked against 4,068 ZIP data members. Selection uses indexed bounds, size and CRC checks before decoding, SHA-256 per selected member. A second overlapping tile of one layer requires a seam policy. Zero padding is masked only for these positive-elevation NDH windows. Local project 5997 in order 1876031 adds 101,761 and 180,625 usable points respectively, missing from the earlier release clip. All eight layers have samples inside every PR footprint. At the address, 417 has empty rasters and no overlapping laser tile. Orders outside the bounds supply no measurements.

5679 drives local triangulation and roof fitting, 416 DTM supplies terrain. Primary triangles are retained in a separate agreement mesh when their centroid height agrees within 35 cm with 5997 and at least one paired DOM and LiDAR project (416 or 417). Both historical observations must exceed their own terrain by 1.8 m. Point matching uses nearest XY within 45 cm. This is a conservative diagnostic influenced by time, density and slope. It cannot prove correctness. The closed volume audit is separate from this mask. Ground and walls remain inferred.

Local replay of 13 + 7 footprints produced 11 + 7 diagnostic closures, 4 + 0 full-footprint model fits and 8 + 5 separate interior fits (fixed 0.8 m inset). Three full fits have some externally supported continuation inside the 0.8 m search margin. There is no measured wall line. Zero compact upstands passed. Low platform screening found one candidate per site (at least 16 connected 25 cm cells, 35–180 cm above terrain, height range at most 25 cm, both photo sources within 35 cm). The screening does not establish terraces or absence of chimneys. For 488144987 the locally recomputed gap has 201/231 and 204/223 elevated historical returns versus 41/612 and 32/120 photo returns. Avoid historical filling until the discrepancy is resolved. No runtime admission or centre expansion.

### Isolated envelope trial R7, 2026-12-18

Run with the same verified inputs as the native cross-check, using a new output directory. Blender 4.5.17 was used locally. These files are diagnostic only.

```sh
python ramstad_trial.py --root "$KARTVERKET_LOCAL" --archives "$ORDER_ZIP_DIRECTORY" \
  --evidence "$EVIDENCE" --address "$RAMSTAD/geodata/vector/building_footprints.json" \
  --output "$TRIAL"
blender -b -t 4 --factory-startup -P render_ramstad_envelopes.py -- "$TRIAL"
python ramstad_trial_report.py "$TRIAL"
```

The mapped boundary is a wall proxy. Roof continuation outside it stays in the separate native report. Fit 5679 on six of seven spatial folds using 40 cm cells in absolute EPSG:25832. Test 0.5 m and 0.8 m interior models on training data. LiDAR 416 proposes ridge fits along bounding rectangle axes, refitted to 5679 and checked on both slopes. Thus 416 is used in selection. Other source agreement remains diagnostic. Local moving planes may extrapolate up to 1 m from supported anchors, analytic models up to 1.25 m from a matching return. These are inferred surfaces with no authority over canonical geometry. Report the complete source agreement including low returns. Reject missing coverage at the existing 85% floor. Score only the retained top after closure. The spatial fold is withheld from fitting but has informed development. It is not a blind test of generalization.

R7, 13 + 7 buildings. Twelve + seven serialized shells passed roundtrip edge, winding and volume checks and a separate Trimesh check. OSM 488144987 remained below the coverage floor. 1006506065 and 1006506266 retain interior voids. As a diagnostic criterion, require no interior void, at least 90% of the evaluation points within 35 cm including misses in the denominator, and RMSE at most 35 cm on predicted points. Nine + two meet this on points above 1.8 m AGL. Five + zero meet it on all points. This is a measurement of agreement with 5679, not a count of correct buildings. Short ridge artifacts, irregular surfaces and missing roof details remain visible. Neither material nor collision nor runtime admission is authorized by these metrics.

### R7 edge audit and FKB WMS review, 2026-12-18

Run `ramstad_edge_audit.py` with the same source arguments as `ramstad_trial.py`, passing `--trial` for the completed R7 folder and `--output` for a separate review directory. Open its index.html. Left shows the live WMS layer at the right panel's exact north-up EPSG:25832 bounds. A click opens one GetFeatureInfo response directly from the provider. No map image or identify values are persisted. The right panel shades the retained PLY top and marks 5679 evaluation residuals above 35 cm. STRtree lookup and plane interpolation use only serialized faces. Holes stay missing. The trial's 0.8 m inset defines edge versus core. Elevation uses 416 DTM and a 1.8 m threshold. All points remain in the denominator.

The 19 exported candidates contain 8,835 evaluation points. Of 2,045 edge points, 81.7% are within 35 cm versus 93.7% of 6,790 core points. For hits only, pooled RMSE is 1.45 m and 0.22 m respectively. Edge residuals account for 92.9% of the sum of squared errors, low edge returns alone 63.8%. Missing hits total 22. The failed candidate 488144987 has no R7 surface and stays outside those statistics. These are point-weighted same-project results. They do not measure building accuracy.

1006506266 alone contributes 47.9% of the squared errors. Its single straight ridge baseline fits one independent pitch per side along the oriented bounding box using robust interior training points only. On the same 3,352 photo evaluation points it covers 58.7% within 35 cm versus 91.3% for R7. This rejects a global two-plane replacement. The next experiment should partition connected planar sections, explicitly label uncertain facade, low and roof observations, solve discontinuous height steps separately from continuous ridges and evaluate edge displacement as well as height. Keep lower points, holes and disagreement visible. Report each building and each epoch separately.

[FKB WMS metadata](https://kartkatalog.geonorge.no/no/metadata/84178e68-f40d-4bb4-b9f6-9bfdee2bcc7a) and [Kartverket service terms](https://www.kartverket.no/api-og-data/vilkar-for-bruk) distinguish map display from additional use of Geovekst content. The 55 named layers include groups. The legend for bygningsavgrensning lists Takkant, Mønelinje, Taksprang, Veranda, Takoverbyggkant, Bygningslinje, Grunnmur, Låvebru and Trappbygg. Use the live map to review hypotheses. For machine constraints use a rights-cleared vector delivery with object types, date, Z semantics and accuracy. Never label the combined tower/tank/silo/pipe point symbol a domestic chimney by default.

Review order after buildings: veg and vegavgrensning for kerbs, parking and pedestrian separation, bygnanlegglinje and bygnanleggomrade for fences, steps and retaining structures, ledning_punkt and ledning_linje for poles and wires, naturinfo for hedges and avenues, vannkontur for streams and ditches, arealbruk for land-use context. Legends do not guarantee local registration. The centre 500 m map check showed road and structure features but the combined utility and nature view was blank at the tested scale. No centre geometry was generated.

### Area comparison and independent edge profiles, 2026-12-18

The R7 edge audit command above also produces two local north-up area views. Choose a source in the review and combine themes in the fieldset. All 19 named sublayers must advertise EPSG:25832 and query support in the live capabilities inventory. The client displays server-composed maps directly and opens point queries on demand. It does not trace pixels or store WMS responses as assets. The local 25 cm cells show DTM hillshade or height above terrain (417 for 417, 416 otherwise). Laser and photo cells retain the highest valid point with no gap filling. Grey marks missing values. Source digests, counts, bounds and the capabilities digest are in audit.json.

For each exterior edge at least 2 m long, sample at 1 m intervals starting 1 m from a corner, keeping at least 1 m to the next corner. Test a 1.2 m wide strip extending 2 m each way. Exclude the reserved 5679 evaluation cells. Require a persistent drop of at least 1.8 m between outer bands, a unique split within 1 m of the mapped line, a local drop of at least 1 m and no more than 45 cm between bracketing observations. Accept a diagnostic point only where at least one laser and one photo profile agree and the total spread is at most 35 cm. Offsets are signed outward relative to OSM. Overlapping strips are correlated. Vegetation and different acquisition dates remain confounders.

70 of 735 sections on 15 of 20 buildings had dual support. Six were more than 35 cm outside the OSM line and four more than 35 cm inside. The median offset of supported sections was +0.038 m. Neither the mapped line nor the drop establishes a wall location. No uniform roof extension, change to R7, or promotion follows from this check.

### PR 91 local review, 18 December 2026

Two separate outputs share the Nannestad 1 km release and the verified OSM replay. Bounds are 611155, 6677120, 612155, 6678120 in EPSG:25832 with NN2000 heights. This is the release extent, centred 155 m east and 120 m north of the earlier viewer centre. Both outputs retain 228 complete ways. Twenty clipped ways and one relation are outside this comparison.

#### Display candidate

Run from prototypes/fkb-wms-reference with the compiler installed, Shapely 2.1.2, Pillow 13.0.0, trimesh 5.2.5 and Node 22.12 or later. Supply trusted local viewer modules from the two checkouts. REPLAY points at the folder with area-report.json and osm-source.json. Output folders must be new.

```sh
python district_scene.py --archive "$ARCHIVE" --replay "$REPLAY" \
  --policy "$WEB90/apps/world-viewer/src/buildingRealismEnrichment.mjs" \
  --palette "$SURFACE93/apps/world-viewer/src/buildingPresentationPalette.mjs" \
  --texture "$POLYHAVEN92/grey_roof_01/grey_roof_01_diff_1k.jpg" --output "$SCENE"
```

The display path uses OSM geometry and the full-coverage 416 DOM and DTM. It does not wait for multi-date agreement. Height uses the viewer's p90 policy with explicit fallback. Roof relief and the fall from the centre to the sides select a flat or pitched profile. Large stepped roofs require more ridge support. The cap projects 18 or 42 cm. Doors, windows, chimney, decking, cladding colour and roof material are presentation estimates. No sampled facade colours were available. WMS is a live visual reference. No FKB pixels were vectorised.

The diagnostic bundle uses metres east, up, south relative to [611655, 6677620, 172]. Evidence records per-building inputs and estimates, hashes and attribution. The shared texture comes from [Poly Haven grey_roof_01](https://polyhaven.com/a/grey_roof_01) under CC0, SHA-256 d988fc8e8dcf3d817d15d84e1cb1d9131095184c74c5f7b18b6491103489c2bd. Its luminance is remapped for tinting and a neutral texel region serves other faces. One shared material, 228 meshes and 154946 triangles. Blender reimport and NWE Spatial Debugger MCP checks covered all 228 IDs. Five heights were estimated. Sixty roofs are flat. Repeated runs yielded identical GLB and evidence digests. The scene is for display only. No collision, watertightness, independent photo approval or production integration is implied.

#### Measurement experiment

```sh
python district_trial.py --archive "$ARCHIVE" --replay "$REPLAY" --output "$MEASURED" --workers 4
```

Repeat in fresh directories with --adaptive or --primary lidar-416. The optional --recover-from "$MEASURED" uses training-only photo support for laser proposals. Source projects 416 and 417 are tracked individually. Photo 5679 has no returns inside these outlines, so the primary is 5997. Recheck exported triangles against the spatially reserved fold. Require no internal hole, 90% within 35 cm including misses in the denominator, and RMSE at most 35 cm on hits.

| Primary | Closed | All controls | Above 1.8 m |
| --- | ---: | ---: | ---: |
| 5997 fixed | 189 | 44/228 | 81/228 |
| 5997 adaptive | 189 | 43/228 | 83/228 |
| 416 LiDAR | 174 | 3/228 | 107/228 |

Each row uses its own sensor for evaluation. The results describe self-consistency. They do not measure the display candidate's fidelity. For Ramstad, pass --reconcile to ramstad_trial.py in a separate folder and compare with python ramstad_trial_report.py "$R8" --baseline "$R7". The partial domain remains ineligible. The separate simplified barn script retains the original outline of way 1006506266.

### Display candidate v5 and Spatial Debugger

The 1 km candidate now has 223 DOM heights, five photo-5997 heights and four
explicit estimates. For apartment blocks with fewer accepted DOM samples than
square metres of outline, use a broad upper photo surface only when it spans
both axes, has sufficient samples and limited height spread. Keep the flat
profile in that case. The original DOM observations remain available in evidence.
Source disagreement is a review filter and cannot veto a display model.

Run district_scene.py as above. The optional district_profiles.py takes
`--scene SCENE --cache CACHE --output NEW_DIRECTORY`. CACHE is the per-way
NumPy cache of district_trial.prepare, with sources.json and numeric way IDs as
.npz filenames. Each file holds the original named cropped arrays. The archive
and OSM inventory hashes must match. The adapter keeps GLB and terrain bytes
unchanged and adds a 17-bin transverse profile to the diagnostic manifest.
Median elevations use a common NN2000 base. The measurement strip is centred
on the footprint's rotated bounding rectangle. Empty bins are missing data.
A complex footprint may have no roof in parts of this strip.

The v5 GLB SHA-256 is b7c85e2bfb584eeb21c276c6758a21e65e8567bfcab5312b07bebc809b42310c.
It has 157714 triangles across 228 display meshes. Four apartment meshes changed
from v4. The comparison used the same camera for both versions. The 39 source
deviations of at least two metres include buildings absent in older surveys.

### Display candidate v6 · local PBR sources

Use the same archive and replay as v5. Point REGISTRY at the local processed
registry.json from #92 with the admitted bitumen maps from #93. Use trusted
viewer checkouts of #90 and #93, with Three installed in the latter. The
following commands run in prototypes/fkb-wms-reference. Output directories must
be new. A matching cache can be reused across material revisions.

```sh
python district_scene.py --archive "$ARCHIVE" --replay "$REPLAY" \
  --policy "$WEB90/apps/world-viewer/src/buildingRealismEnrichment.mjs" \
  --palette "$SURFACE93/apps/world-viewer/src/buildingPresentationPalette.mjs" \
  --maps "$SURFACE93/apps/world-viewer/src/proceduralBuildingMaps.mjs" \
  --registry "$REGISTRY" --output "$SCENE"
python district_trial.py --archive "$ARCHIVE" --replay "$REPLAY" --cache-only --output "$CACHE"
python district_profiles.py --scene "$SCENE" --cache "$CACHE" --output "$BUNDLE"
```

The v6 adapter reads the verified local registry. It uses CC0 Poly Haven
grey_roof_01 and bitumen, CC0 ambientCG Bricks104, WoodSiding005, WoodSiding009
and RoofingTiles009, plus procedural plaster and standing seam from #93.
Evidence records provider pages, map checksums, pixel dimensions and repeat
sizes. RoofingTiles009 uses the declared 3.2 m extent. Other repeats are
presentation estimates. Only the base colour is treated as sRGB. The paint
palette tints a neutralised luminance texture. Tangent normals use the OpenGL
convention and roughness is packed in the linear green channel. Bitumen is
downsampled to 1K. The GLB embeds all PBR maps.

Primitive extras.nweLayer identifies roof (0), walls (1) and detail (2).
The viewer can switch layers without reloading the tile. Each building retains
its original node ID. The material version replaces thin board seam geometry.
The triangle count fell from 157714 to 92726. With 11 materials and 24 textures,
the GLB grew from 19.3 to 25.9 MB and requires more draw calls. This is an
inspection candidate. Measure batching and graphics cost before runtime use.

The Nannestad GLB digest was e6b1805b6de03f34fd664842e7c93a5f15c9cfa40c47de7a53808231669341d3.
Repeating the export and profile generation from source reproduced the GLB,
evidence and manifest bytes. The materials are illustrative. No facade or roof
colour is claimed to match a particular real building.
