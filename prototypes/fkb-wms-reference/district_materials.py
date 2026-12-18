"""Offline PR 92 texture registry and PR 93 procedural maps for diagnostic glTF."""

import hashlib
import json
import subprocess
from io import BytesIO

import numpy as np
import trimesh
from PIL import Image

# Width and height of a repeat in metres. Except for RoofingTiles009 these
# are display choices, not measurements of the actual cladding.
REPEATS = {
    "WoodSiding005": (3.2, 3.2),
    "WoodSiding009": (4, 2),
    "Bricks104": (3.2, 1.6),
    "RoofingTiles009": (3.2, 3.2),
    "grey_roof_01": (4, 4),
    "bitumen": (8, 8),
    "standing-seam": (3.6, 3.6),
    "plaster": (2, 2),
}


def choose(style, kind, rise):
    family = style["palette"]["family"]
    variant = style["surface"]["variant"]
    slots = style["slots"]
    if family == "commercial" or kind in ("apartments", "kindergarten", "sports_centre"):
        wall = "Bricks104" if variant == 0 else "plaster"
    else:
        wall = "WoodSiding009" if slots["wall"] else "WoodSiding005"
    if not rise:
        roof = "bitumen"
    elif slots["roof"] or family == "auxiliary":
        roof = "standing-seam"
    else:
        roof = "grey_roof_01" if variant == 0 else "RoofingTiles009"
    return wall, roof


def read_variant(root, entry, channel):
    if (
        entry["license"] != "CC0-1.0"
        or entry["authority"] != "presentation-only"
        or entry["status"] != "processed"
    ):
        raise ValueError("unapproved texture source")
    suffix = "/web-" + channel + ".jpg"
    if entry["asset_id"] == "bitumen":
        role = {"diffuse": "diff", "normal_gl": "nor_gl", "roughness": "rough"}[channel]
        suffix = f"/bitumen_{role}_2k.jpg"
    candidates = [(k, v) for k, v in entry["variant_files"].items() if k.endswith(suffix)]
    if len(candidates) != 1:
        raise ValueError("expected one web variant")
    key, info = candidates[0]
    path = (root / key).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("variant outside registry")
    raw = path.read_bytes()
    if len(raw) != info["byte_size"] or hashlib.sha256(raw).hexdigest() != info["sha256"]:
        raise ValueError("texture integrity: " + key)
    expected = "sRGB" if channel == "diffuse" else "linear"
    if info["color_space"] != expected:
        raise ValueError("wrong channel color space")
    with Image.open(BytesIO(raw)) as im:
        if list(im.size) != info["pixels"] or max(im.size) > 2048:
            raise ValueError("unexpected texture size")
        image = im.convert("RGB")
        image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        return image, dict(info, path=key, output_pixels=list(image.size))


def procedural(module):
    code = """import {pathToFileURL} from 'node:url';
const {generateBuildingMaps,BUILDING_MAP_SIZE:n}=await import(pathToFileURL(process.argv[1]));
if(n!==256)throw Error('Unexpected procedural texture size');
for(const kind of ['standing-seam','plaster']){
  const maps=generateBuildingMaps(kind);
  for(const channel of ['diffuse','normal_gl','roughness'])process.stdout.write(Buffer.from(maps[channel]));
}"""
    raw = subprocess.check_output(["node", "--input-type=module", "-e", code, str(module)])
    size = 256 * 256 * 4
    if len(raw) != 6 * size:
        raise ValueError("unexpected map payload")
    return [
        Image.frombytes("RGBA", (256, 256), raw[i : i + size]).convert("RGB")
        for i in range(0, len(raw), size)
    ]


