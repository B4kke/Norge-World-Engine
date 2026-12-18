"""Blender background-only overview at the original relative ENU positions."""

import hashlib
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def render(folder):
    if not bpy.app.background:
        raise RuntimeError("requires an isolated background process")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shader = scene.display.shading
    shader.light = "STUDIO"
    shader.color_type = "MATERIAL"
    shader.show_cavity = True
    shader.cavity_type = "BOTH"
    shader.show_shadows = True
    shader.show_object_outline = True
    scene.render.film_transparent = True
    materials = []
    for name, rgb in [("Roof", (0.12, 0.36, 0.44)), ("Inferred wall", (0.8, 0.72, 0.6))]:
        material = bpy.data.materials.new(name)
        material.diffuse_color = (*rgb, 1)
        materials.append(material)
    meta = json.loads((folder / "sources.json").read_text())
    rows = json.loads((folder / "buildings.json").read_text())
    w, s, e, n = meta["bounds"]
    origin = meta["origin_xyz_epsg25832_nn2000"]
    center = Vector(((w + e) / 2 - origin[0], (s + n) / 2 - origin[1], 0))
    count = 0
    for row in rows:
        r = row["report"]
        if "ply" not in r:
            continue
        path = folder / (row["id"].split(":")[-1] + ".ply")
        if hashlib.sha256(path.read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError("changed model")
        bpy.ops.wm.ply_import(filepath=str(path), forward_axis="Y", up_axis="Z")
        obj = bpy.context.object
        if len(obj.data.polygons) != r["faces"]:
            raise ValueError("changed triangle count")
        for m in materials:
            obj.data.materials.append(m)
        for face in obj.data.polygons:
            face.material_index = int(face.index >= r["top_faces"])
        count += 1
    camera = bpy.data.cameras.new("District")
    camera.type = "ORTHO"
    camera.ortho_scale = max(e - w, n - s) * 1.03
    camera.clip_end = 3000
    view = bpy.data.objects.new("From south", camera)
    scene.collection.objects.link(view)
    scene.camera = view
    view.location = center + Vector((0, -650, 1050))
    view.rotation_euler = (center - view.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 2500
    scene.render.resolution_y = 2300
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(folder / "overview.png")
    print("Verified imports", count, flush=True)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    render(Path(sys.argv[sys.argv.index("--") + 1]))
