import json
import unittest

import surface_resolver as sr


def contract(materials):
    return {"schema": "nwe.surface.material-contract/2",
            "materials": {m["id"]: m for m in materials}}


def material(identity, category, source_id):
    return {"id": identity, "source_id": source_id, "provider": "ambientCG",
            "license": "CC0-1.0", "semantics": {"class": category, "subclass": None}}


LIBRARY = contract([
    material("surface:ambientcg:asphalt007", "road", "Asphalt007"),
    material("surface:ambientcg:asphalt009", "road", "Asphalt009"),
    material("surface:ambientcg:pavingstones070", "paving", "PavingStones070"),
    material("surface:ambientcg:concrete030", "facade", "Concrete030"),
    material("surface:ambientcg:concrete031", "facade", "Concrete031"),
    material("surface:ambientcg:metal048a", "metal", "Metal048A"),
    material("surface:ambientcg:wood001", "wood", "Wood001"),
    material("surface:ambientcg:grass001", "grass", "Grass001"),
    material("surface:ambientcg:snow004", "winter", "Snow004"),
])


def request(domain, subclass, attributes=None, evidence=None, request_id="r1"):
    return {"schema": sr.REQUEST_SCHEMA, "request_id": request_id,
            "object": {"id": "obj:1", "class": domain, "subclass": subclass,
                       "attributes": attributes or {}},
            "evidence": evidence or []}


