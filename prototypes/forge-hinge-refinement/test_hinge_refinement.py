import unittest
import numpy as np
from hinge_refinement import design, refine


def fit(a,z):
    return np.linalg.lstsq(a,z,rcond=None)[0]


class HingeRefinementTests(unittest.TestCase):
    def test_off_axis_ridge_with_untouched_spatial_test(self):
        q = np.arange(-5,5.01,.25)
        x,y=np.meshgrid(q,q); xy=np.column_stack((x.ravel(),y.ravel()))
        k=np.rint(xy/.25).astype(int); fold=(k[:,0]+2*k[:,1])%7
        train=fold>1; val=fold==1; test=fold==0
        for deg,offset in ((7.,.38),(22.,-.34),(37.,.42)):
            n=np.array([np.cos(np.deg2rad(deg)),np.sin(np.deg2rad(deg))])
            z=8.-.65*np.abs(xy@n-offset)+.01*np.sin(xy[:,0]*3)
            coarse=15*round(deg/15); old=[(np.array([np.cos(np.deg2rad(coarse)),np.sin(np.deg2rad(coarse))]),0.)]
            a=fit(design(xy[train],old),z[train])
            hs,c,d=refine(xy[train],z[train],xy[val],z[val],old,cell=.5,fit=fit)
            before=float(np.sqrt(np.mean((design(xy[test],old)@a-z[test])**2)))
            after=float(np.sqrt(np.mean((design(xy[test],hs)@c-z[test])**2)))
            print(f"ridge {deg:2.0f}°: independent RMSE {before:.4f} -> {after:.4f} m; evaluations={d['evaluations']}")
            self.assertLess(after,before*.5)
            self.assertLess(after,.05)
            self.assertLessEqual(d['evaluations'],25)
            self.assertEqual(len(hs),len(old))
            self.assertEqual(old[0][1],0.)
            again=refine(xy[train],z[train],xy[val],z[val],old,cell=.5,fit=fit)
            np.testing.assert_array_equal(c,again[1]); self.assertEqual(d,again[2])

    def test_no_hinge_does_not_invent_geometry(self):
        q=np.arange(8.); x,y=np.meshgrid(q,q); xy=np.column_stack((x.ravel(),y.ravel()))
        z=2+xy[:,0]*.2
        hs,c,d=refine(xy[:48],z[:48],xy[48:],z[48:],[],cell=.5,fit=fit)
        self.assertEqual(hs,[]); self.assertEqual(d['evaluations'],1)
        self.assertLess(d['refined_val_rmse_m'],1e-10)
        with self.assertRaises(ValueError):
            refine(xy[:48],z[:48],xy[48:],z[48:],[],cell=0,fit=fit)

if __name__=='__main__': unittest.main()
