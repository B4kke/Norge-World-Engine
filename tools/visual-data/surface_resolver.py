"""Deterministic, engine-neutral material resolver for SURFACE contract v2.

A request describes an object's semantics and evidence; the resolver returns a
material ID with an explicit evidence level:

* ``documented`` - a named rule matched a source semantic (for example an NVDB
  surface value) and a material in that family exists;
* ``probable`` - no rule matched, but the object class and matching material
  family words agree;
* ``fallback`` - only the broad object class is known;
* ``missing`` - no material in the verified library covers the request.

The resolver never claims geographic truth: FORGE owns objects and their
position, SURFACE owns material identity. Rules are generic, contain no
location constants, and the same request always returns the same choice
(sorted alternatives and an explicit tie-break by material ID).

Example::

    python3 tools/visual-data/surface_resolver.py \\
        --contract /tmp/material-contract-v2.json --request /tmp/request.json
    python3 tools/visual-data/surface_resolver.py \\
        --contract /tmp/material-contract-v2.json --coverage /tmp/coverage.json
"""
import argparse
import json
import pathlib

REQUEST_SCHEMA = "nwe.surface.material-request/1"
SELECTION_SCHEMA = "nwe.surface.material-selection/1"
COVERAGE_SCHEMA = "nwe.surface.material-coverage/1"

DOMAINS = {
    "road": ("road", "paving"),
    "parking": ("road", "paving"),
    "sidewalk": ("paving",),
    "curb": ("paving", "metal"),
    "shoulder": ("road", "paving"),
    "bus_stop": ("paving", "metal"),
    "manhole": ("metal",),
    "marking": ("road",),
    "building": ("facade", "roof", "wood", "metal", "paving"),
    "nature": ("forest", "grass", "soil", "rock", "winter"),
    "water": (),
}

