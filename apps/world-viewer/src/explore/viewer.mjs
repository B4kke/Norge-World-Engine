import trial from '../../../../engine/world/nannestad/dtm-comparison.json';
import trialUrl from '../../../../engine/world/nannestad/dtm-comparison.bin?url';
import {terrainTrial} from './terrainTrial.mjs';
import {loadOpenGeodata,addOpenRoadDetails} from './openGeodataRuntime.mjs';
import {widthSpeedLimits} from './nvdbSpeed.mjs';
import {widthVolumes} from './nvdbVolume.mjs';
import {widthSurfaces} from './nvdbSurface.mjs';
import {retailPaved,plazaObstacles} from './westPlaza.mjs';
import { pilotTiles } from './pilotTiles.mjs';
import { streetRow,streetGarden,teieCurbs,gardens,alleyPaved } from './teiealleen.mjs';
import { torgObstacles } from './torg.mjs';
import { schoolPlanting,schoolPoint,schoolKerb } from './schoolyard.mjs';
import { parking } from './parked.mjs';
import { weatherMarkings } from './groundCover.mjs';
import {worldClock,trafficDemand} from './citizenRoutine.mjs';
import {createPavementClearance} from '../signPlacement.mjs';
import { roadEdges,missingSidewalkDetails } from './streetAlignment.mjs';
import { traffic, trafficPaths } from './traffic.mjs';
import { createPedestrians, loadPedestrianCast, addDriver } from './pedestrians.mjs';
import { neighbourhood, outerBuildings } from './neighbourhood.mjs';
import { curbs } from './curbs.mjs';
import * as T from 'three/webgpu';
import { fetchPreviewManifest, loadTerrain } from '../preview1.ts';
import { loadCompiledJsonArtifact } from '../../artifact_consumer.mjs';
import { loadNannestadRealismRuntime } from '../nannestadRealismRuntime.mjs';
import { loadGroundImageryRuntime } from '../groundImageryRuntime.mjs';
import { resolveRendererPreference, resolveGraphicsProfile } from '../graphicsProfiles.mjs';
import { resolveCanvasSafeRendererPreference } from '../rendererBackendPreflight.mjs';
import { enrichRoadsForWeb } from '../preview1Renderer.mjs';
import { enrichBuildingsForWeb } from '../buildingRealismEnrichment.mjs';
import { createGroundMaterialLibrary } from '../groundMaterialAssets.mjs';
import { createThreeStreetDetailLayer } from '../threeStreetDetailLayer.mjs';
import { exploreEffects } from './quality.mjs';
import { buildExploreProfile, exploreSettings, GRAPHICS_KEYS, readStoredSettings } from './settings.mjs';
import { bindSettings } from './settings-panel.mjs';
import { createGroundPostProcessing } from '../threeGroundPostProcessing.mjs';
import { precipitation } from './rain.mjs';
import { createWind } from './wind.mjs';
import { bindWeather, createLandscapeAudio } from './weather-audio.mjs';
import { DEFAULT_WEATHER, windAt } from './weather-state.mjs';
import { matchTreePlan } from './hybridTrees.mjs';
import { loadRealTreeAssets } from './realTreeAssets.mjs';
import { createTravel, colliders, roadSegments } from './travel.mjs';
import { dashboard, controls } from './cockpit.mjs';
import horizonUrl from '../../../../engine/world/nannestad/horizon.bin?url';
import hashes from '../../../../engine/world/nannestad/horizon.sha256.json';
import { daylight, plants, surfaces, horizon, loadPlantTextures } from './landscape.mjs';
import { lampLocations,parkLamps } from './lightingFixtures.mjs';
import { cameraAt } from './landmarks.mjs';
import wings from '../../../../engine/world/nannestad/wings.json';
import landmarks from '../../../../engine/world/nannestad/landmarks.json';
import { architecture } from './architecture.mjs';
import { loadFleet,cars } from './car.mjs';
import understoryUrl from '../../../../engine/world/nannestad/understory.json?url';
import districtUrl from '../../../../engine/world/nannestad/district.json?url';
import coverUrl from '../../../../engine/world/nannestad/cover.png?url';

async function checked(url,sha,signal){
  const r=await fetch(url,{signal});
  if(!r.ok)throw new Error('Mangler innhold i '+url);
  const bytes=await r.arrayBuffer();
  const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
  if(Array.from(hash,b=>b.toString(16).padStart(2,'0')).join('')!==sha)throw new Error('Ugyldig kontrollsum '+url);
  return bytes;
}

