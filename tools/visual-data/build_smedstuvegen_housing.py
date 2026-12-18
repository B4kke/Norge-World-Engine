"""Build the Smedstuvegen street housing, Nannestad, in Blender 4.5 (headless).

Run from the checkout:
  blender -b --factory-startup -P tools/visual-data/build_smedstuvegen_housing.py -- --overwrite
  blender -b --factory-startup -P tools/visual-data/build_smedstuvegen_housing.py -- --overwrite --only 1006508016

One GLB + one .blend master per building. Spec (footprints, anchors, datum,
heights, style) is engine/world/nannestad/smedstuvegen.json, generated from the
compiled OSM building artifact and Kartverket NHM DOM-DTM (1 m) quantiles.
No world yaw is baked: the viewer rotates via studies.json x_axis_en.

Axes per building (Blender Z-up, right-handed), same convention as the
Teiealleen package: origin = spec anchor at z=0 (datum = NN2000 ground),
+X = u along the spec azimuth (bearing az), +Y = v = az-90, +Z up.
"""
from pathlib import Path
import argparse
import json
import math
import sys

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
SPEC = json.loads((root / 'engine/world/nannestad/smedstuvegen.json').read_text())

parser = argparse.ArgumentParser()
parser.add_argument('--overwrite', action='store_true')
parser.add_argument('--only', default='', help='build only this OSM way id')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

# ---------------------------------------------------------------- style table
# Detail is photo-guided [anslag]; footprints are registered, heights derived.
STYLES = {
    'apt4_flat':    dict(family='apartment', storey=2.95, win_w=1.45, win_h=1.55, win_cc=3.05,
                         sill=0.95, balcony='glass', roof='flat', wall='plaster', accent='timber',
                         band=True, gable_windows=False),
    'apt_gable':    dict(family='apartment', storey=2.85, win_w=1.25, win_h=1.40, win_cc=2.90,
                         sill=0.95, balcony='glass', roof='gable', wall='timber', accent='plaster',
                         band=True, gable_windows=True),
    'apt_flat':     dict(family='apartment', storey=2.85, win_w=1.30, win_h=1.40, win_cc=3.00,
                         sill=0.95, balcony='glass', roof='flat', wall='plaster', accent='timber',
                         band=True, gable_windows=False),
    'terrace_gable':dict(family='terrace', storey=2.75, win_w=1.10, win_h=1.30, win_cc=2.55,
                         sill=0.90, balcony='none', roof='gable', wall='timber', accent='plaster',
                         band=False, gable_windows=False),
    'terrace_flat': dict(family='terrace', storey=2.85, win_w=1.25, win_h=1.40, win_cc=2.70,
                         sill=0.90, balcony='glass', roof='flat', wall='plaster', accent='timber',
                         band=True, gable_windows=False),
    'house_gable':  dict(family='house', storey=2.75, win_w=1.05, win_h=1.30, win_cc=2.60,
                         sill=0.90, balcony='none', roof='gable', wall='plaster', accent='timber',
                         band=False, gable_windows=True),
    'commercial':   dict(family='commercial', storey=3.30, win_w=1.60, win_h=1.60, win_cc=3.20,
                         sill=0.60, balcony='none', roof='flat', wall='plaster', accent='metal',
                         band=False, gable_windows=False),
    'utility':      dict(family='utility', storey=2.60, win_w=1.00, win_h=1.10, win_cc=2.80,
                         sill=1.00, balcony='none', roof='flat', wall='concrete', accent='metal',
                         band=False, gable_windows=False),
}

PALETTE = {
    'plaster':     [(0.56, 0.54, 0.50), (0.62, 0.59, 0.52), (0.52, 0.49, 0.44), (0.60, 0.56, 0.47)],
    'timber':      [(0.30, 0.21, 0.13), (0.20, 0.14, 0.09), (0.35, 0.27, 0.19), (0.16, 0.12, 0.09)],
    'concrete':    [(0.40, 0.40, 0.39), (0.44, 0.43, 0.41)],
    'metal':       [(0.24, 0.25, 0.26)],
}
ROOFS = [(0.075, 0.070, 0.062), (0.10, 0.075, 0.060), (0.055, 0.055, 0.058), (0.13, 0.08, 0.06)]


def seed_of(way):
    h = 0
    for ch in way:
        h = (h * 131 + ord(ch)) & 0xFFFFFFFF
    return h


