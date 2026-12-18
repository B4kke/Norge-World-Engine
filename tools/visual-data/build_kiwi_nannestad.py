"""Build KIWI Nannestad (Teie Gården, Teiealleen) in metres. Blender 4.5 background.

Run: blender -b --factory-startup -P tools/visual-data/build_kiwi_nannestad.py -- --overwrite

Rebuild 2026-12-13 (savant, 2025 renovation state). Replaces the EN-aligned
kiwi_nannestad.glb under the SAME studies.json key osm:way:1006508940
(anchor 611738.654/6677562.225, datum 194.3, also [osm:way:617695492]);
the old master asset-workspace/Nannestad-KIWI.blend is left untouched.

Source basis: OSM ways 1006508940 (540.5 m2, north wing) + 617695492
(1152.1 m2, south wing) in compiled building artifact 678c5960... (footprints
converted EN->(u,v) and cross-checked); DOM-DTM roof p50 ~4.14-4.19 m ->
roof plane 4.31 / parapet 5.16 kept from existing model; user entrance photo
2025 (EUB/Truls Bjornstad), EUB-2 close-up (June Bjorn ute fasade 2025),
Finn 475524068 (Teiealleen 12, straight front) and Google Street View
aug 2026 pano PdF0_ijIx2qO4jY4LcjuCw (60.2191265,11.0166067) reopened and
verified in Chrome 2026-12-13 (headings 40/85/345). Full chain:
docs/kiwi-nannestad.md.

Observed 2025 renovation: grey fascia with horizontal seams, green channel
letters "KIWI" + grey two-line "mini pris" + green "7-23" over the entrance,
light timber band under the fascia wrapping the SE corner, black layered
canopy ledges, recessed glass front with black frames, green kick zone and
frosted dot rows (2 heights), sliding doors flanked by poster glass
("KIWI PRESSER PRISENE" -- modelled abstract), 3 green bins at the doors,
galv handrail along the front, same KIWI sign on the east fascia. From the
south-west (SV pano): solid timber section with big green arrow poster west
of the glass front, green corner post at its corner; the SW wing's east
wall (close in pano h40) carries a roller shutter + timber-clad doors;
"P / KUNDEPARKERING KIWI mini pris MAX 1 TIME" sign on the island by that
wall; timber hut on an island in the east parking [function U]. North/rear
side has NO direct photo -- delivery roller door/dock there is [anslag].
No Posten, EV charging or bicycle parking documented at KIWI (none modelled
except 4 bike hoops by the planter seen in Finn, [anslag]); no lettering
beyond factual wordmark text geometry (no logo artwork/textures).

Local axes (Blender Z-up, RIGHT-handed pair): origin = studies anchor
(611738.654, 6677562.225) at z=0 (= datum 194.3 in viewer). +X = u axis
(azimuth 120.85 deg, EN unit (0.8585,-0.5128), out of the east facade),
+Y = v axis (azimuth 30.92 deg, EN (0.5138,0.8579)), +Z up. The pair
(u=az120.85, v=az30.92) is right-handed (det +1) -- the az pair in the other
order would mirror the footprint. Front facade = wall at low v facing -Y.
World yaw is NOT baked in: the viewer rotates via studies.json
x_axis_en = [0.8585, -0.5128] (Blender +X to az 120.85).
"""
from pathlib import Path
import argparse, math, sys
import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--overwrite', action='store_true')
parser.add_argument('--blend', type=Path, default=root / 'asset-workspace' / 'Nannestad-KIWI-2025.blend')
parser.add_argument('--glb', type=Path, default=root / 'apps/world-viewer/public/assets/landmarks/kiwi_nannestad.glb')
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

charcoal = material('FasadeCharcoal',  (0.051, 0.053, 0.055), .05, .70)   # dark grey lamella (task-specified linear)
timber   = material('TimberPanel',     (0.36, 0.27, 0.18),  .0,  .65)   # pale weathered timber (Finn sunny + user overcast both pale grey-brown; desaturated 2026-12-14)
greenacc = material('KIWIgreenAccent', (0.021, 0.402, 0.045), .0,  .45)   # #28AA3C linear (kick zone, bins, poster)
signgrn  = material('SignGreen',       (0.042, 0.445, 0.048), .0,  .40)   # #3AB23E linear (channel letters)
signgrey = material('SignGrey',        (0.62, 0.63, 0.64),    .10, .40)   # "mini pris" letters: near-white in photos (was too dark vs fascia)
goldm    = material('SignGold',        (0.42, 0.30, 0.07),    .55, .40)   # TEIE-GAARDEN letters [anslag tone]
glassd   = material('Glass',           (0.62, 0.70, 0.78),   .0, .06, .12)  # clear shop glass (name hits viewer Glass*); light tint, single-sided below
glassdoor= material('GlassDoor',       (0.55, 0.63, 0.70),   .0, .06, .22)  # sliding-door glass, lighter (EUB-2: interior glows through)
for _gm in (glassd, glassdoor):
    # 2026-12-14 Super VL: glass read as opaque grey. Closed boxes + double-sided
    # blending stacked two tinted layers; cull backfaces so one layer blends.
    _gm.use_backface_culling = True
    if hasattr(_gm, 'surface_render_method'):
        _gm.surface_render_method = 'BLENDED'
