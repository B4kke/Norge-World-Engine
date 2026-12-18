"""Replay phase 51 and extend exact measured faces along local planes."""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
from shapely.geometry import shape
from shapely.affinity import translate
from shapely import polygons,area,intersection
from ramstad_review import read_evidence
from photo_surface_patches import read_ply,svg_preview
from photo_first_surface import write_ply
from roof_edge_growth import grow,face_mask

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser()
    for k in ('evidence','photo-first','patches','phase51','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    photo=json.loads((a.photo_first/'report.json').read_text())
    patches=json.loads((a.patches/'report.json').read_text())
    old_report=json.loads((a.phase51/'report.json').read_text())
    if any(x['archive_sha256']!=prior['archive_sha256'] for x in (photo,patches,old_report)):raise ValueError('archive mismatch')
    if any(x['osm_sha256']!=prior['osm']['raw_sha256'] or x['canonical_geometry_modified'] for x in (photo,patches)):raise ValueError('source mismatch')
    if old_report['geometry_admitted']:raise ValueError('unexpected prior authority')
    origin=np.array(photo['origin_xyz_epsg25832_nn2000'])
    if any(not np.array_equal(origin,x['origin_xyz_epsg25832_nn2000']) for x in (patches,old_report)):raise ValueError('origin mismatch')
    raw,_=read_ply(a.photo_first/'photo-2022-original-returns.ply',np.zeros(3))
    if len(raw)!=photo['mesh']['raw_returns']:raise ValueError('point count mismatch')
    patch_rows={r['source_id']:r for r in patches['buildings']}
    old_rows={r['source_id']:r for r in old_report['buildings']}
    if set(patch_rows)!=set(features) or set(old_rows)!={i for i in features if not records[i]['exported']}:raise ValueError('ownership mismatch')
    a.output.mkdir(parents=True,exist_ok=True);rows=[]
    for ident,r in sorted(old_rows.items()):
        name=ident.rsplit(':',1)[-1]
        poly=translate(shape(features[ident]['geometry']),xoff=-origin[0],yoff=-origin[1])
        path=a.patches/patch_rows[ident]['ply'];old_path=a.phase51/(name+'-combined-open.ply')
        if digest(path)!=patch_rows[ident]['ply_sha256'] or digest(old_path)!=r['ply_sha256']:raise ValueError('mesh hash mismatch')
        v,t=read_ply(path,np.zeros(3));ov,ot=read_ply(old_path,np.zeros(3));old=face_mask(v,t,ov,ot)
        if int(old.sum())!=r['combined_faces']:raise ValueError('prior face count mismatch')
        mask,stats=grow(raw,v,t,poly,old)
        if not mask[old].all():raise ValueError('prior face loss')
        sel=t[mask];used=np.unique(sel.ravel());remap=np.full(len(v),-1,int);remap[used]=np.arange(len(used))
        out=a.output/(name+'-edge-supported-open.ply');write_ply(out,v[used],remap[sel],np.zeros(3))
        (a.output/(name+'-before.svg')).write_text(svg_preview(v,t[old],poly,oblique=True))
        (a.output/(name+'-after.svg')).write_text(svg_preview(v,sel,poly,oblique=True))
        coverage=float(area(intersection(polygons(v[sel,:2]),poly)).sum()/poly.area)
        row={'source_id':ident,'prior_faces':int(old.sum()),'combined_faces':int(mask.sum()),'combined_projected_coverage':coverage,'no_prior_faces_lost':True,'ply_sha256':digest(out),**stats}
        rows.append(row);print('EDGE_GROWTH',json.dumps(row,allow_nan=False),flush=True)
    report={'authority':'observed-surface-only-not-surveyed-roof','geometry_admitted':False,'origin_xyz_epsg25832_nn2000':origin.tolist(),'archive_sha256':prior['archive_sha256'],'osm_sha256':prior['osm']['raw_sha256'],'buildings':rows,'seconds':time.perf_counter()-start}
    (a.output/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('EDGE_GROWTH_SUMMARY',json.dumps({'seconds':report['seconds'],'prior_faces':sum(r['prior_faces'] for r in rows),'added_faces':sum(r['added_faces'] for r in rows),'combined_faces':sum(r['combined_faces'] for r in rows),'edge_added_faces':sum(r['edge_added_faces'] for r in rows),'no_loss':all(r['no_prior_faces_lost'] for r in rows)}),flush=True)
if __name__=='__main__':main()
