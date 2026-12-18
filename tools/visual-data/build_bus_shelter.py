"""Build the Nannestad sykehjem bus shelter in metres (Blender 4.5, background).

Run: blender -b --factory-startup -P tools/visual-data/build_bus_shelter.py -- --overwrite

Source basis (2026-12-13): Google Street View panoramas aug. 2026 on
Preståsvegen (FV1611) at the two OSM/NSR quays 6270/6271, see
docs/bussholdeplass-sykehjemmet.md for pano IDs, camera points and headings.
Observed on both sides: dark frame, barrel-vault roof, full-height glass back
with two pale horizontal bands, glass east end, poster lightbox west end,
seat-only bench, concrete pad behind the cycle path. Dimensions are a
measured-choice estimate (length 4.80 m from pano angular width, ~4.6-4.9 m
range), not a site survey. The separate NVDB sign 512 is NOT part of this
asset: no sign pole stands next to either shelter in the panoramas, and the
viewer renders 512 from NVDB (threeTrafficSignLayer.mjs).

Local axes (Blender Z-up): +X toward the glass end (east in world when the
poster end faces west), +Y toward the back glass, front open toward -Y.
Origin at pad centre, ground level under the pad (z=0). Pad top z=0.12.
The viewer places/rotates the model (traffic.mjs); world yaw is not baked in.
"""
from pathlib import Path
import argparse, math, sys
import bpy

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--overwrite', action='store_true')
parser.add_argument('--blend', type=Path, default=root / 'asset-workspace' / 'Nannestad-Bussholdeplass.blend')
parser.add_argument('--glb', type=Path, default=root / 'apps/world-viewer/public/assets/landmarks/BusShelter.glb')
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

frame   = material('ShelterFrame', (0.035, 0.032, 0.030), .60, .45)   # dark bronze-black steel
roofmat = material('RoofDark',     (0.090, 0.080, 0.070), .30, .50)   # smoked barrel sheet
glass   = material('Glass',        (0.25, 0.32, 0.34),    .0,  .06, .20)
etch    = material('GlassEtch',    (0.55, 0.62, 0.60),    .0,  .35, .85)  # contrast bands 0.9/1.5 m
timber  = material('BenchTimber',  (0.300, 0.150, 0.070), .0,  .70)
timber2 = material('BenchTimber2', (0.260, 0.125, 0.058), .0,  .72)
galv    = material('BoltGalv',     (0.42, 0.45, 0.47),    .85, .40)
concrete= material('PadConcrete',  (0.42, 0.41, 0.39),    .0,  .90)
posterw = material('PosterWhite',  (0.82, 0.81, 0.78),    .0,  .50)
posterr = material('PosterRed',    (0.45, 0.08, 0.06),    .0,  .50)
binmat  = material('BinDark',      (0.040, 0.070, 0.050), .20, .60)

