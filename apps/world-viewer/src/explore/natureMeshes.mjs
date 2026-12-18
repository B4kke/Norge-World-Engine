// Renderer-owned vegetation and forest-floor decoration. All dimensions are
// local visual units. The source coordinates and heights remain unchanged.
import * as T from 'three/webgpu';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
const TAU=Math.PI*2;
const v=(x,y,z)=>new T.Vector3(x,y,z);
const makeRand=seed=>()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
const color=new T.Color(), yAxis=v(0,1,0);
const material=()=>new T.MeshStandardMaterial({vertexColors:true,roughness:.88,side:T.DoubleSide});
function painted(g,palette,seed=10,banded=false){
  const r=makeRand(seed), p=g.getAttribute('position'), rgb=new Float32Array(p.count*3);
  for(let i=0;i<p.count;i++){
    color.setHex(palette);
    const fleck=banded&&Math.sin(p.getY(i)*214+p.getX(i)*71)>.74?.32:1;
    color.multiplyScalar((.77+r()*.42)*fleck);
    color.toArray(rgb,i*3);
  }
  g.setAttribute('color',new T.BufferAttribute(rgb,3));
  return g;
}
function limb(parts,from,to,base,tip,shade,sides=6,bark=false){
  const dir=to.clone().sub(from);
  const g=new T.CylinderGeometry(tip,base,dir.length(),sides,bark?9:1,true);
  g.applyQuaternion(new T.Quaternion().setFromUnitVectors(yAxis,dir.normalize()));
  g.translate(...from.clone().add(to).multiplyScalar(.5).toArray());
  parts.push(painted(g,shade,19,bark));
}
function shell(parts,x,y,z,w,h,d,shade,seed,detail=0){
  const g=new T.IcosahedronGeometry(1,detail), p=g.getAttribute('position');
  const r=makeRand(seed);
  let phase=r()*TAU;
  for(let i=0;i<p.count;i++){
    const a=p.getX(i),b=p.getY(i),c=p.getZ(i);
    const n=.9+.135*Math.sin(a*17+b*11+c*5+phase)+.08*Math.cos(15*c-9*a);
    p.setXYZ(i,a*n,b*n,c*n);
  }
  g.computeVertexNormals();g.scale(w,h,d);g.translate(x,y,z);
  parts.push(painted(g,shade,seed));
}
function sprays(parts,{at,spread,length,count,shade,seed=1,upright=false}){
  const r=makeRand(seed), xyz=[], rgb=[], index=[];
  for(let i=0;i<count;i++){
    const yaw=r()*TAU, tilt=upright?.35+r()*.9:r()*1.45;
    const ax=v(Math.cos(yaw),0,Math.sin(yaw)), groundCross=v(-Math.sin(yaw),0,Math.cos(yaw));
    const dir=ax.multiplyScalar(Math.cos(tilt)).add(v(0,Math.sin(tilt),0));
    const center=at.clone().add(v((r()-.5)*spread,(r()-.5)*spread*.58,(r()-.5)*spread));
    const width=length*(upright?.35:.22)*(.7+r()*.8), l=length*(.65+r()*.65);
    const vertices=[center,center.clone().addScaledVector(dir,l*.52).addScaledVector(groundCross,width),
      center.clone().addScaledVector(dir,l*.58).add(v(0,width*.53,0)),
      center.clone().addScaledVector(dir,l*.52).addScaledVector(groundCross,-width),center.clone().addScaledVector(dir,l)];
    const start=xyz.length/3;
    color.setHex(shade).multiplyScalar(.66+r()*.59);
    for(let j=0;j<vertices.length;j++){
      xyz.push(...vertices[j].toArray());rgb.push(color.r*(j===0?.68:1),color.g*(j===0?.72:1),color.b);
    }
    index.push(start,start+2,start+1,start,start+3,start+2,start+1,start+2,start+4,start+2,start+3,start+4);
  }
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(xyz,3));g.setAttribute('color',new T.Float32BufferAttribute(rgb,3));g.setIndex(index);g.computeVertexNormals();
  parts.push(g);
}
function combine(parts){
  const clean=parts.map(p=>{
    const g=p.index?p.toNonIndexed():p;
    for(const name of Object.keys(g.attributes))if(!['position','normal','color'].includes(name))g.deleteAttribute(name);
    return g;
  });
  const merged=mergeGeometries(clean);
  for(let i=0;i<parts.length;i++){if(clean[i]!==parts[i])clean[i].dispose();parts[i].dispose();}
  if(!merged)throw new Error('NWE_NATURE_MERGE_FAILED');
  merged.computeBoundingBox();
  return merged;
}
const kinds=['spruce','pine','birch','rowan'];
export const TREE_KINDS=Object.freeze(kinds);
export function createTreeGeometry(kind, detail, variant=0){
  if(!kinds.includes(kind)||!['near','mid'].includes(detail))throw new TypeError('NWE_NATURE_PROFILE');
  const near=detail==='near', leaves=kind==='birch'||kind==='rowan', spruce=kind==='spruce';
  const shade={spruce:0x375c38,pine:0x527346,birch:0x668644,rowan:0x4e7438}[kind];
  const bark=kind==='birch'?0xc9c0ac:kind==='pine'?0x785338:0x594233;
  const parts=[], r=makeRand(420+variant*121+kind.charCodeAt(0)), low=spruce?.22:kind==='pine'?.55:.47;
  const tip=v((r()-.5)*.05,leaves?.87:.97,(r()-.5)*.055);
  limb(parts,v(0,0,0),tip,leaves?.026:.021,.004,bark,near?9:5,near&&kind==='birch');
  const rings=near?(spruce?8:5):(spruce?6:3), spokes=near?(spruce?6:5):4;
  for(let i=0;i<rings;i++){
    const f=i/(rings-1), y=low+f*(.9-low);
    const span=spruce?.24*(1-f*.76):kind==='pine'?.22*(.78+Math.sin(f*Math.PI)*.23):.235*(.55+Math.sin(f*Math.PI)*.43);
    for(let j=0;j<spokes;j++){
      const a=j/spokes*TAU+i*1.92+(r()-.5)*.28, radius=span*(.69+r()*.37);
      const x=Math.cos(a)*radius,z=Math.sin(a)*radius;
      const b=v(x,y+(spruce?-.02:.06)+r()*.025,z);
      if(near)limb(parts,v(tip.x*y,y,tip.z*y),b,.011*(1-f*.55),.0022,bark,5);
      const w=spruce?.073*(1-f*.58):.081*(1-f*.32);
      const h=spruce?.058*(1-f*.6):.085*(1-f*.32);
      // Leaf silhouettes come from branch-scale sprays, not a stack of balls.
      if(near&&leaves){
        const base=v(tip.x*y,y,tip.z*y);
        for(let twig=0;twig<3;twig++){
          const mid=base.clone().lerp(b,.58+twig*.19);
          const lateral=(twig-1)*.065*(1-f*.5);
          const end=mid.clone().add(v(-Math.sin(a)*lateral,.048+twig*.013,Math.cos(a)*lateral));
          limb(parts,mid,end,.005,.001,bark,3);
          sprays(parts,{at:end,spread:w*(1.96+twig*.18),length:.046,
            count:22,shade,seed:1701+i*291+j*13+twig});
        }
        if(j%2===0)shell(parts,x*.48,y+.057,z*.48,w*.62,h*.47,w*.57,shade,i*13+j+variant,0);
      }else{
        shell(parts,x*.72,y+(spruce?0:.07),z*.72,w*1.12,h,w,shade,i*13+j+variant,near?1:0);
        if(near)sprays(parts,{at:b.clone().add(v(0,.016,0)),spread:w*1.6,length:.054,
          count:8,shade,seed:1701+i*31+j});
      }
    }
  }
  shell(parts,tip.x,leaves?.95:.92,tip.z,leaves?.043:.039,.085,.058,shade,34,near?1:0);
  return combine(parts);
}
export function createFloorGeometry(kind){
  const parts=[];
  if(kind==='boulder'){
    shell(parts,0,.29,0,.53,.36,.44,0x8d9187,77,1);
    shell(parts,.17,.46,-.11,.35,.17,.27,0x637751,110,1);
  } else if(kind==='shrub'){
    for(let j=0;j<8;j++){
      const a=j*2.4, at=v(.32*Math.cos(a),.39+j*.023,.27*Math.sin(a));
      limb(parts,v(0,0,0),at,.026,.005,0x645443,4);
      shell(parts,...at.toArray(),.28,.24,.24,0x517743,19+j,0);
      sprays(parts,{at,spread:.35,length:.19,count:10,shade:0x71a04e,seed:144+j,upright:true});
    }
  } else if(kind==='fern'){
    for(let i=0;i<8;i++){
      const a=i*TAU/8, out=v(Math.cos(a),0,Math.sin(a));
      const p=v(0,.05,0), q=out.clone().multiplyScalar(.32).add(v(0,.43,0));
      limb(parts,p,q,.013,.005,0x779348,4);
      for(let j=1;j<=4;j++)sprays(parts,{at:p.clone().lerp(q,j/4),spread:.17,length:.22-j*.025,
        count:4,shade:0x75a844,seed:170+i*29+j});
    }
  } else if(kind==='deadwood'){
    limb(parts,v(-.53,.14,0),v(.61,.19,.04),.15,.104,0x76604a,7,true);
    limb(parts,v(-.13,.15,0),v(.13,.47,-.2),.07,.028,0x695544,5);
    limb(parts,v(.1,.17,.04),v(.44,.35,.24),.05,.022,0x7d674d,5);
  } else throw new TypeError('NWE_FOREST_FLOOR_KIND');
  return combine(parts);
}
export { makeRand, material as natureMaterial };
