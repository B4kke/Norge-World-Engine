"""Build REMA 1000 Nannestad (block osm:way:413990963) in metres. Blender 4.5 background.

Run: blender -b --factory-startup -P tools/visual-data/build_rema_nannestad.py -- --overwrite

Source basis (2026-12-13): OSM way 413990963 footprint (38 nodes, compiled
building artifact 678c5960...), REMA POI node 6053106122 (Ekervegen 2A, shop in
ground floor of the south block), Mapillary 814911192774776 (km2bp, 2019),
AKA Nannestad Butikkeiendom photo, Finn 477284911 (2026), Google Street View
aug 2026 pano wmQNtCmk7JeVl9WSFOEMUQ (60.2203998,11.0145169, heading 335) and
uJphiiqKug-V6-1dsnwYjg (heading 10). Full chain: docs/bussholdeplass-nannestad-torg.md
(REMA section) -- this script replaces the generic nannestad_b413990963.glb
under the existing studies.json key osm:way:413990963 (same anchor/datum).

Observed: dark-brown timber-panel residential block, 4 floors, flat dark roof;
REMA shopfront on the SOUTH facade (Ekervegen 2A): bright-blue fascia band and
aluminium shopfront, dark glass, recessed entrance east-of-centre next to the
white corner tower at the SE corner, vertical bottom-to-top sign on the west
bay, horizontal two-line sign on the tower EAST face (south face blank),
Posten-in-store panel by the door, glass terrace rail over the
shopfront west part, CONTINUOUS glass-railed balcony galleries (per-floor strips,
savant correction from pano 1lDOU...) on the east wing, one sectional garage door
north of the SKANN & BETAL banner at east ground floor. Sign text is plain Blender
text geometry (factual wordmark, no
logo artwork). Window rhythm, balcony placement and all dimensions not read
from the footprint are [anslag] -- see doc.

Local axes (Blender Z-up, RIGHT-handed pair): origin = studies anchor
(611590.784, 6677707.594) at ground level z=0 (= datum 194.1 in viewer).
+X = u axis (azimuth 105 deg, out of the east facade), +Y = v axis
(azimuth 15 deg, NNE along the east facade), +Z up. South facade (REMA front)
is the wall at Y ~= -32.6 facing -Y. World yaw is NOT baked in: the viewer
rotates via studies.json x_axis_en = [0.9659, -0.2588] (Blender +X to az 105).
"""
from pathlib import Path
import argparse, math, sys
import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--overwrite', action='store_true')
parser.add_argument('--blend', type=Path, default=root / 'asset-workspace' / 'Nannestad-REMA.blend')
parser.add_argument('--glb', type=Path, default=root / 'apps/world-viewer/public/assets/landmarks/rema_nannestad.glb')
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

brown    = material('FasadeBrown',   (0.045, 0.032, 0.024), .05, .70)   # dark timber panel upper floors
brown2   = material('FasadeBrown2',  (0.038, 0.027, 0.020), .05, .72)
band     = material('FasadeBand',    (0.045, 0.035, 0.028), .05, .70)
cream    = material('FasadeCream',   (0.82, 0.82, 0.79),    .0,  .65)   # white tower
greygr   = material('FasadeGround',  (0.30, 0.29, 0.27),    .0,  .75)   # east/north ground floor
shopblue = material('ShopBlue',      (0.000, 0.110, 0.600), .10, .35)   # REMA fascia/shopfront blue
glassd   = material('Glass',         (0.025, 0.035, 0.045), .0,  .08, .85)  # near-black shop glass (name hits viewer Glass*)
railglass= material('GlassRail',     (0.50, 0.60, 0.62),    .0,  .10, .25)  # terrace/balcony rails
glassw   = material('GlassDarkWin',  (0.034, 0.048, 0.058), .45, .22)   # residential windows, opaque
bdoor    = material('BalconyDoorGlass',(0.30, 0.38, 0.42),  .25, .18)   # pale reflective balcony doors (1lDOU...)
framew   = material('WindowWhite',   (0.78, 0.78, 0.75),    .0,  .50)
darkm    = material('DarkMetal',     (0.021, 0.025, 0.030), .50, .55)
galv     = material('GalvSteel',     (0.42, 0.45, 0.47),    .85, .40)
roofm    = material('RoofDark',      (0.033, 0.038, 0.044), .0,  .90)
signw    = material('SignWhite',     (0.85, 0.85, 0.82),    .0,  .45)
signb    = material('SignBlueText',  (0.001, 0.048, 0.376), .0,  .45)
postred  = material('PostenRed',     (0.68, 0.014, 0.027),  .0,  .45)
concrete = material('PadConcrete',   (0.42, 0.41, 0.39),    .0,  .90)
asphaltm = material('AsphaltPark',   (0.06, 0.06, 0.06),    .0,  .95)   # forecourt/parking south (SV 2026)
parkwhite= material('ParkingWhite',  (0.80, 0.80, 0.78),    .0,  .70)   # bay markings
plantgr  = material('PlantGreen',    (0.08, 0.28, 0.06),    .0,  .90)
hopy     = material('HopYellow',     (0.80, 0.65, 0.10),    .0,  .70)
containerm=material('ContainerGrey', (0.32, 0.33, 0.32),    .30, .60)   # corner waste containers (SV uJph...)
dumpster = material('DumpsterGreen', (0.05, 0.18, 0.08),    .20, .60)   # rear waste containers at dock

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