# A rule states a material family for a source semantic. ``gap`` marks a
# semantic with no verified material; it must not be filled by a lookalike.
RULES = (
    {"id": "road.asphalt", "domain": "road",
     "terms": ("asphalt", "asfalt", "bitumen"), "category": "road",
     "hints": ("asphalt",)},
    {"id": "road.gravel", "domain": "road", "terms": ("gravel", "grus"),
     "category": "paving", "hints": ("pavingstones",)},
    {"id": "road.marking", "domain": "marking", "terms": ("marking", "merking", "paint"),
     "gap": "road marking paint"},
    {"id": "parking.asphalt", "domain": "parking", "terms": ("asphalt", "asfalt"),
     "category": "road", "hints": ("asphalt",)},
    {"id": "sidewalk.paving", "domain": "sidewalk",
     "terms": ("paving", "stein", "flagstone", "concrete", "betong"),
     "category": "paving", "hints": ("pavingstones",)},
    {"id": "curb.concrete", "domain": "curb", "terms": ("curb", "kantstein", "concrete"),
     "category": "paving", "hints": ("pavingstones", "concrete")},
    {"id": "shoulder.gravel", "domain": "shoulder", "terms": ("gravel", "grus", "shoulder"),
     "category": "paving", "hints": ("pavingstones",)},
    {"id": "manhole.metal", "domain": "manhole", "terms": ("manhole", "kumlokk", "metal"),
     "category": "metal", "hints": ("metal",)},
    {"id": "building.wood", "domain": "building",
     "terms": ("wood", "timber", "tre", "cladding", "panel", "plank"),
     "category": "wood", "hints": ("wood", "plank")},
    {"id": "building.brick", "domain": "building", "terms": ("brick", "tegl"),
     "category": "facade", "hints": ("bricks",)},
    {"id": "building.plaster", "domain": "building", "terms": ("plaster", "puss"),
     "category": "facade", "hints": ("plaster",)},
    {"id": "building.concrete", "domain": "building", "terms": ("concrete", "betong"),
     "category": "facade", "hints": ("concrete",)},
    {"id": "building.foundation", "domain": "building",
     "terms": ("foundation", "grunnmur", "sokkel"), "category": "facade",
     "hints": ("concrete", "bricks")},
    {"id": "building.metal_facade", "domain": "building",
     "terms": ("metal facade", "metallfasade", "cladding metal"), "category": "metal",
     "hints": ("metal",)},
    {"id": "building.roof_tile", "domain": "building",
     "terms": ("roof tile", "takstein", "tile", "teglstein"), "category": "roof",
     "hints": ("roofingtiles",)},
    {"id": "building.roof_metal", "domain": "building",
     "terms": ("metal roof", "stål", "steel", "aluminium", "corrugated"),
     "category": "roof", "hints": ("corrugated", "metal")},
    {"id": "building.roof_felt", "domain": "building",
     "terms": ("roof felt", "takpapp", "bitumen"), "gap": "roof felt / bitumen"},
    {"id": "building.glass", "domain": "building", "terms": ("glass", "vindu"),
     "gap": "glass"},
    {"id": "building.window_frame", "domain": "building",
     "terms": ("window frame", "vinduskarm", "door frame", "dørkarm"),
     "category": "wood", "hints": ("wood",)},
    {"id": "nature.forest", "domain": "nature", "terms": ("forest", "skog", "bark"),
     "category": "forest", "hints": ("forest", "bark")},
    {"id": "nature.grass", "domain": "nature",
     "terms": ("grass", "lawn", "plen", "meadow", "eng"), "category": "grass",
     "hints": ("grass",)},
    {"id": "nature.farmland", "domain": "nature",
     "terms": ("farmland", "field", "åker", "cultivated", "jordbruk"),
     "category": "soil", "hints": ("soil", "ground")},
    {"id": "nature.moss", "domain": "nature", "terms": ("moss", "mose"),
     "category": "forest", "hints": ("moss",)},
    {"id": "nature.gravel", "domain": "nature", "terms": ("gravel", "grus"),
     "gap": "natural gravel"},
    {"id": "nature.rock", "domain": "nature",
     "terms": ("rock", "stein", "mountain", "fjell"), "category": "rock",
     "hints": ("rock", "cliff")},
    {"id": "nature.snow", "domain": "nature", "terms": ("snow", "snø", "ice", "is"),
     "category": "winter", "hints": ("snow",)},
    {"id": "nature.water", "domain": "nature", "terms": ("water", "vann"),
     "gap": "water surface"},
    {"id": "water.surface", "domain": "water", "terms": ("water", "vann"),
     "gap": "water surface"},
)

LEVEL_CONFIDENCE = {"documented": 0.8, "probable": 0.6, "fallback": 0.2, "missing": 0.0}


