import tempfile
import unittest
from pathlib import Path
import json
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Polygon, mapping
from nwe_compiler.reconstruction_grid import Grid, grid_points, lidar_layers, fuse_candidates, relative_height, infer_local_ground
from nwe_compiler.reconstruction_roof import fit_roof, roof_facets, closed_building_shell
from nwe_compiler.reconstruction_vegetation import canopy_candidates, individual_crowns
from nwe_compiler.reconstruction_resolution import resolution_plan, split_grid, aggregate_support, crown_support_grid, expand_crown_labels
from nwe_compiler.reconstruction_tree3d import tree_profiles
from nwe_compiler.reconstruction_scene import crown_envelope, glb_bytes
from nwe_compiler.reconstruction_appearance import sample_roof_colour, aligned_rgb
from nwe_compiler.reconstruction_facade import FacadeIndex
from nwe_compiler.reconstruction_cover import source_cover, surface_evidence
from nwe_compiler.reconstruction_photogeometry import rasterize_mesh, read_mesh
from nwe_compiler.reconstruction_ingest import read_las_tile, align_raster
from nwe_compiler.reconstruction_cli import compile_candidate, digest
from nwe_compiler.canonical import canonical_bytes

class ReconstructionTests(unittest.TestCase):
    def test_grid(self):
        g=Grid(0,2,1,2,2)
        xyz=np.array([[.2,1.8,10],[.3,1.7,12],[1.2,.7,8],[2.1,.2,100]])
        out,count=grid_points(g,xyz,min_count=2)
        self.assertEqual(out[0,0],11)
        self.assertEqual(count.sum(),3)
        self.assertTrue(np.isnan(out[1,1]))
        a=np.array([[1,2],[np.nan,4]])
        b=np.array([[1.1,7],[3,np.nan]])
        f=fuse_candidates(g,{"a":a,"b":b},tolerance_m=.2,priority=["a","b"])
        self.assertEqual(f["source"].tolist(),[[1,-1],[2,1]])
        self.assertTrue(np.isnan(f["height"][0,1]))
        d,c=relative_height(a,b)
        self.assertTrue(c[0,0]==False)
        self.assertTrue(np.isnan(d[1,0]))
        d,c=relative_height(np.array([10.]),np.array([8.]))
        self.assertTrue(c[0] and np.isnan(d[0]))
        layers=lidar_layers(g,xyz,np.array([2,2,6,7]),min_count=1)
        self.assertEqual(layers["ground"][0,0],11)
        self.assertEqual(layers["roof"][1,1],8)
        self.assertRaises(ValueError,fuse_candidates,g,{"a":a},tolerance_m=.2,priority=["x"])

    def test_roof_and_shell(self):
        p=Polygon([(0,0),(16,0),(16,10),(0,10)])
        x,y=np.meshgrid(np.arange(.25,16,.5),np.arange(.25,10,.5))
        z=110-.55*np.abs(y-5)
        xyz=np.column_stack((x.ravel(),y.ravel(),z.ravel()))
        model=fit_roof(xyz,p)
        self.assertEqual(model["status"],"inferred")
        self.assertEqual(model["kind"],"gable")
        self.assertLess(model["holdout_rmse_m"],.1)
        self.assertEqual(fit_roof(xyz[:15],p)["status"],"insufficient-points")
        triangles=roof_facets(model,p)
        shell=closed_building_shell(triangles,lambda x,y:100)
        self.assertEqual(shell["status"],"candidate")
        self.assertEqual(closed_building_shell(triangles,lambda x,y:None)["status"],"unresolved-ground-at-shell")
        self.assertEqual(fit_roof(np.column_stack((x.ravel(),y.ravel(),np.full(x.size,110))),p)["kind"],"flat")
        noise=xyz.copy(); noise[:,2]+=np.random.default_rng(42).normal(0,2,len(noise))
        self.assertEqual(fit_roof(noise,p)["status"],"complex-or-unsupported")
        np.testing.assert_allclose(sum(Polygon([(a,b) for a,b,_ in t]).area for t in triangles),p.area)

    def test_canopy(self):
        g=Grid(0,10,1,10,10)
        terrain=np.full(g.shape,100.)
        veg=np.full(g.shape,np.nan)
        veg[1:4,1:4]=110
        veg[6:9,6:9]=115
        veg[0,0]=101
        c=canopy_candidates(g,veg,terrain)
        self.assertEqual(len(c),2)
        self.assertEqual(sorted(x["height_p95_m"] for x in c),[10,15])
        self.assertEqual(sorted(x["area_m2"] for x in c),[9,9])

    def test_hip_and_pyramid(self):
        for w,h,kind in [(16,10,"hip"),(10,10,"pyramid")]:
            p=Polygon([(0,0),(w,0),(w,h),(0,h)])
            x,y=np.meshgrid(np.arange(.25,w,.5),np.arange(.25,h,.5))
            z=105+.55*np.minimum.reduce([x,w-x,y,h-y])
            xyz=np.column_stack((x.ravel(),y.ravel(),z.ravel()))
            m=fit_roof(xyz,p)
            self.assertEqual(m["status"],"inferred")
            self.assertEqual(m["kind"],kind)
            self.assertLess(m["holdout_rmse_m"],.1)
            tri=roof_facets(m,p)
            self.assertAlmostEqual(sum(Polygon([(a,b) for a,b,_ in t]).area for t in tri),p.area,places=5)
            self.assertEqual(closed_building_shell(tri,lambda x,y:100)["status"],"candidate")

    def test_individual_crowns(self):
        g=Grid(0,20,.5,40,40)
        x,y=g.xy()
        h=np.maximum(14-1.6*np.hypot(x-7,y-10),13-1.6*np.hypot(x-13,y-10))
        veg=np.where(h>=3,100+h,np.nan)
        crowns=individual_crowns(g,veg,np.full(g.shape,100.))
        self.assertEqual(len(crowns),2)
        self.assertTrue(all(c["height_p95_m"]>8 for c in crowns))
        self.assertEqual(crowns,individual_crowns(g,veg,np.full(g.shape,100.)))

    def test_raw_laz(self):
        import laspy
        from pyproj import CRS
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"raw.laz"
            hdr=laspy.LasHeader(point_format=6,version="1.4")
            hdr.offsets=np.array([611000.,6678000.,100.])
            hdr.scales=np.array([.01,.01,.01])
            hdr.add_crs(CRS.from_epsg(25832))
            las=laspy.LasData(hdr)
            las.x=np.array([611001.,611002.,611003.,611100.])
            las.y=np.array([6677999.,6677998.,6677997.,6677999.])
            las.z=np.array([100.,110.,120.,130.])
            las.classification=np.array([2,6,5,2],dtype=np.uint8)
            las.withheld=np.array([0,0,1,0],dtype=np.uint8)
            las.write(path)
            grid=Grid(611000,6678000,1,10,10)
            source={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000"}
            xyz,cls,report=read_las_tile(path,grid,source,chunk_size=2)
            self.assertEqual(cls.tolist(),[2,6])
            self.assertEqual(report["withheld_excluded"],1)
            self.assertEqual(report["raw_points_scanned"],4)
            self.assertEqual(len(xyz),2)
            with self.assertRaisesRegex(ValueError,"budget exceeded"):
                read_las_tile(path,grid,source,max_points=1)
            with self.assertRaisesRegex(ValueError,"CRS differs"):
                read_las_tile(path,grid,{**source,"horizontal_crs":"EPSG:25833"})

    def test_raster_alignment(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"source.tif"
            a=np.full((10,10),100,dtype=np.float32);a[4:6,4:6]=-9999
            with rasterio.open(path,"w",driver="GTiff",width=10,height=10,count=1,dtype="float32",crs="EPSG:25832",transform=from_origin(611000,6678000,1,1),nodata=-9999) as ds: ds.write(a,1)
            g=Grid(611000,6678000,.5,20,20)
            source={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","alignment":"bilinear"}
            v,report=align_raster(path,g,source)
            self.assertTrue(np.isnan(v[9,9]))
            self.assertAlmostEqual(v[2,2],100)
            self.assertLess(report["valid_cells"],400)
            with self.assertRaises(ValueError): align_raster(path,g,{**source,"alignment":"unknown"})

    def test_ground_inference(self):
        g=Grid(0,12,1,12,12)
        x,y=g.xy();a=100+.12*x-.08*y
        truth=a.copy();a[5:8,5:8]=np.nan;a[:,0]=np.nan
        conflict=np.zeros(g.shape,bool);conflict[6,6]=True
        filled,rmse=infer_local_ground(g,a,conflict)
        self.assertTrue(np.isnan(filled[6,6]))
        self.assertAlmostEqual(filled[5,5],truth[5,5],places=8)
        self.assertLess(rmse[5,5],1e-8)
        self.assertTrue(np.isnan(filled[:,0]).all())
        self.assertTrue(np.isnan(filled[np.isfinite(a)]).all())

    def test_cross_gable(self):
        # Plus-shaped footprint: union of two perpendicular gable wings.
        from shapely.geometry import box
        from shapely import contains_xy
        p=box(-9,-4,9,4).union(box(-4,-9,4,9))
        x,y=np.meshgrid(np.arange(-8.75,9,.5),np.arange(-8.75,9,.5))
        valid=contains_xy(p,x,y)
        z=110-.65*np.minimum(np.abs(x),np.abs(y))
        xyz=np.column_stack((x[valid],y[valid],z[valid]))
        model=fit_roof(xyz,p)
        self.assertEqual(model["status"],"inferred")
        self.assertEqual(model["kind"],"cross-gable")
        self.assertLess(model["holdout_rmse_m"],.1)
        triangles=roof_facets(model,p)
        self.assertAlmostEqual(sum(Polygon([(a,b) for a,b,_ in t]).area for t in triangles),p.area,places=5)
        self.assertEqual(closed_building_shell(triangles,lambda x,y:100)["status"],"candidate")
        # The same arrangement must survive full Norwegian UTM coordinates.
        from shapely.affinity import translate
        shift=np.array([611000.,6678000.,0.])
        projected=translate(p,xoff=shift[0],yoff=shift[1])
        moved=fit_roof(xyz+shift,projected)
        self.assertEqual(moved["kind"],"cross-gable")
        self.assertLess(moved["holdout_rmse_m"],.1)
        moved_tri=roof_facets(moved,projected)
        self.assertAlmostEqual(sum(Polygon([(a,b) for a,b,_ in t]).area for t in moved_tri),projected.area,places=5)
        self.assertEqual(closed_building_shell(moved_tri,lambda x,y:100)["status"],"candidate")

    def test_cross_valley(self):
        from shapely.geometry import box
        p=box(-8,-8,8,8)
        x,y=np.meshgrid(np.arange(-7.75,8,.5),np.arange(-7.75,8,.5))
        z=105+.6*np.minimum(np.abs(x),np.abs(y))
        xyz=np.column_stack((x.ravel(),y.ravel(),z.ravel()))
        m=fit_roof(xyz,p)
        self.assertEqual(m["status"],"inferred")
        self.assertEqual(m["kind"],"cross-valley")
        self.assertLess(m["holdout_rmse_m"],.1)
        tris=roof_facets(m,p)
        self.assertAlmostEqual(sum(Polygon([(a,b) for a,b,_ in t]).area for t in tris),p.area,places=5)
        self.assertEqual(closed_building_shell(tris,lambda x,y:100)["status"],"candidate")

    def test_mesh_rasterization(self):
        g=Grid(611000,6678000,1,6,6)
        vertices=np.array([[0,0,100],[4,0,104],[0,-4,100],[4,-4,104],
                           [0,0,98],[4,0,98],[0,-4,98]])
        t=np.array([[0,1,2],[1,3,2],[4,5,6]])
        a,spread,count,report=rasterize_mesh(g,vertices,t,origin=(611000,6678000,0))
        self.assertAlmostEqual(a[0,0],100.5)
        self.assertAlmostEqual(a[3,3],103.5)
        self.assertAlmostEqual(spread[0,0],2.5)
        self.assertEqual(count[0,0],2)
        self.assertTrue(np.isnan(a[5,5]))
        self.assertEqual(report["covered_cells"],16)
        self.assertRaises(ValueError,rasterize_mesh,g,vertices,np.array([[0,1,999]]))
        self.assertRaises(ValueError,rasterize_mesh,g,vertices,t,origin=(611000,6678000,0),max_cell_tests=1)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"mesh.npz"
            np.savez(path,vertices=vertices,triangles=t)
            source={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                    "mesh_axes":"east,north,up","mesh_units":"m","mesh_origin":[611000,6678000,0]}
            b,_,_,_=read_mesh(path,g,source)
            np.testing.assert_array_equal(a,b)
            with self.assertRaises(ValueError): read_mesh(path,g,{**source,"mesh_units":"cm"})

    def test_orthophoto_colour(self):
        from shapely.geometry import box
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"ortho.tif"
            a=np.empty((3,80,80),dtype=np.uint8)
            a[:]=np.array([155,70,48])[:,None,None]
            a[:,25:28,25:28]=10
            a[:,30:33,30:33]=245
            with rasterio.open(path,"w",driver="GTiff",width=80,height=80,count=3,
                               dtype="uint8",crs="EPSG:25832",
                               transform=from_origin(611000,6678000,.25,.25)) as ds:
                ds.write(a)
            source={"horizontal_crs":"EPSG:25832","image_geometry":"true-ortho","color_encoding":"sRGB"}
            with rasterio.open(path) as ds:
                p=box(611004,6677984,611016,6677996)
                colour=sample_roof_colour(ds,source,p)
                self.assertEqual(colour["median_srgb"],[155,70,48])
                self.assertEqual(colour["status"],"observed-image-colour")
                self.assertGreater(colour["coverage"],.95)
                rgb,valid=aligned_rgb(ds,source,Grid(611000,6678000,1,20,20))
                self.assertTrue(valid.all())
                self.assertEqual(rgb[:,1,1].tolist(),[155,70,48])
                conventional=sample_roof_colour(ds,{**source,"image_geometry":"conventional-ortho"},p)
                self.assertEqual(conventional["roof_alignment"],"roof-displacement-possible")
                self.assertEqual(sample_roof_colour(ds,source,box(611100,6677900,611110,6677910))["status"],"outside-image")
                with self.assertRaises(ValueError): sample_roof_colour(ds,{**source,"color_encoding":"unknown"},p)

    def test_facade_support(self):
        from shapely.geometry import box
        p=box(611000,6677990,611010,6678000)
        v=np.array([[0,0,100],[10,0,100],[10,0,110],[0,0,110],
                    [0,3,110],[10,3,110]])+np.array([611000,6677990,0])
        t=np.array([[0,1,2],[0,2,3],[0,1,2],[2,3,4],[2,4,5]])
        rgb=np.tile(np.array([180,130,90],np.uint8),(len(v),1))
        index=FacadeIndex(v,t,vertex_rgb=rgb)
        self.assertEqual(index.selected_count,3)
        walls=index.measure(p,lambda x,y:100,lambda x,y:110,retain_patches=True)
        supported=[w for w in walls if w["status"]=="observed-wall-support"]
        self.assertEqual(len(supported),1)
        wall=supported[0]
        self.assertAlmostEqual(wall["coverage"],1.)
        self.assertAlmostEqual(wall["supported_area_m2"],100.)
        self.assertEqual(wall["observed_vertex_colour_srgb"],[180,130,90])
        self.assertEqual(wall["source_triangles"],3)
        patch=wall["observed_patch"]
        np.testing.assert_array_equal(np.asarray(patch["vertices"])[patch["triangles"]],v[t[patch["source_triangle_ids"]]])
        self.assertEqual(patch["vertex_rgb"],[[180,130,90]]*len(patch["vertices"]))
        with self.assertRaisesRegex(ValueError,"patch budget"):
            index.measure(p,lambda x,y:100,lambda x,y:110,retain_patches=True,max_patch_triangles=1)
        self.assertEqual(len([w for w in walls if w["status"]=="insufficient-wall-support"]),3)
        self.assertTrue(all(w["status"]=="unresolved-height" for w in index.measure(p,lambda x,y:None,lambda x,y:110)))
        half=FacadeIndex(v,np.array([[0,1,2]]))
        self.assertAlmostEqual(max(w["coverage"] for w in half.measure(p,lambda x,y:100,lambda x,y:110)),.5)

    def test_cover_evidence(self):
        from shapely.geometry import box,mapping
        g=Grid(0,10,1,10,10)
        def feature(ident,label,p):
            return {"type":"Feature","id":ident,"properties":{"surface":label},"geometry":mapping(p)}
        collection={"type":"FeatureCollection","features":[feature("a","asphalt",box(0,0,6,10)),
                    feature("b","grass",box(4,0,8,10)),feature("c","asphalt",box(0,0,3,10)),
                    feature("d","unknown",box(8,0,10,10))]}
        codes,count,report=source_cover(g,collection)
        self.assertEqual(codes[0].tolist(),[1,1,1,1,-1,-1,3,3,0,0])
        self.assertEqual(count[0].tolist(),[1,1,1,1,2,2,1,1,0,0])
        self.assertEqual(report["ignored_feature_ids"],["d"])
        h=np.zeros(g.shape);h[0,0]=5;h[0,9]=np.nan
        rgb=np.zeros((3,*g.shape),np.uint8);rgb[:,0,6]=[45,110,35]
        valid=np.ones(g.shape,bool);valid[0,6]=False
        e=surface_evidence(h,codes,rgb=rgb,rgb_valid=valid)
        self.assertEqual(e[0,0],18)
        self.assertEqual(e[0,6],1)
        valid[0,6]=True
        e=surface_evidence(h,codes,rgb=rgb,rgb_valid=valid)
        self.assertEqual(e[0,6],5)
        self.assertEqual(e[0,9],0)
        reversed_collection={**collection,"features":list(reversed(collection["features"]))}
        np.testing.assert_array_equal(source_cover(g,reversed_collection)[0],codes)

    def test_tree_3d_and_scene(self):
        import struct
        from shapely.geometry import box
        g=Grid(611000,6678000,.5,40,40)
        apex=np.array([611010.,6677990.])
        ground=np.full(g.shape,100.)
        labels=np.ones(g.shape,np.int32)
        theta=np.arange(16)*2*np.pi/16
        points=[]
        for i,r in enumerate([.2,.2,.2,1.2,3,3,3,1.5,1.5,.3]):
            xy=apex+np.column_stack((r*np.cos(theta),r*np.sin(theta)))
            points.extend(np.column_stack((xy,np.full(16,101+2*i))))
        points=np.asarray(points)
        classes=np.full(len(points),5,np.uint8)
        crowns=[{"crown_id":1,"apex_xy":apex.tolist(),"area_m2":40.,"touches_tile_edge":False}]
        prof=tree_profiles(g,points,classes,ground,labels,crowns)[0]
        self.assertEqual(prof["status"],"profiled")
        self.assertEqual(prof["supported_slices"],10)
        self.assertEqual(prof["raw_vegetation_returns"],160)
        self.assertAlmostEqual(prof["upper_to_middle_radius_ratio"],.5,places=6)
        self.assertIsNotNone(prof["stem_candidate"])
        self.assertIsNone(prof["stem_candidate"]["dbh_m"])
        self.assertIsNone(prof["species"])
        self.assertEqual(prof["returns_over_inferred_ground"],0)
        inferred=tree_profiles(g,points,classes,ground,labels,crowns,ground_inferred_mask=np.ones(g.shape,bool))[0]
        self.assertEqual(inferred["returns_over_inferred_ground"],160)
        self.assertTrue(inferred["anchor_ground_inferred"])
        self.assertEqual(prof["sections"][4]["absolute_z_median_m"],109.)
        self.assertEqual(prof,tree_profiles(g,points[::-1],classes[::-1],ground,labels,crowns)[0])
        self.assertEqual(tree_profiles(g,points,classes,ground,np.zeros_like(labels),crowns)[0]["status"],"insufficient-3d-support")
        self.assertEqual(tree_profiles(g,points,np.full(len(points),6),ground,labels,crowns)[0]["raw_vegetation_returns"],0)
        high=crown_envelope(prof,24)
        low=crown_envelope(prof,6)
        self.assertGreater(len(high["triangles"]),len(low["triangles"]))
        self.assertIsNone(crown_envelope({**prof,"touches_tile_edge":True}))
        for mesh in (high,low):
            edges={}
            for a,b,c in mesh["triangles"]:
                for x,y in ((a,b),(b,c),(c,a)):
                    edges.setdefault(tuple(sorted((x,y))),[]).append((x,y))
            self.assertTrue(all(len(e)==2 and e[0]==e[1][::-1] for e in edges.values()))
        roof=[[[611001,6677998,105],[611003,6677998,105],[611003,6677999,105]],
              [[611001,6677998,105],[611003,6677999,105],[611001,6677999,105]]]
        shell=closed_building_shell(roof,lambda x,y:100)
        candidate={"schema":"nwe.multisource-reconstruction/0.1-experiment","status":"EXPERIMENT_ONLY",
                   "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":g.__dict__,
                   "buildings":[{"source_id":"test","status":"inferred","shell":shell,
                    "model":{"kind":"flat"},"roof_image_colour":{"status":"observed-image-colour",
                    "image_geometry":"true-ortho","median_srgb":[155,70,48]}}],
                   "tree_profiles_3d":[prof]}
        data=glb_bytes(candidate,crown_sides=6)
        self.assertEqual(data,glb_bytes(candidate,crown_sides=6))
        magic,version,size=struct.unpack_from("<4sII",data)
        self.assertEqual((magic,version,size),(b"glTF",2,len(data)))
        n,kind=struct.unpack_from("<I4s",data,12)
        self.assertEqual(kind,b"JSON")
        doc=json.loads(data[20:20+n])
        self.assertEqual(len(doc["meshes"]),2)
        self.assertEqual(doc["extras"]["origin_enu_m"],[611000.,6678000.,0.])
        self.assertEqual(doc["extras"]["triangle_count"],len(shell["triangles"])+len(low["triangles"]))
        self.assertEqual(doc["extras"]["candidate_canonical_sha256"],__import__("hashlib").sha256(canonical_bytes(candidate)).hexdigest())
        size,kind=struct.unpack_from("<I4s",data,20+n)
        self.assertEqual(kind,b"BIN"+bytes([0]))
        self.assertEqual(size,doc["buffers"][0]["byteLength"])
        for a in doc["accessors"]:
            view=doc["bufferViews"][a["bufferView"]]
            self.assertEqual(view["byteLength"],a["count"]*12)
            self.assertLessEqual(view["byteOffset"]+view["byteLength"],size)
        for mesh in doc["meshes"]:
            for primitive in mesh["primitives"]:
                a=doc["accessors"][primitive["attributes"]["NORMAL"]]
                view=doc["bufferViews"][a["bufferView"]]
                normals=np.frombuffer(data,dtype="<f4",count=a["count"]*3,offset=28+n+view["byteOffset"]).reshape(-1,3)
                np.testing.assert_allclose(np.linalg.norm(normals,axis=1),1.,atol=1e-6)
        self.assertRaises(ValueError,glb_bytes,candidate,max_triangles=1)

    def test_crown_label_raster(self):
        g=Grid(0,20,.5,40,40)
        x,y=g.xy()
        h=np.maximum(14-1.6*np.hypot(x-7,y-10),13-1.6*np.hypot(x-13,y-10))
        v=np.where(h>=3,100+h,np.nan)
        crowns,labels=individual_crowns(g,v,np.full(g.shape,100.),return_labels=True)
        self.assertEqual(len(crowns),2)
        self.assertEqual(set(np.unique(labels)),{0,1,2})
        self.assertTrue((labels[~np.isfinite(v)]==0).all())
        self.assertEqual(crowns,individual_crowns(g,v,np.full(g.shape,100.)))

    def test_density_and_tiles(self):
        d=resolution_plan({"lidar2":2,"lidar5":5,"photogeometry":25})
        self.assertAlmostEqual(d["sources"]["lidar2"]["nominal_spacing_m"],2**-.5)
        self.assertEqual(d["suggested_grid_cell_m"],.2)
        self.assertEqual(d["max_square_tile_side_m"],400.)
        g=Grid(611000,6678000,.2,17,23)
        ownership=np.zeros(g.shape,int)
        for t in split_grid(g,max_cells=100,halo_cells=2):
            r,c,b,e=t["global_core_rc"]; ownership[r:b,c:e]+=1
            rr,cc,bb,ee=t["global_read_rc"]
            self.assertLessEqual((bb-rr)*(ee-cc),100)
            self.assertEqual(t["local_core_rc"],[r-rr,c-cc,b-rr,e-cc])
            self.assertAlmostEqual(t["grid"]["west"],g.west+cc*g.cell)
            self.assertAlmostEqual(t["grid"]["north"],g.north-rr*g.cell)
        self.assertTrue((ownership==1).all())
        a=np.full(g.shape,np.nan);n=np.zeros(g.shape,int)
        a[0,0]=100;a[0,1]=102;n[0,0]=1;n[0,1]=2;n[1,1]=1
        h,count,occ=aggregate_support(g,a,n,2)
        self.assertEqual(h[0,0],101)
        self.assertEqual(count[0,0],4)
        self.assertEqual(occ[0,0],2)
        self.assertTrue(np.isnan(h[1,1]))
        self.assertRaises(ValueError,lambda:list(split_grid(g,max_cells=16,halo_cells=2)))

    def test_sparse_crown_support(self):
        g=Grid(611000,6678000,.2,100,100)
        x,y=g.xy()
        ground=100+.1*(x-g.west)
        # Only every fourth cell has vegetation, yet support cells have
        # enough observations to detect the two crowns.
        r,c=np.mgrid[0:100:4,0:100:4]
        px,py=x[r,c],y[r,c]
        h=np.maximum(15-2*np.hypot(px-611006,py-6677990),14-2*np.hypot(px-611014,py-6677990))
        keep=h>=3
        p=np.column_stack((px[keep],py[keep],ground[r,c][keep]+h[keep]))
        cls=np.full(len(p),5,np.uint8)
        support,v,base,count,factor=crown_support_grid(g,p,cls,ground,2)
        self.assertGreater(factor,1)
        self.assertEqual(count.sum(),len(p))
        crowns,labels=individual_crowns(support,v,base,return_labels=True)
        self.assertEqual(len(crowns),2)
        expanded=expand_crown_labels(g,labels,factor)
        self.assertEqual(expanded.shape,g.shape)
        self.assertEqual(set(np.unique(expanded)),{0,1,2})

    def test_fine_grid_raw_sources(self):
        import laspy
        from pyproj import CRS
        from shapely.geometry import box
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);g=Grid(611000,6678000,.2,100,100)
            with rasterio.open(root/"dtm.tif","w",driver="GTiff",width=20,height=20,count=1,
                dtype="float32",crs="EPSG:25832",transform=from_origin(g.west,g.north,1,1)) as ds:
                ds.write(np.full((20,20),100,np.float32),1)
            p=box(611002,6677982,611018,6677998)
            (root/"footprints.json").write_text(json.dumps({"type":"FeatureCollection","features":[
                {"type":"Feature","id":"roof","geometry":mapping(p),"properties":{}}]}))
            x,y=g.xy()
            from shapely import contains_xy
            inside=contains_xy(p,x,y)
            # Dense photogeometry and sparse, offset native LiDAR points.
            photo_z=np.where(inside,110.,100.)
            hdr=laspy.LasHeader(point_format=6,version="1.4")
            hdr.offsets=np.array([611000.,6678000.,100.]);hdr.scales=np.array([.001,.001,.001])
            hdr.add_crs(CRS.from_epsg(25832))
            las=laspy.LasData(hdr);las.x=x.ravel();las.y=y.ravel();las.z=photo_z.ravel()
            las.classification=np.ones(x.size,np.uint8);las.write(root/"photo.laz")
            rr,cc=np.mgrid[0:100:2,0:100:2]
            xx=x[rr,cc]+.02;yy=y[rr,cc]-.02
            roof=contains_xy(p,xx,yy)
            xyz=np.column_stack((xx.ravel(),yy.ravel(),np.where(roof,110.,100.).ravel()))
            cls=np.where(roof,6,2).astype(np.uint8).ravel()
            np.savez(root/"lidar.npz",xyz=xyz,classification=cls)
            files={"dtm":"dtm.tif","photogeometry":"photo.laz","lidar":"lidar.npz","footprints":"footprints.json"}
            manifest={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":g.__dict__,
                "nominal_point_densities_m2":{"lidar":5,"photogeometry":25},"sources":{}}
            for name,path in files.items():
                manifest["sources"][name]={"path":path,"sha256":digest(root/path),"horizontal_crs":"EPSG:25832",
                    "vertical_datum":"NN2000","dataset":name,"snapshot":"synthetic","license":"test","attribution":"fixture"}
            manifest["sources"]["dtm"]["alignment"]="nearest"
            manifest["retain_roof_detail"]=True
            manifest["measure_facades"]=True
            a=compile_candidate(manifest,root,grid_output=root/"grids")
            self.assertEqual(a["resolution"]["suggested_grid_cell_m"],.2)
            self.assertEqual(a["lidar_min_returns_per_cell"],1)
            self.assertEqual(a["sources"]["dtm"]["normalization"]["native_pixel_size_m"],[1.,1.])
            self.assertTrue(a["sources"]["dtm"]["normalization"]["upsampled"])
            self.assertEqual(a["sources"]["photogeometry"]["normalization"]["tile_points"],10000)
            self.assertEqual(a["buildings"][0]["status"],"inferred")
            self.assertGreater(a["buildings"][0]["observed_roof_detail"]["triangles"],0)
            self.assertIn("point_facade_support",a["buildings"][0])
            evidence=glb_bytes(a,evidence_only=True)
            import struct
            size=struct.unpack_from("<I",evidence,12)[0]
            doc=json.loads(evidence[20:20+size])
            self.assertTrue(doc["extras"]["evidence_only"])
            self.assertTrue(all(m["name"].startswith("roof-evidence:") for m in doc["meshes"]))
            self.assertEqual(a["tree_diagnostics"]["vegetation_returns"],0)
            fit=a["buildings"][0]["fits"]["lidar"]
            self.assertEqual(fit["sample_basis"],"raw-classified-xyz")
            self.assertEqual(fit["status"],"inferred")
            self.assertGreater(fit["support_cell_m"],g.cell)
            self.assertEqual(np.load(root/"grids"/"lidar_surface_return_count.npy").sum(),len(xyz))
            self.assertEqual(np.load(root/"grids"/"photogeometry_return_count.npy").sum(),10000)
            self.assertEqual(np.load(root/"grids"/"ground_candidate.npy").shape,(100,100))
            # A real LAZ / NPZ / DTM compiler conflict must remain visible,
            # while the explicitly requested photo-only preview can close.
            xyz[cls==6,2]+=1.2
            np.savez(root/"lidar.npz",xyz=xyz,classification=cls)
            manifest["sources"]["lidar"]["sha256"]=digest(root/"lidar.npz")
            manifest["complete_building_previews"]=True
            b=compile_candidate(manifest,root)["buildings"][0]
            self.assertEqual(b["status"],"source-conflict")
            self.assertNotIn("shell",b)
            self.assertEqual(b["preview_completion"]["status"],"preview-candidate",b["preview_completion"].get("reason"))
            self.assertEqual(b["preview_completion"]["original_status"],"source-conflict")
            self.assertEqual(b["preview_completion"]["source"],"photogeometry")
            # Same source contract, but with a roof edge missing beyond
            # the strict point-surface completion distance.
            photo_gap=np.where(inside,110.,100.).astype(np.float32)
            photo_gap[inside&(x<611003)]=np.nan
            with rasterio.open(root/"photo-gap.tif","w",driver="GTiff",width=g.width,height=g.height,count=1,
                dtype="float32",crs="EPSG:25832",transform=from_origin(g.west,g.north,g.cell,g.cell),nodata=np.nan) as ds:
                ds.write(photo_gap,1)
            original_photo=manifest["sources"]["photogeometry"].copy()
            manifest["sources"]["photogeometry"].update(path="photo-gap.tif",sha256=digest(root/"photo-gap.tif"))
            manifest["adaptive_roof_edges"]=True
            manifest["segmented_roof_previews"]=True
            candidate=compile_candidate(manifest,root)
            b=candidate["buildings"][0]
            self.assertEqual(b["status"],"source-conflict")
            self.assertEqual(b["preview_completion"]["status"],"preview-candidate",b["preview_completion"])
            self.assertEqual(b["preview_completion"]["method"],"continuous-piecewise-planar")
            self.assertEqual(b["preview_completion"]["prior_completion_failure"]["reason"],"roof-boundary-gap")
            self.assertTrue(glb_bytes(candidate,completed_preview=True).startswith(b"glTF"))
            manifest["sources"]["photogeometry"]=original_photo
            manifest["segmented_roof_previews"]=False
            manifest["adaptive_roof_edges"]=False

            # Date labels alone must not alter the original policy.
            for name,year in (("lidar",2015),("dtm",2015),("photogeometry",2023)):
                manifest["sources"][name]["acquisition"]={"start":f"{year}-01-01","end":f"{year}-12-31","evidence":"synthetic survey interval"}
            self.assertEqual(compile_candidate(manifest,root)["buildings"][0]["status"],"source-conflict")
            manifest["temporal_fusion"]=True
            # This fixture has only a narrow border of ground controls.
            # Use a larger independent control domain in the dedicated test;
            # here the compiler must remain fail-closed or select photo only
            # after its explicit ground-consistency gate passes.
            a=compile_candidate(manifest,root,grid_output=root/"epoch-grids")
            b=a["buildings"][0]
            self.assertTrue(a["temporal_fusion"]["enabled"])
            self.assertEqual(a["sources"]["lidar"]["acquisition"]["start"],"2015-01-01")
            self.assertEqual(b["status"],"source-conflict")
            self.assertEqual(a["temporal_fusion"]["ground_control"]["status"],"insufficient-control")
            self.assertEqual(a["temporal_fusion"]["resolved_surface_cells"],0)
            self.assertTrue(np.load(root/"epoch-grids"/"surface_original_conflict.npy").any())



    def test_multisource_roof_full_compiler(self):
        from shapely.geometry import box
        from shapely import contains_xy
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);g=Grid(500000,7000100,.2,120,120);x,y=g.xy()
            p=box(g.west+3,g.north-21,g.west+21,g.north-3)
            inside=contains_xy(p,x,y);u=x-g.west;v=y-(g.north-24)
            base=np.full(g.shape,100.);roof=110+.1*u+.05*v
            photo=np.where(inside,roof,100.)
            photo[inside&(u>10.4)&(u<13.6)]=np.nan
            dom=np.where(inside&(v>12),roof,np.where(inside,np.nan,100.))
            dom[inside&(v>12)&(u<9)]+=2.
            rr,cc=np.indices(g.shape);sample=(rr%3==0)&(cc%3==0)&(~inside|(v<12))
            xyz=np.column_stack((x[sample],y[sample],np.where(inside,roof,base)[sample]))
            cls=np.where(inside,1,2)[sample].astype(np.uint8)
            np.savez(root/"lidar.npz",xyz=xyz,classification=cls)
            (root/"footprints.json").write_text(json.dumps({"type":"FeatureCollection","features":[{"id":"generic","geometry":mapping(p)}]}))
            for name,a in (("dtm",base),("dom",dom),("photogeometry",photo)):
                with rasterio.open(root/(name+".tif"),"w",driver="GTiff",width=g.width,height=g.height,count=1,dtype="float32",
                    crs="EPSG:25832",transform=from_origin(g.west,g.north,g.cell,g.cell),nodata=np.nan) as ds:ds.write(a.astype("float32"),1)
            m={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":g.__dict__,"sources":{},
               "nominal_point_densities_m2":{"lidar":3,"photogeometry":25},
               "complete_building_previews":True,"adaptive_roof_edges":True}
            for name,file,year in (("dtm","dtm.tif",2015),("dom","dom.tif",2015),("lidar","lidar.npz",2015),
                                   ("photogeometry","photogeometry.tif",2022),("footprints","footprints.json",2022)):
                m["sources"][name]={"path":file,"sha256":digest(root/file),"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                    "dataset":name,"snapshot":"fixture","license":"test","attribution":"fixture",
                    "acquisition":{"start":f"{year}-01-01","end":f"{year}-12-31","evidence":"fixture"}}
            # Supply deliberately conflicting DOM height in a small existing
            # roof region, forcing the original canonical policy to retain
            # the source conflict. Donor selection is local and independent.
            old=compile_candidate(m,root,grid_output=root/"old")
            m["multisource_roof_previews"]=True
            a=compile_candidate(m,root,grid_output=root/"new")
            b=a["buildings"][0]
            self.assertEqual(a["tree_diagnostics"]["class_counts"].get("6",0),0)
            self.assertGreater(b["multisource_roof_evidence"]["unclassified_lidar"]["accepted_bins"],0)
            self.assertGreater(b["multisource_roof_evidence"]["donors"]["lidar"]["admitted_cells"],0)
            self.assertGreater(b["multisource_roof_evidence"]["donors"]["dom"]["admitted_cells"],0)
            self.assertEqual(old["buildings"][0]["status"],"source-conflict")
            self.assertEqual(old["buildings"][0]["preview_completion"]["status"],"unresolved")
            self.assertEqual(b["status"],"source-conflict")
            for name in ("ground_candidate","surface_candidate","surface_source"):
                np.testing.assert_array_equal(np.load(root/"old"/(name+".npy")),np.load(root/"new"/(name+".npy")))
            codes=np.load(root/"new"/"roof_fusion_source.npy")
            self.assertTrue(np.any(codes==4));self.assertTrue(np.any(codes==3))
            self.assertTrue(np.all(~np.isfinite(photo[codes>1])))
            nhm=np.load(root/"new"/"dom_minus_dtm.npy")
            self.assertGreater(float(np.nanmax(nhm)),10)
            self.assertEqual(b["roof_source_evidence"]["lidar"]["elevated_cells"],int((inside&sample).sum()))
            self.assertEqual(digest(root/"lidar.npz"),m["sources"]["lidar"]["sha256"])
            self.assertNotIn("shell",b)
            self.assertEqual(b["preview_completion"]["status"],"preview-candidate",b["preview_completion"])
            self.assertEqual(b["preview_completion"]["method"],"compatible-multisource-piecewise-planar")
            self.assertTrue(b["multisource_roof_evidence"]["used_in_preview"])
            self.assertEqual(b["preview_completion"]["source_residual_audit"]["status"],"consistent")
            import struct
            glb=glb_bytes(a,completed_preview=True);length=struct.unpack_from("<I",glb,12)[0]
            extra=json.loads(glb[20:20+length])["meshes"][0]["extras"]
            self.assertEqual(extra["completion_method"],"compatible-multisource-piecewise-planar")
            self.assertEqual(extra["source_residual_audit"]["status"],"consistent")
            self.assertGreater(extra["source_contributions"]["donors"]["lidar"]["admitted_inferred_cells"],0)
            # Multiple campaigns in one manifest: split the old raw coverage
            # and DOM coverage, retain every independent source identity.
            primary=sample&(~inside|(v<10))
            secondary=sample&inside&(v>7)
            for filename,mask in (("lidar.npz",primary),("extra.npz",secondary)):
                np.savez(root/filename,xyz=np.column_stack((x[mask],y[mask],np.where(inside,roof,base)[mask])),
                         classification=np.where(inside,1,2)[mask].astype(np.uint8))
            m["sources"]["lidar"]["sha256"]=digest(root/"lidar.npz")
            for filename,z in (("dom.tif",np.where(inside&(v<16),np.nan,dom)),
                               ("extra-dom.tif",np.where(inside&(v>=17),np.nan,dom)),
                               ("extra-dtm.tif",base),("empty-dom.tif",np.full(g.shape,np.nan))):
                with rasterio.open(root/filename,"w",driver="GTiff",width=g.width,height=g.height,count=1,
                    dtype="float32",crs="EPSG:25832",transform=from_origin(g.west,g.north,g.cell,g.cell),nodata=np.nan) as ds:ds.write(z.astype("float32"),1)
            m["sources"]["dom"]["sha256"]=digest(root/"dom.tif")
            for name,filename,kind in (("roof_lidar_second","extra.npz","lidar"),("roof_dom_second","extra-dom.tif","dom"),
                                       ("roof_dtm_second","extra-dtm.tif","dtm"),("roof_dom_empty","empty-dom.tif","dom")):
                m["sources"][name]={**m["sources"][kind],"path":filename,"sha256":digest(root/filename),"dataset":name}
            m["nominal_point_densities_m2"]["roof_lidar_second"]=5
            c=compile_candidate(m,root,grid_output=root/"multi")
            q=c["buildings"][0]["multisource_roof_evidence"]
            self.assertGreater(q["donors"]["roof_lidar_second"]["admitted_cells"],0,q)
            self.assertGreater(q["donors"]["roof_dom_second"]["admitted_cells"],0,q)
            self.assertGreater(q["donors"]["lidar"]["admitted_cells"],0,q)
            self.assertGreater(q["donors"]["dom"]["admitted_cells"],0,q)
            self.assertEqual(c["sources"]["roof_dom_empty"]["supplemental_coverage"],"none")
            self.assertEqual(c["sources"]["roof_lidar_second"]["class_counts"].get("6",0),0)
            self.assertIn("roof_dom_second_minus_roof_dtm_second",c["grid_artifacts"])
            codes=np.load(root/"multi"/"roof_fusion_source.npy")
            code_map=c["multisource_roof_fusion"]["source_codes"]
            self.assertTrue(any(code_map[str(int(k))]=="roof_lidar_second:inferred-unclassified" for k in np.unique(codes)))
            self.assertTrue(any(code_map[str(int(k))]=="roof_dom_second" for k in np.unique(codes)))

    def test_release_building_probe_checkpoint_replay(self):
        from nwe_compiler.reconstruction_release_building_probe import checkpoint,replay_osm_snapshot
        from nwe_compiler.acquisition import sha256_bytes
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=b'{"elements":[]}'
            (root/"osm-source.json").write_bytes(raw)
            report={"archive_sha256":"a"*64,"osm":{"request_url":"https://example.invalid/map","raw_sha256":sha256_bytes(raw)},
                    "execution_status":"in-progress","samples":[{"variants":{"A":{"exported_count":2}}}]}
            checkpoint(root/"area-report.json",report)
            self.assertEqual(replay_osm_snapshot(root,"a"*64,report["osm"]["request_url"]),raw)
            self.assertEqual(json.loads((root/"area-report.json").read_text()),report)
            self.assertFalse((root/"area-report.tmp").exists())
            with self.assertRaisesRegex(ValueError,"request mismatch"):
                replay_osm_snapshot(root,"b"*64,report["osm"]["request_url"])
            with self.assertRaisesRegex(ValueError,"request mismatch"):
                replay_osm_snapshot(root,"a"*64,"https://example.invalid/other")
            (root/"osm-source.json").write_bytes(raw+b" ")
            with self.assertRaisesRegex(ValueError,"OSM digest mismatch"):
                replay_osm_snapshot(root,"a"*64,report["osm"]["request_url"])
            report["execution_status"]="complete"
            checkpoint(root/"area-report.json",report)
            self.assertEqual(json.loads((root/"area-report.json").read_text())["execution_status"],"complete")

    def test_release_building_probe_footprints_and_window(self):
        from nwe_compiler.reconstruction_release_building_probe import footprint_snapshot,choose_window
        from pyproj import Transformer
        tr=Transformer.from_crs("EPSG:25832","EPSG:4326",always_xy=True)
        w,s=611000.,6677000.
        # Closed mapped ways in two separate core windows, plus open way.
        elements=[]
        for ident,dx in ((10,30),(20,230),(30,35)):
            coords=[(w+dx,s+50),(w+dx+8,s+50),(w+dx+8,s+58),(w+dx,s+58)]
            ids=list(range(ident*10,ident*10+4))
            for i,(x,y) in zip(ids,coords):
                lon,lat=tr.transform(x,y)
                elements.append({"type":"node","id":i,"lon":lon,"lat":lat})
            elements.append({"type":"way","id":ident,"nodes":ids+[ids[0]] if ident!=30 else ids,"tags":{"building":"yes"}})
        bounds=(w,s,w+400,s+400)
        features,skipped=footprint_snapshot(json.dumps({"elements":elements}).encode(),bounds)
        self.assertEqual([f["id"] for f in features],["osm:way:10","osm:way:20"])
        self.assertEqual(skipped["open-way"],1)
        occupied=np.zeros((40,40),bool);occupied[34,23]=True
        halo,owned,score=choose_window(bounds,features,occupied)
        self.assertEqual([f["id"] for f in owned],["osm:way:20"])
        self.assertEqual(score,1)
        self.assertIsNone(choose_window(bounds,features,np.zeros_like(occupied)))

    def test_raw_supported_ground_conflict_preview(self):
        from nwe_compiler.reconstruction_ground_conflict import conflict_ground_preview
        g=Grid(500000,7000010,.2,50,50);x,y=g.xy()
        truth=100+.03*(x-g.west)+.02*(y-g.north)
        # Two independently sampled regular grids; neither is a resampled DTM.
        def samples(step,shift,dz=0):
            u,v=np.meshgrid(np.arange(shift,10,step),np.arange(shift,10,step))
            return np.column_stack((g.west+u.ravel(),g.north-v.ravel(),100+.03*u.ravel()-.02*v.ravel()+dz))
        raw={"first":samples(.5,.1),"second":samples(.4,.18,.02)}
        region=(x>g.west+3)&(x<g.west+7)&(y<g.north-3)&(y>g.north-7)
        wrong=truth.copy();wrong[region]+=.7
        rasters={"first_dtm":truth,"second_dtm":wrong}
        original=fuse_candidates(g,rasters,tolerance_m=.35,priority=list(rasters))
        before=original["height"].copy()
        z,code,reason,q=conflict_ground_preview(g,original,rasters,raw)
        self.assertEqual(q["selected_cells"],int(region.sum()))
        self.assertTrue(np.all(code[region]==1))
        self.assertTrue(np.all(reason[region]==5))
        self.assertTrue(np.isnan(z[~region]).all())
        np.testing.assert_array_equal(z[region],truth[region])
        np.testing.assert_array_equal(original["height"],before)
        np.testing.assert_array_equal(original["conflict"],region)
        # A uniform cross-campaign shift is not evidence for either DTM.
        bad={**raw,"second":samples(.4,.18,.5)}
        self.assertEqual(conflict_ground_preview(g,original,rasters,bad)[3]["selected_cells"],0)
        self.assertEqual(conflict_ground_preview(g,original,rasters,{"first":raw["first"]})[3]["selected_cells"],0)
        # Two matching raster candidates plus a conflicting third source:
        # no forced choice between compatible values.
        ambiguous={**rasters,"third_dtm":truth+.02}
        self.assertEqual(conflict_ground_preview(g,original,ambiguous,raw)[3]["selected_cells"],0)
        # No extrapolation beyond the support hull.
        sparse={k:p[p[:,0]<g.west+2] for k,p in raw.items()}
        sparse_report=conflict_ground_preview(g,original,rasters,sparse)[3]
        self.assertEqual(sparse_report["selected_cells"],0)
        json.dumps(sparse_report,allow_nan=False)
        json.dumps(q,allow_nan=False)
        # Same result when source insertion order changes.
        again=conflict_ground_preview(g,original,dict(reversed(list(rasters.items()))),dict(reversed(list(raw.items()))))
        np.testing.assert_array_equal(again[0],z)
        np.testing.assert_array_equal(again[1],code)
        # A shifted terrain hypothesis must not simply be made continuous.
        neither={"first_dtm":truth+.5,"second_dtm":truth-.5}
        self.assertEqual(conflict_ground_preview(g,original,neither,raw)[3]["selected_cells"],0)

    def test_ground_pair_audit_preserves_disagreements(self):
        from nwe_compiler.reconstruction_ground_audit import audit_ground_pairs,audit_points_against_raster,sample_bilinear
        g=Grid(500000,7000020,.25,80,80);x,y=g.xy()
        a=100+.2*(x-g.west)+.1*(y-g.north)
        b=a.copy();b[:,40:]+=.8;b[:2,:]=np.nan
        original=b.copy()
        report=audit_ground_pairs(g,{"dtm":a,"secondary":b},conflict_mask=np.abs(b-a)>.35)
        p=report["pairs"]["dtm__secondary"]
        self.assertEqual(p["above_035_count"],78*40)
        self.assertEqual(p["pair_exceeds_035_in_combined_conflicts"],78*40)
        self.assertAlmostEqual(p["block_median_range_m"][1],.8)
        self.assertAlmostEqual(p["block_median_range_m"][0],0.)
        np.testing.assert_array_equal(b,original)
        xyz=np.array([[g.west+3.17,g.north-4.31,100+.2*3.17-.1*4.31],
                      [g.west+15.12,g.north-9.21,100+.2*15.12-.1*9.21],
                      [g.west-.01,g.north-2,100.]])
        result=audit_points_against_raster(g,a,xyz)
        self.assertEqual(result["count"],2)
        self.assertLess(result["absolute_p90_m"],1e-8)
        self.assertTrue(np.isnan(sample_bilinear(g,a,xyz)[2]))
        a[17,12]=np.nan
        self.assertTrue(np.isnan(sample_bilinear(g,a,xyz)[0]))

    def test_compound_raster_authority(self):
        from nwe_compiler.reconstruction_ingest import check_crs,align_raster
        from nwe_compiler.reconstruction_cli import load_raster
        source={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","alignment":"nearest"}
        g=Grid(500000,7000000,.25,20,20)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"height.tif"
            with rasterio.open(p,"w",driver="GTiff",width=g.width,height=g.height,count=1,dtype="float32",
                crs="EPSG:5972",transform=from_origin(g.west,g.north,g.cell,g.cell)) as ds:
                ds.write(np.full(g.shape,150.,np.float32),1)
            with rasterio.open(p) as ds:
                self.assertEqual(check_crs(ds.crs,source).to_epsg(),25832)
                with self.assertRaises(ValueError):check_crs(ds.crs,{**source,"horizontal_crs":"EPSG:25833"})
                with self.assertRaises(ValueError):check_crs(ds.crs,{**source,"vertical_datum":"ellipsoidal"})
            self.assertTrue(np.all(load_raster(p,g)==150.))
            self.assertTrue(np.all(align_raster(p,g,source)[0]==150.))

    def test_multicampaign_ground_and_no_photo_roof(self):
        from shapely.geometry import box, mapping
        from shapely import contains_xy
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);g=Grid(400000,6900030,.25,120,120);x,y=g.xy()
            u=x-g.west;v=g.north-y
            footprint=box(g.west+6,g.north-24,g.west+24,g.north-6)
            inside=contains_xy(footprint,x,y)
            base=100.+.02*u+.01*v
            roof=base+8+.3*(9-np.abs(u-15))
            dtm=base.copy();dtm[(u>25)&(v<12)]=np.nan
            extra=base.copy();extra[(u<4)&(v<4)]+=.9
            # Entire historic roof is unclassified. No modern photo source.
            row,col=np.indices(g.shape)
            sample=(row%2==0)&(col%2==0)
            xyz=np.column_stack((x[sample],y[sample],np.where(inside,roof,base)[sample]))
            cls=np.where(inside,1,2)[sample].astype(np.uint8)
            np.savez(root/"lidar.npz",xyz=xyz,classification=cls)
            # Supplemental high-density ground and a distinct historic DOM.
            dense=(u>25)&(v<12)
            np.savez(root/"extra.npz",xyz=np.column_stack((x[dense],y[dense],base[dense])),classification=np.full(dense.sum(),2,np.uint8))
            def raster(name,a):
                with rasterio.open(root/(name+".tif"),"w",driver="GTiff",width=g.width,height=g.height,count=1,dtype="float32",
                    crs="EPSG:25832",transform=from_origin(g.west,g.north,g.cell,g.cell),nodata=np.nan) as ds:ds.write(a.astype("float32"),1)
            raster("dtm",dtm);raster("extra-dtm",extra)
            raster("extra-dom",np.where(inside,roof,base))
            (root/"footprints.json").write_text(json.dumps({"type":"FeatureCollection","features":[{"id":"generic","geometry":mapping(footprint)}]}))
            m={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":g.__dict__,"sources":{},
               "nominal_point_densities_m2":{"lidar":4,"roof_lidar_dense":16},
               "complete_building_previews":True,"multisource_roof_previews":True}
            files={"dtm":"dtm.tif","lidar":"lidar.npz","footprints":"footprints.json","roof_lidar_dense":"extra.npz",
                   "roof_dtm_dense":"extra-dtm.tif","roof_dom_dense":"extra-dom.tif"}
            for name,file in files.items():
                m["sources"][name]={"path":file,"sha256":digest(root/file),"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                    "dataset":name,"snapshot":"fixture","license":"test","attribution":"fixture",
                    "acquisition":{"start":"2017-01-01","end":"2017-12-31","evidence":"fixture"}}
            old=compile_candidate(m,root,grid_output=root/"old")
            self.assertNotIn("preview_completion",old["buildings"][0])
            m.update(multisource_ground_fusion=True,historical_roof_previews=True)
            result=compile_candidate(m,root,grid_output=root/"new")
            b=result["buildings"][0];q=result["multisource_ground_fusion"]
            self.assertGreater(q["added_coverage_cells"],0)
            self.assertGreater(q["new_conflicts"],0)
            self.assertGreater(q["sources"]["roof_lidar_dense"]["selected_cells"],0)
            self.assertGreater(q["sources"]["roof_dtm_dense"]["conflict_cells"],0)
            np.testing.assert_array_equal(np.load(root/"old"/"ground_candidate.npy"),np.load(root/"new"/"ground_primary_candidate.npy"))
            combined=np.load(root/"new"/"ground_candidate.npy")
            self.assertTrue(np.isnan(combined[(u<4)&(v<4)]).all())
            # Opt-in diagnostic must not change terrain or building geometry.
            m["raw_supported_ground_preview"]=True
            with self.assertRaisesRegex(ValueError,"explicit ground_campaign"):compile_candidate(m,root)
            m["sources"]["lidar"]["ground_campaign"]="first-survey"
            m["sources"]["roof_lidar_dense"]["ground_campaign"]="first-survey"
            with self.assertRaisesRegex(ValueError,"duplicate ground campaign"):compile_candidate(m,root)
            m["sources"]["roof_lidar_dense"]["ground_campaign"]="second-survey"
            diagnostic=compile_candidate(m,root,grid_output=root/"diagnostic")
            self.assertEqual(diagnostic["buildings"],result["buildings"])
            np.testing.assert_array_equal(np.load(root/"diagnostic"/"ground_candidate.npy"),combined)
            np.testing.assert_array_equal(np.load(root/"diagnostic"/"ground_combined_conflict.npy"),np.load(root/"new"/"ground_combined_conflict.npy"))
            self.assertEqual(diagnostic["multisource_ground_fusion"]["raw_supported_preview"]["selected_cells"],0)
            self.assertTrue(np.isnan(np.load(root/"diagnostic"/"ground_conflict_preview_height.npy")).all())
            del m["raw_supported_ground_preview"]

            self.assertEqual(b["preview_completion"]["status"],"preview-candidate",b)
            self.assertEqual(b["preview_completion"]["method"],"independent-historical-roof-no-photo")
            self.assertEqual(b["preview_completion"]["source"],"roof_dom_dense")
            self.assertTrue(glb_bytes(result,completed_preview=True).startswith(b"glTF"))
            # Photo coverage exists but records ground, not a roof: never
            # re-create historic geometry through the new fallback.
            raster("photo",base)
            m["sources"]["photogeometry"]={**m["sources"]["dtm"],"path":"photo.tif","sha256":digest(root/"photo.tif"),
                "acquisition":{"start":"2024-01-01","end":"2024-12-31","evidence":"fixture"}}
            newer=compile_candidate(m,root)["buildings"][0]
            self.assertNotEqual(newer.get("preview_completion",{}).get("status"),"preview-candidate")
            self.assertEqual(newer["historical_roof_attempt"]["reason"],"photo-observations-present")
            # A declared photo campaign may legitimately have no coverage in this tile.
            raster("photo",np.full(g.shape,np.nan))
            m["sources"]["photogeometry"]["sha256"]=digest(root/"photo.tif")
            with self.assertRaisesRegex(ValueError,"empty raster"):compile_candidate(m,root)
            m["sources"]["photogeometry"]["allow_empty_tile"]=True
            empty=compile_candidate(m,root)
            self.assertEqual(empty["sources"]["photogeometry"]["tile_coverage"],"none")
            self.assertEqual(empty["buildings"][0]["preview_completion"]["status"],"preview-candidate")
            m["sources"]["photogeometry"]["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"source digest mismatch"):compile_candidate(m,root)
            del m["sources"]["photogeometry"]
            # Historical rivals with a conflicting height cannot be blended.
            raster("extra-dom",np.where(inside,roof+2,base))
            m["sources"]["roof_dom_dense"]["sha256"]=digest(root/"extra-dom.tif")
            rejected=compile_candidate(m,root)["buildings"][0]
            self.assertEqual(rejected["historical_roof_attempt"]["reason"],"rival-surface-conflict")
            # Pure raw class-1 geometry, with no DOM. Flat roof exercises
            # the local plane hypothesis without a crease classification gap.
            del m["sources"]["roof_dom_dense"]
            flat=base+8
            np.savez(root/"lidar.npz",xyz=np.column_stack((x[sample],y[sample],np.where(inside,flat,base)[sample])),classification=cls)
            m["sources"]["lidar"]["sha256"]=digest(root/"lidar.npz")
            raw=compile_candidate(m,root)["buildings"][0]
            self.assertEqual(raw["preview_completion"]["status"],"preview-candidate",raw)
            self.assertEqual(raw["preview_completion"]["source"],"lidar")
            self.assertGreater(raw["preview_completion"]["inferred_lidar_cells"],0)
            # An unresolved LFS pointer is never accepted as the dataset.
            pointer="version https://git-lfs.github.com/spec/v1\\noid sha256:"+"a"*64+"\\nsize 1234\\n"
            (root/"pointer.laz").write_text(pointer)
            m["sources"]["lidar"].update(path="pointer.laz",sha256=digest(root/"pointer.laz"))
            with self.assertRaisesRegex(ValueError,"unmaterialized Git LFS source"):compile_candidate(m,root)

    def test_temporal_full_compiler(self):
        from shapely.geometry import box
        from shapely import contains_xy
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);g=Grid(611000,6678000,.2,100,100);x,y=g.xy()
            footprint=box(611006,6677986,611014,6677994)
            inside=contains_xy(footprint,x,y)
            ground=np.full(g.shape,100.)
            photo=np.where(inside,110.,100.)
            xyz=np.column_stack((x.ravel(),y.ravel(),np.where(inside,106.,100.).ravel()))
            cls=np.where(inside,6,2).ravel()
            np.savez(root/"lidar.npz",xyz=xyz,classification=cls)
            (root/"footprints.json").write_text(json.dumps({"type":"FeatureCollection","features":[{"id":"house","geometry":mapping(footprint)}]}))
            def raster(name,data):
                with rasterio.open(root/(name+".tif"),"w",driver="GTiff",width=g.width,height=g.height,count=1,dtype="float32",
                    crs="EPSG:25832",transform=from_origin(g.west,g.north,g.cell,g.cell)) as ds:ds.write(data.astype("float32"),1)
            raster("dtm",ground);raster("photogeometry",photo)
            sources={}
            for name,file,year in (("lidar","lidar.npz",2015),("dtm","dtm.tif",2015),("photogeometry","photogeometry.tif",2023),("footprints","footprints.json",2023)):
                sources[name]={"path":file,"sha256":digest(root/file),"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                    "dataset":name,"snapshot":"fixture","license":"test","attribution":"fixture",
                    "acquisition":{"start":f"{year}-01-01","end":f"{year}-12-31","evidence":"synthetic fixture"}}
            m={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":g.__dict__,"sources":sources}
            old=compile_candidate(m,root,grid_output=root/"old")
            self.assertEqual(old["buildings"][0]["status"],"source-conflict")
            m["temporal_fusion"]=True
            sources["photogeometry"]["native_resolution"]={"pixel_size_m":[.5,.5],"evidence":"synthetic original raster"}
            a=compile_candidate(m,root,grid_output=root/"new")
            self.assertEqual(a["sources"]["photogeometry"]["normalization"]["input_pixel_size_m"],[.2,.2])
            self.assertEqual(a["sources"]["photogeometry"]["normalization"]["native_pixel_size_m"],[.5,.5])
            self.assertEqual(a["buildings"][0]["fits"]["photogeometry"]["support_cell_m"],.5)
            self.assertTrue(a["temporal_fusion"]["spatial_enabled"])
            b=a["buildings"][0]
            self.assertEqual(a["temporal_fusion"]["ground_control"]["status"],"consistent")
            self.assertEqual(b["status"],"inferred")
            self.assertEqual(b["selected_source"],"photogeometry")
            self.assertEqual(b["pre_temporal_status"],"source-conflict")
            self.assertEqual(b["shell"]["status"],"candidate")
            self.assertTrue(b["cell_disagreements"])
            self.assertTrue(b["temporal_selection"]["possible_change"])
            import struct
            glb=glb_bytes(a,completed_preview=True)
            size=struct.unpack_from("<I",glb,12)[0]
            extra=json.loads(glb[20:20+size])["meshes"][0]["extras"]
            self.assertEqual(extra["original_status"],"source-conflict")
            self.assertEqual(extra["selected_source"],"photogeometry")
            self.assertEqual(extra["temporal_selection"]["status"],"prefer-newer-photo")
            original=np.load(root/"new"/"surface_original_conflict.npy")
            resolved=np.load(root/"new"/"surface_temporal_selection.npy")
            self.assertEqual(int(resolved.sum()),int(inside.sum()))
            np.testing.assert_array_equal(original,resolved)
            np.testing.assert_array_equal(np.load(root/"old"/"ground_candidate.npy"),np.load(root/"new"/"ground_candidate.npy"))
            self.assertTrue(np.all(np.load(root/"new"/"surface_candidate.npy")[inside]==110.))
            self.assertEqual(a["metrics"]["surface_conflicts"],0)
            # A newer or undated rival must not be overridden.
            lidar_epoch=sources["lidar"].pop("acquisition")
            self.assertEqual(compile_candidate(m,root)["buildings"][0]["status"],"source-conflict")
            sources["lidar"]["acquisition"]={**lidar_epoch,"start":"2024-01-01","end":"2024-12-31"}
            self.assertEqual(compile_candidate(m,root)["buildings"][0]["status"],"source-conflict")
            sources["lidar"]["acquisition"]=lidar_epoch
            # Sensor-wide vertical bias is not urban change.
            raster("photogeometry",photo+.8);sources["photogeometry"]["sha256"]=digest(root/"photogeometry.tif")
            a=compile_candidate(m,root)
            self.assertEqual(a["temporal_fusion"]["ground_control"]["status"],"inconsistent")
            self.assertEqual(a["buildings"][0]["status"],"source-conflict")
            # Newer groundlike coverage can withhold the historical roof;
            # do not claim a demolition or reinsert it through completion.
            raster("photogeometry",ground);sources["photogeometry"]["sha256"]=digest(root/"photogeometry.tif")
            m["complete_building_previews"]=True
            a=compile_candidate(m,root)
            self.assertEqual(a["buildings"][0]["status"],"historical-roof-withheld")
            self.assertNotIn("shell",a["buildings"][0])
            self.assertNotIn("preview_completion",a["buildings"][0])
            with self.assertRaisesRegex(ValueError,"no exportable"):glb_bytes(a,completed_preview=True)
            print("temporal proof: newer roof selected, unknown/newer rival and global bias rejected, historical roof withheld")

    def test_spatial_controls_isolate_contamination_and_bias(self):
        from nwe_compiler.reconstruction_spatial_control import SpatialGroundControl
        from nwe_compiler.reconstruction_temporal import control_alignment
        from shapely.geometry import box
        # Two different neighbourhoods, independent of any named location.
        g=Grid(500000,7000100,.5,240,200);x,y=g.xy()
        terrain=100+.02*(x-g.west)+.015*(g.north-y)
        photo=terrain.copy()
        photo[x>g.west+80]+=.8
        # Independently nonplanar canopy contaminates broad ground statistics.
        canopy=(x>g.west+38)&(x<g.west+58)&(y>g.north-85)&(y<g.north-15)
        photo[canopy]+=8+2*np.sin(x[canopy]*3)*np.cos(y[canopy]*3)
        features={"features":[]}
        broad=control_alignment(g,photo,terrain,features)
        self.assertEqual(broad["status"],"inconsistent")
        spatial=SpatialGroundControl(g,photo,terrain,features)
        good=spatial.at(g.west+22,g.north-50)
        bad=spatial.at(g.west+100,g.north-50)
        self.assertEqual(good["status"],"consistent",good)
        self.assertEqual(bad["status"],"inconsistent",bad)
        self.assertGreater(spatial.report["rejected_blocks"]["nonplanar-or-steep"],0)
        self.assertTrue(np.isnan(spatial.residual[canopy]).any())
        self.assertEqual(spatial.at(g.west-80,g.north)["status"],"insufficient-control")
        # Independent geometry mask must NOT filter a uniform cross-sensor shift.
        shifted=SpatialGroundControl(g,terrain+.8,terrain,features)
        self.assertEqual(shifted.at(g.west+40,g.north-50)["status"],"inconsistent")
        self.assertAlmostEqual(shifted.report["median_delta_m"],.8)
        # Sparse controls all on one side cannot authorize an object.
        sparse=terrain.copy();sparse[x>g.west+30]=np.nan
        unilateral=SpatialGroundControl(g,sparse,terrain,features)
        self.assertEqual(unilateral.at(g.west+40,g.north-50)["status"],"insufficient-control")
        # World-aligned controls invariant to grid crop (within shared support).
        cropped=Grid(g.west,g.north-10,.5,220,160)
        cut=SpatialGroundControl(cropped,photo[20:180,:220],terrain[20:180,:220],features)
        # The complete intersection of the original 35m control domain
        # and the original tile must be retained. Removing contributing
        # control blocks may legitimately change a decision.
        self.assertEqual(cut.at(g.west+22,g.north-50),good)
        # Cropping away supporting blocks is deliberately not invariant.
        narrow=Grid(g.west+10,g.north-10,.5,200,160)
        missing=SpatialGroundControl(narrow,photo[20:180,20:220],terrain[20:180,20:220],features)
        self.assertNotEqual(missing.at(g.west+22,g.north-50),good)

    def test_temporal_sparse_photo_support(self):
        from nwe_compiler.reconstruction_temporal import supported_heights,roof_epoch_decision
        inside=np.ones((30,30),bool);ground=np.full(inside.shape,100.)
        photo=np.full(inside.shape,np.nan)
        photo[1::3,1::3]=110.
        h,w,raw=supported_heights(inside,photo-ground,grid_cell=.2,support_cell=.6)
        self.assertEqual(len(h),100)
        self.assertAlmostEqual(w.sum(),1.)
        self.assertAlmostEqual(raw,1/9)
        self.assertTrue(np.all(h==10))
        epochs={"lidar":{"start":"2015-01-01","end":"2015-12-31"},
                "photogeometry":{"start":"2022-01-01","end":"2022-12-31"}}
        fit={"photogeometry":{"status":"inferred","holdout_rmse_m":.05}}
        a=roof_epoch_decision(epochs,{"status":"consistent"},inside,{"photogeometry":photo,"lidar":ground+6},ground,fit,grid_cell=.2,support_cell=.6)
        self.assertEqual(a["status"],"prefer-newer-photo")
        self.assertAlmostEqual(a["raw_photo_coverage"],1/9)
        self.assertEqual(np.isfinite(photo).sum(),100)
        # One dense strip cannot stand for an entire roof.
        photo[:,12:]=np.nan
        b=roof_epoch_decision(epochs,{"status":"consistent"},inside,{"photogeometry":photo,"lidar":ground+6},ground,fit,grid_cell=.2,support_cell=.6)
        self.assertEqual(b["status"],"not-selected")

    def test_temporal_intervals_and_crowns(self):
        from nwe_compiler.reconstruction_temporal import acquisition_epochs,newer,crown_epoch_check,control_alignment
        from shapely.geometry import box
        def epoch(a,b):return {"acquisition":{"start":a,"end":b,"evidence":"fixture"}}
        epochs=acquisition_epochs({"lidar":epoch("2015-01-01","2015-12-31"),"photogeometry":epoch("2023-01-01","2023-12-31")})
        self.assertTrue(newer(epochs,"photogeometry","lidar"))
        self.assertFalse(newer(epochs,"lidar","photogeometry"))
        self.assertFalse(newer(acquisition_epochs({"lidar":epoch("2022-01-01","2023-02-01"),"photogeometry":epoch("2023-01-01","2023-12-31")}),"photogeometry","lidar"))
        self.assertEqual(acquisition_epochs({"lidar":{"snapshot":"2015"}}),{})
        with self.assertRaises(ValueError):acquisition_epochs({"lidar":epoch("2023-01-01","2015-01-01")})
        with self.assertRaises(ValueError):acquisition_epochs({"lidar":epoch("2015","2015")})
        g=Grid(0,20,.2,100,100);base=np.full(g.shape,100.)
        crown={"geometry":mapping(box(5,5,10,10)),"height_p95_m":10.}
        def check(z,alignment={"status":"consistent"}):return crown_epoch_check(g,crown,{},z,base,epochs,alignment)
        self.assertEqual(check(base+10)["status"],"height-consistent")
        self.assertEqual(check(base)["status"],"potential-change")
        self.assertEqual(check(base+15)["status"],"potential-change")
        self.assertEqual(check(np.full(g.shape,np.nan))["status"],"unverified")
        self.assertEqual(check(base+10,{"status":"inconsistent"})["status"],"unverified")
        self.assertEqual(control_alignment(g,base,base,{"features":[]},support_m=10)["status"],"insufficient-control")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); grid=Grid(611000,6678000,.5,40,32)
            x,y=grid.xy()
            ground=np.full(grid.shape,100,dtype=np.float32)
            roof=110-.55*np.abs(y-(grid.north-8))
            for name,data in [("dtm",ground),("dom",roof),("photogeometry",roof+.03)]:
                with rasterio.open(root/(name+".tif"),"w",driver="GTiff",width=grid.width,height=grid.height,count=1,dtype="float32",crs="EPSG:25832",transform=from_origin(grid.west,grid.north,grid.cell,grid.cell)) as ds:
                    ds.write(data.astype("float32"),1)
            polygon=Polygon([(611002,6677987),(611018,6677987),(611018,6677997),(611002,6677997)])
            (root/"buildings.json").write_text(json.dumps({"type":"FeatureCollection","features":[{"type":"Feature","id":"test","geometry":mapping(polygon),"properties":{}}]}))
            files={"dtm":"dtm.tif","dom":"dom.tif","photogeometry":"photogeometry.tif","footprints":"buildings.json"}
            manifest={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":grid.__dict__,"sources":{}}
            for name,file in files.items():
                manifest["sources"][name]={"path":file,"sha256":digest(root/file),"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","dataset":name,"snapshot":"synthetic","license":"test","attribution":"fixture"}
            candidate=compile_candidate(manifest,root)
            self.assertEqual(candidate["status"],"EXPERIMENT_ONLY")
            self.assertEqual(candidate["buildings"][0]["status"],"inferred")
            self.assertEqual(candidate["buildings"][0]["shell"]["status"],"candidate")
            self.assertEqual(canonical_bytes(candidate),canonical_bytes(compile_candidate(manifest,root)))
            one=compile_candidate(manifest,root,grid_output=root/"grids1")
            two=compile_candidate(manifest,root,grid_output=root/"grids2")
            self.assertEqual(canonical_bytes(one),canonical_bytes(two))
            entry=one["grid_artifacts"]["ground_observed"]
            self.assertEqual(entry["sha256"],digest(root/"grids1"/entry["file"]))
            np.testing.assert_array_equal(np.load(root/"grids1"/entry["file"]),ground)
            with self.assertRaisesRegex(ValueError,"already exists"):
                compile_candidate(manifest,root,grid_output=root/"grids1")
            # Full pipeline: replace the photogeometry raster with a mesh
            # carrying exactly the same synthetic gable surface.
            v=np.array([[x,y,110-.55*abs(y+8)] for y in (0,-8,-16) for x in (0,20)])
            t=np.array([[0,1,2],[1,3,2],[2,3,4],[3,5,4]])
            np.savez(root/"photo.npz",vertices=v,triangles=t)
            manifest["sources"]["photogeometry"].update(path="photo.npz",sha256=digest(root/"photo.npz"),
                mesh_axes="east,north,up",mesh_units="m",mesh_origin=[611000,6678000,0])
            manifest["measure_facades"]=True
            manifest["measure_surface_evidence"]=True
            mesh_candidate=compile_candidate(manifest,root,grid_output=root/"mesh-grids")
            self.assertEqual(mesh_candidate["buildings"][0]["status"],"inferred")
            self.assertIn("photogeometry_vertical_spread",mesh_candidate["grid_artifacts"])
            self.assertIn("surface_evidence_bits",mesh_candidate["grid_artifacts"])
            self.assertIn("facade_support",mesh_candidate["buildings"][0])
            self.assertEqual(mesh_candidate["sources"]["photogeometry"]["normalization"]["covered_cells"],1280)
            self.assertEqual(glb_bytes(mesh_candidate)[:4],b"glTF")
            # Exercise actual tree attribution through the compiler, with
            # synthetic classified returns away from the footprint.
            xyz=np.array([[611000.25+i*.1,6677999.75-j*.1,100+5+k*.3]
                          for i in range(18) for j in range(22) for k in range(20)])
            np.savez(root/"trees.npz",xyz=xyz,classification=np.full(len(xyz),5,np.uint8))
            manifest["sources"]["lidar"]={"path":"trees.npz","sha256":digest(root/"trees.npz"),
                "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","dataset":"lidar",
                "snapshot":"synthetic","license":"test","attribution":"fixture"}
            manifest["profile_trees_3d"]=True
            tree_candidate=compile_candidate(manifest,root,grid_output=root/"tree-grids")
            self.assertIn("crown_labels",tree_candidate["grid_artifacts"])
            self.assertTrue(tree_candidate["tree_profiles_3d"])
            self.assertGreater(tree_candidate["tree_profiles_3d"][0]["raw_vegetation_returns"],40)
            self.assertGreater(np.count_nonzero(np.load(root/"tree-grids"/"crown_labels.npy")),0)
            manifest["hybrid_asset_fitting"]=True
            manifest["profile_trees_3d"]=False
            from shapely.geometry import box
            objects={"type":"FeatureCollection","features":[{"type":"Feature","id":"bench",
                "geometry":{"type":"Point","coordinates":[611019,6677990]},
                "properties":{"object_type":"bench","height_m":.9,"width_m":1.5,"depth_m":.5,"azimuth_deg":90}}]}
            clearance={"type":"FeatureCollection","features":[{"type":"Feature",
                "geometry":mapping(box(611000,6677984,611020,6678000)),"properties":{"role":"coverage"}}]}
            for name,data in [("objects",objects),("object_clearance",clearance)]:
                file=name+".json";(root/file).write_text(json.dumps(data))
                manifest["sources"][name]={"path":file,"sha256":digest(root/file),"horizontal_crs":"EPSG:25832",
                    "dataset":name,"snapshot":"synthetic","license":"test","attribution":"fixture"}
            hybrid=compile_candidate(manifest,root)
            self.assertTrue(hybrid["settings"]["profile_trees_3d"])
            self.assertTrue(hybrid["hybrid_assets"]["tree_fits"])
            self.assertEqual(hybrid["hybrid_assets"]["object_candidates"][0]["status"],"fit-candidate")
            self.assertEqual(hybrid["hybrid_assets"]["building_fidelity"][0]["status"],"needs-facade-evidence")
            with self.assertRaisesRegex(ValueError,"diagnostic export"): glb_bytes(hybrid)
            self.assertEqual(glb_bytes(hybrid,allow_diagnostic=True)[:4],b"glTF")
            manifest["sources"]["dom"]["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"digest mismatch"): compile_candidate(manifest,root)

if __name__=="__main__": unittest.main()
