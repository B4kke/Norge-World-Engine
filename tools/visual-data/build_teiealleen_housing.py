"""Build Teiealleen 8/10/12/14, Nannestad (apartment rows along Teiealleen). Blender 4.5 bg.

Run: blender -b --factory-startup -P tools/visual-data/build_teiealleen_housing.py -- --overwrite
(builds all four; per-building --only N also possible)

Replaces the generic nannestad_b<way>.glb under the existing studies.json keys
(same anchors/datum; only file/sha256/x_axis_en change):
  no. 8  osm:way:617695499  (839 m2, levels=4, bygningsnr 300380677)
  no. 10 osm:way:1006509993 (556 m2, levels=4, bygningsnr 300568264)
  no. 12 osm:way:1006509779 (640 m2, levels=4, bygningsnr 300643647)
  no. 14 osm:way:1006509696 (559 m2, levels=4, bygningsnr 300688497)

Address mapping (savant 2026-12-13, own checks): OSM has no addr tags on the
ways; addr2osm nodes 3123022213 (no.8), 9339581962 (no.10), 3123022210 (no.12)
+ Google place geocodes (no.8 60.2190058,11.0159124; no.10 60.2186762,11.0154726;
no.12 60.2181634,11.0146489; no.14 60.2177687,11.0142089) converted TM->EPSG:25832
and matched against compiled footprints: the four apartment ways in NE->SW
order along the SE side of Teiealleen are 617695499 / 1006509993 / 1006509779 /
1006509696 (offsets +31/-31, +24/-45, +16/-40, -1/-19 m from the address points).
Finn 475524068 (Teiealleen 12) photos confirm no.12 = way 1006509779 character
(light timber, continuous balcony galleries, white gable with black "12" door).

Reference: Google Street View sep 2023, own captures 2026-12-13 (browse MCP):
  no.8  pano fE5ZNwLo123b8DMbs6UV_Q @60.2191377,11.0156525 h140 (dark timber,
       individual white frosted-glass balconies, stepped top floor)
  no.10 pano 96Mkq7b1L0Sge9cuJ_cOVA @60.2187568,11.015162 h140 (same dark family)
  no.12 pano xw6VgEGS2zqIM_8D4dikkw @60.2182162,11.0144704 h140 (light beige
       timber, CONTINUOUS glass-railed galleries) + Finn 475524068 imgs 03/13/18
  no.14 pano i2GlD9C9dOUnTwfEnvJ2Gg @60.2178467,11.013979 h140 (brown timber,
       individual glass balconies, staggered penthouse boxes)
Rear (SE/courtyard) facades: no.12 courtyard from Finn img 03 (continuous
galleries both long faces); no.8/10/14 rear is [anslag] mirrored dressing.
Heights: levels=4 registered; floor heights are [anslag] (GF 3.15 + 2.90x3,
eaves 11.85 + parapet to 12.25) -- artifact height_m=12 is a levels*3 formula.

Local axes per building (Blender Z-up, RIGHT-handed): origin = studies anchor
at z=0 (datum per building in studies.json). +X = u along the building long
axis toward NE (azimuth from its longest footprint edges), +Y = v = u az-90
(toward the street/NW), +Z up. Front (street) facade = max-v side facing +Y.
World yaw NOT baked: viewer rotates via studies.json x_axis_en per building.
"""
from pathlib import Path
import argparse, math, sys
import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--overwrite', action='store_true')
parser.add_argument('--only', type=int, default=0, help='build only this house number (0=all)')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

