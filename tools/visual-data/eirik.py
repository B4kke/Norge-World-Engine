"""Original clothed character from three orthographic body views and two head views.
Blender 4.5 background authoring only. No source meshes or skeletons required.
"""
import bpy
from math import asin,sin,cos,exp,pi,sqrt,atan2
from mathutils import Vector
from pathlib import Path
from bisect import bisect_right

OUT=Path(__file__).resolve().parents[2]/'asset-workspace/humans/eirik'
# Factory reset only inside an isolated command-line process.
if not bpy.app.background:
    raise RuntimeError('Use blender -b --python eirik.py in a separate process')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
prefs.refresh_devices()
for d in prefs.devices:
    d.use=d.type=='OPTIX'
scene.cycles.device='GPU' if any(d.use for d in prefs.devices) else 'CPU'
scene.cycles.samples=2
S=.00187
def pos(x,y,v):
    return (x*S,y*S,(1008-v)*S)
def clamp(t,a=0,b=1):
    return min(b,max(a,t))
def smooth(a,b,t):
    t=clamp((t-a)/(b-a))
    return t*t*(3-2*t)
def gauss(x,w):
    return exp(-(x/w)**2)
def interp(rows,v):
    # Piecewise cubic cross sections with monotone tangents at extrema.
    i=max(0,min(len(rows)-2,bisect_right([r[0] for r in rows],v)-1))
    a,b,c,d=rows[max(0,i-1)],rows[i],rows[i+1],rows[min(len(rows)-1,i+2)]
    h=c[0]-b[0]
    t=clamp((v-b[0])/h)
    vals=[]
    for k in range(1,len(b)):
        p=(c[k]-a[k])/(c[0]-a[0]) if (b[k]-a[k])*(c[k]-b[k])>0 else 0
        q=(d[k]-b[k])/(d[0]-b[0]) if (d[k]-c[k])*(c[k]-b[k])>0 else 0
        vals.append(b[k]+(c[k]-b[k])*t*t*(3-2*t)+h*t*(1-t)*(p*(1-t)-q*t))
    return vals

head=bpy.data.images.load(str(OUT/'head.png'))
field=bpy.data.images.load(str(OUT/'field.png'))
atlas=bpy.data.images.new('Eirik diffuse',4096,4096,alpha=False)
def projection(image):
    mat=bpy.data.materials.new('View transfer '+image.name)
    mat.use_nodes=True
    tree=mat.node_tree
    nodes=tree.nodes
    nodes.clear()
    link=tree.links.new
    mix=nodes.new('ShaderNodeMixRGB')
    attr=nodes.new('ShaderNodeAttribute')
    attr.attribute_name='Blend'
    link(attr.outputs['Fac'],mix.inputs[0])
    for i,name in enumerate(['Front','Return']):
        uv=nodes.new('ShaderNodeUVMap')
        uv.uv_map=name
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=image
        link(uv.outputs[0],tex.inputs[0])
        link(tex.outputs[0],mix.inputs[i+1])
    emit=nodes.new('ShaderNodeEmission')
    link(mix.outputs[0],emit.inputs[0])
    link(emit.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs[0])
    bake=nodes.new('ShaderNodeTexImage')
    bake.image=atlas
    nodes.active=bake
    return mat
