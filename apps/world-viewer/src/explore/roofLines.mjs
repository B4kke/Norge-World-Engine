import * as T from 'three/webgpu';
import fits from './roofFits.json';
import { mapFromFile } from './frontage.mjs';
import { buildingPresentationPalette } from '../buildingPresentationPalette.mjs';

const terrace='osm:way:617884799';
const light=0xd6d4c9;
const iron=0x44484a;
const roofFile='/assets/materials/polyhaven/grey_roof_01/grey_roof_01_';

// Additional ridges read from the cross sections of the local DOM. The
// attached porches on these houses distort a whole-footprint fit.
const manual={
  'osm:way:617882238':[-.390,.921,-318.15,.364,200.45,7.25],
  'osm:way:617882239':[-.403,.915,-319.68,.234,200.68,6.52],
};

export async function roofLines(checked,scene,beam,up){
  const [map,normalMap]=await Promise.all([
    mapFromFile(checked,roofFile+'diff_1k.jpg','d988fc8e8dcf3d817d15d84e1cb1d9131095184c74c5f7b18b6491103489c2bd'),
    mapFromFile(checked,roofFile+'nor_gl_1k.jpg','2d37930361e93495706b43b9406744c43c9c86eb1b813562e787f9ead2c429cd',false)
  ]);
  for(const tex of [map,normalMap])tex.wrapS=tex.wrapT=T.RepeatWrapping;
  const tops={points:[],uvs:[],colors:[]},sides={points:[],uvs:[],colors:[]};
  function face(buffer,triangle,cross,colour){
    const [nx,nz,offset,slope]=cross;
    for(const [x,y,z] of triangle){
      buffer.points.push(x,y,z);
      buffer.uvs.push((x*nz-z*nx)/2.4,Math.abs(nx*x+nz*z-offset)*Math.hypot(1,slope)/2.4);
      buffer.colors.push(...colour);
    }
  }
  function wing(ring,base,params,col,wall,chimney){
    const [nx,nz,offset,slope,ridge]=params;
    const at=([x,,z])=>x*nx+z*nz-offset;
    const lift=p=>[p[0],Math.max(base+.05,ridge-up-slope*Math.abs(at(p))),p[2]];
    function intersect(a,b){
      const fraction=at(a)/(at(a)-at(b));
      return [a[0]+fraction*(b[0]-a[0]),ridge-up,a[2]+fraction*(b[2]-a[2])];
    }
    // Split the triangulated footprint exactly where it crosses the ridge.
    // This also handles concave outlines and short porch returns.
    const triangles=T.ShapeUtils.triangulateShape(ring.map(([x,,z])=>new T.Vector2(x,z)),[]);
    for(const indices of triangles)for(const side of [-1,1]){
      const clipped=[];
      for(let j=0;j<3;j++){
        const p=ring[indices[j]],q=ring[indices[(j+1)%3]];
        if(at(p)*side>=0)clipped.push(lift(p));
        if(at(p)*at(q)<0)clipped.push(intersect(p,q));
      }
      for(let i=1;i+1<clipped.length;i++)face(tops,[clipped[0],clipped[i+1],clipped[i]],params,col);
    }
    const ends=[];
    function end(a,b){
      const bottomA=[a[0],base-.026,a[2]],bottomB=[b[0],base-.026,b[2]];
      face(sides,[bottomA,bottomB,b],params,wall);
      face(sides,[bottomA,b,a],params,wall);
      const dx=b[0]-a[0],dz=b[2]-a[2],len=Math.hypot(dx,dz);
      if(len>1&&Math.abs(b[1]-a[1])<.18){
        beam((a[0]+b[0])/2,(a[1]+b[1])/2-.053,(a[2]+b[2])/2,len+.22,.158,.315,Math.atan2(-dz,dx),iron);
      }
    }
    for(let j=0;j<ring.length;j++){
      const a=ring[j],b=ring[(j+1)%ring.length];
      if(at(a)*at(b)<0){
        const top=intersect(a,b);
        ends.push(top);
        end(lift(a),top);end(top,lift(b));
      }else end(lift(a),lift(b));
    }
    if(ends.length===2){
      const [a,b]=ends;
      const len=Math.hypot(a[0]-b[0],a[2]-b[2]);
      const yaw=Math.atan2(nx,nz);
      beam((a[0]+b[0])/2,ridge-up,(a[2]+b[2])/2,len+.088,.093,.171,yaw,iron);
      if(chimney&&len>8){
        const x=a[0]*.36+b[0]*.64,z=a[2]*.36+b[2]*.64;
        beam(x,ridge-up+.3,z,.52,1,.5,yaw,0x34383b);
        beam(x,ridge-up+.8,z,.59,.093,.6,yaw,0x282a2b);
      }
    }
  }
  function place(f,ring,base){
    if(f.source_id===terrace){
      // Smedstuvegen 1. Two long red ridges meet a short connecting volume.
      const wallTop=201.22-up;
      const cover=([x,z],[a,b],half,ridge)=>{
        const len=Math.hypot(a-x,b-z),nx=-(b-z)/len,nz=(a-x)/len;
        const outline=[[x,0,z],[a,0,b],[a,0,b],[x,0,z]].map(([e,y,s],i)=>
          [e+nx*half*(i<2?1:-1),y,s+nz*half*(i<2?1:-1)]);
        wing(outline,wallTop,[nx,nz,x*nx+z*nz,(ridge-201.31)/half,ridge], [4.6,1.08,.61],[.41,.48,.43],len>20);
      };
      cover([231,-246.75],[260,-236.58],6.85,203.59);
      cover([268.4,-237],[296.48,-285.48],6.82,203.82);
      cover([259.25,-238.6],[273.35,-238.6],4.5,203.27);
      return wallTop-base;
    }
    const p=fits.roofs[f.source_id]??manual[f.source_id];
    if(!p)return;
    const roof=p[4]-up,wallTop=roof-p[3]*p[5]-.083;
    if(wallTop-base<1.95||roof-base>16)return;
    const palette=buildingPresentationPalette(f);
    wing(ring,wallTop,p,palette.roof_rgb_linear.map(v=>v*8),palette.wall_rgb_linear,f.building==='house');
    return wallTop-base;
  }
  function finish(){
    for(const bag of [tops,sides]){
      if(!bag.points.length)continue;
      const geom=new T.BufferGeometry();
      geom.setAttribute('position',new T.Float32BufferAttribute(bag.points,3));
      geom.setAttribute('color',new T.Float32BufferAttribute(bag.colors,3));
      geom.setAttribute('uv',new T.Float32BufferAttribute(bag.uvs,2));
      geom.computeVertexNormals();
      const roof=new T.Mesh(geom,new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,roughness:.82,
        ...(bag===tops?{map,normalMap,normalScale:new T.Vector2(.6,.6)}:{})}));
      roof.receiveShadow=roof.castShadow=true;
      scene.add(roof);
    }
  }
  return {place,finish};
}

