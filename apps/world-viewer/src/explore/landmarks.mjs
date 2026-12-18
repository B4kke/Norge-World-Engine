import * as T from 'three/webgpu';

import { texture,vertexColor } from 'three/tsl';

export function cameraAt(place,ground){
  const [,x,z,agl,tx,tz,pitch]=place;
  return {x,z,y:ground(x,z)+agl,yaw:Math.atan2(tx-x,z-tz),pitch};
}

export async function brickwork(){
  const loader=new T.TextureLoader();
  const [map,normalMap]=await Promise.all(['diffuse','nor_gl'].map(k=>
    loader.loadAsync('/assets/landmarks/brick_wall_001_'+k+'_1k.jpg')));
  for(const tex of [map,normalMap]){
    tex.wrapS=tex.wrapT=T.RepeatWrapping;
    tex.repeat.setScalar(4/3);
    tex.anisotropy=4;
  }
  map.colorSpace=T.SRGBColorSpace;
  const mat=new T.MeshStandardNodeMaterial({normalMap,side:T.DoubleSide,roughness:.85});
  // Reuse the mortar and brick relief with kiln colours from each reference.
  mat.colorNode=vertexColor().rgb.mul(texture(map).r.mul(2.1).add(.53));
  return mat;
}

export function lettering(scene,text,center,yaw,w,h,light){
  const canvas=document.createElement('canvas');
  canvas.width=1024;canvas.height=128;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle=light?'#efece1':'#1d3235';
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 98px sans-serif';
  ctx.fillText(text,512,68,975);
  const map=new T.CanvasTexture(canvas);map.colorSpace=T.SRGBColorSpace;map.anisotropy=4;
  const sign=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshStandardMaterial({map,alphaTest:.3}));
  sign.position.set(...center);sign.rotation.y=yaw;
  sign.receiveShadow=true;
  scene.add(sign);
}

