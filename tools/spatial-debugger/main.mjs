import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { review } from './fkb-review.mjs';
const $=id=>document.getElementById(id), msg=$('info');
try{
 const base=new URL('./data/',location.href), get=async name=>{const r=await fetch(new URL(name,base));if(!r.ok)throw Error(name+': '+r.status);return r;};
 const m=await (await get('manifest.json')).json();
 const checked=async(name,sha)=>{const b=await (await get(name)).arrayBuffer();const v=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),n=>n.toString(16).padStart(2,'0')).join('');if(v!==sha)throw Error('Ugyldig kontrollsum: '+name);return b;};
 const scene=new T.Scene();scene.background=new T.Color(0xb2c5cb);scene.fog=new T.FogExp2(0xb2c5cb,.00019);
 const camera=new T.PerspectiveCamera(52,innerWidth/innerHeight,.4,7800);
 const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.65));renderer.setSize(innerWidth,innerHeight);document.body.append(renderer.domElement);
 const ctl=new OrbitControls(camera,renderer.domElement);ctl.maxDistance=4800;ctl.enableDamping=true;ctl.maxPolarAngle=Math.PI/2-.02;
 scene.add(new T.HemisphereLight(0xeaf5ff,0xa49a86,2.0),new T.AmbientLight(0xffffff,.45));
 const sun=new T.DirectionalLight(0xffe2b9,2.5);sun.position.set(-700,1000,300);scene.add(sun);
 const [oe,on,oh]=m.origin,[w,sw,e,nw]=m.bounds;
 const middle=[(e+w)/2,(nw+sw)/2],cx=middle[0]-oe,cz=on-middle[1],half=m.width*m.stride/2;
 const d=new Float32Array(await checked('terrain.bin',m.terrainSha));const n=m.width;
 const geo=new T.PlaneGeometry((n-1)*m.stride,(n-1)*m.stride,n-1,n-1);geo.rotateX(-Math.PI/2);geo.translate(cx,0,cz);
 const verts=geo.attributes.position, colors=new Float32Array(n*n*3), color=new T.Color();
 for(let i=0;i<d.length;i++){const h=d[i]; verts.setY(i,Number.isFinite(h)?h-oh:-65);color.setHSL(.22+(h-190)*.00033,.24,Math.max(.22,Math.min(.52,.37+(h-205)*.0012)));if(!Number.isFinite(h))color.setHex(0x526d76);color.toArray(colors,i*3);}
 geo.setAttribute('color',new T.BufferAttribute(colors,3));geo.computeVertexNormals();
 scene.add(new T.Mesh(geo,new T.MeshStandardMaterial({vertexColors:true,roughness:1})));
 const {scene:buildings}=await new GLTFLoader().parseAsync(await checked('buildings.glb',m.buildingsSha),'');buildings.traverse(o=>{if(o.isMesh){o.material.metalness=0;o.material.roughness=.94;}});scene.add(buildings);
 const lines=[],h=(x,z)=>{const row=Math.max(0,Math.min(n-1,Math.round((z-cz+half)/m.stride-.5))),col=Math.max(0,Math.min(n-1,Math.round((x-cx+half)/m.stride-.5)));return d[row*n+col]-oh+.75;};
 for(let line=-half;line<=half;line+=250){for(const flip of [false,true])for(let a=-half;a<half;a+=10){const x=cx+(flip?a:line),z=cz+(flip?line:a),X=cx+(flip?Math.min(a+10,half):line),Z=cz+(flip?line:Math.min(a+10,half));const y=h(x,z),Y=h(X,Z);if(Number.isFinite(y)&&Number.isFinite(Y))lines.push(x,y,z,X,Y,Z);}}
 const gridGeo=new T.BufferGeometry();gridGeo.setAttribute('position',new T.Float32BufferAttribute(lines,3));const grid=new T.LineSegments(gridGeo,new T.LineBasicMaterial({color:0xe4e7bc,transparent:true,opacity:.82}));grid.visible=false;scene.add(grid);
 $('grid').onclick=()=>{grid.visible=!grid.visible;};
 function fit(a){const boxes=new T.Box3();for(const obj of buildings.children){const key=obj.name.replace(/[^a-z0-9]/gi,'');const match=m.buildings.find(x=>x.id.replace(/[^a-z0-9]/gi,'')===key);if(match?.site===a)boxes.expandByObject(obj);}const c=boxes.getCenter(new T.Vector3()); if(!Number.isFinite(c.x))c.set(0,0,0);const z=boxes.getSize(new T.Vector3());const q=Math.max(z.x,z.z,100);ctl.target.copy(c);camera.position.copy(c).add(new T.Vector3(q*.78,q*.68,q*1.03));ctl.update();}
 const names={pr91:'Ramstad',asvegen159:'Åsvegen'};
 const sites=[...new Set(m.buildings.map(b=>b.site))];
 for(const id of sites){const button=document.createElement('button');button.textContent=names[id]??id;button.addEventListener('click',()=>fit(id));$('sites').append(button);}
 $('whole').onclick=()=>{ctl.target.set(cx,10,cz);camera.position.set(cx,half*2,cz+half*1.2);ctl.update();};
 if(sites.length)fit(sites[0]);else $('whole').click();
 const mouse=new T.Vector2(),ray=new T.Raycaster();
 renderer.domElement.addEventListener('dblclick',e=>{mouse.set(e.clientX/innerWidth*2-1,1-e.clientY/innerHeight*2);ray.setFromCamera(mouse,camera);const a=ray.intersectObject(buildings,true)[0];if(a)$('picked').textContent='Valgt bygg: '+a.object.name;});
 let ui;
 if(new URLSearchParams(location.search).get('fkb')!=='0'){const top=new T.OrthographicCamera();ui=review({origin:m.origin,camera,centerPoint:middle,provenance:{version:m.version,terrainSha:m.terrainSha,buildingsSha:m.buildingsSha},draw(canvas,x,z,size){const {width:w,height:h}=renderer.domElement,side=Math.min(w,h),scale=size/(2*side);Object.assign(top,{left:-w*scale,right:w*scale,top:h*scale,bottom:-h*scale});top.updateProjectionMatrix();top.position.set(x,Math.max(240,6000-oh),z);top.far=9000;top.updateProjectionMatrix();top.rotation.x=-Math.PI/2;renderer.render(scene,top);canvas.getContext('2d').drawImage(renderer.domElement,(w-side)/2,(h-side)/2,side,side,0,0,canvas.width,canvas.height);}});}
 renderer.setAnimationLoop(()=>{ctl.update();ui?.snapshot();renderer.render(scene,camera);});
 addEventListener('resize',()=>{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight);});
 document.body.dataset.forge=m.version;document.body.dataset.buildings=String(m.buildings.length);document.body.dataset.triangles=String(m.buildings.reduce((s,x)=>s+x.faces,0));
 msg.textContent=`${m.buildings.length} diagnostiske bygg • DTM-dekning ${(m.coverage*100).toFixed(2)} % • ${m.stride} m terrengvisning`;
}catch(e){msg.textContent='Kunne ikke laste visningen: '+e.message;console.error(e);}
