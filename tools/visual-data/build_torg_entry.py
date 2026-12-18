"""Blender 4.5, run with --factory-startup -b -P tools/visual-data/build_torg_entry.py.

Entrance study from torg_entrance_ne.png. No photo pixels are exported.
Local coordinates are metres right, out toward street, up from the landing.
"""
from pathlib import Path
from random import Random
from math import sin, cos, pi, tau
import bpy
from mathutils import Vector

root=Path(__file__).resolve().parents[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
rng=Random(615)
u=rng.uniform
batches={}
def material(name,rgb,rough=.6,metal=0,light=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*rgb,1)
    b.inputs['Metallic'].default_value=metal
    b.inputs['Roughness'].default_value=rough
    if light:
        b.inputs['Emission Color'].default_value=(*rgb,1)
        b.inputs['Emission Strength'].default_value=light
    return m

metal=material('Pulverlakk',(.038,.048,.05),.36,.52)
nickel=material('Aluminium',(.32,.341,.36),.32,.61)
dark=material('Fuge',(.011,.014,.013))
glass=material('Skyvedør',(.12,.16,.15),.095,.22)
stone=[material('Granitt '+str(i),(.27*k,.264*k,.244*k),.78) for i,k in enumerate([.88,1,1.08])]
soffit=material('Underside',(.089,.085,.076),.76)
white=material('Bokstaver',(.88,.865,.75),.39,.1,.23)
gold=material('Gult',(.99,.55,.038),.34,.11,.23)
green=material('Skilt',(.009,.102,.072),.47,.25)
blue=material('Blått',(.016,.093,.34),.45)
bulb=material('Lampe',(1,.74,.47),.34,0,2.2)
warm=material('Butikklys',(.67,.56,.335),.45,0,1.08)
inside=material('Innvendig',(.232,.213,.176),.72,0,.39)
def xyz(x,d,z):return Vector((x,-d,z))
def meshgroup(name,mat):
    return batches.setdefault((name,mat),([],[]))
def box(name,m,x,d,z,w,b,h):
    pts,faces=meshgroup(name,m)
    n=len(pts)
    for k in [-1,1]:
        for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]:
            pts.append(xyz(x+i*w/2,d-j*b/2,z+k*h/2))
    for face in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        faces.append(tuple(n+i for i in face))

def text(label,x,d,z,width,height,m):
    f=bpy.data.curves.new('Type','FONT')
    f.body=label
    f.font=bpy.data.fonts.load('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',check_existing=True)
    f.align_x=f.align_y='CENTER'
    f.extrude=.012
    f.resolution_u=6
    o=bpy.data.objects.new(label,f)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    low,high=Vector(o.bound_box[0]),Vector(o.bound_box[6])
    for v in o.data.vertices:
        a,b,c=v.co
        v.co=xyz(x+width*((a-low.x)/(high.x-low.x)-.5),d+c,z+height*((b-low.y)/(high.y-low.y)-.5))
    o.data.materials.append(m)
    o.select_set(False)

# Recess, second set of doors, rails, mat, automatic sliding door operator.
box('Vindfang',dark,0,.115,1.44,4.36,.093,3.15)
for j in range(15):
    x=(j-7)*.264
    box('Bakvegg',soffit if j%4 else metal,x,.183,1.35,.259,.029,2.64)
# Suggested depth behind the glass. No measured interior is available.
for i in [-1,1]:
    box('Lysfelt',inside,i*.91,.213,1.69,1.754,.022,1.17)
    box('Gulv',inside,i*.91,.213,.31,1.754,.022,.39)
    for k in range(3):
        box('List',metal,i*(.48+k*.59),.242,1.422,.041,.035,1.81)
        box('Lysfelt',warm,i*(.32+k*.584),.239,2.12,.423,.018,.099)
        for j in range(6):
            x=i*(.124+k*.584+j*.081)
            h=.12+.071*sin(j*3+k+i)
            box('Disk',green if (j+k)%2 else soffit,x,.282,1.27+h/2,.077,.033,h)
    box('Disk',metal,i*.91,.254,.987,1.79,.032,.584)
    box('Håndløper',nickel,i*.91,.32,1.282,1.79,.051,.035)
for i in range(4):
    box('Taklys',bulb,0,.19+i*.17,2.64,1.35,.037,.029)
for i in [-1,1]:
    box('Smyg',metal,i*2.04,.55,1.39,.12,1.07,2.91)
    box('Bakdør',nickel,i*.93,.276,1.22,.045,.055,2.4)
    for j in range(7):
        box('Stein',rng.choice(stone),i*2.327,.467,.21+j*.424,.57,1.02,.416)
    box('Hjørne',nickel,i*2.05,.991,1.41,.03,.042,2.88)
    box('Sokkel',metal,i*2.32,.996,.089,.566,.051,.18)
    box('Sidedør',metal,i*3.04,.19,1.37,.99,.24,2.94)
    for j in range(3):
        box('Sideglass',glass,i*3.04,.325,.513+j*.86,.866,.025,.79)
    for x in [.485,1.455]:
        box('Glass',glass,i*x,.83+(x>1)*.079,1.14,.944,.022,2.163)
        box('Kontrast',white,i*x,.951,1.2,.89,.008,.017)
    for j in range(12):
        box('Kontrast',white,i*(.074+j*.158),.954,1.31,.066,.012,.055)
    for x in [.023,.958,1.934]:
        box('Skyvefelt',metal,i*x,.89,1.14,.048,.129,2.28)
    box('Overlys',glass,i*.978,.889,2.51,1.916,.023,.342)
    box('Sokkel',nickel,i*.973,.953,.065,1.902,.019,.085)
