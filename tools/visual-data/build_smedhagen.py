"""Street-facing study, Nannestad. Blender -b --factory-startup -P tools/visual-data/build_smedhagen.py
Run from the checkout. Coordinates are local east, north, height relative to 194 NN2000.
A single batch per finish. Windows use the viewer's existing 4x4 interior atlas.
"""
from pathlib import Path
import bpy, json, math, random
root=Path(__file__).resolve().parents[2]
rows=json.loads((root/'engine/world/nannestad/teiealleen.json').read_text())['rows']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
batches={}
def finish(name,rgb,rough=.7,metal=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*rgb,1)
    b.inputs['Roughness'].default_value=rough
    b.inputs['Metallic'].default_value=metal
    batches[m]=([],[],[])
    return m
steel=finish('Zinc',(.45,.44,.399),.33,.48)
black=finish('Sash',(.026,.025,.024),.38,.33)
pad=finish('Deck',(.41,.39,.344))
soffit=finish('Soffit',(.21,.186,.15))
white=finish('Plaster',(.73,.72,.67))
room=finish('Rooms',(.19,.22,.25),.15)
clear=finish('RailClear',(.58,.66,.64),.09,.3)
frost=finish('RailMilk',(.79,.81,.77),.33,.12)
green=finish('Shrub',(.052,.129,.026))
brown=finish('Cedar',(.36,.177,.066))
seat=[finish('Fabric'+str(i),v) for i,v in enumerate([(.45,.41,.31),(.17,.18,.2),(.31,.058,.033),(.088,.107,.074)])]
def quad(m,points,uv=None):
    vs,fs,tex=batches[m]
    n=len(vs)
    vs.extend(points)
    fs.append((n,n+1,n+2,n+3))
    tex.extend(uv or [(0,0),(1,0),(1,1),(0,1)])
