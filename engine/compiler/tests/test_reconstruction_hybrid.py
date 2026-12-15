import unittest
import numpy as np
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_asset_fit import tree_fit, fit_tree_assets, deform_tree
from nwe_compiler.reconstruction_asset_library import fit_library
from nwe_compiler.reconstruction_runtime_plan import tree_runtime_plan
from nwe_compiler.reconstruction_object_fit import object_candidates, deform_object, building_fidelity, clearance_checker

def profile(ident=1, height=12., radius=2.):
    return {"crown_id":ident,"status":"profiled","anchor_ground_z_m":100.,"apex_xy":[10.,10.],
            "height_p98_m":height,"touches_tile_edge":False,"upper_to_middle_radius_ratio":.5,
            "stem_candidate":{"xy":[9.,10.]},
            "sections":[{"absolute_z_median_m":100+height*h,"center_offset_m":[0.,.1*i],
                         "radius_p90_m":radius*r,"principal_spread_m":[1.,.5],
                         "major_axis_azimuth_deg":a,"returns":30,"support_quadrants":4}
                        for i,(h,r,a) in enumerate(zip([.35,.55,.75,.9],[.6,1,.8,.4],[179,1,3,5]))]}

class HybridTests(unittest.TestCase):
    def test_tree_independent_dimensions_and_slope(self):
        p=profile();c={"crown_id":1,"area_m2":12}
        fit=fit_tree_assets([p],[c],lambda x,y:99.)[0]
        self.assertEqual(fit["status"],"fit-candidate")
        self.assertEqual(fit["shape_group"],"narrow-tapered")
        self.assertIsNone(fit["species"])
        self.assertEqual(fit["crown_diameter_major_m"],4)
        self.assertEqual(fit["root_ground_z_m"],99)
        v=np.array([[0,0,0],[1,0,0],[0,0,1],[0,0,0],[0,0,1],[1,0,.5],[0,1,.5]])
        part=np.array([0,0,0,1,1,1,1])
        world=deform_tree(v,part,fit)
        np.testing.assert_allclose(world[0],[9,10,99])
        np.testing.assert_allclose(world[2],world[3])
        self.assertAlmostEqual(world[4,2],112)
        self.assertAlmostEqual(np.linalg.norm(world[1,:2]-world[0,:2]),fit["trunk_radius_m"])
        order=np.array([6,0,3,5,4,1,2])
        np.testing.assert_allclose(deform_tree(v[order],part[order],fit),world[order])
        broad=fit_tree_assets([profile(2,8,3.5)],[{"crown_id":2,"area_m2":30}],lambda x,y:99.)[0]
        self.assertEqual(broad["shape_group"],"broad-crown")
        self.assertGreater(broad["crown_diameter_major_m"],fit["crown_diameter_major_m"])
        self.assertNotEqual(broad["trunk_radius_m"],fit["trunk_radius_m"])
        self.assertEqual(fit_tree_assets([p],[c],lambda x,y:None)[0]["status"],"unresolved")
        self.assertEqual(tree_fit({**p,"touches_tile_edge":True},c)["status"],"unresolved")

    def test_runtime_plan(self):
        p=profile();fit=fit_tree_assets([p],[{"crown_id":1,"area_m2":12}],lambda x,y:99.)[0]
        candidate={"schema":"nwe.multisource-reconstruction/0.1-experiment","status":"EXPERIMENT_ONLY",
                   "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":Grid(0,20,.2,100,100).__dict__,
                   "sources":{"lidar":{"sha256":"a"*64}},
                   "hybrid_assets":{"tree_fits":[{"crown_id":2,"status":"unresolved"},fit]}}
        plan=tree_runtime_plan(candidate,candidate_sha256="b"*64)
        self.assertEqual(plan["schema"],"nwe.tree-runtime-plan/1")
        self.assertEqual(plan["unresolved_count"],1)
        self.assertEqual(plan["source_digests"],{"lidar":"a"*64})
        self.assertEqual(plan["trees"][0]["root_ground_z_m"],99.)
        self.assertEqual(plan["trees"][0]["trunk_radius_m"],fit["trunk_radius_m"])
        self.assertNotIn("returns",plan["trees"][0]["sections"][0])
        candidate["hybrid_assets"]["tree_fits"]=[fit,{**fit,"height_m":50}]
        with self.assertRaisesRegex(ValueError,"duplicate"): tree_runtime_plan(candidate,candidate_sha256="b"*64)

    def test_template_library(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from nwe_compiler.reconstruction_cli import digest
        p=profile();fit=fit_tree_assets([p],[{"crown_id":1,"area_m2":12}],lambda x,y:99.)[0]
        # Two non-degenerate test triangles; not a production tree asset.
        v=np.array([[0,0,0],[.5,0,0],[0,0,1],[0,0,0],[.5,0,.5],[0,.5,1]])
        t=np.array([[0,1,2],[3,4,5]]);part=np.array([0,0,0,1,1,1])
        uv=np.array([[0,0],[1,0],[0,1]]*2,dtype=float);materials=np.array([0,1])
        candidate={"status":"EXPERIMENT_ONLY","horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                   "hybrid_assets":{"tree_fits":[fit]}}
        with TemporaryDirectory() as tmp:
            root=Path(tmp);path=root/"tree.npz"
            np.savez(path,vertices=v,triangles=t,part=part,uv=uv,face_material=materials)
            a={"asset_id":"fixture","shape_group":"narrow-tapered","license":"test","attribution":"fixture",
               "path":"tree.npz","sha256":digest(path)}
            catalog={"schema":"nwe.tree-template-library/0.1","assets":[a]}
            one=fit_library(candidate,catalog,root)[0]
            np.testing.assert_array_equal(one["triangles"],t)
            np.testing.assert_array_equal(one["uv"],uv)
            np.testing.assert_array_equal(one["face_material"],materials)
            np.testing.assert_allclose(one["vertices"],deform_tree(v,part,fit))
            self.assertRaises(ValueError,fit_library,candidate,catalog,root,max_triangles=1)
            self.assertEqual(fit_library(candidate,{**catalog,"assets":[{**a,"shape_group":"broad-crown"}]},root),[])
            self.assertRaises(ValueError,fit_library,candidate,{**catalog,"assets":[{**a,"sha256":"0"*64}]},root)

    def test_object_placement_and_building_gate(self):
        g=Grid(0,20,.2,100,100)
        feature={"type":"Feature","id":"sign","geometry":{"type":"Point","coordinates":[5,10]},
                 "properties":{"object_type":"traffic_sign","height_m":2.5,"width_m":.6,"depth_m":.1,"azimuth_deg":90}}
        source={"type":"FeatureCollection","features":[feature]}
        self.assertEqual(object_candidates(source,g,lambda x,y:100)[0]["status"],"needs-clearance")
        rec=object_candidates(source,g,lambda x,y:100,blocked=lambda x,y,r:False)[0]
        self.assertEqual(rec["status"],"fit-candidate")
        xyz=deform_object([[0,.5,1],[.5,0,0]],rec)
        np.testing.assert_allclose(xyz,[[5.05,10,102.5],[5,9.7,100]])
        rejected=object_candidates(source,g,lambda x,y:100,blocked=lambda x,y,r:True)[0]
        self.assertEqual(rejected["status"],"unresolved")
        self.assertEqual(rejected["xy"],[5,10])
        from shapely.geometry import box,mapping
        domain={"type":"FeatureCollection","features":[{"geometry":mapping(box(0,0,20,20)),"properties":{"role":"coverage"}},{"geometry":mapping(box(5.1,9,7,11)),"properties":{"role":"exclusion"}}]}
        check=clearance_checker(domain)
        self.assertTrue(check(5,10,.31))
        self.assertFalse(check(2,10,.31))
        self.assertIsNone(check(.1,10,.31))
        self.assertEqual(object_candidates(source,g,lambda x,y:100,blocked=check)[0]["status"],"unresolved")
        b={"source_id":"kiwi","status":"inferred","shell":{"status":"candidate"}}
        self.assertEqual(building_fidelity(b,landmark=True)["status"],"needs-specific-asset")
        self.assertEqual(building_fidelity(b)["status"],"needs-facade-evidence")
        b["facade_support"]=[{"status":"observed-wall-support","expected_area_m2":100,"supported_area_m2":90}]
        self.assertEqual(building_fidelity(b)["status"],"geometry-candidate")
        self.assertIn("diagnostic-only",building_fidelity(b)["render_policy"])

if __name__=="__main__": unittest.main()
