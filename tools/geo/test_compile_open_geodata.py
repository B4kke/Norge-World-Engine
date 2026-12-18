"""Offline synthetic contract tests; no provider requests."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from pyproj import Transformer
import compile_open_geodata as m

class OpenGeoTests(unittest.TestCase):
    def test_raster_mapping_nodata_checksum_and_license(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/"species.tif"
            with rasterio.open(path,"w",driver="GTiff",height=2,width=2,count=1,
                    dtype="uint8",crs=m.CRS,transform=from_bounds(*m.BOUNDS,2,2),nodata=255) as ds:
                ds.write(np.array([[1,2],[255,3]],dtype=np.uint8),1)
            spec=dict(kind="species",path=path.name,source="fixture",source_url="https://example.org",
                      attribution="fixture",edition="synthetic",license="NLOD-1.0",
                      sha256=m.sha(path),codes={"1":"spruce","2":"pine","3":"broadleaf"})
            layer=m.compile_grid(spec,root)
            a=np.array(layer["values"]).reshape(300,300)
            self.assertEqual([a[0,0],a[0,-1],a[-1,0],a[-1,-1]],[1,2,0,3])
            self.assertEqual(layer["known_cells"],67500)
            for bad in [dict(spec,sha256="0"*64),dict(spec,license="restricted")]:
                with self.assertRaises(ValueError): m.compile_grid(bad,root)
    def test_polygon_conflict_is_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/"land.json"
            polygon={"type":"Polygon","coordinates":[[[610000,6676000],[613000,6676000],[613000,6679000],[610000,6679000],[610000,6676000]]]}
            smaller={"type":"Polygon","coordinates":[[[610000,6676000],[611500,6676000],[611500,6679000],[610000,6679000],[610000,6676000]]]}
            path.write_text(json.dumps({"type":"FeatureCollection","features":[
                {"type":"Feature","properties":{"code":"a"},"geometry":polygon},
                {"type":"Feature","properties":{"code":"b"},"geometry":smaller}]}))
            spec=dict(kind="landcover",format="geojson",crs=m.CRS,field="code",path=path.name,
                      source="fixture",source_url="https://example.org",attribution="fixture",edition="synthetic",
                      license="CC-BY-4.0",sha256=m.sha(path),codes={"a":"forest","b":"field"})
            layer=m.compile_grid(spec,root)
            a=np.array(layer["values"]).reshape(300,300)
            self.assertEqual(a[0,0],0);self.assertEqual(a[0,-1],1)
            self.assertEqual(layer["known_cells"],45000)
    def test_nvdb_explicit_geometry_and_unplaced(self):
        x,y=Transformer.from_crs(m.CRS,m.nv.SOURCE_CRS,always_xy=True).transform(611000,6677000)
        def fetch(url):
            type_id=int(urlsplit(url).path.rsplit("/",1)[-1])
            objects=[{"id":1,"geometri":{"srid":5973,"wkt":f"POINT ({x} {y})","egengeometri":True}},
                     {"id":2,"geometri":{"srid":25832,"wkt":"POINT (611000 6677000)"}}] if type_id==83 else []
            return json.dumps({"objekter":objects,"metadata":{"returnert":len(objects)}}).encode()
        result=m.compile_nvdb(fetch)
        self.assertEqual(len(result["snapshots"]),len(m.TYPES))
        self.assertEqual(len(result["features"]),1)
        self.assertTrue(result["features"][0]["own_geometry"])
        self.assertAlmostEqual(result["features"][0]["geometry"]["coordinates"][0],611000,places=3)
        self.assertEqual(next(s for s in result["snapshots"] if s["type_id"]==83)["unplaced"],1)
    def test_speed_rule_identity_and_restrictions(self):
        loc={"veglenkesekvensid":12,"startposisjon":0.1,"sluttposisjon":0.8}
        obj={"id":7,"egenskaper":[{"id":2021,"verdi":"30"}],
             "lokasjon":{"stedfestinger":[loc,dict(loc,retning="MED"),dict(loc,kjørefelt=["1"])]}}
        rules=list(m.speed_rules(obj))
        self.assertEqual([r["kmh"] for r in rules],[30,30,30])
        self.assertEqual([r["unrestricted"] for r in rules],[True,False,False])
        obj["egenskaper"]=[{"id":2021,"verdi":2738}]
        self.assertIsNone(list(m.speed_rules(obj))[0]["kmh"])
        obj["lokasjon"]["stedfestinger"]=[dict(loc,startposisjon=-1)]
        self.assertEqual(list(m.speed_rules(obj)),[])
    def test_road_width_pagination_and_invalid_primary_fallback(self):
        from unittest.mock import patch
        from urllib.parse import parse_qs
        import compile_nvdb_road_realism as road
        t=Transformer.from_crs(m.CRS,m.nv.SOURCE_CRS,always_xy=True)
        a,b=t.transform(611100,6677100); c,d=t.transform(611200,6677200)
        geometry={"srid":5973,"wkt":f"LINESTRING ({a} {b}, {c} {d})"}
        def obj(id,sequence,width):
            return {"id":id,"geometri":geometry,
                "egenskaper":[{"navn":"Dekkebredde","verdi":width}],
                "lokasjon":{"stedfestinger":[{"veglenkesekvensid":sequence,"startposisjon":0,"sluttposisjon":1}]}}
        def fetch(url):
            parsed=urlsplit(url); type_id=int(parsed.path.rsplit("/",1)[-1])
            cursor=parse_qs(parsed.query).get("start",[""])[0]
            metadata={}
            if type_id==838 and not cursor:
                items=[obj(1,1,0)];metadata["neste"]={"start":"more"}
            elif type_id==838 and cursor=="more": items=[obj(2,2,5)]
            elif type_id==583: items=[obj(3,1,4)]
            else: items=[]
            metadata["returnert"]=len(items)
            return json.dumps({"objekter":items,"metadata":metadata}).encode()
        with patch.object(road,"fetch_bytes",fetch):
            artifact,_=road.compile_artifact()
        self.assertEqual({f["source_object_id"] for f in artifact["width_features"]},{2,3})
        self.assertEqual(next(s for s in artifact["source_snapshots"] if s["type_id"]==838)["page_count"],2)
    def test_volume_requires_explicit_two_way_and_year(self):
        loc={"veglenkesekvensid":12,"startposisjon":0.1,"sluttposisjon":0.8}
        obj={"id":7,"egenskaper":[{"id":4623,"verdi":1000},{"id":4621,"verdi":2025},
             {"id":4624,"verdi":12},{"id":12083,"enum_id":21001}],
             "lokasjon":{"stedfestinger":[loc]}}
        rule=list(m.volume_rules(obj))[0]
        self.assertEqual((rule["aadt"],rule["year"],rule["long_vehicle_percent"]),(1000,2025,12))
        self.assertTrue(rule["unrestricted"])
        obj["egenskaper"][-1]={"id":12083,"enum_id":21002}
        self.assertFalse(list(m.volume_rules(obj))[0]["unrestricted"])
    def test_surface_wearing_layer_only(self):
        loc={"veglenkesekvensid":12,"startposisjon":0.1,"sluttposisjon":0.8}
        obj={"id":7,"egenskaper":[{"id":8741,"enum_id":11569},{"id":1216,"enum_id":3615}],
             "lokasjon":{"stedfestinger":[loc]}}
        self.assertEqual(list(m.surface_rules(obj))[0]["surface"],"gravel")
        obj["egenskaper"][0]={"id":8741,"enum_id":11570}
        self.assertEqual(list(m.surface_rules(obj)),[])
        obj["egenskaper"][0]={"id":8741,"enum_id":11569}
        obj["egenskaper"][1]={"id":1216,"enum_id":999999}
        self.assertIsNone(list(m.surface_rules(obj))[0]["surface"])
if __name__=="__main__": unittest.main()