class ResolverTest(unittest.TestCase):
    def test_explicit_rule_is_documented(self):
        row = sr.resolve(LIBRARY, request("road", "main", {"surface": "asphalt"}))
        self.assertEqual(row["level"], "documented")
        self.assertEqual(row["rule"], "road.asphalt")
        self.assertTrue(row["material_id"].startswith("surface:ambientcg:asphalt0"))

    def test_class_and_keyword_can_be_probable(self):
        row = sr.resolve(LIBRARY, request("building", "plaza", {"surface": "pavingstones"}))
        self.assertEqual(row["level"], "probable")
        self.assertEqual(row["material_id"], "surface:ambientcg:pavingstones070")

    def test_unknown_domain_material_is_missing(self):
        row = sr.resolve(LIBRARY, request("water", "surface"))
        self.assertEqual(row["level"], "missing")
        self.assertIsNone(row["material_id"])
        self.assertEqual(row["gap"], "water surface")

    def test_documented_gap_is_not_filled_by_a_lookalike(self):
        row = sr.resolve(LIBRARY, request("building", "glass"))
        self.assertEqual(row["level"], "missing")
        self.assertIsNone(row["material_id"])

    def test_newest_evidence_wins_and_old_stays_as_provenance(self):
        evidence = [
            {"kind": "nvdb", "field": "surface", "value": "asphalt", "source": "NVDB",
             "observed_at": "2020-01-01"},
            {"kind": "nvdb", "field": "surface", "value": "gravel", "source": "NVDB",
             "observed_at": "2026-06-01"},
        ]
        row = sr.resolve(LIBRARY, request("road", "residential", evidence=evidence))
        self.assertEqual(row["evidence_used"][0]["value"], "gravel")
        self.assertEqual([e["value"] for e in row["evidence_superseded"]], ["asphalt"])
        self.assertEqual(row["level"], "missing")
        self.assertIsNone(row["material_id"])

    def test_selection_is_deterministic_and_alternatives_sorted(self):
        req = request("building", "wood_vertical")
        first = sr.resolve(LIBRARY, req)
        second = sr.resolve(LIBRARY, req)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        scores = [row["score"] for row in first["alternatives"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_rules_are_location_free_and_renderer_free(self):
        text = json.dumps(sr.RULES).lower()
        for forbidden in ("nannestad", "three", "webgpu", "webgl", "shader", "wgsl"):
            self.assertNotIn(forbidden, text)
        domains = {rule["domain"] for rule in sr.RULES}
        self.assertLessEqual(domains, set(sr.DOMAINS))
        for rule in sr.RULES:
            if "category" in rule:
                self.assertIn(rule["category"], {c for values in sr.DOMAINS.values() for c in values})

    def test_coverage_reports_levels_and_gaps(self):
        report = sr.coverage(LIBRARY)
        self.assertEqual(report["schema"], sr.COVERAGE_SCHEMA)
        self.assertEqual(report["requests"], len(sr.PRESETS))
        self.assertIn("missing", report["levels"])
        gaps = {row["gap"] for row in report["missing"]}
        self.assertIn("water surface", gaps)

    def test_nvdb_gravel_requires_actual_family(self):
        lib=contract([material("surface:ambientcg:pavingstones070","paving","PavingStones070")])
        req=request("road","residential",evidence=[{"field":"surface","value":"grus","source":"NVDB","observed_at":"2026-12-16"}])
        row=sr.resolve(lib,req)
        self.assertEqual(row["level"],"missing")
        self.assertIsNone(row["material_id"])
        self.assertEqual(row["reason_codes"],["no-family-match"])
        lib["materials"]["surface:test:gravel001"]=material("surface:test:gravel001","paving","Gravel001")
        row=sr.resolve(lib,req)
        self.assertEqual(row["level"],"documented")
        self.assertEqual(row["material_id"],"surface:test:gravel001")

    def test_nature_gravel_uses_paving_family(self):
        lib=contract([material("surface:test:gravel001","paving","Gravel001")])
        row=sr.resolve(lib,request("nature","gravel"))
        self.assertEqual((row["level"],row["material_id"]),
                         ("documented","surface:test:gravel001"))

    def test_roof_felt_requires_bitumen_family(self):
        lib=contract([material("surface:test:roofingtiles001","roof","RoofingTiles001")])
        row=sr.resolve(lib,request("building","roof_felt"))
        self.assertEqual(row["level"],"missing")
        self.assertIsNone(row["material_id"])
        lib["materials"]["surface:test:bitumen001"]=material("surface:test:bitumen001","roof","Bitumen001")
        row=sr.resolve(lib,request("building","roof_felt"))
        self.assertEqual((row["level"],row["material_id"]),
                         ("documented","surface:test:bitumen001"))

    def test_marking_paint_requires_roadlines_family(self):
        lib=contract([material("surface:test:asphalt001","road","Asphalt001")])
        row=sr.resolve(lib,request("marking","paint"))
        self.assertEqual(row["level"],"missing")
        self.assertIsNone(row["material_id"])
        lib["materials"]["surface:test:roadlines001"]=material("surface:test:roadlines001","road","RoadLines001")
        row=sr.resolve(lib,request("marking","paint"))
        self.assertEqual((row["level"],row["material_id"]),
                         ("documented","surface:test:roadlines001"))

    def test_forge_roles_and_unknown_scale(self):
        lib=contract([*LIBRARY["materials"].values(),
                      material("surface:test:roofingtiles001","roof","RoofingTiles001"),
                      material("surface:test:corrugated001","roof","Corrugated001")])
        for role in ("building.roof","building.facade","building.floor"):
            req=request("building","gable",{"roof_kind":"wood","geometry_source":"metal","facade_coverage":.9})
            req["object"]["role"]=role
            self.assertIsNone(sr.resolve(lib,req)["material_id"])
        for value in ("roof_metal","metal roof"):
            req=request("building",None,{"material":value})
            req["object"]["role"]="building.roof"
            row=sr.resolve(lib,req)
            self.assertEqual(row["material_id"],"surface:test:corrugated001")
            self.assertIsNone(row["physical_extent_m"])
            self.assertEqual(row["physical_scale_basis"],"unknown")
        req=request("building",None,{"material":"metal_facade"})
        req["object"]["role"]="building.facade"
        self.assertEqual(sr.resolve(lib,req)["material_id"],"surface:ambientcg:metal048a")
        req["object"]["role"]="building.roof"
        self.assertIsNone(sr.resolve(lib,req)["material_id"])

    def test_camel_case_provider_names_match_their_family(self):
        lib=contract([material("surface:ambientcg:paintedplaster001","facade","PaintedPlaster001"),
                      material("surface:ambientcg:corrugatedsteel005","roof","CorrugatedSteel005")])
        row=sr.resolve(lib,request("building","plaster"))
        self.assertEqual((row["level"],row["material_id"]),
                         ("documented","surface:ambientcg:paintedplaster001"))
        row=sr.resolve(lib,request("building","roof_metal"))
        self.assertEqual((row["level"],row["material_id"]),
                         ("documented","surface:ambientcg:corrugatedsteel005"))

    def test_normalization_splits_camel_case(self):
        self.assertEqual(sr.normalize("PaintedPlaster001"),"painted plaster 001")
        self.assertEqual(sr.normalize("CorrugatedSteel005"),"corrugated steel 005")

    def test_roof_role_without_evidence_never_gets_a_facade(self):
        lib=contract([*LIBRARY["materials"].values(),
                      material("surface:test:roofingtiles001","roof","RoofingTiles001")])
        req=request("building","gable")
        req["object"]["role"]="building.roof"
        row=sr.resolve(lib,req)
        self.assertIsNone(row["material_id"])
        self.assertEqual(row["level"],"missing")
        req["object"]["role"]="building.floor"
        self.assertEqual(sr.resolve(lib,req)["gap"],"unassigned shell underside")

    def test_newer_material_overrides_old_hint(self):
        req=request("road","asphalt",{"surface":"asphalt"},[
            {"field":"surface","value":"grus","source":"NVDB","observed_at":"2026-12-16"}])
        self.assertEqual(sr.resolve(LIBRARY,req)["rule"],"road.gravel")
        self.assertIsNone(sr.resolve(LIBRARY,req)["material_id"])


if __name__ == "__main__":
    unittest.main()