glassw   = material('GlassDarkWin',    (0.034, 0.048, 0.058), .45, .22)   # wall windows, opaque
framew   = material('WindowWhite',     (0.78, 0.78, 0.75),    .0,  .50)
darkm    = material('DarkMetal',       (0.021, 0.025, 0.030), .50, .55)
galv     = material('GalvSteel',       (0.42, 0.45, 0.47),    .85, .40)
roofm    = material('RoofDark',        (0.033, 0.038, 0.044), .0,  .90)
roofvent = material('RoofVent',        (0.122, 0.136, 0.144), .60, .50)   # old GLB vent tone, equipment boxes
signw    = material('SignWhite',       (0.85, 0.85, 0.82),    .0,  .45)
bluep    = material('SignBlueP',       (0.001, 0.020, 0.55),  .0,  .45)   # parking P / HC field blue
concrete = material('PadConcrete',     (0.42, 0.41, 0.39),    .0,  .90)
asphaltm = material('AsphaltPark',     (0.06, 0.06, 0.06),    .0,  .95)   # parking plate (no OSM lot polygon at KIWI)
parkwhite= material('ParkingWhite',    (0.80, 0.80, 0.78),    .0,  .70)   # bay markings
plantgr  = material('PlantGreen',      (0.08, 0.28, 0.06),    .0,  .90)
grassm   = material('GrassStrip',      (0.045, 0.14, 0.035),  .0,  .95)   # green stripe toward Smedstuvegen
stone    = material('StoneWall',       (0.24, 0.24, 0.23),    .0,  .95)
dumpster = material('DumpsterGreen',   (0.05, 0.18, 0.08),    .20, .60)   # rear containers [anslag]
containerm=material('ContainerDark',   (0.034, 0.065, 0.061), .30, .60)   # west waste containers (old GLB pos)
intfloor = material('InteriorFloor',   (0.42, 0.42, 0.40),    .0,  .80)
intback  = material('InteriorBackwall',(0.42, 0.35, 0.25), .0,  .80)   # warm lit interior (was too dark behind glass)
intlight = material('InteriorLight',   (0.644, 0.61, 0.515),  .0,  .60)
# lit interior behind the glass (photo shows the shop interior through the front glass)
_ib = next(n for n in intlight.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
if 'Emission Color' in _ib.inputs:
    _ib.inputs['Emission Color'].default_value = (0.95, 0.90, 0.78, 1.0)
    _ib.inputs['Emission Strength'].default_value = 2.6
shelfm   = material('InteriorShelves', (0.34, 0.35, 0.36),    .20, .60)
dotwhite = material('FrostDot',        (0.82, 0.83, 0.83),    .0,  .50, .9)  # frosted dot rows on glass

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

def box(name, x, y, z, w, d, h, mat, r=0.006, yaw=0.0, rx=0.0, ry=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = (w, d, h)
    if yaw or rx or ry:
        obj.rotation_euler = (rx, ry, yaw)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    r = min(r, min(w, d, h) * 0.24)
    if r > 0.0005:
        mod = obj.modifiers.new('Edge', 'BEVEL')
        mod.width = r
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if yaw or rx or ry:
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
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

# footprints (X=u, Y=v) from compiled artifact 678c5960..., converted from EN
# relative to anchor (611738.654, 6677562.225) and cross-checked against the
# task list to <=0.02 m. Closed ring duplicates dropped.
# 2026-12-14: the south-east metal-clad annex (u31.36..35.81, v-9.50..-13.91) was
# removed in the 2025 renovation (user instruction); the old map/OSM footprint still had it.
FOOT_S = [(-15.49, -9.13), (-1.25, -9.11), (-1.25, -3.80), (7.85, -3.79), (7.86, 10.39), (37.59, 10.43),
          (37.56, -9.50), (3.78, -9.53),
          (3.75, -31.16), (0.66, -31.16), (0.65, -35.20), (-15.53, -35.22)]
FOOT_N = [(-15.49, -9.13), (-15.49, -4.79), (-24.33, -4.80), (-24.31, 10.35), (7.86, 10.39), (7.85, -3.79),
          (-1.25, -3.80), (-1.25, -9.11)]

def signed_area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2

def prism(name, pts_in, z0, z1, mat, scale=1.0, group='Walls'):
    pts = list(pts_in)
    if signed_area(pts) < 0:
        pts = pts[::-1]
    if scale != 1.0:
        cxm = sum(p[0] for p in pts) / len(pts); cym = sum(p[1] for p in pts) / len(pts)
        pts = [(cxm + (x - cxm) * scale, cym + (y - cym) * scale) for x, y in pts]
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

# --- massing: two wings z0..4.31 + parapet to 5.16 + roof deck (DOM-DTM p50 kept) ---
for nm, fp in (('Kiwi_wingS', FOOT_S), ('Kiwi_wingN', FOOT_N)):
    wall = prism(nm, fp, 0.0, 4.31, charcoal)
    if nm == 'Kiwi_wingS':
        # 2026-12-14: hollow the shop front behind the glass (the prism is a solid block,
        # so glass could never read transparent). Cutter u4.0..35.0, v-9.9..-4.5, z0.3..3.3.
        bpy.ops.mesh.primitive_cube_add(size=1, location=(19.5, -7.2, 1.8))
        cut = bpy.context.object
        cut.dimensions = (31.0, 5.4, 3.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        mod = wall.modifiers.new('FrontOpening', 'BOOLEAN')
        mod.operation = 'DIFFERENCE'; mod.object = cut; mod.solver = 'EXACT'
        bpy.context.view_layer.objects.active = wall
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cut, do_unlink=True)
    prism(nm + '_parapet', fp, 4.31, 5.16, darkm, scale=1.004, group='Roof')
    prism(nm + '_roofdeck', fp, 4.27, 4.35, roofm, scale=0.985, group='Roof')
# 6 roof units: positions converted EN->(u,v) from old GLB bounds
# (X_glb = E_rel, Z_glb = -N_rel; centre + EN-bbox rotated into u/v, documented in doc)
for i, (cx, cy, w, d, h) in enumerate((
        (-6.82, 2.38, 5.81, 5.12, 1.01), (-7.34, -2.58, 1.65, 1.65, 1.44),
        (-4.87, -5.75, 4.96, 4.62, 1.49), (-7.78, -11.56, 2.05, 2.32, 0.92),
        (0.15, -24.82, 1.65, 1.65, 1.10), (0.91, -29.02, 1.65, 1.65, 0.99))):
    collect('Roof', box(f'RoofUnit_{i}', cx, cy, 4.31 + h / 2, w, d, h, roofvent, 0.02))

# --- facade seams: horizontal + vertical thin dark strips (photo: panel joints) ---
def seam_h_front(z, u0=3.8, u1=37.6):
    collect('Shopfront', box('Kiwi_seam_h', (u0 + u1) / 2, -9.54, z, u1 - u0, .03, .035, darkm, 0.001))
def seam_h_east(z, v0=-9.5, v1=10.4):
    collect('Shopfront', box('Kiwi_seam_h_e', 37.64, (v0 + v1) / 2, z, .03, v1 - v0, .035, darkm, 0.001))
for z in (3.58, 3.96):
    seam_h_front(z); seam_h_east(z)
u = 5.2
while u < 37.4:   # vertical fascia joints front
    collect('Shopfront', box('Kiwi_seam_v', u, -9.535, 3.80, .035, .03, 1.0, darkm, 0.001))
    u += 2.25
v = -8.2
while v < 10.2:   # vertical fascia joints east
    collect('Shopfront', box('Kiwi_seam_v_e', 37.635, v, 3.80, .03, .035, 1.0, darkm, 0.001))
    v += 2.25

# --- timber band under fascia (front + east return), slat seams ---
collect('Timber', box('Kiwi_timber_band_F', 20.75, -9.60, 3.02, 33.8, .16, .52, timber, 0.008))
collect('Timber', box('Kiwi_timber_band_E', 37.68, 0.45, 3.02, .16, 19.9, .52, timber, 0.008))
sx = 4.4
while sx < 37.2:
    collect('Seams', box('Kiwi_timber_slat', sx, -9.695, 3.02, .025, .015, .50, darkm, 0.0005))
    sx += 0.38
sv = -9.0
while sv < 10.2:
    collect('Seams', box('Kiwi_timber_slat_e', 37.765, sv, 3.02, .015, .025, .50, darkm, 0.0005))
    sv += 0.38
# black layered canopy ledges above glass (front + east over side glass)
for (z, hh, proud) in ((2.66, .15, .30), (2.86, .11, .22)):
    collect('Shopfront', box('Kiwi_canopy_F', 20.7, -9.5 - proud / 2 - .02, z, 33.6, proud, hh, darkm, 0.005))
    collect('Shopfront', box('Kiwi_canopy_E', 37.6 + proud / 2 + .02, -6.4, z, proud, 6.4, hh, darkm, 0.005))
# floodlight fixtures on fascia [Finn: one at west fascia; second east is anslag]
for fx in (9.0, 33.5):
    collect('Shopfront', box('Kiwi_flood_arm', fx, -9.66, 4.02, .06, .22, .06, darkm, 0.004))
    collect('Shopfront', box('Kiwi_flood_head', fx, -9.80, 3.96, .30, .10, .13, darkm, 0.008, 0.0, 0.5))

# --- solid timber section + poster west of entrance glass (SV pano; old GLB pos u~15.1) ---
collect('Timber', box('Kiwi_timber_solid_F', 15.0, -9.59, 1.83, 5.4, .18, 3.05, timber, 0.01))
sx = 12.7
while sx < 17.5:
    collect('Seams', box('Kiwi_timber_solid_slat', sx, -9.695, 1.83, .03, .015, 2.95, darkm, 0.0005))
    sx += 0.38
# green corner post at the timber section's east corner (old GLB Green_pillar uv 17.9,-9.72)
collect('Shopfront', box('Kiwi_green_pillar', 17.95, -9.62, 2.15, .30, .24, 4.30, greenacc, 0.01))
# abstract poster on the timber section: green field + white down-arrow + white field (no logo)
collect('Shopfront', box('Kiwi_poster_timber_bg', 15.0, -9.71, 1.85, 2.3, .04, 2.7, greenacc, 0.004))
collect('Shopfront', box('Kiwi_poster_timber_w', 15.0, -9.74, 1.05, 2.0, .03, 1.1, signw, 0.002))
def arrow_down(cx, cy, zc, w, h, mat, face='S'):
    # downward arrow in a vertical plane facing -Y (front) : shaft + triangular head prism
    collect('Shopfront', box('Kiwi_arrow_shaft', cx, cy, zc + h * .18, w * .45, .035, h * .55, mat, 0.002))
    if face == 'S':
        verts = [(cx - w / 2, cy - .018, zc - h * .38), (cx + w / 2, cy - .018, zc - h * .38), (cx, cy - .018, zc + h * .02),
                 (cx - w / 2, cy + .018, zc - h * .38), (cx + w / 2, cy + .018, zc - h * .38), (cx, cy + .018, zc + h * .02)]
    else:
        verts = [(cx - .018, cy - w / 2, zc - h * .38), (cx - .018, cy + w / 2, zc - h * .38), (cx - .018, cy, zc + h * .02),
                 (cx + .018, cy - w / 2, zc - h * .38), (cx + .018, cy + w / 2, zc - h * .38), (cx + .018, cy, zc + h * .02)]
    # head points UP in verts above (tip at top z) -> flip: rebuild with tip down
    tip_z = zc - h * .52; base_z = zc - h * .05
    if face == 'S':
        verts = [(cx - w / 2, cy - .018, base_z), (cx + w / 2, cy - .018, base_z), (cx, cy - .018, tip_z),
                 (cx - w / 2, cy + .018, base_z), (cx + w / 2, cy + .018, base_z), (cx, cy + .018, tip_z)]
    else:
        verts = [(cx - .018, cy - w / 2, base_z), (cx - .018, cy + w / 2, base_z), (cx - .018, cy, tip_z),
                 (cx + .018, cy - w / 2, base_z), (cx + .018, cy + w / 2, base_z), (cx + .018, cy, tip_z)]
    faces = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    mesh = bpy.data.meshes.new('Kiwi_arrow_head')
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new('Kiwi_arrow_head', mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    ensure_uv(obj)
    collect('Shopfront', obj)
arrow_down(15.0, -9.76, 2.85, 1.05, 1.15, signw, 'S')

# --- glass front: THIN boxes (<=0.08) named Storefront_glass, sprosser cc1.55 split later ---
GLASS_ZC, GLASS_H = 1.80, 3.00   # z 0.30..3.30
def glass_front(u0, u1, y=-9.58):
    collect('Storefront_glass', box('Storefront_glass', (u0 + u1) / 2, y, GLASS_ZC, u1 - u0, .06, GLASS_H, glassd, 0.002))
    collect('Shopfront', box('Kiwi_kick_green', (u0 + u1) / 2, y - .01, .15, u1 - u0, .07, .30, greenacc, 0.002))
    collect('Shopfront', box('Kiwi_transom', (u0 + u1) / 2, y - .02, 2.33, u1 - u0, .08, .10, darkm, 0.002))
    x = u0 + 1.55
    while x < u1 - .3:
        collect('Shopfront', box('Kiwi_mullion', x, y - .02, GLASS_ZC, .09, .09, GLASS_H, darkm, 0.002))
        x += 1.55
glass_front(4.2, 12.3)      # west glass west of timber section [Finn left bays]
glass_front(18.2, 22.1)     # between green pillar and west poster bay
glass_front(22.1, 23.7)     # west poster bay (panel outside)
glass_front(27.5, 29.1)     # east poster bay
glass_front(29.1, 34.8)     # east glass to corner post
# dark corner post at SE corner (front/east junction) + east side glass
collect('Shopfront', box('Kiwi_corner_post_SE', 35.15, -9.58, 1.80, .65, .20, 3.30, darkm, 0.01))
collect('Shopfront', box('Kiwi_corner_post_SE_e', 37.66, -9.75, 1.80, .20, .55, 3.30, darkm, 0.01))
collect('Storefront_glass', box('Storefront_glass', 37.63, -6.45, GLASS_ZC, .06, 6.1, GLASS_H, glassd, 0.002))
collect('Shopfront', box('Kiwi_kick_green_e', 37.64, -6.45, .15, .07, 6.1, .30, greenacc, 0.002))
collect('Shopfront', box('Kiwi_transom_e', 37.65, -6.45, 2.33, .08, 6.1, .10, darkm, 0.002))
vv = -7.9
while vv < -3.6:
    collect('Shopfront', box('Kiwi_mullion_e', 37.65, vv, GLASS_ZC, .09, .09, GLASS_H, darkm, 0.002))
    vv += 1.55
# dark panel inserts between glass groups (Finn: dark panel west of entrance glass)
collect('Shopfront', box('Kiwi_dark_panel', 23.0, -9.60, 1.80, .10, .12, 3.0, darkm, 0.004))  # narrow post at poster bay edge (detail)

# poster panels on poster-glass bays, INSIDE the glass (EUB-2: posters behind glass
# both sides of doors; abstract: white field, green header+arrow, price blocks)
def poster_panel(cx, kind='F'):
    if kind == 'F':
        collect('Shopfront', box('Kiwi_poster_panel', cx, -9.50, 1.82, 1.15, .035, 2.45, signw, 0.002))
        collect('Shopfront', box('Kiwi_poster_head', cx, -9.53, 2.78, 1.15, .02, .55, greenacc, 0.002))
        arrow_down(cx, -9.535, 2.80, .78, .70, signw, 'S')
        for i, zz in enumerate((2.05, 1.65, 1.25)):
            collect('Shopfront', box('Kiwi_poster_row', cx + .28, -9.535, zz, .55, .02, .30, greenacc if i % 2 == 0 else darkm, 0.002))
            collect('Shopfront', box('Kiwi_poster_row2', cx - .32, -9.535, zz, .38, .02, .26, intback, 0.002))
    else:
        pass
poster_panel(22.9); poster_panel(28.3)

# frosted dot rows (2 heights) on entrance glass + doors + side glass near corner
def dot_rows_front(u0, u1, y):
    for zz in (0.95, 1.32):
        x = u0 + .12
        while x < u1:
            collect('Shopfront', cyl('Kiwi_frost_dot', x, y, zz, .075, .014, dotwhite, 12, rot=(math.pi / 2, 0, 0)))
            x += .24
dot_rows_front(18.4, 23.6, -9.63); dot_rows_front(27.6, 30.8, -9.63)
vv = -9.2
while vv < -3.8:
    for zz in (0.95, 1.32):
        collect('Shopfront', cyl('Kiwi_frost_dot_e', 37.675, vv, zz, .075, .014, dotwhite, 12, rot=(0, math.pi / 2, 0)))
    vv += .24

# --- entrance: proud portal frame + sliding doors flush with glass front ---
# (prism wall face at v=-9.5 is solid; a true recess behind it would be occluded,
#  so the recess is modelled as a dark portal frame proud of the glass line with
#  lighter door glass -- photo reads as recessed dark entrance bay, EUB-2.)
for jx in (23.85, 27.35):
    collect('Shopfront', box('Kiwi_entrance_jamb', jx, -9.45, 1.45, .16, .30, 2.90, darkm, 0.005))
collect('Shopfront', box('Kiwi_entrance_head', 25.6, -9.45, 2.80, 3.5, .30, .55, darkm, 0.01))
collect('Ground', box('Kiwi_entrance_step', 25.6, -10.0, .12, 3.4, 1.5, .24, concrete, 0.005))
for dx in (-.58, .58):
    collect('Entrance_door_glass', box('Entrance_door_glass', 25.6 + dx, -9.42, 1.42, 1.10, .05, 2.35, glassdoor, 0.002))
    collect('Shopfront', box('Kiwi_door_stile', 25.6 + dx * 1.78, -9.475, 1.42, .09, .06, 2.35, darkm, 0.002))
    collect('Shopfront', box('Kiwi_door_rail', 25.6 + dx, -9.475, .45, 1.10, .06, .18, darkm, 0.002))
collect('Shopfront', cyl('Kiwi_door_handle', 25.22, -9.52, 1.25, .016, .55, galv, 8))
collect('Shopfront', cyl('Kiwi_door_handle', 25.98, -9.52, 1.25, .016, .55, galv, 8))
dot_rows_front(24.6, 26.6, -9.46)

# --- sign text geometry (Blender text; no PNG/logo). Basis R=reading, U=up, N=face-out ---
def text_face(body, size, mat, loc, R, U, N, name='Kiwi_text'):
    bpy.ops.object.text_add(location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.data.body = body
    obj.data.size = size
    obj.data.align_x = 'CENTER'
    obj.data.align_y = 'CENTER'
    obj.data.extrude = 0.02
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    obj.data.materials.append(mat)
    ensure_uv(obj)
    m = Matrix(((R.x, U.x, N.x), (R.y, U.y, N.y), (R.z, U.z, N.z)))
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = m.to_quaternion()
    obj.location = loc
    return collect('Signs', obj)
def text_south(body, size, mat, loc):  # face -Y (front): R=+X U=+Z N=-Y
    return text_face(body, size, mat, loc, Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)))
def text_east(body, size, mat, loc):   # face +X (east end): R=+Y U=+Z N=+X
    return text_face(body, size, mat, loc, Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0)))
