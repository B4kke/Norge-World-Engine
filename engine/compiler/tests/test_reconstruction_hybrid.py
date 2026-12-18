import unittest
import numpy as np
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_asset_fit import tree_fit, fit_tree_assets, deform_tree
from nwe_compiler.reconstruction_asset_library import fit_library
from nwe_compiler.reconstruction_runtime_plan import tree_runtime_plan
from nwe_compiler.reconstruction_tree3d import tree_profiles
from nwe_compiler.reconstruction_roof_detail import roof_detail
from nwe_compiler.reconstruction_completion import complete_from_surface
from nwe_compiler.reconstruction_scene import glb_bytes
from nwe_compiler.reconstruction_point_facade import PointFacadeIndex
from nwe_compiler.reconstruction_object_fit import object_candidates, deform_object, building_fidelity, clearance_checker

def profile(ident=1, height=12., radius=2.):
    return {"crown_id":ident,"status":"profiled","anchor_ground_z_m":100.,"apex_xy":[10.,10.],
            "height_p98_m":height,"touches_tile_edge":False,"upper_to_middle_radius_ratio":.5,
            "stem_candidate":{"xy":[9.,10.]},
            "sections":[{"absolute_z_median_m":100+height*h,"center_offset_m":[0.,.1*i],
                         "radius_p90_m":radius*r,"principal_spread_m":[1.,.5],
                         "major_axis_azimuth_deg":a,"returns":30,"support_quadrants":4}
                        for i,(h,r,a) in enumerate(zip([.35,.55,.75,.9],[.6,1,.8,.4],[179,1,3,5]))]}

