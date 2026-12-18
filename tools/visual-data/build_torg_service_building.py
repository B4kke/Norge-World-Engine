"""Build the Nannestad Torg quay-1 service building (bus terminal shelter) in metres.

Run: blender -b --factory-startup -P tools/visual-data/build_torg_service_building.py -- --overwrite

Source basis (2026-12-13): OSM way 668694968 footprint 24.81 x 6.61 m, long-axis
azimuth 15.18 deg; Google Photos album (feb 2023, OSM image= tag) exterior +
interior; Google Street View aug 2026 panos aUewYLYL0Yd1M7Tq1bcS1g (east),
EbMi5UavJveqCXusHBcMOw (PA326 gable), Mm4kmi_TANL2R3QTuOPp5w (NE corner).
Full evidence chain: docs/bussholdeplass-nannestad-torg.md.

Observed: large flat corrugated canopy on grey steel posts over the whole
footprint; blue glazed-tile hall with barrel roof in the northern ~2/3;
open southern third with bicycle racks; PA326 door in the north gable;
WC door + recessed entrance + window with glass-block row in the east wall;
two red panels on the east wall (2026 boarded windows); poster panels at the
north-east; timber benches inside against east wall (seat only) and north
gable (seat + back). Dimensions not in photos are [anslag] (see doc).
Savant correction 2026-12-13: the red play mat with the two donut seats is on
the EAST/south-east apron (camera-right in pano aUew... is south, but the mat is
in the near foreground east of the open south part), triangulated from pano
bearings aUewYLYL... (270 deg) + wsgNfCgw... (335 deg) with exact UTM pano
positions: green donut model ~(6,-11), orange ~(8,-7.5) -- NOT south-west.
See savant section in docs/bussholdeplass-nannestad-torg.md.

Local axes (Blender Z-up): origin at footprint centre on ground. NOTE: the
pair (azimuth 15.18 N, azimuth 105.18 E) is left-handed in plan, so the model
is built in call-site coordinates (x=along building north-ward, y=east-ward)
and the box/cyl/barrel helpers swap them on placement: Blender +X = east-ish
(azimuth 105.18, Ekervegen side), Blender +Y = north-ish (azimuth 15.18,
toward quay 1). That pair is right-handed and a proper viewer rotation can
place it without mirroring. World yaw is NOT baked in: the viewer rotates via
studies.json x_axis_en = [0.9659, -0.2619] (Blender +X to azimuth 105.18).
The hall occupies call-site X -4.5..+12.3; open canopy south of X -4.5.
Interior window wall = east wall (hypothesis H1, see doc).
"""
from pathlib import Path
import argparse, math, sys
import bpy

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--overwrite', action='store_true')
parser.add_argument('--blend', type=Path, default=root / 'asset-workspace' / 'Nannestad-Torgshelter.blend')
parser.add_argument('--glb', type=Path, default=root / 'apps/world-viewer/public/assets/landmarks/nannestad_torg_quay1.glb')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
for target in (args.blend, args.glb):
    if target.exists() and not args.overwrite:
        raise FileExistsError(f'{target} exists; pass --overwrite to replace')

bpy.ops.wm.read_factory_settings(use_empty=True)

def material(name, col, metal=0.0, rough=0.6, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*col, alpha)
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Alpha'].default_value = alpha
    mat.diffuse_color = (*col, alpha)
    return mat

