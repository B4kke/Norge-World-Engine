import * as T from 'three/webgpu';
import { normalViewGeometry, attribute, smoothstep, positionGeometry, positionLocal, uniform, sin, vec3 } from 'three/tsl';
export function createWind(){
  const observer=uniform(new T.Vector3()),clock=uniform(0), strength=uniform(0);
  return {
    set(seconds,metersPerSecond,camera){observer.value.copy(camera);clock.value=seconds; strength.value=Math.min(1.35,metersPerSecond/12);},
    animate(material,kind){
      const h=(kind==='grass'||kind==='card'?positionGeometry.y.add(.5):positionGeometry.y).clamp(0,1);
      const travel=clock.mul(.95).add(positionLocal.x.mul(.046)).add(positionLocal.z.mul(.027));
      const gust=sin(travel).mul(.42).add(sin(clock.mul(2.25).add(positionLocal.z.mul(.11))).mul(.11)).add(.42);
      const amount=h.mul(h).mul(gust).mul(strength).mul(kind==='blade'?.054:kind==='shrub'?.11:kind==='grass'?.04:kind==='card'?.56:.72);
      const bend=vec3(amount.mul(.82),amount.mul(-.045),amount.mul(.46));
      if(kind==='grass'||kind==='blade'){
        // Front and back describe the same sunlit tuft.
        material.normalNode=normalViewGeometry;
        const tuft=attribute('tuft','vec2');
        const lift=h.mul(tuft.x);
        const distance=positionLocal.sub(vec3(0,lift,0)).sub(observer).length();
        const fade=smoothstep(tuft.y.mul(.56),tuft.y, distance);
        material.positionNode=positionLocal.sub(vec3(0,lift.add(.12).mul(fade),0)).add(bend.mul(fade.oneMinus()));
      }else material.positionNode=positionLocal.add(bend);
      return material;
    },
    tree(original){
      const material=new T.MeshStandardNodeMaterial({
        color:original.color.clone(), map:original.map, normalMap:original.normalMap,
        normalScale:original.normalScale?.clone(), roughness:original.roughness,
        metalness:original.metalness, side:original.side, alphaTest:original.alphaTest,
        alphaToCoverage:original.alphaToCoverage, vertexColors:original.vertexColors,
      });
      if(original.alphaTest>0)material.normalNode=normalViewGeometry;
      original.dispose();
      return this.animate(material,'tree');
    },
  };
}
