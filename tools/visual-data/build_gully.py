"""Blender CLI, drainage grate study. Local X follows the kerb, Z is up."""
import bpy
from pathlib import Path
from math import pi

bpy.ops.wm.read_factory_settings(use_empty=True)
def finish(name,colour,metal,rough):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    shader=m.node_tree.nodes.get('Principled BSDF')
    for key,value in [('Base Color',(*colour,1)),('Metallic',metal),('Roughness',rough)]:
        shader.inputs[key].default_value=value
    return m

iron=finish('Støpejern',(.083,.068,.056),.62,.51)
frame=finish('Rust',(.114,.073,.042),.43,.75)
shade=finish('Skygge',(.005,.004,.003),0,.99)
def element(x,y,z,w,d,h,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z))
    o=bpy.context.object
    o.dimensions=w,d,h
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(m)
    bevel=o.modifiers.new('Støpekant','BEVEL')
    bevel.width=.002
    bevel.segments=2
    bpy.ops.object.modifier_apply(modifier=bevel.name)

element(0,0,.001,.566,.367,.008,shade)
for side in (-1,1):
    element(0,side*.176,.009,.566,.024,.018,frame)
    element(side*.272,0,.009,.025,.33,.018,frame)
    element(side*.244,0,.01,.024,.317,.018,iron)
    element(0,.151*side,.011,.47,.016,.016,iron)
    for y in [-.128,.128]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=.009,depth=.006,location=(side*.245,y,.022))
        bpy.context.object.data.materials.append(frame)
for i in range(13):
    element((i-6)*.037,0,.012,.017,.291,.015,iron)
element(0,0,.012,.481,.024,.015,iron)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.join()
bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
bpy.context.object.name='Gatesluk'
out=Path(__file__).resolve().parents[2]/'apps/world-viewer/public/assets/landmarks/gully.glb'
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB')
