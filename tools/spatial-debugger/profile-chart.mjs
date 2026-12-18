const palette={
  model:['Modell','#ffffff'],'photo-5997':['Foto 5997','#ffb754'],'photo-5679':['Foto 5679','#ff9390'],
  'dom-416':['DOM 416','#76e7c3'],'dom-417':['DOM 417','#a6df76'],
  'lidar-416':['Laser 416','#70b8ff'],'lidar-417':['Laser 417','#cd9eff'],
  'dtm-416':['DTM 416','#c3aa87'],'dtm-417':['DTM 417','#b4bdcc']
};
export function drawProfile(root,profile){
  root.replaceChildren();
  if(!profile)return;
  const info=document.createElement('small'),legend=document.createElement('div');
  info.textContent='Snitt på '+profile.width+' m · høyde over '+profile.base+' m NN2000';
  const canvas=document.createElement('canvas');
  canvas.width=720;canvas.height=320;canvas.setAttribute('aria-label',info.textContent);
  const ctx=canvas.getContext('2d');
  const series=Object.entries(palette).filter(([k])=>profile.series[k]?.some(Number.isFinite));
  const enabled=new Set(series.map(([k])=>k));
  const values=series.flatMap(([k])=>profile.series[k]).filter(Number.isFinite);
  const low=Math.floor(Math.min(0,...values)),high=Math.ceil(Math.max(1,...values));
  const y=z=>285-(z-low)/(high-low)*255;
  function paint(){
    ctx.clearRect(0,0,720,320);ctx.font='26px system-ui';
    for(const z of [low,(low+high)/2,high]){
      ctx.fillStyle='#bad0db';ctx.fillText(z+' m',0,y(z)+8);
      ctx.fillStyle='#42606f';ctx.fillRect(100,y(z),610,2);
    }
    for(const [k,[,color]] of [...series].reverse()){
      if(!enabled.has(k))continue;
      const line=profile.series[k];
      ctx.strokeStyle=ctx.fillStyle=color;ctx.lineWidth=k==='model'?5:4;
      ctx.setLineDash(k==='model'?[14,9]:[]);
      let prev=null;
      line.forEach((z,i)=>{
        if(!Number.isFinite(z)){prev=null;return;}
        const x=106+595*i/(line.length-1);
        if(prev){ctx.beginPath();ctx.moveTo(...prev);ctx.lineTo(x,y(z));ctx.stroke();}
        ctx.fillRect(x-3,y(z)-3,6,6);prev=[x,y(z)];
      });
    }
  }
  for(const [k,[name,color]] of series){
    const b=document.createElement('button');
    b.textContent=name;b.style.color=color;b.setAttribute('aria-pressed','true');
    b.onclick=()=>{if(enabled.has(k))enabled.delete(k);else enabled.add(k);
      b.setAttribute('aria-pressed',String(enabled.has(k)));paint();};
    legend.append(b);
  }
  root.append(info,canvas,legend);paint();
}