box('Motor',metal,0,.902,2.271,4.109,.195,.173)
box('Føler',dark,0,1.04,2.298,.302,.104,.092)
box('Frise',soffit,0,.53,2.85,7.06,1.018,.332)
box('Terskel',nickel,0,.972,.012,4.02,.23,.041)
box('Matte',dark,0,1.64,.008,2.42,1.13,.016)
for j in range(36):
    box('Matte',metal,0,1.096+j*.031,.019,2.39,.014,.009)
box('Skilt',blue,2.338,1.012,1.535,.424,.062,.418)
text('i',2.338,1.063,1.535,.046,.209,white)

# Folded metal roof, flashings, ribs, fascia and free-standing letters.
box('Tak',metal,0,1.16,3.054,7.165,2.56,.236)
for i in range(-17,18):
    box('Spiler',soffit,.20*i,1.72,2.917,.185,1.389,.055)
for i in [-1,0,1]:
    box('Downlight',bulb,i*2.33,1.76,2.88,.131,.132,.023)
    box('Stag',nickel,i*2.64,2.213,3.327,.077,.08,.4)
for i in range(-3,4):
    box('Bånd',nickel,i,2.45,3.062,.992,.05,.276)
box('Beslag',metal,0,2.47,3.22,7.21,.087,.053)
box('Skiltkasse',metal,0,2.215,3.924,6.064,.224,1.038)
box('Skiltfront',green,0,2.337,3.924,6.029,.047,1.001)
text('Nannestad',-1.108,2.395,3.924,3.16,.452,white)
text('Torg',2.053,2.395,3.883,1.365,.525,white)
bpy.ops.mesh.primitive_torus_add(major_segments=36,minor_segments=10,major_radius=.245,minor_radius=.105,
    location=xyz(.918,2.41,3.927),rotation=(pi/2,0,0))
bpy.context.object.data.materials.append(gold)
bpy.context.object.name='Ring'
bpy.ops.object.shade_smooth()
bpy.ops.object.select_all(action='DESELECT')

# Two stepped outdoor flower stands. Folded leaves and separate flower heads
# share a vertex-coloured mesh. A seeded distribution keeps the composition.
petals=material('Sommerblomster',(1,1,1),.86)
verts,faces,colours=[],[],[]
def plantface(coords,col):
    n=len(verts)
    verts.extend(coords)
    faces.append(tuple(n+i for i in range(len(coords))))
    colours.extend([(*col,1)]*len(coords))
def radial(a,r,z):return Vector((cos(a)*r,sin(a)*r,z))
palette=[(.81,.087,.092),(.98,.71,.085),(.88,.81,.74),(.703,.089,.372),(.42,.19,.69)]
for sign in [-1,1]:
    for r in range(3):
        d=2.19+r*.794
        z=.772-r*.122
        x=sign*1.831
        box('Blomsterkasse',metal,x,d,z/2-.033,.879,.773,z+.048)
        box('Kantlist',nickel,x,d,z,.919,.801,.04)
        box('Jord',dark,x,d,z+.024,.856,.728,.034)
        for k in range(8):
            box('Kledning',soffit,x-.382+k*.109,d+.394,z*.51,.098,.021,z-.064)
        for j in range(9):
            pos=xyz(x+(j%3-1)*.272,d+(j//3-1)*.237,z+.025)
            tone=palette[(r*2+j//4+sign)%len(palette)]
            for k in range(26):
                a=k*2.39996+u(-.2,.2)
                size=u(.095,.251)
                edge=radial(a+pi/2,.037,0)
                mid=pos+radial(a,size*.63,u(.079,.17))
                tip=pos+radial(a,size,u(.033,.245))
                colour=(u(.025,.113),u(.088,.326),u(.01,.055))
                plantface([pos,mid+edge,tip,mid-edge],colour)
            for k in range(6):
                bud=pos+radial(k*2.4,u(.024,.124),u(.148,.284))
                for petal in range(6):
                    a=petal*tau/6
                    plantface([bud, bud+radial(a-.54,.039,.027),bud+radial(a,.051,.033),
                        bud+radial(a+.54,.039,.027)],tone)
                plantface([bud+radial(i*tau/5,.017,.025) for i in range(5)],(.99,.55,.024))
    box('Plakat',metal,sign*2.72,3.52,.588,.674,.078,1.084)
    box('Plakat',gold if sign==1 else green,sign*2.72,3.567,.611,.606,.021,.947)
    text('Blomster',sign*2.72,3.59,.84,.523,.109,metal if sign==1 else white)
    for k in range(5):
        box('Dekor',white,sign*2.72,3.58,.27+.071*k,.314+k*.039,.012,.022)
for (name,m),(points,polygons) in batches.items():
    geom=bpy.data.meshes.new(name)
    geom.from_pydata(points,[],polygons)
    geom.materials.append(m)
    o=bpy.data.objects.new(name,geom)
    bpy.context.scene.collection.objects.link(o)
    bevel=o.modifiers.new('Kant','BEVEL')
    bevel.width=.003
    bevel.segments=1
geom=bpy.data.meshes.new('Blomster')
geom.from_pydata(verts,[],faces)
geom.materials.append(petals)
attr=geom.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='POINT')
for item,colour in zip(attr.data,colours):item.color=colour
bpy.context.scene.collection.objects.link(bpy.data.objects.new('Blomster',geom))
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'asset-workspace/Nannestad-Torg-inngang.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(root/'apps/world-viewer/public/assets/landmarks/torg_entry.glb'),
    export_apply=True,export_format='GLB',export_vertex_color='ACTIVE')
