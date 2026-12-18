"""Run Blender in background with factory settings. Model dimensions are illustrative metres."""
from pathlib import Path
import bpy
import math

root=Path(__file__).resolve().parents[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
def material(name,col,metal=0,rough=.54):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*col,1)
    shader.inputs['Metallic'].default_value=metal
    shader.inputs['Roughness'].default_value=rough
    mat.diffuse_color=(*col,1)
    return mat

green=material('Lakk',(.09,.41,.055),.27,.25)
rubber=material('Gummi',(.011,.013,.014))
window=material('Sotet glass',(.027,.057,.078),.38,.105)
silver=material('Stål',(.42,.46,.48),.78,.26)
white=material('Tak',(.75,.77,.77))
red=material('Baklys',(.89,.01,.006))
amber=material('Blinklys',(.91,.34,.01))
def box(x,y,z,w,d,h,mat,r=.01):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z))
    obj=bpy.context.object
    obj.dimensions=(w,d,h)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.data.materials.append(mat)
    if r:
        mod=obj.modifiers.new('Falser','BEVEL')
        mod.width=r
        mod.segments=3
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj
def wheel(x,y,r,d,mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=36,radius=r,depth=d,location=(x,y,.49),rotation=(0,math.pi/2,0))
    obj=bpy.context.object
    obj.data.materials.append(mat)
    for f in obj.data.polygons:f.use_smooth=len(f.vertices)==4

box(0,0,1.69,2.49,11.94,2.87,green,.16)
box(0,0,2.02,2.51,11.97,1.77,rubber,.13)
box(0,0,3.09,2.37,11.7,.14,white,.06)
box(0,-1.28,3.28,1.87,4.8,.25,white,.09)
box(0,5.993,1.68,2.25,.044,1.7,window)
box(0,6.016,2.7,2.15,.05,.32,rubber)
box(0,-5.993,2.14,2.22,.04,1.13,window)
box(0,-5.98,.69,1.42,.073,.63,rubber)
for i in range(7):
    box(0,-6.026,.43+.08*i,1.38,.015,.019,silver,0)
for s in [-1,1]:
    for i in range(8):
        box(s*1.26,5.05-i*1.45,2.008,.025,1.406,1.47,window)
    box(s*1.25,0,.31,.035,11.54,.1,rubber)
    box(s*1.257,0,1.133,.028,11.65,.058,white)
    for y in [-3.54,3.32]:
        wheel(s*1.151,y,.486,.286,rubber)
        wheel(s*1.304,y,.309,.03,silver)
        wheel(s*1.329,y,.145,.039,rubber)
        wheel(s*1.362,y,.097,.03,silver)
    box(s*1.013,5.948,.63,.36,.097,.17,white)
    box(s*1.023,-5.943,.73,.24,.123,.59,red)
    box(s*1.035,-6.011,.82,.19,.018,.092,amber)
    box(s*1.35,5.73,2.77,.57,.085,.063,rubber)
    box(s*1.55,5.74,2.48,.172,.15,.53,rubber,.047)
    for i in range(6):
        box(s*1.273,i*1.86-4.7,.43,.028,.105,.04,amber)
for y in [4.97,.58,-5.03]:
    box(1.286,y,1.48,.032,1.37,2.45,rubber)
    for i in [-1,1]:
        box(1.309,y+i*.32,1.53,.018,.588,2.16,window)
        box(1.323,y+i*.32,.51,.015,.59,.044,white)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.join()
bpy.context.object.name='Regionbuss 12 m'
bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
bpy.ops.wm.save_as_mainfile(filepath=str(root/'asset-workspace'/'Nannestad-Regionbuss.blend'))
bpy.ops.export_scene.gltf(filepath=str(root/'apps/world-viewer/public/assets/landmarks/bus.glb'),export_format='GLB')