def load_json(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def request_text(request, evidence_used):
    obj = request.get("object", {})
    parts = [str(obj.get("subclass") or "")]
    parts += [str(value) for value in (obj.get("attributes") or {}).values()]
    parts += [str(entry.get("value") or "") for entry in evidence_used]
    return " ".join(parts).lower()


def merge_evidence(evidence):
    """Newest documented value per field wins; older values stay as provenance."""
    by_field = {}
    for entry in evidence:
        field = entry.get("field") or entry.get("kind") or "unknown"
        by_field.setdefault(field, []).append(entry)
    used, superseded = [], []
    for field in sorted(by_field):
        entries = sorted(by_field[field], key=lambda e: (e.get("observed_at") or "", e.get("source") or ""),
                         reverse=True)
        used.append(entries[0])
        superseded.extend(entries[1:])
    return used, superseded


def rule_for(domain, text):
    for rule in RULES:
        if rule["domain"] != domain:
            continue
        if any(term in text for term in rule["terms"]):
            return rule
    return None


def candidates(contract, domain):
    allowed = DOMAINS.get(domain)
    if not allowed:
        return []
    return [entry for entry in contract["materials"].values()
            if entry["semantics"]["class"] in allowed]


def score_material(entry, text, rule):
    score = 1
    reasons = ["class-domain"]
    if rule and rule.get("category") and entry["semantics"]["class"] == rule["category"]:
        score += 10
        reasons.append("rule-category:" + rule["id"])
    name = (entry["source_id"] + " " + (entry["semantics"].get("subclass") or "")).lower()
    for token in sorted({token for token in text.replace("_", " ").split() if len(token) >= 3}):
        if token in name:
            score += 3
            reasons.append("keyword:" + token)
    if rule:
        for hint in rule.get("hints", ()):
            if hint in entry["source_id"].lower():
                score += 2
                reasons.append("hint:" + hint)
    return score, reasons


def resolve(contract, request):
    if request.get("schema") != REQUEST_SCHEMA:
        raise ValueError(f"request schema must be {REQUEST_SCHEMA}")
    obj = request.get("object") or {}
    domain = obj.get("class")
    if domain not in DOMAINS:
        raise ValueError(f"unknown object class: {domain!r}")
    used, superseded = merge_evidence(request.get("evidence", []))
    text = request_text(request, used)
    rule = rule_for(domain, text)
    if rule is None and not DOMAINS.get(domain):
        rule = next((entry for entry in RULES
                     if entry["domain"] == domain and entry.get("gap")), None)
    selection = {"schema": SELECTION_SCHEMA, "request_id": request.get("request_id"),
                 "object_id": obj.get("id"), "domain": domain,
                 "evidence_used": used, "evidence_superseded": superseded}
    if rule and rule.get("gap"):
        selection.update({"material_id": None, "level": "missing",
                          "confidence": 0.0, "rule": rule["id"],
                          "gap": rule["gap"], "alternatives": [],
                          "reason_codes": ["no-verified-material"]})
        return selection
    ranked = []
    for entry in candidates(contract, domain):
        score, reasons = score_material(entry, text, rule)
        ranked.append({"material_id": entry["id"], "score": score, "reasons": reasons})
    ranked.sort(key=lambda row: (-row["score"], row["material_id"]))
    if not ranked:
        selection.update({"material_id": None, "level": "missing", "confidence": 0.0,
                          "rule": rule["id"] if rule else None,
                          "gap": "no material in domain " + domain,
                          "alternatives": [], "reason_codes": ["empty-domain"]})
        return selection
    best = ranked[0]
    if rule and any(reason.startswith("rule-category") for reason in best["reasons"]):
        level = "documented"
    elif best["score"] >= 4:
        level = "probable"
    else:
        level = "fallback"
    selection.update({"material_id": best["material_id"], "level": level,
                      "confidence": LEVEL_CONFIDENCE[level],
                      "rule": rule["id"] if rule else None,
                      "reason_codes": best["reasons"],
                      "alternatives": ranked[1:6]})
    return selection


PRESETS = (
    # traffic
    {"request_id": "road.main.asphalt", "object": {"id": "t:road:main", "class": "road", "subclass": "main", "attributes": {"surface": "asphalt"}}},
    {"request_id": "road.residential.asphalt", "object": {"id": "t:road:res", "class": "road", "subclass": "residential", "attributes": {"surface": "asphalt"}}},
    {"request_id": "road.gravel", "object": {"id": "t:road:gravel", "class": "road", "subclass": "gravel", "attributes": {"surface": "gravel"}}},
    {"request_id": "parking.asphalt", "object": {"id": "t:parking", "class": "parking", "subclass": "asphalt"}},
    {"request_id": "sidewalk.paving", "object": {"id": "t:sidewalk", "class": "sidewalk", "subclass": "paving"}},
    {"request_id": "curb.concrete", "object": {"id": "t:curb", "class": "curb", "subclass": "concrete"}},
    {"request_id": "shoulder.gravel", "object": {"id": "t:shoulder", "class": "shoulder", "subclass": "gravel"}},
    {"request_id": "bus_stop.paving", "object": {"id": "t:bus", "class": "bus_stop", "subclass": "paving"}},
    {"request_id": "manhole.metal", "object": {"id": "t:manhole", "class": "manhole", "subclass": "metal"}},
    {"request_id": "marking.paint", "object": {"id": "t:marking", "class": "marking", "subclass": "paint"}},
    # buildings
    {"request_id": "building.wood.vertical", "object": {"id": "t:b1", "class": "building", "subclass": "wood_vertical"}},
    {"request_id": "building.wood.horizontal", "object": {"id": "t:b2", "class": "building", "subclass": "wood_horizontal"}},
    {"request_id": "building.brick", "object": {"id": "t:b3", "class": "building", "subclass": "brick"}},
    {"request_id": "building.concrete", "object": {"id": "t:b4", "class": "building", "subclass": "concrete"}},
    {"request_id": "building.plaster", "object": {"id": "t:b5", "class": "building", "subclass": "plaster"}},
    {"request_id": "building.metal_facade", "object": {"id": "t:b6", "class": "building", "subclass": "metal_facade"}},
    {"request_id": "building.glass", "object": {"id": "t:b7", "class": "building", "subclass": "glass"}},
    {"request_id": "building.roof_tile", "object": {"id": "t:b8", "class": "building", "subclass": "roof_tile"}},
    {"request_id": "building.roof_felt", "object": {"id": "t:b9", "class": "building", "subclass": "roof_felt"}},
    {"request_id": "building.roof_metal", "object": {"id": "t:b10", "class": "building", "subclass": "roof_metal"}},
    {"request_id": "building.foundation", "object": {"id": "t:b11", "class": "building", "subclass": "foundation"}},
    {"request_id": "building.window_frame", "object": {"id": "t:b12", "class": "building", "subclass": "window_frame"}},
    # nature
    {"request_id": "nature.forest", "object": {"id": "t:n1", "class": "nature", "subclass": "forest"}},
    {"request_id": "nature.lawn", "object": {"id": "t:n2", "class": "nature", "subclass": "lawn"}},
    {"request_id": "nature.meadow", "object": {"id": "t:n3", "class": "nature", "subclass": "meadow"}},
    {"request_id": "nature.farmland", "object": {"id": "t:n4", "class": "nature", "subclass": "farmland"}},
    {"request_id": "nature.gravel", "object": {"id": "t:n5", "class": "nature", "subclass": "gravel"}},
    {"request_id": "nature.rock", "object": {"id": "t:n6", "class": "nature", "subclass": "rock"}},
    {"request_id": "nature.soil", "object": {"id": "t:n7", "class": "nature", "subclass": "soil"}},
    {"request_id": "nature.moss", "object": {"id": "t:n8", "class": "nature", "subclass": "moss"}},
    {"request_id": "nature.water", "object": {"id": "t:n9", "class": "nature", "subclass": "water"}},
    {"request_id": "nature.snow", "object": {"id": "t:n10", "class": "nature", "subclass": "snow"}},
)


def coverage(contract):
    results = []
    for request in PRESETS:
        results.append(resolve(contract, {"schema": REQUEST_SCHEMA, **request}))
    levels = {}
    for row in results:
        levels[row["level"]] = levels.get(row["level"], 0) + 1
    missing = [{"request_id": row["request_id"], "gap": row.get("gap")}
               for row in results if row["level"] == "missing"]
    used = sorted({row["material_id"] for row in results if row["material_id"]})
    return {"schema": COVERAGE_SCHEMA, "requests": len(results), "levels": levels,
            "missing": missing, "materials_used": used, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", required=True, type=pathlib.Path)
    parser.add_argument("--request", type=pathlib.Path)
    parser.add_argument("--coverage", type=pathlib.Path,
                        help="write the built-in coverage report here")
    args = parser.parse_args()
    contract = load_json(args.contract)
    if args.request:
        selection = resolve(contract, load_json(args.request))
        print(json.dumps(selection, indent=2, sort_keys=True))
    if args.coverage:
        report = coverage(contract)
        with args.coverage.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")
        print(json.dumps({"levels": report["levels"], "missing": report["missing"]},
                         sort_keys=True))
    if not args.request and not args.coverage:
        parser.error("nothing to do")


if __name__ == "__main__":
    main()
