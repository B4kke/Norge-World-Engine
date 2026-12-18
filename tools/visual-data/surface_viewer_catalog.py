"""Build the optional local viewer catalog from the admitted SURFACE-06 maps."""

import argparse
import hashlib
import json
from pathlib import Path

EXTRAS = {
    "roof_bitumen": ("Poly Haven/bitumen", 8),
    "paving_gravel": ("Poly Haven/gravel", 4),
    "road_marking": ("ambientCG/RoadLines001", 1),
}
PH_CHANNELS = {
    "diffuse": "diff",
    "normal_gl": "nor_gl",
    "normal_dx": "nor_dx",
    "roughness": "rough",
    "ao": "ao",
    "height": "disp",
}


def entry_for(root, item, repeat):
    if (item["license"], item["status"], item["authority"]) != (
        "CC0-1.0",
        "processed",
        "presentation-only",
    ):
        raise ValueError("unverified source")
    name = item["asset_id"].lower()
    maps = {}
    for role, suffix in PH_CHANNELS.items():
        if item["provider"] == "Poly Haven":
            filename = f"{name}_{suffix}_2k.jpg"
        elif role != "ao":
            filename = ("displacement" if role == "height" else role) + ".jpg"
        else:
            continue
        (expected,) = [v for path, v in item["variant_files"].items() if path.endswith("/" + filename)]
        path = root / name / filename
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("map outside catalog")
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if sha != expected["sha256"] or len(raw) != expected["byte_size"]:
            raise ValueError(f"registry mismatch for {name}/{role}")
        maps[role] = {
            "path": f"{name}/{filename}",
            "byte_size": len(raw),
            "md5": hashlib.md5(raw, usedforsecurity=False).hexdigest(),
            "sha256": sha,
        }
    return {"asset_id": name, "source_page": item["source_page"], "tile_size_m": repeat, "maps": maps}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--write", action="store_true", help="Update only the three optional entries")
    args = parser.parse_args()
    assets = json.loads(args.registry.read_text())["assets"]
    catalog = json.loads(args.manifest.read_text())
    for slot, (key, repeat) in EXTRAS.items():
        item = assets[key]
        if key != item["provider"] + "/" + item["asset_id"]:
            raise ValueError("provider ID mismatch")
        entry = entry_for(args.manifest.parent, item, repeat)
        if not args.write and catalog["assets"].get(slot) != entry:
            raise ValueError(f"stale catalog entry {slot}")
        catalog["assets"][slot] = entry
    if args.write:
        args.manifest.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
