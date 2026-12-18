import {inspector} from './inspector-ui.mjs';
import {visibleIndices,validRanges} from './inspection.mjs';
import './debugger.css';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {review} from './fkb-review.mjs';
import {assertSha256} from './integrity.mjs';
import {sampleAxis} from './terrain-view.mjs';

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const narrow = matchMedia('(max-width:650px)');
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const compact = narrow.matches || matchMedia('(pointer:coarse)').matches;
const progress = value => { $('progress').textContent = value; };
const request = async (base,name) => {
  const response = await fetch(new URL(name, base));
  if (!response.ok) throw Error(name + ': HTTP ' + response.status);
  return response;
};
const checked = async (base,name,sha) => assertSha256(await (await request(base,name)).arrayBuffer(),sha,name);
const normalize = id => id.replace(/[^a-z0-9]/gi,'');
const labelSite = id => ({pr91:'Ramstad',asvegen159:'Åsvegen'})[id] ?? id;

async function load(base, label) {
  progress('Leser manifest · ' + label);
  const m = await (await request(base,'manifest.json')).json();
  progress('Henter terreng og bygg · ' + label);
  const [raw, model] = await Promise.all([checked(base,'terrain.bin',m.terrainSha),checked(base,'buildings.glb',m.buildingsSha)]);
  progress('Bygger 3D-visningen · ' + label);
  await new Promise(resolve => requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  const [oe,on,oh] = m.origin, [w,s,e,north] = m.bounds;
  const center = [(e+w)/2,(s+north)/2], cx = center[0]-oe, cz = on-center[1], half = m.width*m.stride/2;
  const d = new Float32Array(raw);
  if (d.length !== m.width ** 2) throw Error('Terrengstørrelsen stemmer ikke.');
  const axis = sampleAxis(m.width, compact ? 257 : 769), count = axis.length;
  const span = (m.width-1)*m.stride;
  const geo = new T.PlaneGeometry(span,span,count-1,count-1);
  const vertices = geo.attributes.position;
  const colors = new Float32Array(count*count*3);
  const color = new T.Color();
  const valid = new Uint8Array(count*count);
  for(let row=0;row<count;row++) for(let col=0;col<count;col++){
    const i=row*count+col, h=d[axis[row]*m.width+axis[col]];
    valid[i] = Number.isFinite(h);
    vertices.setXYZ(i,cx-span/2+axis[col]*m.stride,valid[i]?h-oh:0,cz-span/2+axis[row]*m.stride);
    if(valid[i]) color.setHSL(.22+(h-190)*.00033,.24,Math.max(.22,Math.min(.52,.37+(h-205)*.0012)));
    else color.setHex(0x526d76);
    color.toArray(colors,i*3);
  }
  if(valid.includes(0)){
    const a=geo.index.array;
    let size=0;
    for(let i=0;i<a.length;i+=3) if(valid[a[i]]&&valid[a[i+1]]&&valid[a[i+2]]) {
      a[size++]=a[i];a[size++]=a[i+1];a[size++]=a[i+2];
    }
    geo.setIndex(new T.BufferAttribute(a.slice(0,size),1));
  }
  geo.setAttribute('color',new T.BufferAttribute(colors,3));
  geo.computeVertexNormals();
  const terrain=new T.Mesh(geo,new T.MeshStandardMaterial({vertexColors:true,roughness:1}));
  const {scene:buildings} = await new GLTFLoader().parseAsync(model,'');
  const byMesh = new Map(m.buildings.map(b=>[normalize(b.id),b]));
  const siteBoxes = new Map(),objects=new Map();
  buildings.updateMatrixWorld(true);
  buildings.traverse(o=>{
    if(!o.isMesh) return;
    for(const material of (Array.isArray(o.material)?o.material:[o.material])){
      if(!material.roughnessMap){material.metalness=0;material.roughness=.94;}
      for(const map of [material.map,material.normalMap,material.roughnessMap]){
        if(map)map.anisotropy=4;
      }
    }
    for(let group=o;group&&group!==buildings;group=group.parent){
      const item=byMesh.get(normalize(group.name));
      if(!item) continue;
      const box=siteBoxes.get(item.site)??new T.Box3();
      box.expandByObject(o);siteBoxes.set(item.site,box);
      o.userData.debugId=item.id;
      if(!objects.has(item.id))objects.set(item.id,{item,box:new T.Box3(),meshes:[]});
      const record=objects.get(item.id);
      record.box.expandByObject(o);
      record.meshes.push({object:o,geometry:o.geometry,full:o.geometry.index});
      break;
    }
  });
  const scene=new T.Scene();scene.background=new T.Color(0xa4bfc8);scene.fog=new T.FogExp2(0xa4bfc8,.00019);
  scene.add(terrain,buildings,new T.HemisphereLight(0xeaf5ff,0xa49a86,2.0),new T.AmbientLight(0xffffff,.45));
  const sun=new T.DirectionalLight(0xffe2b9,2.5);sun.position.set(-700,1000,300);scene.add(sun);
  const lines=[],h=(x,z)=>{
    const r=Math.max(0,Math.min(m.width-1,Math.floor((z-cz+half)/m.stride)));
    const c=Math.max(0,Math.min(m.width-1,Math.floor((x-cx+half)/m.stride)));
    return d[r*m.width+c]-oh+.75;
  };
  for(let line=-half;line<=half;line+=250) for(const flip of [false,true]) for(let a=-half,step=Math.max(10,half/300);a<half;a+=step){
    const end=Math.min(a+step,half),x=cx+(flip?a:line),z=cz+(flip?line:a),X=cx+(flip?end:line),Z=cz+(flip?line:end);
    const y=h(x,z),Y=h(X,Z);
    if(Number.isFinite(y)&&Number.isFinite(Y)) lines.push(x,y,z,X,Y,Z);
  }
  const gg=new T.BufferGeometry();gg.setAttribute('position',new T.Float32BufferAttribute(lines,3));
  const grid=new T.LineSegments(gg,new T.LineBasicMaterial({color:0xe4e7bc,transparent:true,opacity:.82}));
  grid.visible=false;scene.add(grid);
  return {m,scene,terrain,objects,grid,buildings,siteBoxes,center,cx,cz,half,label,triangles:geo.index.count/3,count};
}

try {
  const A=await load(new URL('./data/',location.href),'A');
  const compare=Boolean(document.body.dataset.compare)&&params.get('mode')!=='single';
  let B=null;
  const mapSnapshot=new T.OrthographicCamera(), camera=new T.PerspectiveCamera(52,1,.4,20000);
  const renderer=new T.WebGLRenderer({antialias:!compact,powerPreference:'default'});
  renderer.setPixelRatio(Math.min(devicePixelRatio,compact ? 1.25 : 1.65));
  const canvas=renderer.domElement;
  $('viewport').append(canvas);
  const ctl=new OrbitControls(camera,canvas);
  ctl.enableDamping=!reduced;ctl.maxDistance=12000;ctl.maxPolarAngle=Math.PI/2-.02;
  let active='A',reviewPanel,frame=0,picking=false,split=false,gridOn=false,frameCount=0,lost=false;
  const pickData=()=>active==='B'?B:A;
  function schedule(){
    if(!frame&&!document.hidden&&!lost) frame=requestAnimationFrame(render);
  }
  function render(){
    frame=0;
    if(document.hidden||lost)return;
    ctl.update();
    reviewPanel?.snapshot();
    const w=canvas.clientWidth,h=canvas.clientHeight;
    const panes=split?[[A,0,Math.floor(w/2)],[B,Math.floor(w/2),w-Math.floor(w/2)]]:[[pickData(),0,w]];
    renderer.setScissorTest(split);
    for(const [view,x,width] of panes){
      const delta=new T.Vector3(A.m.origin[0]-view.m.origin[0],A.m.origin[2]-view.m.origin[2],view.m.origin[1]-A.m.origin[1]);
      const viewCam=camera.clone();viewCam.position.add(delta);viewCam.aspect=width/h;viewCam.updateProjectionMatrix();
      renderer.setViewport(x,0,width,h);renderer.setScissor(x,0,width,h);renderer.render(view.scene,viewCam);
    }
    renderer.setScissorTest(false);renderer.setViewport(0,0,w,h);
    document.body.dataset.frames=String(++frameCount);
  }
  let show=[true,true,true,true];
  function applyLayers(v){
    v.terrain.visible=show[3];
    for(const {item,meshes} of v.objects.values()){
      const ends=item.inspection?.face_ends;
      if(meshes.some(m=>m.geometry.userData.nweLayer!=null)){
        for(const {object,geometry} of meshes){
          const layer=geometry.userData.nweLayer;
          if(Number.isInteger(layer)&&layer>=0&&layer<3)object.visible=show[layer];
        }
        continue;
      }
      if(!ends||meshes.length!==1)continue;
      const [{geometry,full}]=meshes;
      if(!full||!validRanges(ends,full.count/3))continue;
      if(!geometry.userData.layerIndex){
        geometry.userData.layerIndex=new T.BufferAttribute(full.array.slice(),1);
      }
      const active=geometry.userData.layerIndex;
      const indices=visibleIndices(full.array,ends,show);
      active.array.set(indices);active.needsUpdate=true;
      geometry.setIndex(active);geometry.setDrawRange(0,indices.length);
    }
  }
  const ui=inspector({
    jump(id){history.replaceState(null,'','#'+encodeURIComponent(id));focus();},
    layers(values){
      show=values;
      for(const v of [A,B])if(v)applyLayers(v);
      reviewPanel?.redraw();schedule();
    },
    compare(b){
      const record=pickData().objects.get(b.id);
      if(!record)return;
      const size=record.box.getSize(new T.Vector3());
      reviewPanel?.inspect(b.inspection.center.map(Math.round),Math.max(size.x,size.z));
    }
  });
  function setView(){
    split=active==='both'&&!narrow.matches;
    if(active==='both'&&!split)active='A';
    for(const [id,value] of [['show-a','A'],['show-b','B'],['show-both','both']]) $(id).setAttribute('aria-pressed',String(active===value));
    $('show-both').hidden=narrow.matches;
    $('label-a').hidden=$('label-b').hidden=!split;
    const v=pickData(), m=v.m;
    ui.reset(m.buildings);
    const dataLabel=!compare?m.buildings.length+' bygg':split?'A '+A.m.buildings.length+' bygg / B '+B.m.buildings.length+' bygg':v.label+' · '+m.buildings.length+' diagnostiske bygg';
    $('info').textContent=(!compare&&v.siteBoxes.size===1?labelSite(v.siteBoxes.keys().next().value)+' · ':'')+dataLabel+' · Terrengraster '+m.stride+' m'+(v.count<m.width?' · Forenklet terrengvisning':'');
    $('picked').hidden=true;
    $('sites').replaceChildren();
    for(const [id,box] of v.siteBoxes){
      if(!compare&&v.siteBoxes.size===1&&v.siteBoxes.has('Nannestad'))continue;
      const button=document.createElement('button');button.textContent=labelSite(id);button.onclick=()=>{history.replaceState(null,'',location.pathname+location.search);ui.select(null);$('picked').hidden=true;fit(v,box);};$('sites').append(button);
    }
    document.body.dataset.view=active;
    document.body.dataset.terrainTriangles=String(v.triangles);
    reviewPanel?.dispose();
    if(params.get('fkb')!=='0') reviewPanel=makeReview(v);
    if(location.hash&&canvas.clientWidth)focus();
    schedule();
  }
  function localToA(v,p){return p.add(new T.Vector3(v.m.origin[0]-A.m.origin[0],v.m.origin[2]-A.m.origin[2],A.m.origin[1]-v.m.origin[1]));}
  function fit(v,box){
    const c=localToA(v,box.getCenter(new T.Vector3())),z=box.getSize(new T.Vector3());
    const q=Math.max(z.x,z.z,100);
    ctl.target.copy(c);camera.position.copy(c).add(new T.Vector3(q*.78,q*.68,q*1.03));ctl.update();schedule();
  }
  function makeReview(v){
    const cameraInView={get position(){return {x:camera.position.x+A.m.origin[0]-v.m.origin[0],z:camera.position.z+v.m.origin[1]-A.m.origin[1]};}};
    return review({origin:v.m.origin,camera:cameraInView,centerPoint:v.center,invalidate:schedule,
      label:compare?'FKB · '+v.label:'FKB-kart',provenance:{version:v.m.version,terrainSha:v.m.terrainSha,buildingsSha:v.m.buildingsSha},
      draw(out,x,z,size){
        const {width:w,height:h}=canvas,side=Math.min(w,h),k=size/(2*side);
        Object.assign(mapSnapshot,{left:-w*k,right:w*k,top:h*k,bottom:-h*k,far:9000});
        mapSnapshot.position.set(x,Math.max(240,6000-v.m.origin[2]),z);mapSnapshot.rotation.x=-Math.PI/2;mapSnapshot.updateProjectionMatrix();
        renderer.setScissorTest(false);renderer.setViewport(0,0,canvas.clientWidth,canvas.clientHeight);
        const show=v.grid.visible;v.grid.visible=false;
        try{renderer.render(v.scene,mapSnapshot);out.getContext('2d').drawImage(canvas,(w-side)/2,(h-side)/2,side,side,0,0,out.width,out.height);}
        finally{v.grid.visible=show;}
      }});
  }
  ctl.addEventListener('change',schedule);
  const resized=()=>{renderer.setSize($('viewport').clientWidth,$('viewport').clientHeight,false);schedule();};
  addEventListener('resize',resized);
  document.addEventListener('visibilitychange',schedule);
  const change=()=>{if(narrow.matches&&active==='both')active='A';setView();};
  narrow.addEventListener('change',change);
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;$('loading').hidden=false;progress('3D-grafikken mistet forbindelsen.');$('reload').textContent='Prøv igjen';$('reload').onclick=()=>location.reload();$('reload').hidden=false;});
  canvas.addEventListener('webglcontextrestored',()=>{lost=false;$('loading').hidden=true;schedule();});
  $('reload').onclick=()=>location.reload();
  $('whole').onclick=()=>{
    history.replaceState(null,'',location.pathname+location.search);ui.select(null);$('picked').hidden=true;
    const v=pickData(),c=localToA(v,new T.Vector3(v.cx,10,v.cz));
    ctl.target.copy(c);camera.position.copy(c).add(new T.Vector3(0,v.half*2,v.half*1.2));ctl.update();schedule();
  };
  $('grid').onclick=()=>{
    gridOn=!gridOn;for(const v of [A,B])if(v)v.grid.visible=gridOn;
    $('grid').setAttribute('aria-pressed',String(gridOn));schedule();
  };
  $('pick').onclick=()=>{
    picking=!picking;$('pick').setAttribute('aria-pressed',String(picking));$('picking-tip').hidden=!picking;
  };
  const ray=new T.Raycaster(), mouse=new T.Vector2();
  function select(event){
    const rect=canvas.getBoundingClientRect(), left=event.clientX-rect.left, bw=split?Math.floor(rect.width/2):rect.width;
    const v=split?(left<bw?A:B):pickData();
    const dx=split&&v===B?bw:0, width=dx?rect.width-dx:bw;
    const cam=camera.clone();
    cam.position.add(new T.Vector3(A.m.origin[0]-v.m.origin[0],A.m.origin[2]-v.m.origin[2],v.m.origin[1]-A.m.origin[1]));
    cam.aspect=width/rect.height;cam.updateProjectionMatrix();cam.updateMatrixWorld(true);
    mouse.set((left-dx)/width*2-1,1-(event.clientY-rect.top)/rect.height*2);
    ray.setFromCamera(mouse,cam);
    const hit=ray.intersectObject(v.buildings,true)[0];
    if(hit?.object.userData.debugId){
      const id=hit.object.userData.debugId;
      if(pickData()===v)ui.select(v.objects.get(id).item);
      history.replaceState(null,'','#'+encodeURIComponent(id));
    }
    $('picked').textContent=hit?'Valgt bygg '+v.label+' · '+(hit.object.userData.debugId||hit.object.name):'Ingen bygning på dette punktet.';
    $('picked').hidden=false;picking=false;$('pick').setAttribute('aria-pressed','false');$('picking-tip').hidden=true;
  }
  let down=null;
  canvas.addEventListener('pointerdown',e=>{down=e.isPrimary?[e.clientX,e.clientY]:null;});
  canvas.addEventListener('pointercancel',()=>{down=null;});
  canvas.addEventListener('pointerup',e=>{if(picking&&down&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<8)select(e);down=null;});
  canvas.addEventListener('dblclick',e=>{if(!compact)select(e);});
  async function choose(value){
    const buttons=Array.from($('variants').querySelectorAll('button'));
    if(value!=='A'&&!B){
      for(const button of buttons)button.disabled=true;
      $('reload').hidden=true;$('loading').hidden=false;
      try{
        B=await load(new URL('./dataB/',location.href),'B');
        B.grid.visible=gridOn;applyLayers(B);
      }catch(error){
        progress('Kunne ikke laste B: '+error.message);
        $('reload').textContent='Tilbake til A';
        $('reload').onclick=()=>{ $('loading').hidden=true; };
        $('reload').hidden=false;return;
      }finally{for(const button of buttons)button.disabled=false;}
    }
    active=value;$('loading').hidden=true;setView();
  }
  if(compare){
    $('variants').hidden=false;
    for(const [id,value] of [['show-a','A'],['show-b','B'],['show-both','both']]) $(id).onclick=()=>choose(value);
  }
  resized();setView();
  const initial=A.siteBoxes.values().next().value;
  if(initial) fit(A,initial);else $('whole').click();
  function focus(){
    let id;try{id=decodeURIComponent(location.hash.slice(1));}catch{return;}
    if(!id)return;
    const v=pickData(),record=v.objects.get(id);
    if(!record)return;
    ui.select(record.item);
    const box=record.box;
    const size=box.getSize(new T.Vector3());
    const aspect=canvas.clientWidth/(split?2:1)/canvas.clientHeight;
    const distance=Math.max(9,size.x,size.z,size.y)*1.05/Math.min(1,aspect);
    ctl.target.copy(localToA(v,box.getCenter(new T.Vector3())));
    camera.position.copy(ctl.target).add(new T.Vector3(distance*.65,distance*.42,distance));
    ctl.update();schedule();
    $('picked').hidden=false;$('picked').textContent='Valgt bygg · '+id;
  }
  window.addEventListener('hashchange',focus);
  focus();
  document.body.dataset.forge=A.m.version;document.body.dataset.buildings=String(A.m.buildings.length);
  document.body.dataset.triangles=String(A.m.buildings.reduce((sum,x)=>sum+x.faces,0));
  $('actions').hidden=false;$('verified').hidden=false;$('loading').hidden=true;
  if(compare&&!narrow.matches) void choose('both');
} catch(error){
  progress('Kunne ikke laste: '+error.message);
  $('reload').onclick=()=>location.reload();$('reload').hidden=false;console.error(error);
}
