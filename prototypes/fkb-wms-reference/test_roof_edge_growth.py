import unittest
import numpy as np
from scipy.spatial import Delaunay
from shapely.geometry import box
from roof_edge_growth import grow,face_mask

class GrowthTests(unittest.TestCase):
    def sample(self,step=False):
        x,y=np.meshgrid(np.arange(.1,8,.2),np.arange(.1,6,.2))
        z=10+.2*x+.1*y
        if step:z=z+np.where(x>=4,2.,0.)
        v=np.c_[x.ravel(),y.ravel(),z.ravel()];t=Delaunay(v[:,:2]).simplices
        old=(v[t,0]<2.8).all(axis=1)&(v[t,0]>.8).all(axis=1)&(v[t,1]>.8).all(axis=1)&(v[t,1]<5.2).all(axis=1)
        return v,t,old
    def test_continuation(self):
        v,t,old=self.sample();new,r=grow(v,v,t,box(0,0,8,6),old)
        self.assertTrue(new[old].all());self.assertGreater(r['added_faces'],0);self.assertGreater(r['edge_added_faces'],0)
        self.assertFalse(r['geometry_admitted'])
    def test_conflict(self):
        v,t,old=self.sample();bad=v.copy();bad[:,2]+=np.where(np.arange(len(v))%2,2,-2)
        new,r=grow(bad,v,t,box(0,0,8,6),old);np.testing.assert_array_equal(old,new)
    def test_no_jump_across_step(self):
        v,t,old=self.sample(True);new,r=grow(v,v,t,box(0,0,8,6),old)
        self.assertGreater(r['added_faces'],0);self.assertFalse((new & (v[t,0]>=4).any(axis=1)).any())
    def test_no_anchor(self):
        v,t,old=self.sample();new,r=grow(v,v,t,box(0,0,8,6),np.zeros_like(old));self.assertFalse(new.any())

    def test_disconnected_components_cannot_borrow_anchors_or_slope(self):
        from roof_edge_growth import adjacency, anchored_components

        # Three four-triangle fans in the same window. Only the first qualifies.
        base = np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],[.5,.5,0]], float)
        v = np.vstack([base + [2*i,0,0] for i in range(3)])
        v[10:, 2] = v[10:, 0] - 4
        fan = np.array([[0,1,4],[1,2,4],[2,3,4],[3,0,4]])
        t = np.vstack([fan + 5*i for i in range(3)])
        old = np.isin(np.arange(12), [0,1,2,4,8,9,10])
        accepted, outcomes = anchored_components(adjacency(t), np.arange(12), old, v[t], [0,0])
        np.testing.assert_array_equal(accepted, [0,1,2,3])
        self.assertEqual([x["status"] for x in outcomes],
                         ["supported","insufficient-anchors","slope-conflict"])

    def test_every_window_has_outcome(self):
        v,t,old=self.sample()
        _,r=grow(v,v,t,box(0,0,8,6),old)
        centers=np.unique(np.floor((v[:,:2]-[4,3])/.8),axis=0)
        self.assertEqual(len(r['windows']),len(centers))
        self.assertTrue(any(w['status']=='insufficient-anchors' for w in r['windows']))
        self.assertEqual(sum(w['added_faces'] for w in r['windows']),r['added_faces'])
        self.assertNotIn('holdout',str(r))

if __name__=='__main__':unittest.main()
