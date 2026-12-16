// Metres per footfall, shared by the simulation and leg animation.
export const stepLength = runBlend => .645 + .655 * runBlend;

const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const approach=(v,t,r,dt)=>v+clamp(t-v,-r*dt,r*dt);
export function gaitVariation(identity=0){
  const seed=n=>{const x=Math.sin(n*127.1+311.7)*43758.5453;return x-Math.floor(x);};
  return {swing:.9+.2*seed(identity*3+1),elbow:.8+.4*seed(identity*3+2),
    lean:(seed(identity*3+3)-.5)*.05,bob:.85+.3*seed(identity*3+4)};
}
export function activityWeights(a){
  return {scan:['wait-bus','yield','look-around'].includes(a)?1:0,browse:a==='browse'?1:0,
    talk:a==='social-pause'?1:0,recover:['recover','rest-home'].includes(a)?1:0};
}
// One update per logical tick, even on blocked/early-return branches.
export function advanceGait(p,metres,dt){
  if(!(dt>0))return;
  const speed=Math.max(0,metres)/dt;
  p.runBlend=approach(p.runBlend,p.activity==='jog'?clamp((speed-1.5)/1.2,0,.85):0,2,dt);
  p.gaitStrength=approach(p.gaitStrength,clamp(speed/1.35,0,1),3,dt);
  p.gait+=Math.max(0,metres)*Math.PI/Math.max(.25,stepLength(p.runBlend)*Math.max(.4,p.gaitStrength));
  const target=activityWeights(p.activity);
  for(const k of Object.keys(target))p.idleWeights[k]=approach(p.idleWeights[k],target[k],2.5,dt);
}

// Independent rotational footstep phase: never count turning as travel.
export function advanceTurn(p,delta,metres,dt){
  const radians=Math.abs(delta),active=metres/dt<.08&&radians/dt>.25;
  p.turnStrength=approach(p.turnStrength,active?clamp(radians/dt*.12,0,.3):0,3,dt);
  if(active)p.turnPhase+=radians*2.5;
}
export function turnToward(yaw,target,dt,rate=2.4){
  const d=Math.atan2(Math.sin(target-yaw),Math.cos(target-yaw));
  return yaw+clamp(d,-rate*dt,rate*dt);
}
