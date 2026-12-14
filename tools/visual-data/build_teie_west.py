"""Blender 4.5, run in repo root with blender -b --factory-startup -P tools/visual-data/build_teie_west.py.
West side of Teiealleen, a separate study from the supermarket across the road.
Geometry in metres east, north and up. No photo textures embedded.
"""
from pathlib import Path
import bpy, math, json, hashlib, random
root=Path(__file__).resolve().parents[2]
world=root/'engine/world/nannestad'
bundle=root/'apps/world-viewer/public/nannestad-preview-1'
manifest=json.loads((bundle/'manifest.json').read_text())
raw=(bundle/manifest['buildings']['compiled_path']).read_bytes()
assert hashlib.sha256(raw).hexdigest()==json.loads((world/'landmarks.json').read_text())['building_sha256']
features={f['source_id']:f for f in json.loads(raw)['features']}
studies=json.loads((world/'studies.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
rng=random.Random(591392897)
batches={}
def mat(name,rgb,rough=.7,metal=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*rgb,1)
    b.inputs['Roughness'].default_value=rough
    b.inputs['Metallic'].default_value=metal
    batches[m]=([],[],[])
    return m
brick=mat('brick',(.29,.105,.052))
pier=mat('Mineral',(.49,.495,.46),.82)
sill=mat('Aluminium',(.32,.337,.32),.37,.52)
red=mat('Oxide',(.31,.043,.023),.47,.24)
slate=mat('Flashing',(.05,.062,.071),.53,.36)
shade=mat('Soffit',(.165,.141,.11))
glass=mat('ArcadeGlass',(.15,.19,.21),.105,.5)
blinds=[mat('Screen'+str(i),(v,v*1.04,v*1.07)) for i,v in enumerate([.25,.32,.405])]
cedar=mat('Oiled ash',(.157,.082,.049))
cloth=mat('Canopy',(.78,.76,.69),.94)
dark=mat('Powdercoat',(.021,.024,.026),.46,.31)
def point(x,d,z):
    return (ox+ax*x+ay*d,oy+ay*x-ax*d,z)
def quad(m,pts,uv=None):
    vs,fs,tex=batches[m]
    n=len(vs)
    vs.extend(pts)
    fs.append((n,n+1,n+2,n+3))
    tex.extend(uv or [(0,0),(1,0),(1,1),(0,1)])
def box(m,x,d,h,w,t,b):
    pts=[point(x+i*w/2,d-j*t/2,h+k*b/2) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    for face in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        quad(m,[pts[i] for i in face])
def pane(x,d,z,w,h,shop):
    slot=rng.randrange(0,4) if shop else rng.randrange(4,16)
    corners=[(0,0),(1,0),(1,1),(0,1)]
    quad(glass,[point(x+(a-.5)*w,d,z+(b-.5)*h) for a,b in corners],
         [((slot%4+.024+.952*a)/4,(slot//4+.024+.952*b)/4) for a,b in corners])
def frame(x,d,w,z,h,shop,drop=0):
    box(slate,x,d-.05,z,w,.08,h)
    count=4 if shop else 6
    for j in range(count):
        u=x-w/2+w/count*(j+.5)
        pane(u,d,z,w/count,h,shop)
        box(red,u-w/count*.5,d+.033,z,.069,.096,h)
        if shop and j==2:
            box(sill,u-.4,d+.116,1.52,.033,.046,.59)
    for y in [z-h/2,z+h/2,z+(.71 if shop else -.29)]:
        box(red,x,d+.043,y,w,.118,.084)
    box(sill,x,d+.082,z-h/2-.046,w,.215,.052)
    if drop:
        top=z+h*.5
        box(rng.choice(blinds),x,d+.109,top-drop/2,w-.055,.035,drop)
        box(sill,x,d+.148,top-drop,w,.067,.055)
        for j in range(1,int(drop/.064)):
            box(blinds[0],x,d+.13,top-j*.064,w-.08,.009,.011)
def patio(x,w,covered):
    front=5.92
    framecol=dark if covered else cedar
    box(cedar,x,2.32,.48,w,7.2,.49)
    for i in range(int(w/.14)):
        box(cedar,x-w/2+.07+i*.14,2.32,.731,.136,7.18,.024)
    for side in [-1,1]:
        u=x+side*w/2
        box(framecol,u,2.4,1.18,.09,7,.85)
        box(framecol,u,2.4,1.64,.15,7.15,.078)
        if covered:
            for d in [-1.1,2.37,5.87]:box(dark,u,d,2.015,.075,.075,2.62)
    for i in range(int(w/.119)):
        box(framecol,x-w/2+.06+i*.119,front,1.174,.099,.06,.89)
    box(framecol,x,front,1.64,w+.1,.15,.08)
    for k in [-1,0,1]:
        for d in [.7,4]:
            u=x+k*2.51
            box(dark,u,d,1.11,.094,.094,.75)
            box(cedar,u,d,1.49,1.22,.81,.055)
            for j in [-1,1]:
                box(dark,u,d+.68*j,1.06,.51,.5,.57)
                box(dark,u,d+.9*j,1.39,.51,.05,.5)
    if covered:
        for j in [-1,1]:
            u=x+w*.5*j
            quad(cloth,[point(x,-1.24,3.83),point(u,-1.24,3.21),point(u,6.06,3.21),point(x,6.06,3.83)][::j])
            box(cloth,u,2.4,3.084,.042,7.3,.265)
        box(cloth,x,6.06,3.08,w,.044,.27)
        # Closed gable end of the fabric awning
        quad(cloth,[point(x-w/2,6.06,3.21),point(x+w/2,6.06,3.21),point(x+.01,6.06,3.83),point(x-.01,6.06,3.83)])
def building(number,id,left,right):
    global ax,ay,ox,oy
    key='osm:way:'+str(id)
    row=studies[key]
    ring=features[key]['polygon']
    a,b=ring[left],ring[right]
    length=math.dist(a,b)
    ax,ay=[(y-x)/length for x,y in zip(a,b)]
    ox,oy=[x-y for x,y in zip(a,row['anchor'])]
    # The roof edge follows the registered outer colonnade. The lower shopfront sits behind it.
    height=7.5 if number==7 else 7.3
    depth=17.06 if number==7 else 17.1
    box(brick,length/2,-depth/2-1.27,3.43,length,depth-2.54,7.94)
    box(shade,length/2,-1.29,3.91,length,2.59,.22)
    box(brick,length/2,-1.29,5.66,length,2.26,3.28)
    if number==9:
        # Rear wings and the passage to no. 7 have a lower roof.
        for l,r,a0,a1 in [(-3.15,0,-26,-8),(0,16,-34,-17.1),(16,26,-20,-17.1),(36.45,46.95,-26,-8)]:
            xx,dd=(l+r)/2,(a0+a1)/2
            box(brick,xx,dd,1.74,r-l,a1-a0,4.87)
            box(slate,xx,dd,4.21,r-l+.07,a1-a0+.07,.108)
        box(pier,41.68,-6.17,4.03,10.64,4.15,.32)
        box(red,41.68,-4.14,3.61,10.6,.19,.68)
        for u in [36.62,41.68,46.78]:box(pier,u,-4.14,1.84,.3,.3,4.25)
        frame(41.7,-7.91,10,1.98,2.77,True)
        # Narrow fabric stripes on three pitched awnings
        for bay in [0,1,2]:
            for j in range(39):
                l=.31+bay*5.16+j*.125
                quad(red if j%2 else cloth,[point(l,1.04,5.87),point(l+.125,1.04,5.87),
                     point(l+.125,.09,7),point(l,.09,7)])
                box(red if j%2 else cloth,l+.0625,1.04,5.79,.125,.034,.16)
    if number==7:
        box(brick,length-5.18,-21.45,3.45,10.36,8.87,7.9)
        box(slate,length-5.18,-21.45,7.42,10.51,9.04,.15)
        box(sill,16,-9,8.47,8.3,9.2,2.06)
        for j in range(9):box(slate,12+j,-4.37,8.48,.067,.08,2)
        box(slate,16,-9,9.5,8.59,9.39,.136)
        for u in [12,19.8]:
            box(sill,u,-5,10,.128,.128,3.9)
            box(slate,u,-5,11,.135,.135,.73)
    box(slate,length/2,-depth/2, height-.045,length+.21,depth+.19,.16)
    for y,h in [(4.02,.49),(height-.27,.38)]:
        box(pier,length/2,0,y,length+.07,.41,h)
        for u in [0,length]:box(pier,u,-depth/2,y,.32,depth,h)
    box(sill,length/2,.03,height,length+.27,.49,.115)
    for i in range(8):
        u=.174+i*(length-.348)/7
        box(pier,u,.018,(height-.18)/2,.348,.427,height-.18)
        box(sill,u,.027,.55,.364,.439,.27)
        if i==7:break
        w=(length-.348)/7
        x=u+w*.5
        frame(x,-.116,w-.32,5.65,2.65,False,([1.39,1.34,1.38,1.34,2.17,2.2,2.13] if number==7 else [0,.36,0,.62,.25,.82,0])[i])
        if number==7 or i in [2,3,6]:
            frame(x,-2.405,w-.04,2.12,3.16,True)
        else:
            box(blinds[1],x,-2.45,2.08,w,.23,3.4)
            for j in range(8):box(sill,x+(j-3.5)*.58,-2.316,2.1,.05,.034,3.3)
    if number==7:
        # North return, seen from the Eika side of the road
        for i in range(4):
            d=-.2-5.14*i
            box(pier,length,d,3.69,.35,.32,7.26)
            if i==3:break
            for j in range(5):
                v=d-1.03-j*.77
                box(red,length+.043,v,5.67,.1,.756,2.33)
                box(glass,length+.102,v,5.67,.035,.688,2.12)
                box(red,length+.141,v,5.36,.044,.78,.07)
                if i==1:box(slate,length+.064,v,2.88,.14,.69,.61)
        patio(9.9,12.5,False)
        patio(24.9,9.25,True)
    for m,(verts,faces,tex) in batches.items():
        if not verts:continue
        mesh=bpy.data.meshes.new(m.name)
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(m)
        layer=mesh.uv_layers.new(name='UVMap')
        for item,v in zip(layer.data,tex):item.uv=v
        obj=bpy.data.objects.new('West'+str(number)+'_'+m.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        verts.clear();faces.clear();tex.clear()
    out=root/'apps/world-viewer/public/assets/landmarks'/f'teie_west_{number}.glb'
    bpy.ops.wm.save_as_mainfile(filepath=str(root/f'asset-workspace/Teiealleen-west-{number}.blend'),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB')
    for obj in list(bpy.context.scene.objects):bpy.data.objects.remove(obj,do_unlink=True)
building(7,591392897,5,4)
building(9,591392895,7,6)
