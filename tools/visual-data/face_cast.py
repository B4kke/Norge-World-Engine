"""Blender 4.5. Project synthetic skin references into the MakeHuman UV set.
Run in background with --python face_cast.py -- <cast ids>. Needs portrait-v3.
"""
import bpy
import sys
from pathlib import Path
from math import hypot, exp
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).resolve().parent))
from refine_cast import runtime
BASE = ROOT/'asset-workspace/humans'
OUT = BASE/'portrait-v4'
# Pixel landmarks in the generated calibration sheet: eye midpoint, half
# separation, nose tip, nasal base, lip line, half mouth width and chin.
LANDMARKS = {
    'hero_male': (266,196,75,272,303,361,68,484),
    'ingrid': (774,204,79,289,322,377,63,480),
    'older_man': (1292,195,80,273,307,368,69,479),
    'young_man': (266,698,80,786,818,874,69,994),
    'middle_woman': (775,710,80,795,828,891,64,999),
}


def smooth(a,b,t):
    q=max(0,min(1,(t-a)/(b-a)))
    return q*q*(3-2*q)


def project(mesh, cid, eye):
    # All five share MPFB topology. Pin the projection to anatomical landmarks
    # instead of assuming the same face proportions or stature across actors.
    cx,cy,gap,nose,base,mouth,width,chin=LANDMARKS[cid]
    verts=mesh.vertices
    z=lambda i: verts[i].co.z
    anchors=[(z(747),chin),(z(494),mouth),(z(317),base),(z(294),nose),(eye.z,cy)]
    uv=mesh.uv_layers.new(name='Portrait')
    blend=mesh.attributes.new('Coverage','FLOAT','POINT')
    coords={}
    for v in verts:
        x,y,h=v.co
        if h<z(747)-.006 or y>eye.y+.064:
            continue
        py=cy-(h-eye.z)*gap/eye.x
        for (low,a),(high,b) in zip(anchors,anchors[1:]):
            if low<=h<high:
                py=a+(b-a)*(h-low)/(high-low)
        t=smooth(z(494),z(294),h)
        scale=(1-t)*width/verts[7286].co.x+t*gap/eye.x
        px=x*scale
        coords[v.index]=((cx+px)/1536,1-py/1024)
        # Protect eyeballs, brow cards, hairline, oral cavity and ears.
        dist=hypot((abs(px)-gap)/43,(py-cy)/19)
        weight=smooth(.91,1.52,dist)
        brow=smooth(20,40,cy-py)*(1-smooth(49,74,cy-py))
        weight*=1-.91*brow*smooth(10,47,abs(px))*(1-smooth(103,146,abs(px)))
        weight*=smooth(175,115,abs(px))*smooth(-165,-98,py-cy)
        weight*=smooth(chin,chin-33,py)*smooth(eye.y+.053,eye.y+.012,y)
        weight*=1-.84*smooth(7,1,abs(py-mouth))*(1-smooth(width*.6,width,abs(px)))
        blend.data[v.index].value=.84*weight
    for loop in mesh.loops:
        uv.data[loop.index].uv=coords.get(loop.vertex_index,(cx/1536,1-cy/1024))
    mesh.uv_layers.active_index=0
    mesh.uv_layers[0].active_render=True


def skin_nodes(body):
    for mat in body.data.materials:
        for group in mat.node_tree.nodes:
            if group.type=='GROUP':
                for node in group.node_tree.nodes:
                    if node.type=='TEX_IMAGE' and node.image and 'skin' in node.image.name.lower():
                        yield node


def bake(scene, body, cid, eye):
    import bmesh
    working=body.copy()
    working.data=body.data.copy()
    scene.collection.objects.link(working)
    working.modifiers.clear()
    mesh=working.data
    project(mesh,cid,eye)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    group=body.vertex_groups['body'].index
    deform=bm.verts.layers.deform.active
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if group not in v[deform]],context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.clear()
    mat=bpy.data.materials.new('Skin transfer')
    mesh.materials.append(mat)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    link=mat.node_tree.links.new
    def sample(im,channel):
        coord=nodes.new('ShaderNodeUVMap')
        coord.uv_map=channel
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=im
        link(coord.outputs[0],tex.inputs[0])
        return tex.outputs[0]
    old=next(skin_nodes(body)).image
    reference=bpy.data.images.load(str(OUT/'reference.png'))
    factor=nodes.new('ShaderNodeAttribute')
    factor.attribute_name='Coverage'
    mix=nodes.new('ShaderNodeMixRGB')
    link(factor.outputs['Fac'],mix.inputs[0])
    link(sample(old,'UVMap'),mix.inputs[1])
    link(sample(reference,'Portrait'),mix.inputs[2])
    em=nodes.new('ShaderNodeEmission')
    link(mix.outputs[0],em.inputs[0])
    link(em.outputs[0],nodes.new('ShaderNodeOutputMaterial').inputs[0])
    target=bpy.data.images.new(cid+'_skin',3072,3072,alpha=False)
    dest=nodes.new('ShaderNodeTexImage')
    dest.image=target
    nodes.active=dest
    bpy.ops.object.select_all(action='DESELECT')
    working.select_set(True)
    bpy.context.view_layer.objects.active=working
    scene.cycles.samples=1
    bpy.ops.object.bake(type='EMIT',margin=10,uv_layer='UVMap')
    target.filepath_raw=str(OUT/(cid+'_skin.png'))
    target.file_format='PNG'
    target.save()
    bpy.data.objects.remove(working,do_unlink=True)
    bpy.data.meshes.remove(mesh)
    bpy.data.materials.remove(mat)
    bpy.data.images.remove(reference)
    return target


