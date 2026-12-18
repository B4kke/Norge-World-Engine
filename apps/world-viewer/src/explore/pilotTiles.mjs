import * as T from 'three/webgpu';
import {TileStreamingScheduler} from '../../../../engine/streaming/tile_scheduler.mjs';
import tiles from '../../../../engine/world/nannestad/pilot-tiles.json' with {type:'json'};
import hashes from '../../../../engine/world/nannestad/ring.sha256.json' with {type:'json'};

// Keep the verified road, terrain, footprint and collision parent resident.
// Finer leaves contain visual estimates only. Never block driving on a leaf.
export function interest(camera,origin,forward,height,tileset=tiles.tiles){
  const focal=height/(2*Math.tan(camera.fov*Math.PI/360));
  const reach=Math.min(490,Math.max(250,1.4*focal/4));
  const e=origin[0]+camera.position.x+forward.x*60,n=origin[1]-camera.position.z-forward.z*60;
  const h=Math.max(0,camera.position.y-20);
  const selected=tileset.filter(t=>Math.hypot(Math.max(0,Math.abs(t.centerE-e)-125),
    Math.max(0,Math.abs(t.centerN-n)-125),h)<reach);
  return {camera:{e,n},selected};
}
function detail(payload,origin,ground){
  const {e,n,windows,canopy}=payload;
  const group=new T.Group(),matrix=new T.Object3D();
  const count=windows.reduce((sum,w)=>sum+w[3],0);
  if(count){
    const mat=new T.MeshStandardMaterial({color:0x384047,metalness:.54,roughness:.22,transparent:true,opacity:0});
    const panes=new T.InstancedMesh(new T.BoxGeometry(1.17,1.23,.15),mat,count);
    let i=0;
    for(const [a,b,yaw,levels] of windows){
      const x=e-origin[0]+a*.01,z=origin[1]-n-b*.01;
      matrix.rotation.set(0,-yaw*.0001,0);
      for(let k=0;k<levels;k++){
        matrix.position.set(x,ground(x,z)+1.52+k*2.86,z);
        matrix.updateMatrix();panes.setMatrixAt(i++,matrix.matrix);
      }
    }
    group.add(panes);
  }
  if(canopy.length){
    // A short, tapered trunk under a known crown. No new tree locations.
    const trunk=new T.InstancedMesh(new T.CylinderGeometry(.047,.13,1,6),
      new T.MeshStandardMaterial({color:0x554634,roughness:.96,transparent:true,opacity:0}),canopy.length);
    for(const [i,[a,b,h]] of canopy.entries()){
      const x=e-origin[0]+a*.01,z=origin[1]-n-b*.01;
      matrix.rotation.set(0,0,0);matrix.scale.set(h/1300,h*.004,h/1300);
      matrix.position.set(x,ground(x,z)+h*.002-.15,z);
      matrix.updateMatrix();trunk.setMatrixAt(i,matrix.matrix);
    }
    trunk.computeBoundingSphere();
    group.add(trunk);
  }
  return group;
}
export function pilotTiles(scene,origin,ground,checked,app){
  if(tiles.source!==hashes.json||tiles.crs!=='EPSG:25832')throw Error('Detaljflisene passer ikke til kartet');
  const live=new Map(),queued=new Map(),direction=new T.Vector3();
  let failures=0,removed=0,active=false,closed=false,last=null,lastTime=0;
  function drop({id}){
    queued.delete(id);
    const group=live.get(id);
    if(!group)return;
    group.removeFromParent();
    for(const m of group.children){m.dispose();m.geometry.dispose();m.material.dispose();}
    live.delete(id);removed++;
  }
  const scheduler=new TileStreamingScheduler({
    activeRadiusMeters:700,retainRadiusMeters:760,maxConcurrentLoads:3,maxResidentTiles:16,maxCacheBytes:256*1024,
    retryDelayMs:2000,maxLoadAttemptsPerInterest:2,
    loadTile:async(t,{signal})=>{
      const bytes=await checked('/pilot/'+t.id+'.json',t.sha256,signal);
      const payload=JSON.parse(new TextDecoder().decode(bytes));
      if(payload.id!==t.id||payload.e!==t.centerE||payload.n!==t.centerN)throw Error('Feil detaljflis');
      return {payload,byteSize:bytes.byteLength};
    },
    activateTile(t,payload){if(!closed)queued.set(t.id,payload);},
    deactivateTile:drop,disposeTile:drop,
    onEvent(event){if(event.type==='load-failed')failures++;},
  });
  return {
    update(camera,height,now){
      const pos=camera.position;
      camera.getWorldDirection(direction);
      if(!active&&(!last||last.distanceToSquared(pos)>100||now-lastTime>450)){
        last=pos.clone();lastTime=now;
        const req=interest(camera,origin,direction,height);
        active=true;
        scheduler.update(req.camera,req.selected).then(({metrics})=>{
          app.dataset.tiles=String(metrics.residentCount);
          app.dataset.tileErrors=String(failures);
        }).finally(()=>active=false);
      }
      // At most one new GPU batch per frame.
      if(queued.size){
        const [id,payload]=queued.entries().next().value;
        const group=detail(payload,origin,ground);
        group.userData.since=now;
        queued.delete(id);live.set(id,group);scene.add(group);
      }
      for(const group of live.values())for(const obj of group.children){
        obj.material.opacity=Math.min(1,(now-group.userData.since)/350);
        if(obj.geometry.type==='CylinderGeometry'){
          // Only supplement distant cards, not the real meshes nearby.
          obj.material.opacity*=T.MathUtils.smoothstep(pos.distanceTo(obj.boundingSphere.center),200,255);
          obj.visible=obj.material.opacity>0;
        }
      }
    },
    stats:()=>[live.size,queued.size,scheduler.activeLoads,removed,failures],
    dispose(){
      closed=true;
      for(const id of live.keys())drop({id});
      queued.clear();
      void scheduler.update({e:0,n:0},[]);
    }
  };
}