async function loadWorld(profile){
  const base=new URL('/nannestad-preview-1/manifest.json',location.href).href;
  const url=path=>new URL(path,base).href;
  const manifest=await fetchPreviewManifest(base,fetch);
  const vector=(key,expectedRole)=>loadCompiledJsonArtifact({bundleUrl:url(manifest[key].bundle),expectedRole,fetchImpl:fetch});
  const [tile,roads,buildings,extra,groundImagery,lowCover,bytes]=await Promise.all([
    loadTerrain(manifest,base,()=>{},fetch,profile),
    vector('roads','road-network'),vector('buildings','building-footprints'),
    loadNannestadRealismRuntime({manifestUrl:base}),
    loadGroundImageryRuntime({manifestUrl:url(manifest.ground_imagery.manifest),expectedTileId:manifest.tile.id,
      expectedBounds:manifest.tile.bounds,publicRuntime:true}),
    checked(understoryUrl,'242129f2513d47d68517f9db1808167affb3dbb034c4d914661741a785fb24a5'),
    checked(districtUrl,'01e8d4f9552f71a315b118c2c492749a0f5c06c87187913fb56fff8fa8a740a2'),
  ]);
  const district=JSON.parse(new TextDecoder().decode(bytes));
  if(landmarks.tile_id!==manifest.tile.id||landmarks.building_sha256!==buildings.artifactRef.sha256||district.schema!=='nwe.district/1'||district.tile.id!==manifest.tile.id ||
    district.sources.terrain!==tile.payload.artifact.sha256 ||
    district.sources.buildings!==buildings.artifactRef.sha256 || district.sources.roads!==roads.artifactRef.sha256 ||
    district.sources.road_realism!==manifest.realism_layers.road_realism.artifact_sha256)throw new Error('Feil kartgrunnlag');
  if(wings.tile_id!==district.tile.id||wings.dom_sha256!==district.sources.dom||wings.building_sha256!==district.sources.buildings)
    throw new Error('Takflatene er laget for et annet kartgrunnlag');
  const understory=JSON.parse(new TextDecoder().decode(lowCover));
  if(understory.tile_id!==district.tile.id||Object.keys(district.sources).some(k=>district.sources[k]!==understory.sources[k]))
    throw new Error('Lav vegetasjon tilhører et annet kartgrunnlag');
  district.understory=understory.patches;
  const blob=new Blob([await checked(coverUrl,district.cover_sha256)],{type:'image/png'});
  const objectUrl=URL.createObjectURL(blob);
  const cover=await new T.TextureLoader().loadAsync(objectUrl).finally(()=>URL.revokeObjectURL(objectUrl));
  const buildingsLayer=enrichBuildingsForWeb(buildings.artifact,extra.building_surface,extra.roof_orientation);
  const paths=enrichRoadsForWeb(roads.artifact,extra.road_realism).paths;
  return {district,manifest,terrain:tile.payload,paths,extra,groundImagery,cover,buildingsLayer};
}

