import unittest
import numpy as np
from shapely.geometry import box
from scipy.spatial import Delaunay
from roof_local_support import local_support,previous_face_mask
class Tests(unittest.TestCase):
    def test_plane_and_conflict(self):
        x,y=np.meshgrid(np.arange(.1,8,.2),np.arange(.1,8,.2));v=np.c_[x.ravel(),y.ravel(),(10+.1*x+.2*y).ravel()];t=Delaunay(v[:,:2]).simplices
        mask,r=local_support(v,v,t,box(0,0,8,8));self.assertGreater(r['validated_blocks'],0);self.assertGreater(mask.sum(),100)
        bad=v.copy();bad[:,2]+=2*np.where(np.arange(len(v))%2,1,-1)
        mask,r=local_support(bad,v,t,box(0,0,8,8));self.assertEqual(mask.sum(),0)
    def test_lineage(self):
        v=np.array([[0,0,5],[1,0,5],[1,1,5],[0,1,5]],float);t=np.array([[0,1,2],[0,2,3]])
        np.testing.assert_array_equal(previous_face_mask(v,t,v[[0,2,3]],np.array([[2,1,0]])),[False,True])
        with self.assertRaises(ValueError):previous_face_mask(v,t,v[[0,2,3]]+.1,np.array([[2,1,0]]))

    def test_rejected_acceptance_fold_is_visible(self):
        x,y=np.meshgrid(np.arange(.1,8,.2),np.arange(.1,8,.2))
        v=np.c_[x.ravel(),y.ravel(),np.full(x.size,10.)]
        raw=v.copy()
        xy=v[:,:2]-4
        keys=np.floor(xy/.2+1e-8).astype(int)
        target=((keys[:,0]+2*keys[:,1])%7==0)&((xy>=0)&(xy<1.6)).all(axis=1)
        raw[target,2]+=3
        _,r=local_support(raw,v,Delaunay(v[:,:2]).simplices,box(0,0,8,8))
        blocks={tuple(b['block']):b for b in r['blocks']}
        self.assertEqual(blocks[0,0]['status'],'core-rejected')
        self.assertAlmostEqual(blocks[0,0]['acceptance']['rmse_m'],3.)
        self.assertEqual(blocks[-1,-1]['status'],'accepted')
        self.assertGreater(len(blocks),r['validated_blocks'])
        self.assertNotIn('holdout',str(r))

if __name__=='__main__':unittest.main()