portrait=projection(head)
clothes=projection(field)
objects=[]
def loft(name,rect,material,n,m,evaluate,weights,cap=True):
    # Every surface has its own continuous atlas island, seam at rear.
    verts=[]; uv=[]; coverage=[]; faces=[]; groups=[]
    for j in range(m+1):
        for i in range(n):
            p,a,b,f=evaluate(2*pi*(i/n-.5),j/m)
            verts.append(pos(*p))
            uv.append((a,b))
            coverage.append(clamp(f))
            groups.append(weights(p) if callable(weights) else {weights:1})
    for j in range(m):
        for i in range(n):
            a=j*n+i
            b=j*n+(i+1)%n
            faces.append((a,a+n,b+n,b))
    if cap:
        faces.extend([tuple(range(n)),tuple(range(m*n,(m+1)*n))[::-1]])
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new('Eirik.'+name,mesh)
    scene.collection.objects.link(ob)
    objects.append(ob)
    mesh.materials.append(material)
    for poly in mesh.polygons:
        poly.use_smooth=len(poly.vertices)==4
    blend=mesh.attributes.new('Blend','FLOAT','POINT')
    blend.data.foreach_set('value',coverage)
    for k,layer in enumerate(('Front','Return','Atlas')):
        channel=mesh.uv_layers.new(name=layer)
        for poly in mesh.polygons:
            seam=poly.index%n==n-1
            for li in poly.loop_indices:
                vi=mesh.loops[li].vertex_index
                if k<2:
                    u,v=uv[vi][k]
                    coord=(u/1536,1-v/1024)
                else:
                    j,i=divmod(vi,n)
                    x,y,w,h=rect
                    if len(poly.vertices)>4:
                        # Reserve two small disks in the island margins.
                        t=2*pi*i/n
                        coord=((x+w*.5+3*sin(t))/2048,1-(y+(h+4 if j else -4)+3*cos(t))/2048)
                    else:
                        u=1 if seam and i==0 else i/n
                        coord=((x+w*u)/2048,1-(y+h*j/m)/2048)
                channel.data[li].uv=coord
    mesh.uv_layers.active_index=2
    mesh.uv_layers[2].active_render=True
    for i,dct in enumerate(groups):
        for bone,w in dct.items():
            if w>0:
                vg=ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
                vg.add([i],w,'REPLACE')
    return ob

# The front camera is calibrated to a 63.5 mm interpupillary distance.
def headpos(x,y,v):
    return x*.165,(y-1160)*.165,80+(v-396)*.165

# Vertical section, half breadth, frontal plate, occiput, nasal bridge depth.
skull=[
 (110,112,987,1290,0),(200,207,890,1410,0),(258,236,867,1460,0),
 (311,245,854,1480,0),(346,247,850,1480,0),(370,248,861,1476,1),
 (395,247,875,1470,9),(420,246,879,1465,23),(448,244,877,1462,42),
 (485,238,879,1450,72),(514,233,880,1447,91),(525,231,879,1440,88),
 (541,228,877,1428,64),(553,226,869,1415,19),(566,225,852,1405,4),
 (596,224,829,1381,0),(611,222,830,1360,0),(625,221,841,1341,0),
 (633,220,850,1321,0),(644,218,846,1297,0),(662,215,854,1270,0),
 (684,212,846,1240,0),(716,199,836,1200,0),(745,168,833,1162,0),
 (772,134,842,1128,0),(800,88,876,1074,0),(812,42,924,1032,0),(816,2,968,977,0)]
def face(t,r):
    v=110+706*r
    w,fr,back,nose=interp(skull,v)
    back=min(back,1200+smooth(110,475,v)*237)
    w*=.7+.3*smooth(145,324,v)
    x=w*sin(t)
    a=abs(x)
    # Restrict the depth of lip and moustache folds to the muzzle.
    base=interp([(110,987),(258,867),(351,860),(474,880),(545,878),(603,870),(688,865),(746,848),(812,924)],v)[0]
    fr+=(base-fr)*smooth(60,174,a)*smooth(420,555,v)*(1-smooth(701,791,v))
    y=(fr+back)/2-(back-fr)/2*cos(t)
    if cos(t)>0:
        # Flatter frontal plane and rounded zygomatic arch. The bridge,
        # alae, orbital rims and orbicularis have separate relief.
        y-=26*sin(t)**2*cos(t)**2*3
        y-=nose*gauss(a,32+13*gauss(v-522,28))
        y-=29*gauss(a-41,19)*gauss(v-531,19)
        y+=10*gauss(a-33,12)*gauss(v-537,6)
        y+=24*gauss(a-107,65)*gauss(v-398,32)
        y-=11*gauss(a-107,47)*gauss(v-397,16)
        y-=14*gauss(a-106,76)*gauss(v-355,22)
        y-=15*gauss(a-137,58)*gauss(v-472,56)
        y+=4*gauss(a-102,24)*gauss(v-626,43)
        y-=7*gauss(a-41,42)*gauss(v-648,11)
        y+=5*gauss(a,8)*gauss(v-576,25)
    # Keep the side projection away from the lips and eye sockets.
    f=smooth(.46,.89,abs(sin(t))) if cos(t)>0 else 1
    side=min(y,1400)
    sy=v-10*smooth(400,780,v)
    if y>1160:
        k=smooth(1160,1205,y)
        side+=k*(1310+(y-1160)*.34-side)
        sy+=k*(610+(v-451)*.48-sy)
    return headpos(x,y,v),(381+x*.988,v),(side,sy),f
