"""Render fictional interiors for glazing. Blender -b -t 6 -P tools/visual-data/bake_shop_windows.py"""
from pathlib import Path
from random import Random
from math import sin,cos,pi
import bpy
from mathutils import Vector

out=Path(__file__).resolve().parents[2]/"apps/world-viewer/public/assets/frontage"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=12
scene.cycles.use_denoising=True
scene.cycles.max_bounces=3
scene.world=bpy.data.worlds.new('Daylight')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.84,.9,1,1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.52
scene.render.resolution_x=scene.render.resolution_y=1536
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=95
scene.view_settings.view_transform='AgX'
scene.view_settings.exposure=.65
r=Random(492)
mats={}
verts=[]
faces=[]
indices=[]
wood=[0x895239,0xaf9168,0x482e20,0xb9875e]
clothes=[0x77787a,0xf2eee5,0xdacbbb,0x483c3a,0xb4b9b9,0xd8dbda,0x779aa1]
def mat(c):
    if c in mats:return mats[c]
    rgb=tuple((((abs(c)>>s)&255)/255)**2.2 for s in [16,8,0])
    m=bpy.data.materials.new(str(c))
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Roughness'].default_value=.72
    if c<0:
        bs.inputs['Emission Color'].default_value=(*rgb,1)
        bs.inputs['Emission Strength'].default_value=6.
    mats[c]=len(mats)
    mesh.materials.append(m)
    return mats[c]
def box(x,y,z,w,d,h,c):
    i=len(verts)
    verts.extend((x+dx*w/2+ox,y+dy*d/2,z+dz*h/2+oz) for dz in [-1,1] for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)])
    for v in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
        faces.append(tuple(i+j for j in v))
        indices.append(mat(c))
def light(x,y,z,w,power,color):
    data=bpy.data.lights.new("Lamp",'AREA')
    o=bpy.data.objects.new('Lamp',data)
    scene.collection.objects.link(o)
    o.location=(x+ox,y,z+oz)
    data.size=w
    data.energy=power
    data.color=color
def curtain(side,size,c):
    for j in range(36):
        x=-1.53+size*j/36
        y=.27+.066*sin(x*44)
        box(side*x,y,1.5,size/36+.008,.045,3.0,c)
mesh=bpy.data.meshes.new('Rooms')
for k in range(16):
    ox,oz=k%4*3,k//4*3
    shop=k<4
    box(0,3.06,1.5,3,.12,3,r.choice([0xd4d0c7,0xe6d6bd,0xa9b0b4,0x778280]))
    for side in (-1,1):box(side*1.50,1.58,1.5,.06,3.3,3,0x999694)
    box(0,1.5,.0,3,3,.04,r.choice(wood))
    box(0,1.5,3.0,3,3,.04,0xf5f4f0)
    base=r.choice(wood)
    x=r.uniform(-.9,.75)
    shelf=0x484645 if shop else base
    n=3 if shop else 1
    for slot in range(n):
        sx=slot-1 if shop else x
        box(sx,2.82,1.23,.96,.1,2.35,shelf)
        for i in range(6):
            if i>3 and r.random()<.34:break
            box(sx,2.65,.25+i*.38,.96,.43,.04,shelf)
            for j in range(10):
                if r.random()<.15:continue
                height=r.uniform(.13,.33)
                tone=r.choice([0x53372b,0xd8c5be,0xeae7d8,0xb48642,0x944536,0x445968,0x6d6e59,0xa1afbf])
                box(sx+j*.089-.42,2.6,.27+i*.38+height/2,.075,.23,height,tone)
    if shop:
        for j in range(2):
            box(.01,.9+j*.85,2.78,2.72,.2,.055,-0xfff2d1)
            light(0,.9+j*.85,2.71,1.4,36,(1,.83,.7))
        box(0,1.1,.44,2.76,.81,.83,0x444643)
        box(0,1.1,.89,2.88,.9,.07,base)
        for j in range(12):
            h=r.uniform(.12,.53)
            box(-1.32+j*.23,.95,.93+h/2,.18,.27,h,r.choice(clothes))
    else:
        box(-x,1.2,.76,1.55,.8,.09,base)
        for side in (-1,1):box(-x+.64*side,1.2,.42,.08,.61,.8,0x393838)
        box(-x,.99,1.14,.68,.09,.47,0x20232c)
        box(-x,.99,.91,.054,.09,.21,0x212124)
        px=r.uniform(-1,1)
        box(px,1.65,2.68,.01,.01,.64,0x464543)
        box(px,1.65,2.29,.46,.46,.21,-0xf7cf92 if k%2 else 0xa69f94)
        light(px,1.66,2.18,.38,19 if k%2 else 2,(1,.72,.48))
        c=r.choice(clothes)
        for side in (-1,1):curtain(side,r.uniform(.24,1.36 if k<10 else .56),c)
        if k%3==0:
            for i in range(r.randint(12,48)):box(0,.12,2.97-i*.055,3,.07,.036,0xc2bfb7)
        elif k%4==1:box(0,.15,2.54,3,.03,.92,r.choice(clothes))
obj=bpy.data.objects.new('Interiors',mesh)
scene.collection.objects.link(obj)
mesh.from_pydata(verts,[],faces)
for face,idx in zip(mesh.polygons,indices):face.material_index=idx
bpy.ops.object.camera_add(location=(4.5,-8,6),rotation=(pi/2,0,0))
cam=bpy.context.object
cam.data.type='ORTHO'
cam.data.ortho_scale=12
scene.camera=cam
scene.render.filepath=str(out/'interiors.jpg')
bpy.ops.render.render(write_still=True)