tileblue = material('TileBlue',        (0.010, 0.045, 0.42),  .0,  .28)   # cobalt glazed tile
grout    = material('TileGrout',       (0.10, 0.18, 0.35),    .0,  .60)
canopy   = material('CanopyGalv',      (0.26, 0.29, 0.31),    .85, .44)   # corrugated roof sheet
steel    = material('SteelGrey',       (0.16, 0.16, 0.16),    .70, .45)   # posts/beams (dark in SV photos)
barrelm  = material('BarrelMetal',     (0.45, 0.46, 0.43),    .30, .55)   # hall barrel exterior
yellow   = material('BarrelYellow',    (0.70, 0.44, 0.07),    .0,  .55)   # hall barrel interior
whitetile= material('TileWhite',       (0.81, 0.79, 0.75),    .0,  .32)
floorm   = material('FloorBeige',      (0.45, 0.36, 0.28),    .0,  .60)
glass    = material('Glass',           (0.25, 0.32, 0.34),    .0,  .06, .20)
glassblk = material('GlassBlock',      (0.55, 0.65, 0.65),    .0,  .25, .55)
door     = material('DoorGrey',        (0.45, 0.44, 0.42),    .60, .50)
timber   = material('BenchTimber',     (0.59, 0.33, 0.11),    .0,  .65)
timber2  = material('BenchTimber2',    (0.52, 0.28, 0.09),    .0,  .65)
dark     = material('DarkMetal',       (0.03, 0.03, 0.03),    .60, .45)
redpanel = material('PosterRedPanel',  (0.55, 0.05, 0.04),    .0,  .50)
posterw  = material('PosterWhite',     (0.82, 0.81, 0.78),    .0,  .50)
posterbl = material('PosterBlue',      (0.05, 0.15, 0.45),    .0,  .50)
greenbin = material('BinGreen',        (0.05, 0.35, 0.08),    .20, .60)
lampm    = material('LampWhite',       (0.90, 0.90, 0.88),    .0,  .40)
asphaltm = material('AsphaltApron',    (0.16, 0.16, 0.16),    .0,  .95)   # terminal apron/road-side asphalt (SV 2026)
pavingm  = material('PavingStone',     (0.45, 0.44, 0.42),    .0,  .85)   # stone strip along east wall
redmat   = material('PlayMatRed',      (0.28, 0.055, 0.045),  .0,  .90)   # red rubber surface SW (SV 2026)
donutg   = material('DonutGreen',      (0.10, 0.45, 0.12),    .0,  .60)
donuto   = material('DonutOrange',     (0.75, 0.30, 0.05),    .0,  .60)
hopy     = material('HopYellow',       (0.80, 0.65, 0.10),    .0,  .70)

def ensure_uv(obj):
    # viewer merges geometries per material; a mesh without UV breaks the merge (null)
    mesh = obj.data
    if mesh.uv_layers:
        return obj
    uv = mesh.uv_layers.new(name='UVMap')
    for loop in mesh.loops:
        co = mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (co.x * .1, co.y * .1)
    return obj

