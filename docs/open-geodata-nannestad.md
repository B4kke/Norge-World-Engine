# Open geodata / NVDB – first integration (PR #89 successor)

This is an optional, offline-compiled presentation supplement to the existing
SHA-pinned Nannestad Explore world. It does not replace the accepted DTM,
collision surfaces, OSM footprints or authored landmark models. No paid FKB
and no Google imagery are acquired.

## Compile

Install the existing Python compiler and GIS dependencies (numpy, rasterio,
pyproj, shapely >= 2). From the repository root:

```sh
PYTHONPATH=engine/compiler/src:tools/geo python tools/geo/compile_open_geodata.py --nvdb
PYTHONPATH=engine/compiler/src:tools/geo python tools/geo/compile_open_geodata.py --inputs data/raw/open-geodata/sources.json --nvdb
npm run build:world-viewer
```

The first command only fetches the extended NVDB objects. The second also
compiles locally downloaded open environmental datasets. No environmental
provider download is implied by this command. Supply the actual files,
metadata, license and SHA-256 first. Do not use WMS screenshots as class data.

Output: engine/world/nannestad/open-geodata/{manifest,payload}.json (ignored
by Git). Both files must be present at Vite build time; a subsequent
compilation replaces the whole bundle. The manifest binds payload bytes; it
does not certify an operator's license claim. The optional bundle is
automatically consumed by Explore, with credits in the facts panel.
Without a bundle, the old world remains usable without provider calls.

## Sources and mapping

| Domain | Source | Use in this slice |
|---|---|---|
| species | [NIBIO SR16R](https://www.nibio.no/tema/skog/kart-over-skogressurser/skogressurskart-sr16) single-band SRRTRESLAG | Dominant tree model family (1 spruce, 2 pine, 3 broadleaf); not an individual observation |
| moisture | [NIBIO markfuktighet](https://www.nibio.no/tema/jord/arealressurser/andre-kart/markfuktighet) classified raster | Terrain tint; no inferred water plane |
| landcover | [NIBIO AR50](https://www.nibio.no/tema/jord/arealressurser/ar50) or [Miljødirektoratet NiN](https://kartkatalog.miljodirektoratet.no/) | Terrain tint for mapped wetland/water/bare areas |
| geology | [NGU](https://www.ngu.no/geologiske-kart/datasett) | Terrain tint in exposed areas; not individual rocks |

Input is a JSON array of source entries. See the example below. Replace
path, edition, license and checksum with the actual download's details.
No source codes except documented SRRTRESLAG values are assumed. For other
products explicitly map the codes of the chosen edition. A single source per
domain is accepted; combine sources offline only after resolving provenance,
license and conflicts. GeoJSON input must have polygon geometry, explicit
CRS and field; export GPKG/GML using GDAL if needed. Raster inputs must be
single-band, with explicit CRS and nodata. Original data stays local.

```json
[
  {
    "kind": "species",
    "path": "SRRTRESLAG.tif",
    "source": "NIBIO SR16R",
    "source_url": "https://www.nibio.no/tema/skog/kart-over-skogressurser/skogressurskart-sr16",
    "edition": "REPLACE_WITH_ACTUAL_EDITION",
    "license": "NLOD-1.0",
    "attribution": "NIBIO – SR16R (bearbeidet)",
    "sha256": "REPLACE_WITH_SHA256",
    "codes": {"1": "spruce", "2": "pine", "3": "broadleaf"}
  }
]
```

Use sha256sum to calculate the actual hash. Domain values:
species: spruce/pine/broadleaf; moisture: dry/wet/very_wet;
landcover: forest/field/wetland/water/bare/developed;
geology: rock/gravel/clay/peat. Unknown/nodata/conflicting values remain
unknown. Categorical raster resampling is nearest-neighbour, to a 10 m
presentation grid; this is NOT an accuracy claim. A 16 m or coarser source
remains limited to its native resolution.

## NVDB

The existing outer-ring compiler is no longer restricted to seven types;
it uses the same 13 street-detail types as the core when rebuilt.
Existing pinned artifacts are not silently regenerated. The supplemental
compiler acquires the following additional semantic layers for the exact
3 x 3 km area using the existing cursor/pagination checks:

- 79 Stikkrenne/Kulvert; 83 Kum; 103 Fartsdemper; 105 Fartsgrense;
  241 Vegdekke; 540 Trafikkmengde; 39 Rasteplass.

Source: [SVV Datakatalog](https://datakatalogen.atlas.vegvesen.no/?lang=no).
Preserve explicit geometries, source object IDs, properties, location
references, page hashes and counts of objects without admissible geometry.
Unplaced records are counted rather than invented. Type 83 with explicit
own point geometry gets a generic manhole visual, not measured dimensions
or collision. Other new types are imported but NOT yet integrated into
physical road shape, speed rules, routing, or traffic volumes. Do not infer
lane-level semantics from proximity alone; next step is validated road
sequence interval and direction joins. No invented geometry from missing
objects. Not all roads have complete NVDB coverage.

## Verification and scope

```sh
PYTHONPATH=engine/compiler/src:tools/geo python -m unittest discover -s tools/geo -p test_compile_open_geodata.py
cd apps/world-viewer && node test_open_geodata.mjs
```

Acceptance still requires actual source files, live NVDB acquisition and
same-camera browser proof on both WebGPU and WebGL2. This PR does not
assert these have passed. Terrain tint is a first step, not a full
material/PCG pipeline; no Unreal integration, water meshes, species
segmentation, building reconstruction or whole-municipality streaming in
this slice. Source licensing must be checked before distributing a build.
