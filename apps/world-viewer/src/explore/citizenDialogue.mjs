// Presentation-only dialogue. Provider output can never change simulation state.
// The caller must explicitly inject an optional local provider; no network calls here.
const topics=new Set(['greeting','destination','weather']);
export function dialogueContext(p,topic,weather={}){
  return Object.freeze({topic:topics.has(topic)?topic:'greeting',role:p.role,intent:p.intent,
    activity:p.activity,attention:p.brain?.attention?.kind??null,rain:Number(weather.rain)>.5});
}
export function localDialogue(ctx){
  if(ctx.attention==='traffic')return 'Pass på trafikken!';
  if(ctx.topic==='weather')return ctx.rain?'Det er godt å ha regnjakke i dag.':'Fint å være ute en tur.';
  if(ctx.topic==='destination'){
    const lines={home:'Jeg er på vei hjem.',transit:'Jeg skal mot holdeplassen.',work:'Jeg er på vei til et arbeidsmål.',retail:'Jeg skal en tur for å handle.',social:'Jeg håper å møte noen.',exercise:'Jeg er ute og trener.'};
    return Object.hasOwn(lines,ctx.intent)?lines[ctx.intent]:'Jeg er bare ute og går.';
  }
  return ctx.activity==='wait-bus'?'Hei! Jeg venter på bussen.':'Hei! Ha en fin dag.';
}
export async function dialogueReply(ctx,provider=null){
  const fallback=localDialogue(ctx);
  if(typeof provider!=='function')return fallback;
  let timeout;
  const controller=new AbortController();
  try{
    const result=await Promise.race([Promise.resolve().then(()=>provider(ctx,{signal:controller.signal})),new Promise(resolve=>{timeout=setTimeout(()=>{controller.abort();resolve(null);},1500);})]);
    if(typeof result==='string'&&result.trim()&&result.length<=240)return result.trim();
  }catch{}finally{clearTimeout(timeout);}
  return fallback;
}
