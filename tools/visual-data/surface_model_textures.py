"""Inventory image payloads actually referenced by local glTF/GLB models."""
import argparse
import base64
import collections
import hashlib
import io
import json
import pathlib
import struct
from urllib.parse import unquote, urlsplit

from PIL import Image

MAX_MODEL = 256 * 1024 * 1024
MAX_IMAGE = 128 * 1024 * 1024
KTX2 = b"\xabKTX 20\xbb\r\n\x1a\n"
ROLES = {
    "baseColorTexture": ("base_color", "sRGB", "RGBA"),
    "emissiveTexture": ("emissive", "sRGB", "RGB"),
    "normalTexture": ("normal_gl", "linear", "RGB"),
    "occlusionTexture": ("ao", "linear", "R"),
    "metallicRoughnessTexture": ("roughness+metallic", "linear", "G+B"),
    "clearcoatTexture": ("clearcoat", "linear", "R"),
    "clearcoatRoughnessTexture": ("clearcoat_roughness", "linear", "G"),
    "clearcoatNormalTexture": ("clearcoat_normal_gl", "linear", "RGB"),
    "transmissionTexture": ("transmission", "linear", "R"),
    "thicknessTexture": ("thickness", "linear", "G"),
    "sheenColorTexture": ("sheen_color", "sRGB", "RGB"),
    "sheenRoughnessTexture": ("sheen_roughness", "linear", "A"),
    "specularTexture": ("specular", "linear", "A"),
    "specularColorTexture": ("specular_color", "sRGB", "RGB"),
}


def bounded_file(path, limit):
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("missing file or declared byte limit exceeded")
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file exceeded byte limit while reading")
    return data


def read_uri(uri, folder, root, limit):
    if uri.startswith("data:"):
        head, sep, tail = uri.partition(",")
        if not sep or not head.endswith(";base64") or len(tail) > ((limit + 2) // 3) * 4:
            raise ValueError("unsupported or oversized data URI")
        data = base64.b64decode(tail, validate=True)
        if len(data) > limit:
            raise ValueError("data URI byte limit exceeded")
        return data, "data_uri"
    url = urlsplit(uri)
    name = unquote(url.path)
    if (url.scheme or url.netloc or url.query or url.fragment
            or pathlib.PurePosixPath(name).is_absolute() or chr(92) in name or chr(0) in name):
        raise ValueError("non-local URI rejected")
    target = (folder / name).resolve(strict=True)
    # Depend on files inside this model directory only, not arbitrary siblings.
    if not (target.is_relative_to(folder) and target.is_relative_to(root)):
        raise ValueError("URI escapes model directory")
    return bounded_file(target, limit), "external_local"


def model_chunks(data):
    if data[:4] != b"glTF":
        return json.loads(data), None
    if len(data) < 20:
        raise ValueError("short GLB")
    version, total = struct.unpack_from("<II", data, 4)
    if version != 2 or total != len(data):
        raise ValueError("invalid GLB header")
    pos, doc, binary = 12, None, None
    while pos < total:
        if total - pos < 8:
            raise ValueError("short GLB chunk header")
        size, kind = struct.unpack_from("<I4s", data, pos)
        end = pos + 8 + size
        if end > total or size % 4:
            raise ValueError("invalid GLB chunk length")
        if pos == 12 and kind != b"JSON":
            raise ValueError("first GLB chunk is not JSON")
        if kind == b"JSON":
            if doc is not None:
                raise ValueError("duplicate GLB JSON")
            doc = json.loads(data[pos+8:end])
        elif kind == b"BIN\x00":
            if binary is not None:
                raise ValueError("duplicate GLB BIN")
            binary = memoryview(data)[pos+8:end]
        pos = end
    if doc is None:
        raise ValueError("missing GLB JSON")
    return doc, binary


def image_info(data):
    if bytes(data[:12]) == KTX2:
        if len(data) < 80:
            raise ValueError("short KTX2 header")
        _, _, w, h = struct.unpack_from("<4I", data, 12)
        if not w or not h:
            raise ValueError("not a 2D KTX2 image")
        return "image/ktx2", [w, h]
    with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as im:
        mime = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}[im.format]
        return mime, list(im.size)


