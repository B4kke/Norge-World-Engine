import unittest
import numpy as np
from shapely.geometry import box
from shapely import contains_xy
from footprint_sensitivity import bins,compare,audit_frozen_hypothesis,dom_boundary_bins
from nwe_compiler.reconstruction_grid import Grid

class SensitivityTests(unittest.TestCase):
    def test_mixed_bin_not_a_vote(self):
        b,m=bins(np.array([[.1,.1,1.],[.2,.2,4.],[.6,.6,4.]]),np.array([0,1,1]),.5)
        self.assertEqual(m,1);self.assertEqual(len(b),1)
    def test_dom_proxy_frozen_hypothesis(self):
        g=Grid(-3,13,.2,80,80);x,y=g.xy()
        original=box(0,0,10,10);truth=box(1,0,11,10)
        dtm=np.full(g.shape,100.);dom=dtm+np.where(contains_xy(truth,x,y),5.,0.)
        data,meta=dom_boundary_bins(original,g,dom,dtm,neighbours=[],cell=1.)
        self.assertEqual(meta["cell_m"],1.)
        score=audit_frozen_hypothesis(original,{"offset_m":[1.,0.],"buffer_m":0.},{"dom":data})
        self.assertGreater(score["dom"]["gain"],0.)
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
