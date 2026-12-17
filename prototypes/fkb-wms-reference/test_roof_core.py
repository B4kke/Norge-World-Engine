import unittest
import numpy as np
from shapely.geometry import box
from roof_core import core_hypothesis,supported_faces

class CoreTests(unittest.TestCase):
    def test_plane_and_conflicting_core(self):
        x,y=np.meshgrid(np.arange(.1,6,.2),np.arange(.1,6,.2))
        raw=np.c_[x.ravel(),y.ravel(),(10+.2*x+.1*y).ravel()]
        poly=box(0,0,6,6)
        r,_=core_hypothesis(raw,poly)
        self.assertEqual(r["status"],"validated-core-hypothesis")
        self.assertLess(r["holdout"]["rmse_m"],1e-6)
        self.assertFalse(r["geometry_admitted"])
        raw[:,2]+=np.where(np.arange(len(raw))%2,2,-2)
        r,_=core_hypothesis(raw,poly)
        self.assertEqual(r["status"],"unresolved")
    def test_preserve_observed_faces(self):
        v=np.array([[0,0,5],[1,0,5],[1,1,5],[0,1,3]],float)
        t=np.array([[0,1,2],[0,2,3]])
        model={"status":"validated-core-hypothesis","normal":None,"origin_xy":[0,0],"ridge_offset_m":0,
               "coefficients":[0,0,0],"z_origin_m":5}
        selected,r=supported_faces(v,t,box(0,0,1,1),model)
        self.assertEqual(selected.tolist(),[[0,1,2]])
        self.assertEqual(r["footprint_projected_coverage"],.5)
        self.assertEqual(r["rejected_faces"],1)
    def test_partition_step_and_contradictory_core(self):
        from roof_regions import region_hypotheses
        x,y=np.meshgrid(np.arange(.1,10,.2),np.arange(.1,8,.2))
        z=10+np.where(x<5,.4*x,2.8-.3*(x-5))
        raw=np.c_[x.ravel(),y.ravel(),z.ravel()];poly=box(0,0,10,8)
        report,_=region_hypotheses(raw,poly)
        self.assertEqual(report["validated_regions"],2)
        self.assertAlmostEqual(report["core_validated_fraction"],1.)
        self.assertLess(report["holdout"]["rmse_m"],1e-6)
        raw[:,2]+=np.where(np.arange(len(raw))%2,2,-2)
        report,_=region_hypotheses(raw,poly)
        self.assertEqual(report["status"],"unresolved")
        self.assertEqual(report["validated_regions"],0)
if __name__=="__main__":unittest.main()