loft('Face',(10,12,1490,690),portrait,224,174,face,'head')

# Conformal glossy eye surfaces within the lid openings, using the same
# front projection as the surrounding skin. Local bulge adds corneal relief.
def facial_point(x,v):
    w=interp(skull,v)[0]
    return face(asin(clamp(x/w,-.999,.999)),(v-110)/706)[0]
for sign in [-1,1]:
    def cornea(t,r):
        t=-t
        rad=.006+.994*r
        x=sign*107+rad*43*cos(t)
        v=396+rad*10*sin(t)+1.7*rad*sign*cos(t)
        X,Y,Z=facial_point(x,v)
        Y-=.165*(.65+3.2*(1-rad*rad))
        return (X,Y,Z),(381+.988*x,v),(381+.988*x,v),0
    loft('Eye'+str(sign),(1520+(sign+1)*121,1040,220,62),portrait,56,12,cornea,'head',False)

# Ears with a projecting helix, recessed concha and distinct lobe.
for sign in (-1,1):
    def ear(t,r):
        v=378+185*r
        width=sin(pi*r)**.49
        x=sign*(244+17*width-22*r)+34*width*sin(t)
        y=1235-37*r-49*width*cos(t)
        x+=sign*width*(5*gauss(y-1260,15)-10*gauss(y-1214,22)*gauss(v-466,35))
        return headpos(x,y,v),(380+x*.975,v+19),(y,v),smooth(.05,.65,sign*sin(t))
    loft('Ear'+str(sign),(1520+(sign+1)*128,12,240,185),portrait,44,36,ear,'head')

# Separate crown and rolled watch-cap rib. Lower edge slopes down the nape.
def hat(t,r,band=False):
    course=cos(t)
    if band:
        rad=.985+.047*sin(pi*r)**.56+.004*cos(112*t)
        v=276-149*course+122*r
        y=1176-322*rad*course
    else:
        theta=.002+r*1.61
        rad=sin(theta)**.9
        y=1176+54*cos(theta)-322*rad*course
        v=333-319*cos(theta)-140*course*rad**2
    x=284*rad*sin(t)
    u=374+263*rad*sin(t)
    vv=149+80*r+70*(abs(x)/300)**3 if band else 41+122*r+94*r*(abs(x)/300)**2
    su=clamp(y,889,1468)
    sv=146+.345*(su-880)+87*r if band else 58+158*r+81*r*(su-1190)/315
    if cos(t)<0:
        k=smooth(0,-.85,cos(t))
        su+=k*(1173-265*sin(t)-su)
        sv+=k*((268+66*r if band else 58+168*r)-sv)
    if band:
        su=clamp(su,921,1410)
        sv=154+.30*(su-930)+62*r
    return headpos(x,y,v),(u,vv),(su,sv),smooth(.75,.13,cos(t))
loft('Crown',(10,722,1490,252),portrait,144,40,hat,'head')
loft('Cuff',(10,994,1490,140),portrait,256,24,lambda t,r:hat(t,r,True),'head')

# Body coordinates in the three orthographic views of the field outfit.
def blend_weights(before,after,v,start,end):
    q=smooth(start,end,v)
    return {before:1-q,after:q}
def torso_weights(p):
    return blend_weights('chest','pelvis',p[2],345,469)