def text_west(body, size, mat, loc):   # face -X (west wall): R=-Y U=+Z N=-X
    return text_face(body, size, mat, loc, Vector((0, -1, 0)), Vector((0, 0, 1)), Vector((-1, 0, 0)))
def text_north(body, size, mat, loc):  # face +Y (rear): R=-X U=+Z N=+Y
    return text_face(body, size, mat, loc, Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0)))

# channel letters directly on the charcoal fascia (photo; no backing plate).
# Blender text size ~1.35x cap height: size 0.78 -> cap ~0.56 m (contract cap 0.55-0.65).
text_south('KIWI', 0.78, signgrn, (20.3, -9.58, 3.86))
text_south('mini\npris', 0.40, signgrey, (23.30, -9.58, 3.86))
text_south('7-23', 0.66, signgrn, (26.30, -9.58, 3.86))
text_east('KIWI', 0.68, signgrn, (37.68, -5.2, 3.86))
text_east('mini\npris', 0.32, signgrey, (37.68, -2.3, 3.86))
text_west('TEIE-GAARDEN', 0.40, goldm, (-15.62, -17.5, 3.92))   # sans geometry; gold serif in photo [anslag]

# --- windows + doors on side/rear walls (old GLB uv positions kept) ---
def window(cx, cy, zc, yaw, w=0.95, h=1.05, nx=0.0, ny=0.0):
    collect('Window_s', box('Kiwi_win_frame', cx, cy, zc, w + .14, .07, h + .14, framew, 0.004, yaw))
    collect('Window_s', box('Kiwi_win_glass', cx + nx * .035, cy + ny * .035, zc, w, .09, h, glassw, 0.002, yaw))