def box(name, x, y, z, w, d, h, mat, r=0.008):
    # call-site (x=north-ward, y=east-ward) -> Blender (y, x) with dims swapped
    bpy.ops.mesh.primitive_cube_add(size=1, location=(y, x, z))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = (d, w, h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    r = min(r, min(w, d, h) * 0.24)
    if r > 0.0005:
        mod = obj.modifiers.new('Edge', 'BEVEL')
        mod.width = r
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj

def cyl(name, x, y, z, radius, depth, mat, verts=16, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=(y, x, z), rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj

groups = {}
def collect(group, obj):
    groups.setdefault(group, []).append(obj)
    return obj

# ---------- canopy: posts, beams, corrugated roof ----------
POST_X = [-12.41 + i * 4.137 for i in range(7)]   # 6 bays over 24.81 m [anslag cc]
for x in POST_X:
    for y in (-3.15, 3.15):
        collect('CanopyPosts', box('Torg_post', x, y, 1.70, .14, .14, 3.40, steel, 0.01))
        collect('CanopyPosts', box('Torg_footplate', x, y, .01, .26, .26, .02, steel, 0.004))
    collect('CanopyPosts', box('Torg_crossbeam', x, 0, 3.28, .10, 6.50, .14, steel, 0.01))
for y in (-3.15, 3.15):
    collect('CanopyPosts', box('Torg_longbeam', 0, y, 3.36, 26.4, .10, .12, steel, 0.01))
collect('CanopyRoof', box('Torg_canopy_sheet', 0, 0, 3.44, 26.6, 7.50, .05, canopy, 0.004))
x = -13.1
while x < 13.2:   # corrugation ribs across the width, cc ~0.19 m
    collect('CanopyRoof', box('Torg_canopy_rib', x, 0, 3.48, .05, 7.505, .03, canopy, 0))
    x += 0.19

# ---------- hall walls (east wall with openings; all [anslag] positions) ----------
HX0, HX1, HY = -4.5, 12.3, 1.55     # hall extent X, east wall centreline Y
WALL_TOP = 2.35
def east_wall(xa, xb, za=0.0, zb=WALL_TOP):
    if xb - xa <= 0.01 or zb - za <= 0.01:
        return
    collect('HallWalls', box('Torg_east_wall', (xa + xb) / 2, HY, (za + zb) / 2, xb - xa, .12, zb - za, tileblue, 0.004))
def door_leaf(x, y, z0=0.0, w=0.95, h=2.10, along_x=True, group='DoorsGlass'):
    # grey steel door leaf; along_x: leaf lies in XZ plane at fixed Y (east wall), else YZ plane
    if along_x:
        collect(group, box('Torg_door', x, y, z0 + h / 2, w, .06, h, door, 0.006))
        collect(group, cyl('Torg_door_handle', x + w * .34, y + .09, z0 + 1.05, .018, .55, steel, 10))
    else:
        collect(group, box('Torg_door', x, y, z0 + h / 2, .06, w, h, door, 0.006))
        collect(group, cyl('Torg_door_handle', x + .09, y - w * .34, z0 + 1.05, .018, .55, steel, 10))
    # blank white sign plate (text not modelled), proud of the leaf face
    if along_x:
        collect(group, box('Torg_door_sign', x + w * .22, y + .055, z0 + h - .18, w * .45, .05, .16, lampm, 0.002))
    else:
        collect(group, box('Torg_door_sign', x + .055, y - w * .30, z0 + h - .18, .05, w * .45, .16, lampm, 0.002))

# east wall segments around: glass-block stripe (-2.2..-1.0, z1.85-2.05), small window
# (-0.45..0.85, z1.15-1.75), WC door (1.6-2.55), big window (6.8-8.8), recessed entrance (9.3-10.0)
east_wall(HX0, -2.2)
east_wall(-2.2, -1.0, 0.0, 1.85)
east_wall(-2.2, -1.0, 2.05, WALL_TOP)
east_wall(-1.0, -0.45)
east_wall(-0.45, 0.85, 0.0, 1.15)
east_wall(-0.45, 0.85, 1.75, WALL_TOP)
east_wall(0.85, 1.6)
east_wall(2.55, 6.8)
east_wall(6.8, 8.8, 2.20, WALL_TOP)     # above window
east_wall(6.8, 8.8, 0.0, 1.0)           # below window
east_wall(8.8, 9.3)
east_wall(10.0, 12.3)
east_wall(1.6, 2.55, 2.10, WALL_TOP)    # above WC door
door_leaf(2.08, HY, along_x=True)
# recessed entrance (open niche with jambs + dark leaf + lintel)
east_wall(9.3, 10.0, 2.25, WALL_TOP)
for jx in (9.32, 9.98):
    collect('HallWalls', box('Torg_entrance_jamb', jx, HY - .09, 1.12, .06, .18, 2.25, tileblue, 0.004))
collect('DoorsGlass', box('Torg_entrance_dark', 9.65, HY - .18, 1.12, .62, .06, 2.25, door, 0.004))
# window glass + glass-block row under it (10 blocks 0.19)
collect('DoorsGlass', box('Torg_window_glass', 7.8, HY, 1.60, 1.92, .02, 1.16, glass, 0.001))
collect('DoorsGlass', box('Torg_window_mullion', 7.8, HY, 1.60, .07, .05, 1.16, steel, 0.004))
for i in range(10):
    xb = 6.86 + i * 0.195
    collect('DoorsGlass', box('Torg_glassblock', xb, HY + .02, .905, .185, .09, .19, glassblk, 0.004))
# small high window + glass-block stripe south part of east wall (photo 1)
collect('DoorsGlass', box('Torg_small_window', 0.2, HY + .01, 1.45, 1.30, .06, .60, glass, 0.002))
collect('DoorsGlass', box('Torg_block_stripe', -1.6, HY + .02, 1.95, 1.20, .09, .20, glassblk, 0.002))
# 2026 red boarded panels on east wall
collect('HallWalls', box('Torg_red_panel_long', 3.55, HY + .075, 1.45, 1.80, .03, .42, redpanel, 0.004))
collect('HallWalls', box('Torg_red_panel_sq', 5.55, HY + .075, 1.55, .85, .03, .62, redpanel, 0.004))
# poster panels north-east wall (2026)
for px in (10.75, 11.70):
    collect('HallWalls', box('Torg_poster', px, HY + .08, 1.45, .78, .04, 1.35, posterw, 0.004))
    collect('HallWalls', box('Torg_poster_block', px, HY + .105, 1.95, .50, .02, .18, posterbl, 0.002))
    collect('HallWalls', box('Torg_poster_block2', px, HY + .105, 1.12, .50, .02, .12, redpanel, 0.002))
# west wall plain + vents
collect('HallWalls', box('Torg_west_wall', (HX0 + HX1) / 2, -HY, WALL_TOP / 2, HX1 - HX0, .12, WALL_TOP, tileblue, 0.004))
for vx in (-2.0, 4.0, 10.0):
    collect('HallWalls', box('Torg_vent', vx, -HY - .09, 2.05, .50, .05, .22, steel, 0.004))
# grout strips: horizontal (every ~0.21 m) + vertical (cc 0.35) -> tile grid,
# segmented to skip openings (WC, small window, stripe, big window, entrance)
E_SEG = ((HX0, -2.2), (-1.0, -0.45), (0.85, 1.6), (2.55, 6.8), (8.8, 9.3), (10.0, HX1))
for i in range(1, 11):
    z = i * 0.21
    for xa, xb in E_SEG:
        collect('HallWalls', box('Torg_grout_E', (xa + xb) / 2, HY + .062, z, xb - xa, .008, .010, grout, 0))
    if z < 1.0:   # below-window segment keeps joints under the glass-block row
        collect('HallWalls', box('Torg_grout_E', 7.8, HY + .062, z, 2.0, .008, .010, grout, 0))
    collect('HallWalls', box('Torg_grout_W', (HX0 + HX1) / 2, -HY - .062, z, HX1 - HX0, .008, .010, grout, 0))
for xa, xb in E_SEG:
    vx = xa + .18
    while vx < xb - .1:
        collect('HallWalls', box('Torg_grout_EV', vx, HY + .062, WALL_TOP / 2, .010, .008, WALL_TOP, grout, 0))
        vx += .35
vx = HX0 + .18
while vx < HX1 - .1:
    collect('HallWalls', box('Torg_grout_WV', vx, -HY - .062, WALL_TOP / 2, .010, .008, WALL_TOP, grout, 0))
    vx += .35
# grout on the wall pieces around the glass-block stripe / small window / above the
# big window (these segments were missing from E_SEG and read as plain blue slabs)
for _z in (0.21, 0.42, 0.63, 0.84, 1.05, 1.26, 1.47, 1.68):
    collect('HallWalls', box('Torg_grout_E', -1.6, HY + .062, _z, 1.2, .008, .010, grout, 0))
for _z in (0.21, 0.42, 0.63, 0.84, 1.05, 1.89, 2.10, 2.31):
    collect('HallWalls', box('Torg_grout_E', 0.2, HY + .062, _z, 1.3, .008, .010, grout, 0))
collect('HallWalls', box('Torg_grout_E', 7.8, HY + .062, 2.31, 2.0, .008, .010, grout, 0))
for _vx in (-2.02, -1.67, -1.32):
    collect('HallWalls', box('Torg_grout_EV', _vx, HY + .062, 0.925, .010, .008, 1.85, grout, 0))
    collect('HallWalls', box('Torg_grout_EV', _vx, HY + .062, 2.20, .010, .008, 0.30, grout, 0))
for _vx in (-0.27, 0.08, 0.43):
    collect('HallWalls', box('Torg_grout_EV', _vx, HY + .062, 0.575, .010, .008, 1.15, grout, 0))
    collect('HallWalls', box('Torg_grout_EV', _vx, HY + .062, 2.05, .010, .008, 0.60, grout, 0))
# interior white tile liners + floor (split around every opening so glass/doors stay clear)
collect('Interior', box('Torg_floor', (HX0 + HX1) / 2, 0, .02, HX1 - HX0 - .1, 2.95, .04, floorm, 0.002))
def liner_E(xa, xb, za=0.0, zb=WALL_TOP):
    if xb - xa > .05 and zb - za > .05:
        collect('Interior', box('Torg_liner_E', (xa + xb) / 2, HY - .075, (za + zb) / 2, xb - xa, .02, zb - za, whitetile, 0.001))
for xa, xb in ((HX0, -2.2), (-1.0, -0.45), (0.85, 1.6), (2.55, 6.8), (8.8, 9.3), (10.0, HX1)):
    liner_E(xa, xb)
liner_E(-2.2, -1.0, 0.0, 1.85); liner_E(-2.2, -1.0, 2.05, WALL_TOP)      # around glass-block stripe
liner_E(-0.45, 0.85, 0.0, 1.15); liner_E(-0.45, 0.85, 1.75, WALL_TOP)    # around small window
liner_E(6.8, 8.8, 0.0, 1.0); liner_E(6.8, 8.8, 2.20, WALL_TOP)            # around big window
liner_E(9.3, 10.0, 2.25, WALL_TOP)                                       # above entrance
collect('Interior', box('Torg_liner_W', (HX0 + HX1) / 2, -HY + .075, WALL_TOP / 2, HX1 - HX0 - .2, .02, WALL_TOP, whitetile, 0.001))

# ---------- barrel roofs + gable prisms ----------
def arc_points(half_span, spring_z, crown_z, seg=14):
    pts = []
    for i in range(seg + 1):
        t = -1 + 2 * i / seg
        pts.append((t * half_span, spring_z + (crown_z - spring_z) * (1 - t * t)))
    return pts

def barrel(name, x0, x1, half_span, spring_z, crown_z, mat, flip=False, thick=0.03):
    seg = 14
    verts, faces = [], []
    for x in (x0, x1):
        for (y, z) in arc_points(half_span, spring_z, crown_z, seg):
            verts.append((y, x, z))   # axis swap (see header); faces reversed below
    n = seg + 1
    for i in range(seg):
        f = (i, i + 1, n + i + 1, n + i)
        faces.append(f if flip else tuple(reversed(f)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    ensure_uv(obj)
    if thick:
        mod = obj.modifiers.new('Sheet', 'SOLIDIFY')
        mod.thickness = thick
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj

def gable_prism(name, x0, x1, half_span, spring_z, crown_z, mat, seg=14):
    # polygon in (Y,Z): bottom corners -> arc -> close; CCW in YZ for outward normals
    pts = [(-half_span, 0.0), (half_span, 0.0)] + arc_points(half_span, spring_z, crown_z, seg)[::-1][1:-1] + [(-half_span, spring_z)]
    # order: start BL corner, BR corner, then arc right-to-left over the top back to left spring
    cen = (0.0, (spring_z + crown_z) / 3)
    verts, faces = [], []
    for x in (x0, x1):
        verts.append((cen[0], x, cen[1]))   # axis swap (see header)
        for (y, z) in pts:
            verts.append((y, x, z))
    n = len(pts)
    c0, c1 = 0, 1 + n
    for i in range(n):
        j = (i + 1) % n
        faces.append((c1, c1 + 1 + j, c1 + 1 + i))        # caps/sides reversed after swap
        faces.append((c0, c0 + 1 + i, c0 + 1 + j))
        faces.append((c0 + 1 + i, c0 + 1 + j, c1 + 1 + j, c1 + 1 + i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    ensure_uv(obj)
    return obj

# hall barrel: outer dark metal + inner yellow shell (flipped faces seen from inside)
collect('BarrelRoofs', barrel('Torg_barrel_outer', HX0 - .15, HX1 + .15, 1.68, WALL_TOP, 2.82, barrelm, thick=0.03))
collect('BarrelRoofs', barrel('Torg_barrel_inner', HX0 - .10, HX1 + .10, 1.52, WALL_TOP - .02, 2.70, yellow, flip=True, thick=0.015))
# south gable (plain) and north gable (PA326 door bay face) + white interior gable liners
collect('HallWalls', gable_prism('Torg_gable_S', HX0 - .06, HX0 + .06, 1.55, WALL_TOP, 2.80, tileblue))
collect('HallWalls', gable_prism('Torg_gable_N', HX1 - .06, HX1 + .06, 1.55, WALL_TOP, 2.80, tileblue))
collect('Interior', box('Torg_gable_liner_S', HX0 + .07, 0, WALL_TOP / 2, .02, 2.95, WALL_TOP, whitetile, 0.001))
for _yc, _yw in ((-0.975, 1.0), (0.975, 1.0)):   # split around PA326 door opening (y -0.475..0.475, z 0..2.10)
    collect('Interior', box('Torg_gable_liner_N', HX1 - .07, _yc, 1.05, .02, _yw, 2.10, whitetile, 0.001))
collect('Interior', box('Torg_gable_liner_N_top', HX1 - .07, 0, 2.225, .02, 2.95, .25, whitetile, 0.001))
door_leaf(HX1 + .10, 0.0, along_x=False)   # PA326 door in north gable
collect('DoorsGlass', box('Torg_pa326_vent', HX1 + .10, -1.05, 1.65, .05, .45, .30, steel, 0.004))
# interior corner pier between window bench and gable bench (photo 2)
collect('Interior', box('Torg_corner_pier', 11.55, 1.32, 1.15, .45, .45, 2.30, whitetile, 0.004))

# ---------- benches (interior) ----------
for j, y in enumerate((1.02, 1.16, 1.30)):
    collect('Benches', box('Torg_bench_window_slat', 8.7, y, .465, 4.6, .12, .03, timber if j % 2 == 0 else timber2, 0.006))
for x in (6.7, 10.6):
    collect('Benches', box('Torg_bench_leg', x, 1.16, .225, .06, .40, .45, dark, 0.004))
for j, z in enumerate((.48, .62, .76)):
    collect('Benches', box('Torg_bench_gable_back', 11.95, 0, z, .05, 2.6, .11, timber if j % 2 else timber2, 0.006))
for j, y in enumerate((-0.85, -0.28, 0.28, 0.85)):
    collect('Benches', box('Torg_bench_gable_seat', 11.75, y, .465, .42, .50, .03, timber if j % 2 == 0 else timber2, 0.006))
for y in (-1.1, 1.1):
    collect('Benches', box('Torg_bench_gable_leg', 11.75, y, .225, .42, .06, .45, dark, 0.004))
# fluorescent tubes along barrel crown (interior, seen through window)
for x in (0.0, 6.0, 11.0):
    collect('Interior', cyl('Torg_light_tube', x, 0, 2.62, .025, 1.6, lampm, 10, rot=(math.pi / 2, 0, 0)))

# ---------- exterior small items ----------
for i in range(11):   # bicycle hoops row in open south part (SV 2026); last hoop clear of hall gable
    x = -10.8 + i * 0.58
    for dy in (-.30, .30):
        collect('Exterior', cyl('Torg_bike_leg', x, dy, .40, .030, .80, steel, 10))
    collect('Exterior', cyl('Torg_bike_top', x, 0, .80, .030, .66, steel, 10, rot=(0, math.pi / 2, 0)))
collect('Exterior', cyl('Torg_bin', -4.9, 2.05, .42, .23, .84, greenbin, 18))
collect('Exterior', cyl('Torg_bin_rim', -4.9, 2.05, .86, .245, .04, dark, 18))
# i-sign cube + quay "1" plate on north-east canopy post
collect('Exterior', box('Torg_isign', 12.41, 3.24, 2.30, .20, .08, .28, posterbl, 0.01))
collect('Exterior', box('Torg_quay1_plate', 12.41, 3.24, 2.78, .34, .04, .24, lampm, 0.004))

# ---------- ground apron, play mat, outdoor seating (Street View aug 2026) ----------
# asphalt apron under/around canopy extending east to the terminal road
# (thickened downward: DTM terrain varies datum-0.5..+0.5 across the apron, .nwehgt sampled 2026-12-13)
collect('Ground', box('Torg_asphalt_apron', 0.5, 2.4, -0.20, 33.0, 13.2, .42, asphaltm, 0))
# stone paving strip along the east wall
collect('Ground', box('Torg_paving_strip_E', 3.9, 2.1, -0.035, 16.8, 1.0, .12, pavingm, 0))
# red rubber play surface EAST of the open south part on the terminal apron, with donut
# seats (savant triangulation from panos aUewYLYL... + wsgNfCgw...; see header/doc).
# Call-site coords: green donut (-10.6, 6.0), orange (-7.2, 7.9) -> Blender (6.0,-10.6)/(7.9,-7.2).
collect('Ground', box('Torg_play_mat', -8.9, 6.9, -0.06, 5.5, 4.5, .16, redmat, 0))
def donut(name, cx, cy, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=.55, minor_radius=.24, major_segments=20, minor_segments=10,
                                     location=(cy, cx, .14))   # call-site -> Blender axis swap
    obj = bpy.context.object
    obj.name = name
    obj.scale = (1, 1, .55)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    return collect('Seats', obj)
donut('Torg_donut_green', -10.6, 6.0, donutg)
donut('Torg_donut_orange', -7.2, 7.9, donuto)
# picnic table on a stone pad NORTH-east of the canopy (SV pano EbMi... 2026).
# Savant triangulation: from the EbMi pano (model (11.9,18.6), heading 255) the table
# sits at bearing ~272 deg, ~9 m away -> model ~(3,16.5), just north of the canopy.
# The old script spot (model (5,10.5), bearing 235 deg) put it centre-left in EbMi.
collect('Ground', box('Torg_picnic_pad', 16.5, 3.0, 0.0, 2.6, 2.3, .04, pavingm, 0))
collect('Seats', box('Torg_picnic_top', 16.5, 3.0, .74, 1.8, .9, .05, timber, 0.008))
for dy in (-.75, .75):
    collect('Seats', box('Torg_picnic_bench', 16.5, 3.0 + dy, .45, 1.8, .28, .04, timber2, 0.006))
for dx in (-.7, .7):
    for dy in (-.75, 0, .75):
        collect('Seats', box('Torg_picnic_leg', 16.5 + dx, 3.0 + dy, .37, .07, .07, .74, dark, 0.004))
# painted hopscotch snake on the east asphalt (flat coloured tiles, SV 2026)
hopmats = [redpanel, posterbl, hopy, donutg, donuto]
for i in range(9):
    hx = -1.0 + i * 0.50
    hy = 6.8 + 0.25 * math.sin(i * 1.1)
    collect('Ground', box('Torg_hop_tile', hx, hy, 0.012, .34, .34, .012, hopmats[i % len(hopmats)], 0))

bpy.context.scene.cursor.location = (0, 0, 0)
for name, objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = f'TorgShelter_{name}'
    # bake any active-object rotation into the mesh (identity GLB nodes; see REMA script)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    print(name, 'joined:', len(objs), 'dims:', tuple(round(v, 3) for v in obj.dimensions))

for _o in bpy.data.objects:
    if _o.type == 'MESH':
        ensure_uv(_o)
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(args.blend))
bpy.ops.export_scene.gltf(filepath=str(args.glb), export_format='GLB')
print('saved', args.blend)
print('exported', args.glb)