export async function explore(app,params,report=()=>{},progress=()=>{}){
  let saved={};
  try{saved=readStoredSettings(window.localStorage);}catch{}
  let assets=0,verified=0;
  const read=async(url,sha)=>{
    const data=await checked(url,sha).catch(cause=>{
      throw new Error('NWE_WORLD_LOAD_FAILED',{cause});
    });
    verified+=data.byteLength;assets++;
    const label=document.getElementById('nwe-verified');
    if(label)label.textContent=assets+' filer kontrollert · '+(verified/1048576).toFixed(1)+' MiB';
    return data;
  };
  const settings=exploreSettings(params,saved,matchMedia('(pointer: coarse)').matches);
  const ui=dashboard(app);
  {
    const profile=buildExploreProfile(resolveGraphicsProfile(settings.graphics),settings);
    profile.pilot=params.get('pilot')!=='0';
    const requestedBackend=resolveRendererPreference(params.get('renderer'));
    const track=async (step,run)=>{
      progress(step);
      const result=await run();
      progress(step,true);
      return result;
    };
    report('Klargjør grafikken …');
    progress('graphics');
    const graphicsFailure=cause=>{throw new Error('NWE_GRAPHICS_LOAD_FAILED',{cause});};
    const worldFailure=cause=>{throw new Error('NWE_WORLD_LOAD_FAILED',{cause});};
    const choice=await resolveCanvasSafeRendererPreference({requestedBackend}).catch(graphicsFailure);
    const renderer=new T.WebGPURenderer({canvas:ui.canvas,forceWebGL:choice.backend==='webgl2',
      antialias:profile.samples>0,samples:profile.samples,powerPreference:profile.powerPreference});
    if(choice.backend!=='webgl2'){
      const onDeviceLost=renderer.onDeviceLost.bind(renderer);
      renderer.onDeviceLost=info=>{
        onDeviceLost(info);
        renderer.setAnimationLoop(null);
        const safe=new URL(location.href);
        safe.searchParams.set('renderer','webgl2');
        for(const key of GRAPHICS_KEYS)safe.searchParams.set(key,key==='graphics'?'balanced':key==='effects'?'0':'auto');
        location.replace(safe.href);
      };
    }
    renderer.setPixelRatio(profile.renderScale??Math.min(profile.maxDpr,devicePixelRatio));
    renderer.toneMapping=T.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1;
    renderer.shadowMap.enabled=profile.shadowMapSize>0;
    renderer.shadowMap.type=T.PCFShadowMap;
    report('Laster terreng og veier …');
    const [world,context]=await Promise.all([
      track('world',()=>loadWorld(profile).catch(worldFailure)),
      track('horizon',()=>checked(horizonUrl,hashes['horizon.bin']).catch(worldFailure)),
      track('graphics',()=>renderer.init().catch(graphicsFailure)),
    ]);
    const direct=params.get('terrain')==='wcs';
    const terrain=direct?terrainTrial(world.terrain,await read(trialUrl,trial.sha256)):world.terrain;
    app.dataset.terrain=direct?'wcs':'base';
    const {district,manifest,paths,extra,groundImagery,cover,buildingsLayer}=world;
    const scene=new T.Scene(), camera=new T.PerspectiveCamera(59,1,.12,3700);
    const origin=terrain.mesh.metadata.origin;
    report('Laster nærområdet …');
    const ring=await track('neighbourhood',()=>neighbourhood(read,terrain));
    const ground=ring.ground;
    const openGeo=await loadOpenGeodata(read,ring.bounds);
    app.dataset.openGeodataSources=String(openGeo.sources.length);
    app.dataset.openNvdbFeatures=String(openGeo.features.length);
    paths.push(...ring.paths);
    district.crowns.push(...ring.crowns);
    horizon(scene,context,ground,origin[2]);
    const segments=roadSegments(paths,origin);
    const features=streetRow([...buildingsLayer.features,...district.roof_candidates]);
    const clear=([e,n])=>!retailPaved(e-origin[0],origin[1]-n)&&!streetGarden(e-origin[0],origin[1]-n)&&!alleyPaved(e-origin[0],origin[1]-n);
    district.crowns=district.crowns.filter(clear);
    district.understory=district.understory.filter(clear);
    gardens(origin,district.understory);
    report('Bygger gater, hus og skog …');
    const [library,light]=await Promise.all([
      track('materials',()=>createGroundMaterialLibrary({renderer,profile,groundImagery})),
      track('lights',()=>daylight(scene,profile,read)),
    ]);
    const materials=library.materials;
    const wind=createWind();
    const rain=precipitation(scene,profile.compact);
    const audio=createLandscapeAudio();
    let weather=DEFAULT_WEATHER;
    const [mask, plantAssets, realTrees, fleet, personModels]=await Promise.all([
      track('surfaces',()=>surfaces(scene,terrain,materials,district,cover,profile,checked,ring,openGeo)),
      track('plants',()=>loadPlantTextures(checked)),
      track('trees',()=>loadRealTreeAssets(profile.vegetationTier,wind,read)),
      track('vehicles',()=>loadFleet(read,profile)),
      track('people',()=>loadPedestrianCast(read)),
    ]);
    // Low planted roundabout island visible in the Smedstuvegen street photo.
    // Use the centre of the NVDB ring. Shrub variety and spacing are estimates.
    const circle=paths.find(p=>p.road_type==='Rundkjøring').points;
    const middle=axis=>{
      const v=circle.map(p=>p[axis]);
      return (Math.max(...v)+Math.min(...v))/2;
    };
    const e=middle(0),n=middle(1);
    // A tall surface return at the centre is ambiguous. The Smedstuvegen 1
    // summer reference shows low planting. Keep the original peak in data.
    const streetDistrict={...district,crowns:district.crowns.filter(([x,y])=>Math.hypot(x-e,y-n)>7)};
    const radius=Math.min(...circle.map(([x,y])=>Math.hypot(x-e,y-n)))-district.fallback_widths_m['Rundkjøring']/2-1;
    for(let i=0;i<254;i++){
      const ratio=Math.sqrt(i/254),r=radius*ratio,a=i*2.399963;
      const height=.97-.44*ratio**3+.083*Math.sin(i*7)+.06*Math.cos(3*a);
      district.understory.push([e+r*Math.cos(a),n+r*Math.sin(a),height,.06,1.18+.15*Math.cos(i*17),1.4]);
    }
    schoolPlanting(origin,district.understory);
    // Optional checked compiler output. Normal runtime and all curated models
    // remain unchanged unless an explicit, content-addressed plan is supplied.
    const hybridSha=params.get('hybrid-trees');
    let hybridFits=new Map();
    if(hybridSha){
      if(!/^[a-f0-9]{64}$/.test(hybridSha))throw Error('NWE_HYBRID_TREE_SHA');
      const bytes=await read('/nwe-hybrid/trees.json',hybridSha);
      if(bytes.byteLength>32*1024*1024)throw Error('NWE_HYBRID_TREE_BUDGET');
      const plan=JSON.parse(new TextDecoder().decode(bytes));
      const pavement=createPavementClearance([{coords:district.surfaces_cm_from_nw.street,bounds:terrain.mesh.metadata.bounds},{coords:district.surfaces_cm_from_nw.parking,bounds:terrain.mesh.metadata.bounds},{coords:ring.street,bounds:ring.bounds}]);
      const buildings=colliders([...features,...ring.buildings],origin);
      const [west,south,east,north]=ring.bounds;
      const matched=matchTreePlan(streetDistrict.crowns,plan,{
        groundAt:(e,n)=>ground(e-origin[0],origin[1]-n)+origin[2],
        clear:(e,n,r)=>e>=west+r&&e<=east-r&&n>=south+r&&n<=north-r&&
          Math.hypot(e-middle(0),n-middle(1))>7&&clear([e,n])&&pavement([e,n],r)&&!buildings(e-origin[0],origin[1]-n,r)
      });
      hybridFits=matched.fits;app.dataset.hybridTrees=JSON.stringify(matched.stats);
    }
    const vegetation=plants(scene,terrain,streetDistrict,ground,mask,profile,plantAssets,realTrees,wind,openGeo,hybridFits);
    report('Laster bygninger og gateinventar …');
    const facades=await track('buildings',()=>architecture({checked:read,profile,wings:wings.wings,profiles:landmarks.profiles,scene,features,terrain,ground,materials,segments}));
    outerBuildings(scene,ring,materials);
    const align=roadEdges(paths);
    const centralLines=align(extra.street_detail.features,district.tile.bounds),outerLines=align(ring.details.features,ring.bounds);
    centralLines.push(...missingSidewalkDetails(paths,[...centralLines,...outerLines],district.tile.bounds));
    const streetFeatures=[...centralLines,...outerLines];
    const lamps=lampLocations({features:streetFeatures},paths,origin);
    const [lx,lz]=schoolPoint(1.1,9.08);
    if(!lamps.positions.some(([x,z])=>Math.hypot(lx-x,lz-z)<5))lamps.positions.push([lx,lz]);
    const setLamps=await track('lamps',()=>parkLamps(scene,lamps.positions,ground));
    progress('frame');
    report('Klargjør scenen …');
    // The street photo shows a granite rim. Derive its inner edge from
    // the mapped roundabout and the same fallback width as the asphalt.
    const rim=circle.map(([x,y])=>{
      const scale=1-(district.fallback_widths_m['Rundkjøring']/2+.06)/Math.hypot(x-e,y-n);
      return [e+(x-e)*scale,n+(y-n)*scale];
    });
    curbs(scene,[...streetFeatures,...teieCurbs(origin),schoolKerb(origin),{source_type_id:9,properties:{Materialtype:'Granitt'},points:rim}],origin,ground);
    const pavedClearance=createPavementClearance([{coords:district.surfaces_cm_from_nw.street,bounds:terrain.mesh.metadata.bounds},{coords:district.surfaces_cm_from_nw.parking,bounds:terrain.mesh.metadata.bounds},{coords:ring.street,bounds:ring.bounds}]);
    function streetLayer(data,terrainPayload){
      const artifact={...data,features:data.features.filter(f=>![9,87,181].includes(f.source_type_id))};
      const layer=createThreeStreetDetailLayer({artifact,terrainPayload,profile,roadsArtifact:{paths,buildingFootprints:[...features,...ring.buildings],worldBounds:ring.bounds,ground,pavedClearance}});
      weatherMarkings(layer.root,materials.roadAsphalt);
      scene.add(layer.root);
      return layer;
    }
    const street=streetLayer({...extra.street_detail,features:centralLines},terrain);
    const outerStreet=streetLayer({...ring.details,features:outerLines},ring.terrain);
    app.dataset.signPlacementUnresolved=String((street.stats.traffic_signs?.roadside_clearance_unresolved_count??0)+(outerStreet.stats.traffic_signs?.roadside_clearance_unresolved_count??0));
    app.dataset.openNvdbManholes=String(addOpenRoadDetails(scene,openGeo,origin,ground,ring.bounds));
    features.push(...ring.buildings);
    const vehicleId=cars.includes(params.get('vehicle'))?params.get('vehicle'):cars[0];
    const vehicle=fleet.create(vehicleId,0);scene.add(vehicle.car);
    addDriver(vehicle.car,personModels.hero_male);
    const speedLimits=widthSpeedLimits(openGeo.speedRules,extra.road_realism.width_features);
    app.dataset.nvdbSpeedMatched=String([...speedLimits.values()].filter(v=>v!==null).length);
    const volumes=widthVolumes(openGeo.volumeRules,extra.road_realism.width_features);
    const surfaceRules=widthSurfaces(openGeo.surfaceRules,extra.road_realism.width_features);
    app.dataset.nvdbSurfaceMatched=String([...surfaceRules.values()].filter(v=>v!==null).length);
    for(const segment of segments)segment.surface=surfaceRules.get(segment.sourceWidthId)??null;
    const roadTraffic=await traffic(scene,paths,origin,ground,fleet,personModels,speedLimits,volumes,extra.road_realism.width_features,openGeo.features,surfaceRules);
    app.dataset.nvdbVolumeRoutes=String(roadTraffic.stats().volumeRoutes);
    app.dataset.trafficPopulation=String(roadTraffic.stats().actors);
    app.dataset.trafficNetworkNodes=String(roadTraffic.stats().networkNodes);
    app.dataset.trafficNetworkEdges=String(roadTraffic.stats().networkEdges);
    app.dataset.trafficNetworkActors=String(roadTraffic.stats().networkActors);
    app.dataset.nvdbBumpRouteMatches=String(roadTraffic.stats().bumpRouteMatches);
    let vegetationStats='';
    const places=ui.get('#places');
    for(const [key,[title]] of Object.entries(landmarks.places))places.add(new Option(title,key));
    places.value=Object.hasOwn(landmarks.places,params.get('place'))?params.get('place'):landmarks.start;
    const start=cameraAt(landmarks.places[places.value],ground);
    const entrances=Object.values(landmarks.profiles).filter(p=>p.entrance&&profile.tier!=='low')
      .map(p=>({polygon:p.entrance}));
    if(profile.tier!=='low')entrances.push(...torgObstacles(origin),...plazaObstacles(origin));
    const parked=parking(scene,ground,origin,fleet,profile);
    app.dataset.parked=String(parked.obstacles.length);
    const blocked=colliders([...features,...entrances,...parked.obstacles],origin);
    const travel=createTravel({segments,ground,limit:1498,blocked,start,vehicle:vehicleId,traffic:roadTraffic});
    const walking=trafficPaths(paths,origin).walking;
    // Existing landmark positions are approximate activity attractors, snapped
    // onto mapped footways by the simulation (not claimed entrance geometry).
    const activityPlaces=[['torgshelter','transit'],['holdeplass','transit'],['torget','retail'],['rema','retail'],['kiwi','retail'],['kommunehus','public'],['hall','public'],['museum','public']].flatMap(([id,kind])=>{
      const place=landmarks.places[id];return place?[{id,kind,x:place[4],z:place[5]}]:[];
    });
    const people=createPedestrians({scene,models:personModels,routes:walking,ground,blocked,compact:profile.compact,
      getCars:()=>roadTraffic.contacts(),places:activityPlaces,profileNamespace:origin.join(':'),
      getPerspective:()=>ui.get('[data-action=perspective]').dataset.perspective});
    travel.mode(params.get("mode"));
    if(params.get('npc-dialog')==='1'&&!params.has('bench')){
      const button=document.createElement('button'),message=document.createElement('div');
      button.textContent='Snakk med NPC';button.style.cssText='position:absolute;right:12px;bottom:24%;z-index:6;background:#172526;color:white;border:1px solid #fff5;border-radius:10px;padding:10px';
      message.setAttribute('role','status');message.style.cssText='position:absolute;right:12px;bottom:30%;max-width:220px;z-index:6;background:#172526;color:white;padding:10px;border-radius:10px';message.hidden=true;
      let topic=0;button.onclick=async()=>{button.disabled=true;try{const reply=await people.interact(travel.state,['greeting','destination','weather'][topic%3]);if(reply)topic++;message.textContent=reply?.text??'Ingen tilgjengelig NPC innen 3 meter.';message.hidden=false;}finally{button.disabled=false;}};
      app.append(button,message);
    }
    places.onchange=()=>{
      Object.assign(start,cameraAt(landmarks.places[places.value],ground));
      travel.reset();places.blur();
      const url=new URL(location.href);url.searchParams.delete('mode');url.searchParams.set('place',places.value);history.replaceState(null,'',url);
    };
    const update=controls(ui,travel,ground,paths,features,origin,people.cycleAvatar,people.playerAnchors);
    const stream=profile.pilot?pilotTiles(scene,origin,ground,checked,app):null;
    let replay=params.get('route')==='smedstuvegen'? (await import('./pilot.mjs')).pilot(params,renderer,ground,manifest,blocked):null;
    let s=travel.state;
    if(replay&&!params.has('bench')){
      const take=document.createElement('button');
      take.textContent='Kjør selv';
      take.style.cssText='position:absolute;left:50%;bottom:12%;transform:translateX(-50%);z-index:5;background:#172526;color:white;border:1px solid #fff5;border-radius:12px;padding:12px 18px;font:600 15px system-ui';
      app.append(take);
      function resume(mode){
        if(!replay)return;
        replay=null;
        if(mode){
          Object.assign(travel.state,{x:s.x,z:s.z,yaw:s.yaw,mode:mode==='drone'?'walk':'drone'});
          travel.mode(mode);
        }
        s=travel.state;take.remove();
        const url=new URL(location.href);
        for(const k of ['route','view','metres'])url.searchParams.delete(k);
        history.replaceState(null,'',url);
      }
      take.onclick=()=>resume('car');
      places.addEventListener('change',()=>resume(false));
      app.querySelectorAll('[data-mode]').forEach(el=>{
        if(el.tagName==='BUTTON')el.addEventListener('click',()=>resume(el.dataset.mode),true);
      });
      window.addEventListener('keydown',event=>{
        if(!replay||event.repeat||event.target.matches?.('input,select,textarea'))return;
        const mode={Digit1:'drone',Digit2:'car',Digit3:'walk'}[event.code];
        if(mode)resume(mode);
      });
    }
    const backend=renderer.backend.isWebGPUBackend?'WebGPU':'WebGL2';
    const useEffects=exploreEffects(profile.id,backend,settings.effects==='1');
    const beauty=profile.ambientOcclusion&&params.get('contact')!=='0';
    const post=useEffects||beauty ? createGroundPostProcessing({renderer,scene,camera,profile:{...profile,
      screenSpaceReflections:useEffects&&profile.screenSpaceReflections,ambientOcclusion:beauty,
      ambientOcclusionRadius:1.18,ambientOcclusionStrength:.78,ambientOcclusionDistanceFallOff:.86,
      bloomStrength:.062,bloomThreshold:1.48,
      godRays:false,depthOfField:false,filmGrain:false,chromaticAberration:false,
      screenSpaceReflectionsResolutionScale:.5}}) : null;
    ui.get('#credit').textContent=[...manifest.attribution,'Poly Haven: HDRI og teksturerte vegetasjonsmodeller (CC0) · Kjøretøy og vegetasjon bearbeidet fra vinish.dev (CC BY 4.0) · Fotgjengere med CC0-grunnlag fra MakeHuman, Toigo/MRT og Cortu Johnstone · Eirik modellert i Blender · KI-genererte teksturreferanser · '+backend].join(' ');
    ui.get('#facts').textContent=(direct?'Forsøk med Kartverkets WCS-høyder i sentrum. ':'')+`3 × 3 km · ${buildingsLayer.features.length+ring.buildings.length} registrerte bygningsomriss, ${district.roof_candidates.length} mulige takflater, ${district.crowns.length} mulige trekroner med avstandsbasert 3D og ${street.stats.sign_point_count+outerStreet.stats.sign_point_count} skiltpunkter. For ${lamps.adjusted} lyspunkter er avstanden fra veimidten anslått fra oppgitt veiside. Høyde i dronevisningen er over bakken. Gående, trafikk, vær og slitasje er simulert. Utenfor sentrum er husene enkle volumer.`;
    if(openGeo.sources.length)ui.get('#facts').textContent+=' Supplerende kartlag: '+openGeo.sources.map(s=>s.attribution+' ('+s.license+')').join('; ')+'. Treslag og materialvalg er avledede visualiseringer.';
    let lighting=settings;
    const readNumeric=(key,fallback)=>params.has(key)&&params.get(key).trim()!==''&&Number.isFinite(Number(params.get(key)))?Number(params.get(key)):fallback;
    const npcClock=worldClock(readNumeric('npc-hour',null),readNumeric('npc-rate',0));
    function applyLighting(prefs){
      lighting=prefs;
      renderer.toneMappingExposure=prefs.exposure;
      setLamps(prefs.light==='dusk'||weather.rain>.72);
      mask.light({...prefs,rain:weather.rain??0});
      light.apply({...prefs,rain:weather.rain??0});
      light.follow(s.x,ground(s.x,s.z),s.z);
      app.dataset.lighting=prefs.light;
    }
    applyLighting(settings);
    bindSettings(app,settings,applyLighting);
    bindWeather(app,audio,params,prefs=>{
      weather=prefs;
      if(prefs.wet==null)travel.setRain(prefs.rain);
      else travel.setRoadWetness(prefs.wet);
      applyLighting(lighting);
      app.dataset.rain=String(prefs.rain);
      app.dataset.windStrength=String(prefs.wind);
    });
    const resize=()=>{
      const w=ui.canvas.clientWidth,h=ui.canvas.clientHeight;
      renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
    };
    resize();
    const observer=new ResizeObserver(resize);observer.observe(ui.canvas);
    let last=0,lastAudio=0,lastTravelX=s.x,lastTravelZ=s.z;
    const frame=now=>{
      replay?.begin();
      const dt=last?Math.min((now-last)/1000,.15):0;last=now;
      const input=update(dt,now,replay&&!params.has('bench')?s:null);
      if(replay)s=replay.move(travel.state,dt);
      vehicle.place(s,ground,Boolean(s.braking||input.brake>0.02||input.handbrake));
      const lens=s.mode==='drone'?(landmarks.places[places.value][7]??59):59;
      if(camera.fov!==lens){camera.fov=lens;camera.updateProjectionMatrix();}
      const yaw=s.yaw+s.look;
      if(s.mode!=='walk')delete app.dataset.bodyState;
      if(people.activePlayer(camera,s,dt)){
        app.dataset.bodyState=s.fall?(s.fall.rise?'rising':'fallen'):s.runBlend>.5?'running':s.speed>.01?'walking':'idle';
        app.dataset.walkCamera=ui.get('[data-action=perspective]').dataset.perspective;
      } else if(s.mode==='car'){
        delete app.dataset.walkCamera;
        const distance=6.7;
        const x=s.x-distance*Math.sin(yaw),z=s.z+distance*Math.cos(yaw);
        camera.position.set(x,Math.max(ground(x,z)+1.1,s.y+2.95-Math.sin(s.pitch)*3),z);
        camera.lookAt(s.x+Math.sin(yaw)*5,s.y+1.05+Math.sin(s.pitch)*3,s.z-Math.cos(yaw)*5);
      } else {
        delete app.dataset.walkCamera;
        camera.position.set(s.x,s.y,s.z);camera.rotation.set(s.pitch,-yaw,0,'YXZ');
      }
      stream?.update(camera,ui.canvas.height,now);
      parked.update(camera.position);
      const audibleTraffic=roadTraffic.render(camera.position,s);
      npcClock.advance(dt);
      const npcHour=npcClock.hour(lighting.light);
      people.setEnvironment({rain:weather.rain??0,light:lighting.light,hour:npcHour});
      people.stepCrowd(camera,dt,s);
      roadTraffic.setEnvironment({pedestrians:people.trafficContacts(),wet:s.wetness,visibility:1-.55*(weather.rain??0),hour:npcHour,demand:trafficDemand(npcHour)});
      const detail=JSON.stringify(vegetation.update(camera.position,camera));
      if(detail!==vegetationStats){vegetationStats=detail;app.dataset.vegetation=detail;}
      const gust=windAt(now/1000,s.x,s.z,weather.wind);
      wind.set(now/1000,gust,camera.position);
      const height=Math.max(0,s.y-ground(s.x,s.z));
      const movement=dt>0?Math.min(55,Math.hypot(s.x-lastTravelX,s.z-lastTravelZ)/dt):0;
      lastTravelX=s.x;lastTravelZ=s.z;
      rain(camera.position,dt,weather.rain,gust,mask,ground,s.wetness);
      const audioVehicle=s.mode==='car'?{...travel.vehicle.state,kind:travel.vehicle.params.kind,surface:s.surface,wetness:s.wetness}:undefined;
      audio.update({rain:weather.rain,mode:s.mode,x:s.x,y:s.y,z:s.z,yaw,wind:gust,height,
        steps:s.steps,wetness:s.wetness,speed:s.mode==='drone'?movement:s.speed,surface:mask.audioSurface(s.x,s.z),vehicle:audioVehicle,traffic:audibleTraffic});
      if(now-lastAudio>180){
        lastAudio=now;
        app.dataset.wetness=s.wetness.toFixed(4);
        app.dataset.carSurface=s.mode==='car'?s.surface??'':'';
        app.dataset.carRpm=s.mode==='car'?String(s.rpm):'';
        const trafficStats=roadTraffic.stats();
        app.dataset.npcTrafficState=JSON.stringify(trafficStats);
        const pedestrians=people.stats();
        app.dataset.pedestrians=String(pedestrians.visible);
        app.dataset.pedestrianPopulation=String(pedestrians.population);
        app.dataset.citizenActivities=JSON.stringify(pedestrians.activities);
        app.dataset.npcHour=npcHour.toFixed(2);
        app.dataset.citizenIntents=JSON.stringify(pedestrians.intents);
        app.dataset.npcTrafficDemand=trafficDemand(npcHour).toFixed(3);
        app.dataset.citizenAnchors=String(pedestrians.anchors);
        app.dataset.citizenNetworkNodes=String(pedestrians.networkNodes);
        app.dataset.citizenSocialEncounters=String(pedestrians.encounters);
        if(params.has('npc-proof'))app.dataset.npcBrainState=JSON.stringify({samples:pedestrians.brainSamples,alerts:pedestrians.trafficAlert,groups:pedestrians.activeGroups,stalled:pedestrians.stalledWalkers,restored:pedestrians.restoredProfiles,saved:pedestrians.profileSaved});
        if(params.has('npc-proof'))app.dataset.npcWorldSnapshot=JSON.stringify({schema:'nwe.npc-world/1',crs:'EPSG:25832',origin,axes:'x-east,z-south,y-up',units:'metres-seconds-radians',hour:npcHour,citizens:people.snapshot(),vehicles:roadTraffic.snapshot()});
        app.dataset.walkAvatar=pedestrians.avatar;
        if(params.has('people-proof')){
          app.dataset.walkEyeHeight=pedestrians.eye.toFixed(3);
          app.dataset.walkBodyVisible=String(s.mode==='walk'&&people.bodyInView(camera));
        }
        const a=audio.status();app.dataset.sound=a.enabled&&a.running?'on':'off';app.dataset.soundLevel=a.level.toFixed(4);
        app.dataset.soundSteps=String(a.steps);app.dataset.soundTraffic=String(a.trafficVoices);
      }
      light.follow(s.x,ground(s.x,s.z),s.z);
      if(post) post.render(); else renderer.render(scene,camera);
      replay?.end(stream?.stats());
    };
    report('Tegner første 3D-bilde …');
    frame(performance.now());
    renderer.setAnimationLoop(frame);
    progress('frame',true);
    app.dataset.backend=backend;
    app.dataset.graphics=settings.graphics;
    app.dataset.textures=profile.compact?'compact':'full';
    app.dataset.shadows=String(profile.shadowMapSize);
    app.dataset.msaa=String(renderer.samples);
    app.dataset.effects=post?.stats.effects.join(',') ?? '';
    console.info('Nannestad',backend,buildingsLayer.web_realism,street.stats,facades);
    window.addEventListener('pagehide',event=>{
      if(event.persisted)return;
      renderer.setAnimationLoop(null);observer.disconnect();
      stream?.dispose();post?.dispose(); street.dispose();outerStreet.dispose();ring.cover.dispose();library.dispose();cover.dispose();light.dispose();
      people.dispose();audio.dispose();vegetation.dispose();mask.dispose(); plantAssets.forEach(map=>map.dispose());
      scene.traverse(o=>{o.geometry?.dispose();o.material?.dispose?.();});
      renderer.dispose();
    },{once:true});
  }
}