class HybridTests(unittest.TestCase):
    def test_tree_independent_dimensions_and_slope(self):
        p=profile();c={"crown_id":1,"area_m2":12}
        fit=fit_tree_assets([p],[c],lambda x,y:99.)[0]
        self.assertEqual(fit["status"],"fit-candidate")
        self.assertEqual(fit["shape_group"],"narrow-tapered")
        self.assertIsNone(fit["species"])
        self.assertEqual(fit["crown_diameter_major_m"],4)
        self.assertEqual(fit["root_ground_z_m"],99)
        v=np.array([[0,0,0],[1,0,0],[0,0,1],[0,0,0],[0,0,1],[1,0,.5],[0,1,.5]])
        part=np.array([0,0,0,1,1,1,1])
        world=deform_tree(v,part,fit)
        np.testing.assert_allclose(world[0],[9,10,99])
        np.testing.assert_allclose(world[2],world[3])
        self.assertAlmostEqual(world[4,2],112)
        self.assertAlmostEqual(np.linalg.norm(world[1,:2]-world[0,:2]),fit["trunk_radius_m"])
        order=np.array([6,0,3,5,4,1,2])
        np.testing.assert_allclose(deform_tree(v[order],part[order],fit),world[order])
        broad=fit_tree_assets([profile(2,8,3.5)],[{"crown_id":2,"area_m2":30}],lambda x,y:99.)[0]
        self.assertEqual(broad["shape_group"],"broad-crown")
        self.assertGreater(broad["crown_diameter_major_m"],fit["crown_diameter_major_m"])
        self.assertNotEqual(broad["trunk_radius_m"],fit["trunk_radius_m"])
        self.assertEqual(fit_tree_assets([p],[c],lambda x,y:None)[0]["status"],"unresolved")
        self.assertEqual(tree_fit({**p,"touches_tile_edge":True},c)["status"],"unresolved")

    def test_sparse_upper_canopy(self):
        g=Grid(0,20,.2,100,100)
        angles=np.arange(24)*2*np.pi/24
        xyz=np.column_stack((10+2*np.cos(angles),10+1.4*np.sin(angles),110+.3*np.cos(angles)))
        cls=np.full(len(xyz),5)
        crown={"crown_id":1,"area_m2":12,"apex_xy":[10,10],"touches_tile_edge":False}
        p=tree_profiles(g,xyz,cls,np.full(g.shape,100.),np.ones(g.shape,np.int32),[crown])[0]
        self.assertEqual(p["status"],"partial-profile")
        self.assertEqual(p["horizontal_crown_support"]["returns"],24)
        self.assertEqual(tree_fit(p,crown)["status"],"unresolved")
        fit=fit_tree_assets([p],[crown],lambda x,y:100.,allow_sparse=True)[0]
        self.assertEqual(fit["status"],"fit-candidate")
        self.assertEqual(fit["fit_mode"],"sparse-envelope-proxy")
        self.assertEqual(fit["shape_group"],"unknown")
        self.assertIsNone(fit["species"])
        self.assertTrue(all(s["returns"]==0 for s in fit["sections"]))
        self.assertEqual(tree_fit({**p,"touches_tile_edge":True},crown,allow_sparse=True)["status"],"unresolved")
        self.assertEqual(tree_profiles(g,xyz,np.ones(len(xyz)),np.full(g.shape,100.),np.ones(g.shape,np.int32),[crown])[0]["status"],"insufficient-3d-support")
        candidate={"schema":"nwe.multisource-reconstruction/0.1-experiment","status":"EXPERIMENT_ONLY",
                   "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","hybrid_assets":{"tree_fits":[fit]}}
        plan=tree_runtime_plan(candidate,candidate_sha256="a"*64)
        self.assertEqual(plan["fit_mode_counts"]["sparse-envelope-proxy"],1)
        self.assertEqual(plan["trees"][0]["section_authority"],fit["section_authority"])

    def test_observed_roof_detail(self):
        from shapely.geometry import box, Polygon
        g=Grid(0,20,.2,100,100);x,y=g.xy()
        footprint=box(3,3,17,17)
        surface=np.full(g.shape,110.)
        surface[(x>7)&(x<9)&(y>7)&(y<9)]+=1.1
        surface[(x>12)&(x<14)&(y>12)&(y<14)]-=.5
        surface[(x>4)&(x<5)&(y>4)&(y<5)]=np.nan
        model={"status":"inferred","kind":"flat","origin":[10,10],"z_origin":110.,"coefficients":[0.]}
        a=roof_detail(g,footprint,surface,np.full(g.shape,100.),model)
        self.assertGreater(a["triangles"],0)
        self.assertEqual({c["kind"] for c in a["residual_components"]},{"above-model","below-model"})
        self.assertAlmostEqual(max(c["max_absolute_delta_m"] for c in a["residual_components"]),1.1)
        v=np.asarray(a["mesh"]["vertices"]);t=np.asarray(a["mesh"]["triangles"])
        self.assertTrue(np.all(np.ptp(v[t,2],axis=1)<=.6))
        self.assertTrue(np.any(v[:,2]>111))
        self.assertFalse(np.any((v[:,0]>4)&(v[:,0]<5)&(v[:,1]>4)&(v[:,1]<5)))
        self.assertEqual(roof_detail(g,footprint,surface,np.full(g.shape,100.),max_triangles=1)["status"],"triangle-budget-exceeded")
        self.assertGreater(roof_detail(g,footprint,surface,np.full(g.shape,100.))["triangles"],0)

    def test_point_facade_evidence(self):
        from shapely.geometry import box
        p=box(0,0,8,6)
        u,z=np.meshgrid(np.arange(.15,8,.25),np.arange(100.3,105.8,.25))
        wall=np.column_stack((u.ravel(),np.full(u.size,-.12),z.ravel()))
        roof=np.column_stack((u.ravel(),np.full(u.size,6.01),np.full(u.size,106.)))
        result=PointFacadeIndex(np.vstack((wall,roof))).measure(p,lambda x,y:100.,lambda x,y:106.)
        observed=[r for r in result if r["status"]=="point-wall-support-candidate"]
        self.assertEqual(len(observed),1)
        self.assertGreater(observed[0]["coverage"],.55)
        self.assertAlmostEqual(observed[0]["median_offset_m"],.12)
        self.assertTrue(np.allclose(np.asarray(observed[0]["observed_points"])[:,1],-.12))
        self.assertFalse(any(r["status"]=="observed-wall-support" for r in result))
        self.assertFalse(any(r["status"]=="point-wall-support-candidate" for r in PointFacadeIndex(roof).measure(p,lambda x,y:100.,lambda x,y:106.)))

    def test_complete_complex_roof_preview(self):
        import json,struct
        from shapely.geometry import box
        from collections import Counter
        g=Grid(0,20,.2,100,100);x,y=g.xy()
        footprint=box(3,3,17,17)
        inside=(x>3)&(x<17)&(y>3)&(y<17)
        ground=100+.03*x+.02*y
        # Missing ground under the building is normal for airborne data.
        ground[inside]=np.nan
        roof=np.where(inside,110+.4*np.sin(x*.6)+.3*np.cos(y*.9),np.nan)
        a=complete_from_surface(g,footprint,roof,ground)
        self.assertEqual(a["status"],"preview-candidate",a)
        self.assertAlmostEqual(a["footprint_coverage"],1.)
        shell=a["shell"];v=np.asarray(shell["vertices"]);t=np.asarray(shell["triangles"])
        edges=Counter(tuple(sorted((int(u),int(w)))) for f in t for u,w in zip(f,np.roll(f,-1)))
        self.assertTrue(all(n==2 for n in edges.values()))
        # Original interior samples are preserved, not replaced by a roof family.
        self.assertTrue(np.any(np.all(np.isclose(v,[x[50,50],y[50,50],roof[50,50]],atol=1e-7),axis=1)))
        bad=roof.copy();bad[(x>8)&(x<12)&(y>8)&(y<12)]=np.nan
        self.assertEqual(complete_from_surface(g,footprint,bad,ground)["status"],"unresolved")
        self.assertEqual(complete_from_surface(g,footprint,roof,np.full(g.shape,np.nan))["reason"],"insufficient-perimeter-ground")
        candidate={"schema":"nwe.multisource-reconstruction/0.1-experiment","status":"EXPERIMENT_ONLY",
                   "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":g.__dict__,
                   "buildings":[{"source_id":"conflicted","status":"source-conflict","preview_completion":a}]}
        with self.assertRaisesRegex(ValueError,"no exportable"):glb_bytes(candidate)
        data=glb_bytes(candidate,completed_preview=True)
        size=struct.unpack_from("<I",data,12)[0];doc=json.loads(data[20:20+size])
        self.assertTrue(doc["extras"]["completed_preview"])
        self.assertEqual(len(doc["meshes"]),1)
        self.assertEqual(doc["meshes"][0]["extras"]["original_status"],"source-conflict")
        self.assertTrue(doc["meshes"][0]["extras"]["completion_hypothesis"])
        self.assertEqual(candidate["buildings"][0]["status"],"source-conflict")
        ready=glb_bytes(candidate,completed_preview=True,material_ready=True)
        size=struct.unpack_from("<I",ready,12)[0];d=json.loads(ready[20:20+size]);binary=ready[28+size:]
        self.assertEqual(d["extras"]["triangle_count"],doc["extras"]["triangle_count"])
        self.assertEqual(d["extras"]["material_contract"],"nwe.semantic-metric-uv/1")
        self.assertFalse(d["extras"]["textures_embedded"])
        roles=[]
        for primitive in d["meshes"][0]["primitives"]:
            role=d["materials"][primitive["material"]]["extras"]["material_role"];roles.append(role)
            uv=d["accessors"][primitive["attributes"]["TEXCOORD_0"]]
            self.assertEqual(uv["type"],"VEC2")
            self.assertEqual(uv["count"],d["accessors"][primitive["attributes"]["POSITION"]]["count"])
            view=d["bufferViews"][uv["bufferView"]]
            uv_values=np.frombuffer(binary,dtype="<f4",count=uv["count"]*2,offset=view["byteOffset"]).reshape(-1,2)
            self.assertTrue(np.isfinite(uv_values).all())
            self.assertGreater(np.ptp(uv_values[:,0]),1.)
        self.assertEqual(roles,["building.roof","building.floor","building.facade"])
        print("completed complex roof",a["source_samples"],"samples",a["roof_triangles"],"roof triangles")

    def test_ground_material_masks(self):
        from shapely.geometry import box,mapping
        from nwe_compiler.reconstruction_cover import ground_presentation_masks
        g=Grid(0,20,.2,100,100)
        features={"features":[{"geometry":mapping(box(4,4,7,7))}]}
        crowns=[{"geometry":mapping(box(11,11,14,14))}]
        h=np.zeros(g.shape);h[5:10,5:10]=3
        codes=np.full(g.shape,3);codes[:4]=-1
        rgb=np.full((3,*g.shape),120,np.uint8);valid=np.ones(g.shape,bool)
        before=rgb.copy()
        masks,report=ground_presentation_masks(g,features,crowns,h,codes,rgb=rgb,rgb_valid=valid)
        flags=masks["ground_pbr_mask_flags"];blend=masks["ground_pbr_replace_weight"]
        self.assertEqual(flags[70,27]&1,1)
        self.assertEqual(flags[35,62]&2,2)
        self.assertEqual(flags[7,7]&4,4)
        self.assertEqual(blend[70,27],1.)
        self.assertEqual(blend[90,90],0.)
        self.assertTrue((masks["ground_material_role"][:4]==0).all())
        np.testing.assert_array_equal(rgb,before)
        self.assertEqual(report["flag_counts"]["8"],0)

    def test_adaptive_foundation_and_edge(self):
        from shapely.geometry import box
        from scipy.spatial import cKDTree
        from nwe_compiler.reconstruction_completion import local_boundary_height
        g=Grid(0,20,.2,100,100);x,y=g.xy()
        footprint=box(3,3,17,17)
        inside=(x>3)&(x<17)&(y>3)&(y<17)
        ground=100+1.1*np.sin(x*.45)+.3*np.cos(y*.4)
        ground[inside]=np.nan
        roof=np.where(inside,112+.2*np.sin(x*.6),np.nan)
        self.assertEqual(complete_from_surface(g,footprint,roof,ground)["reason"],"nonplanar-or-steep-ground")
        a=complete_from_surface(g,footprint,roof,ground,adaptive_foundation=True,adaptive_roof_edges=True)
        self.assertEqual(a["status"],"preview-candidate",a.get("reason"))
        self.assertGreater(a["foundation_height_range_m"],1.)
        self.assertLessEqual(a["foundation_holdout_p90_max_m"],.35)
        vertices=np.asarray(a["shell"]["vertices"])
        self.assertGreater(np.ptp(vertices[len(vertices)//2:,2]),1.)
        missing=ground.copy();missing[(x<5)&(y>7)&(y<13)]=np.nan
        self.assertEqual(complete_from_surface(g,footprint,roof,missing,adaptive_foundation=True)["status"],"unresolved")
        # Curved supported edge and a distant unsupported query.
        xx,yy=np.meshgrid(np.arange(.1,.61,.1),np.arange(-.5,.51,.1))
        p=np.column_stack((xx.ravel(),yy.ravel()));z=110+.3*p[:,0]+1.8*p[:,1]**2
        v=local_boundary_height(np.array([0.,0.]),p,z,cKDTree(p),radius=.75,gradient_limit=2.5,residual_limit=.15)
        self.assertIsNotNone(v)
        self.assertLess(abs(v[1]-110),.15)
        self.assertIsNone(local_boundary_height(np.array([9.,9.]),p,z,cKDTree(p),radius=.75,gradient_limit=2.5,residual_limit=.15))

    def test_unclassified_canopy_hypothesis(self):
        from shapely.geometry import box,mapping
        from nwe_compiler.reconstruction_canopy_inference import infer_canopy_returns
        from nwe_compiler.reconstruction_resolution import crown_support_grid, expand_crown_labels
        from nwe_compiler.reconstruction_vegetation import individual_crowns
        g=Grid(0,30,.2,150,150)
        ground=np.full(g.shape,100.)
        x,y=np.meshgrid(np.arange(-3,3.01,.4),np.arange(-3,3.01,.4))
        r=np.hypot(x,y);keep=r<=3
        x,y,r=x[keep],y[keep],r[keep]
        crown=np.column_stack((8+x,10+y,112-.4*r**2+.8*np.sin(5*x)*np.cos(4*y)))
        plane=np.column_stack((20+x,10+y,109+.3*x+.2*y))
        covered=crown+[12,12,0]
        line=np.column_stack((np.arange(4,12,.2),np.full(40,22.),np.linspace(108,110,40)))
        p=np.vstack((crown,plane,covered,line));cls=np.ones(len(p),np.uint8)
        footprint={"type":"FeatureCollection","features":[{"type":"Feature","geometry":mapping(box(16,18,24,26))}]}
        mask,report=infer_canopy_returns(g,p,cls,ground,footprint)
        n=len(crown)
        self.assertGreater(mask[:n].sum(),n//2)
        self.assertFalse(mask[n:].any())
        self.assertEqual(report["excluded_building"],n)
        self.assertTrue((cls==1).all())
        support,v,b,_,factor=crown_support_grid(g,p,cls,ground,5,inferred_canopy_mask=mask)
        crowns,labels=individual_crowns(support,v,b,return_labels=True)
        self.assertGreater(len(crowns),0)
        profiles=tree_profiles(g,p,cls,ground,expand_crown_labels(g,labels,factor),crowns,inferred_canopy_mask=mask)
        self.assertGreater(sum(q["inferred_canopy_returns"] for q in profiles),0)
        self.assertEqual(sum(q["classified_vegetation_returns"] for q in profiles),0)
        fits=fit_tree_assets(profiles,crowns,lambda x,y:100.,allow_sparse=True)
        self.assertTrue(any(f["status"]=="fit-candidate" for f in fits),fits)
        self.assertTrue(all(f.get("canopy_return_authority")=="geometric-hypothesis" for f in fits if f["status"]=="fit-candidate"))
        self.assertFalse(np.isfinite(crown_support_grid(g,p,cls,ground,5)[1]).any())

    def test_multisource_roof_donors_and_unknown_classes(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_roof_fusion import fuse_roof_evidence,infer_roof_points,audit_fused_roof
        from nwe_compiler.reconstruction_raw_roof import RoofPointIndex
        from nwe_compiler.reconstruction_segmented_roof import segmented_roof_preview
        g=Grid(0,24,.2,120,120);x,y=g.xy()
        footprint=box(3,3,21,21)
        inside=(x>3)&(x<21)&(y>3)&(y<21)
        ground=np.full(g.shape,100.)
        exact=110+.1*x+.05*y
        photo=np.where(inside,exact,np.nan)
        photo[inside&(x>10.4)&(x<13.6)]=np.nan
        photo[60,45]=100. # A measured low surface is not a missing cell.
        dom=np.where(inside&(y>12),exact,np.nan)
        lidar=np.full(g.shape,np.nan)
        points=np.column_stack((x[inside&(y<12)&(np.indices(g.shape)[0]%3==0)&(np.indices(g.shape)[1]%3==0)],
            y[inside&(y<12)&(np.indices(g.shape)[0]%3==0)&(np.indices(g.shape)[1]%3==0)],
            exact[inside&(y<12)&(np.indices(g.shape)[0]%3==0)&(np.indices(g.shape)[1]%3==0)]))
        idx=RoofPointIndex(points)
        scales={"photogeometry":.2,"lidar":.6,"dom":.4}
        epochs={"photogeometry":{"start":"2022-01-01","end":"2022-12-31"}}
        for name in ("lidar","dom"):epochs[name]={"start":"2015-01-01","end":"2015-12-31"}
        surfaces={"photogeometry":photo,"lidar":lidar,"dom":dom}
        def run(src=surfaces,dates=epochs):
            return fuse_roof_evidence(g,footprint,ground,src,scales,dates,raw_index=idx)
        lg,mixed,base,codes,qa,sl=run()
        self.assertGreater(qa["unclassified_lidar"]["accepted_bins"],0)
        self.assertGreater(qa["donors"]["lidar"]["admitted_cells"],0,qa)
        self.assertGreater(qa["donors"]["dom"]["admitted_cells"],0,qa)
        self.assertTrue(np.any(codes==4));self.assertTrue(np.any(codes==3))
        self.assertTrue(np.all(np.isfinite(mixed[codes>0])))
        original=photo[sl]
        np.testing.assert_array_equal(mixed[np.isfinite(original)],original[np.isfinite(original)])
        self.assertTrue(np.all(~np.isfinite(original[codes>1])))
        self.assertEqual(segmented_roof_preview(g,footprint,photo,ground)["status"],"unresolved")
        result=segmented_roof_preview(lg,footprint,mixed,base,support_cell=.6)
        self.assertEqual(result["status"],"preview-candidate",result)
        self.assertEqual(audit_fused_roof(lg,mixed,codes,result)["status"],"consistent")
        corrupted=mixed.copy();corrupted[codes==4]+=.8
        qaudit=audit_fused_roof(lg,corrupted,codes,result)
        self.assertEqual(qaudit["status"],"inconsistent")
        self.assertGreater(qaudit["source_residuals"]["4"]["absolute_p90_m"],.35)
        # A larger gap remains unsupported even after compatible donors.
        broad=np.where(inside,exact,np.nan);broad[inside&(x>9)&(x<15)]=np.nan
        l,m,b,c,q,_=run({**surfaces,"photogeometry":broad})
        self.assertEqual(segmented_roof_preview(l,footprint,m,b,support_cell=.6)["status"],"unresolved")
        # An old roof 2m above the current geometry must not fill the gap.
        _,_,_,c,q,_=run({**surfaces,"dom":dom+2})
        self.assertEqual(q["donors"]["dom"]["admitted_cells"],0)
        # Overlapping donor footprints must reuse only the same anchor
        # queries, and a clearly incompatible donor cannot change the
        # chosen source or height. Existing geometry gates remain strict.
        overlap_dates={**epochs,"roof_dom_other":epochs["dom"]}
        overlap_scales={**scales,"roof_dom_other":scales["dom"]}
        _,m,_,c,q,_=fuse_roof_evidence(g,footprint,ground,{**surfaces,"roof_dom_other":dom+2},
            overlap_scales,overlap_dates,raw_index=idx,extra_roles={"roof_dom_other":"dom"})
        np.testing.assert_array_equal(m,mixed)
        np.testing.assert_array_equal(c,codes)
        self.assertEqual(q["donors"]["roof_dom_other"]["admitted_cells"],0)
        self.assertGreater(q["fit_work"]["anchor_cache_hits"],0)
        self.assertGreater(q["fit_work"]["early_anchor_rejects"],0)
        # Undated donors cannot silently enter a current roof.
        _,_,_,c,q,_=run(dates={"photogeometry":epochs["photogeometry"]})
        self.assertEqual(int((c>1).sum()),0)
        # Geometry inference is not simply an above-ground test.
        noisy=points.copy();noisy[:,2]+=np.where(np.arange(len(noisy))%2==0,2.,-2.)
        accepted,diagnostics=infer_roof_points(noisy,support_cell=.6,origin=np.array([12.,12.]))
        self.assertLess(len(accepted),len(points)//10)

    def test_native_sparse_roof_tin(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_native_roof import native_roof_support
        g=Grid(0,24,.2,120,120);x,y=g.xy();p=box(3,3,21,21)
        inside=(x>3)&(x<21)&(y>3)&(y<21)
        ground=np.full(g.shape,100.)
        # Sparse measurement grid with denser actual eave observations.
        # A smooth nonlinear roof is not restricted to one plane.
        exact=112+.3*np.sin(x*.4)+.25*np.cos(y*.5)
        rr,cc=np.indices(g.shape)
        edge=inside&((x<3.7)|(x>20.3)|(y<3.7)|(y>20.3))
        measured=inside&(((rr%2==0)&(cc%2==0))|edge)
        roof=np.where(measured,exact,np.nan)
        old=complete_from_surface(g,p,roof,ground)
        self.assertEqual(old["reason"],"insufficient-roof-coverage")
        new=complete_from_surface(g,p,roof,ground,native_support_cell=.4,adaptive_roof_edges=True)
        self.assertEqual(new["status"],"preview-candidate",new)
        self.assertLess(new["coverage"],.75)
        self.assertGreaterEqual(new["native_support"]["support_coverage"],.75)
        self.assertLess(new["native_support"]["holdout_bin_p90_m"],.35)
        from collections import Counter
        faces=new["shell"]["triangles"]
        self.assertTrue(all(v==2 for v in Counter(tuple(sorted((a,b))) for face in faces for a,b in zip(face,face[1:]+face[:1])).values()))
        # Large gap and alternating height observations must still reject.
        gap=roof.copy();gap[(x>8)&(x<16)&(y>8)&(y<16)]=np.nan
        self.assertEqual(complete_from_surface(g,p,gap,ground,native_support_cell=.4)["status"],"unresolved")
        noisy=roof+np.where((rr//2)%2==0,2.,-2.)
        self.assertEqual(complete_from_surface(g,p,noisy,ground,native_support_cell=.4)["status"],"unresolved")
        # Explicit measured low area is different from missing observations.
        low=roof.copy();low[measured&(x<6)]=100.
        self.assertEqual(complete_from_surface(g,p,low,ground,native_support_cell=.4)["status"],"unresolved")

    def test_segmented_roof_supported_missing_edge(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_segmented_roof import segmented_roof_preview
        from collections import Counter
        g=Grid(0,24,.2,120,120);x,y=g.xy()
        footprint=box(3,3,21,21)
        inside=(x>3)&(x<21)&(y>3)&(y<21)
        ground=np.full(g.shape,100.)
        # Unequal roof planes, two break lines, missing eaves. No local IDs.
        roof=np.where(inside,114-.6*np.abs(x-12)-.3*np.maximum(y-12,0),np.nan)
        roof[(x<4)&inside]=np.nan
        old=complete_from_surface(g,footprint,roof,ground,adaptive_roof_edges=True)
        self.assertEqual(old["reason"],"roof-boundary-gap")
        result=segmented_roof_preview(g,footprint,roof,ground)
        self.assertEqual(result["status"],"preview-candidate",result)
        self.assertGreaterEqual(result["hinges"],2)
        self.assertLessEqual(result["holdout_rmse_m"],.35)
        self.assertGreater(result["max_unsupported_distance_m"],.75)
        faces=result["shell"]["triangles"];edges=Counter(tuple(sorted((a,b))) for face in faces for a,b in zip(face,face[1:]+face[:1]))
        self.assertTrue(all(v==2 for v in edges.values()))
        # Large interior gap is not a supported extension.
        missing=roof.copy();missing[(x>9)&(x<15)&(y>9)&(y<15)]=np.nan
        self.assertEqual(segmented_roof_preview(g,footprint,missing,ground)["status"],"unresolved")
        # An incompatible alternating height pattern cannot be treated as a plane.
        noisy=roof+np.where(np.floor(x/.4)%2==0,2.,-2.)
        self.assertEqual(segmented_roof_preview(g,footprint,noisy,ground)["status"],"unresolved")

    def test_piecewise_roof_edge_and_gap_diagnostics(self):
        from scipy.spatial import cKDTree
        from shapely.geometry import box
        from nwe_compiler.reconstruction_completion import local_boundary_height
        xx,yy=np.meshgrid(np.arange(-.65,.66,.12),np.arange(.06,.67,.12))
        p=np.column_stack((xx.ravel(),yy.ravel()))
        z=110-1.7*np.abs(p[:,0])+.2*p[:,1]
        tree=cKDTree(p)
        q=np.array([0.,0.])
        estimate=local_boundary_height(q,p,z,tree,radius=.75,gradient_limit=2.5,residual_limit=.12,piecewise=True)
        self.assertIsNotNone(estimate)
        self.assertLess(abs(estimate[1]-110.),.12)
        self.assertLessEqual(estimate[3],.12)
        g=Grid(0,20,.2,100,100);x,y=g.xy()
        footprint=box(3,3,17,17)
        inside=(x>3)&(x<17)&(y>3)&(y<17)
        roof=np.where(inside,110.,np.nan)
        roof[(x>3)&(x<4.1)&(y>7)&(y<13)]=np.nan
        result=complete_from_surface(g,footprint,roof,np.full(g.shape,100.),adaptive_roof_edges=True)
        self.assertEqual(result["reason"],"roof-boundary-gap")
        qa=result["roof_boundary_diagnostics"]
        self.assertGreater(qa["unsupported_samples"],0)
        self.assertGreater(qa["max_distance_m"],.75)
        self.assertTrue(all(3-1e-8<=r["xy"][0]<=17+1e-8 for r in qa["unsupported_locations"]))
        self.assertTrue(all(r["nearest_observation_m"]>.75 for r in qa["unsupported_locations"]))
        self.assertNotIn("shell",result)

    def test_invalid_tree_isolation(self):
        valid=profile(1);oversized=profile(2,radius=35.775)
        crowns=[{"crown_id":1,"area_m2":12},{"crown_id":2,"area_m2":4000}]
        fits=fit_tree_assets([valid,oversized],crowns,lambda x,y:100.)
        self.assertEqual(fits[0]["status"],"fit-candidate")
        self.assertEqual(fits[1]["status"],"unresolved")
        self.assertEqual(fits[1]["reason"],"crown-diameter-outside-runtime-contract")
        self.assertAlmostEqual(fits[1]["crown_diameter_major_m"],71.55)
        # Older candidates may still contain the invalid record. Preserve
        # healthy neighbors and report the invalid ID without clamping.
        bad={**fits[0],"crown_id":2,"crown_diameter_major_m":71.55}
        candidate={"schema":"nwe.multisource-reconstruction/0.1-experiment","status":"EXPERIMENT_ONLY",
                   "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                   "hybrid_assets":{"tree_fits":[bad,fits[0]]}}
        plan=tree_runtime_plan(candidate,candidate_sha256="a"*64)
        self.assertEqual([t["crown_id"] for t in plan["trees"]],[1])
        self.assertEqual(plan["quarantined"],[{"crown_id":2,"reason":"crown-diameter-outside-runtime-contract"}])
        self.assertEqual(plan["unresolved_count"],1)
        candidate["hybrid_assets"]["tree_fits"]=[bad,{**bad}]
        with self.assertRaisesRegex(ValueError,"duplicate"):tree_runtime_plan(candidate,candidate_sha256="a"*64)

    def test_runtime_plan(self):
        p=profile();fit=fit_tree_assets([p],[{"crown_id":1,"area_m2":12}],lambda x,y:99.)[0]
        candidate={"schema":"nwe.multisource-reconstruction/0.1-experiment","status":"EXPERIMENT_ONLY",
                   "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":Grid(0,20,.2,100,100).__dict__,
                   "sources":{"lidar":{"sha256":"a"*64}},
                   "hybrid_assets":{"tree_fits":[{"crown_id":2,"status":"unresolved"},fit]}}
        plan=tree_runtime_plan(candidate,candidate_sha256="b"*64)
        self.assertEqual(plan["schema"],"nwe.tree-runtime-plan/1")
        self.assertEqual(plan["unresolved_count"],1)
        self.assertEqual(plan["source_digests"],{"lidar":"a"*64})
        self.assertEqual(plan["trees"][0]["root_ground_z_m"],99.)
        self.assertEqual(plan["trees"][0]["trunk_radius_m"],fit["trunk_radius_m"])
        self.assertNotIn("returns",plan["trees"][0]["sections"][0])
        candidate["hybrid_assets"]["tree_fits"]=[{**fit,"temporal_check":{"status":"height-consistent"}}]
        self.assertEqual(tree_runtime_plan(candidate,candidate_sha256="b"*64)["trees"][0]["temporal_check"]["status"],"height-consistent")
        candidate["hybrid_assets"]["tree_fits"]=[{**fit,"temporal_check":{"status":"potential-change"}}]
        with self.assertRaisesRegex(ValueError,"historical tree"):tree_runtime_plan(candidate,candidate_sha256="b"*64)
        candidate["hybrid_assets"]["tree_fits"]=[fit,{**fit,"height_m":50}]
        with self.assertRaisesRegex(ValueError,"duplicate"): tree_runtime_plan(candidate,candidate_sha256="b"*64)

    def test_template_library(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from nwe_compiler.reconstruction_cli import digest
        p=profile();fit=fit_tree_assets([p],[{"crown_id":1,"area_m2":12}],lambda x,y:99.)[0]
        # Two non-degenerate test triangles; not a production tree asset.
        v=np.array([[0,0,0],[.5,0,0],[0,0,1],[0,0,0],[.5,0,.5],[0,.5,1]])
        t=np.array([[0,1,2],[3,4,5]]);part=np.array([0,0,0,1,1,1])
        uv=np.array([[0,0],[1,0],[0,1]]*2,dtype=float);materials=np.array([0,1])
        candidate={"status":"EXPERIMENT_ONLY","horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                   "hybrid_assets":{"tree_fits":[fit]}}
        with TemporaryDirectory() as tmp:
            root=Path(tmp);path=root/"tree.npz"
            np.savez(path,vertices=v,triangles=t,part=part,uv=uv,face_material=materials)
            a={"asset_id":"fixture","shape_group":"narrow-tapered","license":"test","attribution":"fixture",
               "path":"tree.npz","sha256":digest(path)}
            catalog={"schema":"nwe.tree-template-library/0.1","assets":[a]}
            one=fit_library(candidate,catalog,root)[0]
            np.testing.assert_array_equal(one["triangles"],t)
            np.testing.assert_array_equal(one["uv"],uv)
            np.testing.assert_array_equal(one["face_material"],materials)
            np.testing.assert_allclose(one["vertices"],deform_tree(v,part,fit))
            self.assertRaises(ValueError,fit_library,candidate,catalog,root,max_triangles=1)
            self.assertEqual(fit_library(candidate,{**catalog,"assets":[{**a,"shape_group":"broad-crown"}]},root),[])
            self.assertRaises(ValueError,fit_library,candidate,{**catalog,"assets":[{**a,"sha256":"0"*64}]},root)

    def test_object_placement_and_building_gate(self):
        g=Grid(0,20,.2,100,100)
        feature={"type":"Feature","id":"sign","geometry":{"type":"Point","coordinates":[5,10]},
                 "properties":{"object_type":"traffic_sign","height_m":2.5,"width_m":.6,"depth_m":.1,"azimuth_deg":90}}
        source={"type":"FeatureCollection","features":[feature]}
        self.assertEqual(object_candidates(source,g,lambda x,y:100)[0]["status"],"needs-clearance")
        rec=object_candidates(source,g,lambda x,y:100,blocked=lambda x,y,r:False)[0]
        self.assertEqual(rec["status"],"fit-candidate")
        xyz=deform_object([[0,.5,1],[.5,0,0]],rec)
        np.testing.assert_allclose(xyz,[[5.05,10,102.5],[5,9.7,100]])
        rejected=object_candidates(source,g,lambda x,y:100,blocked=lambda x,y,r:True)[0]
        self.assertEqual(rejected["status"],"unresolved")
        self.assertEqual(rejected["xy"],[5,10])
        from shapely.geometry import box,mapping
        domain={"type":"FeatureCollection","features":[{"geometry":mapping(box(0,0,20,20)),"properties":{"role":"coverage"}},{"geometry":mapping(box(5.1,9,7,11)),"properties":{"role":"exclusion"}}]}
        check=clearance_checker(domain)
        self.assertTrue(check(5,10,.31))
        self.assertFalse(check(2,10,.31))
        self.assertIsNone(check(.1,10,.31))
        self.assertEqual(object_candidates(source,g,lambda x,y:100,blocked=check)[0]["status"],"unresolved")
        b={"source_id":"kiwi","status":"inferred","shell":{"status":"candidate"}}
        self.assertEqual(building_fidelity(b,landmark=True)["status"],"needs-specific-asset")
        self.assertEqual(building_fidelity(b)["status"],"needs-facade-evidence")
        b["facade_support"]=[{"status":"observed-wall-support","expected_area_m2":100,"supported_area_m2":90}]
        self.assertEqual(building_fidelity(b)["status"],"geometry-candidate")
        self.assertIn("diagnostic-only",building_fidelity(b)["render_policy"])



class StructuralRoofTests(unittest.TestCase):
    def test_sparse_plane_and_adversarial_gaps(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_structural_roof import structural_roof_preview
        p=box(0,0,12,10)
        x,y=np.meshgrid(np.arange(.1,12,.2),np.arange(.1,10,.2))
        inside=np.ones(x.shape,dtype=bool)
        ground=np.full(x.shape,100.)
        # Nominal 4 points/m² on a fine lattice, no fake filled raster.
        sparse=(np.indices(x.shape)[0]%2==0)&(np.indices(x.shape)[1]%3==0)
        z=np.where(sparse,110.+.1*x,np.nan)
        model={"status":"inferred","kind":"plane","origin":[0.,0.],"z_origin":110.,
               "coefficients":[0.,.1,0.],"holdout_rmse_m":.01,"holdout_cells":12,
               "inlier_fraction":1.}
        def run(a,m=model):
            return structural_roof_preview(x,y,inside,a,ground,p,m,support_cell=.6,ground_at=lambda a,b:100.)
        result=run(z)
        self.assertEqual(result["status"],"preview-candidate",result)
        self.assertLess(result["fine_occupancy"],.2)
        self.assertEqual(result["shell"]["status"],"candidate")
        hole=np.where((x>3)&(x<8)&(y>2)&(y<8),np.nan,z)
        self.assertEqual(run(hole)["reason"],"structural-interior-gap")
        low=np.where(np.isfinite(z)&(x<3),100.,z)
        self.assertEqual(run(low)["reason"],"insufficient-or-incompatible-roof-observations")
        self.assertEqual(run(z,{**model,"holdout_rmse_m":.5})["reason"],"no-validated-structural-model")
        self.assertEqual(run(z,{**model,"z_origin":111.})["reason"],"structural-observation-disagreement")



class NativePhotoRoofTests(unittest.TestCase):
    def test_native_fit_and_no_large_gap(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_structural_roof import native_photo_roof_preview
        p=box(0,0,16,12)
        x,y=np.meshgrid(np.arange(.1,16,.2),np.arange(.1,12,.2))
        inside=np.ones(x.shape,bool);ground=np.full(x.shape,100.)
        # Original sample coordinates differ from the occupied raster centres.
        xx,yy=np.meshgrid(np.arange(.26,16,.5),np.arange(.28,12,.5))
        raw=np.column_stack((xx.ravel(),yy.ravel(),(110.+.1*xx+.08*yy).ravel()))
        z=np.full(x.shape,np.nan)
        z[np.floor(raw[:,1]/.2).astype(int),np.floor(raw[:,0]/.2).astype(int)]=raw[:,2]
        def run(points=raw,surface=z):
            return native_photo_roof_preview(x,y,inside,surface,ground,p,points,
                support_cell=.6,ground_at=lambda a,b:100.)
        result=run()
        self.assertEqual(result["status"],"preview-candidate",result)
        self.assertEqual(result["support_basis"],"native-photo-xyz-not-classified-roof")
        self.assertLess(result["native_fit"]["holdout_rmse_m"],.05)
        self.assertLess(result["fine_occupancy"],.2)
        self.assertEqual(result["shell"]["status"],"candidate")
        keep=~((raw[:,0]>4)&(raw[:,0]<12)&(raw[:,1]>3)&(raw[:,1]<9))
        self.assertEqual(run(raw[keep])["status"],"unresolved")
        self.assertEqual(run(surface=np.where(np.isfinite(z),z+1.,z))["reason"],
                         "native-photo-raster-disagreement")
        self.assertEqual(run(surface=np.where(np.isfinite(z)&(x<4),100.,z))["reason"],
                         "insufficient-or-incompatible-roof-observations")



class CompletedFacadeTests(unittest.TestCase):
    def test_final_shell_height_and_point_support(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_roof import closed_building_shell
        from nwe_compiler.reconstruction_completed_facade import ShellHeightSampler,completed_facade_evidence
        import copy
        footprint=box(0,0,8,6)
        roof=[[[0,0,106],[8,0,108],[8,6,108]],[[0,0,106],[8,6,108],[0,6,106]]]
        shell=closed_building_shell(roof,lambda x,y:100.+.05*x)
        self.assertEqual(shell["status"],"candidate")
        before=copy.deepcopy(shell)
        sampler=ShellHeightSampler(shell)
        self.assertAlmostEqual(sampler.roof_at(4,0),107.)
        self.assertAlmostEqual(sampler.ground_at(4,0),100.2)
        self.assertEqual(sampler.heights(-.01,3),(None,None))
        u,z=np.meshgrid(np.arange(.15,8,.2),np.arange(100.6,105.7,.2))
        wall=np.column_stack((u.ravel(),np.full(u.size,-.12),z.ravel()))
        record={"status":"source-conflict","preview_completion":{"status":"preview-candidate","method":"final-fallback","source":"photogeometry","shell":shell}}
        evidence=completed_facade_evidence(record,footprint,point_index=PointFacadeIndex(wall))
        self.assertEqual(evidence["status"],"measured")
        self.assertEqual(evidence["shell_method"],"final-fallback")
        self.assertEqual(evidence["supported_edge_count"],1)
        self.assertEqual(evidence["unresolved_height_edge_count"],0)
        self.assertTrue(all("observed_points" not in e for e in evidence["edges"]))
        self.assertEqual(shell,before)
        self.assertEqual(completed_facade_evidence({"status":"historical-roof-withheld"},footprint)["status"],"withheld")
        self.assertEqual(completed_facade_evidence({"status":"unresolved"},footprint)["reason"],"no-closed-shell")


class RoofBoundaryDiagnosticTests(unittest.TestCase):
    def test_boundary_and_positive_residual_are_not_geometry(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_raw_roof import RoofPointIndex
        from nwe_compiler.reconstruction_roof_boundary import boundary_diagnostic
        footprint=box(0,0,8,6)
        grid=Grid(-2,8,.2,60,50)
        ground=np.full(grid.shape,100.)
        x,y=np.meshgrid(np.arange(-.5,8.6,.5),np.arange(-.5,6.6,.5))
        points=np.column_stack((x.ravel(),y.ravel(),(110.+.1*x).ravel()))
        points=np.vstack((points,[[3.,3.,112.],[3.1,3.1,112.]]))
        model={"status":"inferred","kind":"plane","origin":[0,0],"z_origin":110.,"coefficients":[0,.1,0.]}
        result=boundary_diagnostic(RoofPointIndex(points),grid,ground,footprint,
            support_cell=.6,neighbours=[box(8,0,9,6)],existing_model=model)
        self.assertGreater(result["exterior_elevated_points"],0)
        self.assertGreater(result["exterior_points_in_other_footprints"],0)
        self.assertGreater(result["exterior_model_consistent_points"],0)
        self.assertEqual(result["interior_positive_residual_over_0_5m"],2)
        self.assertNotIn("shell",result)
        self.assertEqual(footprint.bounds,(0.,0.,8.,6.))
        self.assertTrue(np.all(ground==100.))

    def test_bad_optional_facade_sampler_does_not_stop_other_buildings(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_completed_facade import completed_facade_evidence
        from nwe_compiler.reconstruction_roof import closed_building_shell
        bad={"status":"candidate","roof_triangle_count":1,
             "vertices":[[0,0,106],[5,0,106],[10,0,106],[0,0,100],[5,0,100],[10,0,100]],
             "triangles":[[0,1,2],[5,4,3]]}
        good=closed_building_shell([[[0,0,106],[8,0,106],[8,6,106]],[[0,0,106],[8,6,106],[0,6,106]]],lambda x,y:100.)
        p=box(0,0,8,6)
        index=PointFacadeIndex(np.array([[0.,0.,103.]]))
        records=[{"status":"inferred","shell":shell} for shell in (bad,good)]
        results=[completed_facade_evidence(r,p,point_index=index) for r in records]
        self.assertEqual(results[0]["reason"],"shell-height-sampler-invalid")
        self.assertEqual(results[1]["status"],"measured")
        self.assertEqual([r["shell"]["status"] for r in records],["candidate","candidate"])


class RoofConstructionTests(unittest.TestCase):
    def test_supported_strip_preserves_shell_and_rejects_neighbour(self):
        import copy
        from shapely.geometry import box
        from nwe_compiler.reconstruction_roof import closed_building_shell
        from nwe_compiler.reconstruction_roof_construction import roof_edge_strips
        footprint=box(0,0,6,4)
        shell=closed_building_shell([[[0,0,106],[6,0,106.6],[6,4,106.6]],[[0,0,106],[6,4,106.6],[0,4,106]]],lambda x,y:100.)
        before=copy.deepcopy(shell)
        x,y=np.meshgrid(np.arange(.1,6,.2),[-.1,-.35,-.45,-.55,-.70,-.85,-.95])
        raw=np.column_stack((x.ravel(),y.ravel(),(106.+.1*x).ravel()))
        result=roof_edge_strips(shell,footprint,raw,support_cell=.5)
        self.assertEqual(result["status"],"candidate",result)
        self.assertEqual(len(result["edges"]),1)
        self.assertEqual(len(result["geometry"]["triangles"]),2)
        self.assertEqual(shell,before)
        self.assertEqual(roof_edge_strips(shell,footprint,raw,support_cell=.5,neighbours=[box(0,-1,6,-.1)])["status"],"unresolved")
        bad=raw.copy();bad[:,2]+=2
        self.assertEqual(roof_edge_strips(shell,footprint,bad,support_cell=.5)["status"],"unresolved")
        sparse=raw[raw[:,0]<2.]
        self.assertEqual(roof_edge_strips(shell,footprint,sparse,support_cell=.5)["status"],"unresolved")

    def test_boundary_assisted_fit_does_not_bypass_interior_gap(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_raw_roof import RoofPointIndex
        from nwe_compiler.reconstruction_roof_construction import recover_boundary_roof
        p=box(0,0,8,6);g=Grid(0,6,.2,40,30);x,y=g.xy()
        ground=np.full(g.shape,100.)
        mask=(x<2)&(np.indices(x.shape)[0]%2==0)
        z=np.where(mask,106.,np.nan)
        raw=np.column_stack((x[mask],y[mask],z[mask]))
        model={"status":"inferred","kind":"flat","origin":[0.,0.],"z_origin":106.,"coefficients":[0.],"holdout_rmse_m":.01,"holdout_cells":10,"inlier_fraction":1.}
        r=recover_boundary_roof({"expanded_model":model},RoofPointIndex(raw),g,ground,p,x,y,np.ones(g.shape,bool),z,ground,support_cell=.5,ground_at=lambda a,b:100.)
        self.assertEqual(r["reason"],"structural-interior-gap")


class RoofUpstandTests(unittest.TestCase):
    def test_native_positive_returns_hidden_by_median_are_measured(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_roof_upstands import propose_details
        p=box(0,0,8,6);origin=np.array([0.,0.]);cell=.25
        x,y=np.meshgrid(np.arange(.125,8,.25),np.arange(.125,6,.25))
        roof=np.column_stack((x.ravel(),y.ravel(),np.full(x.size,106.)))
        # One elevated return amid three main-roof returns per occupied bin.
        # No median component should be fabricated from this sparse evidence.
        high=roof[(roof[:,0]>=3)&(roof[:,0]<4)&(roof[:,1]>=2)&(roof[:,1]<3)].copy()
        high[:,2]=108.
        raw=np.concatenate([roof,roof,roof,high])
        d={}
        base=lambda a,b:106.
        self.assertEqual(propose_details(raw,p,base,origin,cell,diagnostics=d),[])
        self.assertEqual(propose_details(raw,p,base,origin,cell),[])
        self.assertEqual(d["raw_positive_points"],16)
        self.assertEqual(d["raw_positive_bins"],16)
        self.assertEqual(d["median_positive_bins"],0)
        self.assertEqual(d["positive_bins_lost_to_median"],16)
        self.assertEqual(d["proposed_components"],0)
        # Wide, consistently elevated geometry is rejected for size, not
        # mistaken for a chimney or blamed on median masking.
        wide=roof.copy()
        wide[(wide[:,0]>=2)&(wide[:,0]<6)&(wide[:,1]>=2)&(wide[:,1]<4),2]=108.
        d={}
        self.assertEqual(propose_details(wide,p,base,origin,cell,diagnostics=d),[])
        self.assertEqual(d["rejected_components"],{"component-size":1})
        self.assertEqual(d["positive_bins_lost_to_median"],0)

    def test_compound_holdout_and_geometry(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_roof import closed_building_shell
        from nwe_compiler.reconstruction_roof_upstands import propose_details,validate_compound,detail_geometry
        p=box(0,0,12,10);origin=np.array([6.,5.]);cell=.25
        x,y=np.meshgrid(np.arange(.125,12,.25),np.arange(.125,10,.25))
        raised=(x>=4)&(x<5.5)&(y>=4)&(y<5.5)
        z=np.where(raised,108.,106.)
        raw=np.column_stack((x.ravel(),y.ravel(),z.ravel()))
        keys=np.floor((raw[:,:2]-origin)/cell).astype(int)
        test=(keys[:,0]+3*keys[:,1])%5==0
        base=lambda a,b:106.
        details=propose_details(raw[~test],p,base,origin,cell)
        self.assertEqual(len(details),1,details)
        self.assertIsNotNone(validate_compound(raw[test],base,details,origin,cell))
        wrong=raw[test].copy();wrong[(wrong[:,0]>=4)&(wrong[:,0]<5.5)&(wrong[:,1]>=4)&(wrong[:,1]<5.5),2]+=1.
        self.assertIsNone(validate_compound(wrong,base,details,origin,cell))
        shell=closed_building_shell([[[0,0,106],[12,0,106],[12,10,106]],[[0,0,106],[12,10,106],[0,10,106]]],lambda a,b:100.)
        geo=detail_geometry(shell,details)
        self.assertEqual(len(geo["triangles"]),10)
        self.assertEqual(len(geo["vertices"]),8)
        # Wide raised annex is not a compact upstand.
        wide=raw.copy();wide[:,2]=np.where((wide[:,0]>=3)&(wide[:,0]<8)&(wide[:,1]>=3)&(wide[:,1]<7),108.,106.)
        self.assertEqual(propose_details(wide[~test],p,base,origin,cell),[])
        # No geometry without a positive return cluster.
        clean=raw.copy();clean[:,2]=106.
        self.assertEqual(propose_details(clean[~test],p,base,origin,cell),[])

    def test_compound_recovery_integration(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_roof_upstands import compact_upstand_preview
        p=box(0,0,8,6);g=Grid(0,6,.25,32,24);x,y=g.xy()
        ground=np.full(g.shape,100.)
        # Compact 1x1 m detail: larger holes must still fail main-roof support.
        z=np.where((x>=3)&(x<4)&(y>=2)&(y<3),109.5,106.)
        raw=np.column_stack((x.ravel(),y.ravel(),z.ravel()))
        r=compact_upstand_preview(x,y,np.ones(g.shape,bool),z,ground,p,raw,support_cell=.25,ground_at=lambda a,b:100.)
        self.assertEqual(r["status"],"preview-candidate",r)
        self.assertEqual(r["shell"]["status"],"candidate")
        self.assertEqual(r["details"]["status"],"candidate")
        self.assertLessEqual(r["detail_holdout"]["all_rmse_m"],.35)
        from nwe_compiler.reconstruction_roof import fit_roof
        self.assertNotEqual(fit_roof(raw,p,cell=.25)["status"],"inferred")
        from nwe_compiler.reconstruction_roof_upstands import validate_compound
        self.assertIsNone(validate_compound(np.empty((0,3)),lambda a,b:106.,[],np.array([4.,3.]),.25))


class OrientedRoofUpstandTests(unittest.TestCase):
    def test_rotated_component_membership_and_sloped_attachment(self):
        from shapely.geometry import Polygon
        from nwe_compiler.reconstruction_roof import closed_building_shell
        from nwe_compiler.reconstruction_roof_upstands import (
            propose_oriented_details,detail_membership,detail_geometry,validate_compound)
        theta=np.deg2rad(33.);u=np.array([np.cos(theta),np.sin(theta)])
        basis=np.column_stack((u,[-u[1],u[0]]));origin=np.array([600000.,6660000.])
        def world(q):return np.asarray(q)@basis.T+origin
        corners=world([[-5,-4],[5,-4],[5,4],[-5,4]])
        p=Polygon(corners)
        def base(a,b):return 106.+.2*((np.array([a,b])-origin)@basis)[0]
        # Dense synthetic returns permit rotated bins; this is not a claim
        # that the real 4 pts/m² campaign resolves these details.
        x,y=np.meshgrid(np.arange(-4.95,5,.1),np.arange(-3.95,4,.1))
        xy=world(np.column_stack((x.ravel(),y.ravel())))
        raised=(x.ravel()>=-.75)&(x.ravel()<.75)&(y.ravel()>=-.5)&(y.ravel()<.5)
        z=np.where(raised,108.,106.+.2*x.ravel())
        raw=np.column_stack((xy,z));cell=.25
        keys=np.floor((xy-origin)/cell+1e-9).astype(np.int64)
        holdout=(keys[:,0]+3*keys[:,1])%5==0
        details=propose_oriented_details(raw[~holdout],p,base,cell)
        self.assertEqual(len(details),1,details)
        self.assertEqual(details[0]["proposal_frame"],"footprint-aligned")
        self.assertEqual(detail_membership(world([[0,0],[2,2]]),details).tolist(),[0,-1])
        self.assertIsNotNone(validate_compound(raw[holdout],base,details,origin,cell))
        roof=np.column_stack((corners,[base(*q) for q in corners])).tolist()
        shell=closed_building_shell([[roof[i] for i in (0,1,2)],[roof[i] for i in (0,2,3)]],lambda a,b:100.)
        geo=detail_geometry(shell,details)
        self.assertIsNotNone(geo)
        self.assertEqual(len(geo["triangles"]),10)
        np.testing.assert_allclose([v[2] for v in geo["vertices"][:4]],[base(*v[:2]) for v in geo["vertices"][:4]],atol=1e-5)
        wrong=raw[holdout].copy()
        wrong[detail_membership(wrong[:,:2],details)>=0,2]+=1.
        self.assertIsNone(validate_compound(wrong,base,details,origin,cell))


class PiecewiseRoofAttachmentTests(unittest.TestCase):
    def test_ridge_and_valley_attachment_and_clearance(self):
        from collections import Counter
        from nwe_compiler.reconstruction_roof import closed_building_shell
        from nwe_compiler.reconstruction_roof_upstands import detail_geometry
        from nwe_compiler.reconstruction_roof_attachment import piecewise_upstand_geometry
        import copy
        def roof(ridge):
            a,b,c,d=[0,0,106],[4,0,ridge],[4,6,ridge],[0,6,106]
            e,f=[8,0,106],[8,6,106]
            return closed_building_shell([[a,b,c],[a,c,d],[b,e,f],[b,f,c]],lambda x,y:100.)
        for ridge in (108.,104.):
            shell=roof(ridge);before=copy.deepcopy(shell)
            details=[{"bounds_xy_m":[3.,2.,5.,4.],"top_z_m":110.}]
            self.assertIsNone(detail_geometry(shell,details))
            geo=piecewise_upstand_geometry(shell,details)
            self.assertIsNotNone(geo)
            self.assertEqual(shell,before)
            v=np.asarray(geo["vertices"]);t=np.asarray(geo["triangles"])
            n=(len(v)-1)//2
            self.assertGreater(n,4)
            np.testing.assert_allclose(v[:n,2],106.+(ridge-106.)*(1.-abs(v[:n,0]-4.)/4))
            self.assertTrue(np.any(np.isclose(v[:n,0],4.)))
            self.assertTrue(np.all(v[n:,2]==110.))
            counts=Counter(tuple(sorted((int(a),int(b)))) for tri in t for a,b in zip(tri,np.roll(tri,-1)))
            boundary={e for e,cnt in counts.items() if cnt==1}
            self.assertEqual(boundary,{tuple(sorted((i,(i+1)%n))) for i in range(n)})
            self.assertTrue(all(cnt in (1,2) for cnt in counts.values()))
        self.assertIsNone(piecewise_upstand_geometry(roof(108.),[{"bounds_xy_m":[3.,2.,5.,4.],"top_z_m":108.2}]))
        self.assertIsNone(piecewise_upstand_geometry(roof(108.),[{"bounds_xy_m":[-1.,2.,1.,4.],"top_z_m":110.}]))

    def test_existing_shell_ridge_upstand_recovery(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_roof import closed_building_shell
        from nwe_compiler.reconstruction_roof_upstands import existing_shell_upstands
        p=box(0,0,8,6)
        a,b,c,d=[0,0,106],[4,0,108],[4,6,108],[0,6,106]
        e,f=[8,0,106],[8,6,106]
        shell=closed_building_shell([[a,b,c],[a,c,d],[b,e,f],[b,f,c]],lambda x,y:100.)
        x,y=np.meshgrid(np.arange(.125,8,.25),np.arange(.125,6,.25))
        z=106.+2.*(1.-abs(x-4.)/4.)
        raised=(x>=3.5)&(x<4.5)&(y>=2)&(y<3.5)
        raw=np.column_stack((x.ravel(),y.ravel(),np.where(raised,110.,z).ravel()))
        old=existing_shell_upstands(shell,p,raw,support_cell=.25)
        self.assertEqual(old["reason"],"detail-base-not-planar-or-supported",old)
        new=existing_shell_upstands(shell,p,raw,support_cell=.25,piecewise=True)
        self.assertEqual(new["status"],"candidate",new)
        self.assertEqual(new["attachment"],"piecewise-roof")
        self.assertLessEqual(new["validation"]["all_rmse_m"],.35)

class SecondaryRoofTests(unittest.TestCase):
    def test_control_context_expands_without_reselecting_core(self):
        from nwe_compiler.reconstruction_release_building_probe import expand_control_window
        release=(0.,0.,1000.,1000.)
        original=(188.,388.,412.,612.)
        self.assertEqual(expand_control_window(original,release,12),original)
        self.assertEqual(expand_control_window(original,release,40),(160.,360.,440.,640.))
        self.assertEqual(expand_control_window((0.,0.,212.,212.),release,40),(0.,0.,240.,240.))
        for bad in (11,81,40.5,float("nan")):
            with self.assertRaises(ValueError):expand_control_window(original,release,bad)

    def test_rank_only_strictly_older_donors(self):
        from nwe_compiler.reconstruction_secondary_roof import rank_secondary_donors, donor_epoch_rejection
        anchor={"start":"2022-06-01","end":"2022-08-01"}
        older={"start":"2015-01-01","end":"2015-12-31"}
        touching={"start":"2022-01-01","end":"2022-06-01"}
        epochs={"photogeometry":anchor,"same":anchor,"older":older,"touching":touching,
                "newer":{"start":"2023-01-01","end":"2023-12-31"}}
        choices=[(.1,"same","dtm1","lidar1"),(.2,"newer","dtm2","lidar2"),
                 (.3,"unknown","dtm3","lidar3"),(.4,"touching","dtm4","lidar4"),
                 (1.,"older","dtm5","lidar5")]
        self.assertEqual(rank_secondary_donors(choices,epochs),choices[-1])
        self.assertEqual(rank_secondary_donors(list(reversed(choices)),epochs),choices[-1])
        self.assertIsNone(rank_secondary_donors(choices[:-1],epochs))
        self.assertEqual(donor_epoch_rejection(epochs,"same"),"donor-epoch-not-strictly-older")
        self.assertEqual(donor_epoch_rejection(epochs,"touching"),"donor-epoch-not-strictly-older")
        self.assertEqual(donor_epoch_rejection(epochs,"unknown"),"unknown-or-newer-donor-epoch")

    def test_independent_secondary_roof_and_current_photo_vetoes(self):
        from shapely.geometry import box
        from shapely import contains_xy
        from nwe_compiler.reconstruction_secondary_roof import secondary_roof_preview
        g=Grid(0,12,.25,48,48);x,y=g.xy();p=box(2,2,10,10)
        inside=contains_xy(p,x,y)
        ground=np.full(g.shape,100.)
        donor=np.where(inside,106.,np.nan)
        # Sparse but distributed current observations, never passed to fit.
        observed=inside&(np.indices(g.shape)[0]%2==0)&(np.indices(g.shape)[1]%2==0)
        photo=np.where(observed,106.,np.nan)
        raw=np.column_stack((x[observed],y[observed],photo[observed]))
        older={"start":"2015-01-01","end":"2015-12-31"}
        newer={"start":"2022-01-01","end":"2022-12-31"}
        kwargs=dict(photo_scale=.5,donor_scale=.5,lidar_scale=.5,
                    epochs={"photogeometry":newer,"roof_dom_secondary":older},
                    donor_name="roof_dom_secondary",ground_control={"status":"consistent"})
        def check(photo=photo,raw=raw,dtm=ground,lidar=raw,**overrides):
            return secondary_roof_preview(g,p,ground,photo,donor,dtm,raw,lidar,**{**kwargs,**overrides})
        a=check()
        self.assertEqual(a["status"],"preview-candidate",a)
        self.assertEqual(a["source_residual_audit"]["authority"],"photo-not-used-for-donor-fit")
        self.assertLess(a["photo_validation"]["native_returns"]["rmse_m"],1e-5)
        self.assertEqual(check(dtm=ground+.5)["reason"],"secondary-ground-disagreement")
        self.assertEqual(check(ground_control={"status":"insufficient-control"})["reason"],"unverified-photo-ground-alignment")
        shifted=raw.copy();shifted[:,2]+=2.
        self.assertEqual(check(photo=photo+2.,raw=shifted)["reason"],"current-photo-model-disagreement")
        self.assertEqual(check(lidar=shifted)["reason"],"secondary-lidar-model-disagreement")
        offset_raw=raw.copy();offset_raw[:,2]+=.24
        calibration={"status":"validated-offset","photo_minus_ground_m":.24}
        corrected=check(photo=photo+.24,raw=offset_raw,ground_control={"status":"inconsistent"},
                        vertical_calibration=calibration)
        self.assertEqual(corrected["status"],"preview-candidate",corrected)
        self.assertAlmostEqual(offset_raw[0,2],raw[0,2]+.24)
        self.assertEqual(check(photo=photo+2.,raw=shifted,ground_control={"status":"inconsistent"},
                               vertical_calibration=calibration)["reason"],"current-photo-model-disagreement")
        self.assertEqual(check(photo=photo+.24,raw=offset_raw,ground_control={"status":"inconsistent"},
                               vertical_calibration={"status":"unresolved"})["reason"],"unverified-local-vertical-calibration")
        self.assertEqual(check(photo=np.where(observed,100.,np.nan))["reason"],"current-photo-nonroof-veto")
        subset=raw[raw[:,0]<4.]
        self.assertEqual(check(raw=subset)["reason"],"insufficient-current-photo-spatial-support")
        self.assertEqual(check(epochs={"photogeometry":older,"roof_dom_secondary":newer})["reason"],"unknown-or-newer-donor-epoch")
        self.assertEqual(check(epochs={"photogeometry":older,"roof_dom_secondary":older})["reason"],"donor-epoch-not-strictly-older")
        np.testing.assert_array_equal(ground,np.full(g.shape,100.))
        self.assertEqual(check(lidar=np.empty((0,3)))["secondary_lidar"]["status"],"insufficient-support-not-corroborated")

    def test_ground_only_vertical_calibration(self):
        from scipy.spatial import cKDTree
        from nwe_compiler.reconstruction_spatial_control import SpatialGroundControl
        control=SpatialGroundControl.__new__(SpatialGroundControl)
        control.support_m=1.;control.block_m=5.
        control.report={"authority":"test-control"}
        control.blocks=[(np.array([5*i+2.5,5*j+2.5]),np.full(12,.24))
                        for i in range(-3,3) for j in range(-3,3)]
        control.tree=cKDTree([p for p,_ in control.blocks])
        result=control.vertical_calibration_at(0,0)
        self.assertEqual(result["status"],"validated-offset",result)
        self.assertAlmostEqual(result["photo_minus_ground_m"],.24)
        control.blocks=[(p,np.full(12,.24 if p[0]>=0 else -.24)) for p,_ in control.blocks]
        self.assertNotEqual(control.vertical_calibration_at(0,0)["status"],"validated-offset")
        control.blocks=[(p,np.full(12,.8)) for p,_ in control.blocks]
        self.assertEqual(control.vertical_calibration_at(0,0)["reason"],"translation-outside-experiment-budget")

    def test_native_segmented_roof_with_full_dense_evidence(self):
        from shapely.geometry import box
        from shapely import contains_xy
        from nwe_compiler.reconstruction_segmented_roof import segmented_roof_preview
        g=Grid(0,14,.25,56,56);x,y=g.xy();p=box(2,2,12,12)
        inside=contains_xy(p,x,y);ground=np.full(g.shape,100.)
        surface=np.where(inside,106.+.1*x+.05*y,np.nan)
        xx,yy=np.meshgrid(np.arange(2.025,12,.05),np.arange(2.025,12,.05))
        raw=np.column_stack((xx.ravel(),yy.ravel(),(106.+.1*xx+.05*yy).ravel()))
        raw=np.repeat(raw,2,axis=0)
        self.assertGreater(len(raw),50_000)
        a=segmented_roof_preview(g,p,surface,ground,support_cell=.5,native_xyz=raw)
        self.assertEqual(a["status"],"preview-candidate",a)
        self.assertEqual(a["native_samples"],len(raw))
        self.assertLess(a["native_bin_residual_p90_m"],.05)
        self.assertEqual(segmented_roof_preview(g,p,surface+1.,ground,support_cell=.5,native_xyz=raw)["reason"],
                         "native-segmented-observation-disagreement")
        self.assertEqual(segmented_roof_preview(g,p,np.where(inside&(x<5),100.,surface),ground,
                         support_cell=.5,native_xyz=raw)["reason"],"native-segmented-nonroof-veto")

    def test_local_native_tin_independent_fold_and_nonroof_veto(self):
        from shapely.geometry import box
        from shapely import contains_xy
        from nwe_compiler.reconstruction_local_roof import local_native_roof_preview
        g=Grid(0,12,.2,60,60);x,y=g.xy();p=box(2,2,10,10)
        inside=contains_xy(p,x,y);ground=np.full(g.shape,100.)
        def height(a,b):return 106.+.16*np.sin(a*1.3)+.12*np.cos(b*1.1)
        z=np.where(inside,height(x,y),np.nan)
        xx,yy=np.meshgrid(np.arange(2.05,10,.1),np.arange(2.05,10,.1))
        raw=np.column_stack((xx.ravel(),yy.ravel(),height(xx,yy).ravel()))
        def run(r=raw,s=z):
            return local_native_roof_preview(g,p,s,ground,r,support_cell=.4,ground_at=lambda a,b:100.)
        result=run()
        self.assertEqual(result["status"],"preview-candidate",result)
        self.assertEqual(result["shell"]["status"],"candidate")
        self.assertLess(result["holdout"]["rmse_m"],.35)
        self.assertEqual(run(s=np.where(inside&(x<4),100.,z))["reason"],"local-tin-nonroof-or-insufficient-observations")
        hole=raw[~((raw[:,0]>4)&(raw[:,0]<8)&(raw[:,1]>4)&(raw[:,1]<8))]
        self.assertEqual(run(r=hole)["status"],"unresolved")
        self.assertEqual(run(s=z+1.)["reason"],"local-tin-native-or-raster-disagreement")
        # A missing perimeter remains a real veto even if the interior
        # holdout no longer removes perimeter evidence artificially.
        edge_hole=raw[~((raw[:,0]<3.0)&(raw[:,1]>4)&(raw[:,1]<8))]
        self.assertEqual(run(r=edge_hole)["reason"],"local-tin-observed-boundary-gap")

    def test_adaptive_edge_height_local_hinge_and_conflict(self):
        from scipy.spatial import cKDTree
        from nwe_compiler.reconstruction_local_roof import adaptive_edge_height
        x,y=np.meshgrid(np.arange(.12,1.21,.18),np.arange(-1.08,1.09,.18))
        p=np.column_stack((x.ravel(),y.ravel()));q=np.array([0.,0.])
        normal=np.array([np.cos(np.pi/6),np.sin(np.pi/6)])
        h=108.+.2*p[:,0]-.15*p[:,1]-1.3*np.maximum(p@normal-.4,0.)
        value,report=adaptive_edge_height(q,p,h,cKDTree(p),cell=.24)
        self.assertIsNotNone(value,report)
        self.assertLess(abs(value-108.),.15)
        self.assertLessEqual(report["holdout"]["p90_m"],.35)
        # A height discontinuity/noisy alternating surface cannot be rescued
        # by fitting one of its modes and ignoring the original points.
        corrupt=h+np.where((np.indices(x.shape).sum(axis=0).ravel()%2)==0,2.,-2.)
        value,report=adaptive_edge_height(q,p,corrupt,cKDTree(p),cell=.24)
        self.assertIsNone(value,report)
        far=p+np.array([3.,0.])
        self.assertIsNone(adaptive_edge_height(q,far,h,cKDTree(far),cell=.24)[0])

    def test_two_sided_edge_and_neighbour_exclusion(self):
        from shapely.geometry import box
        from nwe_compiler.reconstruction_local_roof import two_sided_edge_height,exterior_roof_observations
        from nwe_compiler.reconstruction_raw_roof import RoofPointIndex
        x,y=np.meshgrid(np.arange(.12,1.,.18),np.arange(-.9,1.,.18))
        p=np.column_stack((x.ravel(),y.ravel()))
        ext=p.copy();ext[:,0]*=-1
        def z(q):return 108.+.2*q[:,0]+.1*q[:,1]
        e=np.column_stack((ext,z(ext)))
        value,report=two_sided_edge_height(np.zeros(2),p,z(p),e,cell=.24)
        self.assertIsNotNone(value,report)
        self.assertAlmostEqual(value,108.,places=5)
        wrong=e.copy();wrong[:,2]+=2.
        self.assertIsNone(two_sided_edge_height(np.zeros(2),p,z(p),wrong,cell=.24)[0])
        # Conflict far from the actual edge cannot invalidate its fit.
        far=np.array([[8.,8.]])
        self.assertIsNotNone(two_sided_edge_height(np.zeros(2),p,z(p),e,cell=.24,conflict_xy=far)[0])
        near=np.array([[-.2,.1],[8.,8.]])
        value,report=two_sided_edge_height(np.zeros(2),p,z(p),e,cell=.24,conflict_xy=near)
        self.assertIsNone(value)
        self.assertEqual(report["reason"],"two-sided-local-mixed-height")
        g=Grid(0,10,.2,50,50);ground=np.full(g.shape,100.)
        geom=box(3,3,7,7);other=box(7.1,3,8,7)
        raw=np.array([[2.5,4,108],[7.4,4,108],[3.5,4,108],[2.5,5,100]])
        out=exterior_roof_observations(RoofPointIndex(raw),g,ground,geom,[other])
        self.assertEqual(out.tolist(),[[2.5,4.,108.]])

    def test_focused_variant_contract_and_regression_gate(self):
        from nwe_compiler.reconstruction_release_building_probe import variant_plan,compare_focused
        from copy import deepcopy
        all_variants,selected=variant_plan(first_variant="M",last_variant="N")
        self.assertEqual(all_variants,tuple("ABCDEFGHIJKLMN"))
        self.assertEqual(selected,("M","N"))
        self.assertEqual(variant_plan(recovery=True)[0],variant_plan(recovery=True)[1])
        for first,last in (("N","N"),("A","N"),("M","K")):
            with self.assertRaises(ValueError):variant_plan(first_variant=first,last_variant=last)
        old={"ground_grid_sha256":{"ground":"x"},"buildings":[
            {"source_id":"a","exported":True,"exported_shell_sha256":"s","construction_geometry_sha256":{"edge":"e"}},
            {"source_id":"b","exported":False}]}
        new=deepcopy(old)
        new["buildings"][1].update(exported=True,exported_shell_sha256="t",construction_geometry_sha256={})
        self.assertEqual(compare_focused(old,new,{"a","b"}),["b"])
        for field,value in (("exported",False),("exported_shell_sha256","changed"),("construction_geometry_sha256",{})):
            bad=deepcopy(new);bad["buildings"][0][field]=value
            with self.assertRaises(ValueError):compare_focused(old,bad,{"a","b"})
        bad=deepcopy(new);bad["ground_grid_sha256"]["ground"]="changed"
        with self.assertRaises(ValueError):compare_focused(old,bad,{"a","b"})

    def test_record_additions_separately_from_identity(self):
        from nwe_compiler.reconstruction_release_building_probe import compare_focused, record_comparison
        from copy import deepcopy
        before = {"ground_grid_sha256":"g", "buildings":[{"source_id":"a","exported":True,
            "exported_shell_sha256":"s","construction_geometry_sha256":{"edge":"e"}}]}
        after = deepcopy(before)
        sample = {"variants":{"G":before, "H":after}}
        record_comparison(sample, "G", "H", {"a"})
        self.assertTrue(sample["H_previous_detail_geometry_identical"])
        roles = after["buildings"][0]["construction_geometry_sha256"]
        roles["chimney"] = "x"
        with self.assertRaises(ValueError):
            compare_focused(before, after, {"a"})
        record_comparison(sample, "G", "H", {"a"})
        self.assertFalse(sample["H_previous_detail_geometry_identical"])
        self.assertEqual(sample["H_added_detail_roles"], {"a":["chimney"]})
        roles["edge"] = "modified"
        with self.assertRaises(ValueError):
            record_comparison(sample, "G", "H", {"a"})

    def test_donor_provenance_must_be_separate_artifact(self):
        from nwe_compiler.reconstruction_secondary_roof import donor_provenance_independent
        photo={"dataset":"survey-a","snapshot":"photo-a","sha256":"a"*64}
        self.assertFalse(donor_provenance_independent(photo,{**photo,"snapshot":"dom-a"}))
        self.assertFalse(donor_provenance_independent(photo,{**photo,"sha256":"b"*64}))
        self.assertFalse(donor_provenance_independent(photo,{**photo,"dataset":"survey-b"}))
        self.assertFalse(donor_provenance_independent(photo,{"dataset":"survey-b","snapshot":"dom-b","sha256":""}))
        distinct={"dataset":"survey-b","snapshot":"dom-b","sha256":"b"*64}
        self.assertTrue(donor_provenance_independent(photo,distinct))


if __name__=="__main__": unittest.main()
