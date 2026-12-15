// Reduced-order NPC vehicle dynamics. SI units, deterministic 60 Hz.
 // The player retains the full four-wheel solver; distant traffic does not
// pay the cost of four tire contact patches. Path tracking is still kinematic.
import {VEHICLE_MODELS,roadConditions} from './vehiclePhysics.mjs';
const clamp=(v,l,h)=>Math.max(l,Math.min(h,v));
const G=9.81;
export function npcVehicle(id,index=0){
  const p=VEHICLE_MODELS[id],coach=id.endsWith('bus');
  const variation=((Math.imul(index+1,2654435761)>>>0)/4294967296);
  return {coach,wheelbase:p?.wheelbase??5.9,track:p?.trackFront??2.05,
    cg:p?.cgHeight??1.05,mass:p?.mass??12500,
    power:p?.motorPower??(p?.peakTorque??900)*220,
    cruiseScale:.89+.11*variation,accel:coach?.95:1.35+.4*variation,
    jerk:coach?.85:1.8,brake:coach?3.5:5.5,steerLimit:p?.maxSteerAngle??.52};
}
export function npcState(){return {accel:0,steer:0,pitch:0,roll:0,heave:0};}
export function routeCurvature(path,m,span=3){
  const start=Math.max(0,m-span),end=Math.min(path.length,m+span);
  if(end-start<.01)return 0;
  const d=path.pose(end).yaw-path.pose(start).yaw;
  return Math.atan2(Math.sin(d),Math.cos(d))/(end-start);
}
export function npcStep(state,vehicle,{m,speed,target,dt,cap=Infinity,grade=0,curvature=0,wet=0,surface='asphalt'}){
  const h=clamp(dt,0,.05);
  if(!h)return {m,speed};
  const mu=roadConditions(surface==='gravel'?'gravel':'asphalt',wet).mu;
  const lat=speed*speed*curvature;
  // Leave a safety margin below the friction circle, even while cornering.
  const grip=Math.sqrt(Math.max(0,(mu*G*.85)**2-lat*lat));
  const gravity=G*clamp(grade,-.35,.35);
  const traction=Math.min(vehicle.accel,vehicle.power/(vehicle.mass*Math.max(speed,3)),grip);
  const braking=Math.min(vehicle.brake,grip);
  const netAccel=Math.max(0,traction-gravity);
  const netBrake=Math.max(.1,braking+gravity);
  const error=Math.max(0,target)-speed;
  const desired=clamp(error*1.3,-netBrake,netAccel);
  // Emergency/hard-limit response is not delayed by comfort jerk control.
  const emergency=error<-Math.max(2,speed*.35)||cap-m<speed*speed/(2*netBrake)+.5;
  const lower=state.accel-(emergency?12:vehicle.jerk)*h;
  state.accel=clamp(clamp(desired,lower,state.accel+vehicle.jerk*h),-netBrake,netAccel);
  if(speed<=.02&&target<=.02){speed=0;state.accel=0;}
  let next=Math.max(0,speed+state.accel*h);
  let end=m+(speed+next)*.5*h;
  if(end>=cap&&cap>=m){end=cap;next=0;state.accel=0;}
  // A proportional response can overshoot near zero; never move backward.
  const rack=clamp(Math.atan(vehicle.wheelbase*curvature),-vehicle.steerLimit,vehicle.steerLimit);
  state.steer+=clamp(rack-state.steer,-1.8*h,1.8*h);
  const blend=1-Math.exp(-h*7);
  const pitch=clamp(state.accel*vehicle.cg*.025,-.085,.085);
  const roll=clamp(lat*vehicle.cg*.021,-.11,.11);
  state.pitch+=(pitch-state.pitch)*blend;state.roll+=(roll-state.roll)*blend;
  return {m:end,speed:next};
}
export function npcWheelPose(state,vehicle){
  const d=state.steer;
  if(Math.abs(d)<1e-6)return {steerL:0,steerR:0};
  const radius=vehicle.wheelbase/Math.abs(Math.tan(d)),sign=Math.sign(d);
  const inner=sign*Math.atan(vehicle.wheelbase/Math.max(.5,radius-vehicle.track/2));
  const outer=sign*Math.atan(vehicle.wheelbase/(radius+vehicle.track/2));
  return d>0?{steerL:outer,steerR:inner}:{steerL:inner,steerR:outer};
}
