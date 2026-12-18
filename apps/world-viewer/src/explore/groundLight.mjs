import { groundBounce } from './pilotLight.mjs';
import * as T from 'three/webgpu';
import {mix, positionWorld, smoothstep, texture, uniform} from 'three/tsl';
import info from '../../../../engine/world/nannestad/daylight.json';
import url from '../../../../engine/world/nannestad/daylight.bin?url';

// Sky access and diffuse transfer are baked in linear space, north row first.
// Keep direct light, moving shadows and specular reflections independent.
export async function groundLight(checked,district,surfaces,pilot){
  if(district.tile.id!==info.tile||Object.entries(info.sources).some(([k,v])=>district.sources[k]!==v))
    throw Error('Lyset og terrenget har ulikt kartgrunnlag');
  const bytes=await checked(url,info.sha256);
  if(bytes.byteLength!==4*info.size**2)throw Error('Ugyldig lyskart');
  const map=new T.DataTexture(new Uint8Array(bytes),info.size,info.size);
  map.magFilter=map.minFilter=T.LinearFilter;
  map.needsUpdate=true;
  const uv=positionWorld.xz.div(info.size).add(.5);
  const inside=smoothstep(.485,.5,uv.x.sub(.5).abs().max(uv.y.sub(.5).abs())).oneMinus();
  const field=texture(map,uv);
  const strength=uniform(1);
  for(const mat of [surfaces.lawn,surfaces.road,surfaces.lot,surfaces.shoulder]){
    if(pilot){
      groundBounce(mat,inside,field,strength.mul(info.indirect_scale));
      continue;
    }
    mat.aoNode=mix(1,field.a.max(.12),inside);
    mat.emissiveNode=mat.colorNode.mul(field.rgb).mul(info.indirect_scale).mul(strength).mul(inside);
  }
  return {apply(skyLight){strength.value=skyLight;},dispose(){map.dispose();}};
}