def box(name, x, y, z, w, d, h, mat, r=0.006, yaw=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = (w, d, h)
    if yaw:
        obj.rotation_euler = (0, 0, yaw)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    r = min(r, min(w, d, h) * 0.24)
    if r > 0.0005:
        mod = obj.modifiers.new('Edge', 'BEVEL')
        mod.width = r
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False) if yaw else None
    return obj

def cyl(name, x, y, z, radius, depth, mat, verts=14, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=(x, y, z), rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj

groups = {}
def collect(group, obj):
    groups.setdefault(group, []).append(obj)
    return obj

# footprint (X=u, Y=v), closed ring from compiled artifact, reversed to CCW
FOOT = [(-15.84, 2.67), (-17.46, 2.67), (-17.48, 7.32), (-15.84, 7.32), (-15.85, 10.12), (-17.45, 10.12),
        (-17.46, 14.76), (-15.88, 14.77), (-15.89, 17.56), (-17.43, 17.56), (-17.44, 22.21), (-15.89, 22.21),
        (-15.90, 24.98), (-17.53, 24.98), (-17.53, 30.22), (15.35, 30.32), (15.34, 29.62), (19.57, 29.63),
        (19.59, 21.06), (16.97, 21.05), (17.07, -21.30), (19.66, -21.30), (19.67, -26.90), (19.15, -26.90),
        (19.16, -31.95), (18.19, -31.96), (18.20, -32.57), (-10.37, -32.65), (-10.37, -31.29), (-15.69, -31.31),
        (-15.73, -12.32), (-17.42, -12.32), (-17.43, -7.80), (-15.82, -7.79), (-15.83, -4.89),
        (-17.45, -4.89), (-17.46, -0.24), (-15.84, -0.24)]
def signed_area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2
if signed_area(FOOT) < 0:
    FOOT = FOOT[::-1]
CENT = (sum(p[0] for p in FOOT) / len(FOOT), sum(p[1] for p in FOOT) / len(FOOT))

def prism(name, pts, z0, z1, mat, scale=1.0, group='Walls'):
    if scale != 1.0:
        pts = [(CENT[0] + (x - CENT[0]) * scale, CENT[1] + (y - CENT[1]) * scale) for x, y in pts]
    n = len(pts)
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    ensure_uv(obj)
    return collect(group, obj)

def beam(p1, p2, z, h, thick, mat, group, name='Beam', proud=0.0):
    mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    ln = math.hypot(dx, dy)
    yaw = math.atan2(dy, dx)
    nx, ny = -dy / ln, dx / ln   # normal; flip to outward (away from centroid) via caller sign of proud
    return collect(group, box(name, mx + nx * proud, my + ny * proud, z, ln, thick, h, mat, 0.004, yaw))

# --- massing: ground floor + 3 residential floors + bands + parapet ---
prism('Rema_ground', FOOT, 0.0, 4.60, brown2)
prism('Rema_floor2', FOOT, 4.60, 7.55, brown)
prism('Rema_floor3', FOOT, 7.55, 10.50, brown2)
prism('Rema_floor4', FOOT, 10.50, 13.45, brown)
for z in (4.60, 7.55, 10.50):
    prism('Rema_floorband', FOOT, z - .07, z + .07, band, scale=1.006, group='Bands')
collect('Shopfront', box('Rema_shadow_gap', 4.0, -32.70, 3.42, 27.5, .10, .24, darkm, 0.004))
prism('Rema_parapet', FOOT, 13.45, 13.85, darkm, scale=1.004, group='Bands')
prism('Rema_roofdeck', FOOT, 13.40, 13.48, roofm, scale=0.985, group='Roof')
# (no roof units: none visible above parapet in SV photos)

# --- south shopfront (REMA front, wall at Y ~ -32.6 facing -Y) ---
collect('Shopfront', box('Rema_fascia_band', 4.0, -32.95, 3.85, 27.5, .55, .60, shopblue, 0.02))
collect('Shopfront', box('Rema_shop_kick', 1.5, -32.80, .18, 26.0, .18, .36, shopblue, 0.008))
for xa, xb in ((-9.5, 9.0), (12.0, 16.8)):   # dark glass fields either side of entrance
    collect('Shopfront', box('Rema_shop_glass', (xa + xb) / 2, -32.78, 1.82, xb - xa, .07, 2.95, glassd, 0.002))
x = -9.4
while x < 17.0:   # blue mullions cc ~2.7
    if not (8.8 < x < 12.2):
        collect('Shopfront', box('Rema_shop_mullion', x, -32.86, 1.82, .10, .14, 3.3, shopblue, 0.004))
    x += 2.7
# entrance recess + double glass doors (centre x=10.5) with side jambs
collect('Shopfront', box('Rema_entrance_back', 10.5, -31.95, 1.35, 3.0, .10, 2.7, glassd, 0.004))
for jx in (9.04, 11.96):
    collect('Shopfront', box('Rema_entrance_jamb', jx, -32.33, 1.35, .08, .65, 2.7, darkm, 0.004))
for dx in (-.52, .52):
    collect('Shopfront', box('Rema_door_glass', 10.5 + dx, -32.55, 1.20, .95, .05, 2.40, glassd, 0.002))
    collect('Shopfront', cyl('Rema_door_handle', 10.5 + dx * .35, -32.72, 1.05, .016, .55, galv, 8))
for sx in (9.55, 10.5, 11.45):   # blue door stiles (SV closeup: blue-framed glass doors)
    collect('Shopfront', box('Rema_door_stile', sx, -32.62, 1.20, .08, .06, 2.40, shopblue, 0.002))
collect('Shopfront', box('Rema_entrance_head', 10.5, -32.7, 2.85, 3.0, .2, .9, shopblue, 0.01))
# Posten-in-store panel by the door (abstract red/white fields, no logo artwork)
collect('Shopfront', box('Rema_posten_panel', 13.1, -32.88, 1.70, .62, .06, .85, signw, 0.004))
collect('Shopfront', box('Rema_posten_stripe', 13.1, -32.93, 1.95, .62, .03, .28, postred, 0.002))
# red Posten postbox at west end of shopfront (SV closeup)
collect('Exterior', box('Rema_postbox', -9.2, -33.35, .68, .42, .32, .95, postred, 0.01))
# west protruding blue bay with vertical sign panel + small dark door on its west face
collect('Shopfront', box('Rema_west_bay', -11.6, -32.55, 1.70, 2.6, 2.2, 3.4, shopblue, 0.02))
collect('Shopfront', box('Rema_west_sign_panel', -11.6, -33.70, 2.30, 2.1, .08, 2.2, shopblue, 0.01))
collect('Shopfront', box('Rema_west_bay_door', -12.93, -32.55, 1.05, .06, 1.0, 2.1, darkm, 0.006))
collect('Shopfront', cyl('Rema_west_bay_handle', -13.0, -32.2, 1.05, .016, .55, galv, 8))
# white corner tower at SE corner, proud of south+east walls, rises above parapet (SV 2026)
collect('Tower', box('Rema_tower', 18.3, -30.2, 7.15, 2.6, 6.8, 14.3, cream, 0.01))
collect('Shopfront', box('Rema_tower_sign_panel', 19.66, -30.2, 10.55, .08, 2.4, 1.75, shopblue, 0.01))
collect('Shopfront', box('Rema_tower_hours_plate', 19.66, -30.2, 9.30, .06, .9, .38, signw, 0.004))
# glass terrace over shopfront WEST end only: deck slab + front/side rails
# within the south facade (wall ends x=-10.37), SV uJph...
collect('Shopfront', box('Rema_terrace_deck', -6.0, -32.85, 4.60, 8.0, 1.15, .14, concrete, 0.004))
collect('Shopfront', box('Rema_terrace_rail', -6.0, -33.38, 5.10, 8.0, .05, .95, railglass, 0.002))
collect('Shopfront', box('Rema_terrace_toprail', -6.0, -33.38, 5.60, 8.0, .09, .05, galv, 0.004))
for tx in (-10.0, -2.0):
    collect('Shopfront', box('Rema_terrace_rail_side', tx, -32.85, 5.10, .05, 1.10, .95, railglass, 0.002))

def text_obj(body, size, mat, loc, rot):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = f'Rema_text_{body[:4]}'
    obj.data.body = body
    obj.data.size = size
    obj.data.align_x = 'CENTER'
    obj.data.align_y = 'CENTER'
    obj.data.extrude = 0.015
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    obj.data.materials.append(mat)
    ensure_uv(obj)
    return collect('Signs', obj)

# wordmark on the BROWN wall above the fascia over the entrance (SV closeup:
# blue letters with red outline on brown, NOT white on the blue band)
text_obj('REMA 1000', 0.43, postred, (11.3, -32.75, 4.35), (math.pi / 2, 0, 0))   # red outline layer
text_obj('REMA 1000', 0.39, signb, (11.3, -32.82, 4.35), (math.pi / 2, 0, 0))     # blue face layer
collect('Signs', box('Rema_hours_plate', 13.6, -32.68, 4.35, .85, .06, .30, signw, 0.004))
text_obj('7-23', 0.22, signb, (13.6, -32.74, 4.35), (math.pi / 2, 0, 0))
def text_vertical(body, size, mat, loc):
    # reads bottom-to-top on a south-facing (-Y) panel: reading +Z, letter-up -X, face -Y
    bpy.ops.object.text_add(location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = 'Rema_text_vert'
    obj.data.body = body
    obj.data.size = size
    obj.data.align_x = 'CENTER'
    obj.data.align_y = 'CENTER'
    obj.data.extrude = 0.015
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    obj.data.materials.append(mat)
    ensure_uv(obj)
    R, U, N = Vector((0, 0, 1)), Vector((-1, 0, 0)), Vector((0, -1, 0))
    m = Matrix(((R.x, U.x, N.x), (R.y, U.y, N.y), (R.z, U.z, N.z)))
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = m.to_quaternion()
    obj.location = loc
    return collect('Signs', obj)
text_vertical('REMA 1000', 0.36, signw, (-11.6, -33.80, 2.30))   # west bay panel (south face, bottom-to-top)
def text_east(body, size, mat, loc):
    # horizontal text on an east-facing (+X) panel: reading +Y (north), up +Z, face +X
    bpy.ops.object.text_add(location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = 'Rema_text_east'
    obj.data.body = body
    obj.data.size = size
    obj.data.align_x = 'CENTER'
    obj.data.align_y = 'CENTER'
    obj.data.extrude = 0.015
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    obj.data.materials.append(mat)
    ensure_uv(obj)
    R, U, N = Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0))
    m = Matrix(((R.x, U.x, N.x), (R.y, U.y, N.y), (R.z, U.z, N.z)))
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = m.to_quaternion()
    obj.location = loc
    return collect('Signs', obj)
text_east('REMA\n1000', 0.52, signw, (19.74, -30.2, 10.55))   # tower east-face sign (SV pano 1lDOU...)
text_east('7-23', 0.24, signb, (19.72, -30.2, 9.30))

# --- windows + balconies along facades ---
def window(cx, cy, zc, yaw, w=1.20, h=1.35, group='Windows', nx=0.0, ny=0.0, pair=False):
    # white frame slab behind, dark glass proud of it -> white rim visible around pane.
    # pair=True (south/west residential): two narrow panes side by side (SV uJph...)
    collect(group, box('Rema_win_frame', cx, cy, zc, w + .14, .07, h + .14, framew, 0.004, yaw))
    if pair:
        dx, dy = math.cos(yaw) * .33, math.sin(yaw) * .33
        for s in (-1, 1):
            collect(group, box('Rema_win_glass', cx + nx * .03 + dx * s, cy + ny * .03 + dy * s, zc, .52, .09, h, glassw, 0.002, yaw))
    else:
        collect(group, box('Rema_win_glass', cx + nx * .03, cy + ny * .03, zc, w, .09, h, glassw, 0.002, yaw))

def outward(p1, p2):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
    if (mx + nx - CENT[0]) ** 2 + (my + ny - CENT[1]) ** 2 < (mx - nx - CENT[0]) ** 2 + (my - ny - CENT[1]) ** 2:
        nx, ny = -nx, -ny
    return nx, ny, math.atan2(dy, dx)

def windows_along(p1, p2, floors=(5.85, 8.80, 11.75), step=2.75, skip=None, proud=.07, group='Windows', w=1.20, pair=False, steps_seq=None):
    nx, ny, yaw = outward(p1, p2)
    ln = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    t = step / 2
    i = 0
    while t < ln - step / 3:
        cx = p1[0] + (p2[0] - p1[0]) * t / ln + nx * proud
        cy = p1[1] + (p2[1] - p1[1]) * t / ln + ny * proud
        if skip is None or not skip(cx, cy):
            for zc in floors:
                window(cx, cy, zc, yaw, w=w, group=group, nx=nx, ny=ny, pair=pair)
        t += steps_seq[i % len(steps_seq)] if steps_seq else step
        i += 1

def balcony(cx, cy, yaw, nx, ny):
    # kept for reference; east facade uses continuous galleries below (SV 1lDOU...)
    for zc in (5.85, 8.80, 11.75):
        zz = zc - 1.15   # balcony floor level
        collect('Balconies', box('Rema_balcony_slab', cx + nx * .75, cy + ny * .75, zz, 2.4, 1.5, .14, framew, 0.004, yaw))
        collect('Balconies', box('Rema_balcony_railF', cx + nx * 1.45, cy + ny * 1.45, zz + .55, 2.4, .04, 1.0, railglass, 0.002, yaw))
        for s in (-1, 1):
            ox, oy = math.cos(yaw) * s * 1.18, math.sin(yaw) * s * 1.18
            collect('Balconies', box('Rema_balcony_railS', cx + ox + nx * .75, cy + oy + ny * .75, zz + .55, .04, 1.45, 1.0, railglass, 0.002, yaw))

def east_gallery():
    # Continuous per-floor balcony galleries along the whole east facade:
    # white slab band + unbroken glass rail with posts cc ~2.75 (SV pano 1lDOU...:
    # the east wing reads as long veranda strips, NOT isolated projecting balconies).
    # Wall line x~17.0 (footprint y -21.30..21.05); gallery projects 1.5 m east.
    for zz in (4.70, 7.65, 10.60):
        collect('Balconies', box('Rema_gallery_slab', 17.82, -0.12, zz, 1.5, 42.35, .14, framew, 0.004))
        collect('Balconies', box('Rema_gallery_railF', 18.50, -0.12, zz + .55, .05, 42.35, 1.0, railglass, 0.002))
        collect('Balconies', box('Rema_gallery_toprail', 18.50, -0.12, zz + 1.07, .09, 42.35, .05, galv, 0.004))
        for ey in (-21.22, 20.98):
            collect('Balconies', box('Rema_gallery_railE', 17.82, ey, zz + .55, 1.45, .05, 1.0, railglass, 0.002))
        py = -21.0
        while py < 21.0:
            collect('Balconies', box('Rema_gallery_post', 18.50, py, zz + .55, .06, .06, 1.0, darkm, 0.002))
            py += 2.75

# south upper windows: paired narrow panes, irregular rhythm (SV uJph...), skip tower x>14.5
windows_along((-10.37, -32.65), (18.2, -32.57), skip=lambda cx, cy: cx > 14.4, pair=True,
              steps_seq=(2.9, 2.25, 3.35, 2.45, 2.9, 2.3, 3.2, 2.55))
# east facade: windows behind continuous balcony galleries (SV pano 1lDOU...)
windows_along((17.07, -21.30), (16.97, 21.05), group='Windows')
east_gallery()
# tall glass balcony doors reaching the gallery slab at the window centres
# (1lDOU...: apartments open onto the gallery through full-height doors)
for _zz in (4.70, 7.65, 10.60):
    _yy = -19.925
    while _yy < 20.0:
        collect('Windows', box('Rema_balcony_door_frame', 17.16, _yy, _zz + 1.02, .05, 1.12, 1.95, framew, 0.004))
        collect('Windows', box('Rema_balcony_door_glass', 17.20, _yy, _zz + 1.02, .06, .95, 1.85, bdoor, 0.002))
        _yy += 2.75
# north facade windows (wall segment y~30.3, x -17.53..15.35)
windows_along((-17.53, 30.22), (15.35, 30.32), floors=(5.85, 8.80, 11.75))
# west sawtooth: window pairs centred on each tooth tip (x~-17.5) and recessed
# bay (x~-15.9) face, from the registered footprint segments
for (wx, tc) in ((5.00, -17.54), (8.72, -15.93), (12.44, -17.54), (16.16, -15.96), (19.89, -17.52), (23.60, -15.98), (27.60, -17.60),
                 (-28.5, -15.80), (-25.5, -15.80), (-22.6, -15.80), (-19.7, -15.80), (-16.8, -15.80), (-13.9, -15.80),
                 (-10.06, -17.49), (-6.35, -15.89), (-2.57, -17.52), (1.22, -15.91)):
    for zc in (5.85, 8.80, 11.75):
        window(tc, wx, zc, math.pi / 2, w=1.0, nx=-1.0, ny=0.0, pair=True)
# east ground floor: ONE sectional garage door north of the banner + pedestrian door.
# Savant correction (pano 1lDOU...): south of the SKANN & BETAL banner the east wall is
# plain brown with shrubs up to the tower -- no second white door there. The white door
# seen behind the tower in wmQN... is this same north door in perspective. [anslag count]
collect('GroundEast', box('Rema_garage_door', 17.12, -9.0, 1.45, .12, 3.2, 2.9, framew, 0.01))
for i in range(6):
    collect('GroundEast', box('Rema_garage_slat', 17.20, -9.0, .35 + i * .45, .04, 3.2, .05, galv, 0.001))
collect('GroundEast', box('Rema_east_door', 17.10, 2.0, 1.05, .10, .95, 2.1, darkm, 0.006))
# blue advertising banner on east ground wall south of the garage door (SV pano 1lDOU...)
collect('GroundEast', box('Rema_east_banner', 17.12, -14.0, 1.95, .06, 4.6, 1.7, shopblue, 0.004))
text_east('SKANN & BETAL', 0.28, signw, (17.20, -14.0, 1.95))
# north delivery roller door [anslag] with dock, on the north wall
collect('Delivery', box('Rema_delivery_door', 12.0, 30.38, 1.60, 3.0, .12, 3.2, galv, 0.01))
for i in range(7):
    collect('Delivery', box('Rema_delivery_slat', 12.0, 30.46, .30 + i * .42, 3.0, .05, .06, darkm, 0.001))
collect('Delivery', box('Rema_delivery_dock', 12.0, 31.04, .55, 3.4, 1.2, 1.1, concrete, 0.01))
# bicycle hoops west of the plant crates + dark bins flanking the door (photo; raised onto parking slab top z=0.22)
for i in range(4):
    bx = -7.5 + i * 1.05
    for dy in (-.28, .28):
        collect('Exterior', cyl('Rema_bike_leg', bx, -34.1 + dy, .58, .024, .72, darkm, 10))
    collect('Exterior', cyl('Rema_bike_top', bx, -34.1, .94, .024, .62, darkm, 10, rot=(math.pi / 2, 0, 0)))
for bx in (8.9, 12.1):
    collect('Exterior', cyl('Rema_dark_bin', bx, -33.45, .65, .21, .85, darkm, 16))

# --- forecourt parking south of the shopfront (SV aug 2026: asphalt with bays) ---
# slab top z=0.22: DTM terrain south of block is +0.05..+0.34 above datum 194.1 (.nwehgt sampled 2026-12-13)
collect('Ground', box('Rema_parking_slab', 3.0, -43.0, -0.03, 42.0, 21.0, .50, asphaltm, 0))
collect('Ground', box('Rema_bay_head', 3.0, -36.9, 0.235, 42.0, .13, .012, parkwhite, 0))
x = -17.4
while x < 24.0:   # bay separator stripes, north row facing the shop (within slab x -18..24)
    collect('Ground', box('Rema_bay_line', x, -39.5, 0.235, .13, 5.2, .012, parkwhite, 0))
    x += 2.6
for i in range(9):   # centre aisle dashes
    collect('Ground', box('Rema_aisle_dash', -18.0 + i * 5.0, -46.5, 0.235, 2.2, .14, .012, parkwhite, 0))
# plant crates on pallets in front of the shopfront (SV closeup, seasonal display)
for i, cx in enumerate((-3.5, -1.2, 1.1)):
    collect('Exterior', box('Rema_plant_crate', cx, -34.6, .50, 1.5, .9, .55, darkm, 0.01))
    collect('Exterior', box('Rema_plant_top', cx, -34.6, .86, 1.45, .85, .22, plantgr, 0.03))
    collect('Exterior', box('Rema_plant_flowers', cx, -34.6, .99, 1.15, .55, .06, postred if i % 2 else hopy, 0.02))
# A-board advertising sign on the forecourt SE of the entrance (SV wmQN... foreground;
# temporary seasonal dressing modelled as found Aug 2026 -- abstract colour fields, no artwork)
collect('Exterior', box('Rema_aboard', 21.0, -37.5, .88, 1.05, .07, 1.30, signw, 0.01, 0.61))
collect('Exterior', box('Rema_aboard_stripe1', 21.03, -37.54, 1.22, .85, .03, .30, shopblue, 0.002, 0.61))
collect('Exterior', box('Rema_aboard_stripe2', 21.03, -37.54, .82, .85, .03, .38, postred, 0.002, 0.61))
collect('Exterior', box('Rema_aboard_foot', 21.0, -37.5, .26, 1.0, .55, .05, galv, 0.004, 0.61))
# waste containers: grey round-top bins on the pavement island at the SE corner of the
# parking (SV uJph... centre foreground). Savant triangulation: the bins are ABSENT in
# pano wmQN... (camera at model (26,-42)) -- at the old script spot by the tower they
# would sit centre-frame in wmQN, so they stand ~12 m further south on the island [anslag +-3 m].
for i, (cx, cy) in enumerate(((20.0, -46.8), (21.3, -47.8), (19.2, -48.2))):
    collect('Exterior', cyl('Rema_waste_bin', cx, cy, .74, .34, 1.05, containerm, 18))
    collect('Exterior', cyl('Rema_waste_lid', cx, cy, 1.32, .36, .14, darkm, 18))
# rear dumpsters by the north delivery dock [anslag placement] (terrain there ~datum+0.5)
for dx in (9.8, 12.2):
    collect('Exterior', box('Rema_dumpster', dx, 32.3, 1.03, 2.1, 1.0, 1.15, dumpster, 0.02))
    collect('Exterior', box('Rema_dumpster_lid', dx, 32.3, 1.65, 2.14, 1.04, .08, darkm, 0.01))

bpy.context.scene.cursor.location = (0, 0, 0)
for name, objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = f'Rema_{name}'
    # bake any active-object rotation (e.g. Signs joined into a rotated text object)
    # into the mesh so the GLB node carries no rotation -- viewer merges inherit geometry
    # only reliably with identity node transforms. World positions are preserved.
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