def door(cx, cy, zc, yaw, w=0.95, h=2.15, mat=None, nx=0.0, ny=0.0):
    collect('Exterior', box('Kiwi_door', cx, cy, zc, w, .08, h, mat or darkm, 0.006, yaw))
    collect('Exterior', box('Kiwi_door_head', cx, cy, zc + h / 2 + .06, w + .12, .10, .12, darkm, 0.004, yaw))
    collect('Exterior', cyl('Kiwi_door_handle', cx + nx * .10, cy + ny * .10, 1.05, .016, .5, galv, 8))
# north rear wall v=+10.4: personnel doors (old uv) + windows NE (old uv) + [anslag] delivery
for ux in (28.67, 21.24, -6.61):
    door(ux, 10.48, 1.08, 0.0, nx=0, ny=1)
    collect('Exterior', box('Kiwi_door_step_N', ux, 10.85, .11, 1.3, .6, .22, concrete, 0.004))
for ux, wz in ((26.29, 1.95), (16.18, 1.95), (6.0, 1.95), (-14.0, 1.95)):
    window(ux, 10.48, wz, 0.0, nx=0, ny=1)
# delivery roller door [anslag] north-east rear + dock + dumpsters
collect('Delivery', box('Kiwi_delivery_door', 20.5, 10.50, 1.65, 3.2, .12, 3.0, galv, 0.01))
for i in range(7):
    collect('Delivery', box('Kiwi_delivery_slat', 20.5, 10.58, .45 + i * .42, 3.2, .04, .06, darkm, 0.001))