export function terraceDetails(ring,base,beam){
  const winding=Math.sign(ring.reduce((s,[x,,z],j)=>{
    const [a,,b]=ring[(j+1)%ring.length];
    return s+x*b-z*a;
  },0));
  for(const i of [9,13,19,23,34,39,41,45,47,51,61,65]){
    const [a,,b]=ring[i],[c,,d]=ring[(i+1)%ring.length];
    const w=Math.hypot(c-a,d-b);
    if(w<3)continue;
    const nx=winding*(d-b)/w,nz=winding*(a-c)/w;
    const box=(x,y,z,width,height,depth,col)=>beam((a+c)/2+x*nz+z*nx,base+y,(b+d)/2-x*nx+z*nz,width,height,depth,Math.atan2(nx,nz),col);
    const width=Math.min(5.1,w-.22);
    box(0,2.72,.74,width,.162,1.62,0x86837e);
    for(const side of [-1,1]){
      box(side*(width/2-.055),2.72,1.47,.105,5.44,.105,light);
      box(side*(width/2-.055),2.72,.21,.105,5.44,.105,light);
      for(const y of [.98,3.74])box(side*(width/2-.055),y,.85,.092,.075,1.35,light);
    }
    for(const y of [.98,3.74]){
      box(0,y,1.47,width,.072,.09,light);
      const rails=Math.ceil(width/.144);
      for(let j=1;j<rails;j++)box(width*(j/rails-.5),y-.439,1.47,.033,.89,.043,light);
    }
    box(0,5.38,.75,width+.16,.095,1.73,0xb4b3a9);
  }
}
