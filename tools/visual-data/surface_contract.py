"""Project the verified SURFACE registry into a versioned, engine-neutral contract.

The v1 registry (``surface_inventory.py``) records provider identity, license,
verified variant digests, dimensions and color spaces. This tool adds the fields
a consumer needs without inventing measurements:

* semantic class and provisional subclass;
* physical extent in metres with an explicit basis (provider-declared or
  unknown), uncertainty and evidence;
* per-map channel convention and texel density when an extent exists;
* LOD/resolution variants, compression state and byte costs;
* an estimated GPU residency that is labelled as an estimate;
* validation status.

It also validates a contract document and a deterministic layer stack
(``nwe.surface.layer-stack/1``) for advanced material capabilities. Nothing here
selects a renderer, contacts a provider or reads the Nannestad scene: the core is
location-agnostic and renderer-agnostic.

Examples::

    python3 tools/visual-data/surface_contract.py \\
        --source /tmp/nwe-surface-registry.json --output /tmp/material-contract-v2.json
    python3 tools/visual-data/surface_contract.py --validate /tmp/material-contract-v2.json
    python3 tools/visual-data/surface_contract.py --layers /tmp/layers.json --validate-layers
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

CONTRACT_SCHEMA = "nwe.surface.material-contract/2"
LAYER_SCHEMA = "nwe.surface.layer-stack/1"

MAP_SEMANTICS = {
    "base_color": {"color_space": "sRGB", "convention": "RGB color", "bytes_per_pixel": 4},
    "normal_gl": {"color_space": "linear", "convention": "RGB tangent-space normal, OpenGL (+Y up)",
                  "bytes_per_pixel": 4},
    "normal_dx": {"color_space": "linear", "convention": "RGB tangent-space normal, DirectX (+Y down)",
                  "bytes_per_pixel": 4},
    "roughness": {"color_space": "linear", "convention": "single channel (R) by role convention",
                  "bytes_per_pixel": 1},
    "metallic": {"color_space": "linear", "convention": "single channel (R) by role convention",
                 "bytes_per_pixel": 1},
    "ao": {"color_space": "linear", "convention": "single channel (R) by role convention",
           "bytes_per_pixel": 1},
    "height": {"color_space": "linear", "convention": "single channel (R) by role convention",
               "bytes_per_pixel": 2},
    "opacity": {"color_space": "linear", "convention": "single channel (R) by role convention",
                "bytes_per_pixel": 1},
}
REQUIRED_ROLES = ("base_color", "normal_gl", "roughness")

# Bounded, generic name hints. They never assert a material; they only propose a
# subclass that a consumer must confirm with its own evidence.
SUBCLASS_HINTS = (
    ("roof", ("roofingtiles", "roofing"), "roof.tile"),
    ("metal", ("corrugated", "metalplate", "metalsheet"), "metal.sheet"),
    ("wood", ("plank", "planks", "woodfloor", "wood"), "wood.board"),
    ("paving", ("paving", "pavement", "brick"), "paving.block"),
    ("facade", ("brick", "plaster", "concrete"), "facade.masonry"),
    ("road", ("asphalt",), "road.asphalt"),
    ("grass", ("grass",), "grass.turf"),
    ("forest", ("forest", "leaves"), "forest.floor"),
    ("rock", ("rock", "cliff", "boulder"), "rock.surface"),
    ("soil", ("dirt", "soil", "ground"), "soil.surface"),
    ("winter", ("snow", "ice"), "winter.snow"),
)

# Keys or values that would leak a renderer implementation into the shared
# contract. The contract names semantics, never engine objects.
RENDERER_DENY = ("three", "meshstandardmaterial", "nodematerial", "shadermaterial",
                 "tsl", "wgsl", "glsl", "webgpu", "webgl", "shadernode")
LOCATION_DENY = ("nannestad",)


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_json(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def semantic(material):
    category = material.get("category")
    name = (material.get("source_id") or "").lower()
    subclass = None
    for expected, needles, value in SUBCLASS_HINTS:
        if expected == category and any(needle in name for needle in needles):
            subclass = value
            break
    return {"class": category, "subclass": subclass,
            "basis": "registry-category and bounded name hint",
            "confidence": "provisional" if subclass else "class-only"}


def physical(material):
    scale = material.get("declared_scale_cm")
    if scale:
        return {"extent_m": [scale[0] / 100, scale[1] / 100],
                "basis": "provider-declared",
                "uncertainty_m": [0.005, 0.005],
                "evidence": "provider record in the local registry (centimetre integers); "
                            "not a calibration measurement"}
    return {"extent_m": None, "basis": "unknown", "uncertainty_m": None,
            "evidence": "no provider-declared size; no survey or reference measurement"}


def gpu_estimate(variants, role):
    if not variants:
        return None
    largest = max(variants, key=lambda v: v["pixels"][0] * v["pixels"][1])
    width, height = largest["pixels"]
    bpp = MAP_SEMANTICS.get(role, {}).get("bytes_per_pixel")
    if not bpp:
        return None
    mip_factor = 4 / 3
    return {"role": role, "variant": largest["path"], "pixels": largest["pixels"],
            "bytes_per_pixel": bpp, "mip_factor": round(mip_factor, 6),
            "bytes": int(width * height * bpp * mip_factor),
            "basis": "estimated decoded residency for the largest variant with a full "
                     "mip chain; not observed VRAM, not upload payload"}


def maps(material, extent):
    grouped = {}
    for variant in material["variants"]:
        grouped.setdefault(variant["role"], []).append(variant)
    result = {}
    for role in sorted(grouped):
        variants = sorted(grouped[role], key=lambda v: (-v["pixels"][0] * v["pixels"][1], v["path"]))
        semantics = MAP_SEMANTICS.get(role, {"color_space": None, "convention": "unknown",
                                             "bytes_per_pixel": None})
        declared = {v["color_space"] for v in variants}
        density = None
        if extent:
            best = variants[0]
            density = {"x": round(best["pixels"][0] / extent[0], 3),
                       "y": round(best["pixels"][1] / extent[1], 3),
                       "variant": best["path"],
                       "basis": "largest variant pixels divided by the declared extent"}
        result[role] = {
            "required": role in REQUIRED_ROLES,
            "color_space": semantics["color_space"],
            "declared_color_spaces": sorted(declared),
            "channel_semantics": semantics["convention"],
            "texel_density_px_per_m": density,
            "gpu_estimate": gpu_estimate(variants, role),
            "variants": [{"path": v["path"], "sha256": v["sha256"], "bytes": v["bytes"],
                          "pixels": v["pixels"], "color_space": v["color_space"]}
                         for v in variants],
        }
    return result


def lod(material):
    grouped = {}
    for variant in material["variants"]:
        role = grouped.setdefault(variant["role"], {})
        role.setdefault(str(variant["pixels"][0]), []).append(
            {"path": variant["path"], "pixels": variant["pixels"]})
    return {role: [{"long_edge_px": int(key), "variants": value}
                   for key, value in sorted(grouped[role].items(), key=lambda k: -int(k[0]))]
            for role in sorted(grouped)}


def costs(material, maps_record):
    variants = material["variants"]
    source = sum(v["bytes"] for v in variants)
    web = sum(v["bytes"] for v in variants
              if pathlib.PurePosixPath(v["path"]).stem.startswith("web-"))
    return {"source_bytes": source, "web_variant_bytes": web or None,
            "transfer_bytes": web or source,
            "transfer_basis": "sum of web-* variants" if web else "original variants (no web encode)",
            "gpu_estimate_bytes": sum(entry["gpu_estimate"]["bytes"]
                                      for entry in maps_record.values()
                                      if entry["gpu_estimate"])}


def compression(material):
    formats = sorted({pathlib.PurePosixPath(v["path"]).suffix.lstrip(".").lower()
                      for v in material["variants"]})
    return {"source_formats": formats, "gpu_candidate": None,
            "status": "not-measured",
            "note": "KTX2/Basis is a pilot only; no format is promoted without matched measurement"}


def state_variants(material):
    category = material.get("category")
    state = {"season": [], "weather": [], "wear": []}
    if category == "winter":
        state["season"].append("winter")
    return {key: value for key, value in state.items() if value} or {"season": [], "weather": [],
                                                                     "wear": []}


def contract_entry(material):
    extent = physical(material)["extent_m"]
    maps_record = maps(material, extent)
    entry = {
        "id": material["id"],
        "source_id": material["source_id"],
        "provider": material["provider"],
        "license": material["license"],
        "source_page": material["source_page"],
        "semantics": semantic(material),
        "provenance": {"source_sha256": material["source_sha256"],
                       "variant_digests_verified": True,
                       "provider_receipt": "local-registry-record",
                       "independent_license_check": False},
        "physical": physical(material),
        "maps": maps_record,
        "uv": {"orientation": "unknown", "repeat": "unknown",
               "note": "provider assets are tileable by construction; orientation and "
                       "per-face repeat must be chosen by the consumer"},
        "lod": lod(material),
        "compression": compression(material),
        "state_variants": state_variants(material),
        "cost": costs(material, maps_record),
        "validation": {"status": "source-verified",
                       "checks": ["sha256", "byte size", "role", "color space", "dimensions"],
                       "independent_review": False},
    }
    return entry


def build_contract(registry):
    materials = {}
    for key, material in sorted(registry["materials"].items()):
        entry = contract_entry(material)
        if entry["id"] != key:
            raise ValueError("registry key does not match material id")
        materials[key] = entry
    summary = {
        "materials": len(materials),
        "with_declared_extent": sum(1 for m in materials.values()
                                    if m["physical"]["basis"] == "provider-declared"),
        "without_declared_extent": sum(1 for m in materials.values()
                                       if m["physical"]["basis"] == "unknown"),
        "estimated_extent": sum(1 for m in materials.values()
                                if m["physical"]["basis"] == "estimated"),
        "with_metallic": sum("metallic" in m["maps"] for m in materials.values()),
        "with_opacity": sum("opacity" in m["maps"] for m in materials.values()),
        "with_dx_normal": sum("normal_dx" in m["maps"] for m in materials.values()),
        "transfer_bytes": sum(m["cost"]["transfer_bytes"] for m in materials.values()),
        "gpu_estimate_bytes": sum(m["cost"]["gpu_estimate_bytes"] for m in materials.values()),
    }
    return {"schema": CONTRACT_SCHEMA,
            "generated_from": registry.get("schema"),
            "license_policy": "provider record only; CC0-1.0 materials in this export",
            "coordinate_system": {"unit": "metre", "axes": "tangent-space UV; extent is the "
                                                         "provider texture patch, not a world object"},
            "value_rules": value_rules(),
            "evidence_classes": evidence_classes(),
            "summary": summary,
            "materials": materials}


def value_rules():
    return {
        "verified": "Recomputed from bytes or read from a provider record: id, license, "
                    "sha256, byte size, pixels, role, color space.",
        "estimated": "Derived by a documented rule (texel density, GPU residency). Carries "
                     "the rule in a *_basis field and is never a measurement.",
        "unknown": "Null with an explicit basis. Never filled by a guess; a consumer may "
                   "substitute its own evidence without changing the material id.",
        "physical_extent": "[x,y] metres of the source patch. 'provider-declared' means the "
                           "provider record states it, with half-centimetre rounding "
                           "uncertainty. 'estimated' would require a documented structure "
                           "prior and an uncertainty range. 'unknown' means neither.",
        "gpu_estimate": "Decoded bytes for the largest variant and a full mip chain at the "
                        "role convention's bytes per pixel. It excludes compression, "
                        "padding, sampler overhead and driver residency.",
        "transfer_bytes": "Sum of web-* variants when present, otherwise the originals. It is "
                          "not network overhead and not compressed GPU size.",
    }


def evidence_classes():
    return {
        "provider-receipt": "identity, license, size or dimensions from the provider record",
        "local-digest": "SHA-256 and size recomputed from the file",
        "runtime-declaration": "a pin or loader in runtime source",
        "image-measurement": "pixels, texel density or autocorrelation feature period",
        "visual-comparison": "a dated reference photo; presentation evidence only",
        "unresolved": "no source, receipt or build script",
    }


def walk_strings(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            if not isinstance(key, str):
                raise ValueError(f"non-string key at {path}")
            yield from walk_strings(value, path + (key,))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from walk_strings(value, path + (str(index),))
    elif isinstance(node, str):
        yield path, node


def validate_contract(document):
    errors = []
    if document.get("schema") != CONTRACT_SCHEMA:
        errors.append(f"schema must be {CONTRACT_SCHEMA}")
    materials = document.get("materials")
    if not isinstance(materials, dict) or not materials:
        errors.append("materials must be a non-empty object")
        materials = {}
    for key, entry in materials.items():
        if entry.get("id") != key:
            errors.append(f"{key}: id mismatch")
        if not re.fullmatch(r"surface:[a-z0-9]+:[a-z0-9_-]+", key):
            errors.append(f"{key}: unstable id pattern")
        if entry.get("license") != "CC0-1.0":
            errors.append(f"{key}: unsupported license")
        physical = entry.get("physical") or {}
        basis = physical.get("basis")
        extent = physical.get("extent_m")
        uncertainty = physical.get("uncertainty_m")
        if basis not in ("provider-declared", "estimated", "unknown"):
            errors.append(f"{key}: invalid physical basis")
        if basis == "unknown":
            if extent is not None or uncertainty is not None:
                errors.append(f"{key}: unknown extent must be null")
        elif not (isinstance(extent, list) and len(extent) == 2
                  and all(isinstance(v, (int, float)) and v > 0 for v in extent)):
            errors.append(f"{key}: extent must be two positive metres")
        elif not (isinstance(uncertainty, list) and len(uncertainty) == 2
                  and all(isinstance(v, (int, float)) and v >= 0 for v in uncertainty)):
            errors.append(f"{key}: extent needs an uncertainty pair")
        maps = entry.get("maps") or {}
        for role, record in maps.items():
            expected = MAP_SEMANTICS.get(role, {}).get("color_space")
            if expected and record.get("color_space") != expected:
                errors.append(f"{key}:{role}: color space must be {expected}")
            if expected and set(record.get("declared_color_spaces") or []) != {expected}:
                errors.append(f"{key}:{role}: variant color spaces disagree with {expected}")
            if not record.get("variants"):
                errors.append(f"{key}:{role}: no variants")
            for variant in record.get("variants", []):
                if not re.fullmatch(r"[a-f0-9]{64}", variant.get("sha256") or ""):
                    errors.append(f"{key}:{role}: invalid sha256")
            density = record.get("texel_density_px_per_m")
            if density is not None and basis == "unknown":
                errors.append(f"{key}:{role}: density without an extent")
            if density is not None and (density["x"] <= 0 or density["y"] <= 0):
                errors.append(f"{key}:{role}: non-positive density")
        for required in REQUIRED_ROLES:
            if required not in maps:
                errors.append(f"{key}: missing required map {required}")
        gpu = entry.get("cost", {}).get("gpu_estimate_bytes")
        if gpu is not None and (not isinstance(gpu, int) or gpu < 0):
            errors.append(f"{key}: invalid gpu estimate")
    for path, value in walk_strings(document):
        lowered = value.lower()
        if path and path[0] in ("materials",):
            for denied in RENDERER_DENY:
                if denied in lowered:
                    errors.append(f"{'/'.join(path)}: renderer-specific value {value!r}")
        for denied in LOCATION_DENY:
            if denied in lowered:
                errors.append(f"{'/'.join(path)}: location constant {value!r}")
    for key in document:
        if key.lower() in RENDERER_DENY:
            errors.append(f"renderer-specific key {key}")
    return errors


LAYER_KINDS = {
    "macro_color": {"material_required": False,
                    "params": {"scale_m": (0.01, 1000), "contrast": (0, 4)}},
    "micro_detail": {"material_required": False,
                     "params": {"scale_m": (0.001, 100), "strength": (0, 4)}},
    "detail_normal": {"material_required": True,
                      "params": {"scale_m": (0.001, 100), "strength": (0, 4)}},
    "blend": {"material_required": True, "params": {"factor": (0, 1)}},
    "wetness": {"material_required": False,
                "params": {"amount": (0, 1), "roughness_scale": (0, 4)}},
    "puddle": {"material_required": False,
               "params": {"amount": (0, 1), "mask_threshold": (0, 1)}},
    "snow": {"material_required": False, "params": {"amount": (0, 1), "age": (0, 1)}},
    "dirt": {"material_required": False, "params": {"amount": (0, 1), "height_bias": (-1, 1)}},
    "wear": {"material_required": False, "params": {"amount": (0, 1), "edge_bias": (-1, 1)}},
    "aging": {"material_required": False, "params": {"amount": (0, 1), "fade": (0, 1)}},
    "moss": {"material_required": False, "params": {"amount": (0, 1), "moisture": (0, 1)}},
    "season": {"material_required": False, "params": {"amount": (0, 1), "phase": (0, 1)}},
    "decal": {"material_required": True, "params": {"opacity": (0, 1)}},
}
MAX_LAYERS = 16
LAYER_BLENDS = {"mix", "multiply", "overlay", "screen", "add"}
MASK_SOURCES = {"geometry", "vertex_color", "texture", "slope", "height", "ao",
                "curvature", "noise"}
LAYER_SPACES = {"srgb", "linear"}

# Renderer-neutral examples. They reference verified material IDs but make no
# claim about a specific world object; LUMEN decides how to realize them.
LAYER_PRESETS = {
    "wet-asphalt": {
        "schema": LAYER_SCHEMA, "material_id": "surface:ambientcg:asphalt007",
        "layers": [
            {"id": "micro", "kind": "micro_detail", "blend": "overlay",
             "params": {"scale_m": 0.35, "strength": 0.25}, "seed": 11},
            {"id": "wet", "kind": "wetness", "blend": "multiply",
             "params": {"amount": 0.45, "roughness_scale": 0.6},
             "mask": {"source": "texture", "range": [0.2, 0.8]}, "seed": 11},
            {"id": "puddles", "kind": "puddle", "blend": "mix",
             "params": {"amount": 0.3, "mask_threshold": 0.55}, "seed": 11},
        ]},
    "snow-roof": {
        "schema": LAYER_SCHEMA, "material_id": "surface:ambientcg:roofingtiles006",
        "layers": [
            {"id": "snow", "kind": "snow", "blend": "mix",
             "params": {"amount": 0.8, "age": 0.2},
             "mask": {"source": "slope", "range": [0.55, 1.0]}, "seed": 21},
            {"id": "dirt", "kind": "dirt", "blend": "multiply",
             "params": {"amount": 0.15, "height_bias": -0.2}, "seed": 21},
        ]},
    "moss-stone": {
        "schema": LAYER_SCHEMA, "material_id": "surface:ambientcg:rock020",
        "layers": [
            {"id": "macro", "kind": "macro_color", "blend": "multiply",
             "params": {"scale_m": 6.0, "contrast": 0.3}, "seed": 31},
            {"id": "moss", "kind": "moss", "blend": "mix",
             "params": {"amount": 0.5, "moisture": 0.7},
             "mask": {"source": "height", "range": [0.0, 0.35]}, "seed": 31},
            {"id": "age", "kind": "aging", "blend": "overlay",
             "params": {"amount": 0.25, "fade": 0.1}, "seed": 31},
        ]},
    "worn-facade": {
        "schema": LAYER_SCHEMA, "material_id": "surface:ambientcg:bricks105",
        "layers": [
            {"id": "normal", "kind": "detail_normal", "blend": "mix",
             "material_id": "surface:ambientcg:bricks105",
             "params": {"scale_m": 1.2, "strength": 0.4}, "seed": 41},
            {"id": "dirt", "kind": "dirt", "blend": "multiply",
             "params": {"amount": 0.3, "height_bias": -0.4}, "seed": 41},
            {"id": "wear", "kind": "wear", "blend": "overlay",
             "params": {"amount": 0.4, "edge_bias": 0.7}, "seed": 41},
            {"id": "age", "kind": "aging", "blend": "overlay",
             "params": {"amount": 0.2, "fade": 0.15}, "seed": 41},
        ]},
    "seasonal-grass": {
        "schema": LAYER_SCHEMA, "material_id": "surface:ambientcg:grass001",
        "layers": [
            {"id": "macro", "kind": "macro_color", "blend": "multiply",
             "params": {"scale_m": 4.0, "contrast": 0.2}, "seed": 51},
            {"id": "season", "kind": "season", "blend": "mix",
             "params": {"amount": 0.5, "phase": 0.25}, "seed": 51},
        ]},
    "snow-ground": {
        "schema": LAYER_SCHEMA, "material_id": "surface:ambientcg:snow004",
        "layers": [
            {"id": "snow", "kind": "snow", "blend": "mix",
             "params": {"amount": 0.9, "age": 0.1}, "seed": 61},
            {"id": "dirt", "kind": "dirt", "blend": "multiply",
             "params": {"amount": 0.1, "height_bias": -0.1}, "seed": 61},
        ]},
    "shop-decal": {
        "schema": LAYER_SCHEMA, "material_id": "surface:ambientcg:paintedwood001",
        "layers": [
            {"id": "sign", "kind": "decal", "blend": "mix",
             "material_id": "surface:ambientcg:plastic006",
             "params": {"opacity": 0.9}, "seed": 71},
            {"id": "age", "kind": "aging", "blend": "overlay",
             "params": {"amount": 0.15, "fade": 0.2}, "seed": 71},
        ]},
}


def validate_layer_stack(document):
    errors = []
    if document.get("schema") != LAYER_SCHEMA:
        errors.append(f"schema must be {LAYER_SCHEMA}")
    if not isinstance(document.get("material_id"), str) or not document["material_id"]:
        errors.append("material_id is required")
    layers = document.get("layers")
    if not isinstance(layers, list) or not layers:
        errors.append("layers must be a non-empty list")
        layers = []
    if len(layers) > MAX_LAYERS:
        errors.append(f"at most {MAX_LAYERS} layers")
    seen = set()
    for index, layer in enumerate(layers):
        kind = layer.get("kind")
        if layer.get("id") is not None:
            if not isinstance(layer["id"], str) or not layer["id"]:
                errors.append(f"layer {index}: id must be a non-empty string")
            elif layer["id"] in seen:
                errors.append(f"layer {index}: duplicate id {layer['id']}")
            else:
                seen.add(layer["id"])
        if "blend" in layer and layer["blend"] not in LAYER_BLENDS:
            errors.append(f"layer {index}: unknown blend mode {layer['blend']!r}")
        if "space" in layer and layer["space"] not in LAYER_SPACES:
            errors.append(f"layer {index}: unknown color space {layer['space']!r}")
        mask = layer.get("mask")
        if mask is not None:
            if not isinstance(mask, dict):
                errors.append(f"layer {index}: mask must be an object")
            else:
                if mask.get("source") not in MASK_SOURCES:
                    errors.append(f"layer {index}: invalid mask source")
                value = mask.get("range", [0, 1])
                if not (isinstance(value, list) and len(value) == 2
                        and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in value)
                        and value[0] <= value[1]):
                    errors.append(f"layer {index}: mask range must be two ordered values in [0,1]")
                if "channel" in mask and mask["channel"] not in ("r", "g", "b", "a"):
                    errors.append(f"layer {index}: invalid mask channel")
        rule = LAYER_KINDS.get(kind)
        if not rule:
            errors.append(f"layer {index}: unknown kind {kind!r}")
            continue
        if rule["material_required"] and not layer.get("material_id"):
            errors.append(f"layer {index}: {kind} requires material_id")
        params = layer.get("params", {})
        if not isinstance(params, dict):
            errors.append(f"layer {index}: params must be an object")
            continue
        for key, value in params.items():
            bounds = rule["params"].get(key)
            if bounds is None:
                errors.append(f"layer {index}: unsupported param {key}")
                continue
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                errors.append(f"layer {index}: {key} must be numeric")
            elif not bounds[0] <= value <= bounds[1]:
                errors.append(f"layer {index}: {key} out of documented range")
        if not isinstance(layer.get("seed"), int) or isinstance(layer.get("seed"), bool):
            errors.append(f"layer {index}: integer seed required for determinism")
    for path, value in walk_strings(document):
        for denied in RENDERER_DENY:
            if denied in value.lower():
                errors.append(f"{'/'.join(path)}: renderer-specific value {value!r}")
    return errors


def layer_digest(document):
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=pathlib.Path, help="v1 registry export")
    parser.add_argument("--output", type=pathlib.Path, help="new contract JSON outside Git")
    parser.add_argument("--validate", type=pathlib.Path, help="validate a contract document")
    parser.add_argument("--layers", type=pathlib.Path, help="layer stack to validate")
    parser.add_argument("--validate-layers", action="store_true")
    parser.add_argument("--preset", help="print one built-in layer preset and its digest")
    parser.add_argument("--presets", type=pathlib.Path,
                        help="write all built-in layer presets into this directory")
    args = parser.parse_args()
    if args.source:
        if not args.output:
            parser.error("--output is required with --source")
        contract = build_contract(load_json(args.source))
        errors = validate_contract(contract)
        if errors:
            for error in errors[:20]:
                print("ERROR", error)
            return 1
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(contract, f, indent=2, sort_keys=True)
            f.write("\n")
        print(json.dumps(contract["summary"], sort_keys=True))
        return 0
    if args.validate:
        errors = validate_contract(load_json(args.validate))
        for error in errors[:20]:
            print("ERROR", error)
        print("contract", "PASS" if not errors else "FAIL", len(errors), "errors")
        return 0 if not errors else 1
    if args.layers:
        document = load_json(args.layers)
        errors = validate_layer_stack(document)
        for error in errors[:20]:
            print("ERROR", error)
        print("layers", "PASS" if not errors else "FAIL", len(errors), "errors",
              layer_digest(document))
        return 0 if not errors else 1
    if args.preset or args.presets:
        preset_dir = args.presets.resolve() if args.presets else None
        if preset_dir:
            preset_dir.mkdir(parents=True, exist_ok=True)
        failed = 0
        names = [args.preset] if args.preset else sorted(LAYER_PRESETS)
        for name in names:
            if name not in LAYER_PRESETS:
                parser.error(f"unknown preset: {name}")
            document = LAYER_PRESETS[name]
            errors = validate_layer_stack(document)
            failed += bool(errors)
            for error in errors[:10]:
                print("ERROR", name, error)
            digest = layer_digest(document)
            if preset_dir:
                with (preset_dir / (name + ".json")).open("x", encoding="utf-8") as f:
                    json.dump(document, f, indent=2, sort_keys=True)
                    f.write("\n")
            else:
                print(json.dumps({"preset": name, "digest": digest,
                                  "layers": len(document["layers"])}, sort_keys=True))
        return 0 if not failed else 1
    parser.error("nothing to do")


if __name__ == "__main__":
    sys.exit(main())
