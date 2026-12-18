"""Blender CLI. Derive a spruce habit with hanging lateral shoots and a narrow leader."""
import bpy
from mathutils import Vector
from math import cos, sin, tau
from pathlib import Path
from random import Random

assets=Path(__file__).resolve().parents[2]/'apps/world-viewer/public/assets'
bpy.ops.wm.read_factory_settings(use_empty=True)
random=Random(5442)
u=random.uniform
Z=Vector((0,0,1))
wood,green=([],[],[]),([],[],[])

def strip(batch,a,b,c,d):
    verts,faces,uv=batch
    i=len(verts)
    verts.extend([a,b,c,d])
    faces.append((i,i+1,i+2,i+3))
    uv.extend([(0,0),(1,0),(1,1),(0,1)])

def limb(a,b,r,s,n=4):
    direction=(b-a).normalized()
    x=direction.orthogonal().normalized()
    y=direction.cross(x)
    def axis(i):
        return x*cos(tau*i/n)+y*sin(tau*i/n)
    for i in range(n):
        v,w=axis(i),axis(i+1)
        strip(wood,a+r*v,a+r*w,b+s*w,b+s*v)

def tuft(p,vec,side):
    w=side.normalized()*vec.length*.48
    strip(green,p-w,p+w,p+vec+w,p+vec-w)

limb(-Z*.32,Z*1,.29,.197,12)
limb(Z,Z*14,.197,.012,12)
for ring in range(30):
    f=ring/30
    count=round(u(7,10)-f*3)
    for j in range(count):
        if random.random()<.1: continue
        a=j*tau/count+ring*2.4+u(-.21,.21)
        radial=Vector((cos(a),sin(a),0))
        side=Z.cross(radial)
        origin=Z*(1.23+12.61*f+u(-.22,.22))
        reach=(1-f)**.76*u(2.13,3.51)
        lift=f*.65-u(.32,.53)
        sway=u(-.18,.18)
        def point(t):
            return origin+reach*t*(radial+Z*(lift+t*.235)+side*t*sway)
        limb(origin,point(.55),.017+reach*.007,.014)
        limb(point(.55),point(1),.014,.003,3)
        m=round(4+reach*3.7)
        size=.28+reach*.19
        for k in range(m):
            for sign in (1,-1):
                t=(k+u(.5,1))/m
                p=point(t)
                shoot=radial*u(.25,.77)+side*sign*u(.38,.93)+Z*(lift+u(-.48,.23)+.34*t)
                vec=shoot.normalized()*size*u(.7,1.21)*(1-.45*t*t)
                tuft(p,vec,radial+Z*u(-.95,.95))
                if k%2==0:
                    tuft(p+vec*.3,vec*.5-Z*size*u(.15,.43),side+radial*.65)
        for axis in [side,Z]:
            tuft(point(.85),(radial+Z*(lift+.61))*size*.71,axis)
for i in range(16):
    d=Vector((cos(i*2.4),sin(i*2.4),0))
    tuft(Z*(13+i*.058),Z*.45+d*(.46-i*.021),Z.cross(d))

for name,(verts,faces,uv) in [('Bark',wood),('Needles',green)]:
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    layer=mesh.uv_layers.new()
    for item,coord in zip(layer.data,uv):item.uv=coord
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    mat=bpy.data.materials.new(name)
    mesh.materials.append(mat)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    shader=nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.071,.046,.027,1)
    shader.inputs['Roughness'].default_value=.91
    if name=='Needles':
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(assets/'nature/needles.png'))
        for channel in ('Base Color','Alpha'):
            mat.node_tree.links.new(tex.outputs['Alpha' if channel=='Alpha' else 'Color'],shader.inputs[channel])
bpy.ops.export_scene.gltf(filepath=str(assets/'real-trees/spruce-tree.glb'),export_format='GLB',export_image_format='AUTO')
