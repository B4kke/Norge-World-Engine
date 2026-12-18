import {boundingBox,distanceBetween,pixelAt,pointAt,positionFromSearch,validCenter,widths} from './fkb-review-geometry.mjs';
import themes from './fkb-themes.json' with {type:'json'};

const endpoint='https://wms.geonorge.no/skwms1/wms.fkb';
const url=params=>endpoint+'?'+new URLSearchParams({SERVICE:'WMS',VERSION:'1.3.0',...params});
const pixels=768;

// Draw filled areas before boundaries. Use one server-rendered map per user choice.
export function mapRequest(center,size,selected){
  if(!widths.includes(size)||!validCenter(center))throw Error('Invalid FKB window');
  const layers=[7,6,2,9,3,5,4,8,1,0].filter(i=>selected.includes(i)).flatMap(i=>themes[i].layers);
  if(!layers.length)throw Error('No FKB theme');
  return {REQUEST:'GetMap',LAYERS:layers.join(','),STYLES:'',CRS:'EPSG:25832',BBOX:boundingBox(center,size).join(','),
    WIDTH:pixels,HEIGHT:pixels,FORMAT:'image/png',TRANSPARENT:'FALSE',BGCOLOR:'0xFFFFFF'};
}

export function identify(request,x,y){
  const pixel=f=>Math.max(0,Math.min(pixels-1,Math.floor(f*pixels)));
  return url({...request,REQUEST:'GetFeatureInfo',QUERY_LAYERS:request.LAYERS,I:pixel(x),J:pixel(y),
    INFO_FORMAT:'text/plain',FEATURE_COUNT:10});
}

