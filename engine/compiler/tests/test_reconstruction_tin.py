import unittest
import numpy as np
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_tin import GroundTIN, spatial_holdout, sample_grid

def points():
    x,y=np.meshgrid(np.arange(0,12.1,.4),np.arange(0,12.1,.4))
    x=x.ravel()+611000.;y=y.ravel()+6678000.
    return np.column_stack((x,y,100+.13*(x-611000)-.07*(y-6678000)))

class NativeTINTests(unittest.TestCase):
    def test_exact_vertices_plane_and_winding(self):
        p=points();cls=np.full(len(p),2)
        tin=GroundTIN(p,cls)
        self.assertEqual(tin.report["unused_vertices"],0)
        np.testing.assert_array_equal(tin.vertices,p[np.lexsort((p[:,2],p[:,1],p[:,0]))])
        q=tin.vertices[tin.triangles]
        a=q[:,1,:2]-q[:,0,:2];b=q[:,2,:2]-q[:,0,:2]
        self.assertTrue((a[:,0]*b[:,1]-a[:,1]*b[:,0]>0).all())
        rng=np.random.default_rng(2)
        xy=rng.uniform([611001,6678001],[611011,6678011],size=(1000,2))
        z,edge,radius=tin.sample(xy)
        np.testing.assert_allclose(z,100+.13*(xy[:,0]-611000)-.07*(xy[:,1]-6678000),atol=1e-8)
        self.assertTrue(np.isfinite(edge).all())
        self.assertTrue(np.isfinite(radius).all())
        self.assertTrue(np.isnan(tin.sample([[611099,6678099]])[0][0]))
        other=GroundTIN(p[::-1],cls[::-1])
        np.testing.assert_array_equal(tin.vertices,other.vertices)
        np.testing.assert_array_equal(tin.triangles,other.triangles)

    def test_shared_boundary_keeps_only_supported_side(self):
        xyz = np.array([[0,0,10], [1,0,11], [0,1,12], [1,1,13]], float)
        base = GroundTIN(xyz, np.full(4, 2))
        tri = base.delaunay
        chosen = tri.find_simplex([[.5,.5]])[0]
        unique = next(iter(set(tri.simplices[chosen]) - set(tri.simplices[1-chosen])))
        conflict = base.vertices[unique] + [0, 0, 2]
        tin = GroundTIN(np.vstack((xyz, conflict)), np.full(5, 2))
        self.assertEqual(len(tin.triangles), 1)
        bad = np.array([.5,.5]) + 1e-5 * (conflict[:2] - .5)
        z, edge, radius = tin.sample([[.5,.5], bad, conflict[:2]])
        np.testing.assert_allclose(z, [11.5, np.nan, np.nan])
        self.assertAlmostEqual(edge[0], np.sqrt(2))
        self.assertAlmostEqual(radius[0], np.sqrt(.5))

    def test_vertex_can_cross_multiple_rejected_incident_faces(self):
        xyz = np.array([[0,0,10], [1,0,11], [0,1,12], [-1,0,9], [0,-1,8]], float)
        tin = GroundTIN(xyz, np.full(5, 2))
        tri = tin.delaunay
        start = tri.find_simplex([[1,1]])[0]
        other = next(iter(set(range(4)) - {start} - set(tri.neighbors[start])))
        tin.accepted[:] = False
        tin.accepted[other] = True
        self.assertEqual(tin.sample([[0,0]])[0][0], 10)

    def test_gap_conflicts_and_classification(self):
        p=points()
        keep=(p[:,0]<611004)|(p[:,0]>611008)
        p=p[keep]
        duplicate=p[80].copy();duplicate[2]+=2
        vegetation=np.array([[611006,6678006,150.]])
        xyz=np.vstack((p,duplicate,vegetation));cls=np.r_[np.full(len(p)+1,2),5]
        tin=GroundTIN(xyz,cls,max_edge_m=2)
        self.assertEqual(tin.report["conflicting_xy"],1)
        self.assertEqual(tin.report["duplicate_returns"],1)
        self.assertEqual(tin.report["ground_returns"],len(p)+1)
        self.assertGreater(tin.report["rejected_edge"],0)
        self.assertGreater(tin.report["rejected_conflict"],0)
        self.assertFalse(tin.conflict[tin.triangles].any())
        self.assertTrue(np.isnan(tin.sample([[611006,6678006]])[0][0]))
        self.assertRaises(ValueError,GroundTIN,p[:10],np.full(10,5))
        self.assertRaises(ValueError,GroundTIN,p,np.full(len(p),2),max_points=10)

    def test_holdout_reference_and_subcell_detail(self):
        p=points();cls=np.full(len(p),2)
        report=spatial_holdout(p,cls,block_m=.8,max_edge_m=3)
        self.assertEqual(report["status"],"evaluated")
        # Conservative defaults intentionally leave many withheld blocks unsupported.
        self.assertGreater(report["coverage"],.3)
        self.assertLess(report["coverage"],.9)
        relaxed=spatial_holdout(p,cls,block_m=.8,max_edge_m=3,spacing_factor=5)
        self.assertGreater(relaxed["coverage"],report["coverage"])
        self.assertGreater(relaxed["coverage"],.5)
        self.assertLess(relaxed["rmse_m"],1e-8)
        print("explicit relaxed holdout comparison",relaxed)
        self.assertLess(report["rmse_m"],1e-8)
        grid=Grid(611000,6678012,.2,60,60)
        tin=GroundTIN(p,cls)
        x,y=grid.xy()
        ref=100+.13*(x-611000)-.07*(y-6678000)+.5
        grids,coverage=sample_grid(tin,grid,reference=ref)
        self.assertEqual(coverage["supported_cells"],3600)
        self.assertEqual(coverage["reference_conflict_cells"],3600)
        self.assertAlmostEqual(coverage["reference_bias_m"],-.5,places=8)
        # Two raw samples inside one 20cm cell remain distinct.
        p2=np.vstack((p,[611001.01,6678001.01,100.02],[611001.08,6678001.08,100.09]))
        t2=GroundTIN(p2,np.full(len(p2),2))
        self.assertEqual(t2.report["unique_xy"],len(p2))
        for q in p2[-2:]:
            self.assertTrue(np.any(np.all(t2.vertices==q,axis=1)))
        print("native TIN spatial holdout",report)

    def test_cli_real_laz(self):
        import laspy,json,rasterio
        from rasterio.transform import from_origin
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from pyproj import CRS
        from nwe_compiler.reconstruction_cli import digest
        from nwe_compiler.reconstruction_tin import main
        p=points()
        with TemporaryDirectory() as t:
            root=Path(t);path=root/"ground.laz"
            hdr=laspy.LasHeader(point_format=6,version="1.4")
            hdr.offsets=np.array([611000.,6678000.,100.]);hdr.scales=np.array([.001,.001,.001])
            hdr.add_crs(CRS.from_epsg(25832))
            las=laspy.LasData(hdr);las.x=p[:,0];las.y=p[:,1];las.z=p[:,2]
            las.classification=np.full(len(p),2,np.uint8);las.write(path)
            source={"path":"ground.laz","sha256":digest(path),"dataset":"fixture","snapshot":"synthetic",
                    "license":"test","attribution":"fixture","horizontal_crs":"EPSG:25832","vertical_datum":"NN2000"}
            manifest={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                      "grid":Grid(610999,6678013,.2,70,70).__dict__,"sources":{"lidar":source}}
            grid=Grid(**manifest["grid"])
            x,y=grid.xy()
            with rasterio.open(root/"dtm.tif","w",driver="GTiff",width=grid.width,height=grid.height,
                               count=1,dtype="float64",crs="EPSG:25832",transform=from_origin(grid.west,grid.north,grid.cell,grid.cell)) as ds:
                ds.write(100+.13*(x-611000)-.07*(y-6678000)+.5,1)
            manifest["sources"]["dtm"]={**source,"path":"dtm.tif","dataset":"synthetic biased DTM",
                                        "sha256":digest(root/"dtm.tif"),"alignment":"nearest"}
            m=root/"manifest.json";m.write_text(json.dumps(manifest))
            with patch("sys.argv",["tin",str(m),str(root/"out"),"--holdout-block-m",".8"]): main()
            report=json.loads((root/"out"/"report.json").read_text())
            self.assertEqual(report["mesh_sha256"],digest(root/"out"/"tin.npz"))
            self.assertEqual(report["geometry"]["ground_returns"],len(p))
            self.assertEqual(report["coverage"]["supported_cells"],3600)
            self.assertEqual(report["coverage"]["reference_conflict_cells"],3600)
            self.assertAlmostEqual(report["coverage"]["reference_bias_m"],-.5,places=7)
            with patch("sys.argv",["tin",str(m),str(root/"out")]):
                with self.assertRaisesRegex(ValueError,"overwrite"): main()
            with np.load(root/"out"/"tin.npz",allow_pickle=False) as data:
                self.assertEqual(len(data["triangles"]),report["geometry"]["accepted_triangles"])
            source["sha256"]="0"*64;m.write_text(json.dumps(manifest))
            with patch("sys.argv",["tin",str(m),str(root/"bad")]):
                with self.assertRaisesRegex(ValueError,"digest mismatch"): main()

if __name__=="__main__": unittest.main()
