"""Blender background-only morphology contact sheet, not a georeferenced scene."""

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def render(folder, site):
    if not bpy.app.background:
        raise RuntimeError("Run in a new background process")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.show_object_outline = True
    scene.display.shading.show_shadows = True
    scene.render.film_transparent = True
    cam = bpy.data.cameras.new("Fixed inspection camera")
    cam.type = "ORTHO"
    cam.ortho_scale = 14
    view = bpy.data.objects.new("View", cam)
    scene.collection.objects.link(view)
    scene.camera = view
    view.location = (0, 0, 60)
    colors = []
    for name, color in [("Roof", (0.13, 0.32, 0.43, 1)), ("Inferred envelope", (0.75, 0.66, 0.55, 1))]:
        m = bpy.data.materials.new(name)
        m.diffuse_color = color
        colors.append(m)
    rows = json.loads((folder / (site + ".json")).read_text())
    height = (len(rows) + 3) // 4
    rot = Vector((-0.45, 0.60, -1)).to_track_quat("-Z", "Y")
    for i, (key, r) in enumerate(sorted(rows.items())):
        if "top_faces" not in r:
            continue
        path = folder / (key.split(":")[-1] + ".ply")
        bpy.ops.wm.ply_import(filepath=str(path), forward_axis="Y", up_axis="Z")
        obj = bpy.context.object
        if len(obj.data.polygons) != r["faces"]:
            raise ValueError("unexpected face count")
        for m in colors:
            obj.data.materials.append(m)
        for f in obj.data.polygons:
            f.material_index = int(f.index >= r["top_faces"])
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = rot.inverted()
        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(p) for p in obj.bound_box]
        scale = 3.2 / max(max(p[j] for p in corners) - min(p[j] for p in corners) for j in (0, 1))
        obj.scale *= scale
        obj.location = (
            Vector(((i % 4 - 1.5) * 3.5, ((height - 1) / 2 - i // 4) * 3.5, 0))
            - scale * sum(corners, Vector()) / 8
        )
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 360 * height
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(folder / (site + "-oblique.png"))
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    root = Path(sys.argv[sys.argv.index("--") + 1])
    for name in ("pr91", "asvegen159"):
        render(root, name)
