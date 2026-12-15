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
