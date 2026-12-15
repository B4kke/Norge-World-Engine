# NWE living world / Unreal migration contract

## Current implementation (web Explore)

The simulation uses local metres (X east, Z south, Y up), seconds, radians,
EPSG:25832 origin. Citizen roles, goals and activities are synthetic, not
inferences about real people. A deterministic hash selects destinations
within a connected walking component; landmark attractors are projected onto
an admitted walkway within 26 m, not claimed as surveyed entrances.
No invented links across road crossings. Endpoint joins are within 0.35 m.
Short mapped links are retained. Pedestrian state is independent of the
rendered skeletal pool (22 nearby desktop / 10 compact slots, 256 max
logical actors). Walking, jogging, waiting, browsing, social-pause,
recovering, yielding and fallen states are visible through runtime stats.
Nearby stationary people may pair for a short conversation; pedestrians
waiting near a slow bus react, but do not physically board it. Replanning
follows a persistent obstacle instead of walking through it.

## Port contract

The pure algorithms live in citizenLife.mjs, roadNetwork.mjs, npcMotion.mjs,
npcJunctions.mjs and signPlacement.mjs. There is no Three.js or DOM dependency
in the citizen planner or sign solver. Use the shared georeferenced data
rather than creating a second incompatible map.

Open Explore with `npc-proof=1` to inspect `#app.dataset.npcWorldSnapshot`.
The diagnostic is sampled at the viewer's existing ~180 ms telemetry cadence.
Schema `nwe.npc-world/1`: origin, CRS, axes, units, citizens and vehicles.
Each citizen carries stable simulation-local ID, role, activity, destination,
socialPartner, path index, metres, position, yaw and speed; each vehicle has
ID, role, vehicle preset, activity, position, yaw, speed, signal and odometer.
IDs persist across visual LOD slot reassignment, not across a new session.
Ragdoll snapshot location is path location, not physical ragdoll pelvis.

For Unreal, implement an adapter with X=north, Y=east, Z=up (centimetres):
UE X=-web Z*100, UE Y=web X*100; UE Z=web Y*100. Bearing is clockwise from
north: UE yaw=web yaw*180/pi. Choose an identical origin and test control
points first. Keep actor records separate from spawned render representations.
A Mass Entity processor can advance lightweight agents; StateTree can consume
activities; near agents can use skeletal animation and Chaos vehicles.
These are migration targets, not implemented Unreal systems. No claim of
identical physics between engines. Snapshot parity tests should compare
destinations, state transitions, joins and occupancy, not pixel appearance.

## Roadside correction

The web sign solver evaluates bounded candidates using source side when
available, nearest road axis, full road widths, pedestrian corridors,
building footprints and the rendered asphalt triangle footprint. It keeps a
clear surveyed-looking point when possible. If no candidate passes, withhold
both pole and face; retain source features and report unresolved count.
Sign placement is still estimated, exact metering orientation and official
sign artwork are unresolved. Pavement checks are conservative and may
withhold legitimately placed signs on islands or paved shoulders. Verify
these locations against reference images and source records before admitting.

## Validation

Run `node apps/world-viewer/test_citizen_life.mjs` and the complete viewer
build. Inspect `signPlacementUnresolved`, `citizenActivities`,
`citizenAnchors`, `citizenNetworkNodes`, and `citizenSocialEncounters`.
Capture Torg, roundabout, Teievegen, KIWI and the school area under identical
conditions. No visual correction is proven until the browser is inspected.