def convert(x, y, az_deg):
    """EN offset -> local (u,v). +X = bearing az, +Y = az-90 (right-handed)."""
    a = math.radians(az_deg)
    return (x * math.sin(a) + y * math.cos(a), -x * math.cos(a) + y * math.sin(a))


def build_one(b):
    way = b['way']
    style = STYLES[b['style']]
    sd = seed_of(way)
    az = b['az']
    anchor = b['anchor']
    pts = []
    for e, n in b['footprint']:
        u, v = convert(e - anchor[0], n - anchor[1], az)
        pts.append((round(u, 4), round(v, 4)))
    # drop duplicate closing point / collinear duplicates
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-4:
            out.append(p)
    pts = out
    if len(pts) < 3:
        return
    if sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) < 0:
        pts = pts[::-1]
    n_edges = len(pts)
    CENT = (sum(p[0] for p in pts) / n_edges, sum(p[1] for p in pts) / n_edges)
    front = convert(b['front'][0] - anchor[0], b['front'][1] - anchor[1], az)
    EAVE, RIDGE = b['eave'], b['ridge']
    FLOORS = max(1, int(b['floors']))
    if style['roof'] == 'flat':
        FLOORS = max(1, min(5, round(EAVE / 3.0)))
    STOREY = (EAVE - (0.25 if style['roof'] == 'gable' else 0.0)) / FLOORS

    blend_path = root / 'asset-workspace' / f'Nannestad-Smedstuvegen-{way}.blend'
    glb_path = root / 'apps/world-viewer/public/assets/landmarks' / f'smedstuvegen_{way}.glb'
    for target in (blend_path, glb_path):
        if target.exists() and not args.overwrite:
            raise FileExistsError(f'{target} exists; pass --overwrite to replace')

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0

    # ------------------------------------------------------------ materials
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

    def pal(kind, i=0):
        base = PALETTE[kind][(sd + i) % len(PALETTE[kind])]
        f = 0.94 + ((sd >> (3 + i)) & 7) * 0.018
        return tuple(min(1.0, c * f) for c in base)

    wall = material('Wall', pal(style['wall']), .0, .78)
    accent = material('WallAccent', pal(style['accent'], 1), .0 if style['accent'] != 'metal' else .45, .70)
    trim = material('Trim', (0.72, 0.71, 0.67), .0, .62)
    roofm = material('Roof', ROOFS[sd % len(ROOFS)], .05, .88)
    ridgem = material('RoofRidge', (0.11, 0.105, 0.10), .25, .70)
    gutter = material('Gutter', (0.30, 0.31, 0.31), .60, .45)
    glass = material('Glass', (0.030, 0.042, 0.050), .0, .10, .90)
    glasswin = material('GlassDarkWin', (0.028, 0.038, 0.048), .50, .13)
    railglass = material('GlassRail', (0.52, 0.60, 0.60), .0, .12, .32)
    darkm = material('MetalDark', (0.020, 0.022, 0.025), .55, .50)
    galv = material('MetalGalv', (0.40, 0.42, 0.43), .85, .38)
    slab = material('Slab', (0.50, 0.49, 0.46), .0, .82)
    concrete = material('Concrete', (0.40, 0.39, 0.37), .0, .90)
    woodm = material('Wood', (0.24, 0.15, 0.08), .0, .72)
    brickm = material('BrickPlinth', (0.24, 0.11, 0.075), .0, .85)
    grass = material('Verge', (0.055, 0.115, 0.035), .0, .95)
    hedge = material('Hedge', (0.030, 0.070, 0.018), .0, .92)

    tex_root = root / 'apps/world-viewer/public/assets/materials/polyhaven'
    tex_scale = {}

    def textured(name, diffuse, normal=None, rough=None, scale=2.0, tint=(1, 1, 1)):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        bsdf.inputs['Roughness'].default_value = .8
        cache = root / 'asset-workspace' / '.tex-cache'
        cache.mkdir(parents=True, exist_ok=True)
        def img(path, non_color=False):
            src = Path(path)
            out = cache / (src.stem + '_512.jpg')
            if out.exists():
                im = bpy.data.images.load(str(out), check_existing=True)
            else:
                im = bpy.data.images.load(str(src), check_existing=True)
                if max(im.size) > 512:
                    im.scale(512, 512)
                im.file_format = 'JPEG'
                im.filepath_raw = str(out)
                im.save()
                im = bpy.data.images.load(str(out), check_existing=True)
            if non_color: im.colorspace_settings.name = 'Non-Color'
            return im
        d = img(tex_root / diffuse)
        tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = d; tx.location = (-500, 300)
        nt.links.new(tx.outputs['Color'], bsdf.inputs['Base Color'])
        bsdf.inputs['Base Color'].default_value = (*tint, 1)
        if normal:
            nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-200, -150)
            txn = nt.nodes.new('ShaderNodeTexImage'); txn.image = img(tex_root / normal, True); txn.location = (-500, -150)
            nt.links.new(txn.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
        mat.diffuse_color = (*tint, 1)
        tex_scale[mat] = scale
        return mat

    if style['roof'] == 'gable':
        roofm = textured('RoofTiles', 'grey_roof_01/grey_roof_01_diff_1k.jpg',
                         'grey_roof_01/grey_roof_01_nor_gl_1k.jpg', None, scale=2.2)
    if style['wall'] == 'timber':
        wall = textured('TimberCladding', 'weathered_plank_siding/weathered_plank_siding_diff_1k.jpg',
                        'weathered_plank_siding/weathered_plank_siding_nor_gl_1k.jpg', None, scale=1.1)
    elif style['accent'] == 'timber':
        accent = textured('TimberAccent', 'weathered_plank_siding/weathered_plank_siding_diff_1k.jpg',
                          'weathered_plank_siding/weathered_plank_siding_nor_gl_1k.jpg', None, scale=1.1)

    # ------------------------------------------------------------ batching
    groups = {}   # name -> dict(verts, faces, fmats, mats)

    def group(name):
        return groups.setdefault(name, dict(verts=[], faces=[], fmats=[], mats=[], uvs=[]))

    def mat_index(g, mat):
        if mat in g['mats']:
            return g['mats'].index(mat)
        g['mats'].append(mat)
        return len(g['mats']) - 1

    def add_face(gname, mat, corners: list):
        g = group(gname)
        mi = mat_index(g, mat)
        base = len(g['verts'])
        g['verts'].extend(corners)
        g['faces'].append(tuple(range(base, base + len(corners))))
        g['fmats'].append(mi)
        # metre box-projected UVs; texture scale is per material
        scale = tex_scale.get(mat, 10.0)
        p0, p1, p2 = corners[0], corners[1], corners[2]
        e1 = (p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]); e2 = (p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2])
        nx = e1[1]*e2[2]-e1[2]*e2[1]; ny = e1[2]*e2[0]-e1[0]*e2[2]; nz = e1[0]*e2[1]-e1[1]*e2[0]
        ax = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
        a_, b_ = ((1, 2), (0, 2), (0, 1))[ax]
        for c in corners:
            g['uvs'].append((c[a_]/scale, c[b_]/scale))

    def quad(gname, mat, a, bb, c, d):
        add_face(gname, mat, [a, bb, c, d])

    def box_pts(cx, cy, cz, w, d, h, yaw=0.0):
        ca, sa = math.cos(yaw), math.sin(yaw)
        out = []
        for dz in (-h / 2, h / 2):
            for dx, dy in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)):
                out.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca, cz + dz))
        return out

    def box(gname, mat, cx, cy, cz, w, d, h, yaw=0.0):
        p = box_pts(cx, cy, cz, w, d, h, yaw)
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            add_face(gname, mat, [p[i] for i in f])

    def prism(gname, mat, poly, z0, z1, scale=1.0):
        pts2 = list(poly)
        if scale != 1.0:
            cx = sum(p[0] for p in pts2) / len(pts2); cy = sum(p[1] for p in pts2) / len(pts2)
            pts2 = [(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in pts2]
        n = len(pts2)
        add_face(gname, mat, [(x, y, z0) for x, y in reversed(pts2)])
        add_face(gname, mat, [(x, y, z1) for x, y in pts2])
        for i in range(n):
            j = (i + 1) % n
            quad(gname, mat, (pts2[i][0], pts2[i][1], z0), (pts2[j][0], pts2[j][1], z0),
                 (pts2[j][0], pts2[j][1], z1), (pts2[i][0], pts2[i][1], z1))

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

    # street-facing edge = nearest to the registered front point
    front_edge = None
    bestd = None
    for i in range(n_edges):
        p1, p2 = pts[i], pts[(i + 1) % n_edges]
        info = edge_info(p1, p2)
        if not info:
            continue
        seg_d = _dist_point_seg(front, p1, p2)
        if bestd is None or seg_d < bestd:
            bestd = seg_d
            front_edge = (i, p1, p2, info)

    # ------------------------------------------------------------ massing
    prism('Walls', wall, pts, 0.0, EAVE)
    skirt = min(4.0, max(0.6, (b['datum'] - b.get('terrain_min', b['datum'] - 0.6)) + 0.35))
    prism('Ground', concrete, pts, -skirt, 0.18, scale=1.035)
    prism('Ground', grass, pts, -0.62, -0.50, scale=1.09)
    if style['roof'] == 'flat':
        prism('Roof', darkm, pts, EAVE, EAVE + 0.42, scale=1.006)
        prism('Roof', roofm, pts, EAVE - 0.04, EAVE + 0.05, scale=0.982)
        prism('Roof', trim, pts, EAVE + 0.42, EAVE + 0.50, scale=1.012)
    else:
        _tent_roof(b, style, pts, EAVE, RIDGE, az, sd, {
            'quad': quad, 'box': box, 'add_face': add_face,
            'roofm': roofm, 'ridgem': ridgem, 'gutter': gutter, 'accent': accent,
            'trim': trim, 'darkm': darkm, 'galv': galv, 'wall': wall})

    # ------------------------------------------------------------ facades
    FLOOR_Z = [i * STOREY for i in range(FLOORS)]
    for i in range(n_edges):
        p1, p2 = pts[i], pts[(i + 1) % n_edges]
        info = edge_info(p1, p2)
        if not info:
            continue
        ln, (nx, ny), yaw, (mx, my) = info
        if ln < 3.2:
            continue
        ux, uy = math.cos(yaw), math.sin(yaw)
        is_front = front_edge is not None and i == front_edge[0]
        # floor bands
        if style['band']:
            for f in range(1, FLOORS):
                box('Bands', trim, mx + nx * .015, my + ny * .015, f * STOREY,
                    ln + .06, .10, .16, yaw)
        if style['wall'] == 'timber':
            t = 0.55
            while t < ln - 0.3:
                box('Details', accent, p1[0] + ux * t + nx * .008, p1[1] + uy * t + ny * .008,
                    EAVE / 2, .035, .025, EAVE - .2, yaw)
                t += 0.85
        if style['family'] == 'apartment' and style['roof'] == 'flat':
            t = 0.45
            while t < ln - 0.3:
                box('Details', trim, p1[0] + ux * t + nx * .01, p1[1] + uy * t + ny * .01,
                    EAVE / 2, .028, .02, EAVE - .15, yaw)
                t += 0.62
        # windows + doors per storey
        for fl in range(FLOORS):
            z0 = FLOOR_Z[fl]
            if fl == 0:
                _ground_floor(style, fl, p1, p2, ln, ux, uy, nx, ny, yaw, is_front, b, {
                    'box': box, 'mat': dict(darkm=darkm, glass=glass, glasswin=glasswin, trim=trim,
                                             wall=wall, galv=galv, concrete=concrete, woodm=woodm,
                                             railglass=railglass, slab=slab, accent=accent)})
                continue
            _window_floor(style, fl, p1, p2, ln, ux, uy, nx, ny, yaw, z0, STOREY, is_front, sd, {
                'box': box, 'mat': dict(darkm=darkm, glass=glass, glasswin=glasswin, trim=trim,
                                        wall=wall, galv=galv, railglass=railglass, slab=slab, accent=accent)})

    # gable-end windows
    if style['gable_windows'] and style['roof'] == 'gable':
        for i in range(n_edges):
            p1, p2 = pts[i], pts[(i + 1) % n_edges]
            info = edge_info(p1, p2)
            if not info:
                continue
            ln, (nx, ny), yaw, (mx, my) = info
            if ln > 8.5:
                continue
            for zc in (STOREY * 0.55, STOREY * 1.55):
                if zc + 1.0 < EAVE:
                    _win(mx + nx * .05, my + ny * .05, zc, yaw, nx, ny, 0.95, 1.20,
                          darkm, glasswin, trim, {'box': box})

    # ------------------------------------------------------------ entrance
    if front_edge is not None and style['family'] in ('apartment', 'commercial'):
        i, p1, p2, (ln, (nx, ny), yaw, (mx, my)) = front_edge
        ux, uy = math.cos(yaw), math.sin(yaw)
        et = min(max(ln * 0.5, 1.6), ln - 1.6)
        ex, ey = p1[0] + ux * et, p1[1] + uy * et
        _entrance(b, style, ex, ey, yaw, nx, ny, EAVE, {
            'box': box, 'mat': dict(darkm=darkm, glass=glass, trim=trim, concrete=concrete,
                                     galv=galv, slab=slab, accent=accent, wall=wall)})

    if front_edge is not None and style['family'] == 'apartment':
        i, p1, p2, (ln, (nx, ny), yaw, (mx, my)) = front_edge
        ux, uy = math.cos(yaw), math.sin(yaw)
        t = 0.8
        while t < ln - 0.8:
            seg = min(2.6, ln - t - 0.8)
            hx, hy = p1[0] + ux * (t + seg / 2) + nx * 1.75, p1[1] + uy * (t + seg / 2) + ny * 1.75
            box('Ground', hedge, hx, hy, 0.55, seg, 1.1, 1.1, yaw)
            t += seg + 1.2

    # rooftop details on flat apartments
    if style['roof'] == 'flat' and style['family'] == 'apartment':
        us = [p[0] for p in pts]; vs = [p[1] for p in pts]
        box('Roof', wall, (min(us) + max(us)) / 2 + 2.0, (min(vs) + max(vs)) / 2, EAVE + 1.15,
            4.0, 3.0, 1.4)
        box('Roof', darkm, (min(us) + max(us)) / 2 + 2.0, (min(vs) + max(vs)) / 2 - 1.55, EAVE + .85,
            4.2, .12, .9)
        for k in range(3):
            box('Roof', galv, min(us) + 2.5 + k * 3.2, (min(vs) + max(vs)) / 2, EAVE + .55,
                1.1, .8, .7)
        # downpipes
        for (px, py) in (pts[front_edge[0]], pts[(front_edge[0] + 1) % n_edges]):
            _downpipe(box, galv, px, py, EAVE)

    # ------------------------------------------------------------ finalize
    for gname, g in groups.items():
        if not g['verts']:
            continue
        mesh = bpy.data.meshes.new(f'Smed_{way}_{gname}')
        mesh.from_pydata(g['verts'], [], g['faces'])
        uv = mesh.uv_layers.new(name='UVMap')
        for li, val in enumerate(g['uvs']):
            uv.data[li].uv = val
        for m in g['mats']:
            mesh.materials.append(m)
        for poly, mi in zip(mesh.polygons, g['fmats']):
            poly.material_index = mi
        mesh.validate()
        obj = bpy.data.objects.new(f'Smed_{way}_{gname}', mesh)
        bpy.context.scene.collection.objects.link(obj)

    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.select_all(action='SELECT')
    if bpy.context.selected_objects:
        bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB')
    print('saved', blend_path)
    print('exported', glb_path)


def _dist_point_seg(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _win(cx, cy, zc, yaw, nx, ny, w, h, darkm, glasswin, trim, hlp):
    box = hlp['box']
    box('Windows', darkm, cx, cy, zc, w + .14, .10, h + .14, yaw)
    box('Windows', glasswin, cx + nx * .045, cy + ny * .045, zc, w, .08, h, yaw)
    box('Windows', trim, cx + nx * .07, cy + ny * .07, zc - h / 2 - .05, w + .24, .22, .07, yaw)
    if w > 1.35:
        box('Windows', darkm, cx + nx * .05, cy + ny * .05, zc, .055, .09, h, yaw)


def _door(cx, cy, zc, yaw, nx, ny, w, h, darkm, glass, galv, trim, glassdoor=True, box=None):
    box = box or (lambda *a, **k: None)
    box('Exterior', darkm, cx, cy, zc, w + .16, .12, h + .10, yaw)
    box('Exterior', darkm, cx + nx * .05, cy + ny * .05, zc, w, .07, h, yaw)
    if glassdoor:
        box('Windows', glass, cx + nx * .095, cy + ny * .095, zc + .25, w * .68, .05, h * .62, yaw)
    box('Exterior', galv, cx + nx * .11 + math.cos(yaw) * (w * .36), cy + ny * .11 + math.sin(yaw) * (w * .36),
        zc - .1, .025, .06, .42, yaw)
    box('Ground', trim, cx + nx * .25, cy + ny * .25, .06, w + .5, .55, .12, yaw)


def _ground_floor(style, fl, p1, p2, ln, ux, uy, nx, ny, yaw, is_front, b, hlp):
    box = hlp['box']; M = hlp['mat']
    if style['family'] == 'terrace':
        units = max(2, round(ln / 5.6))
        for k in range(units):
            t = ln * (k + .38) / units
            cx, cy = p1[0] + ux * t + nx * .06, p1[1] + uy * t + ny * .06
            _door(cx, cy, 1.12, yaw, nx, ny, 1.0, 2.15, M['darkm'], M['glass'], M['galv'], M['trim'], box=box)
            # porch canopy + two posts
            box('Exterior', M['darkm'], cx + nx * .65, cy + ny * .65, 2.62, 1.7, 1.15, .10, yaw)
            for s in (-1, 1):
                box('Exterior', M['galv'], cx + nx * 1.16 + ux * s * .78, cy + ny * 1.16 + uy * s * .78,
                    1.30, .07, .07, 2.45, yaw)
            t2 = ln * (k + .78) / units
            _win(p1[0] + ux * t2 + nx * .06, p1[1] + uy * t2 + ny * .06, 1.55, yaw, nx, ny,
                 style['win_w'], style['win_h'], M['darkm'], M['glasswin'], M['trim'], hlp)
        return
    if style['family'] == 'commercial':
        t = 1.2
        while t < ln - 1.0:
            w = min(2.6, ln - t - .8)
            cx, cy = p1[0] + ux * (t + w / 2) + nx * .06, p1[1] + uy * (t + w / 2) + ny * .06
            box('Windows', M['darkm'], cx, cy, 1.50, w + .12, .10, 2.5, yaw)
            box('Windows', M['glass'], cx + nx * .05, cy + ny * .05, 1.50, w, .07, 2.35, yaw)
            t += w + .55
        return
    # apartments/houses: entrance + windows
    if is_front and fl == 0:
        _door(p1[0] + ux * 1.7 + nx * .06, p1[1] + uy * 1.7 + ny * .06, 1.14, yaw, nx, ny,
              1.1, 2.2, M['darkm'], M['glass'], M['galv'], M['trim'], box=box)
        box('Exterior', M['darkm'], p1[0] + ux * 1.7 + nx * .75, p1[1] + uy * 1.7 + ny * .75,
            2.55, 2.1, 1.1, .10, yaw)
    t = 3.6 if is_front else 1.4
    while t < ln - 1.0:
        _win(p1[0] + ux * t + nx * .06, p1[1] + uy * t + ny * .06, 1.65, yaw, nx, ny,
             style['win_w'], style['win_h'], M['darkm'], M['glasswin'], M['trim'], hlp)
        t += style['win_cc']


def _window_floor(style, fl, p1, p2, ln, ux, uy, nx, ny, yaw, z0, storey, is_front, sd, hlp):
    box = hlp['box']; M = hlp['mat']
    zc = z0 + storey * 0.55
    h = min(style['win_h'], storey - 1.0)
    if style['family'] == 'terrace':
        units = max(2, round(ln / 5.6))
        for k in range(units):
            for off, w in ((.3, style['win_w']), (.65, style['win_w'] * .8)):
                t = ln * (k + off) / units
                _win(p1[0] + ux * t + nx * .06, p1[1] + uy * t + ny * .06, zc, yaw, nx, ny,
                     w, h, M['darkm'], M['glasswin'], M['trim'], hlp)
        return
    t = 1.4
    idx = 0
    while t < ln - 1.0:
        gallery = style['family'] == 'apartment' and style['roof'] == 'flat'
        if gallery and ln > 9:
            _gallery(p1, p2, ln, ux, uy, nx, ny, yaw, z0, hlp)
            t = 1.6
            k = 0
            while t < ln - 1.2:
                if k % 2 == 0:
                    _win(p1[0] + ux * t + nx * .05, p1[1] + uy * t + ny * .05, zc, yaw, nx, ny,
                         1.0, min(2.1, storey - .8), M['trim'], M['glasswin'], M['trim'], hlp)
                else:
                    _win(p1[0] + ux * t + nx * .05, p1[1] + uy * t + ny * .05, zc, yaw, nx, ny,
                         style['win_w'], h, M['trim'], M['glasswin'], M['trim'], hlp)
                t += 2.75; k += 1
            return
        balcony = (style['balcony'] != 'none' and is_front and fl < FLOORS_GLOBAL and
                   (idx % 2 == 0) and ln > 9)
        if balcony:
            _balcony(t, p1, ux, uy, nx, ny, yaw, z0, style, hlp)
        else:
            _win(p1[0] + ux * t + nx * .06, p1[1] + uy * t + ny * .06, zc, yaw, nx, ny,
                 style['win_w'], h, M['darkm'], M['glasswin'], M['trim'], hlp)
        t += style['win_cc']
        idx += 1


FLOORS_GLOBAL = 4


def _gallery(p1, p2, ln, ux, uy, nx, ny, yaw, z0, hlp):
    box = hlp['box']; M = hlp['mat']
    mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
    box('Balconies', M['slab'], mx + nx * .80, my + ny * .80, z0 + .03, ln - .4, 1.55, .14, yaw)
    box('Balconies', M['railglass'], mx + nx * 1.55, my + ny * 1.55, z0 + .62, ln - .4, .04, 1.02, yaw)
    box('Balconies', M['galv'], mx + nx * 1.55, my + ny * 1.55, z0 + 1.15, ln - .35, .07, .045, yaw)
    t = 1.0
    while t < ln - .6:
        px, py = p1[0] + ux * t + nx * 1.55, p1[1] + uy * t + ny * 1.55
        box('Balconies', M['galv'], px, py, z0 + 1.45, .05, .05, 2.9, yaw)
        t += 2.75


def _balcony(t, p1, ux, uy, nx, ny, yaw, z0, style, hlp):
    box = hlp['box']; M = hlp['mat']
    w = min(2.7, style['win_cc'] * 1.0)
    cx, cy = p1[0] + ux * t, p1[1] + uy * t
    sx, sy = cx + nx * .72, cy + ny * .72
    box('Balconies', M['slab'], sx, sy, z0 + .03, w, 1.45, .14, yaw)
    fx, fy = sx + nx * .68, sy + ny * .68
    box('Balconies', M['railglass'], fx, fy, z0 + .62, w, .04, 1.02, yaw)
    box('Balconies', M['galv'], fx, fy, z0 + 1.15, w + .05, .06, .045, yaw)
    for s in (-1, 1):
        ox, oy = math.cos(yaw) * s * w / 2, math.sin(yaw) * s * w / 2
        box('Balconies', M['railglass'], sx + ox, sy + oy, z0 + .62, .04, 1.45, 1.02, yaw)
        box('Balconies', M['galv'], sx + ox + nx * .1, sy + oy + ny * .1, z0 + 1.5, .05, .05, 2.9, yaw)
    box('Windows', M['glass'], cx + nx * .08, cy + ny * .08, z0 + 1.10, 1.0, .05, 2.1, yaw)


def _entrance(b, style, ex, ey, yaw, nx, ny, EAVE, hlp):
    box = hlp['box']; M = hlp['mat']
    box('Ground', M['concrete'], ex + nx * 1.6, ey + ny * 1.6, .12, 2.6, 3.2, .20, yaw)
    box('Ground', M['concrete'], ex + nx * 1.0, ey + ny * 1.0, .24, 2.2, 1.2, .12, yaw)
    box('Ground', M['concrete'], ex + nx * .55, ey + ny * .55, .34, 2.0, .7, .12, yaw)
    if style['family'] in ('apartment', 'commercial'):
        box('Exterior', M['darkm'], ex + nx * .62, ey + ny * .62, 2.62, 2.2, 1.25, .12, yaw)
        for s in (-1, 1):
            box('Exterior', M['galv'], ex + nx * 1.10 + math.cos(yaw) * s * 1.0,
                ey + ny * 1.10 + math.sin(yaw) * s * 1.0, 1.45, .06, .06, 2.3, yaw)


def _downpipe(box, galv, px, py, EAVE):
    box('Details', galv, px, py, EAVE / 2, .08, .08, EAVE, 0.0)


def _tent_roof(b, style, pts, EAVE, RIDGE, az, sd, hlp):
    """Roof surface fitted to the NHM DOM laser scan: z = zr - a*|s-s0|.

    The ridge is at s = s0 in the local roof frame (s = u sin(d) + v cos(d),
    d = ridge bearing - az). Eave lines and ridge come from the per-building
    tent fit in smedstuvegen.json; the OBB only supplies the overhang.
    """
    quad = hlp['quad']; box = hlp['box']; roofm = hlp['roofm']; ridgem = hlp['ridgem']
    gutter = hlp['gutter']; trim = hlp['trim']; darkm = hlp['darkm']; galv = hlp['galv']
    wall = hlp['wall']; add_face = hlp['add_face']
    raz = b.get('ridge_az') or b['az']
    dz = math.radians(raz - az)
    sd_, cd_ = math.sin(dz), math.cos(dz)

    def r_of(p): return p[0]*cd_ - p[1]*sd_
    def s_of(p): return p[0]*sd_ + p[1]*cd_
    rs = [r_of(p) for p in pts]; ss = [s_of(p) for p in pts]
    R0, R1 = min(rs)-0.5, max(rs)+0.5
    S0, S1 = min(ss)-0.55, max(ss)+0.55
    s0 = float(b.get('ridge_offset_m') or 0.0)
    a = float(b.get('tent_slope') or 0.0)
    if not (0.08 <= a <= 1.6):
        a = (RIDGE-EAVE)/max(1.0, (S1-S0)/2)
    zr = RIDGE
    half = (zr-EAVE)/a
    s_lo, s_hi = max(S0, s0-half), min(S1, s0+half)
    if s_hi-s_lo < 1.2:
        s0 = (S0+S1)/2; a = (zr-EAVE)/max(1.0,(S1-S0)/2); half=(zr-EAVE)/a
        s_lo, s_hi = max(S0, s0-half), min(S1, s0+half)
    form = b.get('roof_form') or 'gable'
    yaw = math.atan2(-sd_, cd_)   # local angle of the ridge direction

    def P(r, s, z): return (r*cd_ + s*sd_, -r*sd_ + s*cd_, z)
    th = 0.16

    def slope_quad(r_a, r_b, s_a, s_b, za, zb, mat):
        p0 = P(r_a, s_a, za); p1 = P(r_b, s_a, za); p2 = P(r_b, s_b, zb); p3 = P(r_a, s_b, zb)
        quad('Roof', mat, p0, p1, p2, p3)
        q0 = P(r_a, s_a, za-th); q1 = P(r_b, s_a, za-th); q2 = P(r_b, s_b, zb-th); q3 = P(r_a, s_b, zb-th)
        quad('Roof', mat, q3, q2, q1, q0)
        quad('Roof', darkm, p0, q0, q1, p1)
        quad('Roof', darkm, p2, q2, q3, p3)
        quad('Roof', darkm, p1, q1, q2, p2)
        quad('Roof', darkm, p3, q3, q0, p0)

    if form == 'hip':
        inset = min(half, (R1-R0)/2 - 0.4)
        ra, rb = R0+inset, R1-inset
        slope_quad(ra, rb, s_lo, s0, EAVE, zr, roofm)
        slope_quad(ra, rb, s0, s_hi, zr, EAVE, roofm)
        # hip end planes (triangles)
        for r_end, rid in ((R0, ra), (R1, rb)):
            tri = [P(r_end, s_lo, EAVE), P(r_end, s_hi, EAVE), P(rid, s0, zr)]
            tri2 = [(x, y, z-th) for x, y, z in tri]
            add_face('Roof', roofm, tri)
            add_face('Roof', roofm, list(reversed(tri2)))
            for i in range(3):
                j = (i+1) % 3
                add_face('Roof', darkm, [tri[i], tri[j], tri2[j], tri2[i]])
        rc = P((ra+rb)/2, s0, zr+.06)
        box('Roof', ridgem, rc[0], rc[1], rc[2], rb-ra+.1, .30, .12, yaw)
    else:
        slope_quad(R0, R1, s_lo, s0, EAVE, zr, roofm)
        slope_quad(R0, R1, s0, s_hi, zr, EAVE, roofm)
        rc = P((R0+R1)/2, s0, zr+.06)
        box('Roof', ridgem, rc[0], rc[1], rc[2], R1-R0+.1, .30, .12, yaw)
        # gable end walls above the eave
        for r_end, flip in ((R0, 1), (R1, -1)):
            a1 = P(r_end, s_lo, EAVE); b1 = P(r_end, s_hi, EAVE); c1 = P(r_end, s0, zr)
            if flip > 0: add_face('Walls', wall, [a1, c1, b1])
            else: add_face('Walls', wall, [b1, c1, a1])

    # fascia + gutter along both eaves
    for s_e in (s_lo, s_hi):
        m = P((R0+R1)/2, s_e, EAVE-.05)
        box('Roof', trim, m[0], m[1], m[2], R1-R0, .10, .22, yaw)
        box('Roof', gutter, m[0], m[1], EAVE-.20, R1-R0, .14, .12, yaw)
        for r_end in (R0+.3, R1-.3):
            q = P(r_end, s_e, 0)
            box('Details', galv, q[0], q[1], EAVE/2, .08, .08, EAVE)
    # chimney
    if style['family'] == 'house' or (style['family'] == 'terrace' and sd % 3 == 0):
        rc2 = P((R0+R1)/2 + 1.2, s0, zr + .45)
        box('Roof', darkm, rc2[0], rc2[1], rc2[2], .65, .65, 1.1, yaw)
        box('Roof', trim, rc2[0], rc2[1], rc2[2] + .58, .78, .78, .10, yaw)


for building in SPEC['buildings']:
    if args.only and building['way'] != args.only:
        continue
    build_one(building)
