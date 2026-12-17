import unittest
import numpy as np
from shapely.geometry import box
from shapely import contains_xy
from footprint_sensitivity import bins,compare

class SensitivityTests(unittest.TestCase):
    def test_mixed_bin_not_a_vote(self):
        b,m=bins(np.array([[.1,.1,1.],[.2,.2,4.],[.6,.6,4.]]),np.array([0,1,1]),.5)
        self.assertEqual(m,1);self.assertEqual(len(b),1)
    def test_shift_validated_and_contradiction(self):
        x,y=np.meshgrid(np.arange(-2.875,12,.25),np.arange(-2.875,12,.25))
        p=np.column_stack((x.ravel(),y.ravel()))
        original=box(0,0,10,10);truth=box(1,0,11,10)
        d=np.column_stack((p,contains_xy(truth,p[:,0],p[:,1])))
        good=compare(original,d,{"lidar":d},[])
        self.assertEqual(good["status"],"cross-source-shape-hypothesis-only",good)
        self.assertEqual(good["offset_m"],[1.,0.])
        bad=np.column_stack((p,contains_xy(original,p[:,0],p[:,1])))
        self.assertEqual(compare(original,d,{"lidar":bad},[])["status"],"photo-hypothesis-not-corroborated-by-lidar")
        self.assertEqual(compare(original,d[:2],{},[])["status"],"insufficient-photo-class-support")
if __name__=="__main__":unittest.main()
