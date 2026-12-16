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


## Routine and demand simulation

The viewer now exposes a deterministic simulation clock. Without a query
override it follows the lighting preset (day/cloudy 12:00, golden 17:00,
dusk 21:00). Use `npc-hour=8` for morning commute, `npc-hour=23` for
night, or `npc-hour=7&npc-rate=60` for a clock running 60 times real time.
The clock does not change sun position; lighting remains independently
controlled. Time is synthetic, not local live time or a measured schedule.

Each logical citizen has a chronotype, patience, fitness and sociability
profile, bounded energy, social and errand needs, a synthetic home anchor
at its initial mapped walkway position, and bounded memories of visits
and conversation partners. Routine intent (transit, work, retail,
exercise, social, explore, home) selects reachable destinations; crowds
penalize oversubscribed goals and use nearby positions on the same path.
The synthetic home/work anchors are public outdoor proxies, not actual
housing or workplace interiors. No real residents, identities, addresses
or opening hours are inferred. No character disappears on arrival.

A waiting pedestrian can orient toward a nearby bus in its actual dwell
phase. This is observation, not boarding, and only applies to the two
existing authored bus-stop routes. Night and off-peak demand delay safe
offscreen vehicle recycling; visible vehicles are not removed. This
is not yet full time-dependent traffic generation, and initial density
is unchanged. Buses retain their existing service.

Use `npc-proof=1` with an hour to inspect `npcWorldSnapshot`, including
hour, citizen intent, needs, observed bus, and known-people count.
Additional diagnostics: `npcHour`, `citizenIntents`, `npcTrafficDemand`
and the delayed-departures count in `npcTrafficState`. Unreal adapters
can consume the same state machine, without Three.js.

Tests cover midnight wrap, morning/work/night intents, low-energy home
selection, actual return to an anchor, rush-hour demand differences,
conversation memory and previous path/sign regressions. Full rendering
and real-map congestion still require browser proof.


## Predictive pedestrian motion

`crowdMotion.mjs` evaluates local walking trajectories over 1.5 seconds.
The planner tests candidate speeds and lateral positions, considers nearby
pedestrian velocity and vehicle oriented footprints (including stopped
vehicles and the player), and rejects static obstacles. Lateral offsets
are limited by the mapped walking width, with 1.6 m sidewalk and 2.5 m
shared-path fallback widths where no source width is available. A final
short-horizon guard can stop an actor immediately for imminent contact.
The planner is heuristic and is not a general collision-free crowd solver.

Citizens accelerate at up to 1.5 m/s², decelerate at up to 2.8 m/s²
(except emergency stops), brake toward their final destination, and limit
sideways speed to 0.65 m/s. Gait phase advances from actual distance
travelled, walking/running blends and animation strength are smoothed,
and facing changes are rate-limited. Camera-distance hysteresis and
stable actor-to-render-slot assignment reduce visible identity swapping.

The regression suite covers head-on encounters, corridor boundaries,
vehicle prediction, clear passage, static obstruction, controlled braking,
and earlier schedule/sign tests. The two-person test is a synthetic 2.6 m
wide straight corridor at 60 Hz, not a guarantee of separation across
all real paths or dense crowds. Rendering and full-world performance
remain subject to CI/browser verification.

## Junction queue progress (PR #90, 2026-12-15)

Separate a persistent arrival ticket from eligibility to enter: only a vehicle within 12 m of its stop line without a same-lane predecessor can hold a pending reservation. A blocked queue follower releases its pending grant but keeps its ticket. Occupants retain precedence until the rear clears; player/obstacle checks and collision guards remain. Cross-trip predecessor detection is a local heading/corridor heuristic, not a lane graph or legal priority classifier. Finalize route continuations before admission and headway calculations. The fixed roundabout remains single-owner. Adjacent junction conflicts, terminal queues and real-map throughput remain open; run a sustained browser scenario before acceptance.

## Citizen gait continuity (PR #90)

Logical ticks update gait, running blend and idle gesture weights on every branch, including static blockage, dwell and replanning. Gait phase follows accepted displacement; no phase advance while stationary. Idle scanning, browsing, conversation and recovery blend continuously rather than switching at a threshold. Gait variation belongs to logical citizen identity rather than render slots. Replan patience is charged only during stationary yielding, including hard blocks. Snapshot adds gait strength, run blend and stalled seconds; stats add stalledWalkers. Procedural candidate only: real-rig foot sliding, terrain contact, LOD continuity and browser performance remain open.

## Citizen brain v1 (PR #90)

The pure citizenBrain module receives bounded nearby observations (35 m vehicles, 4 m people), samples at ~2 Hz staggered by actor, retains traffic attention for up to 1.2 s after detection, and computes only a caution speed multiplier and stationary facing. Actual collision avoidance stays per movement step. Utility intent scores combine existing synthetic schedule and needs; ordinary intent changes have 12 s commitment, urgent fatigue/home bypasses it, fatigue latch releases above .55 energy. Failed destinations receive temporary penalties (8 records, 15–60 s), never new navigation links. Snapshot exposes decision reason, attention, scores and memory. No LLM, external calls, true vision/audio, route hazard truth or cross-session persistence. Parameters are initial hypotheses pending real-map tuning.

