import * as T from 'three/webgpu';

// Each study GLB has world-aligned boxes baked into the mesh. Recover the
// actual plane of a window from its horizontal extents and the nearest wall.
// The outside direction cannot be inferred from triangle winding alone.
function elevation(g,ring){
  const pos=g.attributes.position;
  g.computeBoundingBox();
  const {x,y,z}=g.boundingBox.getCenter(new T.Vector3());
  const h=g.boundingBox.max.y-g.boundingBox.min.y;
  let best=Infinity,nx,nz;
  for(let i=0;i<ring.length;i++){
    const [a,,b]=ring[i],[c,,d]=ring[(i+1)%ring.length],l=Math.hypot(c-a,d-b);
    if(l<.1)continue;
    const t=T.MathUtils.clamp(((x-a)*(c-a)+(z-b)*(d-b))/(l*l),0,1);
    const dist=Math.hypot(x-a-t*(c-a),z-b-t*(d-b));
    if(dist>=best)continue;
    best=dist;
    nx=(d-b)/l;nz=(a-c)/l;
    if(nx*(x-a)+nz*(z-b)<0){nx=-nx;nz=-nz;}
  }
  if(!Number.isFinite(best))return;
  let w=0,depth=0;
  for(let i=0;i<pos.count;i++){
    const a=pos.getX(i)-x,b=pos.getZ(i)-z;
    w=Math.max(w,Math.abs(a*nz-b*nx)*2);
    depth=Math.max(depth,Math.abs(a*nx+b*nz)*2);
  }
  if(w<.25||depth>.22||h<.3)return;
  return {x,y,z,w,h,nx,nz,depth};
}

export async function mapFromFile(checked,file,digest,srgb=true){
  const bytes=await checked(file,digest);
  const url=URL.createObjectURL(new Blob([bytes],{type:'image/jpeg'}));
  try{
    const tex=await new T.TextureLoader().loadAsync(url);
    tex.anisotropy=4;
    if(srgb)tex.colorSpace=T.SRGBColorSpace;
    return tex;
  }finally{URL.revokeObjectURL(url);}
}

function field(mesh,material,scene){
  mesh.computeVertexNormals();
  const surface=new T.Mesh(mesh,material);
  surface.receiveShadow=true;
  scene.add(surface);
}

// Rooms are small offline Blender renders rather than transparent panes
// looking through to a solid red backing. The same atlas serves all blocks.
export async function frontage(scene,beam,checked,ground){
  const map=await mapFromFile(checked,'/assets/frontage/interiors.jpg','ac52102e3b732aa34cf27622b3fb7df84a7c44c11d69b02e5ae70ef22cff02d7');
  const positions=[],uv=[],colors=[],indices=[];
  function panel(x,y,z,w,h,nx,nz,shop=false){
    const n=positions.length/3;
    const seed=Math.abs(Math.sin(x*73.01+z*38.19+y*18.3)*179);
    const slot=shop?Math.floor(seed)%4:4+Math.floor(seed)%12;
    const tint=(shop?.81:.65)*(.48+.52*(seed%1));
    for(const [u,v] of [[0,0],[1,0],[1,1],[0,1]]){
      positions.push(x+nz*w*(u-.5),y+h*(v-.5),z-nx*w*(u-.5));
      uv.push((slot%4+.025+u*.95)/4,(Math.floor(slot/4)+.02+v*.96)/4);
      colors.push(tint*.82,tint*.95,tint);
    }
    indices.push(n,n+1,n+2,n,n+2,n+3);
  }
  function dress(node,g,ring,isTorg,isYouthSchool){
    const name=node.name;
    const shop=name.startsWith('Shopfront_glass');
    const door=name.startsWith('Entrance_door_glass');
    const balcony=name.startsWith('Balcony_rail');
    if(!(name.startsWith('Window_')||shop||door||balcony))return;
    if(balcony){
      // A horizontal rail is parallel to its balcony slab, but more than
      // a metre away from the footprint. Use the long box axis directly.
      const p=g.attributes.position;
      g.computeBoundingBox();
      const {x,y,z}=g.boundingBox.getCenter(new T.Vector3());
      const high=g.boundingBox.max.y,h=(high-y)*2;
      let angle=0,w=0;
      for(let j=0;j<p.count;j++){
        const dx=p.getX(j)-p.getX(0),dz=p.getZ(j)-p.getZ(0);
        if(Math.hypot(dx,dz)>w){w=Math.hypot(dx,dz);angle=Math.atan2(-dz,dx);}
      }
      beam(x,high,z,w+.08,.057,.067,angle,0x454946);
      const bays=Math.max(2,Math.round(w/1.32));
      for(let j=0;j<=bays;j++){
        const t=w*(j/bays-.5);
        beam(x+t*Math.cos(angle),y,z-t*Math.sin(angle),.044,h,.05,angle,0x484a48);
      }
      return;
    }
    const p=elevation(g,ring);
    if(!p)return;
    const {x,y,z,w,h,nx,nz,depth}=p;
    const yaw=Math.atan2(nx,nz),edge=depth/2+.014;
    const at=(u,d)=>[x+nz*u+nx*d,z-nx*u+nz*d];
    const box=(u,v,d,W,H,D,c)=>{
      const [a,b]=at(u,d);
      beam(a,y+v,b,W,H,D,yaw,c);
    };
    if(isYouthSchool&&name.startsWith('Window_')){
      const span=w+.855;
      box(0,.39,edge+.009,span,2.01,.068,0x242522);
      panel(x+nx*(edge+.052),y+.39,z+nz*(edge+.052),span-.115,1.91,nx,nz);
      const blind=.65+1.1*(.5+.5*Math.cos(x*.51+z*.32));
      box(0,1.36-blind/2,edge+.075,span-.105,blind,.056,0x67655d);
      box(0,1.36-blind,edge+.106,span-.09,.045,.073,0x27292a);
      box(0,1.41,edge+.09,span,.101,.19,0x343538);
      return;
    }
    const trim=door||shop||isTorg?0x323a3c:0xc5c6bf;
    const count=shop?Math.max(1,Math.round(w/2.7)):1;
    for(let j=0;j<count;j++){
      const [a,b]=at(w*((j+.5)/count-.5),edge);
      panel(a,y,b,w/count,h,nx,nz,shop||door);
    }
    for(const s of [-1,1]){
      box(s*w*.5,0,edge+.012,.065,h+.095,.086,trim);
      box(0,s*h*.5,edge+.012,w+.085,.069,.083,trim);
    }
    if(shop){
      box(0,h*.27,edge+.021,w,.073,.089,trim);
      for(let j=1;j<count;j++)box(w*(j/count-.5),0,edge+.018,.079,h,.105,trim);
    }else if(!door){
      if(w>1.1)box(w*.16,0,edge+.02,.044,h,.04,trim);
      box(0,-h*.5-.055,edge+.046,w+.16,.049,.211,0x72797a);
    }
  }
  function finish(){
    if(!indices.length)return;
    const geom=new T.BufferGeometry();
    geom.setAttribute('position',new T.Float32BufferAttribute(positions,3));
    geom.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
    geom.setAttribute('color',new T.Float32BufferAttribute(colors,3));
    geom.setIndex(indices);
    const glass=new T.MeshPhysicalMaterial({map,vertexColors:true,color:0x788994,metalness:.15,
      emissiveMap:map,emissive:0x383534,roughness:.13,clearcoat:.83,clearcoatRoughness:.085,envMapIntensity:2.25});
    field(geom,glass,scene);
  }
  return {dress,finish,panel,map};
}

