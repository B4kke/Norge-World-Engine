import hashes from '../../../../engine/world/nannestad/ring.sha256.json' with {type:'json'};
import route from '../../../../engine/world/nannestad/pilot.json' with {type:'json'};
const {points}=route,distances=[0];
for(let i=1;i<points.length;i++)distances.push(distances.at(-1)+Math.hypot(...points[i].map((v,k)=>v-points[i-1][k])));
export const distance=distances.at(-1);
function at(d){
  d=Math.min(distance,Math.max(0,d));
  let i=1;
  while(distances[i]<d)i++;
  const t=(d-distances[i-1])/(distances[i]-distances[i-1]);
  return points[i].map((v,k)=>v*t+points[i-1][k]*(1-t));
}
export function pose(m,reverse=false){
  const [x,z]=at(m),[a,b]=at(m-4),[c,d]=at(m+4);
  return {x,z,yaw:Math.atan2(c-a,b-d)+(reverse?Math.PI:0)};
}
// Cinematic centreline replay only. Never write replay poses into the physics solver.
export function pilot(params,renderer,ground,manifest,blocked){
  if(route.source[0]!==manifest.roads.artifact_sha256||route.source[1]!==hashes.json)throw Error('Ruten må bygges for dette kartet');
  const bench=params.has('bench'),samples=[],gpu=[],pending=[];
  const gl=renderer.backend.gl,ext=bench&&gl?.getExtension('EXT_disjoint_timer_query_webgl2');
  const info=renderer.info;
  const adapter=renderer.backend.adapter?.info;
  const id=gl?.getExtension('WEBGL_debug_renderer_info');
  const device=id?gl.getParameter(id.UNMASKED_RENDERER_WEBGL):[adapter?.vendor,adapter?.architecture,adapter?.description].join(' ');
  const step=Math.max(.25,Number(params.get('stride'))||14);
  const total=Math.ceil(distance/step),count=4*total+1;
  let index=-8,prev,start,query,m=Number(params.get('metres'))||0;
  const view=params.get('view')||'car',fixed=params.has('metres');
  if(bench)info.autoReset=false;
  const record={distance,device,samples,gpu,first:null,done:false,turnFrames:total,blocked:[]};
  if(bench){
    window.nwePilot=record;
    for(let j=0;j<distance;j+=.5){
      const p=pose(j);
      if(blocked(p.x,p.z,1))record.blocked.push(j);
    }
  }
  return {
    move(state,dt){
      if(bench&&index<count){
        const i=Math.max(0,index)% (2*total);
        m=distance*(1-Math.abs(1-i/total));
      }else if(!fixed&&!bench)m=Math.min(distance,m+dt*14);
      const reverse=bench&&index>=0&&(index%(2*total))>=total;
      const p=pose(m,reverse);
      if(!bench&&!fixed&&view==='car'){
        const lane=Math.min(1.36,Math.max(0,(m-180)/50)*1.36);
        const x=p.x+Math.cos(p.yaw)*lane,z=p.z+Math.sin(p.yaw)*lane;
        if(!blocked(x,z,1.15)){p.x=x;p.z=z;}
      }
      return {...state,...p,bodyPitch:undefined,mode:view==='car'?'car':'drone',y:ground(p.x,p.z)+(view==='car'?.065:view==='drone'?42:1.68),
        pitch:view==='drone'?-.42:view==='car'?-.07:-.023,look:0,speed:fixed||m>=distance?0:14,distance:m};
    },
    begin(){
      if(!bench||record.done)return;
      start=performance.now();
      info.reset();
      if(ext){
        if(gl.getParameter(ext.GPU_DISJOINT_EXT)){
          for(const [,q] of pending)gl.deleteQuery(q);
          pending.length=0;
        }
        while(pending.length&&gl.getQueryParameter(pending[0][1],gl.QUERY_RESULT_AVAILABLE)){
          const [i,q]=pending.shift();
          gpu.push([i,gl.getQueryParameter(q,gl.QUERY_RESULT)/1e6]);gl.deleteQuery(q);
        }
        if(index>=0&&index<count&&pending.length<16){
          query=gl.createQuery();gl.beginQuery(ext.TIME_ELAPSED_EXT,query);
        }
      }
    },
    end(tiles){
      if(!bench||record.done)return;
      const now=performance.now();
      if(query){gl.endQuery(ext.TIME_ELAPSED_EXT);pending.push([index,query]);query=null;}
      if(record.first===null)record.first=now;
      if(index>=0&&index<count)samples.push([start-prev,now-start,info.render.drawCalls,info.render.triangles,
        performance.memory?.usedJSHeapSize,info.memory.geometries,info.memory.textures,tiles]);
      prev=start;
      if(++index>=count&&(!pending.length||index>count+20)){
        record.done=true;info.autoReset=true;
      }
    }
  };
}
