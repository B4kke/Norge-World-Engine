import {lettering} from './landmarks.mjs';
import {rema} from './westPlaza.mjs';

// Use the same frame as the registered GLB, facing out from the glass line.
export function shopfront(scene,beam,glazing,base){
  const {point,angle}=rema;
  for(const [a,b,count] of [[-9.4,8.95,7],[12.04,16.8,2]]){
    for(let i=0;i<count;i++){
      const u=a+(b-a)*(i+.5)/count;
      const [x,z]=point(u,32.833);
      glazing.panel(x,base+1.82,z,(b-a)/count-.058,2.9,-Math.sin(angle),Math.cos(angle),true);
    }
    const [x,z]=point((a+b)/2,32.88);
    beam(x,base+2.78,z,b-a,.059,.068,-angle,0x183d73);
  }
}

// North facade seen from the car park. Distances along registered edges in metres.
// Photo-based estimates for the parapet, gallery rails and directory.
export function northTorg(scene,beam,pane,base){
  function segment(a,b){
    const len=Math.hypot(b[0]-a[0],b[1]-a[1]);
    const c=(b[0]-a[0])/len,s=(b[1]-a[1])/len;
    const yaw=Math.atan2(s,-c);
    const at=(u,y,d)=>[a[0]+c*u+s*d,base+y,a[1]+s*u-c*d];
    const box=(u,y,d,w,h,t,color,glass=false)=>(glass?pane:beam)(...at(u,y,d),w,h,t,yaw,color);
    return {len,at,box,yaw};
  }
  for(const [a,b] of [[[125.8,-162.4],[136.7,-159.7]],[[141.5,-158.2],[146.2,-157.1]]]){
    const {box,len}=segment(a,b);
    for(const h of [3.31,6.24,9.16,12.25]){
      box(len/2,h,1.17,len,.177,2.64,0x838586);
      if(h>12)continue;
      box(len/2,h+1.13,2.45,len,.057,.062,0x53585b);
      const bays=Math.ceil(len/1.32);
      for(let i=0;i<bays;i++){
        box((i+.5)*len/bays,h+.59,2.44,len/bays-.04,.99,.037,0x89989e,true);
        box(i*len/bays,h+.59,2.47,.046,1.11,.071,0x575d60);
      }
      box(len*.48,h+1.26,.1,.96,2.28,.14,0x343637);
      box(len*.48,h+1.34,.19,.86,1.92,.025,0x414f55,true);
    }
  }
  const end=segment([119.3,-168.2],[126.8,-166.3]);
  const w=end.len;
  end.box(w/2,6.8,.142,w,7.61,.26,0xc59341);
  for(let j=0;j<40;j++)end.box((j+.5)*w/40,6.8,.295,.028,7.61,.047,0x986931);
  end.box(w*.56,6.94,.32,1.65,5.95,.19,0x343637);
  for(let i=0;i<3;i++)end.box(w*.56,5.14+1.84*i,.433,1.42,1.63,.07,0x435463,true);
  end.box(w/2,12.06,.131,w,2.87,.24,0x505456);
  for(let i=0;i<20;i++)end.box((i+.5)*w/20,12.06,.268,.025,2.87,.036,0x393f42);
  const {at,yaw,box,len}=segment([137.8,-164.5],[142.8,-163.2]);
  box(len/2,7.6,.13,len,15.03,.33,0x858380);
  for(let i=0;i<20;i++)box(len/2,.91+i*.72,.304,len,.022,.022,0x656462);
  box(3.05,8.32,.36,2.87,11.72,.16,0x373530);
  for(let i=0;i<76;i++)box(3.05,2.6+i*.152,.461,2.87,.048,.04,0x504741);
  for(const [i,name] of ['Nannestad Torg','Fargenes','Vinmonopolet','Nille','APOTEK 1'].entries()){
    const y=12.46-i*1.27;
    box(3.05,y,.53,2.67,i===0?1.52:.88,.126,i?0xd4d2c9:0x223b3b);
    lettering(scene,name,at(3.05,y,.61),yaw,2.48,.49,!i);
  }
}

// East edge of the DOM volumes at the municipal library. Screen detail and
// spacing are estimates. Keep separate from the underlying collision outlines.
export function municipalEntry(beam,pane,ground){
  const yaw=Math.atan2(34,19),c=Math.cos(yaw),s=Math.sin(yaw);
  const at=(u,d)=>[-46+u*c+d*s,325-u*s+d*c];
  const base=ground(...at(23,1));
  const panel=(u,y,d,w,h,t,col,glazed=false)=>{
    const [x,z]=at(u,d);
    (glazed?pane:beam)(x,base+y,z,w,h,t,yaw,col);
  };
  panel(32.6,2,-2,15.1,4.8,4.22,0x39383b);
  for(let i=0;i<5;i++)panel(29+i*.96,1.68,.182,.9,3,.057,0x384849,true);
  panel(32.6,6.88,-2,15.18,5.74,4.78,0x603a34);
  for(let i=0;i<42;i++){
    const u=25.14+i*.363;
    panel(u,6.88,.527,.068,5.78,.303,0xad624d);
    panel(u+.18,6.88,.418,.15,5.67,.04,i%3?0x80463a:0x914937);
  }
  panel(32.6,9.8,.24,15.31,.124,1,0x894e40);
  for(const u of [27,33.8,36.4]){
    panel(u,.305,4.05,2,.57,.54,0x754a32);
    for(let j=0;j<5;j++)panel(u,.625,3.85+.102*j,2.07,.065,.09,0xad7956);
  }
}
