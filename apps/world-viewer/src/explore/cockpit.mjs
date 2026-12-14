import './cockpit.css';
import { settingsMarkup } from './settings-panel.mjs';

const icons={
  drone:'<circle cx="6" cy="6" r="4"/><circle cx="18" cy="6" r="4"/><circle cx="6" cy="18" r="4"/><circle cx="18" cy="18" r="4"/><path d="m6 6 12 12M6 18 18 6"/>',
  car:'<path d="M4 17v3m16-3v3M2 11l2-1 2-6h12l2 6 2 1v6H2zM4 10h16M5 13.5h3m8 0h3"/>',
  walk:'<circle cx="14" cy="4" r="2"/><path d="m5 13 2-4 5-2 4 5 4 1m-8-6-2 8 5 3 1 4m-6-7-2 4-4 3"/>',
  reset:'<path d="M4 4v6h6M4 10a8 8 0 1 1 1 7"/>',
  help:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 4 2.8q-1 .3-1 2M12 17v.1"/>',
  full:'<path d="M3 9V3h6m6 0h6v6M3 15v6h6m12-6v6h-6"/>',
  sound:'<path d="M3 9v6h4l5 4V5L7 9zM16 9a4 4 0 0 1 0 6m3-9a8 8 0 0 1 0 12"/>',
  settings:'<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
  menu:'<path d="M4 7h16M4 12h16M4 17h16"/>',
  map:'<path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2zM9 4v14M15 6v14"/>',
  person:'<circle cx="12" cy="6" r="3"/><path d="M6 21c0-4 2.7-7 6-7s6 3 6 7"/>',
  logo:'<path d="m1 19 8-15 5 9 3-5 6 11H1zm5-9 3 2 3-2"/>',
};
const icon=name=>`<svg viewBox="0 0 24 24" aria-hidden="true">${icons[name]}</svg>`;
const modes=['drone','car','walk'];
const labels=['Drone','Bil','Til fots'];

