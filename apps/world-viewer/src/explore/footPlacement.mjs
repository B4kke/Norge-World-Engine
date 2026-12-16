// Two-link leg correction for Eirik, in the viewer's metre frame. The
// travel controller owns x/z. Only the rendered hips and bones are adjusted.
import {Vector3,Quaternion,MathUtils} from 'three/webgpu';

const point=bone=>bone.getWorldPosition(new Vector3());
const rotation=bone=>bone.getWorldQuaternion(new Quaternion());
const setWorld=(bone,q)=>bone.quaternion.copy(rotation(bone.parent).invert().multiply(q));

function aim(bone,child,target){
  const origin=point(bone);
  const from=point(child).sub(origin).normalize();
  const to=target.clone().sub(origin).normalize();
  setWorld(bone,new Quaternion().setFromUnitVectors(from,to).multiply(rotation(bone)));
}

export function footPlacement(rig,floor,{names=['thigh','shin','boot'],heel=-.08,toe=.20}={}){
  const legs=['L','R'].map(side=>{
    const [hip,knee,ankle]=names.map(name=>rig.get(name+'.'+side));
    if(!hip||!knee||!ankle)throw Error('Unsupported foot placement rig');
    const rest=rotation(ankle).invert();
    // Sole limits relative to the ankle from the boot sections in eirik.py.
    const sole=z=>new Vector3(0,floor-point(ankle).y,z).applyQuaternion(rest);
    return {hip,knee,ankle,rest,heel:sole(heel),toe:sole(toe),
      a:point(hip).distanceTo(point(knee)),b:point(knee).distanceTo(point(ankle))};
  });

  return function place(root,ground,phase,run,strength){
    const forward=new Vector3(0,0,1).applyQuaternion(root.quaternion);
    const right=new Vector3(1,0,0).applyQuaternion(root.quaternion);
    let lower=0;
    for(const [index,leg] of legs.entries()){
      const {hip,ankle,heel,toe,rest,a,b}=leg;
      const target=point(ankle),q=rotation(ankle);
      const cycle=phase/(2*Math.PI)+index*.5;
      const phase01=cycle-Math.floor(cycle);
      const support=.54-.19*run;
      // Fade out in swing, preserving the airborne interval of running.
      const swing=MathUtils.smoothstep(phase01,support,support+.12)*
        (1-MathUtils.smoothstep(phase01,.88,1))*strength;
      const height=(axis,d)=>ground(target.x+axis.x*d,target.z+axis.z*d);
      const along=(height(forward,.20)-height(forward,-.08))/.28;
      const across=(height(right,.055)-height(right,-.055))/.11;
      const normal=new Vector3(0,1,0).addScaledVector(forward,-MathUtils.clamp(along,-.45,.45))
        .addScaledVector(right,-MathUtils.clamp(across,-.4,.4)).normalize();
      const tilt=new Quaternion().setFromUnitVectors(new Vector3(0,1,0),normal);
      const roll=q.clone().multiply(rest).premultiply(root.quaternion.clone().invert());
      // Preserve authored heel/toe pitch while removing lateral leg roll.
      const pitch=-Math.asin(MathUtils.clamp(new Vector3(0,0,1).applyQuaternion(roll).y,-1,1));
      const planted=tilt.multiply(new Quaternion().setFromAxisAngle(right,pitch))
        .multiply(root.quaternion).multiply(rest.clone().invert());
      q.slerp(planted,1-swing);
      const gap=offset=>{
        const p=offset.clone().applyQuaternion(q).add(target);
        return p.y-ground(p.x,p.z);
      };
      const error=.004-Math.min(gap(heel),gap(toe));
      target.y+=MathUtils.clamp(error>0?error:error*(1-swing),-.18,.18);
      leg.target=target;
      leg.orientation=q;
      const delta=point(hip).sub(target);
      const reach=Math.sqrt(Math.max(0,(a+b-.002)**2-delta.x**2-delta.z**2));
      lower=Math.max(lower,(delta.y-reach)*(1-swing));
    }
    root.position.y-=Math.min(.17,lower);
    for(const {hip,knee,ankle,a,b,target,orientation} of legs){
      const start=point(hip),axis=target.clone().sub(start);
      const span=MathUtils.clamp(axis.length(),Math.abs(a-b)+.001,a+b-.0001);
      axis.normalize();
      const along=(a*a-b*b+span*span)/(2*span);
      const bend=forward.clone().addScaledVector(axis,-axis.dot(forward)).normalize();
      const pole=start.addScaledVector(axis,along).addScaledVector(bend,Math.sqrt(Math.max(0,a*a-along*along)));
      aim(hip,knee,pole);
      aim(knee,ankle,target);
      setWorld(ankle,orientation);
    }
  };
}
