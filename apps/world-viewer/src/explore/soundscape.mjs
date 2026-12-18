// Original procedural foley and acoustics. No third-party sound recordings.
const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
const finite=(n,fallback=0)=>Number.isFinite(n)?n:fallback;
export function driveAcoustics(speed,vehicle={}){
  const v=Math.abs(finite(speed));
  const electric=vehicle.kind==='ev';
  const rpm=clamp(finite(vehicle.rpm,electric?v*145:780+v*110),0,electric?17000:7600);
  let load=clamp(Math.abs(finite(vehicle.driveForce))/6500,0,1);
  if(finite(vehicle.shiftTimer)>0)load*=.22;
  const loose=['grass','gravel','offroad','snow'].includes(vehicle.surface);
  const wet=loose?0:clamp(finite(vehicle.wetness,vehicle.surface==='wet-asphalt'?1:0),0,1);
  const lateral=Math.abs(finite(vehicle.v));
  const slip=clamp(Math.max(finite(vehicle.tireSlip)*.78,(lateral-.32)*.19)+(vehicle.handbrake?.20:0)+(vehicle.absActive?.10:0),0,.9)*clamp(v/8,0,1);
  return {
    pulse:electric ? clamp(34+rpm*.030,34,530) : clamp(rpm/30,24,254),
    motor:electric ? Math.min(.053, rpm*.00001)*(1+1.5*load) : .055+.115*load,
    induction:electric?.006*load:.006+.037*load,
    road:Math.min(.24,v*(loose?.015:.009))*(1+.13*wet),
    tireHz:loose?310:640+510*wet,
    slip:slip*(loose?.14:.20),
  };
}

export function passingTraffic(listener,traffic=[]){
  const heading=finite(listener.yaw);
  return traffic.map(actor=>{
    const dx=actor.x-listener.x,dz=actor.z-listener.z,dy=finite(actor.y)-finite(listener.y);
    const d=Math.hypot(dx,dy,dz);
    const speed=clamp(finite(actor.speed),0,36);
    const approach=d>1?-speed*(Math.sin(finite(actor.yaw))*dx-Math.cos(finite(actor.yaw))*dz)/d:0;
    // Relative velocity within realistic bounds. Avoid a pitch jump at the listener.
    const doppler=343/(343-clamp(approach,-34,34));
    const attenuation=1/(1+(d/8)**1.75);
    const pan=clamp((dx*Math.cos(heading)+dz*Math.sin(heading))/Math.max(3,d),-.92,.92);
    return {id:actor.id,d,pan,rate:clamp((actor.coach?.73:1)*(.76+speed*.027)*doppler,.45,2),
      level:attenuation*(actor.coach?.18:.12)*(.22+speed*.065)*(listener.mode==='car'?.52:1),
      cutoff:clamp(5200/(1+d*.085),270,5000)};
  }).filter(actor=>actor.d<105).sort((a,b)=>a.d-b.d).slice(0,4);
}

export function randomGenerator(seed){
  return ()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296)*2-1;
}

function pulse(t,center,width){
  return Math.max(0,1-Math.abs(t-center)/width)**2;
}
export function footfallPCM(surface,rate,seed){
  const pcm=new Float32Array(Math.round(.32*rate));
  const rand=randomGenerator(seed);
  const hard=surface==='asphalt'||surface==='road';
  const loose=surface==='gravel';
  const grit=[];
  for(let i=0;i<(hard?8:loose?35:22);i++)grit.push({t:.009+(rand()+1)*.096,frequency:(hard?700:loose?1400:900)+(rand()+1)*990,
    strength:(rand()+1)*(loose?.14:hard?.07:.085)});
  let bass=0, mid=0;
  for(let i=0;i<pcm.length;i++){
    const t=i/rate, white=rand();
    bass+=.052*(white-bass);mid+=.24*(white-mid);
    // Heel and toe are separate sole impacts. A soft ground heel has less snap.
    const hit=t<.072 ? Math.sin(2*Math.PI*(hard?74:59)*t)*Math.exp(-t*(hard?52:35))*Math.min(1,t/.003) : 0;
    const toeT=t-.073;
    const toe=toeT>0?Math.sin(2*Math.PI*89*toeT)*Math.exp(-toeT*63)*Math.min(1,toeT/.004):0;
    const contact=(hard?.44:.38)*hit+.12*toe;
    const sole=bass*(hard?.49:.35)*pulse(t,.018,.024)+mid*(hard?.08:.29)*pulse(t,.116,hard?.032:.10);
    let particles=0;
    for(const g of grit){
      const dt=t-g.t;
      if(dt>0&&dt<.024)particles+=g.strength*Math.min(1,dt/.002)*Math.exp(-dt*(loose?205:160))*
        (Math.sin(dt*2*Math.PI*g.frequency)*.67+(white-mid)*.33);
    }
    pcm[i]=clamp(contact+sole+particles,-1,1)*Math.min(1,t/.003,(pcm.length-1-i)/64);
  }
  return pcm;
}
