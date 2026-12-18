export const WEATHER_KEY='nwe.explore.weather.v1';
export const DEFAULT_WEATHER=Object.freeze({wind:5,volume:.58});
const clamp=(n,a,b)=>Math.min(b,Math.max(a,n));
function number(value,fallback,min,max){
  if((typeof value!=='number'&&typeof value!=='string')||String(value).trim()===''||!Number.isFinite(Number(value)))return fallback;
  return clamp(Number(value),min,max);
}
export function weatherSettings(wind,volume){
  return {wind:number(wind,DEFAULT_WEATHER.wind,0,18),volume:number(volume,DEFAULT_WEATHER.volume,0,1)};
}
export function windAt(time,x,z,metersPerSecond){
  const t=Number.isFinite(time)?time:0, phase=t*.71+x*.018+z*.013;
  return weatherSettings(metersPerSecond).wind*(.74+.19*Math.sin(phase)+.07*Math.sin(t*1.69+x*.038-z*.04));
}
export function audioMix(mode,wind,height,speed){
  const w=clamp(Number.isFinite(wind)?wind:0,0,25);
  const s=clamp(Number.isFinite(speed)?Math.abs(speed):0,0,55);
  const airborne=mode==='drone'?1:0, car=mode==='car'?1:0;
  const above=clamp(Number.isFinite(height)?height:0,0,260);
  return {
    wind:clamp((w*.014+airborne*(above*.00028+s*.004))*(car?.38:1),0,.52),
    rustle:clamp(w*.0076*(airborne?Math.max(.04,1-above*.027):car?.25:1),0,.16),
    engine:car?(.045+s*.006):0, road:car?Math.min(.23,s*.009):0,
    rotor:airborne?(.028+s*.0015):0, rpm:car?(32+3.8*s):(92+s*2.1),
  };
}
export function footstepCounter(){
  let previous=0;
  return (mode,steps)=>{
    const current=mode==='walk' && Number.isFinite(steps)?Math.floor(steps):0;
    const landed=current>previous;
    previous=current;
    return landed;
  };
}
