import unittest
from ramstad_review import square_bbox, map_params, own_svg, edge_locations

class ReviewTests(unittest.TestCase):
    def test_bounds_and_wms_axis(self):
        bbox=square_bbox([(10,20),(30,40)],margin=5.)
        self.assertEqual(bbox,[5.,15.,35.,45.])
        p=map_params("fkb_bygning",bbox,512)
        self.assertEqual(p["CRS"],"EPSG:25832")
        self.assertEqual(p["BBOX"],"5.000000,15.000000,35.000000,45.000000")
        with self.assertRaises(ValueError):map_params("unknown",bbox,512)
        with self.assertRaises(ValueError):square_bbox([(0,0),(600,600)])
    def test_own_evidence_svg(self):
        f={"id":"a","geometry":{"type":"Polygon","coordinates":[[[0,0],[10,0],[10,10],[0,0]]]}}
        r={"exported":False,"native_local_evidence":{"unsupported_boundary_samples":[{"xy":[5,0]}]}}
        self.assertEqual(edge_locations(r),[[5,0]])
        out=own_svg([0,0,10,10],{"a":f},{"a":r})
        self.assertIn('cx="256.00" cy="512.00"',out)
        self.assertNotIn("http://wms",out)
if __name__=="__main__":unittest.main()
