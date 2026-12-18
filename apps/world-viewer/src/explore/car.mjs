import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VEHICLES } from './modelProofs.mjs';
import {splitLampTriangles,signalOn} from './npcDriving.mjs';

export const cars=['electric-fastback','executive-sedan','hot-hatchback','luxury-suv'];
const paints=[0x215366,0xb0b2b4,0xa72722,0xe5e4dc,0x242426,0x6c757b,0x213954,0xd8d7d3,0x424c51];
const roll=new T.Quaternion(),turn=new T.Quaternion();
const X=new T.Vector3(1,0,0),Y=new T.Vector3(0,1,0);

// Preserve the GLBs' UV layout (two columns of eight labels).
function lettering(text,sign){
  const canvas=document.createElement('canvas');
  const w=sign?512:256,h=w/4;
  canvas.width=w*2;canvas.height=h*8;
  const ctx=canvas.getContext('2d');
  for(let i=0;i<16;i++){
    ctx.save();ctx.translate(i%2*w,(i>>1)*h);
    ctx.fillStyle=sign?'#101211':'#eaeae8';ctx.fillRect(0,0,w,h);
    ctx.textAlign='center';
    if(!sign){
      ctx.fillStyle='#15387c';ctx.fillRect(0,0,29,h);
      ctx.fillStyle='white';ctx.font='bold 21px sans-serif';ctx.fillText('N',14,51);
    }
    ctx.fillStyle=sign?'#ffad25':'#18191c';
    ctx.font=sign?'bold 66px monospace':'bold 45px sans-serif';
    ctx.fillText(text,sign?w/2:w/2+14,h*.76,w-(sign?34:50));ctx.restore();
  }
  const map=new T.CanvasTexture(canvas);
  map.flipY=false;map.colorSpace=T.SRGBColorSpace;map.anisotropy=4;
  return map;
}

function contactMaterial(){
  const canvas=document.createElement('canvas');canvas.width=canvas.height=128;
  const ctx=canvas.getContext('2d'),fade=ctx.createRadialGradient(64,64,10,64,64,64);
  fade.addColorStop(0,'#000e');fade.addColorStop(.65,'#000a');fade.addColorStop(1,'#0000');
  ctx.fillStyle=fade;ctx.fillRect(0,0,128,128);
  return new T.MeshBasicMaterial({map:new T.CanvasTexture(canvas),transparent:true,depthWrite:false});
}

