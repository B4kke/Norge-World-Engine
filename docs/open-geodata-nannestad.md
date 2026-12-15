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
provider download is implied by this command. A separate reviewed-manifest downloader is available below. Supply the actual files,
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
  241 Vegdekke; 540 Trafikkmengde; 39 Rasteplass; 596 Forkjørsveg;
  91 Signalhode; 573 Svingerestriksjon; 977 Tillatt kjøreretning;
  856 Trafikkreguleringer.

Source: [SVV Datakatalog](https://datakatalogen.atlas.vegvesen.no/?lang=no).
Preserve explicit geometries, source object IDs, properties, location
references, page hashes and counts of objects without admissible geometry.
Unplaced records are counted rather than invented. Type 83 with explicit
own point geometry gets a generic manhole visual, not measured dimensions
or collision. Speed limits (105, property 2021) are applied as caps on simulated NPC targets only where all referenced intervals of a width object have complete, consistent, direction-independent coverage. Missing, conflicting, lane-specific or directional rules are not applied. Route transitions and unmatched stretches retain the previous simulation target. This does not enforce player speed or represent variable speed limits. ÅDT, wearing-layer surface and point speed-bump evidence now affect NPC behavior as described below. Other new types remain imported but not integrated into physical road shape or routing. No invented geometry from missing
objects. Not all roads have complete NVDB coverage.

## Verification and scope

```sh
PYTHONPATH=engine/compiler/src:tools/geo python -m unittest discover -s tools/geo -p test_compile_open_geodata.py
cd apps/world-viewer && node test_open_geodata.mjs
```

### Repeatable provider acquisition (reviewed sources)

```sh
PYTHONPATH=engine/compiler/src:tools/geo python tools/geo/acquire_open_geodata.py data/raw/open-geodata/reviewed-downloads.json --nvdb
```

Extend each input spec above with `download_url` and `download_sha256` (required);
`zip_member` for an explicitly identified archive member; and optional
`max_bytes` (default and maximum 4 GiB per downloaded/extracted file). The
`sha256` field always pins the extracted input. Without a ZIP, both hashes
must match. Approved HTTPS provider domains only, including redirect checks.
The local content-addressed cache is reused after hash verification. No
credentials, payments, archive-path extraction or unreviewed dataset upgrade.
A failed download leaves the previous compiled bundle untouched. Actual
provider URLs, editions and checksums still require source review; no live
download is claimed. For source discovery, [Geonorge download API](https://nedlasting.geonorge.no/help/documentation)
and [SR16R metadata](https://kartkatalog.geonorge.no/metadata/uuid/5de45872-f534-4e97-840e-3cfd8db04398)
are documented entry points.

Acceptance still requires actual source files, live NVDB acquisition and
same-camera browser proof on both WebGPU and WebGL2. This PR does not
assert these have passed. Terrain tint is a first step, not a full
material/PCG pipeline; no Unreal integration, water meshes, species
segmentation, building reconstruction or whole-municipality streaming in
this slice. Source licensing must be checked before distributing a build.

### Existing road compiler correction

NVDB 838, 583 and 241 now exhaust the existing cursor pagination implementation instead of reading only page one. Only emitted, usable primary width features suppress overlapping historical fallback widths. The raw digest now binds length-prefixed pages in cursor order, and each page has its own digest. Existing SHA-pinned production files are not modified; regenerate in a candidate workspace and validate before replacing them.

## Norwegian NPC traffic policy (2026-12-15)

Legal references: [vegtrafikkloven §§ 3 and 6](https://lovdata.no/dokument/NL/lov/1965-06-18-4),
[trafikkreglene §§ 5, 7, 13](https://lovdata.no/dokument/SF/forskrift/1986-03-21-747),
[SVV roundabout guidance](https://www.vegvesen.no/trafikkinformasjon/trafikksikkerhet/trafikkregler/kjoring-i-rundkjoringer/).
This is a **simulation policy**, not certification of legal compliance.

| Source / rule | Applied effect | Boundary |
|---|---|---|
| 105 / 2021 | Speed ceiling on matched NPC route intervals, anticipatory braking | No directional or lane-specific mapping, no invented limit |
| 540 / 4623, 4621, 4624, 12083 | Same-year, complete bidirectional ÅDT on known width segments; length-weighted route average; bounded steady-state NPC count | Equal direction split and average speed are simulation assumptions. Long vehicle share preserved but not used to classify buses. No live flow/rush hour claim. Bus retained as scripted service. |
| 241 / 8741, 1216 | Explicit wearing layer: gravel/asphalt driving policy | Unknown/multivalued/conflicting data excluded, bindlag excluded. No visual surface replacement or player tire change. |
| 103 | Conservative 5 m/s advisory around source-matched points | Requires valid same-sequence position plus geometry within 4 m. Not actual measured bump dimensions or posted speed. |
| 83 | Generic cover at explicitly own geometry | No measured lid size |
| 79,39,596,91,573,977,856 | Source-only acquisition; audit role emitted | No invented drainage, traffic signals, legal turning rules, priority or direction topology |

Weather-dependent reaction/stopping margin, curvature, following headway,
pedestrian corridor braking (including walking player), NPC-NPC overlap
prevention and one-at-a-time admission to the existing tagged single-lane
roundabout are applied deterministically. The roundabout reservation is a
conservative approximation to yielding to circulating traffic, not a full
intersection controller. Existing fixed routes, endpoint wrapping, bus
stops and model presentation remain; no general lane graph, actual traffic
signal phase plan, full right-hand priority, stop-sign enforcement,
overtaking, turn signals or bus pull-out priority yet. No autonomous
crossing intention model or legal collision guarantee.

`open-geodata` CI runs offline contracts and a separate bounded live
NVDB acquisition check. It reports type-level counts, unplaced objects,
objects outside the clip and the declared runtime role. Nonempty speed
rule output is required; successful download is not runtime acceptance.
No generated candidate data is promoted automatically. New paginated
road artifact version is recognized explicitly by preview staging/runtime;
legacy pinned artifact remains accepted. Verify both browser backends
and exact route matches before deployment.

### Driver state and traffic flow – follow-up

NPCs now use a bounded 60 Hz movement state, separate bus approach/dwell/served
phases (five seconds at rest, simulated timetable), route-arc headway and
a deterministic ticket reservation for the existing single-lane roundabout.
The reservation includes the front and rear vehicle extents and the player's
car near the admitted circulating arc. It is deliberately conservative and
is not a general legally classified junction manager.

Actual near-LOD Lamp_Amber primitives are split by vehicle-local X; each
side has an independent material and simulation-clock flash. A right-turn
exit intent is inferred from the final part of the existing ring arc.
The exact previous exit location is not yet derived from a junction graph;
no claim of full § 14 signalling coverage. Far road LODs do not expose
separate amber geometry. Brake lights and original vehicle geometry remain.
The regression test reads all six committed detailed GLB files and rejects
ambiguous amber triangles. A browser capture is still required.

Pedestrian traffic contacts now include estimated velocity along their
simulated walking path. The safety model predicts entry into the vehicle
corridor; a stationary pedestrian outside the corridor is not automatically
treated as an obstacle. This is collision avoidance, not a complete
crosswalk-intention or legal right-of-way classifier.

Routes still terminate at their authored endpoints. A vehicle stops at the
terminal and only recycles if both ends are outside the visible radius,
the spawn is clear, and nearby pedestrians/player are not endangered.
No visible endpoint teleport or invented U-turn. A player observing a
terminal can see stopped vehicles accumulate: a connected lane graph is
the correct next solution. Wheel movement uses cumulative odometer rather
than resetting at route recycle. Runtime diagnostics expose queued,
occupied, bus dwell, signal-capable, signalling and terminal actors.

Legal reference: [SVV roundabout guidance](https://www.vegvesen.no/trafikkinformasjon/trafikksikkerhet/trafikkregler/kjoring-i-rundkjoringer/);
[trafikkreglene §§ 5, 7, 9, 13, 14](https://lovdata.no/dokument/SF/forskrift/1986-03-21-747).
Neither ordinary right-hand priority nor stop signs, signal phases,
bus pull-out priority, arbitrary one-way routing or all turning restrictions
are implemented here. These require classified, directed road movements,
not nearest geometry or fabricated signal timings.


### PR 90 follow-up: mapped road travel and street repairs

- `roadNetwork.mjs` builds a bounded directed traversal graph from admitted
  vehicle centrelines; width overlays inform width and source IDs but do
  not add duplicate graph edges. Shared vertices snap within 0.3 m;
  ordinary line crossings are not joined. Explicit private/no-access and
  one-way fields are honored if present. Supplemental 573/977/856
  sequence matches are conservatively excluded pending full restriction
  interpretation. The pinned data does not prove all road directions,
  grade separation, parking aisles, access or intersection priority.
- Up to 26 extra network trips are distributed across 110 m cells; existing
  bus and roundabout trips remain. Route continuation preserves arc length
  and existing collision logic, with a conservative terminal stop if no
  non-reversing successor exists. No new general roundabout traversal,
  guaranteed full coverage, parking-bay navigation or safe U-turns yet.
  Explicitly mapped parking aisles receive low selection weight and a
  10 km/h simulated advisory, not a registered legal speed. Diagnostics
  expose network nodes, directed edges and spawned network actors.
- Missing raised sidewalk strips and road-facing kerbs are derived only
  from mapped Fortau paths, preserving existing NVDB kerbs and skipping
  carriageway overlaps. Dimensions and gaps are visual estimates.
- Sign supports and faces prefer mapped road axes/widths over markings,
  including unlinked signpoints; adjacent carriageway clearance is checked
  with bounded same-side offsets. Remaining ambiguous candidates are
  counted, not claimed exact. High graphics sign textures are sharper
  procedural artwork, not official sign artwork.
- Nannestad Torg: extend existing asphalt apron toward mapped OSM bus
  station node 6373567073 (EPSG:25832 611547.73, 6677587.15). The
  [terminal operator](https://www.kollektivterminaler.no/bussterminaler/nannestad-bussterminal/)
  confirms paved platforms; the footprint is a presentation estimate,
  not a surveyed boundary. Existing two shelter models also receive
  terrain-following paved landings. NVDB 487 is added to the supplemental
  acquisition inventory; other stops are not yet reconstructed from
  individual source dimensions. No pinned dataset is silently promoted.
- `test_road_network.mjs` is part of the viewer build; browser QA is
  still required at Torg, roundabout, sidewalks and local road junctions.


### Reduced NPC vehicle dynamics and intersection admission

- NPC movement uses vehicle-specific mass/power, wheelbase, track and centre
  of gravity where the existing vehicle presets provide them; bus parameters
  are approximate. A deterministic driver variation adjusts comfortable
  acceleration and cruise target. The 60 Hz reduced solver includes grade,
  wet/gravel grip, combined lateral/longitudinal acceleration limits and
  jerk-limited pedal response with emergency and hard-stop protection.
- Near-LOD wheels use Ackermann steering; body pitch and roll respond to
  acceleration and cornering in addition to terrain slope and crossfall.
  Path tracking is kinematic: NPCs do not run the player's full four-wheel
  tire, suspension or collision impulse model. Player driving now also
  consumes the accepted NVDB surface mapping on matched width overlays.
- Graph nodes with at least three distinct connected neighbours are marked
  as potential junctions. Network vehicles request admission before the
  conflict zone, wait for another owner or a nearby player/legacy vehicle,
  retain occupancy until clear, and use approximate turn indicators.
  Arrival-order admission is a conservative simulation fallback, not legal
  right-hand priority, signal, stop-sign or priority-road enforcement.
- Network dead ends may recycle only when both original spawn and terminal
  are out of sight and the spawn area is clear; visible U-turns remain
  unimplemented. Roundabout traffic retains its existing authored routes.
- Added regression coverage for acceleration, uphill response, wet/corner
  braking, steering, stop bounds and junction tickets. Build and live NVDB
  coverage regressions from the preceding head were corrected (terminal
  export and explicit set of 13 source types). Browser evidence still
  required on the new head.
