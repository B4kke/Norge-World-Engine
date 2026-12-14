"""Blender 4.5. Create a new editable study without modifying the current scene."""
import math
import random
from pathlib import Path
import bpy
from mathutils import Vector


def school_study(root):
    assets=Path(root)/'apps/world-viewer/public/assets/landmarks'
    destination=Path(root)/'asset-workspace/Nannestad-skole.blend'
    if destination.exists():
        raise FileExistsError(destination)
    scene=bpy.data.scenes.new('Nannestad • skole og parklys')
    bpy.context.window.scene=scene
    scene.world=bpy.data.worlds.new('Nannestad • dagslys')
    scene.world.color=(.37,.45,.56)
    study=bpy.data.collections.new('01 • Smedstuvegen 2')
    scene.collection.children.link(study)
    stage=bpy.data.collections.new('02 • Visning og lys')
    scene.collection.children.link(stage)
    rand=random.Random(3238)
    def mat(name,rgb,rough=.54,metal=.0):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        bsdf=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        m.diffuse_color=(*rgb,1)
        for key,value in [('Base Color',(*rgb,1)),('Metallic',metal),('Roughness',rough)]:
            bsdf.inputs[key].default_value=value
        return m
    limestone=mat('Fuger',(.27,.235,.188))
    brick=[mat('Lys tegl '+str(i),(.52*t,.314*t,.159*t),.85) for i,t in enumerate([.88,.94,.98,1,1.04,1.09,1.12])]
    concrete=mat('Betong',(.28,.28,.26),.84)
    steel=mat('Børstet aluminium',(.65,.68,.71),.26,.67)
    graphite=mat('Beslag',(.075,.088,.10),.33,.5)
    rubber=mat('Pakninger',(.012,.016,.019))
    glass=[mat('Isolerglass '+str(i),(.105*t,.17*t,.208*t),.115,.49) for i,t in enumerate([.87,.96,1.12])]
    wood=[mat('Oljebeiset panel '+str(i),(.265*t,.129*t,.069*t),.73) for i,t in enumerate([.9,1,1.06])]
    # Editable meshes grouped by architectural part to keep scene and draw count small.
    groups={}
    def block(part,x,y,z,w,d,h,m):
        points,faces,materials,slots=groups.setdefault(part,([],[],[],[]))
        if m not in materials:
            materials.append(m)
        n=len(points)
        for k in [-1,1]:
            for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                points.append((x+i*w/2,y+j*d/2,z+k*h/2))
        for face in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            faces.append(tuple(n+i for i in face))
            slots.append(materials.index(m))
    block('Frontvegg',0,-.024,5.925,7.945,.054,11.85,limestone)
    block('Sokkel',0,-.07,.11,7.95,.14,.34,concrete)
    block('Parapet',0,-.105,11.85,8.02,.27,.105,graphite)
    for row in range(154):
        z=.28+(row+.5)*.075
        x=-3.974
        while x<3.97:
            step=min(3.974-x,.127 if row%2 and x< -3.97 else .254)
            if step>.025 and not (-3.4<x<.03 and z<11.21):
                block('Forband • lys tegl',x+step*.5,-.07,z,step-.009,.041+rand.random()*.008,.066,rand.choice(brick))
            x+=step
    center=-1.75
    block('Panelbakvegg',center,-.1,1.945,3.64,.16,3.49,rubber)
    for j in range(27):
        block('Trekledning',center,-.19,.33+j*.126,3.64,.055,.119,rand.choice(wood))
    for x in [center-1.81,center+1.81]:
        block('Hjørnebord',x,-.21,1.935,.075,.08,3.41,wood[0])
    block('Luftevindu',-.89,-.24,2.84,1.17,.12,.62,steel)
    block('Luftevindu',-.89,-.31,2.84,1.04,.05,.49,rubber)
    block('Luftevindu',-.89,-.344,2.84,.98,.029,.44,glass[0])
    block('Luftevindu',-.89,-.36,2.51,1.23,.17,.055,steel)
    bottom=3.61
    for x in [center-1.87,center+1.87]:
        block('Glasskarnapp • vanger',x,-.415,7.43,.13,.83,7.64,steel)
    for z in [bottom,11.25]:
        block('Glasskarnapp • dryppnese',center,-.45,z,3.91,.97,.118,steel)
        block('Glasskarnapp • dryppnese',center,-.92,z-.049,3.92,.055,.054,graphite)
    block('Glasskarnapp • brystning',center,-.56,7.45,3.66,.12,7.55,graphite)
    for j in range(3):
        for k in range(4):
            x=center+1.18*(j-1)
            z=3.68+(k+.5)*1.87
            block('Glassfelt',x,-.675,z,1.164,.078,1.84,glass[rand.randrange(3)])
            block('Glassfelt',x,-.74,z-.89,1.15,.052,.037,rubber)
    for j in range(4):
        x=center+1.18*(j-1.5)
        block('Profiler • vertikale',x,-.765,7.42,.066,.16,7.56,steel)
        block('Profiler • vertikale',x+.043,-.8,7.42,.014,.037,7.52,rubber)
    for k in range(5):
        block('Profiler • horisontale',center,-.767,3.68+k*1.87,3.64,.115,.14 if k==2 else .064,steel)
    # Recessed side entrance beside the projecting stairwell.
    block('Vindfang • kjerne',-5.68,5.99,1.89,3.42,5.4,3.78,concrete)
    for j in range(22):
        block('Vindfang • kledning',-5.68,3.25,.18+.163*j,3.43,.102,.154,graphite)
    block('Tak over inngang',-5.68,3.18,3.36,3.68,2.62,.19,steel)
    block('Tak over inngang',-5.68,1.85,3.37,3.68,.071,.23,graphite)
    block('Dør • karm',-5.7,3.11,1.39,2.55,.17,2.78,steel)
    for x in [-6.3,-5.1]:
        block('Dør • glass',x,2.986,1.33,1.12,.102,2.49,glass[0])
        block('Dør • tverrsprosse',x,2.91,.9,1.16,.093,.07,steel)
        block('Dør • håndtak',x+(.45 if x< -5.7 else -.45),2.83,1.18,.042,.064,.63,steel)
    block('Trinn',-5.7,2.51,.049,2.77,1.26,.108,concrete)
    for name,(points,faces,materials,slots) in groups.items():
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(points,[],faces)
        for material in materials:
            mesh.materials.append(material)
        for poly,slot in zip(mesh.polygons,slots):
            poly.material_index=slot
        obj=bpy.data.objects.new(name,mesh)
        study.objects.link(obj)
        if not name.startswith('Forband'):
            bevel=obj.modifiers.new('Kantavrunding','BEVEL')
            bevel.width=.006
            bevel.segments=2
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(assets/'school.glb'),collection=study.name,export_apply=True)
    before=set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(assets/'park.glb'))
    for obj in set(scene.objects)-before:
        if not obj.parent:
            obj.location=(3,-3.1,0)
    def stage_object(name,data,location):
        obj=bpy.data.objects.new(name,data)
        stage.objects.link(obj)
        obj.location=location
        return obj
    floor=bpy.data.meshes.new('Dekke')
    floor.from_pydata([(-35,-35,0),(35,-35,0),(35,35,0),(-35,35,0)],[],[(0,1,2,3)])
    floor.materials.append(concrete)
    stage_object('Dekke',floor,(0,0,-.02))
    cam=stage_object('Kamera',bpy.data.cameras.new('Kamera'),(-11,-25,8))
    target=Vector((-1.35,0,5.7))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.camera=cam
    cam.data.lens=47
    sun=stage_object('Ettermiddagslys',bpy.data.lights.new('Sol','SUN'),(-9,-12,15))
    sun.rotation_euler=(-sun.location).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.5
    sun.data.angle=.055
    scene.render.resolution_x=1080
    scene.render.resolution_y=900
    scene.render.resolution_percentage=100
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.overlay.show_overlays=False
            space.shading.color_type='MATERIAL'
            region=space.region_3d
            region.view_location=target
            region.view_rotation=cam.rotation_euler.to_quaternion()
            region.view_distance=22
    bpy.context.view_layer.update()
    bpy.data.libraries.write(str(destination),{scene},fake_user=True,compress=True)
    print(scene.name,len(scene.objects),destination.stat().st_size)
