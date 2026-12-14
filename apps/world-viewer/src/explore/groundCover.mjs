import { wetAsphalt } from './pilotLight.mjs';
import * as T from 'three/webgpu';
import { mix, mx_noise_float, normalMap, positionWorld, smoothstep, texture, uniform, uv as stripUV, vec2, vec3, vertexColor } from 'three/tsl';
import fieldUrl from '../../../../engine/world/nannestad/road-field.png?url';
import field from '../../../../engine/world/nannestad/road-field.json';
import { surfaceMaps } from './surfaceMaps.mjs';

export async function groundCover(district,profile,asphalt,grass,grassNormal,checked){
  if(field.tile_id!==district.tile.id||Object.keys(field.sources).some(k=>field.sources[k]!==district.sources[k]))
    throw Error('Veidekket tilhører et annet kartgrunnlag');
  const dir='/assets/materials/polyhaven/';
  const catalog=await (await fetch(dir+'verge.json')).json();
  const loader=new T.TextureLoader();
  const textures=[];
  async function load(url,digest,srgb=false,repeat=true){
    const bytes=await checked(url,digest);
    const blob=URL.createObjectURL(new Blob([bytes],{type:url.endsWith('.jpg')?'image/jpeg':'image/png'}));
    const tex=await loader.loadAsync(blob).finally(()=>URL.revokeObjectURL(blob));
    if(srgb)tex.colorSpace=T.SRGBColorSpace;
    if(repeat)tex.wrapS=tex.wrapT=T.RepeatWrapping;
    tex.anisotropy=profile.textureAnisotropy;
    textures.push(tex);
    return tex;
  }
  const local=(file,srgb=false)=>load('/assets/materials/nannestad/'+file,surfaceMaps[file],srgb);
  const pair=(diffuse,normal)=>Promise.all([local(diffuse,true),profile.normalMaps?local(normal):null]);
  const {Diffuse:d,nor_gl:n}=catalog.gravel_floor_04;
  const [atlas,gravel,gravelN,[aggregate,aggregateN],[litter,litterN],[tar,tarN],tarRough,[sod,sodN]]=await Promise.all([
    load(fieldUrl,field.sha256,false,false),load(dir+d.path,d.sha256,true),profile.normalMaps?load(dir+n.path,n.sha256):null,
    pair('asphalt_floor_diff_1k.jpg','asphalt_floor_nor_gl_1k.jpg'),
    pair('worn_asphalt_diff_1k.jpg','worn_asphalt_nor_gl_1k.jpg'),
    pair('Road015B_1K-JPG_Color.jpg','Road015B_1K-JPG_NormalGL.jpg'),local('Road015B_1K-JPG_Roughness.jpg'),
    pair('Grass004_1K-JPG_Color.jpg','Grass004_1K-JPG_NormalGL.jpg')
  ]);

  // Horizontal texture coordinates in metres, increasing east and north.
  const uv=vec2(positionWorld.x,positionWorld.z.negate());
  const origin=vec2(district.tile.center_e-field.bounds[0],district.tile.center_n-field.bounds[1]);
  const fieldUV=uv.add(origin).div(field.bounds[2]-field.bounds[0]);
  const inside=smoothstep(499.6,500,uv.x.abs().max(uv.y.abs())).oneMinus();
  const sample=texture(atlas,fieldUV).rgb;
  // The atlas measures distance to raster cells, with .244 m pixels.
  // Smooth the staircase in that distance before adding centimetre detail.
  const pixel=field.pixel_m/(field.bounds[2]-field.bounds[0]);
  const adjacent=texture(atlas,fieldUV.add(vec2(pixel,0))).r.add(texture(atlas,fieldUV.sub(vec2(pixel,0))).r)
    .add(texture(atlas,fieldUV.add(vec2(0,pixel))).r).add(texture(atlas,fieldUV.sub(vec2(0,pixel))).r);
  const distance=adjacent.add(sample.r.mul(2)).div(6).sub(128/255).mul(255/120);
  const wet=uniform(0);
  const patch=mx_noise_float(uv.mul(.37));
  const large=mx_noise_float(uv.mul(.047));
  const gritUV=uv.div(1.74);
  const grit=texture(gravel,gritUV).rgb.mul(vec3(.4,.53,.69));
  const chipped=mx_noise_float(uv.mul(23)).mul(.033).add(patch.mul(.056)).add(grit.r.sub(.11).mul(.52));
  const edge=distance.add(chipped);
  const streetUV=uv.div(2);
  const aggregateUV=uv.div(2.35);
  const edgeUV=uv.div(2.04).add(vec2(large,patch).mul(.017));
  const repairUV=uv.div(8.6).add(vec2(large,patch).mul(.009));
  // Long repairs stand out if repeated in a grid. Alternate two phases
  // slowly across the district, keeping colour, roughness and relief aligned.
  const secondUV=repairUV.mul(.87).add(vec2(.41,.73));
  const phase=smoothstep(-.08,.08,mx_noise_float(uv.mul(.069).add(vec2(5.3,2.4))));
  function repairsAt(map){
    const first=texture(map,repairUV);
    return profile.compact?first:mix(first,texture(map,secondUV),phase);
  }
  const organic=texture(litter,edgeUV).rgb.mul(vec3(1.35,1.84,2.08));

  function paving(parking){
    const mat=new T.MeshStandardNodeMaterial({side:T.DoubleSide});
    const traffic=parking?uniform(.22):mix(.68,sample.b,inside);
    const wheel=parking?uniform(0):sample.g.mul(traffic).mul(inside);
    const margin=parking?uniform(0):smoothstep(.02,.34,edge).oneMinus().mul(inside);
    const weathering=mx_noise_float(uv.mul(1.87));
    const aged=large.mul(.46).add(patch.mul(.18)).add(.58).clamp(.18,.92);
    // The coarse pale stones in worn carriageways contrast with the fine,
    // newer bitumen on footpaths. Match the central grey of both scans.
    const mineral=texture(aggregate,aggregateUV).rgb.mul(vec3(.39,.53,.676));
    const bitumen=texture(asphalt.map,streetUV).rgb.mul(vec3(4.57,6.28,6.72));
    const stones=traffic.mul(.33).add(aged.mul(.29)).add(.21).add(wheel.mul(.12)).clamp(.15,.95);
    const dry=mix(bitumen,mineral,stones);
    const repair=repairsAt(tar).rgb;
    const depth=repairsAt(tarRough).r;
    const repairs=smoothstep(-.27,.34,large.add(patch.mul(.13))).mul(.61).add(.22);
    const repairMask=repairs.mul(traffic.mul(.63).add(.37));
    const patched=dry.mul(mix(vec3(1),repair.mul(vec3(20,20.5,22)),repairMask));
    const variation=weathering.mul(.041).add(large.mul(.13)).add(1);
    const trafficShade=wheel.mul(.27).oneMinus().mul(variation);
    const roadside=mix(patched.mul(trafficShade),organic,margin.mul(.85));
    const dust=parking?patched:mix(roadside,grit,smoothstep(-.04,.065,edge).oneMinus().mul(.45).mul(inside));
    mat.colorNode=dust.mul(wet.mul(wheel.mul(.13).add(.35)).oneMinus());
    const rough=texture(asphalt.roughnessMap,streetUV).g.mul(.35).add(.56);
    mat.roughnessNode=mix(rough,depth,repairMask.mul(.68)).sub(wheel.mul(.115)).sub(wet.mul(.24)).add(margin.mul(.09)).clamp(.15,.96);
    const bump=profile.pilot?wetAsphalt(mat,{dust,wet,depth,wheel,margin,large,patch,rough:
      mix(rough,depth,repairMask.mul(.68)).sub(wheel.mul(.115)).add(margin.mul(.09))}):vec2(wet.mul(-.36).add(.93));
    if(asphalt.normalMap&&aggregateN){
      const fine=texture(asphalt.normalMap,streetUV).rgb;
      const coarse=texture(aggregateN,aggregateUV).rgb.sub(vec3(.036,.039,0));
      const surface=mix(mix(fine,coarse,stones),repairsAt(tarN).rgb,repairMask.mul(.35));
      mat.normalNode=normalMap(mix(surface,texture(litterN,edgeUV).rgb,margin),bump);
    }
    return mat;
  }

  const meadowUV=uv.div(2.96).add(vec2(patch,large).mul(.084));
  const sodUV=uv.div(1.42).add(vec2(large,patch).mul(.028));
  const fields=texture(grass,meadowUV).rgb.mul(vec3(.68,.74,.32));
  const blades=texture(sod,sodUV).rgb.mul(vec3(.84,.71,.61));
  const grassMix=patch.mul(.32).add(large.mul(.16)).add(.62).clamp(.18,.94);
  const meadow=mix(fields,blades,grassMix).mul(large.mul(.56).add(patch.mul(.33)).add(.93));
  // The outer 8 km² have no verge atlas. There, preserve the terrain
  // colour rather than extrapolating a road shoulder across the fields.
  const gravelBlend=smoothstep(-.24,.01,edge).mul(.52).mul(inside);
  const verge=mix(meadow,grit,gravelBlend);
  const lawn=new T.MeshStandardNodeMaterial({roughness:.94});
  lawn.colorNode=verge.mul(vertexColor().rgb).mul(wet.mul(-.27).add(1));
  if(profile.pilot)lawn.colorNode=lawn.colorNode.mul(vec3(.91,.84,.98)).mul(large.mul(.11).add(1));
  if(grassNormal&&sodN)lawn.normalNode=normalMap(mix(texture(grassNormal,meadowUV).rgb,texture(sodN,sodUV).rgb,grassMix),vec2(.58));

  // Keep the draped, raised lip next to the asphalt. Fade it into the
  // textured lawn rather than clipping a hard line at a texel boundary.
  const shoulder=new T.MeshStandardNodeMaterial({side:T.DoubleSide,roughness:.92,transparent:true,depthWrite:false});
  shoulder.forceSinglePass=true;
  shoulder.opacityNode=smoothstep(-.22,-.055,edge).mul(.95);
  shoulder.colorNode=mix(organic,grit,patch.mul(.25).add(.6)).mul(wet.mul(-.43).add(1));
  if(gravelN)shoulder.normalNode=normalMap(texture(gravelN,gritUV).rgb,vec2(.68));
  return {atlas,road:paving(false),lot:paving(true),shoulder,lawn,wet,dispose(){
    for(const tex of [...textures,grass,grassNormal])tex?.dispose();
  }};
}