export async function loadFleet(checked,profile){
  const loader=new GLTFLoader(),templates=new Map();
  await Promise.all(Object.entries(VEHICLES).map(async ([id,proof])=>{
    const bytes=await checked('/assets/fleet/'+id+'.glb',proof.sha256);
    const {scene}=await loader.parseAsync(bytes,'');
    scene.rotation.y=Math.PI;
    scene.traverse(o=>{
      if(!o.isMesh)return;
      o.receiveShadow=true;
      o.castShadow=!o.material.transparent;
      if(/^Glass($|_Tint|_Dark)/.test(o.material.name)){
        o.material.envMapIntensity=1.75;
        o.material.opacity=Math.min(.86,o.material.opacity+.17);
        o.material.roughness=.085;
      }
    });
    templates.set(id,scene);
  }));
  const shade=contactMaterial(),tyreShadow=new T.PlaneGeometry(.84,1.12),display=lettering('NANNESTAD',true);
  const footprints=[new T.PlaneGeometry(3.5,6.9),new T.PlaneGeometry(4.5,17)];
  // Build from the original amber lamp triangles, never invent external lamp positions.
  // The detailed GLBs have both sides in one primitive; the road LODs do not.
  const signalGeometry=new Map();
  function setupSignals(car,near,id){
    car.updateMatrixWorld(true);
    const source=[];near.traverse(o=>{if(o.isMesh&&o.material?.name==='Lamp_Amber')source.push(o);});
    const lamps={left:[],right:[]};
    for(const [i,mesh] of source.entries()){
      const g=mesh.geometry,pos=g.getAttribute('position'),key=id+':'+i;
      let split=signalGeometry.get(key);
      if(split===undefined){
        const point=new T.Vector3(),side=splitLampTriangles(g.index?.array,pos.count,j=>point.fromBufferAttribute(pos,j).applyMatrix4(mesh.matrixWorld).x);
        split=side?Object.fromEntries(Object.entries(side).map(([name,indices])=>{
          const copy=g.clone();copy.clearGroups();copy.setIndex(indices);copy.setDrawRange(0,indices.length);return [name,copy];
        })):null;
        signalGeometry.set(key,split);
      }
      if(!split)continue;
      const parent=mesh.parent;
      for(const name of ['left','right']){
        const part=mesh.clone(false);part.geometry=split[name];part.material=mesh.material.clone();
        part.material.emissive.setHex(0xff9a14);part.material.emissiveIntensity=0;
        part.name=mesh.name+'_signal_'+name;parent.add(part);lamps[name].push(part.material);
      }
      parent.remove(mesh);
    }
    return lamps;
  }
  function create(id,index){
    const coach=id.endsWith('bus'),color=coach?0x68ac29:paints[index%paints.length];
    const car=new T.Group(),near=templates.get(id).clone(),road=templates.get(id+'-road').clone();
    const wheels=[],lamps=[],edited=new Map();
    const contact=new T.Mesh(footprints[+coach],shade);
    contact.rotation.x=-Math.PI/2;contact.position.y=.034;
    car.name=id;car.add(near,road,contact);
    car.traverse(o=>{
      if(/^Wheel_((Front|Rear)_[LR]|[FR][LR])$/.test(o.name)&&o.position.y>0){
        const front=o.name.includes('Front')||o.name.startsWith('Wheel_F'),left=o.name.endsWith('L');
        wheels.push({wheel:o,front,left,corner:(front?0:2)+(left?0:1),rest:o.quaternion.clone(),restY:o.position.y});
      }
      if(!o.isMesh)return;
      const m=o.material,key=m.name;
      if(!/^(Paint_|Bodywork|Livery_|LED_Red$|Plate$|Signs$)/.test(key))return;
      if(edited.has(m)){o.material=edited.get(m);return;}
      const copy=m.clone();edited.set(m,copy);o.material=copy;
      if(key==='LED_Red')lamps.push(copy);
      else if(key==='Plate')copy.map=lettering((id.startsWith('electric')?'EV ':'CV ')+(31275+index*241),false);
      else if(key==='Signs'){copy.map=copy.emissiveMap=display;copy.emissive.setScalar(.65);}
      else {copy.map=null;copy.color.setHex(color);}
    });
    const signals=setupSignals(car,near,id);
    for(const {wheel} of wheels){
      const patch=new T.Mesh(tyreShadow,shade);
      patch.rotation.x=-Math.PI/2;
      patch.position.set(-wheel.position.x,.022,-wheel.position.z);
      car.add(patch);
    }
    const limit=(coach?137:67)*(profile.compact?.68:1);
    function pose(distance,metres,steer,braking,detail,signal=null,clock=0){
      near.visible=distance<limit+(near.visible?12:0);road.visible=!near.visible;
      if(!near.visible)return;
      for(const side of ['left','right'])for(const m of signals[side])m.emissiveIntensity=signalOn(side,signal,clock)?3.0:0;
      for(const w of wheels){
        const spin=detail?.angles?detail.angles[w.corner]:metres/w.restY;
        w.wheel.position.y=w.restY+(detail?.disp?detail.disp[w.corner]:0);
        w.wheel.quaternion.copy(w.rest).premultiply(roll.setFromAxisAngle(X,spin));
        if(w.front){
          const angle=detail?(w.left?detail.steerL:detail.steerR):steer;
          w.wheel.quaternion.premultiply(turn.setFromAxisAngle(Y,-angle));
        }
      }
      for(const m of lamps)m.emissiveIntensity=braking?2.6:.38;
    }
    return {car,pose,signalSides:Object.keys(signals).filter(k=>signals[k].length),place(s,ground,braking){
      car.visible=s.mode==='car';
      if(!car.visible)return;
      const physicsPose=s.bodyPitch!==undefined;
      if(physicsPose){
        car.position.set(s.x,s.y+(s.heave||0)+.004,s.z);
        car.rotation.set(s.bodyPitch,-s.yaw,s.bodyRoll,'YXZ');
      }else{
        const sn=Math.sin(s.yaw),cs=Math.cos(s.yaw);
        const y=(u,v=0)=>ground(s.x+sn*u+cs*v,s.z-cs*u+sn*v);
        car.position.set(s.x,s.y+.004,s.z);
        car.rotation.set(Math.atan2(y(1.35)-y(-1.35),2.7),-s.yaw,Math.atan2(y(0,.84)-y(0,-.84),1.68),'YXZ');
      }
      pose(0,s.distance,s.steer,braking,physicsPose?{angles:s.wheelAngles,steerL:s.steerL,steerR:s.steerR,disp:s.wheelDisp}:undefined);
    }};
  }
  return {create,templates,paints,shade};
}
