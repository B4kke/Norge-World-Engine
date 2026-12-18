import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np
from shapely.geometry import box,Polygon
from photo_surface_patches import extract_patch,face_components,read_ply
from photo_first_surface import write_ply

class PatchTests(unittest.TestCase):
    def test_elevated_and_neighbour(self):
        v=np.array([[0,0,5],[1,0,5],[1,1,5],[0,1,5],[2,0,5],[2,1,5],[0,-1,0],[1,-1,0]],float)
        t=np.array([[0,1,2],[0,2,3],[1,4,5],[1,5,2],[6,7,1],[6,1,0]])
        pv,pt,r,ids=extract_patch(v,t,v[:,2],box(0,0,1,1),[box(1.15,0,2,1)],margin=.8)
        self.assertEqual(ids.tolist(),[0,1])
        self.assertEqual(r["core_coverage"],1.)
        self.assertEqual(r["components"],1)
        self.assertEqual(r["open_boundary_edges"],4)
        self.assertFalse(r["closed_shell"])
        self.assertTrue(np.array_equal(pv[pt],v[t[ids]]))
    def test_uncovered_returns_exclude_selected_area(self):
        from photo_surface_patches import missing_support
        v=np.array([[0,0,5],[1,0,5],[1,1,5]],float)
        raw=np.array([[.8,.2,5],[.2,.8,3],[.2,.6,3],[.1,.6,5]])
        r=missing_support(raw,np.array([5.,1.8,np.nan,3.]),box(0,0,1,1),v,np.array([[0,1,2]]))
        self.assertEqual(r,dict(area_m2=.5,returns=3,unknown=1,at_or_below_1_8m=1,median_height_m=2.4))

    def test_missing_area_by_reason(self):
        v=np.array([[0,0,5],[1,0,5],[1,1,5],[0,1,5]],float)
        t=np.array([[0,1,2],[0,2,3]])
        for z,reason in [(0.,'outside_height_range'),(np.nan,'unknown_terrain')]:
            relative=np.array([5.,z,5.,5.])
            _,_,r,_=extract_patch(v,t,relative,box(0,0,1,1))
            self.assertEqual(r['rejected_core_m2'][reason],.5)
            self.assertEqual(sum(r['rejected_core_m2'].values())+r['core_covered_area_m2'],1.)

    def test_shared_halo_not_double_owned(self):
        v=np.array([[0,0,5],[1,0,5],[1,1,5],[0,1,5],
                    [1.5,0,5],[1.5,1,5],[2,0,5],[2,1,5],[3,0,5],[3,1,5]],float)
        t=np.array([[0,1,2],[0,2,3],[1,4,5],[1,5,2],[4,6,7],[4,7,5],[6,8,9],[6,9,7]])
        a,b=box(0,0,1,1),box(2,0,3,1)
        ai=extract_patch(v,t,v[:,2],a,[b])[3]
        bi=extract_patch(v,t,v[:,2],b,[a])[3]
        self.assertEqual(ai.tolist(),[0,1])
        self.assertEqual(bi.tolist(),[6,7])
        self.assertFalse(set(ai)&set(bi))
    def test_corner_contact_not_connection(self):
        labels,edges,_=face_components(np.array([[0,1,2],[2,3,4]]))
        self.assertEqual(len(set(labels)),2)
        self.assertEqual(len(edges),6)
    def test_ply_roundtrip(self):
        origin=np.array([610000.,6671000.,190.])
        v=origin+np.array([[0,0,5],[1,0,5],[0,1,5]],float);t=np.array([[0,1,2]])
        with TemporaryDirectory() as d:
            p=Path(d)/"test.ply";write_ply(p,v,t,origin)
            a,b=read_ply(p,origin)
            np.testing.assert_array_equal(a,v);np.testing.assert_array_equal(b,t)
if __name__=="__main__":unittest.main()