def sculpt(body, eyes, eye, prefix, cid):
    # Small coherent rest-shape offsets. Preserve the MPFB topology, UV seams
    # and weights. Deform lashes and brows in the same space as the face.
    side, smile, lift, fullness = {
        'hero_male': (1, .0016, .0010, .0012),
        'older_man': (-1, .0007, .0014, -.0018),
        'young_man': (1, .0029, .0012, .0007),
        'ingrid': (-1, .0032, .0015, .0014),
        'middle_woman': (1, .0019, .0011, .001),
    }[cid]
    mouth=body.data.vertices[494].co.z
    corner=body.data.vertices[7286].co.x
    for ob in bpy.context.scene.objects:
        if ob!=body and not ob.name.startswith((prefix+'.eyebrow',prefix+'.eyelashes')):
            continue
        for vert in ob.data.vertices:
            x,y,z=vert.co
            if z<mouth-.05 or y>eye.y+.055:
                continue
            def zone(px,pz,w,h):
                return exp(-((abs(x)-px)/w)**2-((z-pz)/h)**2)
            handed=side*(1 if x>0 else -1)
            crease=zone(corner,mouth,.016,.017)
            cheek=zone(.049,eye.z-.039,.022,.026)
            brow=zone(.036,eye.z+.018,.027,.011)
            lid=zone(eye.x,eye.z+.004,.015,.005)
            vert.co.z+=smile*(1+.35*handed)*crease+lift*handed*brow-.00065*lid
            vert.co.y+=.0018*crease-fullness*cheek-.00025*lid
            vert.co.x+=side*.00085*zone(0,eye.z-.039,.013,.019)
    shader=next(n for n in eyes.data.materials[0].node_tree.nodes if n.type=='GROUP')
    shader.inputs['EyeWhiteColor'].default_value=(.56,.50,.46,1)
    shader.inputs['OuterLayerRoughness'].default_value=.085
    shader.inputs['PupilSize'].default_value=.28
    shader.inputs['IrisToEyeWhiteRelation'].default_value=.435
    shader.inputs['IrisBumpStrength'].default_value=.14
    if cid in ('ingrid','young_man'):
        shader.inputs['IrisMajorColor'].default_value=(.068,.031,.013,1)
        shader.inputs['IrisMinorColor'].default_value=(.22,.116,.044,1)


def build(cid):
    bpy.ops.wm.open_mainfile(filepath=str(BASE/'portrait-v3'/(cid+'.blend')))
    scene=bpy.context.scene
    prefix='nwe_'+cid
    body=bpy.data.objects[prefix+'.body']
    eyes=bpy.data.objects[prefix+'.high-poly']
    front=min((v.co for v in eyes.data.vertices if v.co.x>0),key=lambda p:p.y)
    eye=Vector((front.x,front.y,front.z))
    print('Landmark',cid,eye,flush=True)
    skin=bake(scene,body,cid,eye)
    for node in skin_nodes(body):
        node.image=skin
    skin.pack()
    sculpt(body,eyes,eye,prefix,cid)
    scene.cycles.samples=64
    scene.view_settings.exposure=-.76
    scene.render.filepath=str(OUT/(cid+'.png'))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(cid+'.blend')),compress=True)
    bpy.ops.render.render(write_still=True)
    scene.camera.location=(.70,-.93,eye.z+.013)
    scene.camera.rotation_euler=(Vector((0,-.065,eye.z-.026))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(OUT/(cid+'-side.png'))
    bpy.ops.render.render(write_still=True)
    hair=next(o for o in scene.objects if o.name.startswith((prefix+'.short',prefix+'.long',prefix+'.ponytail')))
    runtime(scene,prefix,hair,OUT/(cid+'.glb'))


for cid in sys.argv[sys.argv.index('--')+1:]:
    build(cid)