def tube(name,rect,rows,weight,mapper,fold=0,n=60,m=48):
    # Each section describes row, horizontal axis, half width, near/far depth.
    def surface(t,r):
        v=rows[0][0]+r*(rows[-1][0]-rows[0][0])
        axis,w,fr,back=interp(rows,v)
        dr=fold*sin(pi*r)**.4*(.64*sin(.19*v+2*sin(t*2)+.055*v*cos(t))+.36*cos(.32*v+3*t))
        x=axis+(w+dr)*sin(t)
        y=(fr+back)/2-((back-fr)/2+dr)*cos(t)
        a,b,f=mapper(t,r,x,y,v,axis,w)
        return (x,y,v),a,b,f
    return loft(name,rect,clothes,n,m,surface,weight)

def neck(t,r):
    w,fr,back=interp([(0,165,1030,1410),(.45,200,1015,1432),(1,245,910,1450)],r)
    x=w*sin(t)
    y=(fr+back)/2-(back-fr)/2*cos(t)
    v=529+r*515
    return headpos(x,y,v),(380+x*.57,clamp(820+(v-700)*.44,825,944)),(1240+100*cos(t),clamp(652+(v-800)*.4,589,751)),smooth(.82,.06,cos(t))
loft('Neck',(1520,220,490,284),portrait,72,30,neck,
     lambda p:blend_weights('head','chest',p[2],111,179))

def shell_uv(t,r,x,y,v,axis,w):
    limit=clamp(46+(v-157)*1.12,44,89)
    u=clamp(x*.94,-limit,limit)
    u*=.89+.11*smooth(184,245,v)
    return (281+u,clamp(v,192,502)),(1254-u,clamp(v+8*r,181,512)),smooth(.24,-.23,cos(t))
tube('Shell',(10,1154,673,374),[
 (165,0,45,-37,46),(177,0,70,-44,54),(206,0,113,-57,71),
 (243,0,115,-71,81),(288,0,104,-78,82),(324,0,98,-80,82),
 (367,0,93,-85,78),(417,0,99,-87,75),(471,0,104,-86,78),
 (501,0,108,-85,76),(510,0,109,-85,76),(515,0,101,-81,70)
 ],torso_weights,shell_uv,2.6,96,94)
# The shell frames a separate dark base layer at the throat.
def collar(t,r):
    w=52+12*r
    x=w*sin(t)
    front=max(0,cos(t))
    y=2-(54+10*r)*cos(t)
    v=139+66*front**9+r*(40-32*front**9)
    a=140+clamp(abs(x)/65)*64+24*r
    # Sample the orange lapel rather than the skin in the open V.
    return (x,y,v),(214+19*sin(t),230+90*r),(1254-x*.72,146+17*r),smooth(.85,.46,cos(t))
loft('Collar',(1520,526,487,85),clothes,90,18,collar,'chest',False)
def under(t,r):
    w=40+10*r
    v=155+11*max(0,cos(t))**2+33*r
    x=w*sin(t)
    return (x,-(43+13*r)*cos(t),v),(280+9*sin(t),192+8*r),(286,194),0
loft('Underlayer',(1520,915,470,95),clothes,64,18,under,'chest',False)

# Folded binding follows the top of the curved collar, including its V.
def binding(t,r):
    p,_,_,_=collar(t,0)
    a=2*pi*r
    return (p[0]+1.24*sin(t)*cos(a),p[1]-1.24*cos(t)*cos(a),p[2]+1.24*sin(a)),(224+9*sin(t),261+6*r),(311,277),.42
loft('Binding',(1530,1136,468,32),clothes,160,10,binding,'chest',False)

