"""Offline reducer for already acquired, provider-checksummed Poly Haven glTF assets."""
from pathlib import Path
from collections import defaultdict
from io import BytesIO
import hashlib,json,struct,sys
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
from PIL import Image
SRC,OUT,FINAL=map(Path,sys.argv[1:4])
OUT.mkdir(parents=True,exist_ok=True); FINAL.mkdir(parents=True,exist_ok=True)
DT={5125:'<u4',5123:'<u2',5121:'u1',5126:'<f4'}
TYPES={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def digest(p,algorithm):
 h=hashlib.new(algorithm)
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def image_data(path,alpha=None,norm=False):
 img=Image.open(path).convert('RGB')
 img.thumbnail((768,768),Image.Resampling.LANCZOS)
 out=BytesIO()
 if alpha:
  mask=Image.open(alpha).convert('L').resize(img.size,Image.Resampling.LANCZOS)
  img.putalpha(mask)
  img.save(out,format='PNG',optimize=True)
  return ('image/png',out.getvalue())
 img.save(out,format='JPEG',quality=89 if not norm else 86,optimize=True)
 return ('image/jpeg',out.getvalue())
def glb(write_to,prims,mats,images):
 binary=bytearray()
 views=[]; access=[]
 def bv(data,target=None):
  while len(binary)%4:binary.append(0)
  i=len(views);v={'buffer':0,'byteOffset':len(binary),'byteLength':len(data)}
  if target:v['target']=target
  views.append(v);binary.extend(data)
  return i
 def accessor(a,ctype,key,target):
  view=bv(a.tobytes(),target)
  metadata={'bufferView':view,'count':a.shape[0],'componentType':ctype,'type':key}
  if key=='VEC3' and target==34962:
   metadata['min']=a.min(axis=0).tolist();metadata['max']=a.max(axis=0).tolist()
  access.append(metadata);return len(access)-1
 out=[]
 for pv,n,uv,faces,mi in prims:
  a={key:accessor(arr,5126,dim,34962) for key,arr,dim in [('POSITION',pv,'VEC3'),('NORMAL',n,'VEC3'),('TEXCOORD_0',uv,'VEC2')]}
  out.append({'mode':4,'attributes':a,'indices':accessor(faces.flatten(),5125,'SCALAR',34963),'material':mi})
 bitmaps=[{'mimeType':mime,'bufferView':bv(data)} for mime,data in images]
 while len(binary)%4:binary.append(0)
 model={'asset':{'version':'2.0','generator':'NWE Poly Haven source-preserving reduction', 'copyright':'Poly Haven assets: CC0-1.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],
 'meshes':[{'primitives':out}],'materials':mats,'images':bitmaps,'textures':[{'source':i,'sampler':0} for i in range(len(bitmaps))],
 'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}],'buffers':[{'byteLength':len(binary)}],'bufferViews':views,'accessors':access}
 encoded=json.dumps(model,separators=(',',':')).encode()
 encoded+=b' '*((-len(encoded))%4)
 with write_to.open('wb') as f:
  f.write(struct.pack('<III',0x46546c67,2,28+len(encoded)+len(binary)))
  f.write(struct.pack('<I4s',len(encoded),b'JSON'));f.write(encoded)
  f.write(struct.pack('<I4s',len(binary),b'BIN\0'));f.write(binary)
def reduce_tree(name,node,leaf_mat,alpha_filename):
 reviewed=json.loads((SRC/(name+'.json')).read_text())['gltf']['1k']['gltf']
 assert (SRC/(name+'.gltf')).stat().st_size==reviewed['size']
 assert digest(SRC/(name+'.gltf'),'md5')==reviewed['md5']
 needed={name+'.bin'}
 j=json.loads((SRC/(name+'.gltf')).read_text())
 buf=np.memmap(SRC/(name+'.bin'),dtype=np.uint8)
 def data(i):
  a=j['accessors'][i];view=j['bufferViews'][a['bufferView']]
  dim=TYPES[a['type']]; d=np.dtype(DT[a['componentType']])
  return np.ndarray((a['count'],dim),dtype=d,buffer=buf,offset=view.get('byteOffset',0)+a.get('byteOffset',0),strides=(view.get('byteStride',dim*d.itemsize),d.itemsize))
 def texture_info(info):
  t=j['textures'][info['index']]; uri=j['images'][t['source']]['uri']
  assert uri in reviewed['include']
  needed.add(uri)
  return SRC/uri
 primitives=j['meshes'][node]['primitives']
 total_min=np.array([np.inf]*3);total_max=-total_min
 for p in primitives:
  a=j['accessors'][p['attributes']['POSITION']]
  total_min=np.minimum(total_min,a['min']);total_max=np.maximum(total_max,a['max'])
 # Keep the observed trunk base as the local pivot, never use a canopy center.
 trunk=next(p for p in primitives if 'trunk' in j['materials'][p['material']]['name'])
 trunk_pos=data(trunk['attributes']['POSITION'])
 bottom=trunk_pos[trunk_pos[:,1]<total_min[1]+.23]
 base=np.array([np.median(bottom[:,0]),total_min[1],np.median(bottom[:,2])],dtype=np.float32)
 height=np.float32(total_max[1]-total_min[1])
 reduced={'near':[],'mid':[]}; mats=[]; images=[]
 for p in primitives:
  attrs=p['attributes']; old=j['materials'][p['material']]
  pos=data(attrs['POSITION']); normals=data(attrs['NORMAL'])
  faces=data(p['indices']).reshape(-1,3).astype(np.int32)
  color_info=old['pbrMetallicRoughness']['baseColorTexture']
  uvcoord='TEXCOORD_'+str(color_info.get('texCoord',0))
  uv=data(attrs[uvcoord]) if uvcoord in attrs else pos[:,[0,1]]*.42
  trs=color_info.get('extensions',{}).get('KHR_texture_transform',{})
  uv=(uv*np.array(trs.get('scale',[1,1]))+np.array(trs.get('offset',[0,0]))).astype('<f4')
  leaf=p['material']==leaf_mat
  color_path=texture_info(color_info)
  assert color_path.is_file()
  col_idx=len(images); images.append(image_data(color_path,SRC/alpha_filename if leaf else None))
  mat={'name':old['name'],'doubleSided':True,'pbrMetallicRoughness':{'baseColorTexture':{'index':col_idx},'metallicFactor':0,'roughnessFactor':.87}}
  if leaf:
   mat['alphaMode']='MASK';mat['alphaCutoff']=.24
  else:
   normal_idx=len(images); images.append(image_data(texture_info(old['normalTexture']),norm=True))
   mat['normalTexture']={'index':normal_idx,'scale':.65}
  mi=len(mats);mats.append(mat)
  if not leaf:
   for tier in reduced:reduced[tier].append((np.ascontiguousarray((pos-base)/height,dtype='<f4'),np.ascontiguousarray(normals,dtype='<f4'),uv,faces.astype('<u4'),mi))
   continue
  row=faces[:,[0,0]].ravel();col=faces[:,1:].ravel()
  ncomp,label=connected_components(sp.csr_matrix((np.ones(len(row),dtype=np.int8),(row,col)),shape=(len(pos),len(pos))),directed=False)
  ids=label[faces[:,0]]
  num=np.bincount(ids,minlength=ncomp)
  lower=np.full((ncomp,3),np.inf,dtype=np.float32);upper=-lower
  np.minimum.at(lower,label,pos);np.maximum.at(upper,label,pos)
  centers=(lower+upper)/2;span=upper-lower
  # Prioritise substantial intact sprays; stratify across the original crown volume.
  area=span[:,0]*span[:,1]+span[:,0]*span[:,2]+span[:,1]*span[:,2]
  for tier,cap,step,inflate in [('near',136000,.27,3.3),('mid',55000,.44,4.3)]:
   rng=np.random.default_rng(927)
   vox=defaultdict(list)
   for i in np.where((num>1)&(area>1e-7))[0]:
    key=tuple(np.floor(centers[i]/(step*height/5)).astype(int))
    score=float(area[i]**.72)*(0.35+rng.random())/(float(num[i])**.33)
    vox[key].append((score,i))
   for k in vox:vox[k].sort(reverse=True)
   keep=np.zeros(ncomp,dtype=bool);used=0
   for level in range(45):
    round_=[bucket[level] for bucket in vox.values() if len(bucket)>level]
    round_.sort(reverse=True)
    if not round_:break
    for _,i in round_:
     if used+num[i]<=cap:keep[i]=True;used+=int(num[i])
    if used>cap*.98:break
   chosen=faces[keep[ids]]
   vertices,inverse=np.unique(chosen.flatten(),return_inverse=True)
   mid=centers[label[vertices]]
   xyz=(mid+(pos[vertices]-mid)*inflate-base)/height
   reduced[tier].append((np.ascontiguousarray(xyz,dtype='<f4'),np.ascontiguousarray(normals[vertices],dtype='<f4'),
     np.ascontiguousarray(uv[vertices],dtype='<f4'),inverse.reshape(-1,3).astype('<u4'),mi))
   print(name,tier,'complete foliage components',int(keep.sum()),'triangles',used,flush=True)
 for f in needed:
  info=reviewed['include'][f]
  assert (SRC/f).stat().st_size==info['size'] and digest(SRC/f,'md5')==info['md5'],f
 alpha_key='leaves_alpha' if name=='tree_small_02' else 'twig_alpha'
 alpha=json.loads((SRC/(name+'.json')).read_text())[alpha_key]['1k']['jpg']
 assert digest(SRC/alpha_filename,'md5')==alpha['md5']
 for tier,parts in reduced.items():glb(OUT/f'{name}-{tier}.glb',parts,mats,images)
 return {'page':'https://polyhaven.com/a/'+name,'license':'CC0-1.0','source_gltf':reviewed['url'],'source_gltf_sha256':digest(SRC/(name+'.gltf'),'sha256'),'source_bin_sha256':digest(SRC/(name+'.bin'),'sha256')}
report={
 'tree_small_02':reduce_tree('tree_small_02',0,1,'tree_small_02_leaves_alpha.jpg'),
 'fir_tree_01':reduce_tree('fir_tree_01',2,2,'fir_tree_01_twig_alpha.jpg'),
}
(FINAL/'sources.json').write_text(json.dumps(report,indent=2)+'\n')