# (number, way, anchor E,N, datum, u-azimuth deg, style)
BUILDINGS = [
    (8,  'osm:way:617695499',  (611719.906, 6677482.028), 194.4, 38.5, 'dark'),
    (10, 'osm:way:1006509993', (611688.548, 6677439.935), 194.3, 38.8, 'dark'),
    (12, 'osm:way:1006509779', (611642.939, 6677389.190), 194.3, 46.5, 'light'),
    (14, 'osm:way:1006509696', (611602.451, 6677363.850), 194.9, 24.0, 'brown'),
]
# footprints (u,v) rel. anchor, from compiled artifact 678c5960... (EN->uv, verified in doc work)
FOOT = {
8: [(-0.47,12.80),(11.73,12.79),(11.73,12.09),(12.62,12.09),(12.62,11.19),(14.55,11.19),(14.54,13.25),(21.10,13.25),(21.10,9.64),(22.54,9.63),(22.54,6.75),(21.11,6.75),(21.12,-0.06),(22.44,-0.06),(22.45,-2.81),(21.14,-2.81),(21.14,-9.87),(13.71,-9.87),(13.71,-9.39),(-23.85,-9.38),(-23.86,2.57),(-23.54,2.56),(-23.54,5.80),(-19.52,5.80),(-19.53,5.15),(-16.38,5.16),(-16.37,5.77),(-7.88,5.77),(-7.88,5.12),(-4.75,5.13),(-4.74,5.71),(-0.45,5.71)],
10: [(13.30,6.65),(13.30,4.64),(20.87,4.65),(20.90,-7.89),(13.02,-7.90),(13.02,-5.86),(-20.67,-5.89),(-20.67,-7.63),(-26.81,-7.63),(-26.81,-2.29),(-20.96,-2.29),(-20.98,6.62)],
12: [(-20.38,-0.24),(-20.39,7.22),(22.78,7.22),(22.81,-6.85),(-25.23,-6.85),(-25.24,-0.24)],
14: [(-14.01,7.19),(12.58,7.21),(12.59,6.14),(20.12,6.14),(20.14,-5.70),(-16.52,-5.72),(-16.51,-7.41),(-21.90,-7.41),(-21.94,8.20),(-17.83,8.20),(-17.83,9.99),(-14.01,9.99)],
}
GF, FH = 3.15, 2.90          # ground floor height, upper floor height [anslag]
EAVES = GF + 3 * FH          # 11.85
PARAPET = EAVES + 0.40

