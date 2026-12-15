import unittest
import numpy as np
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_terrain import adaptive_terrain, terrain_break_mask

def independently_check(grid,z,mesh):
    """Independent triangle raster sample evaluator and topology checks."""
    vertices=mesh["vertices"].copy()
    vertices[:,0]=(vertices[:,0]-grid.west)/grid.cell-.5
    vertices[:,1]=(grid.north-vertices[:,1])/grid.cell-.5
    h,w=z.shape
    prediction=np.full(z.shape,np.nan)
    edges={}
    for ids in mesh["triangles"]:
        a,b,c=vertices[ids]
        ab=b-a;ac=c-a
        det=ab[0]*ac[1]-ab[1]*ac[0]
        assert det<0, "triangle not CCW in ENU"
        x0=max(0,int(np.ceil(min(a[0],b[0],c[0])-1e-7)))
        x1=min(w-1,int(np.floor(max(a[0],b[0],c[0])+1e-7)))
        y0=max(0,int(np.ceil(min(a[1],b[1],c[1])-1e-7)))
        y1=min(h-1,int(np.floor(max(a[1],b[1],c[1])+1e-7)))
        y,x=np.mgrid[y0:y1+1,x0:x1+1]
        u=((x-a[0])*ac[1]-(y-a[1])*ac[0])/det
        v=(ab[0]*(y-a[1])-ab[1]*(x-a[0]))/det
        inside=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)
        values=a[2]+u*ab[2]+v*ac[2]
        old=prediction[y0:y1+1,x0:x1+1]
        shared=inside&np.isfinite(old)
        np.testing.assert_allclose(old[shared],values[shared],atol=1e-7)
        old[inside]=values[inside]
        for x,y in zip(ids,np.roll(ids,-1)):
            edges.setdefault(tuple(sorted((int(x),int(y)))),[]).append((int(x),int(y)))
    valid=np.isfinite(z)
    quads=valid[:-1,:-1]&valid[1:,:-1]&valid[:-1,1:]&valid[1:,1:]
    coverage=np.zeros(z.shape,bool)
    for dr,dc in ((0,0),(1,0),(0,1),(1,1)):
        coverage[dr:dr+h-1,dc:dc+w-1]|=quads
    np.testing.assert_array_equal(np.isfinite(prediction),coverage)
    for (a,b),incidence in edges.items():
        assert len(incidence)<=2
        if len(incidence)==2: assert incidence[0]==incidence[1][::-1]
        elif quads.all():
            p,q=vertices[[a,b],:2]
            assert any(abs(p[axis]-value)<1e-6 and abs(q[axis]-value)<1e-6
                       for axis,value in ((0,0),(0,w-1),(1,0),(1,h-1))), "interior crack"
    return float(np.max(np.abs(prediction[coverage]-z[coverage]))) if coverage.any() else 0.