// Keep dimensions in metres along each footprint edge, normal pointing out.
export function facadeDetails(scene,ring,base,height,profile,beam,pane){
  const {design,front,label,levels}=profile;
  const winding=Math.sign(ring.reduce((area,[x,,z],i)=>{
    const [a,,b]=ring[(i+1)%ring.length];
    return area+x*b-z*a;
  },0));
  const steel=0x30383c, trim=0xd9dad3;
  ring.forEach(([a,,b],i)=>{
    const [c,,d]=ring[(i+1)%ring.length],len=Math.hypot(c-a,d-b);
    if(len<.35)return;
    const nx=winding*(d-b)/len,nz=winding*(a-c)/len,yaw=Math.atan2(nx,nz);
    const at=(u,y,v)=>[(a+c)/2+u*nz+v*nx,base+y,(b+d)/2-u*nx+v*nz];
    const box=(u,y,v,w,h,t,col,glass=false)=>(glass?pane:beam)(...at(u,y,v),w,h,t,yaw,col);
    const band=(y,h,col,depth=.12)=>box(0,y,depth/2,len,h,depth,col);
    const level=height/levels;
    const balcony=design==='balcony', gallery=design==='gallery', ribbon=design==='ribbon';
    const red=0xa63828;
    function window(u,y,w,h,v,frame){
      const variation=Math.sin((a+u)*5.37+y*3.184+b*8);
      const tint=variation>.77?0x819297:variation<-.65?0x273336:0x415561;
      box(u,y,v,w+.12,h+.12,.093,frame);
      box(u,y,v+.052,w,h,.025,tint,true);
      box(u,y-h*.5-.06,v+.028,w+.21,.064,.21,frame);
      if(w>1.15)box(u,y,v+.075,.052,h,.055,frame);
      if(w>1.55)box(u,y+h*.21,v+.074,w,.048,.05,frame);
    }
    if(design==='municipal'){
      if(len<2.5)return;
      const n=Math.max(1,Math.floor(len/2.66));
      for(let k=0;k<levels;k++){
        band((k+1)*level-.12,.068,0x514d50);
        for(let j=0;j<n;j++){
          const u=len*((j+.5)/n-.5);
          const w=Math.min(len/n*.6,(j+k)%4===1?1.76:1.19);
          const y=level*(k+.49);
          const blind=((3*i+j*7+k*5)%9)/9;
          box(u,y,.054,w+.21,2.35,.19,0x743d31);
          box(u,y,.156,w,2.14,.035,0x415059,true);
          if(blind>.16)box(u,y+1.07*(1-blind),.189,w,2.14*blind,.051,0x92534a);
          box(u,y-1.113,.186,w+.2,.058,.31,0x50484a);
        }
      }
      return;
    }
    if(design==='sports'){
      const ledge=Math.min(4.15,height*.45);
      band(ledge*.5,ledge,0x192232);
      band(ledge,.09,0x788591,.21);
      for(let y=ledge+.24;y<height;y+=.245)band(y,.026,0x29384a,.08);
      for(let u=-len/2+.18;u<len/2;u+=3.74)box(u,(height+ledge)/2,.051,.044,height-ledge,.094,0x536074);
      if(i===front){
        const logoU=len*.352,logoHeight=height-1.49;
        box(logoU,logoHeight,.18,10.2,.88,.1,trim);
        lettering(scene,label,at(logoU,logoHeight,.25),yaw,9.86,.76,false);
        box(logoU,logoHeight-2.34,.11,3.1,2.18,.14,0x667181);
        box(logoU,logoHeight-2.34,.19,2.98,2.06,.065,0x233244);
        box(-2,3.37,1.38,25,.28,2.9,steel);
        box(-2,3.45,2.84,25,.14,.056,0x67727f);
        for(let j=-2;j<=2;j++)box(j*6-2,1.61,2.64,.145,3.4,.15,steel);
        for(let j=-3;j<=1;j++)window(j*1.21,1.52,1.14,2.78,.16,0x414d59);
        for(const u of [-10,-8.6,8.9,13.7,15.32])window(u,1.84,1.33,1.48,.145,0x8493a3);
      }
      return;
    }
    if(design==='barn'){
      for(let u=-len/2+.075;u<len/2;u+=.19)box(u,height/2,.025,.043,height,.07,0x80281e);
      if(i===front){
        box(0,1.26,.11,2.3,2.52,.2,0xb58658);
        box(0,1.2,.23,1.96,2.4,.08,0x402f23);
        box(0,2.67,.91,3.65,.39,2.08,red);
        box(0,3.13,.16,3.5,.54,.19,trim);
        lettering(scene,label,at(0,3.13,.28),yaw,3.3,.48,false);
      }else if(len>7)window(0,1.88,1.17,1.38,.11,trim);
      return;
    }
    if(len<2.25)return;
    if(design==='arcade'){
      const bays=Math.max(1,Math.round(len/7.4)), w=len/bays;
      for(let j=0;j<bays;j++){
        const u=w*(j+.5)-len/2;
        box(u,height*.4,.08,w-.48,height*.78,.17,0xaebbb3);
        for(let k=1;k<6;k++)box(u,height*.13*k,.177,w-.48,.023,.028,0x798783);
        window(u+(j%2?-.21:.21)*w,height*.43,w*.24,Math.min(1.57,height*.4),.19,steel);
      }
      if(i===front){
        if(label)lettering(scene,label,at(-len*.29,height*.895,.09),yaw,10,Math.min(.95,height*.17),true);
        box(0,2.8,1,7,.17,2.12,steel);
        window(0,1.29,2.8,2.53,.25,steel);
      }
      return;
    }
    if(profile.atrium&&Math.hypot((a+c)/2-profile.atrium[0],(b+d)/2-profile.atrium[2])<2&&len>5){
      const w=len*.49;
      box(-len*.19,level*.47,.045,w,level*.91,.13,0x916749);
      for(let j=0;j<3;j++)for(let k=1;k<levels;k++)
        window(-len*.19+(j-1)*w/3,(k+.5)*level,w/3-.12,level-.22,.36,trim);
      return;
    }
    if(profile.roof_bands_m&&levels===4){
      band(height-1.5,2.88,0xa1a7a6);
      for(let y=height-2.8;y<height;y+=.42)band(y,.035,steel,.14);
    }
    if(gallery)band(height-level*.5,level,steel,.16);
    if(balcony&&len<17)band(height*.5,height-.18,0xd4d1c6);
    const bays=Math.max(1,Math.round(len/(profile.roof_bands_m?3.75:ribbon?1.56:balcony?4.3:3.55))),w=len/bays;
    const deck=(u,y,width,depth)=>{
      box(u,y,depth/2,width,.19,depth,0x999990);
      box(u,y+1.1,depth,width,.056,.055,steel);
      box(u,y+.57,depth,width,.95,.025,0x62767b,true);
      const posts=Math.ceil(width/1.48);
      for(let j=0;j<=posts;j++)box(u+width*(j/posts-.5),y+.56,depth+.02,.045,1.1,.062,steel);
    };
    for(let k=0;k<(profile.roof_bands_m?Math.min(3,levels):levels);k++){
      const y=level*k, shop=gallery&&k===0;
      if((ribbon&&!profile.roof_bands_m)||shop)band(y+level*.52,level*(shop?.93:.59),steel);
      if(gallery&&k>0&&len>10)deck(0,y,len,1.21);
      for(let j=0;j<bays;j++){
        const u=w*(j+.5)-len/2;
        const accent=gallery&&Math.abs(u)<len*.21&&k>0&&k<levels-1;
        const terrace=balcony&&len>17&&j%2===0;
        const full=terrace||shop;
        if(accent)box(u,y+level*.5,.16,w,level,.35,red);
        if(design==='grid'){
          box(u-w/2,y+level/2,.115,.2,level,.24,trim);
          box(u,y+level*.85,.36,w,.16,.83,0xa4503c);
        }
        window(u,y+level*(full?.46:.52),w*(shop?.94:profile.roof_bands_m?.65:ribbon?.87:terrace?.73:.52),
          level*(shop?.84:terrace?.82:ribbon?.49:.47),accent?.38:.18,(ribbon&&!profile.roof_bands_m)||shop?steel:trim);
        if(terrace){
          deck(u,y,w-.2,1.5);
          box(u-w*.47,y+level*.5,.68,.12,level,1.37,0xc4bfb2);
        }
      }
    }
  });
}
