"""Render distance cards from the same adapted GLBs used close to camera.
Run in Blender after bake_verge.py. See public/assets/fleet/CREDITS.md.
"""
import bpy
from mathutils import Vector
from pathlib import Path
import math, sys

assets=Path(__file__).resolve().parents[2]/'apps/world-viewer/public/assets'
for name,width,leaves in [('birch',.78,'branch'),('oak',1.2,'spray'),('pine',.62,None),('spruce',.62,None)]:
    if '--' in sys.argv and name not in sys.argv[sys.argv.index('--')+1:]:continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(assets/'real-trees'/(name+'-tree.glb')))
    scene=bpy.context.scene
    h=max((o.matrix_world@Vector(v)).z for o in scene.objects if o.type=='MESH' for v in o.bound_box)
    if leaves:
        mat=next(m for m in bpy.data.materials if 'Leaves' in m.name)
        tex=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
        tex.image=bpy.data.images.load(str(assets/'nature'/(leaves+'.png')))
    scene.render.engine='CYCLES'
    scene.cycles.samples=6
    scene.cycles.use_denoising=False
    scene.cycles.max_bounces=1
    scene.cycles.transparent_max_bounces=36
    scene.render.film_transparent=True
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGBA'
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='Standard'
    scene.world=bpy.data.worlds.new('Light')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.95,1,.9,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.9
    bpy.ops.object.light_add(type='SUN',rotation=(.6,.25,0))
    bpy.context.object.data.energy=1.85
    bpy.context.object.data.angle=.45
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    scene.camera=cam
    cam.data.type='ORTHO'
    for index,axis in enumerate([(0,-1,0),(1,0,0),(0,0,1)]):
        target=Vector((0,0,h/2))
        cam.location=target+Vector(axis)*h*2
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.resolution_x=round(width*384)
        scene.render.resolution_y=384 if index<2 else scene.render.resolution_x
        cam.data.ortho_scale=h*(max(width,1) if index<2 else width)
        scene.render.filepath=str(assets/'nature'/f'{name}-{index}.png')
        bpy.ops.render.render(write_still=True)
