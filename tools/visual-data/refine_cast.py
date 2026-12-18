"""Blender background authoring. Run with --python refine_cast.py -- [cast ids]."""
import bpy
import math
import random
import sys
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'asset-workspace/humans'
OUT = BASE / 'portrait-v3'
OUT.mkdir(exist_ok=True)


def runtime(scene, prefix, hair, path):
    # Keep crowd rigs inexpensive. Smooth the silhouette, retain source skin UV resolution.
    bpy.ops.object.select_all(action='DESELECT')
    for obj in scene.objects:
        if not obj.name.startswith(prefix):
            continue
        obj.select_set(True)
        for mod in obj.modifiers:
            if mod.type == 'SUBSURF':
                mod.levels = mod.render_levels = int(obj == hair)
        if obj == hair:
            for face in obj.data.polygons:
                face.use_smooth = True
    for im in bpy.data.images:
        size = max(im.size)
        if size > 1024 and 'skin' not in im.name.lower():
            im.scale(*(round(x*1024/size) for x in im.size))
    bpy.context.view_layer.objects.active = bpy.data.objects[prefix+'.body']
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True,
                              export_apply=True, export_yup=True, export_animations=False,
                              export_image_format='WEBP', export_image_quality=86)


def groom(scene, hair, cid, eye):
    # Trace short tapered fibres along the evaluated hair surface in both directions.
    rng = random.Random(315)
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = hair.evaluated_get(deps).data
    tree = BVHTree.FromObject(hair, deps)
    faces = list(mesh.polygons)
    long = cid in ('ingrid', 'middle_woman')
    curves = bpy.data.curves.new('Groom '+cid, 'CURVE')
    curves.dimensions = '3D'
    curves.bevel_depth = .000063
    curves.bevel_resolution = 0
    obj = bpy.data.objects.new('Portrait fibres', curves)
    scene.collection.objects.link(obj)
    obj.parent = hair
    base = {'ingrid':(.087,.042,.019),'hero_male':(.072,.043,.027),
            'older_man':(.053,.048,.044),'young_man':(.022,.014,.011),
            'middle_woman':(.064,.025,.012)}[cid]
    for factor in (.48,1,2.3,5):
        mat = bpy.data.materials.new('Fibre '+str(factor))
        mat.use_nodes = True
        shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = (*[c*factor for c in base],1)
        shader.inputs['Roughness'].default_value = .42
        curves.materials.append(mat)
    for face in rng.choices(faces, weights=[p.area for p in faces], k=18500 if long else 11500):
        center = face.center.lerp(mesh.vertices[rng.choice(list(face.vertices))].co, rng.random())
        x,y,z = center
        if long:
            direction = Vector((.5 if x>0 else -.5,.38,-.85)) if cid=='ingrid' else Vector((0,1,-.25))
            if z < eye: direction = Vector((0,.15,-1))
        else:
            direction = Vector((.62 if z>eye+.065 else .08,1,-.32))
        direction.x += rng.uniform(-.18,.18)
        points = []
        for sign in (-1,1):
            pos = center
            for j in range(6):
                loc,n,_,dist = tree.find_nearest(pos)
                if not loc or dist>.003: break
                if n.dot(Vector((loc.x,loc.y,loc.z-eye)))<0: n.negate()
                if j or sign==1:
                    points.append((sign*j,loc,n))
                tangent = direction-n*direction.dot(n)
                pos = loc+tangent.normalized()*sign*(.006 if long else .003)
        if len(points)<6: continue
        spline = curves.splines.new('POLY')
        spline.material_index = rng.choices(range(4),[36,43,18,3])[0]
        spline.points.add(len(points)-1)
        lift = rng.uniform(.00015,.0016) * (3 if rng.random()<.035 else 1)
        for point,(j,loc,n) in zip(spline.points,sorted(points)):
            point.co = (*(loc+n*(.00012+lift*math.cos(j*.3))),1)
            point.radius = 1-.17*abs(j)


def portrait(scene, prefix, hair, cid):
    body = bpy.data.objects[prefix+'.body']
    body.modifiers.new('Portrait smoothing','SUBSURF').render_levels = 1
    for mod in hair.modifiers:
        if mod.type=='SUBSURF': mod.levels = mod.render_levels = 2
    for face in hair.data.polygons: face.use_smooth = True
    for mat in body.data.materials:
        for node in mat.node_tree.nodes:
            if node.type=='GROUP' and 'Pore strength' in node.inputs:
                node.inputs['Pore strength'].default_value = .36
                node.inputs['Roughness'].default_value = .49 if mat.name.endswith('body') else .4
    # Meter-scale microrelief survives UV seams. Feed it through the existing
    # MPFB normal chain so expression creases and albedo remain independent.
    tree = next(n.node_tree for n in body.data.materials[0].node_tree.nodes if n.type=='GROUP')
    shader = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    coord = next(n for n in tree.nodes if n.type=='TEX_COORD')
    normal = shader.inputs['Normal']
    for scale, distance, strength in [(380,.00048,.31),(1620,.00021,.48)]:
        noise = tree.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 2.5
        bump = tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = strength
        bump.inputs['Distance'].default_value = distance
        tree.links.new(coord.outputs['Object'],noise.inputs['Vector'])
        tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        if normal.links:
            tree.links.new(normal.links[0].from_socket,bump.inputs['Normal'])
        tree.links.new(bump.outputs['Normal'],normal)
    eye = sum(v[2] for v in bpy.data.objects[prefix+'.high-poly'].bound_box)/8
    bpy.context.view_layer.update()
    groom(scene,hair,cid,eye)
    cam = scene.camera
    cam.data.lens = 88
    cam.location = (.12,-1.12,eye+.025)
    cam.rotation_euler = (Vector((0,-.04,eye-.035))-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.view_settings.exposure = -1.05
    for obj in scene.objects:
        if obj.type=='LIGHT':
            obj.data.energy *= {'QA_Key':.92,'QA_Fill':.34,'QA_Rim':.56}.get(obj.name,1)
    scene.render.resolution_x, scene.render.resolution_y = 640,800
    scene.cycles.samples = 72
    scene.cycles.use_denoising = True
    scene.render.filepath = str(OUT/(cid+'.png'))
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(cid+'.blend')),compress=True)
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    for cid in sys.argv[sys.argv.index('--')+1:]:
        src = BASE/'final'/cid/(cid+'.blend')
        prefix = 'nwe_'+cid
        for stage in ('runtime','portrait'):
            bpy.ops.wm.open_mainfile(filepath=str(src))
            scene = bpy.context.scene
            hair = next(o for o in scene.objects if o.name.startswith((prefix+'.short',prefix+'.long',prefix+'.ponytail')))
            if stage=='runtime':
                runtime(scene,prefix,hair,OUT/(cid+'.glb'))
            else:
                portrait(scene,prefix,hair,cid)
