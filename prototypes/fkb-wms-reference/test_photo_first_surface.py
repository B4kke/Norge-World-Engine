import unittest
import numpy as np
from photo_first_surface import native_mesh

class PhotoFirstTests(unittest.TestCase):
    def test_plane_and_hole(self):
        x,y=np.meshgrid(np.arange(.1,5,.2),np.arange(.1,5,.2))
        mask=~((x>2)&(x<3)&(y>2)&(y<3))
        raw=np.column_stack((x[mask],y[mask],100+.2*x[mask]))
        v,t,r=native_mesh(raw)
        self.assertGreater(len(t),100)
        self.assertLess(r["holdout_p90_m"],1e-6)
        centers=v[t,:2].mean(axis=1)
        self.assertFalse(((centers[:,0]>2.2)&(centers[:,0]<2.8)&(centers[:,1]>2.2)&(centers[:,1]<2.8)).any())
        self.assertFalse(r["closed_shell"])
    def test_no_mixed_height_bridge(self):
        x,y=np.meshgrid(np.arange(.1,3,.2),np.arange(.1,3,.2))
        raw=np.column_stack((x.ravel(),y.ravel(),np.full(x.size,100.)))
        extra=raw[(raw[:,0]>.8)&(raw[:,0]<1.2)].copy();extra[:,2]+=4
        v,t,r=native_mesh(np.vstack((raw,extra)))
        self.assertGreater(r["mixed_bins"],0)
        self.assertFalse(((v[t,0].min(axis=1)<.8)&(v[t,0].max(axis=1)>1.2)).any())
        # every vertex is an actual measurement, no synthetic fill
        from scipy.spatial import cKDTree
        self.assertLess(cKDTree(np.vstack((raw,extra))).query(v)[0].max(),1e-9)
if __name__=="__main__":unittest.main()