// Retain the source colour, mesh and lift. Only the view adapter's paint is
// weathered. UV.y runs across the stripe, so chips stay close to its sides.
export function weatherMarkings(root,asphalt){
  const world=vec2(positionWorld.x,positionWorld.z.negate());
  const streetUV=world.div(2);
  const grain=texture(asphalt.map,streetUV).g;
  const stain=mx_noise_float(world.mul(.87));
  const flakes=mx_noise_float(world.mul(28));
  const margin=smoothstep(.31,.5,stripUV().y.sub(.5).abs());
  const abrasion=grain.mul(16).add(flakes.mul(.31)).add(stain.mul(.13)).add(margin.mul(.41));
  const chips=smoothstep(.45,.7,abrasion);
  const stone=texture(asphalt.map,streetUV).rgb.mul(vec3(4.57,6.28,6.72));
  for(const stripe of root.children){
    if(!/^NWE_Street_(white|yellow)(Paint|Plastic)$/.test(stripe.name))continue;
    const source=stripe.material;
    const paint=source.isMeshPhysicalMaterial?new T.MeshPhysicalNodeMaterial():new T.MeshStandardNodeMaterial();
    paint.polygonOffset=source.polygonOffset;
    paint.polygonOffsetUnits=source.polygonOffsetUnits;
    paint.polygonOffsetFactor=source.polygonOffsetFactor;
    if(source.isMeshPhysicalMaterial){
      paint.clearcoat=source.clearcoat;
      paint.clearcoatRoughness=source.clearcoatRoughness;
    }
    const brightness=stain.mul(.16).add(flakes.mul(.11)).add(.54).sub(margin.mul(.17));
    paint.colorNode=mix(vec3(source.color.r,source.color.g,source.color.b).mul(brightness),stone,chips.mul(.91));
    paint.roughnessNode=chips.mul(.19).add(source.roughness);
    if(asphalt.normalMap)paint.normalNode=normalMap(texture(asphalt.normalMap,streetUV).rgb,vec2(.34));
    stripe.material=paint;
    source.addEventListener('dispose',()=>paint.dispose());
  }
}
