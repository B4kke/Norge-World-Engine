import unittest
import numpy as np
from shapely.geometry import box
from photo_patch_closure import close_patch

class ClosureTests(unittest.TestCase):
    def test_sloped_roof_and_ground(self):
        v=np.array([[0,0,5],[1,0,6],[1,1,6],[0,1,5]],float)
        t=np.array([[0,1,2],[0,2,3]])
        g=np.array([0,.2,.2,0])
        a,b,r=close_patch(v,t,g,box(0,0,1,1))
        self.assertEqual(r["status"],"closed-diagnostic-volume",r)
        self.assertAlmostEqual(r["volume_m3"],5.4)
        self.assertTrue(r["building_review_eligible"])
        np.testing.assert_array_equal(a[:len(v)],v)
        self.assertEqual(len(b),12)
    def test_insufficient_area(self):
        v=np.array([[0,0,5],[1,0,5],[0,1,5]],float)
        _,_,r=close_patch(v,np.array([[0,1,2]]),np.zeros(3),box(0,0,2,2))
        self.assertEqual(r["reason"],"insufficient-dominant-observed-area")
    def test_hole_explicit(self):
        v=np.array([[0,0,5],[3,0,5],[3,3,5],[0,3,5],[1,1,5],[2,1,5],[2,2,5],[1,2,5]],float)
        t=np.array([[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
        a,b,r=close_patch(v,t,np.zeros(8),box(0,0,3,3))
        self.assertEqual(r["status"],"closed-diagnostic-volume",r)
        self.assertEqual(r["interior_voids"],1)
        self.assertFalse(r["building_review_eligible"])
        self.assertAlmostEqual(r["volume_m3"],40.)
    def test_bad_ground(self):
        v=np.array([[0,0,5],[1,0,5],[1,1,5],[0,1,5]],float)
        t=np.array([[0,1,2],[0,2,3]])
        _,_,r=close_patch(v,t,np.array([0,0,6,0]),box(0,0,1,1))
        self.assertEqual(r["reason"],"invalid-foundation-support")
if __name__=="__main__":unittest.main()