def box(name, x, y, z, w, d, h, mat, r=0.008):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = (w, d, h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    r = min(r, min(w, d, h) * 0.24)
    if r > 0.0005:
        mod = obj.modifiers.new('Edge', 'BEVEL')
        mod.width = r
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj

def cyl(name, x, y, z, radius, depth, mat, verts=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=(x, y, z))
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj

groups = {}
def collect(group, obj):
    groups.setdefault(group, []).append(obj)
    return obj

PAD_Z = 0.12            # pad top above ground origin
L, POST_D = 4.80, 1.50  # post rectangle; length along X, depth along Y
POST_Y = POST_D / 2
TOP = PAD_Z + 2.35      # beam line above pad top

# --- concrete pad (shelter footprint + front apron) ---
collect('Pad', box('Shelter_pad', 0, -0.05, PAD_Z / 2, 5.40, 2.30, PAD_Z, concrete, 0.01))

# --- frame: posts, foot plates, bolts, beams ---
post_x_back = [-L / 2, -L / 6, L / 6, L / 2]
for x in post_x_back:
    collect('Frame', box('Shelter_post_back', x, POST_Y, PAD_Z + 1.175, .07, .07, 2.35, frame))
for x in (-L / 2, L / 2):
    collect('Frame', box('Shelter_post_front', x, -POST_Y, PAD_Z + 1.175, .07, .07, 2.35, frame))
feet = [(x, POST_Y) for x in post_x_back] + [(x, -POST_Y) for x in (-L / 2, L / 2)]
for x, y in feet:
    collect('Frame', box('Shelter_footplate', x, y, PAD_Z + .008, .17, .17, .016, galv, 0.004))
    for dx in (-.06, .06):
        for dy in (-.06, .06):
            collect('Frame', cyl('Shelter_bolt', x + dx, y + dy, PAD_Z + .028, .011, .024, galv, 10))
collect('Frame', box('Shelter_beam_back', 0, POST_Y, TOP - .04, L + .10, .06, .09, frame))
collect('Frame', box('Shelter_beam_front', 0, -POST_Y, TOP - .04, L + .10, .06, .09, frame))
for x in (-L / 2, L / 2):
    collect('Frame', box('Shelter_beam_side', x, 0, TOP - .04, .06, POST_D + .10, .09, frame))
# kick rails along back and glass end
collect('Frame', box('Shelter_kick_back', 0, POST_Y, PAD_Z + .075, L, .03, .15, frame))
collect('Frame', box('Shelter_kick_end', L / 2, 0, PAD_Z + .075, .03, POST_D, .15, frame))

# --- barrel-vault roof: arc across Y, extruded along X, solidified ---
def barrel_roof():
    seg, rise, half = 14, 0.26, POST_D / 2 + 0.22
    verts, faces = [], []
    for x in (-(L / 2 + .15), (L / 2 + .15)):
        for i in range(seg + 1):
            t = -1 + 2 * i / seg                       # -1 front .. +1 back
            y = t * half
            z = TOP + rise * (1 - t * t) + 0.02
            verts.append((x, y, z))
    n = seg + 1
    for i in range(seg):
        faces.append((i, i + 1, n + i + 1, n + i))
    mesh = bpy.data.meshes.new('Shelter_roof')
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new('Shelter_roof', mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(roofmat)
    mod = obj.modifiers.new('Sheet', 'SOLIDIFY')
    mod.thickness = 0.025
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj
collect('Roof', barrel_roof())

# --- back glass: 3 bays between 4 back posts, with two etched bands ---
glass_bot, glass_top = PAD_Z + .15, TOP - .10
glass_h = glass_top - glass_bot
for i in range(3):
    cx = (post_x_back[i] + post_x_back[i + 1]) / 2
    collect('Glass', box('Shelter_glass_back', cx, POST_Y, (glass_bot + glass_top) / 2, L / 3 - .08, .008, glass_h, glass, 0.002))
    for zc in (PAD_Z + .90, PAD_Z + 1.50):     # V123 contrast heights over pad top
        collect('Etch', box('Glass_band', cx, POST_Y - .008, zc, L / 3 - .08, .004, .07, etch, 0.001))
# east end: full-height glass side between back and front post
collect('Glass', box('Shelter_glass_side_E', L / 2, 0, (glass_bot + glass_top) / 2, .008, POST_D - .08, glass_h, glass, 0.002))
for zc in (PAD_Z + .90, PAD_Z + 1.50):
    collect('Etch', box('Glass_band_end', L / 2 - .008, 0, zc, .004, POST_D - .08, .07, etch, 0.001))

# --- west end: poster lightbox (closed panel, poster face to -X) ---
collect('Poster', box('Shelter_poster_frame', -L / 2, 0, PAD_Z + 1.20, .09, POST_D - .04, TOP - PAD_Z - .10, frame))
collect('Poster', box('Shelter_poster_face', -L / 2 - .05, 0, PAD_Z + 1.345, .012, POST_D - .20, 1.42, posterw, 0.002))
collect('Poster', box('Shelter_poster_band', -L / 2 - .052, 0, PAD_Z + .565, .012, POST_D - .20, .36, posterr, 0.002))

# --- bench: seat-only timber slats on steel legs, against back glass ---
for j, y in enumerate((0.285, 0.435, 0.585)):
    collect('Bench', box('Shelter_bench_slat', 0.35, y, PAD_Z + .435, 2.60, .10, .03, timber if j % 2 == 0 else timber2, 0.008))
for x in (-0.55, 1.25):
    collect('Bench', box('Shelter_bench_leg', x, 0.43, PAD_Z + .21, .05, .34, .42, frame))
    collect('Bench', box('Shelter_bench_foot', x, 0.43, PAD_Z + .02, .05, .50, .04, frame))
    collect('Bench', box('Shelter_bench_rail', x, 0.60, PAD_Z + .36, .05, .04, .18, frame))

# --- litter bin at east front corner (NW shelter photo; OSM bin=yes both) ---
collect('Bin', cyl('Shelter_bin', L / 2 + .33, -POST_Y, PAD_Z + .325, .175, .65, binmat, 20))
collect('Bin', cyl('Shelter_bin_rim', L / 2 + .33, -POST_Y, PAD_Z + .665, .185, .03, frame, 20))

# join per group, one origin (cursor at 0,0,0) so every node anchors alike
bpy.context.scene.cursor.location = (0, 0, 0)
for name, objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = f'Shelter_{name}'
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    print(name, 'objects joined:', len(objs), 'dims:', tuple(round(v, 3) for v in obj.dimensions))

bpy.ops.object.select_all(action='DESELECT')
all_objs = [o for o in bpy.context.scene.objects if o.name.startswith('Shelter_')]
xs = [o.dimensions.x for o in all_objs]
print('shelter nodes:', [o.name for o in all_objs])
print('approx extent X:', round(max(o.location.x + o.dimensions.x / 2 for o in all_objs) - min(o.location.x - o.dimensions.x / 2 for o in all_objs), 3))
bpy.ops.wm.save_as_mainfile(filepath=str(args.blend))
bpy.ops.export_scene.gltf(filepath=str(args.glb), export_format='GLB')
print('saved', args.blend)
print('exported', args.glb)
