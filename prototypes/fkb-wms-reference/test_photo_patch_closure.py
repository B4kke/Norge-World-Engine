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

    def test_touching_holes_keep_only_original_faces_and_recheck_coverage(self):
        x,y=np.meshgrid(np.arange(7),np.arange(7))
        v=np.c_[x.ravel(),y.ravel(),np.full(x.size,5.)]
        t=[]
        for j in range(6):
            for i in range(6):
                if (i,j) in ((2,2),(3,3)):continue
                a=7*j+i
                t.extend([[a,a+1,a+8],[a,a+8,a+7]])
        t=np.array(t)
        args=(v,t,np.zeros(len(v)),box(0,0,6,6))
        verts,faces,r=close_patch(*args)
        self.assertEqual(r["status"],"closed-diagnostic-volume",r)
        self.assertFalse(r["building_review_eligible"])
        self.assertTrue(r["excluded_source_faces"])
        kept=np.delete(t,r["excluded_source_faces"],axis=0)
        np.testing.assert_array_equal(verts[faces[:len(kept)]],v[kept])
        self.assertAlmostEqual(r["volume_m3"],2.5*len(kept))
        _,_,rejected=close_patch(*args,min_coverage=.94)
        self.assertEqual(rejected["reason"],"insufficient-dominant-observed-area")

    def test_half_cell_extent_change_preserves_foundation(self):
        from photo_surface_patches import photo_grid,terrain_at
        grid=photo_grid([0,0,3,3])
        ground=np.indices(grid.shape)[1]*.1
        t=np.array([[0,1,2],[0,2,3]])
        results=[]
        for extent in (0.,.1):
            v=np.array([[.3,.3,5],[1.3,.3,5],[1.3,1.3,5],[.3,1.3,5],[extent,2-extent,5]])
            g=terrain_at(v,grid,ground)
            _,_,r=close_patch(v,t,g,box(.3,.3,1.3,1.3))
            results.append((g[:4].tolist(),r["status"],r["volume_m3"]))
        self.assertEqual(results[0],results[1])

if __name__=="__main__":unittest.main()
