"""Non-destructive repair of textures embedded in GLB models.

The pipeline inspects each GLB, records material problems and writes repaired
*copies* to an output directory; source models are never modified. The only
automatic repair is removing a ``normalTexture`` that points at the same image
as the material's base color: that image is a color map, not a normal map, and
the runtime otherwise uploads it as one. Nothing is generated: no normal map is
synthesized from a diffuse image.

Also reported, without automatic change:

* materials that no primitive references;
* images that no texture references;
* primitives with a textured material but no ``TEXCOORD_0``;
* metallic/roughness factors outside [0, 1], or a non-metal material left at
  the glTF metallic default;
* the same image payload used by several models in the batch.

Example::

    python3 tools/visual-data/surface_model_repair.py \\
        --models apps/world-viewer/public/assets/landmarks \\
        --output /tmp/opencode/repaired-landmarks
    python3 tools/visual-data/surface_model_repair.py ... --apply

The output must be outside the source tree. A manifest records every source and
output SHA-256, each change, and the unchanged image payloads.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import struct

MAX_MODEL = 256 * 1024 * 1024


def parse_glb(data):
    if len(data) > MAX_MODEL:
        raise ValueError("model exceeds the byte limit")
    if data[:4] != b"glTF":
        raise ValueError("not a GLB")
    if len(data) < 20:
        raise ValueError("short GLB")
    version, total = struct.unpack_from("<II", data, 4)
    if version != 2 or total != len(data):
        raise ValueError("invalid GLB header")
    pos, doc, binary, extras = 12, None, None, []
    while pos < total:
        if total - pos < 8:
            raise ValueError("short chunk header")
        size, kind = struct.unpack_from("<I4s", data, pos)
        end = pos + 8 + size
        if end > total or size % 4:
            raise ValueError("invalid chunk length")
        payload = data[pos + 8:end]
        if kind == b"JSON":
            if doc is not None:
                raise ValueError("duplicate JSON chunk")
            doc = json.loads(payload)
        elif kind == b"BIN\0":
            if binary is not None:
                raise ValueError("duplicate BIN chunk")
            binary = payload
        else:
            extras.append((kind, payload))
        pos = end
    if doc is None:
        raise ValueError("missing JSON chunk")
    return doc, binary, extras


def encode_glb(doc, binary, extras):
    encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    encoded += b" " * ((4 - len(encoded) % 4) % 4)
    body = struct.pack("<I4s", len(encoded), b"JSON") + encoded
    if binary is not None:
        padded = binary + b"\0" * ((4 - len(binary) % 4) % 4)
        body += struct.pack("<I4s", len(padded), b"BIN\0") + padded
    for kind, payload in extras:
        body += struct.pack("<I4s", len(payload), kind) + payload
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


def texture_image(doc, texture_info):
    if not isinstance(texture_info, dict) or type(texture_info.get("index")) is not int:
        return None
    textures = doc.get("textures", [])
    index = texture_info["index"]
    if not 0 <= index < len(textures):
        return None
    source = textures[index].get("source")
    return source if type(source) is int else None


def referenced_materials(doc):
    used = set()
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            if type(primitive.get("material")) is int:
                used.add(primitive["material"])
    return used


def material_has_texture(material):
    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key.endswith("Texture") and isinstance(value, dict) and "index" in value:
                    return True
                if walk(value):
                    return True
        elif isinstance(node, list):
            return any(walk(value) for value in node)
        return False
    return walk(material)


def inspect(doc):
    """Return (repairs, reviews) for one parsed GLB document."""
    repairs, reviews = [], []
    materials = doc.get("materials", [])
    textures = doc.get("textures", [])
    images = doc.get("images", [])
    for index, material in enumerate(materials):
        name = material.get("name") or f"material_{index}"
        base = texture_image(doc, material.get("pbrMetallicRoughness", {})
                             .get("baseColorTexture"))
        normal = texture_image(doc, material.get("normalTexture"))
        if base is not None and normal is not None and base == normal:
            repairs.append({"material_index": index, "material": name,
                            "action": "drop_same_image_normal", "image": base,
                            "reason": "normalTexture references the base color image"})
        pbr = material.get("pbrMetallicRoughness", {})
        metallic = pbr.get("metallicFactor", 1.0)
        roughness = pbr.get("roughnessFactor", 1.0)
        if not (0 <= metallic <= 1 and 0 <= roughness <= 1):
            reviews.append({"material_index": index, "material": name,
                            "finding": "metallic/roughness factor outside [0,1]",
                            "metallic": metallic, "roughness": roughness})
        elif metallic >= 0.9 and "metallicRoughnessTexture" not in pbr:
            reviews.append({"material_index": index, "material": name,
                            "finding": "metallic default with no metallic map",
                            "metallic": metallic, "roughness": roughness})
    used = referenced_materials(doc)
    for index, material in enumerate(materials):
        if index not in used:
            reviews.append({"material_index": index,
                            "material": material.get("name") or f"material_{index}",
                            "finding": "material is not referenced by any primitive"})
    for index, image in enumerate(images):
        if not any(texture.get("source") == index for texture in textures):
            reviews.append({"image_index": index, "finding": "image is not referenced by any texture"})
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            material_index = primitive.get("material")
            if type(material_index) is not int or not 0 <= material_index < len(materials):
                continue
            attributes = primitive.get("attributes", {})
            textured = material_has_texture(materials[material_index])
            if textured and "TEXCOORD_0" not in attributes:
                reviews.append({"material_index": material_index,
                                "material": materials[material_index].get("name"),
                                "finding": "textured primitive without TEXCOORD_0"})
    return repairs, reviews


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def repair_model(path, root, output_root, apply):
    raw = path.read_bytes()
    entry = {"source": str(path), "source_sha256": sha256(raw)}
    try:
        doc, binary, extras = parse_glb(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        entry.update({"error": f"{type(exc).__name__}: {exc}"})
        return entry
    repairs, reviews = inspect(doc)
    entry.update({"repairs": repairs, "reviews": reviews,
                  "images": [{"index": index, "sha256": sha256(payload)}
                             for index in range(len(doc.get("images", [])))
                             if (payload := image_bytes(doc, binary, index)) is not None]})
    if not apply or not repairs:
        return entry
    for repair in repairs:
        doc["materials"][repair["material_index"]].pop("normalTexture", None)
    repaired = encode_glb(doc, binary, extras)
    target = output_root / path.relative_to(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(repaired)
    entry.update({"output": str(target), "output_sha256": sha256(repaired)})
    return entry


def image_bytes(doc, binary, index):
    image = doc.get("images", [])[index]
    if "bufferView" not in image or binary is None:
        return None
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    return bytes(binary[start:start + view["byteLength"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    root = args.models.resolve(strict=True)
    output = args.output.resolve()
    if output.is_relative_to(root):
        parser.error("output must be outside the model tree")
    if args.apply and output.exists():
        parser.error("refusing to overwrite the output directory")
    models = sorted(root.rglob("*.glb"))
    entries = []
    for path in models:
        entries.append(repair_model(path, root, output, args.apply))
    duplicates = collections.defaultdict(list)
    for entry in entries:
        for image in entry.get("images", []):
            duplicates[image["sha256"]].append(pathlib.Path(entry["source"]).name)
    cross_model = {digest: names for digest, names in duplicates.items() if len(set(names)) > 1}
    manifest = {
        "schema": "nwe.surface.model-repair/1",
        "source_root": str(root),
        "applied": args.apply,
        "models": len(entries),
        "models_with_repairs": sum(bool(entry.get("repairs")) for entry in entries),
        "repairs": sum(len(entry.get("repairs", [])) for entry in entries),
        "reviews": sum(len(entry.get("reviews", [])) for entry in entries),
        "errors": sum("error" in entry for entry in entries),
        "cross_model_duplicate_images": len(cross_model),
        "entries": entries,
    }
    if args.apply:
        output.mkdir(parents=True, exist_ok=True)
        with (output / "repair-manifest.json").open("x", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, sort_keys=True)
            f.write("\n")
    print(json.dumps({key: manifest[key] for key in
                      ("models", "models_with_repairs", "repairs", "reviews",
                       "errors", "cross_model_duplicate_images", "applied")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
