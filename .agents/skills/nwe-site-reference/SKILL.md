---
name: nwe-site-reference
description: Finds and verifies all reference material for a real NWE place or object before modelling — registered geodata (OSM/NSR/NVDB/Kartverket), coordinate decoding, systematic photo hunts (Commons EXIF, Finn, OSM image tags) and Google Street View in the real browser with exact pano camera points and headings — then turns it into an evidence-labelled Blender/viewer build.
---

# NWE Site Reference — find the place, the photos and the exact camera points first

Use this skill **every time** the task is to build, change or verify anything that
exists in the real world in Nannestad (or another NWE tile): Blender models,
landmarks, street objects, shelters, signs, buildings. It is the procedure
behind `docs/bussholdeplass-sykehjemmet.md` (bus shelters at Preståsvegen,
built 2026-12-13) — use that document as the worked example and template.

Principle (root `AGENTS.md`): *find the place on the map and in images before
changing a landmark; note place, viewing direction, date and what the reference
shows; separate registered geometry, derived measures, visual estimates and
simulation; never move map objects to flatter one camera.*

## 0. Startup and inventory — what already exists

1. Read root `AGENTS.md`, `apps/world-viewer/AGENTS.md`, the relevant section of
   `NANNESTAD.md`, `engine/world/nannestad/landmarks.json` and `studies.json`.
2. `git status` first; preserve others' uncommitted work. Much of the local
   viewer/asset tree is untracked — that is the working state, not dirt to clean.
3. Inventory existing assets before building anything: grep the object type in
   `tools/visual-data/*.py`, `apps/world-viewer/src/**`, `asset-workspace/*.blend`
   (names via `strings` if Blender must not run), `public/assets/landmarks/*.glb`
   (parse GLB header/nodes/materials/bounds with Python), and docs. A simple
   existing model (e.g. the first `BusShelter.glb`: blank sign plate, one side
   glass, no pad) is upgraded or replaced deliberately, never silently duplicated.

## 1. Pin the place: decode coordinates before trusting any of them

Nannestad centre tile is EPSG:25832, centre **E=611500, N=6677500**. Local
viewer coordinates are `[east, south]` metres from that centre:

- `local_east = E − 611500`, `local_south = 6677500 − N` (positive = south)
- Verify in code, not memory: `apps/world-viewer/src/explore/traffic.mjs:34`
  (`local=([e,n])=>[e-origin[0],origin[1]-n]`), `landmarks.mjs:5-8` camera decode,
  `test_explore_district.mjs` origin from manifest.

Distinguish these point types — mixing them up is the most common error:

| Point type | What it actually is | What it is NOT |
|---|---|---|
| `landmarks.json` places | **Camera presets** `[name, camE, camS, AGL, tgtE, tgtS, pitch]` | Object position |
| OSM `highway=bus_stop` node | Boarding area, usually on the cycle path | Centre of the shelter/canopy |
| NVDB sign point/plate | Centreline-referenced; lateral offset is stated in properties, not in the compiled position | Measured pole position |
| `studies.json` anchor | Model origin in EPSG:25832 metres the GLB was built around | — the only legitimate placement anchor for a built model |