// Remap the study solids with metre-scale UVs. The brick reference is a
// three-metre scan. The cement-board joints use the local horizontal axis.
export function facadeFinish(g,material,f,brick,ground,profile){
  const retail=['osm:way:617695502','osm:way:617695491','osm:way:617688594'].includes(f.source_id);
  const surface=material.name;
  const panel={facade_red:0xc16155,facade_yellow:0xcb9941,facade_gray:0x9c9fa1,facade_gable:0xd2cec5,facade_street:profile?.wall??0x706b66}[surface];
  if(!(panel||surface==='brick'))return;
  const masonry=retail||surface==='brick';
  const {position:p,normal}=g.attributes;
  const uv=new Float32Array(p.count*2),colors=new Float32Array(p.count*3);
  const paint=new T.Color(masonry?(f.source_id==='osm:way:617695491'?0xc27657:
    ['dom:plane:7','osm:way:591392897','osm:way:591392895'].includes(f.source_id)?0x9a7861:0x995742):panel);
  for(let i=0;i<p.count;i++){
    const x=p.getX(i),z=p.getZ(i),y=p.getY(i);
    const u=x*normal.getZ(i)-z*normal.getX(i);
    uv[i*2]=u/3;uv[i*2+1]=y/3;
    const shade=.54+.46*T.MathUtils.smoothstep(y-ground(x,z),.01,1.43);
    paint.clone().multiplyScalar(shade).toArray(colors,i*3);
  }
  g.setAttribute('uv',new T.BufferAttribute(uv,2));
  g.setAttribute('color',new T.BufferAttribute(colors,3));
  material.color.setHex(0xffffff);
  material.vertexColors=true;
  material.roughness=masonry?.89:.68;
  material.map=masonry?brick.diffuse:brick.panel;
  material.normalMap=masonry?brick.normal:null;
  if(masonry){
    // The measured brick albedo already includes its kiln colour.
    material.color.setRGB(2.95,3.88,4.23);
    material.normalScale.setScalar(.68);
  }
}

export async function cladding(checked){
  const [diffuse,normal]=await Promise.all([
    mapFromFile(checked,'/assets/landmarks/brick_wall_001_diffuse_1k.jpg','6a1233ec0186703de830354d89f122991e61e67fb67e0846c7eaf6c5aefea902'),
    mapFromFile(checked,'/assets/landmarks/brick_wall_001_nor_gl_1k.jpg','8afbe3919308b168a6b7235fe7b930f670cfffa1a34de39ee790d55c9d7bda09',false)
  ]);
  const size=512;
  const data=new Uint8Array(size*size*4);
  let seed=5038;
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){
    const i=(y*size+x)*4;
    const value=221+random()*20+Math.cos(x*.09817)*6;
    const line=x%256<2||y%128<2;
    const wear=y%128>118?(y%128-118)*2:0;
    const v=line?74:y%128===2?255:value-wear;
    data.set([v,v,v,255],i);
  }
  const panel=new T.DataTexture(data,size,size);
  panel.generateMipmaps=true;
  panel.magFilter=T.LinearFilter;panel.minFilter=T.LinearMipmapLinearFilter;
  panel.needsUpdate=true;
  for(const tex of [panel,diffuse,normal])tex.wrapS=tex.wrapT=T.RepeatWrapping;
  return {diffuse,normal,panel};
}
