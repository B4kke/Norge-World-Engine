"""Run in the Nannestad facade study after build_school.school_study."""
import json
from math import hypot,cos,sin,atan2
from pathlib import Path
import bpy
from mathutils import Vector


def school_wings(root):
    scene=bpy.context.scene
    if not scene.name.startswith('Nannestad • skole') or len(scene.objects)!=26:
        raise RuntimeError('Select the original 26-object school study')
    out=Path(root)/'asset-workspace/Nannestad-vgs-smedstuvegen.blend'
    if out.exists():
        raise FileExistsError(out)
    study=scene.collection.children[0]
    volumes=bpy.data.collections.new('03 • Skolefløyer fra høydemodell')
    study.children.link(volumes)
    data=json.loads((Path(root)/'engine/world/nannestad/wings.json').read_text())
    wings=data['wings']['osm:way:282119691']
    def material(name):
        return next(m for m in bpy.data.materials if m.name==name)
    frame=material('Børstet aluminium')
    metal=material('Beslag')
    glass=[material('Isolerglass '+str(i)) for i in range(3)]
    brick=material('Lys tegl 4')
    cement=material('Betong')
    def mesh(name,points,faces,materials,indices,uv=None):
        geom=bpy.data.meshes.new(name)
        geom.from_pydata(points,[],faces)
        for m in materials:
            geom.materials.append(m)
        for face,slot in zip(geom.polygons,indices):
            face.material_index=slot
        if uv:
            layer=geom.uv_layers.new(name='UVMap')
            for loop in geom.loops:
                layer.data[loop.index].uv=uv[loop.vertex_index]
        geom.update()
        o=bpy.data.objects.new(name,geom)
        volumes.objects.link(o)
        return o
    def local(pt):
        dx=pt[0]-611900.76
        dy=pt[1]-6677666.23
        norm=hypot(5.96,5.26)
        return (-(dx*5.96+dy*5.26)/norm,(dx*5.26-dy*5.96)/norm)
    def signed(poly):
        return sum(x*b-y*a for (x,y),(a,b) in zip(poly,poly[1:]+poly[:1]))
    def contains(x,y,poly):
        return sum((b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a
                   for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]))%2
    polygons=[[local(pt) for pt in part['polygon'][:-1]] for part in wings]
    batches={}
    def block(label,x,y,z,w,d,h,nx,ny,mat):
        verts,faces,mats,ids=batches.setdefault(label,([],[],[],[]))
        n=len(verts)
        for k in [-1,1]:
            for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                verts.append((x-ny*i*w/2-nx*j*d/2,y+nx*i*w/2-ny*j*d/2,z+k*h/2))
        if mat not in mats:
            mats.append(mat)
        for face in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            faces.append(tuple(n+i for i in face))
            ids.append(mats.index(mat))
    for index,(part,poly) in enumerate(zip(wings,polygons)):
        h=part['height_m']
        levels=part['levels']
        if signed(poly)<0:
            poly.reverse()
        points=[(x,y,h) for x,y in poly]
        faces=[tuple(range(len(poly)))]
        slots=[1]
        uv=[(x/4,y/4) for x,y in poly]
        for (x,y),(a,b) in zip(poly,poly[1:]+poly[:1]):
            width=hypot(a-x,b-y)
            if width<.006:
                continue
            nx,ny=(b-y)/width,(x-a)/width
            cx,cy=(x+a)/2,(y+b)/2
            n=len(points)
            points.extend([(x,y,-1.15),(a,b,-1.15),(a,b,h),(x,y,h)])
            uv.extend([(0,-1.15/4),(width/4,-1.15/4),(width/4,h/4),(0,h/4)])
            faces.append((n,n+1,n+2,n+3))
            slots.append(0)
            if hypot(cx,cy)<1:
                continue
            def bar(label,u,v,z,w,d,height,mat):
                block(label,cx-ny*u+nx*v,cy+nx*u+ny*v,z,w,d,height,nx,ny,mat)
            bar('Gesims',0,0,h,width+.075,.22,.135,metal)
            bar('Grunnmur',0,.02,.075,width,.063,.36,cement)
            if width<2.3:
                continue
            # Nannestad_videregaende_skole.jpg, view from Smedstuvegen.
            equipment=index==1 and 17<cy<28 and 12<cx<33 and ny<-.4
            if equipment or (index==2 and abs(cy-36.2)<.5 and width>12):
                bar('Teknisk etasje',0,.062,h-1.8,width,.16,3.56,cement)
                for j in range(1,9):
                    bar('Teknisk etasje',0,.15,h-.42*j,width,.036,.027,metal)
                spans=int(width/3.54)
                for j in range(-spans,spans+1):
                    bar('Teknisk etasje',j*1.77,.15,h-1.8,.024,.033,3.55,metal)
                if not equipment:
                    continue
            if index==5 and abs(cy-32.9)<.5 and width>20:
                for u in (-5.3,.32,5.94):
                    bar('Fyllingsfelt',u,.064,3.6,3.82,.13,4.84,metal)
                    for z in (1.88,5.51):
                        bar('Vindusrammer',u,.14,z,3.78,.13,1.72,frame)
                        for j in (-1,0,1):
                            bar('Vindusglass',u+j*1.24,.224,z,1.15,.04,1.54,glass[j+1])
                        bar('Vannbrett',u,.18,z-.89,3.9,.38,.14,frame)
                    bar('Fyllingsfelt',u,.143,3.7,3.85,.14,1.76,cement)
                    for j in range(-6,7):
                        bar('Fyllingsfelt',u+j*.293,.22,3.7,.024,.035,1.76,metal)
                continue
            if levels==4:
                bar('Teknisk etasje',0,.03,h-1.45,width,.08,2.78,frame)
                for j in range(8):
                    bar('Teknisk etasje',0,.086,h-.22-j*.35,width,.039,.024,metal)
            for storey in range(min(levels,2 if equipment else 3)):
                z=(storey+.52)*h/levels
                bays=max(1,round(width/3.8))
                for j in range(bays):
                    u=width*((j+.5)/bays-.5)
                    px=cx-ny*u+nx*.35
                    py=cy+nx*u+ny*.35
                    if any(k!=index and wings[k]['height_m']>z and contains(px,py,p) for k,p in enumerate(polygons)):
                        continue
                    if abs(px)<4.35 and py<1:
                        continue
                    w=width/bays*.69
                    bar('Vindusrammer',u,.043,z,w+.14,.105,1.85,frame)
                    bar('Vindusglass',u,.102,z,w,.04,1.72,glass[(index+j*7+storey)%3])
                    for sign in [-1,1]:
                        bar('Midtposter',u+sign*w/6,.137,z,.045,.065,1.78,frame)
                    bar('Vannbrett',u,.094,z-.948,w+.29,.32,.065,frame)
                    bar('Persiennekasser',u,.095,z+.87,w+.18,.25,.156,metal)
                    if (j+index*3+storey*5)%7==2:
                        bar('Solskjerming',u,.166,z+.56,w+.04,.028,.46,cement)
        mesh('Fløy %02d • %.2f m'%(index+1,h),points,faces,[brick,metal],slots,uv)
    for label,params in batches.items():
        mesh(label,*params)
    for obj in study.objects:
        if obj.name.startswith(('Vindfang','Tak over inngang','Dør','Trinn')):
            obj.location=(-.88,-1.38,0)
    scene.camera.location=(-12,-37,6)
    scene.camera.rotation_euler=(Vector((-.2,1.5,5.6))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera.data.lens=39
    scene.render.resolution_x=1440
    scene.render.resolution_y=840
    floor=next(o for o in scene.objects if o.name.startswith('Dekke'))
    floor.scale=(4,4,1)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            region=space.region_3d
            region.view_location=(0,3,5.3)
            region.view_distance=32
            region.view_rotation=scene.camera.rotation_euler.to_quaternion()
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(Path(root)/'apps/world-viewer/public/assets/landmarks/school.glb'),
                               collection=study.name,export_apply=True)
    bpy.data.libraries.write(str(out),{scene},fake_user=True,compress=True)
    print(len(scene.objects),out.stat().st_size)
