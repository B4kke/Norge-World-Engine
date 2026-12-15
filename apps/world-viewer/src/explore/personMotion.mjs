import { stepLength } from './gait.mjs';
import * as T from 'three/webgpu';

// MakeHuman's bones have local axes specific to each joint. Compose rotations
// in the model's rest frame, then map the change back to the parent frame.
const up=new T.Vector3(0,1,0),right=new T.Vector3(1,0,0),ahead=new T.Vector3(0,0,1);
const tau=2*Math.PI;
const clamp=T.MathUtils.clamp;
export function makeMotion(rig,variation=0){
  const fieldRig=rig.has('chest')&&rig.has('boot.L');
  const names={upperleg01:'thigh',lowerleg01:'shin',foot:'boot',upperarm01:'upperarm',lowerarm01:'forearm',wrist:'hand'};
  const q=new T.Quaternion();
  function joint(name){
    const bone=rig.get(name);
    if(!bone)throw Error('Manglende ledd i personmodell '+name);
    const inverse=bone.parent.getWorldQuaternion(new T.Quaternion()).invert();
    const rest=bone.quaternion.clone();
    const x=right.clone().applyQuaternion(inverse);
    const y=up.clone().applyQuaternion(inverse);
    const z=ahead.clone().applyQuaternion(inverse);
    return (pitch=0,roll=0,yaw=0)=>{
      const rot=bone.quaternion;
      rot.setFromAxisAngle(y,yaw);
      if(pitch)rot.multiply(q.setFromAxisAngle(x,pitch));
      if(roll)rot.multiply(q.setFromAxisAngle(z,roll));
      rot.multiply(rest);
    };
  }
  const eyes=fieldRig?[]:[joint('eye.L'),joint('eye.R')];
  const head=joint('head'),spine=joint(fieldRig?'chest':'spine04');
  const position=name=>rig.get(name).getWorldPosition(new T.Vector3());
  const sides=['L','R'].map((suffix,i)=>{
    const side=name=>joint((fieldRig?names[name]:name)+'.'+suffix);
    const sign=i?-1:1;
    if(!fieldRig)for(let finger=2;finger<=5;finger++){
      side('finger'+finger+'-1')(0,-sign*.285);
      side('finger'+finger+'-2')(0,-sign*.51);
      side('finger'+finger+'-3')(0,-sign*.24);
    }
    return {sign,thigh:side('upperleg01'),knee:side('lowerleg01'),foot:side('foot'),
      shoulder:side('upperarm01'),elbow:side('lowerarm01'),hand:side('wrist')};
  });
  const [hip,knee,ankle]=['upperleg01','lowerleg01','foot'].map(name=>position((fieldRig?names[name]:name)+'.L'));
  const length=hip.y-ankle.y;
  const thighLength=hip.distanceTo(knee),shinLength=knee.distanceTo(ankle);
  const firstRest=Math.atan2(knee.z-hip.z,hip.y-knee.y),secondRest=Math.atan2(ankle.z-knee.z,knee.y-ankle.y);
  const bodyHeight=position('head').y-hip.y+.14;
  // Deterministic per-person gait variation (amplitude/lean/bob), so a crowd
  // does not move in lockstep.
  const seeded=n=>{const x=Math.sin(n*127.1+311.7)*43758.5453;return x-Math.floor(x);};
  const varSwing=.9+.2*seeded(variation*3+1),varElbow=.8+.4*seeded(variation*3+2),
    varLean=(seeded(variation*3+3)-.5)*.05,varBob=.85+.3*seeded(variation*3+4);
  const boneName=(base,suffix)=>(fieldRig?names[base]:base)+'.'+suffix;
  const spineName=fieldRig?'chest':'spine04';
  function anchors(){
    const at=name=>position(name);
    const hipL=at(boneName('upperleg01','L')),hipR=at(boneName('upperleg01','R'));
    const toeFor=suffix=>{
      const a=at(boneName('foot',suffix));
      if(fieldRig)return rig.get('boot.'+suffix).localToWorld(new T.Vector3(0,.17,0));
      const k=at(boneName('lowerleg01',suffix));
      const dir=new T.Vector3(a.x-k.x,0,a.z-k.z);
      if(dir.lengthSq()<1e-8)dir.set(0,0,1);dir.normalize();
      return a.clone().addScaledVector(dir,.17);
    };
    const out={
      pelvis:hipL.clone().add(hipR).multiplyScalar(.5),
      chest:at(boneName('upperarm01','L')).lerp(at(boneName('upperarm01','R')),.5),
      head:at('head').add(new T.Vector3(0,.1,0)),
    };
    for(const suffix of ['L','R']){
      out['shoulder'+suffix]=at(boneName('upperarm01',suffix));
      out['elbow'+suffix]=at(boneName('lowerarm01',suffix));
      out['hand'+suffix]=at(boneName('wrist',suffix));
      out['hip'+suffix]=suffix==='L'?hipL:hipR;
      out['knee'+suffix]=at(boneName('lowerleg01',suffix));
      out['ankle'+suffix]=at(boneName('foot',suffix));
      out['toe'+suffix]=toeFor(suffix);
    }
    return Object.fromEntries(Object.entries(out).map(([k,v])=>[k,v.toArray()]));
  }
  // Ragdoll support: orient each bone from its rest direction to the ragdoll
  // particle direction (world-frame delta, applied in the parent frame like
  // grip()). Rest directions are captured from the bind pose at construction.
  const restAnchors=anchors();
  const ragEntries=[
    [spineName,'pelvis','chest'],['head','chest','head'],
  ];
  for(const suffix of ['L','R']){
    ragEntries.push(
      [boneName('upperleg01',suffix),'hip'+suffix,'knee'+suffix],
      [boneName('lowerleg01',suffix),'knee'+suffix,'ankle'+suffix],
      [boneName('foot',suffix),'ankle'+suffix,'toe'+suffix],
      [boneName('upperarm01',suffix),'shoulder'+suffix,'elbow'+suffix],
      [boneName('lowerarm01',suffix),'elbow'+suffix,'hand'+suffix],
      [boneName('wrist',suffix),'hand'+suffix,null],
    );
  }
  const ragDirLocals=ragEntries.map(([boneName2,from,to])=>{
    const bone=rig.get(boneName2);
    const dir=new T.Vector3().fromArray(restAnchors[to??from]).sub(new T.Vector3().fromArray(restAnchors[from]));
    if(to===null)dir.sub(new T.Vector3().fromArray(restAnchors[from==='handL'?'elbowL':'elbowR']));
    dir.normalize();
    const restQ=bone.getWorldQuaternion(new T.Quaternion());
    return dir.applyQuaternion(restQ.invert());
  });
  const ragTurn=new T.Quaternion(),ragPrev=new T.Quaternion(),ragFrame=new T.Quaternion();
  const ragFrom=new T.Vector3(),ragTo=new T.Vector3(),ragDir=new T.Vector3();
  function ragdollPose(P,weight=1){
    ragEntries.forEach(([boneName2,from,to],idx)=>{
      const bone=rig.get(boneName2);
      if(!bone?.parent)return;
      ragFrom.fromArray(P[from]);
      if(to)ragTo.fromArray(P[to]);else ragTo.fromArray(P[from==='handL'?'handL':'handR'])
        .sub(ragFrom.fromArray(P[from==='handL'?'elbowL':'elbowR'])).add(ragFrom);
      ragDir.subVectors(ragTo,ragFrom);
      if(ragDir.lengthSq()<1e-10)return;
      ragDir.normalize();
      const curDir=ragDirLocals[idx].clone().applyQuaternion(bone.getWorldQuaternion(new T.Quaternion()));
      if(curDir.lengthSq()<1e-10)return;
      ragTurn.setFromUnitVectors(curDir.normalize(),ragDir);
      bone.parent.getWorldQuaternion(ragFrame);
      ragPrev.copy(ragFrame).invert().multiply(ragTurn).multiply(ragFrame);
      bone.quaternion.slerp(ragPrev.multiply(bone.quaternion),weight);
    });
  }
  return {
    walk(phase,strength,clock,runBlend=0,crouch=0,activity='walk'){
      // Brief changes of fixation between longer holds. Both eyes track
      // together, subtly countering the idle turn of the head.
      const gaze=T.MathUtils.smoothstep(Math.sin(clock*1.47),-.065,.065);
      const glance=.048*(gaze-.5)-.062*Math.sin(clock*.83);
      for(const eye of eyes)eye(.012*Math.sin(clock*.91),0,glance);
      const step=phase/tau-Math.floor(phase/tau);
      const energy=Math.min(1,strength);
      const roll=Math.sin(phase)*energy,twist=Math.cos(phase)*energy;
      const dip=length*((.013+.044*Math.cos(phase)**2)*energy*varBob+.42*crouch);
      // Load the hips and fold forward during the push back to standing.
      spine(.64*crouch+(.055+.12*runBlend+varLean)*energy+.006*Math.sin(clock*1.8)+.02*energy*Math.cos(2*phase)+.012*(1-energy)*Math.sin(clock*1.15),-.045*roll,-.13*twist);
      head(-.32*crouch-.042*energy+.021*Math.sin(clock*1.6)-.012*energy*Math.sin(2*phase+1.1),.032*roll,.09*twist+.105*Math.sin(clock*.83));
      for(const limb of sides){
        const {sign}=limb;
        const t=(step+(sign<0?.5:0))%1;
        // During the support phase the sole travels backward at the speed
        // of the walker. During recovery the knee flexes and the toe clears.
        const support=.54-.19*runBlend, u=Math.max(0,(t-support)/(1-support));
        const swing=Math.sin(Math.PI*u);
        const reach=support*stepLength(runBlend)*strength;
        const travel=t<=support?1-2*t/support:-Math.cos(Math.PI*u);
        const z=reach*travel+.09*crouch;
        const vertical=length-dip-length*(.135+.13*runBlend)*swing*energy;
        const span=Math.min(thighLength+shinLength,Math.hypot(vertical,z));
        const bend=Math.acos(clamp((span*span-thighLength**2-shinLength**2)/(2*thighLength*shinLength),-1,1));
        const pitch=Math.atan2(z,vertical)+Math.atan2(shinLength*Math.sin(bend),thighLength+shinLength*Math.cos(bend));
        limb.thigh(firstRest-pitch,-sign*(.125-.035*energy*Math.cos(phase+(sign<0?Math.PI:0))));
        limb.knee(bend+secondRest-firstRest);
        // Foot roll: heel strike toe-up, flat through mid-stance, heel rise
        // plantarflexion at toe-off; swing carry keeps the .39 dorsiflexion.
        const stanceRoll=t<=support
          ?-.28*Math.max(0,1-t/(.22*support+.001))+.42*T.MathUtils.smoothstep((t-.62*support)/(.38*support),0,1)
          : .42*(1-T.MathUtils.smoothstep(u,0,.23))-.28*T.MathUtils.smoothstep(u,.78,1);
        limb.foot(pitch-bend-secondRest+.39*swing*energy+stanceRoll*energy);
        // Arm swing opposite the same-side leg; elbow flexion peaks as the
        // arm carries forward (flexTerm), with per-person amplitude variation.
        const flexTerm=Math.pow(Math.max(0,-sign*Math.cos(phase)),1.2);
        const sidePhase=phase+(sign<0?Math.PI:0);
        limb.shoulder(-.52*crouch+(fieldRig?.49:.68)*varSwing*(1+.37*runBlend)*sign*twist+(fieldRig?0:.095)
          +.03*(1-energy)*Math.sin(clock*1.25+(sign<0?Math.PI:0)),
          -sign*((fieldRig?.17:.22)+.05*energy*Math.sin(sidePhase+1.2)));
        limb.elbow(fieldRig?.06-.32*crouch-energy*(.23+.32*varElbow*flexTerm)-.63*runBlend:
          .2+energy*(.1+.38*varElbow*flexTerm)+.18*runBlend*flexTerm);
        limb.hand(.09+.16*flexTerm*energy,sign*.07,sign*.11);
      }
      // Distinct idle activity poses are procedural, not captured animations.
      if(energy<.1){
        if(activity==='wait-bus'||activity==='yield')head(.02,0,.35*Math.sin(clock*.61));
        else if(activity==='browse'){head(.23,0,.15*Math.sin(clock*.7));spine(.055);}
        else if(activity==='social-pause'){
          head(-.025,0,.18*Math.sin(clock*.9));
          sides[0].shoulder(-.48-.12*Math.sin(clock*1.7),-.35);sides[0].elbow(.73+.16*Math.cos(clock*1.5));
        }else if(activity==='recover'){spine(.12);head(.12);}
      }
      return dip;
    },
    // Grip a wheel in the same metric frame as the seated figure. Solve once
    // per driver rather than retargeting its arm chain on every frame.
    grip(wheel,radius){
      for(const {sign} of sides){
        const side=sign===1?'L':'R';
        const target=new T.Vector3(sign*radius*.97,radius*.12,0)
          .applyQuaternion(wheel.quaternion).add(wheel.position);
        const palm='finger3-1.'+side;
        const chain=['lowerarm01.','upperarm01.'].map(s=>rig.get(s+side));
        const turn=new T.Quaternion(),prev=new T.Quaternion(),frame=new T.Quaternion();
        for(let pass=0;pass<12;pass++){
          for(const joint of chain){
            const origin=joint.getWorldPosition(new T.Vector3());
            const from=position(palm).sub(origin).normalize();
            const to=target.clone().sub(origin).normalize();
            turn.setFromUnitVectors(from,to);
            joint.parent.getWorldQuaternion(frame);
            prev.copy(frame).invert().multiply(turn).multiply(frame);
            joint.quaternion.premultiply(prev);
          }
        }
        for(let i=2;i<=5;i++){
          joint('finger'+i+'-1.'+side)(0,-sign*.65);
          joint('finger'+i+'-2.'+side)(0,-sign*.84);
          joint('finger'+i+'-3.'+side)(0,-sign*.48);
        }
      }
    },
    seated(coach){
      spine(coach?.08:.035);
      head(-.03);
      for(const limb of sides){
        const {sign}=limb;
        limb.thigh(coach?-1.47:-1.72,-sign*.105);
        limb.knee(coach?1.17:1.02);
        limb.foot(.43);
        limb.shoulder(coach?-.52:-.79,-sign*.735);
        limb.elbow(coach?-.53:-.38);
        limb.hand(.17,sign*.05);
      }
      return {seatY:hip.y,bodyHeight};
    },
    anchors,ragdollPose,
  };
}