collect('Delivery', box('Kiwi_delivery_dock', 20.5, 11.25, .55, 3.6, 1.3, 1.1, concrete, 0.01))
for dx in (17.6, 23.4):
    collect('Delivery', box('Kiwi_dumpster', dx, 12.2, 1.03, 2.1, 1.0, 1.15, dumpster, 0.02))
    collect('Delivery', box('Kiwi_dumpster_lid', dx, 12.2, 1.65, 2.14, 1.04, .08, darkm, 0.01))
    collect('Delivery', box('Kiwi_dock_pallet', dx + .4, 11.3, .75, 1.1, .9, .5, timber, 0.01))
# east end wall windows (old uv v=-2.53, 3.45) face +X
for vz in (-2.53, 3.45):
    window(37.68, vz, 1.85, math.pi / 2, w=.85, h=.95, nx=1, ny=0)
# west wall south wing windows facing -X (old uv v=-25.31, -29.48) + 2 on north wing west [anslag]
for vz, wzc in ((-25.31, 1.62), (-29.48, 1.62)):
    window(-15.58, vz, wzc, math.pi / 2, w=.85, h=1.0, nx=-1, ny=0)
for vz in (0.5, 6.0):
    window(-24.40, vz, 1.85, math.pi / 2, w=1.1, h=1.1, nx=-1, ny=0)
# north wing south wall: alcove door (old uv -19.91,-4.86) facing -Y + canopy/step/light
door(-19.91, -4.88, 1.26, 0.0, w=1.0, h=2.17, ny=-1)
collect('Exterior', box('Kiwi_alcove_canopy', -19.9, -5.35, 2.58, 2.1, 1.1, .14, darkm, 0.006))
collect('Exterior', box('Kiwi_alcove_step', -19.9, -5.35, .09, 2.0, 1.0, .18, concrete, 0.004))
collect('Exterior', box('Kiwi_alcove_light', -19.15, -4.95, 2.28, .18, .08, .16, intlight, 0.004))
# SW wing south face: timber cladding section + personnel door (old uv: timber centre -10.5, door -4.03)
collect('Timber', box('Kiwi_timber_SW_south', -10.9, -35.30, 1.80, 8.6, .16, 3.0, timber, 0.01))
sx = -14.8
while sx < -6.8:
    collect('Seams', box('Kiwi_timber_SW_slat', sx, -35.39, 1.80, .03, .015, 2.95, darkm, 0.0005))
    sx += 0.38
