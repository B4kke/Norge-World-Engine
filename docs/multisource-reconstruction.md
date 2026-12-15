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
declared projected coordinates. DTM/DOM and photogeometry are single-band
absolute-elevation GeoTIFFs on the exact same north-up grid. LiDAR is normalized
NPZ containing xyz (Nx3) and classification (N); remove withheld points and
record the real raw-to-normalized transform before using it. LAZ decoding,
photogrammetric mesh/point-cloud conversion and CRS/datum transformations are
not implemented here. Do not assume that a file name proves its datum.
Raw bulk data and candidate output belong outside Git.

## Implemented

- Vectorized per-cell robust quantiles and sample counts, separate LAS
  ground/building/vegetation/generic surface layers.
- Explicit candidate selection by declared priority with NaN for missing or
  conflicting cells; DOM-DTM heights only where both are valid. These are
  diagnostic rules, not authoritative seam decisions.
- Independent robust flat, single-plane and asymmetric gable roof fitting per
  source, spatial holdout, coverage, inlier fraction and RMSE. Contradictory
  overlapping roof observations and divergent accepted models reject the
  building candidate. Complex roofs remain unresolved, not falsely flattened.
- Ridge splitting and constrained triangulation including footprint holes;
  closed shell only when every base vertex has valid terrain height and
  oriented manifold-edge checks pass. Walls/floor are illustrative, not
  surveyed. Non-manifold output is rejected.
- Classified LiDAR canopy components with p95 height and mapped extent.
  A component may contain multiple trees; species and stem count are unknown.
- Canonical JSON candidate, input hashes and explicit experimental status.
  Ground/surface grids are currently internal; only summary metrics and
  building/canopy geometry are exported. No runtime promotion.

## Acceptance gate

Synthetic tests cover exact aligned raster inputs, bad hashes, missing and
conflicting cells, gable/flat/noisy/sparse roofs, mesh area and closure,
canopy extent and byte-identical repeated candidate compilation. Thresholds
are provisional. A real Ramstad tile is required to quantify absolute
accuracy, coverage, conflicting cells, roof rejection, and mesh quality.
Real LAZ/photogeometry/DTM/DOM ingestion, full tile output, individual tree
segmentation, textures, multi-plane hip/complex roofs, seams, LOD and
web/Unreal consumption remain follow-up work. Do not claim photorealism
or production validity before the real-data and renderer gates.