Convert WGS84 ↔ EPSG:25832 with pyproj (the geo venv used by `tools/geo/*`;
plain `python3` may lack pyproj — check, don't hand-roll UTM). Cross-check:
converted OSM nodes must reproduce hard-coded coordinates in viewer code exactly
(the sykehjem nodes matched `traffic.mjs:67` to 0.000 m).

## 2. Triangulate registered truth (parallel sub-agents work well here)

Launch independent sub-agents with self-contained prompts for: (a) registry
mapping, (b) photo hunt, (c) existing-asset inventory, (d) object standards/design
(Blender savant). Treat their output as leads — verify load-bearing claims
yourself before building (evidence before synthesis).

Registry sources, in order:

- **OSM**: node/way pages + API (`api.openstreetmap.org/api/0.6/node/<id>` for
  tags/history), Overpass bbox for `highway=bus_stop`, `public_transport=platform`,
  `amenity=bus_station`. Record: id, `ref:nsrq`, lat/lon, tags (`shelter=yes/no`,
  `bench`, `bin`, `lit`, `wheelchair`). **Absent tag ≠ `no`** — label `[U]`.
  Also harvest `image=` tags on nearby objects (see §3).
- **NSR/Entur**: JourneyPlanner v3 GraphQL (`api.entur.io/journey-planner/v3/graphql`) —
  StopPlace and Quay ids, public codes, journeyPatterns (next-stop proves which
  travel direction each quay serves), wheelchair info. Ruter lines surface here
  as `RUT:Line:*` when ruter.no search does not.
- **NVDB compiled artefacts already in the viewer**: `street-detail.json`
  (sign plates type 96, sign points type 95, kerbs, footways), `road-realism.json`
  (calculated widths — *beregnet*, not measured edges). Note explicitly that
  compiled sign positions sit on the centreline.
- **Kartverket**: DTM1/DOM via existing compiled district data; DOM−DTM gives
  heights, not object footprints.

Label every fact: `[R]` registered in source · `[A]` derived by you (conversion,
distance-to-centreline, side/direction inference) · `[U]` not recorded ·
`[anslag]` visual estimate. The output is a table: name | ids | WGS84 |
EPSG:25832 | local (E,S) | road + direction served | facilities | source URLs.

Derived placement (when no measured anchor exists) must be stated as a rule with
its photo basis, e.g. shelters: *nearest lane point to the OSM node, then
perpendicular `best.distance + 3.4 m` — pad centre behind the cycle path, from
Street View path/grass geometry* (`traffic.mjs`, updated 2026-12-13).

## 3. Photo hunt — systematic, logged, including negatives

Work through all sources; record failures (search tool HTTP 402, Bing ignoring
operators, consent walls) instead of retrying in a loop.

1. **Repo lists first**: `NANNESTAD.md` "Gatebilder og fotoreferanser" — open each
   candidate, zoom on backgrounds. Several show the corridor but no object.
2. **Wikimedia Commons**: categories (`Category:Nannestad`, roads/streets/transport
   subcategories) + search in Norwegian and English ("holdeplass", "bus stop",
   street names). For promising files get the **original** and read EXIF:
   GPS position + compass direction where present (Ssu series 2021-08-15 has
   both; Tommy Gildseth 2012 GPS only, no compass). EXIF-GPS is `[R]` camera
   position; heading still needs the fixpoints in frame.
3. **OSM `image=` tags**: nearby objects (info boards, entrances) often link
   Google Photos albums (contributor `km2bp`, feb 2022/2023 in Nannestad).
   View at full size; most will be negatives — log them ("none show road/sign/
   shelter") so nobody re-checks. Note the torg shelter way 668694968 *does*
   have direct photos — a different building; never copy its design across.
4. **Finn.no real-estate**: sold/new listings on surrounding streets give aerial
   labelled photos and close-ups (e.g. blue sign 512 at Nannestad vgs.,
   Smedstuvegen 62, finnkode 478858478). No EXIF → camera point is visually
   derived only; label confidence medium/lav and name the fixpoints.
5. **Kommune/fylke/Ruter/Entur/aviser**: often JS-only or unreachable from the
   sandbox (nannestad.kommune.no connection failure, Romerikes Blad JS search).
   Log the attempt; move on to Street View, which supersedes them.
6. Negative-result lists are deliverables: they stop the next agent repeating
   the hunt (see the bus-stop doc §C8-style enumeration).

Per image record: title/file | author, licence, date | URL | what of the object
it actually shows | camera point (EXIF `[R]` vs visual estimate) | viewing
direction + target | confidence + which fixpoints (building, road paint, sign,
trees) pin it. Separate **direct** object photos from **context** photos.

Ved flere datoer for samme sted: det nyeste opptaket leder an, og eldre datoer
brukes bare for å forklare endringer. Street View er en tillatt referanse for
lokasjon, proporsjoner og materialpreg (ikke for oppmåling), men skal aldri
committes eller sendes til tredjeparts AI.

Licences: CC BY-SA (Commons) needs attribution if ever reused; Google Photos /
Finn / Street View are **reference only** — analyse in browser or `/tmp`, never
commit images or bake them into textures without redistribution rights.

## 4. Street View in the real browser — exact camera points

This is the decisive source for street-level objects in Nannestad (coverage
aug. 2026 on Preståsvegen). **Use the browse MCP tools through `execute`**
(`tools.browse.*`), never `webfetch` — webfetch hits a consent wall / API-key
requirement, the user's real Chrome does not.

1. `tools.browse.status()` — must report `connected: true`. Stop and tell the
   user if no browser is paired; do not loop.
2. Navigate with an explicit heading — the URL pattern that works:

   ```
   https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=<lat>,<lon>&heading=<deg>&pitch=-3&fov=<deg>
   ```

   The resulting URL contains the **pano ID** (`!1s<id>`) and the **exact pano
   position** (`@60.2217796,11.0201606`) — record both; that is your exact
   camera point. `heading`/`fov` in the redirect (`170h`, `75y`) confirm the view.
3. Wait with `tools.browse.wait_for({tab, ms})` (no `setTimeout` in code mode),
   then `tools.browse.screenshot({tab})`. Prefer re-navigating with a new
   heading over mouse-dragging the canvas (drag is slow, times out at 20 s,
   and inertia makes the final heading unpredictable).
4. Capture a **view matrix**, minimum:
   - front across the road (heading ≈ road-normal toward the object),
   - close-up fov≈60 centred on the object,
   - along-road views from ~30–45 m west and east (viewpoint shifted along the
     road centreline by Δlat/Δlon), headings along the road both ways,
   - the opposite-side pano (the other quay's viewpoint) — objects come in pairs,
   - one wide fov≈90 frame containing both objects for scale/distance.
5. Read the frame correctly:
   - The on-screen compass (bottom-right) and mini-map confirm heading; road
     name painted on asphalt ("Preståsvegen") and yield markings fix orientation.
   - **Left/right reversal trap**: facing south, image-left is *east*. The SE
     sykehjem shelter's poster lightbox sits in its **east** end (image-left
     when looking SSE) — misreading this mirrors the whole model. Always convert
     pixel side → compass bearing via the heading before writing "west end".
   - Sign backs, blurred faces/plates are normal; a structure in the background
     is not automatically the target object (the dark structure in the Elgvegen
     Commons photo is a carport — checked against pano bearings/OSM garages).
   - Note the imagery date chip ("aug. 2026", "Se flere datoer" for older).
6. **Triangulate and measure from panos**:
   - Object centre: bearings from two pano positions (separated along the road)
     intersected with the known road axis; sanity-check against the OSM node
     (boarding point is typically 2–4 m road-side of the shelter centre).
   - Length from angular width: `L ≈ 2·d·tan(θ/2) / cos(skew)` where `d` is
     pano-to-object distance (road half-width + shoulder + cycle path + verge,
     all visible in frame), θ the object's angular span, skew the angle between
     view axis and object normal. State the range (sykehjem: 4.6–4.9 m → built
     4.80 m) and label `[anslag]`. Never present this as a survey.
7. Close every tab you opened (`tools.browse.tabs` close). Captchas/logins are
   user handoffs (`tools.browse.handoff`), not retry loops.

## 5. Object standards — fill what photos cannot measure

Photos give form and materials; dimensions that matter (glass band heights,
bench height, platform width, sign size) come from primary standards, verified
against primary sources — e.g. Statens vegvesen Håndbok V123/N100/N-V123,
Nannestad kommune veinorm (shelter ≤5 m × 2 m), Ruter "Standard for
bussinfrastruktur", vendor datasheets (Norfax Moment/City 90, Saferoad Arctic).
Get the sign number right from SNL/sign lists, not memory: Norwegian bus-stop
sign is **512** (blue, white bus) — 404.x is "pass right/left", "H" is German.

For the Blender build itself follow repo patterns (`build_regional_bus.py`,
`build_park_lamp.py`, `build_school.py`): factory startup, type-based shader
lookup, bevel-clamped boxes grouped/joined per material, origin documented in
the docstring/doc, `--overwrite` guard, save `.blend` master to
`asset-workspace/` + GLB to `apps/world-viewer/public/assets/landmarks/`.
Glass: alpha BLEND (α≈0.2), **not** transmission (breaks sorting in Three.js);
name the material exactly `Glass` to hit viewer glass handling. Bake no world
yaw into the model — placement/rotation stays in the viewer adapter
(`traffic.mjs`, `studies.json` anchors with `x_axis_en`).

## 6. Verify in the target engine, from the reference angles

1. Blender QA in a **separate scene** (never overwrite the user's open scene):
   import the GLB, render front / three-quarter / interior / top with Cycles.
   Recreate the Street View angles (pano-relative direction + fov) and compare
   side by side with the captures from §4. Fix discrepancies in the model layer
   (e.g. roof fascia boxes replaced by the plain solidified barrel sheet).
2. Viewer: `npm run build:world-viewer`, then Chrome at the `?place=` preset
   (`apps/world-viewer/AGENTS.md` table) with the **same camera before/after**
   where feasible; also `renderer=webgl2` and default WebGPU when materials or
   light changed. Read the actual backend from `#app`. A successful render
   proves nothing about location — say so in the handoff.
3. Parse the final GLB (nodes, materials, alphaMode, bounds, SHA-256) and put
   the hashes in the doc. Rebuild = new hashes = update the doc.

## 7. Deliverable documentation (per object)

Write `docs/<object>-<place>.md` following `docs/bussholdeplass-sykehjemmet.md`:

- registered-geodata table (ids, WGS84 + EPSG:25832 + local, direction served,
  facilities, with `[R]/[A]/[U]` labels),
- reference table: every image with pano ID / EXIF, exact camera point, heading,
  date, what it shows, confidence — including context and negative results,
- what the photos show (agreed observations, both sides where paired),
- model spec: script command, `.blend`/`.glb` paths + SHA-256, dimensions with
  `[anslag]` where estimated, axes/origin convention, placement rule,
- controlled (what was actually verified, in Blender and in the viewer),
- uncertain / next (what a site measurement would settle).

Update `NANNESTAD.md` (the one-line description + gatebilder list),
`docs/05-worklog.md` and `docs/06-task-queue.md`. End handoffs with
**Gjort / Bevist / Endret / Neste** and name what remains an estimate —
do not claim photorealism or exactness without comparable evidence.

## Worked example (compressed)

Bus shelters, Preståsvegen FV1611, Nannestad: sub-agents mapped OSM nodes
1357053129/2862170219 + NSR quays 6270/6271 + NVDB plates; Commons/Finn/OSM-image
hunt found context only (EXIF points logged, torg-shelter design explicitly
rejected as a different building); Street View panos `EP9DWb5…`, `KFQT9hX…`,
`XFWaeQN…`, `GD5Wr50…` supplied direct photos with exact positions/headings;
poster-lightbox end was downstream on both sides after correcting the
facing-south left/right trap; standard dims (V123 bands 0.9/1.5 m, bench 0.45 m,
veinorm ≤5 m) filled the gaps; reproducible `build_bus_shelter.py`; QA renders
matched the pano angles; viewer placement `best.distance + 3.4` labelled
`[anslag]`. Full evidence chain: `docs/bussholdeplass-sykehjemmet.md`.