for sign in (1,-1):
    side='.L' if sign>0 else '.R'
    dx=0 if sign>0 else 1
    def limb_uv(t,r,x,y,v,axis,w):
        # Separate projection per limb protects the inside of elbows and knees.
        u=axis+(x-axis)*.48
        u-=sign*(10*gauss(v-221,40)+5*gauss(v-493,31))
        return (278+u,clamp(v,220,507)),(1253-u,clamp(v+7*r,241,508)),smooth(.3,-.32,cos(t))
    def arm_weights(p):
        return blend_weights('upperarm'+side,'forearm'+side,p[2],322,394)
    tube('Sleeve'+side,(701+282*dx,1154,265,367),[
        (199,sign*101,5,-23,25),(217,sign*111,24,-38,43),
        (247,sign*119,37,-43,46),(294,sign*131,36,-37,42),
        (345,sign*141,34,-32,45),(369,sign*147,32,-35,43),
        (417,sign*167,29,-42,22),(465,sign*184,25,-48,6),
        (502,sign*194,22,-56,-8),(515,sign*194,21,-59,-12)],
        arm_weights,limb_uv,2.7,52,78)
    def hand_uv(t,r,x,y,v,axis,w):
        px=sign*(x-axis)
        return (273+sign*(193+px*.46),clamp(v,520,547)),(1254-sign*(192+px*.35),clamp(v,527,544)),smooth(.2,-.2,cos(t))
    tube('Glove'+side,(1520+244*dx,637,220,137),[
        (508,194*sign,16,-55,-18),(526,194*sign,19,-60,-14),
        (547,194*sign,21,-67,-13),(563,194*sign,18,-66,-14)],
        'hand'+side,hand_uv,.6,36,18)
    for k in range(5):
        thumb=k==4
        a=194 if not thumb else 174
        y=-57+k*11 if not thumb else -53
        end=[596,603,599,589,575][k]
        start=526 if thumb else 555
        tube('Digit'+str(k)+side,(1520+dx*244+46*k,792,38,95),[
           (start,sign*a,8,y-7,y+7),(start+14,sign*(a+1),8,y-7,y+7),
           (end-5,sign*(a-8),6,y-5,y+5),(end,sign*(a-11),2,y-2,y+2)],
           'hand'+side,lambda t,r,x,y,v,a,w:((273+sign*197,534+r*27),(1254-sign*197,531+r*25),.5),0,16,12)
    def leg_uv(t,r,x,y,v,axis,w):
        u=axis+.62*(x-axis)
        return (276+u,clamp(v,522,928)),(1251-u,clamp(v+9,531,935)),smooth(.22,-.25,cos(t))
    def leg_weights(p):
        if p[2]<605:
            return blend_weights('pelvis','thigh'+side,p[2],480,578)
        return blend_weights('thigh'+side,'shin'+side,p[2],659,752)
    tube('Trouser'+side,(10+360*dx,1552,341,480),[
        (484,sign*41,45,-55,45),(514,sign*49,54,-65,65),
        (543,sign*53,57,-79,69),(575,sign*56,56,-73,52),
        (612,sign*59,52,-68,45),(666,sign*65,44,-65,42),
        (702,sign*69,39,-60,42),(740,sign*74,36,-56,47),
        (785,sign*77,38,-43,55),(843,sign*81,38,-33,55),
        (899,sign*85,35,-32,54),(927,sign*85,33,-31,50),
        (938,sign*85,32,-29,49)],leg_weights,leg_uv,2.7,60,88)
    def boot_uv(t,r,x,y,v,axis,w):
        # The leather sides and sole come from the profile view.
        vf=clamp(v,939,1002)
        return (275+sign*89+(x-axis)*.78,vf),(clamp(770+y,673,816),vf),smooth(.98,.58,cos(t))
    tube('Boot'+side,(750+409*dx,1560,388,183),[
        (910,sign*85,25,-28,41),(939,sign*85,27,-32,47),
        (954,sign*86,28,-50,50),(965,sign*88,28,-82,50),
        (975,sign*89,30,-103,51),(986,sign*90,31,-109,54),
        (995,sign*90,32,-110,55),(1005,sign*90,32,-108,54),
        (1008,sign*90,31,-102,52)],'boot'+side,boot_uv,.45,62,36)
# Bake view-dependent UV blends to ordinary portable glTF texture coordinates.
bpy.ops.object.select_all(action='SELECT')
bpy.context.view_layer.objects.active=objects[0]
# One temporary combined mesh prevents clearing the shared atlas between parts.
bpy.ops.object.duplicate()
bpy.ops.object.join()
proxy=bpy.context.object
bpy.ops.object.bake(type='EMIT',uv_layer='Atlas',margin=4)
proxy_mesh=proxy.data
bpy.data.objects.remove(proxy,do_unlink=True)
bpy.data.meshes.remove(proxy_mesh)
atlas.filepath_raw=str(OUT/'eirik-color.png')
atlas.file_format='PNG'
atlas.save()
atlas.pack()
for source in (head,field):
    source.pack()