def box(m,x,d,h,w,t,b):
    pts=[point(x+i*w/2,d-j*t/2,h+k*b/2) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    for face in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
        quad(m,[pts[i] for i in face])
def window(x,d,z,w,h):
    box(black,x,d+.051,z,w+.123,.133,h+.129)
    box(steel,x,d+.119,z-h/2-.069,w+.174,.135,.029)
    slot=rng.randrange(4,16)
    uv=[(0,0),(1,0),(1,1),(0,1)]
    quad(room,[point(x+(a-.5)*w,d+.121,z+(b-.5)*h) for a,b in uv],
         [((slot%4+.025+.95*a)/4,(slot//4+.025+.95*b)/4) for a,b in uv])
    if w>1.65:
        box(black,x+.18,d+.143,z,.061,.051,h)
        box(black,x,d+.14,z-h*.31,w,.039,.045)
def rail(x,d,z,w,frosted):
    count=round(w/1.06)
    for j in range(count):
        xx=x-w/2+w*(j+.5)/count
        box(frost if frosted else clear,xx,d,z+.572,w/count-.022,.018,.937)
        box(steel,xx-w/count/2,d+.017,z+.527,.032,.044,1.113)
    box(steel,x,d,z+1.066,w+.05,.066,.046)
    box(steel,x+w/2,d,z+.53,.039,.062,1.12)
def patio(x,d,z,w):
    # Occasional outdoor benches, chair frames and planted tubs.
    col=rng.choice(seat)
    for xx in [x-.62,x+.62]:
        box(col,xx,d,z+.443,.58,.512,.112)
        box(col,xx,d-.213,z+.687,.58,.084,.432)
        for s in [-1,1]:
            for r in [-1,1]: box(black,xx+s*.237,d+r*.19,z+.206,.03,.03,.41)
    box(soffit,x,d+.36,z+.51,.58,.437,.045)
    box(black,x,d+.36,z+.249,.075,.075,.501)
    x+=w*.37
    box(col,x,d,z+.192,.41,.41,.38)
    for k in range(34):
        a=k*2.4
        def leaf(angle,r,h):return point(x+r*math.cos(angle),d+r*math.sin(angle),z+h)
        quad(green,[leaf(a,0,.35),leaf(a-.25,.165,.55),leaf(a,rng.uniform(.14,.32),rng.uniform(.54,1.06)),leaf(a+.25,.166,.55)])
for row in rows:
    n=row['number']
    rng=random.Random(n+87)
    length,depth,num=row['length'],row['depth'],row['bays']
    az=math.radians(row['azimuth'])
    sn,cs=math.sin(az),math.cos(az)
    e,north=row['center']
    def point(x,d,z):
        return (e-611500-sn*x-cs*d,north-6677500-cs*x+sn*d,row['floor']-194+z)
    color={8:(.143,.124,.097),10:(.117,.109,.087),12:(.41,.302,.189),14:(.23,.136,.086)}[n]
    boards=[finish(f'Timber{n}_{i}',tuple(k*v for v in color)) for i,k in enumerate([.78,.92,1,1.1])]
    face=depth/2
    box(pad,0,0,-.84,length,depth,1.68)
    box(boards[0],0,0,4.53,length,depth,9.06)
    box(black,0,0,9.077,length+.12,depth+.13,.107)
    setback=2.45 if n<12 else 1.53
    box(boards[1],0,-setback/2,10.49,length-.8,depth-setback,2.88)
    box(black,0,-setback/2,11.98,length-.62,depth-setback+.14,.137)
    for side in [-1,1]:
        if side==-1:sn,cs=-sn,-cs
        for i in range(round(length/.142)):
            box(rng.choice(boards[1:]),-length/2+.071+i*.142,face+.013,4.52,.134,.035,9.03)
        for level in (3,6):
            box(black,0,face+.041,level,length,.05,.092)
        bay=length/num
        for i in range(num):
            x=bay*(i+.5-num/2)
            gallery=n==12
            width=bay if gallery else bay*(.81 if n<12 else .895)
            projection=2.34 if gallery else 2.14
            for floor in range(3):
                z=floor*3
                window(x+.98,face,z+1.15,.856,2.13)
                window(x-.77,face,z+1.249,2.24,1.896)
                if not gallery:window(x+bay*.395,face,z+1.41,.88,1.35)
                box(pad,x,face+projection/2,z-.101,width-.013,projection,.202)
                if gallery:
                    box(boards[2],x-width/2,face+1.09,z+1.39,.112,2.16,2.79)
                if floor:
                    rail(x,face+projection-.057,z,width,n<12 and (i+floor+n)%3!=0)
                    for s in [-1,1]:
                        if gallery and 0<=i+s<num:continue
                        box(clear,x+s*(width/2-.043),face+1,z+.55,.02,2,.97)
                        box(steel,x+s*(width/2-.043),face+1,z+1.07,.052,2,.05)
                if rng.random()<(.83 if floor==0 else .45):patio(x,face+1,z,width)
            for s in [-1,1]:
                if gallery and s==1 and i!=num-1:continue
                box(steel,x+s*(width/2-.088),face+projection-.196,2.932,.098,.098,5.86)
            tall=(i in ([1,3] if n==8 else [2] if n==10 else [1,4] if n==14 else []))
            d=face-setback
            if tall:
                box(boards[1],x,face-setback/2,10.52,3.27,setback,3.01)
                box(black,x,face-setback/2,12.05,3.41,setback+.13,.086)
                window(x,face,10.57,1.38,1.82)
            else:
                window(x,d,10.38,2.61,1.9)
                rail(x,face-.08,9.12,bay,False)
            if gallery or n==14 or i==(n//2)%num:
                cap=12 if (gallery and i<5) or (n==14 and tall) else 9
                box(soffit,x,face+1.11,cap,width,2.4,.15)
                box(black,x,face+2.3,cap,width,.102,.16)
                for s in [-1,1]:box(steel,x+s*(width/2-.088),face+projection-.196,(cap+6)/2,.08,.08,cap-6)
            if i and not gallery:box(black,x-bay/2,face+.103,4.53,.091,.119,9.07)
        if side==-1:sn,cs=-sn,-cs
    # Short end walls. The end entrance at no. 12 is visible in FINN photo 13.
    sn,cs=-cs,sn
    for end in [1,-1]:
        if end==-1:sn,cs=-sn,-cs
        if n==12 and end==1:
            box(white,0,length/2,4.52,depth,.12,9.04)
            window(0,length/2+.075,1.21,1.64,2.26)
            box(black,0,length/2+.79,2.63,3.828,1.69,.172)
        else:
            for floor in range(3):
                for x in [-3.52,.1,3.48]:window(x,length/2,1.38+floor*3,1.22,1.58)
for mat,(verts,faces,uv) in batches.items():
    if not verts:continue
    mesh=bpy.data.meshes.new(mat.name)
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(mat)
    layer=mesh.uv_layers.new(name='UVMap')
    for item,v in zip(layer.data,uv):item.uv=v
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(mat.name,mesh))
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'asset-workspace/Smedhagen-gatefasader.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(root/'apps/world-viewer/public/assets/landmarks/smedhagen.glb'),export_format='GLB')
