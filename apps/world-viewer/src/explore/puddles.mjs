import * as T from 'three/webgpu';
import { cameraPosition, mx_noise_float, positionWorld, reflector, smoothstep, time, uniform, vec2, vec3 } from 'three/tsl';

// The mirrored plane approximates the local road level. Fade the reflection
// over slopes and distant streets where one horizontal plane would be wrong.
export function roadWater(scene,pavement,profile){
  if(profile.tier==='low')return ()=>{};
  const reflection=reflector({resolutionScale:profile.compact?.32:.55,bounces:false});
  scene.add(reflection.target);
  reflection.target.rotation.x=-Math.PI/2;
  const wet=uniform(0),level=uniform(0);
  const road=positionWorld.xz;
  // Accumulation in shallow low spots with a broken edge at aggregate scale.
  const depressions=mx_noise_float(road.mul(.42)).add(mx_noise_float(road.mul(2.3)).mul(.19))
    .add(mx_noise_float(road.mul(21)).mul(.052));
  const patches=smoothstep(.42,.54,depressions.add(wet.mul(.28)));
  const local=smoothstep(0,.52,positionWorld.y.sub(level).abs()).oneMinus();
  const nearby=smoothstep(9,36,cameraPosition.sub(positionWorld).length()).oneMinus();
  const falling=uniform(0);
  const ripple=mx_noise_float(vec3(road.mul(14),time.mul(4))).mul(falling).mul(.003);
  const view=cameraPosition.sub(positionWorld).normalize();
  const fresnel=view.y.abs().oneMinus().pow(5).mul(.64).add(.17);
  reflection.uvNode=reflection.uvNode.add(vec2(ripple,ripple.mul(.55)));
  const material=new T.MeshBasicNodeMaterial({transparent:true,depthWrite:false,side:T.DoubleSide});
  material.forceSinglePass=true;
  // Suppress blown-out sky reflections on rough road surfaces.
  const reflected=reflection.rgb;
  material.colorNode=reflected.div(reflected.mul(1.23).add(1)).mul(.71);
  material.opacityNode=patches.mul(local).mul(nearby).mul(fresnel).mul(smoothstep(.07,.45,wet));
  const layer=new T.Group();
  for(const mesh of pavement){
    const film=new T.Mesh(mesh.geometry,material);
    film.position.y=.001;
    layer.add(film);
  }
  scene.add(layer);
  return (amount,groundY,altitude,rain)=>{
    falling.value=rain;
    layer.visible=amount>.075&&altitude<28;
    wet.value=amount;
    level.value=reflection.target.position.y=groundY+.06;
  };
}