door(-4.03, -35.32, 1.11, 0.0, w=0.9, h=2.2, ny=-1)
collect('Exterior', box('Kiwi_doorSW_step', -4.03, -35.75, .08, 1.7, .7, .16, concrete, 0.004))
# SW wing east wall (u=3.75 neck, faces +X): roller shutter + timber doors + personnel door [SV h40]
collect('Exterior', box('Kiwi_wing_roller', 3.84, -28.5, 1.60, .12, 3.2, 2.9, galv, 0.01))
for i in range(7):
    collect('Exterior', box('Kiwi_wing_roller_slat', 3.92, -28.5, .45 + i * .40, .04, 3.2, .06, darkm, 0.001))
for dv in (-20.9, -19.9):
    collect('Timber', box('Kiwi_wing_timber_door', 3.84, dv, 1.25, .10, .92, 2.3, timber, 0.008))
    collect('Exterior', cyl('Kiwi_wing_tdoor_handle', 3.95, dv + (0.36 if dv < -20 else -0.36), 1.1, .016, .5, galv, 8))
door(3.84, -13.8, 1.08, math.pi / 2, w=0.95, h=2.15, nx=1)
collect('Exterior', box('Kiwi_wing_door_canopy', 4.05, -13.8, 2.45, .7, 1.5, .12, darkm, 0.006))
# panel seams on the wing east wall (SV h40: horizontally lined dark cladding)
for sz in (2.05, 3.30):
    collect('Seams', box('Kiwi_wing_seam_h', 3.79, -20.3, sz, .03, 21.6, .035, darkm, 0.001))
sdy = -30.2
while sdy < -10.5:
    collect('Seams', box('Kiwi_wing_seam_v', 3.79, sdy, 2.15, .03, .035, 4.3, darkm, 0.001))
    sdy += 2.2
# west waste containers (old GLB uv -16.99,-15.13) [old position retained, no photo]
for wzv in (-13.6, -16.2):
    collect('Exterior', box('Kiwi_waste_container', -16.9, wzv, .80, 1.1, 2.3, 1.36, containerm, 0.02))
    collect('Exterior', box('Kiwi_waste_lid', -16.9, wzv, 1.53, 1.16, 2.38, .10, darkm, 0.01))

# --- shallow interior shell (behind glass; viewer dress covers anyway) ---
# 2026-12-14: extended across the whole opened shop front (see boolean above)
INT_U0, INT_U1 = 4.3, 34.7
INT_UC, INT_W = (INT_U0 + INT_U1) / 2, INT_U1 - INT_U0
collect('Interior', box('Kiwi_interior_floor', INT_UC, -6.9, .29, INT_W, 5.0, .06, intfloor, 0.002))
collect('Interior', box('Kiwi_interior_backwall', INT_UC, -4.42, 1.83, INT_W, .12, 3.05, intback, 0.004))
collect('Interior', box('Kiwi_interior_ceilstrip', INT_UC, -6.9, 3.20, INT_W - .2, 4.8, .06, intlight, 0.002))
collect('Interior', box('Kiwi_interior_glowstrip', INT_UC, -4.50, 2.85, INT_W - .4, .06, .35, intlight, 0.002))
for jx in (INT_U0 + .2, 15.0, 24.33, INT_U1 - .2):
    collect('Interior', box('Kiwi_interior_jamb', jx, -6.2, 1.83, .22, 6.4, 3.05, intback, 0.004))
for sxc in (7.0, 10.6, 14.2, 20.6, 24.33, 28.0, 31.6):
    for px in (-1.55, 1.55):
        collect('Interior', box('Kiwi_shelf_side', sxc + px, -7.4, 1.05, .06, 1.1, 1.55, shelfm, 0.002))
    for bz in (0.55, 1.05, 1.55):
        collect('Interior', box('Kiwi_shelf_board', sxc, -7.4, bz, 3.2, 1.1, .05, shelfm, 0.002))
# two HC window signs in Finn front photo: WHITE field, blue pictogram, on the glass [anslag position]
for _hcu in (8.0, 19.5):
    collect('Interior', box('Kiwi_hc_window_sign', _hcu, -9.47, 1.55, .46, .03, .46, signw, 0.002))
    collect('Interior', cyl('Kiwi_hc_window_wheel', _hcu - .04, -9.50, 1.48, .13, .012, bluep, 16, rot=(math.pi / 2, 0, 0)))
    collect('Interior', cyl('Kiwi_hc_window_hub', _hcu - .04, -9.50, 1.48, .08, .014, signw, 16, rot=(math.pi / 2, 0, 0)))
    collect('Interior', box('Kiwi_hc_window_body', _hcu + .02, -9.50, 1.60, .06, .012, .30, bluep, 0.001))
    collect('Interior', box('Kiwi_hc_window_seat', _hcu + .05, -9.50, 1.52, .18, .012, .06, bluep, 0.001))
    collect('Interior', box('Kiwi_hc_window_head', _hcu - .10, -9.50, 1.73, .08, .012, .08, bluep, 0.001))

# --- handrail along front glass (galv tube on posts; gap at entrance path) ---
def handrail_h(u0, u1, y):
    ln = u1 - u0
    collect('Exterior', cyl('Kiwi_rail_top', (u0 + u1) / 2, y, .98, .030, ln, galv, 10, rot=(0, math.pi / 2, 0)))
    collect('Exterior', cyl('Kiwi_rail_mid', (u0 + u1) / 2, y, .58, .020, ln, galv, 10, rot=(0, math.pi / 2, 0)))
    x = u0 + .3
    while x < u1:
        collect('Exterior', cyl('Kiwi_rail_post', x, y, .60, .024, .76, galv, 10))
        x += 2.2
