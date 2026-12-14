"""Build a post-top luminaire in metres. Run with Blender 4.5 bpy in a temporary collection."""
from pathlib import Path
from math import sin, cos, tau

import bpy
from mathutils import Vector


def build_lamp(destination):
    output = Path(destination)
    collection = bpy.data.collections.new("NWE post-top")
    scene = bpy.context.scene
    scene.collection.children.link(collection)
    vertices, faces, slots = [], [], []

    def tube(a, b, bottom, top, material, count=16):
        start = len(vertices)
        axis = (Vector(b)-Vector(a)).normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        for center, radius in [(a, bottom), (b, top)]:
            for i in range(count):
                t = tau*i/count
                vertices.append(Vector(center)+radius*(x*cos(t)+y*sin(t)))
        for i in range(count):
            p, q = start+i, start+(i+1)%count
            faces.append((p,q,q+count,p+count))
        faces.extend([tuple(reversed(range(start,start+count))),tuple(range(start+count,start+2*count))])
        slots.extend([material]*(count+2))

    def revolve(profile, slot):
        for (z,r), (h,s) in zip(profile,profile[1:]):
            tube((0,0,z),(0,0,h),r,s,slot,24)

    revolve([(-.14,.125),(.16,.125),(.21,.091),(.65,.09),(.71,.068),(5.1,.04)],0)
    revolve([(4.96,.049),(5.11,.056),(5.18,.112),(5.2,.115)],1)
    revolve([(5.21,.079),(5.42,.197),(5.49,.21)],2)
    revolve([(5.485,.32),(5.50,.354),(5.53,.354),(5.57,.30),(5.604,.18),(5.624,.025)],1)
    for i in range(4):
        x,y=cos(tau*i/4),sin(tau*i/4)
        tube((.07*x,.07*y,5.16),(.28*x,.28*y,5.49),.014,.012,1,8)
        tube((.095*x,.095*y,.16),(.095*x,.095*y,.183),.012,.012,1,6)

    mesh=bpy.data.meshes.new("NWE post-top")
    mesh.from_pydata(vertices,[],faces)
    obj=bpy.data.objects.new("Parklykt",mesh)
    collection.objects.link(obj)
    materials=[]
    try:
        for name,color,metal,rough in [("Zinc",(.32,.35,.37,1),.64,.39),
                                        ("Powder coat",(.048,.064,.069,1),.51,.36),
                                        ("Opal",(.88,.89,.8,1),.02,.22)]:
            m=bpy.data.materials.new(name)
            materials.append(m)
            m.use_nodes=True
            bsdf=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            for key,value in [('Base Color',color),('Metallic',metal),('Roughness',rough)]:
                bsdf.inputs[key].default_value=value
            mesh.materials.append(m)
        for face,slot in zip(mesh.polygons,slots):
            face.material_index=slot
            face.use_smooth=len(face.vertices)==4
        mesh.update()
        bpy.context.view_layer.update()
        result=bpy.ops.export_scene.gltf(filepath=str(output),collection=collection.name)
        print(result,len(mesh.polygons),tuple(obj.dimensions))
    finally:
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(mesh)
        for mat in materials:
            bpy.data.materials.remove(mat)
        bpy.data.collections.remove(collection)