export function dashboard(app){
  app.innerHTML=`<main class="district">
    <canvas id="view" tabindex="0" aria-label="3D-visning av Nannestad"></canvas>
    <div class="place district-panel">${icon('logo')}<div><strong>Nannestad</strong><select id="places" aria-label="Fly til sted"></select></div></div>
    <nav class="district-panel" aria-label="Reisemåte">${modes.map((m,i)=>`<button data-mode="${m}" aria-label="${labels[i]}" title="${labels[i]} (${i+1})">${icon(m)}<span class="mode-label">${labels[i]}</span></button>`).join('')}</nav>
    <div class="actions district-panel"><button data-action="menu" aria-label="Åpne meny" title="Meny" aria-haspopup="dialog" aria-controls="district-menu">${icon('menu')}</button></div>
    <div class="map district-panel" hidden><canvas width="300" height="300"></canvas><b>N</b></div>
    <div class="readout district-panel"><div><small data-wind-badge></small><small id="heading">NORD</small><output id="value"></output></div></div>
    <div class="touch">${[['KeyW','↑','Frem'],['KeyA','←','Venstre'],['KeyS','↓','Tilbake'],['KeyD','→','Høyre'],['KeyE','＋','Opp'],['KeyQ','−','Ned']].map(([k,v,l])=>`<button data-key="${k}" aria-label="${l}">${v}</button>`).join('')}</div>
    <div class="walk-stick" data-stick role="group" aria-label="Joystick for å gå: dra i retningen du vil gå">
      <div class="stick-ring" aria-hidden="true"><i class="stick-knob"></i></div>
      <span class="sr-only">Dra for å gå. Med tastatur bruker du W, A, S og D.</span>
    </div>
    <div class="touch-car">
      <div class="wheel" data-wheel role="slider" tabindex="-1" aria-label="Ratt, dra sidelengs" aria-valuemin="-100" aria-valuemax="100" aria-valuenow="0"><i class="spoke"></i><i class="topmark"></i></div>
      <div class="pedals">
        <button class="handbrake" data-handbrake aria-pressed="false" aria-label="Håndbrems, hold inne">Håndbrems</button>
        <div class="pedal-row">
          <div class="pedal brake" data-pedal="brake" role="slider" aria-label="Bremsepedal, trykk høyere for mer brems" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><span>Brems</span></div>
          <div class="pedal gas" data-pedal="gas" role="slider" aria-label="Gasspedal, trykk høyere for mer gass" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0"><span>Gass</span></div>
        </div>
      </div>
    </div>
    <div class="source">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> · Kartverket · Statens vegvesen · Copernicus</div>

    <dialog id="district-menu" class="district-menu" aria-labelledby="district-menu-title">
      <button type="button" class="menu-close" data-menu-close aria-label="Lukk meny">×</button>
      <p class="menu-kicker">Nannestad · 1×1 km</p>
      <h2 id="district-menu-title">Meny</h2>
      <div class="menu-grid">
        <button type="button" data-action="reset">${icon('reset')}<span>Til start</span><kbd>R</kbd></button>
        <button type="button" data-action="full">${icon('full')}<span>Fullskjerm</span></button>
        <button type="button" data-action="settings">${icon('settings')}<span>Grafikk og lys</span></button>
        <button type="button" data-action="sound" aria-pressed="false">${icon('sound')}<span>Lyd</span></button>
        <button type="button" data-action="map" aria-pressed="true">${icon('map')}<span>Kart</span></button>
        <button type="button" data-action="help">${icon('help')}<span>Kontroller og kilder</span></button>
      </div>
      <div class="menu-walk" hidden>
        <h3>Kameravinkel</h3>
        <div class="menu-seg" data-action="perspective" data-perspective="first" role="group" aria-label="Kameravinkel">
          <button type="button" data-view="first" aria-pressed="true">Første</button>
          <button type="button" data-view="third" aria-pressed="false">Tredje</button>
          <button type="button" data-view="portrait" aria-pressed="false">Portrett</button>
        </div>
        <button type="button" class="menu-wide" data-action="avatar">${icon('person')}<span>Neste person</span><kbd>N</kbd></button>
      </div>
      <p class="menu-note">Til fots på mobil: dra joysticken. I bil: ratt, pedaler og håndbrems.</p>
    </dialog>

    <dialog class="help-dialog"><button id="close" aria-label="Lukk">×</button><h2>Utforsk Nannestad</h2>
    <p>Velg drone, bil eller gange med 1, 2 og 3, eller bruk knappene øverst. Dra i bildet for å se deg rundt. Piltastene styrer blikket, men i bilmodus styrer de bilen i stedet. Velg et sted under Nannestad for å fly dit. R tar deg tilbake til valgt sted.</p>
    <p>Til fots: gå med WASD, eller dra joysticken på mobil. Figuren snur seg etter retningen du går, men kameraet blir der du ser. Shift løper, V bytter kameravinkel, P gir portrett, N bytter person og G får deg til å falle og reise deg.</p>
    <p>Drone: fly med WASD og juster høyden med Q og E. Hold Shift for å fly raskere. Bil: W gir gass, S bremser og rygger, A og D styrer, F slår styrehjelpen av eller på. Piltastene styrer også bilen (↑ gass, ↓ brems/rygg, ← → ratt), Space bremser og Shift er håndbrems. På mobil: dra rattet for analog styring og bruk gass-/bremsepedalene – trykk høyere på pedalen for mer.</p>
    <h3>Hva viser kartet?</h3><p id="facts"></p>
    <p>Høydene bygger på Kartverkets DTM1 og overflatemodell. Skiltpunkter og veilinjer kommer fra NVDB. Fasader, skiltutseende, vegetasjon og enkelte bredder er anslag. Himmelen er fra Poly Haven.</p>
    <details><summary>Kilder og rettigheter</summary><p id="credit"></p></details></dialog>
    ${settingsMarkup()}
  </main>`;
  const get=sel=>app.querySelector(sel);
  const dialog=get('.help-dialog');
  const menu=get('#district-menu');
  get('#close').onclick=()=>dialog.close();
  get('[data-menu-close]').onclick=()=>menu.close();
  get('[data-action=menu]').onclick=()=>menu.showModal();
  get('[data-action=help]').onclick=()=>dialog.showModal();
  get('[data-action=full]').onclick=()=>document.fullscreenElement?document.exitFullscreen():app.requestFullscreen();
  menu.addEventListener('click',event=>{if(event.target===menu)menu.close();});
  return {canvas:get('#view'), get, dialog, menu};
}