def material(name, color, normal, roughness):
    if color.size != normal.size or color.size != roughness.size:
        raise ValueError("inconsistent PBR maps")
    # Neutralise the paint hue; vertex colours supply the district palette.
    luma = np.array(color.convert("L"), dtype=float)
    luma = np.clip(210 + (luma - np.mean(luma)) * 1.15, 70, 255).astype("uint8")
    albedo = Image.fromarray(luma).convert("RGB")
    # glTF uses green for roughness and blue for metallic. Both are linear.
    white = Image.new("L", color.size, 255)
    packed = Image.merge("RGB", (white, roughness.getchannel("R"), white))
    return trimesh.visual.material.PBRMaterial(
        name=name,
        baseColorTexture=albedo,
        baseColorFactor=[255] * 4,
        normalTexture=normal,
        metallicRoughnessTexture=packed,
        metallicFactor=0.18 if name == "standing-seam" else 0.0,
        roughnessFactor=0.88 if name == "standing-seam" else 0.92,
    )


def library(registry, module):
    entries = json.loads(registry.read_text())["assets"]
    generated = procedural(module)
    provenance = {}
    materials = {}
    for name, repeat in REPEATS.items():
        if name in ("standing-seam", "plaster"):
            index = 0 if name == "standing-seam" else 3
            maps = generated[index : index + 3]
            info = {"generator": module.name, "sha256": hashlib.sha256(module.read_bytes()).hexdigest()}
        else:
            key = ("Poly Haven/" if name in ("grey_roof_01", "bitumen") else "ambientCG/") + name
            entry = entries[key]
            if entry["asset_id"] != name:
                raise ValueError("registry id mismatch")
            info = {"source": entry["source_page"], "license": entry["license"], "maps": {}}
            maps = []
            for channel in ("diffuse", "normal_gl", "roughness"):
                im, record = read_variant(registry.parent, entry, channel)
                maps.append(im)
                info["maps"][channel] = record
        provenance[name] = dict(info, repeat_m=repeat)
        materials[name] = material(name, *maps)
    for name in ("trim", "foundation", "details"):
        materials[name] = trimesh.visual.material.PBRMaterial(
            name=name, baseColorFactor=[255] * 4, metallicFactor=0.0, roughnessFactor=0.83
        )
    return materials, provenance


def add_parts(scene, uid, mesh, labels, materials):
    labels = np.asarray(labels)
    if len(labels) != len(mesh.faces):
        raise ValueError("missing material assignments")
    # The source mesh has unshared triangle corners. Preserve their UV seams.
    for key in dict.fromkeys(labels.tolist()):
        ids = mesh.faces[labels == key].ravel()
        part = trimesh.Trimesh(mesh.vertices[ids], np.arange(len(ids)).reshape(-1, 3), process=False)
        part.visual = trimesh.visual.TextureVisuals(uv=mesh.visual.uv[ids], material=materials[key])
        part.visual.vertex_attributes["color"] = mesh.visual.vertex_attributes["color"][ids]
        name = uid + "|" + key
        scene.add_geometry(part, node_name=name, geom_name=name)


def group_parts(tree):
    """Collapse identity-transform parts into glTF primitives under the original OSM ID."""
    grouped = {}
    for node in tree["nodes"]:
        if "mesh" not in node:
            continue
        if set(node) - {"name", "mesh"}:
            raise ValueError("unexpected transformed material part")
        uid, key = node["name"].split("|")
        (primitive,) = tree["meshes"][node["mesh"]]["primitives"]
        layer = (
            2
            if key == "details"
            else 1
            if key in ("WoodSiding005", "WoodSiding009", "Bricks104", "plaster", "foundation")
            else 0
        )
        primitive["extras"] = {"nweLayer": layer}
        grouped.setdefault(uid, []).append(primitive)
    tree["meshes"] = [{"name": uid, "primitives": parts} for uid, parts in grouped.items()]
    tree["nodes"] = [{"name": uid, "mesh": i} for i, uid in enumerate(grouped)]
    tree["scenes"] = [{"nodes": list(range(len(grouped)))}]
    tree["scene"] = 0
    for mat in tree["materials"]:
        if "normalTexture" in mat:
            mat["normalTexture"]["scale"] = 0.7 if mat.get("name") == "standing-seam" else 0.55