## NPC senses candidate (2026-12-16)
Vision tests field of view and sampled planar obstruction; moving vehicles emit synthetic audible proximity signals. Collision guards remain independent. Bus observation selects nearest visible bus. Relative velocity uses previous accepted tick. Hearing is an approximation, not acoustic propagation; no general event producers yet.

## Social lifecycle candidate
Reciprocal conversation identity, alternating speaker/listener gestures, proximity and safety interruptions, and a synthetic household identifier. The crowd clock is independent of player mode. Households are identity labels, not simulated family groups or shared homes. No generated dialogue or audio yet.

## Local profile persistence and synthetic livelihood
Opt in with npc-persist=1. Save bounded needs, social memory, visit history and fictional credits every 30 simulation seconds and on disposal, in a route-fingerprinted local storage namespace. Work-break completion earns 12 credits; browse completion spends 4 if affordable. No real economics, property, vehicle ownership, position restore, shared server state or verified world identity. Storage unavailable or malformed data fails safely. No user data.

## Turn and foot placement candidate
Stationary facing changes now have separate rotational step phase and limited step strength; runtime turns before moving in a substantially different direction. NPC IK reuses the two-link Eirik solver with MakeHuman bone names and approximate sole dimensions; opt-in npc-ik=1 and within 12 m only, never used for ragdoll recovery. Added actual-cast finite-pose test to CI; not executed here. No foot-lock/no-sliding or photorealism claim.

## Group coordination and dialogue candidate
Eligible stationary social pairs can share a reachable destination, with independent paths and spread arrival coordinates. Intent, danger, expiry and loss of partner dissolve coordination. No physical family or group-following claim. Opt-in npc-dialog=1 adds a local player dialogue button for stationary nearby visible NPCs; replies use bounded role/intent/weather context and textContent. Provider-neutral async dialogue helper has a timeout/fallback and cannot mutate simulation state; no actual LLM provider is connected. npc-proof=1 exposes brain diagnostics. Utility score computation now respects decision cadence, and NPC IK setup is opt-in even at rig construction.

### Final cross-module review (2026-12-16)
Local cache namespace includes the world origin in addition to route fingerprint; visit timestamps retain their valid serial range. Optional dialogue provider may be injected into the adapter, with a single in-flight request, 1.5 s timeout/abort signal, 240-character cap and safe local fallback. The viewer injects no provider. New Node test exercises the async path; do not describe this as connected LLM dialogue. Current source review covers safety boundary, deterministic decisions, social cancellation, storage and renderer gating. Exact head browser acceptance is blocked by road SHA and external tree HTTP 403; do not weaken these checks.

## Final movement admission and stress diagnostic
Sequential latest-position admission samples accepted motion at <=8 cm intervals, rejects worsening pedestrian overlap/static obstruction and vehicle-gap degradation, permits escape from existing overlaps. Predictive planning remains; no collision-free guarantee for moving cars, initial overlap, ragdoll or geometry joins. Deterministic rotating actor order. Headless stress reports new overlap pairs, max step, visits, stalls and travel with real or synthetic walkways; actual-map CI uses 30 s/30 Hz without live vehicles or scene colliders. Long mixed-traffic browser evidence remains open.

Handoff review: denied combined movement restores previous path and arc position; accepted early-return handoffs account for displacement. Contention priority rotates once per crowd update, not by assumed 60 Hz wall time. Vehicle broad phase includes swept margin.

Review fix: goal-less fallback on an outward endpoint of an isolated short walkway selects the opposite endpoint rather than repeatedly arriving in place.

Continuous physical wait now survives retry cooldowns, with reason, maximum duration and replan counts. Emergency stop freezes lateral offset. Admission buckets scan an additional metre for moved records; optional scripted car fixtures expose oriented contact samples and detailed waiting actors in stress diagnostics.

Vehicle admission: independent sampled route-pose clearance against pedestrian discs and predicted positions after normal braking/vehicle collision checks. Counts emergency pedestrian stops; not continuous 3D collision proof. Fallen contacts have larger radius. No player-control change.

Mapped retreat candidate: only mutually waiting opposing pedestrians on the same path, only a verified connected side route behind within 24 m; one actor yields via deterministic priority and reduced speed. No invented path, no vehicle/static escape, normal admission checks remain. Real-map effectiveness unverified.

Side-by-side refuge candidate: bounded lateral preference away from a waiting peer within mapped walkway, three-second hold, normal collision admission. Ordinary walk targets spread along path interior. Long test 120 s reports accumulated wait, retreats/refuges and overlap counts. No claim of full collision physics.

Shared trafficSimulation/trafficRoute modules are used by viewer and headless coupled tests. Vehicle step executes before pedestrian step; sampled contact counts and queue waits exposed. Actual-map fixture uses synthetic vehicles and flat terrain, no scene colliders. Runtime rendering remains separate.

Network trip planner prunes non-backtracking dead-end branches for continuing-trip selection. Directed cycle revisits are permitted within bounded route chunks. Finite routes remain supported but are lower-priority seeds; terminal reason split into network/fixed counts and route extensions. No invented U-turn or access permission.

Exit-space admission tests a vehicle's oriented footprint beyond the conflict zone before granting an approach reservation, allowing an independent clear exit to proceed. Already occupying actors can clear. No invented road extension, U-turn, or legal priority claim.