def image_roles(doc):
    roles = collections.defaultdict(set)
    textures = doc.get("textures", [])

    def walk(node, material):
        for key, val in node.items():
            if isinstance(val, dict) and type(val.get("index")) is int and key.endswith("Texture"):
                index = val["index"]
                if not 0 <= index < len(textures):
                    raise ValueError("texture index out of range")
                texture = textures[index]
                candidates = [texture.get("source")]
                candidates += [e.get("source") for e in texture.get("extensions", {}).values()
                               if isinstance(e, dict)]
                for source in candidates:
                    if type(source) is int:
                        if not 0 <= source < len(doc.get("images", [])):
                            raise ValueError("image index out of range")
                        roles[source].add((material, *ROLES.get(key, (key, "unknown", "unknown"))))
            elif isinstance(val, dict) and key not in ("extras",):
                walk(val, material)

    for i, mat in enumerate(doc.get("materials", [])):
        walk(mat, i)
    return roles


def inventory_model(path, root):
    path = path.resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("model escapes scan root")
    raw = bounded_file(path, MAX_MODEL)
    doc, binary = model_chunks(raw)
    roles = image_roles(doc)
    buffers = {}
    result, errors = [], []
    for i, image in enumerate(doc.get("images", [])):
        try:
            if "uri" in image:
                image_data, storage = read_uri(image["uri"], path.parent, root, MAX_IMAGE)
            else:
                view_index = image["bufferView"]
                views = doc.get("bufferViews", [])
                if type(view_index) is not int or not 0 <= view_index < len(views):
                    raise ValueError("buffer view index out of range")
                view = views[view_index]
                bi, start, length = view["buffer"], view.get("byteOffset", 0), view["byteLength"]
                declared = doc.get("buffers", [])
                if not (type(bi) is int and 0 <= bi < len(declared) and type(start) is int
                        and type(length) is int and start >= 0 and 0 < length <= MAX_IMAGE):
                    raise ValueError("invalid buffer view")
                if bi not in buffers:
                    buf = declared[bi]
                    if "uri" in buf:
                        buffers[bi] = read_uri(buf["uri"], path.parent, root, MAX_MODEL)
                    elif bi == 0 and binary is not None:
                        buffers[bi] = binary, "glb_bin"
                    else:
                        raise ValueError("missing image buffer")
                data, buf_storage = buffers[bi]
                end = start + length
                if end > min(len(data), declared[bi]["byteLength"]):
                    raise ValueError("image buffer view exceeds buffer")
                image_data, storage = memoryview(data)[start:end], f"buffer_view:{buf_storage}"
            mime, pixels = image_info(image_data)
            declared_mime = image.get("mimeType")
            if declared_mime and declared_mime != mime:
                raise ValueError("declared MIME does not match image header")
            result.append({"index": i, "mime": mime, "pixels": pixels, "storage": storage,
                           "bytes": len(image_data), "sha256": hashlib.sha256(image_data).hexdigest(),
                           "roles": [dict(material=m, role=r, expected_space=s, channels=c)
                                     for m, r, s, c in sorted(roles[i])]})
        except (OSError, ValueError, KeyError, TypeError, struct.error, Image.DecompressionBombError) as ex:
            errors.append({"image": i, "reason": type(ex).__name__, "detail": str(ex)})
    return {"model_sha256": hashlib.sha256(raw).hexdigest(), "material_count": len(doc.get("materials", [])),
            "declared_image_count": len(doc.get("images", [])), "images": result, "errors": errors}


def scan(root):
    models = {}
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() not in (".gltf", ".glb"):
            continue
        try:
            models[p.relative_to(root).as_posix()] = inventory_model(p, root)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, struct.error) as ex:
            models[p.relative_to(root).as_posix()] = {"images": [], "errors": [
                {"reason": type(ex).__name__, "detail": str(ex)}]}
    images = [i for model in models.values() for i in model["images"]]
    return {"schema": "nwe.surface.model-textures.v1", "models": models, "summary": {
        "model_count": len(models), "models_with_images": sum(bool(m["images"]) for m in models.values()),
        "images": len(images), "unique_images": len({i["sha256"] for i in images}),
        "images_without_material_role": sum(not i["roles"] for i in images),
        "mime_counts": dict(collections.Counter(i["mime"] for i in images)),
        "storage_counts": dict(collections.Counter(i["storage"] for i in images)),
        "errors": sum(len(m["errors"]) for m in models.values())}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True, help="new local metadata file")
    args = parser.parse_args()
    root = args.models.resolve(strict=True)
    if not root.is_dir() or args.output.resolve().is_relative_to(root):
        parser.error("models must be a directory; output must be outside it")
    report = scan(root)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps(report["summary"], sort_keys=True))
    return int(report["summary"]["errors"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