export function controls(ui,travel,ground,roads,features,origin,cycleAvatar,playerAnchors) {
  const {get,canvas,menu}=ui, keys=new Set(), s=travel.state;
  const modalOpen=()=>get('dialog[open]')!==null;
  const input={};
  let drag, lastMode, lastMap=0;
  const buttons=modes.map(m=>get('[data-mode='+m+']'));
  const compass=['N','NØ','Ø','SØ','S','SV','V','NV'];
  buttons.forEach((button,i)=>button.onclick=()=>travel.mode(modes[i]));
  get('[data-action=reset]').onclick=travel.reset;

  // Én meny samler alt som ikke må være synlig hele tiden.
  const walkMenu=get('.menu-walk');
  const perspective=get('[data-action=perspective]');
  function setView(view){
    if(s.mode!=='walk')return;
    perspective.dataset.perspective=view;
    for(const button of perspective.querySelectorAll('[data-view]'))button.setAttribute('aria-pressed',String(button.dataset.view===view));
  }
  const togglePerspective=()=>!s.fall&&setView(perspective.dataset.perspective==='first'?'third':'first');
  for(const button of perspective.querySelectorAll('[data-view]'))button.onclick=()=>setView(button.dataset.view);
  get('[data-action=avatar]').onclick=()=>cycleAvatar?.();

  // Menyvalg som skal lukke menyen når de brukes. Kartet blir åpent.
  menu.addEventListener('click',event=>{
    const action=event.target.closest('[data-action]')?.dataset.action;
    if(!action||action==='map')return;
    menu.close();
  },true);

  const mapPanel=get('.map');
  let mapOn=!matchMedia('(pointer: coarse)').matches;
  const paintMap=()=>{
    mapPanel.hidden=!mapOn;
    get('[data-action=map]').setAttribute('aria-pressed',String(mapOn));
    lastMap=0;
  };
  get('[data-action=map]').onclick=()=>{mapOn=!mapOn;paintMap();};
  paintMap();

  window.addEventListener('keydown',e=>{
    if(e.target.tagName==='SELECT'||modalOpen()||e.altKey||e.ctrlKey||e.metaKey)return;
    if(e.code==='Space' && e.target.tagName==='BUTTON')e.preventDefault();
    if(s.mode==='car' && (e.code==='Space'||e.code.startsWith('Arrow')))e.preventDefault();
    keys.add(e.code);
    if(e.repeat)return;
    if(e.code==='KeyR')travel.reset();
    if(s.fall&&['KeyV','KeyP','KeyN'].includes(e.code))return;
    if(e.code==='KeyV')togglePerspective();
    if(e.code==='KeyP')setView(perspective.dataset.perspective==='portrait'?'third':'portrait');
    if(e.code==='KeyG'&&s.mode==='walk'){
      setView('third');
      travel.toggleFall(playerAnchors?.());
    }
    if(e.code==='KeyN'&&s.mode==='walk')cycleAvatar?.();
    if(e.code==='KeyF')s.assist=!s.assist;
    if(e.code.startsWith('Digit'))travel.mode(modes[Number(e.key)-1]);
  });
  window.addEventListener('keyup',e=>keys.delete(e.code));
  window.addEventListener('blur',()=>keys.clear());
  for(const b of document.querySelectorAll('[data-key]')){
    b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);keys.add(b.dataset.key);};
    b.onlostpointercapture=()=>keys.delete(b.dataset.key);
  }

  // Analog gåjoystick: én peker, retiningsvektor, ingen kameradreiing.
  const stick=get('[data-stick]'),knob=get('.stick-knob');
  const stickState={x:0,y:0,id:null};
  const stickRadius=()=>stick.getBoundingClientRect().width*.31;
  const setStick=e=>{
    const r=stick.getBoundingClientRect(),max=stickRadius();
    let dx=e.clientX-(r.left+r.width/2),dy=e.clientY-(r.top+r.height/2);
    const length=Math.hypot(dx,dy)||1,clampScale=Math.min(1,max/length);
    dx*=clampScale;dy*=clampScale;
    stickState.x=dx/max;
    stickState.y=-dy/max;
    knob.style.transform=`translate(${dx}px,${dy}px)`;
  };
  stick.onpointerdown=e=>{
    stick.setPointerCapture(e.pointerId);stickState.id=e.pointerId;
    stick.classList.add('is-active');setStick(e);e.preventDefault();
  };
  stick.onpointermove=e=>{if(e.pointerId===stickState.id)setStick(e);};
  const endStick=e=>{
    if(e.pointerId!==stickState.id)return;
    stickState.id=null;stickState.x=stickState.y=0;
    stick.classList.remove('is-active');
    knob.style.transform='translate(0px,0px)';
  };
  stick.onpointerup=endStick;stick.onpointercancel=endStick;stick.addEventListener('lostpointercapture',endStick);
  const deadzone=v=>Math.abs(v)<.14?0:(v-Math.sign(v)*.14)/.86;

  // Analog mobile car controls: steering wheel + pedals (multi-touch safe,
  // one captured pointer per control) plus a hold-to-engage handbrake.
  const clamp01=x=>Math.max(-1,Math.min(1,x));
  const touch={steer:0,gas:0,brake:0,steerActive:false,gasActive:false,brakeActive:false};
  let kbThrottle=0,kbReverse=0,kbBrake=0,kbSteer=0,hbTouch=false;
  const wheelEl=get('[data-wheel]'),hbEl=get('[data-handbrake]');
  let wheelPointer=null,wheelStartX=0,wheelStartSteer=0;
  const endWheel=e=>{if(e.pointerId===wheelPointer){wheelPointer=null;touch.steerActive=false;}};
  wheelEl.onpointerdown=e=>{wheelEl.setPointerCapture(e.pointerId);wheelPointer=e.pointerId;wheelStartX=e.clientX;wheelStartSteer=touch.steer;touch.steerActive=true;e.preventDefault();};
  wheelEl.onpointermove=e=>{if(e.pointerId===wheelPointer)touch.steer=clamp01(wheelStartSteer+(e.clientX-wheelStartX)/110);};
  wheelEl.onpointerup=endWheel;wheelEl.onpointercancel=endWheel;wheelEl.addEventListener('lostpointercapture',endWheel);
  for(const name of ['gas','brake']){
    const el=get('[data-pedal='+name+']');let pid=null;
    const setFromEvent=e=>{const r=el.getBoundingClientRect();touch[name]=Math.max(0,Math.min(1,(r.bottom-e.clientY)/r.height));};
    el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);pid=e.pointerId;touch[name+'Active']=true;setFromEvent(e);e.preventDefault();};
    el.onpointermove=e=>{if(e.pointerId===pid)setFromEvent(e);};
    const end=e=>{if(e.pointerId===pid){pid=null;touch[name+'Active']=false;}};
    el.onpointerup=end;el.onpointercancel=end;el.addEventListener('lostpointercapture',end);
  }
  const setHb=value=>{hbTouch=value;hbEl.setAttribute('aria-pressed',String(value));};
  hbEl.onpointerdown=e=>{hbEl.setPointerCapture(e.pointerId);setHb(true);e.preventDefault();};
  const endHb=()=>setHb(false);
  hbEl.onpointerup=endHb;hbEl.onpointercancel=endHb;hbEl.addEventListener('lostpointercapture',endHb);
  get('.touch-car').addEventListener('contextmenu',e=>e.preventDefault());
  function look(dx,dy){
    if(s.mode==='car')s.look+=dx;
    else s.yaw+=dx;
    s.pitch=Math.min(1.17,Math.max(s.mode==='walk'?-1.554:-1.52,s.pitch+dy));
  }
  canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY];};
  canvas.onlostpointercapture=()=>drag=null;
  canvas.onpointermove=e=>{
    if(!drag)return;
    look((e.clientX-drag[0])*.004,(drag[1]-e.clientY)*.004);
    drag=[e.clientX,e.clientY];
  };
  const held=code=>Number(keys.has(code));
  const map=get('.map canvas').getContext('2d');
  const base=document.createElement('canvas');base.width=base.height=3000;
  const ctx=base.getContext('2d');ctx.translate(1500,1500);
  ctx.fillStyle='#476556';ctx.fillRect(-1500,-1500,3000,3000);
  ctx.fillStyle='#273f3a';
  for(const f of features) {
    ctx.beginPath();
    for(const [e,n] of f.polygon)ctx.lineTo(e-origin[0],origin[1]-n);
    ctx.fill();
  }
  for(const p of roads){
    ctx.beginPath();ctx.lineCap='round';
    ctx.strokeStyle=p.width_m?'#f6d8a4':'#b0bfb1';
    ctx.lineWidth=p.width_m||2.8;
    for(const [e,n] of p.points)ctx.lineTo(e-origin[0],origin[1]-n);
    ctx.stroke();
  }
  const approach=(value,target,rate,dt)=>value+Math.max(-rate*dt,Math.min(rate*dt,target-value));
  function update(dt,now,preview){
    if(modalOpen()){
      keys.clear();kbThrottle=kbReverse=kbBrake=kbSteer=0;setHb(false);
      touch.steerActive=touch.gasActive=touch.brakeActive=false;
      return Object.assign(input,{forward:0,right:0,up:0,fast:0,brake:0,handbrake:false});
    }
    const carMode=s.mode==='car';
    if(!carMode)look((held('ArrowRight')-held('ArrowLeft'))*dt*1.45,(held('ArrowUp')-held('ArrowDown'))*dt);
    // Keyboard pedals/steering are ramped (analog), touch controls are direct.
    kbThrottle=approach(kbThrottle,(held('KeyW')||(carMode&&held('ArrowUp')))?1:0,held('KeyW')||held('ArrowUp')?3.2:7,dt);
    kbReverse=approach(kbReverse,(held('KeyS')||(carMode&&held('ArrowDown')))?1:0,held('KeyS')||held('ArrowDown')?3.2:7,dt);
    kbBrake=approach(kbBrake,held('Space')?1:0,held('Space')?5:8,dt);
    const steerTarget=(held('KeyD')||(carMode&&held('ArrowRight'))?1:0)-(held('KeyA')||(carMode&&held('ArrowLeft'))?1:0);
    kbSteer=approach(kbSteer,steerTarget,steerTarget?5:6,dt);
    if(!touch.steerActive)touch.steer*=Math.exp(-dt*5);
    if(!touch.gasActive)touch.gas*=Math.exp(-dt*9);
    if(!touch.brakeActive)touch.brake*=Math.exp(-dt*9);
    const handbrake=carMode&&(hbTouch||held('ShiftLeft')||held('ShiftRight')||held('KeyB'));
    const walkForward=deadzone(stickState.y),walkRight=deadzone(stickState.x);
    Object.assign(input,carMode?{
      forward:touch.gasActive?touch.gas:kbThrottle-kbReverse,
      right:touch.steerActive?touch.steer:kbSteer,
      up:0,fast:0,
      brake:touch.brakeActive?touch.brake:kbBrake,
      handbrake,
    }:{
      forward:clamp01((held('KeyW')-held('KeyS'))+walkForward),
      right:clamp01((held('KeyD')-held('KeyA'))+walkRight),
      up:held('KeyE')-held('KeyQ'),
      fast:held('ShiftLeft')||held('ShiftRight'),
      brake:0,handbrake:false
    });
    if(carMode){
      const steerValue=input.right;
      wheelEl.style.setProperty('--rot',(steerValue*260).toFixed(1)+'deg');
      const now100=Math.round(steerValue*100);
      if(wheelEl.getAttribute('aria-valuenow')!==String(now100))wheelEl.setAttribute('aria-valuenow',String(now100));
      for(const name of ['gas','brake']){
        const el=get('[data-pedal='+name+']'),value=Math.round(touch[name]*100);
        el.style.setProperty('--fill',touch[name].toFixed(3));
        if(el.getAttribute('aria-valuenow')!==String(value))el.setAttribute('aria-valuenow',String(value));
      }
    }
    travel.update(dt,input);
    if(s.mode==='car'&&!drag&&!touch.steerActive&&Math.abs(input.right)<.05)s.look*=Math.exp(-dt*4);
    const display=preview??s;
    if(display.mode!==lastMode) {
      buttons.forEach((b,i)=>b.setAttribute('aria-pressed',modes[i]===display.mode));
      walkMenu.hidden=display.mode!=='walk';
      get('.district').dataset.mode=lastMode=display.mode;
      lastMap=0;
    }
    if(now-lastMap>70){
      lastMap=now;
      const degrees=(Math.round(display.yaw*180/Math.PI)%360+360)%360;
      const bearing=compass[Math.round(degrees/45)%8]+' · '+String(degrees).padStart(3,'0')+'°';
      get('#heading').textContent=preview?'Rute · '+Math.round(preview.distance||0)+' m':display.mode==='car'?'Styrehjelp '+(display.assist?'på':'av'):bearing;
      get('#value').textContent=display.mode==='car'?((display.gear||'')+' '+Math.round(Math.abs(display.speed)*3.6)+' km/t').trim():
        display.mode==='drone'?(display.y-ground(display.x,display.z)).toFixed(1)+' m':(ground(display.x,display.z)+origin[2]).toFixed(1)+' moh.';
      if(mapOn){
        map.fillStyle='#19302e';map.fillRect(0,0,300,300);
        map.drawImage(base,-1050-.8*display.x,-1050-.8*display.z,2400,2400);
        map.save();map.translate(150,150);map.rotate(display.yaw);
        map.strokeStyle='#203131';map.lineWidth=5;map.fillStyle='#c9ff8b';
        map.beginPath();map.moveTo(0,-23);map.lineTo(15,16);map.lineTo(0,9);map.lineTo(-15,16);map.closePath();map.stroke();map.fill();map.restore();
      }
    }
    return input;
  }
  return update;
}