class TerrainTests(unittest.TestCase):
    def test_plane_and_locked_edges(self):
        g=Grid(611000,6678000,.2,65,65)
        x,y=g.xy();z=100+.12*(x-g.west)+.07*(y-g.north)
        mesh=adaptive_terrain(g,z,tolerance_m=.01)
        self.assertLessEqual(independently_check(g,z,mesh),1e-7)
        self.assertEqual(mesh["report"]["reference_triangles"],8192)
        self.assertEqual(mesh["report"]["triangles"],256)
        self.assertEqual(len(mesh["vertices"]),257)
        self.assertEqual(adaptive_terrain(g,z,lock_boundary=False)["report"]["triangles"],2)

    def test_ridge_ditch_and_protection(self):
        g=Grid(0,10,.2,51,51)
        r,c=np.indices(g.shape)
        z=100+.012*r+.01*c-.8*np.exp(-((c-27)/1.5)**2)+.15*(c>=12)
        mask=terrain_break_mask(z,min_step_m=.08)
        self.assertTrue(mask[:,11:14].any())
        self.assertTrue(mask[:,25:30].any())
        mesh=adaptive_terrain(g,z,tolerance_m=.025,protected=mask)
        error=independently_check(g,z,mesh)
        self.assertLessEqual(error,.025+1e-8)
        self.assertLessEqual(mesh["report"]["vertical_error_bound_m"],.025)
        self.assertLess(mesh["report"]["triangles"],mesh["report"]["reference_triangles"])
        print("protected ditch/step terrain",mesh["report"],"sample error",error)
        for rr,cc in np.argwhere(mask):
            x=g.west+(cc+.5)*g.cell;y=g.north-(rr+.5)*g.cell
            match=np.isclose(mesh["vertices"][:,0],x,rtol=0,atol=1e-8)&np.isclose(mesh["vertices"][:,1],y,rtol=0,atol=1e-8)
            self.assertTrue(match.any())
            self.assertAlmostEqual(mesh["vertices"][match][0,2],z[rr,cc])

    def test_holes_and_irregular_dimensions(self):
        g=Grid(0,10,.2,38,23)
        r,c=np.indices(g.shape);z=100+.04*np.sin(c/4)+.15*np.cos(r/3)
        z[8:12,16:20]=np.nan
        mesh=adaptive_terrain(g,z,tolerance_m=.02)
        self.assertLessEqual(independently_check(g,z,mesh),.02+1e-8)
        self.assertEqual(mesh["report"]["omitted_invalid_quads"],25)
        self.assertRaises(ValueError,adaptive_terrain,g,z,max_triangles=2)
        again=adaptive_terrain(g,z,tolerance_m=.02)
        np.testing.assert_array_equal(mesh["vertices"],again["vertices"])
        np.testing.assert_array_equal(mesh["triangles"],again["triangles"])

    def test_continuous_error_and_cli(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import json
        from nwe_compiler.reconstruction_cli import digest
        from nwe_compiler.reconstruction_terrain import main
        g=Grid(0,10,.2,31,35)
        r,c=np.indices(g.shape);z=100+.12*np.sin(c/5)*np.cos(r/8)
        mesh=adaptive_terrain(g,z,tolerance_m=.025)
        # Sample continuous positions inside every output triangle and
        # compare against the original NW-SE piecewise linear reference.
        points=mesh["vertices"][mesh["triangles"]]
        rng=np.random.default_rng(921)
        weights=rng.dirichlet([1,1,1],size=(len(points),16))
        sample=np.einsum("nki,nij->nkj",weights,points).reshape(-1,3)
        rr=(g.north-sample[:,1])/g.cell-.5;cc=(sample[:,0]-g.west)/g.cell-.5
        i=np.clip(np.floor(rr).astype(int),0,g.height-2)
        j=np.clip(np.floor(cc).astype(int),0,g.width-2)
        v=rr-i;u=cc-j
        a=z[i,j];b=z[i+1,j];d=z[i+1,j+1];e=z[i,j+1]
        expected=np.where(v>=u,a+(b-a)*v+(d-b)*u,a+(e-a)*u+(d-e)*v)
        error=float(np.max(np.abs(sample[:,2]-expected)))
        self.assertLessEqual(error,mesh["report"]["vertical_error_bound_m"]+1e-8)
        print("continuous terrain error",error,"triangles",mesh["report"]["triangles"],"reference",mesh["report"]["reference_triangles"])
        with TemporaryDirectory() as t:
            root=Path(t);np.save(root/"ground.npy",z)
            candidate={"status":"EXPERIMENT_ONLY","horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                       "grid":g.__dict__,"grid_artifacts":{"ground_candidate":{"file":"ground.npy","sha256":digest(root/"ground.npy")}}}
            p=root/"candidate.json";p.write_text(json.dumps(candidate))
            with patch("sys.argv",["terrain",str(p),str(root),str(root/"out")]): main()
            report=json.loads((root/"out"/"report.json").read_text())
            self.assertEqual(report["mesh_sha256"],digest(root/"out"/"terrain.npz"))
            with np.load(root/"out"/"terrain.npz",allow_pickle=False) as data:
                self.assertEqual(len(data["triangles"]),report["triangles"])
            with patch("sys.argv",["terrain",str(p),str(root),str(root/"out")]):
                with self.assertRaisesRegex(ValueError,"overwrite"): main()
            candidate["grid_artifacts"]["ground_candidate"]["sha256"]="0"*64
            p.write_text(json.dumps(candidate))
            with patch("sys.argv",["terrain",str(p),str(root),str(root/"bad")]):
                with self.assertRaisesRegex(ValueError,"hash mismatch"): main()

    def test_shared_tile_edge(self):
        g1=Grid(0,10,.2,33,33);g2=Grid(32*.2,10,.2,33,33)
        a,b=g1.xy();z1=100+.1*a+.03*b
        a,b=g2.xy();z2=100+.1*a+.03*b+.4*np.sin((a-6.5)*4)*(a>6.5)
        m1=adaptive_terrain(g1,z1,tolerance_m=.02)
        m2=adaptive_terrain(g2,z2,tolerance_m=.02)
        edge=lambda m: m["vertices"][np.isclose(m["vertices"][:,0],6.5)]
        x=edge(m1);y=edge(m2)
        np.testing.assert_allclose(x[np.argsort(x[:,1])],y[np.argsort(y[:,1])],atol=1e-9)
        self.assertEqual(len(x),33)

if __name__=="__main__": unittest.main()
