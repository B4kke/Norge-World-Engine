"""Blender background render of foliage for the Nannestad viewer.
Run with blender -b --factory-startup -P tools/visual-data/bake_verge.py.
The broadleaf scan is from Poly Haven's Tree Small 02 (CC0).
"""
import bpy
import json
import math
from mathutils import Vector
from pathlib import Path
from random import Random
import struct
import tempfile

assets=Path(__file__).resolve().parents[2]/'apps/world-viewer/public/assets'
scene=bpy.context.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
bpy.ops.object.camera_add(location=(0,.5,4))
scene.camera=bpy.context.object
scene.camera.data.type='ORTHO'
scene.camera.data.ortho_scale=1
scene.render.engine='CYCLES'
scene.cycles.samples=24
scene.cycles.use_denoising=False
scene.cycles.max_bounces=2
scene.cycles.transparent_max_bounces=30
scene.render.film_transparent=True
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.render.resolution_x=scene.render.resolution_y=768
scene.render.resolution_percentage=100
scene.view_settings.view_transform='Standard'
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.83,.91,1,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.55
bpy.ops.object.light_add(type='SUN',rotation=(-.45,.7,0))
bpy.context.object.data.energy=3
bpy.context.object.data.angle=.2
data=(assets/'real-trees/tree_small_02-near.glb').read_bytes()
a=20+struct.unpack_from('<I',data,12)[0]
g=json.loads(data[20:a])
m=next(m for m in g['materials'] if m.get('alphaMode')=='MASK')
tex=g['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]
v=g['bufferViews'][g['images'][tex['source']]['bufferView']]
p=a+8+v['byteOffset']
with tempfile.NamedTemporaryFile(suffix='.png') as img:
    img.write(data[p:p+v['byteLength']])
    img.flush()
    image=bpy.data.images.load(img.name)
    image.pack()

def material(rgb,scan=False):
    mat=bpy.data.materials.new('Foliage')
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    links=mat.node_tree.links
    bs=nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Roughness'].default_value=.84
    if scan:
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=image
        mix=nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1
        mix.inputs[2].default_value=(*rgb,1)
        links.new(tex.outputs[0],mix.inputs[1])
        links.new(mix.outputs[0],bs.inputs['Base Color'])
        links.new(tex.outputs[1],bs.inputs['Alpha'])
    return mat

def quad(a,b,c,d,i):
    start=len(points)
    points.extend([a,b,c,d])
    faces.append(tuple(range(start,start+4)))
    indices.append(i)

def sprig(root,direction,depth):
    end=root+direction
    side=Vector((direction.y,-direction.x,0)).normalized()
    w=side*(.0009+.0011*depth)
    quad(root-w,root+w,end+w*.48,end-w*.48,0)
    for j in range(1,7):
        sign=1 if j%2 else -1
        pos=root+direction*((j+r.uniform(-.3,.3))/6)
        aim=(direction.normalized()*r.uniform(.18,.8)+side*sign+Vector((0,0,r.uniform(-.62,.62)))).normalized()
        if depth:
            sprig(pos,aim*direction.length*r.uniform(.33,.57),depth-1)
        else:
            tip=pos+aim*r.uniform(.053,.111)
            across=Vector((aim.y,-aim.x,r.uniform(-.74,.74)))*r.uniform(.018,.033)
            quad(pos-across,pos+across,tip+across,tip-across,r.randint(1,5))

for kind in ['branch','spray','meadow']:
    r=Random({'branch':239,'spray':349,'meadow':546}[kind])
    points,faces,indices=[],[],[]
    mats=[material((.075,.047,.021))]
    if kind=='meadow':
        mats.extend(material(rgb) for rgb in [(.15,.24,.045),(.22,.29,.061),(.33,.32,.093),(.082,.15,.025),(.15,.21,.039)])
        for j in range(105):
            root=Vector((r.triangular(-.4,.4,0),r.uniform(-.035,.048),r.uniform(-.18,.18)))
            w=Vector((r.uniform(.0016,.0048),0,0))
            height=r.uniform(.13,.5)*(1.0-abs(root.x)*1.4)
            tip=Vector((r.uniform(-.19,.19),height,r.uniform(-.1,.1)))
            idx=r.randint(1,5)
            a=root
            for k in range(1,5):
                t=k/4
                b=root+Vector((tip.x*t*t,tip.y*(1.55*t-.55*t*t),tip.z*t))
                w2=w*(1-t**3)
                quad(a-w,a+w,b+w2,b-w2,idx)
                a,w=b,w2
    else:
        mats.extend(material((s,1.1*s,.8*s),True) for s in [.8,1,1.1,1.3,1.5])
        sprig(Vector((0,0,0)),Vector((.02,.55,.05)),2)
        sprig(Vector((0,.12,0)),Vector((-.07,.46,-.1)),2)
    mesh=bpy.data.meshes.new(kind)
    mesh.from_pydata(points,[],faces)
    obj=bpy.data.objects.new(kind,mesh)
    scene.collection.objects.link(obj)
    for m in mats:
        mesh.materials.append(m)
    uv=mesh.uv_layers.new().data
    for i,face in enumerate(mesh.polygons):
        face.material_index=indices[i]
        # A single scanned leaf in the source atlas, stem at the right.
        for k,(u,v) in enumerate(((.674,.835),(.634,.754),(.484,.854),(.524,.934))):
            uv[4*i+k].uv=(u,v)
    scene.render.filepath=str(assets/'nature'/(kind+'.png'))
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(obj,do_unlink=True)