handrail_h(4.6, 22.6, -11.05)
handrail_h(28.6, 34.6, -11.05)
collect('Exterior', cyl('Kiwi_rail_e_top', 39.05, -6.45, .98, .030, 5.8, galv, 10, rot=(math.pi / 2, 0, 0)))
collect('Exterior', cyl('Kiwi_rail_e_mid', 39.05, -6.45, .58, .020, 5.8, galv, 10, rot=(math.pi / 2, 0, 0)))
for vv in (-9.1, -6.9, -4.7, -3.9):
    collect('Exterior', cyl('Kiwi_rail_e_post', 39.05, vv, .60, .024, .76, galv, 10))

# --- entrance dressing: 3 green bins, planter + A-board east, 4 bike hoops [anslag] ---
for (bx, by) in ((23.85, -10.95), (27.75, -10.95), (28.15, -13.35)):
    collect('Exterior', cyl('Kiwi_green_bin', bx, by, .68, .27, .92, greenacc, 18))
    collect('Exterior', cyl('Kiwi_green_bin_lid', bx, by, 1.20, .29, .12, darkm, 18))
collect('Exterior', box('Kiwi_planter_E', 28.9, -11.45, .50, 1.6, .65, .55, greenacc, 0.01))
collect('Exterior', box('Kiwi_planter_top', 28.9, -11.45, .82, 1.52, .58, .18, plantgr, 0.03))
# NOTE savant round-1 QA: a west planter at u22.9 stood inside the HC bay (Finn
# shows only the east planter by the bike) -- removed, HC field kept clear.
# A-board east of door, abstract green/white fields, tilted panels
collect('Exterior', box('Kiwi_aboard_F', 30.35, -12.85, .85, .95, .05, 1.25, signw, 0.008, 0.0, .42))
collect('Exterior', box('Kiwi_aboard_F_grn', 30.35, -13.06, 1.18, .95, .02, .45, greenacc, 0.002, 0.0, .42))
collect('Exterior', box('Kiwi_aboard_B', 30.35, -12.45, .85, .95, .05, 1.25, signw, 0.008, 0.0, -.42))
collect('Exterior', box('Kiwi_aboard_foot', 30.35, -12.65, .26, .95, .5, .05, galv, 0.004))
for i in range(4):
    bx = 30.2 + i * 1.1
    for dy in (-.28, .28):
        collect('Exterior', cyl('Kiwi_bike_leg', bx, -12.35 + dy, .58, .024, .72, darkm, 10))
    collect('Exterior', cyl('Kiwi_bike_top', bx, -12.35, .94, .024, .62, darkm, 10, rot=(math.pi / 2, 0, 0)))

# --- parking plate (single asphalt prism; no OSM lot polygon at KIWI -> GLB plate is correct) ---
# East edge clipped 2026-12-13 against registered OSM footway 282279475 (runs (52.7,0.9)-(52.0,-13.6)-(49.8,-30.7);
# 1.5 m verge kept west of its centreline) -- the old plate covered the public footway.
PLATE = [(-17.5, -8.0), (38.5, -8.0), (50.6, -12.0), (48.8, -27.0), (11.0, -27.0), (11.0, -36.8), (-16.8, -36.8)]
# plate top +0.22 (DTM forecourt +0.21 p95), bottom -0.45
prism('Kiwi_parking_plate', PLATE, -0.45, 0.22, asphaltm, group='Ground')
MT = 0.235  # marking top
def paint(x, y, w, d, mat=parkwhite, zoff=0.0):
    collect('Ground', box('Kiwi_paint', x, y, MT + zoff, w, d, .012, mat, 0))
# facade row: head line + separators cc2.6 depth5.0 (skip entrance walkway bay)
paint(10.5, -14.6, 55.0, .13)
paint(45.2, -14.6, 10.2, .13)   # clipped to the OSM-footway-corrected east plate edge
x = -16.2
while x < 38.3:
    if not (24.4 < x < 27.4):
        paint(x, -12.1, .13, 5.0)
    x += 2.6
x = 39.5
while x < 48.4:
    if not (43.5 < x < 48.5):   # trehus island gap
        paint(x, -13.3, .13, 5.0)
    x += 2.6
# south row head + separators; aisle dashes
paint(10.5, -24.9, 55.0, .13)
x = -16.2
while x < 48.4:
    if not (24.4 < x < 27.4):
        paint(x, -22.4, .13, 5.0)
    x += 2.6
for i in range(12):
    paint(-15.0 + i * 5.4, -17.2, 2.2, .14)
# wing strip bays east of SW wing: head line + separators (skip roller drop zone + P island)
paint(10.8, -23.5, .13, 23.0)
vv = -34.5
while vv < -12.5:
    if not (-30.5 < vv < -26.5) and not (-21.5 < vv < -18.5):
        paint(8.6, vv, 4.4, .13)
    vv += 2.6