def build_one(number, way, anchor, datum, azdeg, style):
    blend_path = root / 'asset-workspace' / f'Nannestad-Teiealleen{number}.blend'
    glb_path = root / 'apps/world-viewer/public/assets/landmarks' / f'teiealleen_{number}.glb'
    for target in (blend_path, glb_path):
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

    if style == 'dark':
        clad = material('CladdingDark',   (0.045, 0.041, 0.037), .05, .70)
        seamc = material('CladdingSeam',  (0.065, 0.060, 0.054), .05, .70)
        railmat = material('RailFrost',   (0.76, 0.78, 0.77), .0, .35, .55)   # white frosted balcony glass
    elif style == 'brown':
        clad = material('CladdingBrown',  (0.160, 0.105, 0.065), .0, .68)
        seamc = material('CladdingSeam',  (0.120, 0.078, 0.048), .0, .70)
        railmat = material('GlassRail',   (0.45, 0.52, 0.54), .0, .12, .35)
    else:  # light (no.12)
        clad = material('CladdingLight',  (0.320, 0.250, 0.180), .0, .65)
        seamc = material('CladdingSeam',  (0.250, 0.195, 0.140), .0, .68)
        railmat = material('GlassRail',   (0.50, 0.58, 0.60), .0, .10, .28)
    plaster = material('PlasterLight', (0.60, 0.59, 0.56), .0, .80)
    glassd = material('Glass',          (0.025, 0.035, 0.045), .0, .08, .85)
    glassw = material('GlassDarkWin',   (0.034, 0.048, 0.058), .45, .22)
    darkm  = material('DarkMetal',      (0.021, 0.025, 0.030), .50, .55)
    galv   = material('GalvSteel',      (0.42, 0.45, 0.47), .85, .40)
    roofm  = material('RoofDark',       (0.033, 0.038, 0.044), .0, .90)
    concrete = material('PadConcrete',  (0.42, 0.41, 0.39), .0, .90)
    slabm  = material('BalconySlab',    (0.55, 0.55, 0.52), .0, .80)
    _bandcol = {'dark': (0.085, 0.080, 0.072), 'brown': (0.20, 0.14, 0.09), 'light': (0.42, 0.36, 0.28)}[style]
    bandm  = material('FloorBand',      _bandcol, .0, .75)  # QA round-1: bright bands read too strong on dark facades

    def ensure_uv(obj):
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
        if yaw:
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        return obj

    def cyl(name, x, y, z, radius, depth, mat, verts=12, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=(x, y, z), rotation=rot)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        return obj

    groups = {}
    def collect(group, obj):
        groups.setdefault(group, []).append(obj)
        return obj

    FOOT_PTS = list(FOOT[number])
    def signed_area(pts):
        return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2
    if signed_area(FOOT_PTS) < 0:
        FOOT_PTS = FOOT_PTS[::-1]
    CENT = (sum(p[0] for p in FOOT_PTS) / len(FOOT_PTS), sum(p[1] for p in FOOT_PTS) / len(FOOT_PTS))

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

    # massing: footprint prism to eaves + parapet band + roof deck + apron
    prism(f'Teie{number}_mass', FOOT_PTS, 0.0, EAVES, clad)
    prism(f'Teie{number}_parapet', FOOT_PTS, EAVES, PARAPET, darkm, scale=1.004, group='Roof')
    prism(f'Teie{number}_roofdeck', FOOT_PTS, EAVES - 0.05, EAVES + 0.03, roofm, scale=0.985, group='Roof')
    prism(f'Teie{number}_apron', FOOT_PTS, -0.35, 0.16, concrete, scale=1.045, group='Ground')
    # floor bands (slab edges) as scaled prism ribbons
    for fz in (GF, GF + FH, GF + 2 * FH):
        prism(f'Teie{number}_band', FOOT_PTS, fz - 0.06, fz + 0.06, bandm, scale=1.008, group='Bands')

    def edge_info(p1, p2):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            return None
        nx, ny = -dy / ln, dx / ln
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        if (mx + nx - CENT[0]) ** 2 + (my + ny - CENT[1]) ** 2 < (mx - nx - CENT[0]) ** 2 + (my - ny - CENT[1]) ** 2:
            nx, ny = -nx, -ny
        return ln, (nx, ny), math.atan2(dy, dx), (mx, my)

    def window_on_edge(cx, cy, zc, yaw, nx, ny, w=1.25, h=1.35):
        collect('Windows', box('Teie_win_frame', cx, cy, zc, w + .12, .07, h + .12, darkm, 0.004, yaw))
        collect('Windows', box('Teie_win_glass', cx + nx * .035, cy + ny * .035, zc, w, .09, h, glassw, 0.002, yaw))
    def door_on_edge(cx, cy, zc, yaw, nx, ny, w=1.0, h=2.15, mat=None, tall_glass=False):
        collect('Exterior', box('Teie_door', cx, cy, zc, w, .08, h, mat or darkm, 0.006, yaw))
        if tall_glass:
            collect('Windows', box('Teie_door_glass', cx + nx * .045, cy + ny * .045, zc, w * .72, .05, h * .78, glassw, 0.002, yaw))
        collect('Exterior', cyl('Teie_door_handle', cx + nx * .09, cy + ny * .09, 1.05, .016, .5, galv, 8))

    def balcony_individual(cx, cy, base_z, yaw, nx, ny):
        # slab projecting outward, glass rail front + sides, corner posts, tall door behind
        sx, sy = cx + nx * .78, cy + ny * .78
        collect('Balconies', box('Teie_balcony_slab', sx, sy, base_z - .07, 3.1, 1.5, .14, slabm, 0.004, yaw))
        fx, fy = sx + nx * .72, sy + ny * .72
        ex, ey = math.cos(yaw), math.sin(yaw)
        collect('Balconies', box('Teie_balcony_railF', fx, fy, base_z + .55, 3.1, .04, 1.02, railmat, 0.002, yaw))
        collect('Balconies', box('Teie_balcony_toprail', fx, fy, base_z + 1.08, 3.1, .07, .04, galv, 0.002, yaw))
        for s in (-1, 1):
            ox, oy = ex * s * 1.53, ey * s * 1.53
            collect('Balconies', box('Teie_balcony_railS', sx + ox, sy + oy, base_z + .55, .04, 1.5, 1.02, railmat, 0.002, yaw))
            collect('Balconies', cyl('Teie_balcony_post', sx + ox + nx * .1, sy + oy + ny * .1, base_z + 1.45, .028, 2.9, galv, 8))
        door_on_edge(cx + nx * .05, cy + ny * .05, base_z + 1.08, yaw, nx, ny, w=1.05, h=2.16, tall_glass=True)

    FLOOR_Z = (GF, GF + FH, GF + 2 * FH)  # walking levels of F2..F4 balcony floors
    n_edges = len(FOOT_PTS)
    for i in range(n_edges):
        p1, p2 = FOOT_PTS[i], FOOT_PTS[(i + 1) % n_edges]
        info = edge_info(p1, p2)
        if not info:
            continue
        ln, (nx, ny), yaw, (mx, my) = info
        if ln < 5.0:
            continue
        ux, uy = math.cos(yaw), math.sin(yaw)
        is_long = ln > 11.0
        # vertical cladding seams on long edges (dark/brown styles; light no.12 horizontal via bands)
        if style in ('dark', 'brown') and is_long:
            t = 0.8
            while t < ln - 0.4:
                collect('Seams', box('Teie_clad_seam', p1[0] + ux * t + nx * .015, p1[1] + uy * t + ny * .015, EAVES / 2, .035, .03, EAVES - .1, seamc, 0.001, yaw))
                t += 1.15
        if style == 'light' and not is_long:
            # plaster gable panels on short ends (Finn: white gable with house number)
            collect('Walls', box('Teie_gable_plaster', mx + nx * .03, my + ny * .03, EAVES / 2, ln + .1, .06, EAVES - .2, plaster, 0.004, yaw))
        continuous = (style == 'light' and is_long)
        if continuous:
            for bz in FLOOR_Z:
                # gallery slab + glass rail + top rail along whole edge
                collect('Balconies', box('Teie_gallery_slab', mx + nx * .80, my + ny * .80, bz - .07, ln - .3, 1.55, .14, slabm, 0.004, yaw))
                collect('Balconies', box('Teie_gallery_rail', mx + nx * 1.55, my + ny * 1.55, bz + .55, ln - .3, .04, 1.02, railmat, 0.002, yaw))
                collect('Balconies', box('Teie_gallery_toprail', mx + nx * 1.55, my + ny * 1.55, bz + 1.08, ln - .3, .07, .04, galv, 0.002, yaw))
                t = 1.2
                while t < ln - 0.6:
                    collect('Balconies', cyl('Teie_gallery_post', p1[0] + ux * t + nx * 1.55, p1[1] + uy * t + ny * 1.55, bz + 1.45, .030, 2.9, galv, 8))
                    t += 2.75
            # openings behind gallery: alternating tall doors and windows per floor
            for fi, bz in enumerate(FLOOR_Z + (0.0,)):
                zc = bz + (1.42 if bz else 1.60)
                hh = 2.15 if bz else 1.55
                t = 1.9
                k = 0
                while t < ln - 1.2:
                    cx, cy = p1[0] + ux * t + nx * .06, p1[1] + uy * t + ny * .06
                    if k % 2 == 0:
                        door_on_edge(cx, cy, bz + 1.08, yaw, nx, ny, w=1.0, h=(2.16 if bz else 2.2), tall_glass=True)
                    else:
                        window_on_edge(cx, cy, zc, yaw, nx, ny, w=1.25, h=hh)
                    t += 2.75
                    k += 1
        else:
            # individual balconies (cc 5.5) + windows between; GF terrace doors/windows
            bal_t = []
            t = 3.2
            while t < ln - 2.4:
                bal_t.append(t)
                t += 5.5
            for bz in FLOOR_Z:
                for bt in bal_t:
                    balcony_individual(p1[0] + ux * bt, p1[1] + uy * bt, bz, yaw, nx, ny)
                t = 1.8
                while t < ln - 1.0:
                    if all(abs(t - bt) > 1.9 for bt in bal_t):
                        window_on_edge(p1[0] + ux * t + nx * .06, p1[1] + uy * t + ny * .06, bz + 1.50, yaw, nx, ny)
                    t += 2.75
            # ground floor: door under each balcony axis + windows between
            for bt in bal_t:
                door_on_edge(p1[0] + ux * bt + nx * .05, p1[1] + uy * bt + ny * .05, 1.10, yaw, nx, ny, w=1.0, h=2.2, tall_glass=True)
            t = 1.8
            while t < ln - 1.0:
                if all(abs(t - bt) > 1.9 for bt in bal_t):
                    window_on_edge(p1[0] + ux * t + nx * .06, p1[1] + uy * t + ny * .06, 1.65, yaw, nx, ny, w=1.35, h=1.45)
                t += 2.75
        # gable/short-edge windows. QA round-2: no.12 plaster gables are BLANK in Finn
        # img13 (white wall, door+number only) and centre windows collided with
        # diagonal-face GF doors -- skipped for light style.
        if not is_long and ln > 5.0 and style != 'light':
            for zc in (1.65, GF + 1.50, GF + FH + 1.50, GF + 2 * FH + 1.50):
                window_on_edge(mx + nx * .06, my + ny * .06, zc, yaw, nx, ny, w=1.05, h=1.25)

    # penthouse / roof boxes [anslag from SV stepped top floors] + vents
    us_ = [p[0] for p in FOOT_PTS]; vs_ = [p[1] for p in FOOT_PTS]
    if style in ('dark', 'brown'):
        # QA round-1: first penthouse boxes (9x7 m) read as slabs on the roof; shrunk to low volumes.
        # SV stepped top floors are facade setbacks within the prism massing, not separate roof slabs.
        for (px, py, pw, pd) in ((min(us_) + 5, CENT[1] - 1.5, 6, 4.5), (max(us_) - 5.5, CENT[1] + 1.0, 5.5, 4)):
            collect('Roof', box(f'Teie{number}_penthouse', px, py, EAVES + .55, pw, pd, 1.1, clad, 0.02))
            collect('Roof', box(f'Teie{number}_penthouse_glass', px, py + pd / 2 + .03, EAVES + .62, pw * .75, .05, .8, glassw, 0.002))
    for vx in (min(us_) + 9, (min(us_) + max(us_)) / 2, max(us_) - 9):
        collect('Roof', box(f'Teie{number}_vent', vx, CENT[1], EAVES + .45, 1.3, 1.0, .9, galv, 0.02))

    # main entrance: street-facing (+v) long edge, NE third [anslag pos. except no.12 SW gable]
    def text_face(body, size, mat, loc, R, U, N):
        bpy.ops.object.text_add(location=(0, 0, 0))
        obj = bpy.context.object
        obj.name = f'Teie{number}_text'
        obj.data.body = body
        obj.data.size = size
        obj.data.align_x = 'CENTER'
        obj.data.align_y = 'CENTER'
        obj.data.extrude = 0.015
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.convert(target='MESH')
        obj.data.materials.append(mat)
        ensure_uv(obj)
        m = Matrix(((R.x, U.x, N.x), (R.y, U.y, N.y), (R.z, U.z, N.z)))
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = m.to_quaternion()
        obj.location = loc
        return collect('Signs', obj)

    # find street edge: longest edge whose outward normal has max +v component
    best = None
    for i in range(n_edges):
        p1, p2 = FOOT_PTS[i], FOOT_PTS[(i + 1) % n_edges]
        info = edge_info(p1, p2)
        if not info:
            continue
        ln, (nx, ny), yaw, (mx, my) = info
        score = ny * 2 + ln * 0.01
        if best is None or score > best[0]:
            best = (score, p1, p2, ln, (nx, ny), yaw)
    if style == 'light':
        # entrance on SW gable west face (Finn imgs 03/13): flat face at min-u, face -u.
        # QA round-1: door originally sat on the footprint vertex (CENT[1]) and floated;
        # moved onto the lower west face segment (v centre -3.55), proud of plaster panel.
        gx = min(us_) - 0.12
        gy = -3.55
        door_on_edge(gx, gy, 1.10, math.pi / 2, -1, 0, w=1.15, h=2.2)
        collect('Exterior', box(f'Teie{number}_entrance_canopy', gx - .45, gy, 2.45, .9, 2.0, .12, darkm, 0.006))
        collect('Ground', box(f'Teie{number}_entrance_path', gx - 3.2, gy, .20, 6.2, 2.0, .10, concrete, 0.005))
        Nv = Vector((-1, 0, 0)); Uv = Vector((0, 0, 1))
        # R = U x N gives reading direction for a viewer facing +u (into the wall)
        Rv = Vector((Uv.y * Nv.z - Uv.z * Nv.y, Uv.z * Nv.x - Uv.x * Nv.z, Uv.x * Nv.y - Uv.y * Nv.x))
        text_face(str(number), 0.62, darkm, (gx - .08, gy + 1.35, 1.85), Rv, Uv, Nv)
    else:
        _, p1, p2, ln, (nx, ny), yaw = best
        ux, uy = math.cos(yaw), math.sin(yaw)
        et = ln * 0.72 - 0.8   # NE third [anslag]
        ex, ey = p1[0] + ux * et, p1[1] + uy * et
        door_on_edge(ex + nx * .05, ey + ny * .05, 1.10, yaw, nx, ny, w=1.15, h=2.2)
        collect('Exterior', box(f'Teie{number}_entrance_canopy', ex + nx * .55, ey + ny * .55, 2.45, 2.0, .9, .12, darkm, 0.006, yaw))
        collect('Ground', box(f'Teie{number}_entrance_path', ex + nx * 3.4, ey + ny * 3.4, .20, 2.0, 6.4, .10, concrete, 0.005, yaw))
        Nv = Vector((nx, ny, 0)); Uv = Vector((0, 0, 1))
        Rv = Vector((Uv.y * Nv.z - Uv.z * Nv.y, Uv.z * Nv.x - Uv.x * Nv.z, Uv.x * Nv.y - Uv.y * Nv.x))
        text_face(str(number), 0.55, signw_mat if False else plaster, (ex + nx * .12 + ux * 1.45, ey + ny * .12 + uy * 1.45, 1.90), Rv, Uv, Nv)

    bpy.context.scene.cursor.location = (0, 0, 0)
    for name, objs in groups.items():
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        obj = bpy.context.object
        obj.name = f'Teie{number}_{name}'
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
        print(number, name, 'joined:', len(objs))
    for _o in bpy.data.objects:
        if _o.type == 'MESH':
            ensure_uv(_o)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB')
    print('saved', blend_path)
    print('exported', glb_path)

signw_mat = None
for number, way, anchor, datum, azdeg, style in BUILDINGS:
    if args.only and number != args.only:
        continue
    build_one(number, way, anchor, datum, azdeg, style)