export function review({origin,camera,draw,centerPoint,provenance,invalidate=()=>{},label='FKB · sammenlign med 3D'}){
  const panel=document.createElement('aside');
  panel.id='fkb-review';
  const root=panel.attachShadow({mode:'open'});
  root.innerHTML=`
    <style>
      :host{position:fixed;inset:max(12px,env(safe-area-inset-top)) max(12px,env(safe-area-inset-right)) auto auto;z-index:1000;color:#eaf6fc;font:14px/1.45 system-ui}
      details{background:#0e1b25f5;border:1px solid #547180;border-radius:16px;padding:12px;max-height:calc(100dvh - 54px);overflow:auto}
      details[open]{width:min(850px,calc(100vw - 56px))}
      summary,button,select,label{cursor:pointer}summary{font-weight:650}a{color:#94e6da}
      button,select{font:inherit;color:#102738;padding:5px 10px;min-height:44px;border:none;border-radius:10px;background:#daf2ef}
      nav,footer{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:10px}
      section{display:grid;grid-template-columns:repeat(auto-fit,minmax(152px,1fr));gap:6px;margin:12px 0}
      label{display:flex;align-items:center;gap:4px}input{accent-color:#13b9a5}
      main{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:6px}
      img,canvas{width:100%;aspect-ratio:1;display:block;margin-top:4px}img,canvas{cursor:crosshair}
      .view{position:relative;aspect-ratio:1;background:#173345;overflow:hidden}
      .view img,.view canvas{margin-top:0}.view svg,.view .overlay{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
      #status{min-height:1.5em}.tag{font-variant-numeric:tabular-nums;color:#b9dae4}
      .on{background:#73e7c1}.view svg line{stroke:#ee9e42;stroke-width:1;vector-effect:non-scaling-stroke}
      .view svg circle{fill:#ec9846;stroke:#102738;stroke-width:.4}
      [hidden]{display:none}p{margin:6px 0;color:#bbd5df}
      @media(max-width:650px){:host{top:max(66px,calc(env(safe-area-inset-top) + 62px))}details{padding:8px;max-height:calc(100dvh - 80px)}details[open]{width:min(850px,calc(100vw - 44px))}main{grid-template-columns:1fr}summary{min-height:28px}}
      .themes,.themes[open]{width:auto;margin:8px 0;padding:8px 10px;border-radius:9px;background:#162e3b}
      .themes summary{color:#a2f4d3}
      :host>details>summary{position:sticky;top:-12px;z-index:2;background:#0e1b25;padding:8px}
      #cursor{overflow-wrap:anywhere}
      #position,#status,#measure-status,#scene-status{font-size:12px}
      #scene-status:empty,#status:empty{display:none}
      button,select{color:#eff9ff;background:#1a3443;border:1px solid #385562;min-height:38px}
      button:hover,select:hover{border-color:#a2f4d3}.on{background:#a2f4d3;color:#073124}
    </style>
    <details><summary>FKB · sammenlign med 3D</summary>
    <nav><button id="dataset">Datasettets midtpunkt</button><button id="here">Under kamera</button>
    <select aria-label="Bredde i meter"><option>50</option><option>100</option><option>250</option><option selected>500</option></select> m
    <button id="reset">Bare taklinjer</button></nav>
    <details class="themes"><summary>Kartlag</summary><section></section><p id="checks"></p></details><div id="position" class="tag"></div>
    <nav><button id="measure" aria-pressed="false">Mål avvik</button><button id="clear">Nullstill måling</button>
    <label><input id="blend" type="checkbox">Legg 3D over kartet</label><label>Styrke <input id="opacity" type="range" min="0" max="100" value="45"></label>
    <button id="copy">Kopiér visning</button><button id="save">Lagre bevis (JSON)</button></nav>
    <p id="measure-status" role="status">Mål avvik: velg ett punkt i kartet og ett i 3D.</p><div id="cursor" class="tag" aria-live="off"></div>
    <div id="scene-status" role="status" class="tag"></div><div id="status" role="status"></div>
    <main><div>FKB WMS · klikk for punktoppslag<div class="view" id="reference"><div id="map"></div>
    <canvas class="overlay" width="768" height="768" hidden></canvas><svg viewBox="0 0 100 100" aria-hidden="true"></svg></div></div>
    <div>3D-scene · klikk for å sentrere<div class="view" id="actual">
    <canvas width="768" height="768"></canvas><svg viewBox="0 0 100 100" aria-hidden="true"></svg></div></div></main>
    <footer>© <a href="https://www.kartverket.no/api-og-data/vilkar-for-bruk" target="_blank" rel="noopener">Kartverket / Geovekst</a>
    <a id="original" target="_blank" rel="noopener">Åpne kart</a><button id="retry">Hent på nytt</button></footer>
    <p>Tomme kart kan skyldes dekning eller målestokk. 3D-bildet viser innlastede objekter.</p></details>`;
  document.body.append(panel);
  const get=q=>root.querySelector(q);
  get('summary').textContent=label;
  const boxes=themes.map(t=>{
    const label=document.createElement('label'),input=document.createElement('input');
    input.type='checkbox';label.title=t.check;label.append(input,t.name);get('section').append(label);
    return input;
  });
  const location=new URL(window.location.href);
  const initial=positionFromSearch(location.searchParams);
  let center=initial?.center??[...centerPoint],pending=true,measuring=false,mark=[null,null];
  let mapState='pending',sceneState='pending',capturedAt=null,activeRequest=null;
  let mapTimeout=null;
  const actual=get('#actual canvas'),overlay=get('#reference canvas');
  if(initial)get('select').value=String(initial.size);
  const themesSelected=()=>boxes.flatMap((b,i)=>b.checked?[i]:[]);
  const trim=v=>v.toFixed(2);
  const labelPoint=p=>p.map(trim).join(' / ');
  function pickAt(event){
    const rect=event.currentTarget.getBoundingClientRect();
    const fraction=(v,start,len)=>Math.max(0,Math.min(1,(v-start)/Math.max(len,1)));
    return pointAt(center,size(),fraction(event.clientX,rect.left,rect.width),fraction(event.clientY,rect.top,rect.height));
  }
  function updateMarkers(){
    const menu=get('#measure-status');
    if(mark.every(Boolean)){
      const delta=distanceBetween(...mark);
      menu.textContent='Kart → 3D: '+trim(delta.meters)+' m · Δ øst '+trim(delta.deltaE)+' m · Δ nord '+trim(delta.deltaN)+' m. Visuelt avvik, ikke landmåling.';
    }else menu.textContent='Mål avvik: velg ett punkt i kartet og ett i 3D.';
    for(const selector of ['#reference svg','#actual svg']){
      const svg=get(selector);svg.replaceChildren();
      const ps=mark.map(p=>p?pixelAt(center,size(),p).map(n=>n*100):null);
      const make=(type,attrs)=>{
        const element=document.createElementNS('http://www.w3.org/2000/svg',type);
        for(const [key,value] of Object.entries(attrs))element.setAttribute(key,value);
        svg.append(element);
      };
      if(ps.every(Boolean))make('line',{x1:ps[0][0],y1:ps[0][1],x2:ps[1][0],y2:ps[1][1]});
      for(const p of ps)if(p)make('circle',{cx:p[0],cy:p[1],r:1.1});
    }
  }
  function overlayState(){
    overlay.hidden=!(get('#blend').checked&&sceneState==='ready'&&mapState==='ready');
    overlay.style.opacity=Number(get('#opacity').value)/100;
  }
  function evidence(){
    const delta=mark.every(Boolean)?distanceBetween(...mark):null;
    return {schema:'nwe-fkb-comparison/v1',source:'Kartverket / Geovekst FKB WMS',
      provenance,crs:'EPSG:25832',center:[...center],widthMeters:size(),bbox:boundingBox(center,size()),
      pixels,metersPerPixel:size()/pixels,selectedThemes:themesSelected().map(i=>themes[i].name),
      mapState,sceneState,capturedAt,mapRequest:activeRequest?url(activeRequest):null,marks:{reference:mark[0],scene:mark[1]},delta,
      caveat:'Manuelt valgt, visuelt avvik. WMS er kartbilde; 3D viser bare innlastede objekter.'};
  }
  const size=()=>Number(get('select').value);
  function refresh(){
    clearTimeout(mapTimeout);
    const selected=themesSelected();
    get('.themes summary').textContent='Kartlag · '+(selected.map(i=>themes[i].name).join(', ')||'Ingen valgt');
    activeRequest=null;mapState='pending';overlayState();
    get('#map').replaceChildren();
    const status=get('#status'),link=get('#original');
    link.hidden=true;
    get('#position').textContent='Nord opp · EPSG:25832 · senter '+center.join(' / ')+' · '+size()+' × '+size()+' m · '+trim(size()/pixels)+' m/piksel';
    get('#checks').textContent=selected.map(i=>themes[i].check).join(' · ');
    if(!selected.length){status.textContent='Velg minst ett tema.';mapState='no-layers';return;}
    const request=mapRequest(center,size(),selected);activeRequest=request;
    const img=new Image();
    img.alt='FKB fra Kartverket';img.hidden=true;
    get('#map').append(img);
    status.textContent='Henter kart …';
    img.onerror=()=>{if(img.isConnected){clearTimeout(mapTimeout);mapState='error';overlayState();status.textContent='Kartet kunne ikke lastes. Prøv igjen.';}};
    mapTimeout=setTimeout(()=>{if(img.isConnected&&mapState==='pending'){
      mapState='timeout';overlayState();status.textContent='Kartet svarer ikke ennå. Du kan hente på nytt.';
    }},12000);
    img.onload=()=>{
      if(!img.isConnected)return;
      if(img.naturalWidth!==pixels||img.naturalHeight!==pixels)return img.onerror();
      clearTimeout(mapTimeout);mapState='ready';status.textContent='Kartbilde lastet. Tomme felt er ikke bevis på manglende objekter.';img.hidden=false;link.hidden=false;link.href=img.src;overlayState();
    };
    img.onclick=event=>{
      if(measuring){mark[0]=pickAt(event);updateMarkers();return;}
      const rect=img.getBoundingClientRect();
      window.open(identify(request,(event.clientX-rect.left)/rect.width,(event.clientY-rect.top)/rect.height),'_blank','noopener,noreferrer');
    };
    img.src=url(request);
  }
  function focus(next){
    if(!validCenter(next)){get('#scene-status').textContent='Utsnittet er utenfor debug-verktøyets koordinatområde.';return;}
    center=next;pending=true;capturedAt=null;sceneState='pending';
    get('#scene-status').textContent='Venter på nytt 3D-bilde …';overlayState();updateMarkers();refresh();invalidate();
  }
  get('#dataset').onclick=()=>{get('select').value='500';focus([...centerPoint]);};
  get('#here').onclick=()=>focus([Math.round(origin[0]+camera.position.x),Math.round(origin[1]-camera.position.z)]);
  actual.onclick=event=>{
    if(sceneState!=='ready')return;
    const p=pickAt(event);
    if(measuring){mark[1]=p;updateMarkers();return;}
    focus(p.map(Math.round));
  };
  for(const sel of ['#reference','#actual'])get(sel).addEventListener('pointermove',event=>{
    get('#cursor').textContent='Øst / nord: '+labelPoint(pickAt(event));
  });
  get('#measure').onclick=()=>{
    measuring=!measuring;get('#measure').classList.toggle('on',measuring);
    get('#measure').setAttribute('aria-pressed',String(measuring));
  };
  get('#clear').onclick=()=>{mark=[null,null];updateMarkers();};
  get('#blend').onchange=overlayState;get('#opacity').oninput=overlayState;
  get('#copy').onclick=async()=>{
    const share=new URL(window.location.href);
    for(const [key,value] of Object.entries({fkb:1,fkbE:trim(center[0]),fkbN:trim(center[1]),fkbM:size(),fkbL:themesSelected().join(',')}))
      share.searchParams.set(key,value);
    try{
      await navigator.clipboard.writeText(share.href);
      get('#cursor').textContent='Visningslenken er kopiert.';
    }catch{get('#cursor').textContent=share.href;}
  };
  get('#save').onclick=()=>{
    const target=document.createElement('a');
    const address=URL.createObjectURL(new Blob([JSON.stringify(evidence(),null,2)],{type:'application/json'}));
    target.href=address;target.download='nwe-fkb-bevis.json';target.click();setTimeout(()=>URL.revokeObjectURL(address),1000);
  };
  get('select').onchange=()=>focus(center);
  get('section').onchange=refresh;
  get('#retry').onclick=()=>focus(center);
  get('#reset').onclick=()=>{boxes.forEach((b,i)=>b.checked=i===0);refresh();};
  const persistedLayers=location.searchParams.get('fkbL');
  const details=get('details');
  if(persistedLayers!==null&&/^\d(?:,\d)*$/.test(persistedLayers)){
    const selected=new Set(persistedLayers.split(',').map(Number));boxes.forEach((b,i)=>b.checked=selected.has(i));
  }else boxes[0].checked=true;
  details.addEventListener('toggle',()=>{document.body.classList.toggle('map-open',details.open);if(details.open){pending=true;refresh();invalidate();}});
  return {
    inspect(point,span){
      get('select').value=String(widths.find(w=>w>=span*1.35)??500);
      mark=[null,null];
      if(details.open)focus(point);
      else{center=point;pending=true;details.open=true;invalidate();}
    },
    redraw(){pending=true;invalidate();},
    snapshot(){
      if(!pending||!details.open)return;
      pending=false;
      try{
        draw(actual,center[0]-origin[0],origin[1]-center[1],size());
        overlay.getContext('2d').drawImage(actual,0,0);
        capturedAt=new Date().toISOString();sceneState='ready';
        get('#scene-status').textContent='';
      }catch{
        sceneState='error';get('#scene-status').textContent='3D-bildet kunne ikke tas. Prøv Hent på nytt.';
      }
      overlayState();
    },
    dispose(){document.body.classList.remove('map-open');clearTimeout(mapTimeout);panel.remove();}
  };
}