# HC bay in facade row just west of entrance (Finn: painted HC foran inngang)
paint(22.95, -10.05, 2.9, .13); paint(22.95, -14.45, 2.9, .13)
paint(21.55, -12.25, .13, 4.4); paint(24.35, -12.25, .13, 4.4)
# HC wheelchair symbol painted WHITE directly on asphalt (Finn 16; no blue field there)
_hx, _hy = 22.95, -12.28
collect('Ground', cyl('Kiwi_hc_wheel', _hx - .12, _hy - .15, MT + .012, .34, .012, signw, 18))
collect('Ground', cyl('Kiwi_hc_wheel_hub', _hx - .12, _hy - .15, MT + .013, .24, .014, asphaltm, 18))
paint(_hx - .20, _hy + .08, .12, .55, signw, zoff=.008)   # back
paint(_hx - .02, _hy - .07, .36, .12, signw, zoff=.008)   # seat
paint(_hx + .12, _hy - .22, .12, .30, signw, zoff=.008)   # leg rest
paint(_hx - .15, _hy + .42, .14, .14, signw, zoff=.008)   # head
# P-sign island by SW wing (SV h40): kerb pad + pole + "P" plate + MAX 1 TIME sub-plate
collect('Ground', box('Kiwi_psign_island', 10.6, -20.0, .31, 3.0, 2.2, .18, concrete, 0.01))
collect('Exterior', cyl('Kiwi_psign_pole', 10.6, -20.0, 1.55, .035, 2.3, galv, 10))
collect('Signs', box('Kiwi_psign_plate', 10.6, -20.04, 2.28, .66, .05, .88, signw, 0.004))
text_south('P', 0.46, bluep, (10.6, -20.09, 2.48))
collect('Signs', box('Kiwi_psign_sub', 10.6, -20.04, 1.78, .66, .05, .34, signw, 0.004))
text_south('MAX 1 TIME', 0.115, darkm, (10.6, -20.09, 1.78))
# trehus island east-mid on parking [function U]: kerb pad + small timber hut + pitched roof
collect('Ground', box('Kiwi_trehus_pad', 46.0, -19.5, .31, 4.4, 3.6, .18, concrete, 0.01))
collect('Timber', box('Kiwi_trehus_walls', 46.0, -19.5, 1.45, 2.4, 1.9, 2.1, timber, 0.01))
collect('Exterior', box('Kiwi_trehus_door', 46.0, -20.48, 1.30, .8, .06, 1.9, darkm, 0.005))
def roof_prism(cx, cy, z0, w_u, span_v, h_roof, mat, group='Exterior', name='Kiwi_trehus_roof'):
    # triangular prism, ridge along u (X)
    x0, x1 = cx - w_u / 2, cx + w_u / 2
    v0, v1 = cy - span_v / 2, cy + span_v / 2
    verts = [(x0, v0, z0), (x1, v0, z0), (x1, v1, z0), (x0, v1, z0), (x0, cy, z0 + h_roof), (x1, cy, z0 + h_roof)]
    faces = [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    ensure_uv(obj)
    return collect(group, obj)
roof_prism(46.0, -19.5, 2.50, 2.9, 2.4, .85, darkm)
# low stone wall + fence posts/chain along east plate edge; green stripe south
for i in range(5):
    collect('Ground', box('Kiwi_stone_wall', 52.35, -25.2 + i * 3.1, .42, .35, 3.0, .45, stone, 0.015))
    if i < 4:
        collect('Exterior', cyl('Kiwi_fence_post', 51.85, -23.65 + i * 3.1, .80, .035, 1.15, galv, 8))
        collect('Exterior', cyl('Kiwi_fence_chain', 51.85, -22.1 + i * 3.1, 1.15, .016, 3.1, darkm, 8, rot=(math.pi / 2, 0, 0)))
collect('Ground', box('Kiwi_green_stripe_S', 31.5, -27.55, .25, 41.0, .85, .06, grassm, 0))
collect('Ground', box('Kiwi_green_stripe_E', 52.85, -19.5, .25, .85, 15.0, .06, grassm, 0))

# --- sidewalk + kerbs along registered OSM footway 282279475 (footway=sidewalk, source=Bing) ---
sidewalkm = material('SidewalkAsphalt', (0.22, 0.22, 0.21), .0, .92)
kerbm     = material('KerbGranite',    (0.38, 0.38, 0.36), .0, .85)

def polyline_strip(name, pts, width, z0, z1, mat, group='Ground'):
    n = len(pts)
    seg = []
    for i in range(n - 1):
        du = pts[i + 1][0] - pts[i][0]; dv = pts[i + 1][1] - pts[i][1]
        L = math.hypot(du, dv)
        seg.append((-dv / L, du / L, L))
    def normal_at(i):
        if i == 0: return seg[0][:2]
        if i == n - 1: return seg[-1][:2]
        nx = seg[i - 1][0] + seg[i][0]; ny = seg[i - 1][1] + seg[i][1]
        L = math.hypot(nx, ny)
        return seg[i][:2] if L < 1e-6 else (nx / L, ny / L)
    verts = []
    for z in (z0, z1):
        for i, (u, v) in enumerate(pts):
            nx, ny = normal_at(i)
            verts += [(u - nx * width / 2, v - ny * width / 2, z), (u + nx * width / 2, v + ny * width / 2, z)]
    faces = []
    for i in range(n - 1):
        a0, a1, b0, b1 = 2 * i, 2 * i + 1, 2 * (i + 1), 2 * (i + 1) + 1
        o = 2 * n
        faces.append((a0, a1, b1, b0))
        faces.append((o + b0, o + b1, o + a1, o + a0))
        faces.append((a0, b0, o + b0, o + a0))
        faces.append((a1, o + a1, o + b1, b1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    ensure_uv(obj)
    return collect(group, obj)

SIDEWALK = [(52.69, 0.91), (51.97, -13.60), (49.84, -30.66), (49.00, -33.48), (46.88, -36.77)]
polyline_strip('Kiwi_sidewalk_OSM', SIDEWALK, 2.4, -0.45, .245, sidewalkm)
for i in range(len(SIDEWALK) - 1):
    (u0, v0), (u1, v1) = SIDEWALK[i], SIDEWALK[i + 1]
    du, dv = u1 - u0, v1 - v0; L = math.hypot(du, dv); yaw = math.atan2(dv, du)
    nx, ny = -dv / L, du / L
    for side in (-1, 1):
        collect('Ground', box('Kiwi_kerb_OSM', (u0 + u1) / 2 + side * nx * 1.275, (v0 + v1) / 2 + side * ny * 1.275,
                              -0.02, L, .15, .55, kerbm, .003, yaw))

bpy.context.scene.cursor.location = (0, 0, 0)
FINAL_NAMES = {'Storefront_glass': 'Storefront_glass', 'Entrance_door_glass': 'Entrance_door_glass', 'Window_s': 'Window_KIWI'}
for name, objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = FINAL_NAMES.get(name, f'Kiwi_{name}')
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
