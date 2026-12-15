import hashlib,io,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from polyhaven_library import build_plan,stage,relative,checked_url,material_catalog
def rec(name,data):
    return {"url":"https://dl.polyhaven.org/file/ph-assets/"+name,"size":len(data),"md5":hashlib.md5(data).hexdigest()}
class LibraryTests(unittest.TestCase):
    def test_model_dependency_and_integrity(self):
        a=rec("tree.gltf",b"mesh");b=rec("bark.jpg",b"texture")
        a["include"]={"textures/bark.jpg":b}
        catalog={"tree":{"type":2,"dimensions":[100,100,300]}}
        selection=[{"asset_id":"tree","variant":"2k","kind":"model","files":{"model":["gltf","2k","gltf"]}}]
        get=lambda _:{"gltf":{"2k":{"gltf":a}}}
        plan=build_plan(selection,catalog,get,max_bytes=100)
        self.assertEqual(plan["total_bytes"],11)
        self.assertEqual(len(plan["files"]),2)
        with TemporaryDirectory() as t:
            path=Path(t)/"out"
            stage(plan,path,opener=lambda u:io.BytesIO(b"mesh" if u==a["url"] else b"texture"))
            self.assertEqual((path/"tree/2k/textures/bark.jpg").read_bytes(),b"texture")
            self.assertIn(hashlib.sha256(b"mesh").hexdigest(),(path/"manifest.json").read_text())
            with self.assertRaises(ValueError):stage(plan,path)
            with self.assertRaises(ValueError):stage(plan,Path(t)/"bad",opener=lambda _:io.BytesIO(b"bad"))
            self.assertFalse((Path(t)/"bad").exists())
        with self.assertRaises(ValueError):build_plan(selection,catalog,get,max_bytes=10)
        a["include"]={"../outside":b}
        with self.assertRaises(ValueError):build_plan(selection,catalog,get,max_bytes=100)
    def test_shared_catalog(self):
        import json
        roles=("diffuse","normal_gl","normal_dx","roughness")
        source={m:rec(m+".jpg",m.encode()) for m in roles}
        selection=[{"asset_id":"ground","kind":"texture","variant":"2k","files":{m:[m] for m in roles}}]
        plan=build_plan(selection,{"ground":{"type":1}},lambda _:source,max_bytes=1000)
        bindings={m:{"variant_key":"ground/2k","tile_size_m":2} for m in ("terrain","road_asphalt","building_walls","building_roofs")}
        with TemporaryDirectory() as t:
            root=Path(t)/"library"
            stage(plan,root,opener=lambda u:io.BytesIO(Path(u).stem.encode()))
            receipt=json.loads((root/"manifest.json").read_text())
            shared=material_catalog(receipt,bindings,root)
            self.assertEqual(shared["schema"],"nwe.polyhaven-material-catalog/0.1")
            self.assertEqual(shared["assets"]["terrain"]["maps"]["normal_dx"]["sha256"],hashlib.sha256(b"normal_dx").hexdigest())
            (root/"ground/2k/normal_dx.jpg").write_bytes(b"corrupted")
            with self.assertRaises(ValueError):material_catalog(receipt,bindings,root)

    def test_path_and_url(self):
        for p in ("../x","/x","a/../x","a//x","C:/x","a\\x"):
            with self.assertRaises(ValueError):relative(p)
        with self.assertRaises(ValueError):checked_url("https://dl.polyhaven.org.evil.com/x")
        with self.assertRaises(ValueError):checked_url("http://dl.polyhaven.org/x")
if __name__=="__main__":unittest.main()
