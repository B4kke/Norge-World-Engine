import tempfile
import unittest
from pathlib import Path
import json
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Polygon, mapping
from nwe_compiler.reconstruction_grid import Grid, grid_points, lidar_layers, fuse_candidates, relative_height
from nwe_compiler.reconstruction_roof import fit_roof, roof_facets, closed_building_shell
from nwe_compiler.reconstruction_vegetation import canopy_candidates
from nwe_compiler.reconstruction_cli import compile_candidate, digest
from nwe_compiler.canonical import canonical_bytes

class ReconstructionTests(unittest.TestCase):
    def test_grid(self):
        g=Grid(0,2,1,2,2)
        xyz=np.array([[.2,1.8,10],[.3,1.7,12],[1.2,.7,8],[2.1,.2,100]])
        out,count=grid_points(g,xyz,min_count=2)
        self.assertEqual(out[0,0],11)
        self.assertEqual(count.sum(),3)
        self.assertTrue(np.isnan(out[1,1]))
        a=np.array([[1,2],[np.nan,4]])
        b=np.array([[1.1,7],[3,np.nan]])
        f=fuse_candidates(g,{"a":a,"b":b},tolerance_m=.2,priority=["a","b"])
        self.assertEqual(f["source"].tolist(),[[1,-1],[2,1]])
        self.assertTrue(np.isnan(f["height"][0,1]))
        d,c=relative_height(a,b)
        self.assertTrue(c[0,0]==False)
        self.assertTrue(np.isnan(d[1,0]))
        d,c=relative_height(np.array([10.]),np.array([8.]))
        self.assertTrue(c[0] and np.isnan(d[0]))
        layers=lidar_layers(g,xyz,np.array([2,2,6,7]),min_count=1)
        self.assertEqual(layers["ground"][0,0],11)
        self.assertEqual(layers["roof"][1,1],8)
        self.assertRaises(ValueError,fuse_candidates,g,{"a":a},tolerance_m=.2,priority=["x"])

    def test_roof_and_shell(self):
        p=Polygon([(0,0),(16,0),(16,10),(0,10)])
        x,y=np.meshgrid(np.arange(.25,16,.5),np.arange(.25,10,.5))
        z=110-.55*np.abs(y-5)
        xyz=np.column_stack((x.ravel(),y.ravel(),z.ravel()))
        model=fit_roof(xyz,p)
        self.assertEqual(model["status"],"inferred")
        self.assertEqual(model["kind"],"gable")
        self.assertLess(model["holdout_rmse_m"],.1)
        self.assertEqual(fit_roof(xyz[:15],p)["status"],"insufficient-points")
        triangles=roof_facets(model,p)
        shell=closed_building_shell(triangles,lambda x,y:100)
        self.assertEqual(shell["status"],"candidate")
        self.assertEqual(closed_building_shell(triangles,lambda x,y:None)["status"],"unresolved-ground-at-shell")
        self.assertEqual(fit_roof(np.column_stack((x.ravel(),y.ravel(),np.full(x.size,110))),p)["kind"],"flat")
        noise=xyz.copy(); noise[:,2]+=np.random.default_rng(42).normal(0,2,len(noise))
        self.assertEqual(fit_roof(noise,p)["status"],"complex-or-unsupported")
        np.testing.assert_allclose(sum(Polygon([(a,b) for a,b,_ in t]).area for t in triangles),p.area)

    def test_canopy(self):
        g=Grid(0,10,1,10,10)
        terrain=np.full(g.shape,100.)
        veg=np.full(g.shape,np.nan)
        veg[1:4,1:4]=110
        veg[6:9,6:9]=115
        veg[0,0]=101
        c=canopy_candidates(g,veg,terrain)
        self.assertEqual(len(c),2)
        self.assertEqual(sorted(x["height_p95_m"] for x in c),[10,15])
        self.assertEqual(sorted(x["area_m2"] for x in c),[9,9])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); grid=Grid(611000,6678000,.5,40,32)
            x,y=grid.xy()
            ground=np.full(grid.shape,100,dtype=np.float32)
            roof=110-.55*np.abs(y-(grid.north-8))
            for name,data in [("dtm",ground),("dom",roof),("photogeometry",roof+.03)]:
                with rasterio.open(root/(name+".tif"),"w",driver="GTiff",width=grid.width,height=grid.height,count=1,dtype="float32",crs="EPSG:25832",transform=from_origin(grid.west,grid.north,grid.cell,grid.cell)) as ds:
                    ds.write(data.astype("float32"),1)
            polygon=Polygon([(611002,6677987),(611018,6677987),(611018,6677997),(611002,6677997)])
            (root/"buildings.json").write_text(json.dumps({"type":"FeatureCollection","features":[{"type":"Feature","id":"test","geometry":mapping(polygon),"properties":{}}]}))
            files={"dtm":"dtm.tif","dom":"dom.tif","photogeometry":"photogeometry.tif","footprints":"buildings.json"}
            manifest={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":grid.__dict__,"sources":{}}
            for name,file in files.items():
                manifest["sources"][name]={"path":file,"sha256":digest(root/file),"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","dataset":name,"snapshot":"synthetic","license":"test","attribution":"fixture"}
            candidate=compile_candidate(manifest,root)
            self.assertEqual(candidate["status"],"EXPERIMENT_ONLY")
            self.assertEqual(candidate["buildings"][0]["status"],"inferred")
            self.assertEqual(candidate["buildings"][0]["shell"]["status"],"candidate")
            self.assertEqual(canonical_bytes(candidate),canonical_bytes(compile_candidate(manifest,root)))
            manifest["sources"]["dom"]["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"digest mismatch"): compile_candidate(manifest,root)

if __name__=="__main__": unittest.main()