def surface(name,rough,bump):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    tree=mat.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value=rough
    shader.inputs['Specular IOR Level'].default_value=.27
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=atlas
    tex.location=(-650,100)
    tree.links.new(tex.outputs[0],shader.inputs['Base Color'])
    relief=tree.nodes.new('ShaderNodeBump')
    relief.location=(-330,-140)
    relief.inputs['Distance'].default_value=bump
    relief.inputs['Strength'].default_value=.25
    tree.links.new(tex.outputs[0],relief.inputs['Height'])
    tree.links.new(relief.outputs[0],shader.inputs['Normal'])
    return mat
skin=surface('Eirik skin',.57,.00055)
fabric=surface('Eirik shell',.74,.0021)
corneal=surface('Eirik cornea',.29,.00001)
eye_shader=next(n for n in corneal.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
eye_shader.inputs['Coat Weight'].default_value=.19
eye_shader.inputs['Coat Roughness'].default_value=.095
knit=surface('Eirik knit',.86,.0016)
for ob in objects:
    mesh=ob.data
    for name in ['Front','Return']:
        mesh.uv_layers.remove(mesh.uv_layers[name])
    mesh.attributes.remove(mesh.attributes['Blend'])
    mesh.materials[0]=corneal if ob.name.startswith('Eirik.Eye') else skin if ob.name.startswith(('Eirik.Face','Eirik.Ear','Eirik.Neck')) else knit if ob.name in ('Eirik.Crown','Eirik.Cuff') else fabric
# Minimal metric rig. Local X is left and the character faces -Y.
bpy.ops.object.select_all(action='DESELECT')
arm=bpy.data.armatures.new('Eirik rig')
actor=bpy.data.objects.new('Eirik',arm)
scene.collection.objects.link(actor)
actor.select_set(True)
bpy.context.view_layer.objects.active=actor
bpy.ops.object.mode_set(mode='EDIT')
def joint(name,a,b,parent=None):
    bone=arm.edit_bones.new(name)
    bone.head=pos(*a)
    bone.tail=pos(*b)
    if parent:bone.parent=arm.edit_bones[parent]
joint('pelvis',(0,0,520),(0,0,419))
joint('chest',(0,0,419),(0,0,176),'pelvis')
joint('head',(0,0,145),(0,0,44),'chest')
for sign in (1,-1):
    side='.L' if sign>0 else '.R'
    hip=(sign*52,0,524)
    knee=(sign*69,-12,702)
    ankle=(sign*85,9,952)
    shoulder=(sign*101,0,223)
    elbow=(sign*145,5,360)
    wrist=(sign*194,-36,515)
    joint('thigh'+side,hip,knee,'pelvis')
    joint('shin'+side,knee,ankle,'thigh'+side)
    joint('boot'+side,ankle,(sign*89,-85,990),'shin'+side)
    joint('upperarm'+side,shoulder,elbow,'chest')
    joint('forearm'+side,elbow,wrist,'upperarm'+side)
    joint('hand'+side,wrist,(sign*190,-46,587),'forearm'+side)
bpy.ops.object.mode_set(mode='OBJECT')
for ob in objects:
    ob.parent=actor
    ob.modifiers.new('Eirik rig','ARMATURE').object=actor
    ob.select_set(True)
if '--preview' not in __import__('sys').argv:
    # glTF cannot describe the Cycles height chain. Do not let the
    # exporter incorrectly reuse the sRGB albedo as a tangent normal.
    for mat in (skin,fabric,knit,corneal):
        tree=mat.node_tree
        shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        tree.links.remove(shader.inputs['Normal'].links[0])
    bpy.ops.export_scene.gltf(filepath=str(OUT/'eirik.glb'),export_format='GLB',
        use_selection=True,export_apply=False,export_animations=False,
        export_image_format='WEBP',export_image_quality=94)
    for mat in (skin,fabric,knit,corneal):
        tree=mat.node_tree
        shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        bump=next(n for n in tree.nodes if n.type=='BUMP')
        tree.links.new(bump.outputs['Normal'],shader.inputs['Normal'])
# Render-only facial fibres grow from the actual cheek and jaw surface.
# The portable game mesh uses the beard albedo in the shared atlas.
import random
rng=random.Random(159)
fibres=bpy.data.curves.new('Copper beard','CURVE')
fibres.dimensions='3D'
fibres.bevel_depth=.000048
fibres.bevel_resolution=0
beard=bpy.data.objects.new('Beard detail',fibres)
scene.collection.objects.link(beard)
beard.parent=actor
beard.parent_type='BONE'
beard.parent_bone='head'
bpy.context.view_layer.update()
beard.matrix_world=__import__('mathutils').Matrix.Identity(4)
for color in [(.041,.018,.011),(.115,.054,.022),(.265,.141,.065),(.45,.37,.31)]:
    mat=bpy.data.materials.new('Whiskers')
    mat.use_nodes=True
    bsdf=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bsdf.inputs[0].default_value=(*color,1)
    bsdf.inputs['Roughness'].default_value=.54
    fibres.materials.append(mat)
for i in range(9500):
    x=rng.uniform(-218,218)
    a=abs(x)
    v=rng.uniform(502,795)
    stache=560+.0032*a*a<v<611+.002*a*a and a<107
    if not stache and (v<680-.0026*a*a or (a<78 and v<689)):continue
    if a>interp(skull,v)[0]-4:continue
    dx=(1 if x>0 else -1)*(rng.uniform(4,14) if stache else rng.uniform(-10,4))
    dh=rng.uniform(8,20)
    strand=fibres.splines.new('POLY')
    strand.material_index=rng.choices(range(4),weights=[30,43,22,5])[0]
    strand.points.add(3)
    for k,point in enumerate(strand.points):
        t=k/3
        px=x+dx*t+sin(pi*t)*rng.uniform(-1,1)
        pv=v+dh*t
        X,Y,Z=facial_point(px,pv)
        point.co=(*pos(X,Y-.165*(.45+2.7*t),Z),1)
        point.radius=1-.94*t*t

world=bpy.data.worlds.new('Overcast')
world.use_nodes=True
scene.world=world
bg=next(n for n in world.node_tree.nodes if n.type=='BACKGROUND')
bg.inputs[0].default_value=(.41,.46,.52,1)
bg.inputs[1].default_value=.46
def aim(ob,at):
    ob.rotation_euler=(Vector(at)-ob.location).to_track_quat('-Z','Y').to_euler()
for name,power,size,point in [('Window',58,2.2,(-1.1,-1.45,2.4)),('Rim',52,1.2,(1.2,.9,2.1)),('Fill',19,2,(1,-1,1.3))]:
    light=bpy.data.lights.new(name,'AREA')
    light.energy=power
    light.shape='DISK'
    light.size=size
    ob=bpy.data.objects.new(name,light)
    scene.collection.objects.link(ob)
    ob.location=point
    aim(ob,(0,0,1.54))
cam=bpy.data.objects.new('Portrait',bpy.data.cameras.new('Portrait'))
scene.collection.objects.link(cam)
scene.camera=cam
cam.data.lens=95
scene.cycles.use_denoising=True
scene.cycles.samples=40
scene.render.resolution_percentage=100
scene.render.resolution_x=896
scene.render.resolution_y=1120
scene.view_settings.view_transform='AgX'
scene.view_settings.exposure=-.11
for title,a,dist,height in [('portrait',.23,1.05,1.702),('profile',1.18,1.05,1.702),('outfit',.29,5.61,.94),('back',2.76,5.61,.94)]:
    cam.location=(dist*sin(a),-dist*cos(a),height+.025)
    aim(cam,(0,-.02,height))
    scene.render.filepath=str(OUT/(title+'.png'))
    if title=='portrait' and '--preview' not in __import__('sys').argv:
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Eirik.blend'),compress=True)
    bpy.ops.render.render(write_still=True)
