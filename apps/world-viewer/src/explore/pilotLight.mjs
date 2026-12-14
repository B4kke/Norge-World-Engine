// Linear light adjustments. The energy of the precomputed diffuse field
// follows the live sky and sun, never a fixed painted highlight.
import {mix,vec3,vec2,smoothstep} from 'three/tsl';
export function wetAsphalt(material,{dust,rough,wet,depth,wheel,margin,large,patch}){
  const pooled=smoothstep(-.3,.36,large.add(patch.mul(.32)).sub(depth.mul(.16)));
  const film=wet.mul(pooled.mul(.45).add(.55));
  const open=margin.oneMinus();
  const sealed=film.mul(open.mul(.68).add(.32));
  material.colorNode=dust.mul(vec3(.78,.854,.93)).mul(sealed.mul(.49).oneMinus());
  material.roughnessNode=rough.sub(sealed.mul(.36)).sub(wheel.mul(.04)).clamp(.17,.98);
  return vec2(film.mul(-.41).add(.76));
}
export function groundBounce(mat,inside,field,gain){
  const access=mix(1,field.a.max(.14),inside);
  mat.aoNode=access.mul(access);
  mat.emissiveNode=mat.colorNode.mul(field.rgb).mul(gain).mul(inside).mul(vec3(1.09,1.02,.91));
}
export function tuneDaylight(p,opts,sun,hemi,scene){
  const daylight=opts.light==='day'||opts.light==='golden';
  if(daylight){
    sun.intensity*=.9;
    hemi.intensity*=1.32;
    scene.environmentIntensity*=1.16;
  }else if(opts.light==='dusk'){
    // Cool sky but keep the last low angle direct light on vertical surfaces.
    hemi.intensity*=1.42;
    scene.environmentIntensity*=1.28;
    sun.intensity*=1.18;
  }
}
