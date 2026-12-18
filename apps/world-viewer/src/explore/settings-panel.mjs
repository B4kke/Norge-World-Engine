import { GRAPHICS_KEYS, LIGHT_KEYS, LIGHTING, exploreSettings, storeSettings } from './settings.mjs';
const select=(name,label,choices)=>'<label class="district-field">'+label+'<select name="'+name+'">'+choices.map(([v,t])=>'<option value="'+v+'">'+t+'</option>').join('')+'</select></label>';
const levels=[['low','Lav'],['balanced','Balansert'],['high','Høy'],['ultra','Ultra']];
const auto=[['auto','Følg profilen']];
const shadow=[['0','Av'],...['512','1024','2048','4096'].map(n=>[n,n+' px'])];
const sliders=[['exposure','Eksponering','.55','1.7'],['fill','Omgivelseslys','.45','1.55'],['haze','Dis','0','1.8']];
export function settingsMarkup(){
  return `<dialog class="district-settings" aria-labelledby="district-settings-title">
    <button type="button" data-settings-close aria-label="Lukk grafikkinnstillinger">×</button>
    <h2 id="district-settings-title">Grafikk, vær og lys</h2>
    <section aria-labelledby="live-light"><h3 id="live-light">Lys i sanntid</h3>
    ${select('light','Lyssetting',Object.entries(LIGHTING).map(([key,preset])=>[key,preset.label]))}
    <div class="district-setting-grid">${sliders.map(([key,label,min,max])=>`<label class="district-field">${label} <output data-light-value="${key}"></output><input name="${key}" type="range" min="${min}" max="${max}" step=".05"></label>`).join('')}</div>
    </section>
    <section aria-labelledby="weather-controls"><h3 id="weather-controls">Vær og lyd</h3>
    <div class="district-setting-grid">
    <label class="district-field">Regn <output data-rain-value></output><input data-rain type="range" min="0" max="100" step="1"></label>
    <label class="district-field">Våt veibane <output data-wet-value></output><input data-wet type="range" min="0" max="100" step="1"></label>
    <label class="district-field">Vindstyrke <output data-wind-value></output><input data-wind-speed type="range" min="0" max="18" step="1"></label>
    <label class="district-field">Lydvolum <output data-volume-value></output><input data-sound-volume type="range" min="0" max="1" step=".05"></label>
    </div><p>Slå på lyd med høyttalerknappen. Vind og regn er simulert.</p></section>
    <section aria-labelledby="graphic-detail"><h3 id="graphic-detail">Bildekvalitet</h3>
    <p>Endringene nedenfor brukes når du trykker «Bruk grafikkvalg». Kartet lastes da på nytt.</p>
    <div class="district-setting-grid">
    ${select('graphics','Grunnprofil',levels)}
    ${select('aa','Kantutjevning',[...auto,['0','Av'],['2','2× MSAA'],['4','4× MSAA']])}
    ${select('res','Renderoppløsning',[...auto,...['0.75','1','1.25','1.5','2'].map(n=>[n,Math.round(Number(n)*100)+' %'])])}
    ${select('shadows','Skyggekvalitet',[...auto,...shadow])}
    ${select('textures','Teksturer',[...auto,['compact','Kompakt'],['full','Full kvalitet']])}
    ${select('vegetation','Vegetasjon',[...auto,...levels])}
    </div>
    <label class="district-field"><span><input type="checkbox" name="effects"> Eksperimentelle WebGPU-effekter</span></label>
    <p data-fx-support></p>
    <div class="district-setting-buttons"><button type="button" data-apply-graphics>Bruk grafikkvalg</button><button type="button" data-reset-settings>Nullstill</button></div>
    </section>
  </dialog>`;
}
export function bindSettings(app, initial, applyLight){
  const dialog=app.querySelector('.district-settings');
  const field=key=>dialog.querySelector('[name='+key+']');
  const store=p=>{try{storeSettings(window.localStorage,p);}catch{}};
  let prefs={...initial};
  const paint=()=>{
    for(const key of [...GRAPHICS_KEYS,...LIGHT_KEYS]){
      if(key==='effects')field(key).checked=prefs[key]==='1';
      else field(key).value=String(prefs[key]);
      const label=dialog.querySelector('[data-light-value='+key+']');
      if(label)label.value=Number(prefs[key]).toFixed(2)+'×';
    }
  };
  paint();
  function updateLive(){
    const candidate=new URLSearchParams(LIGHT_KEYS.map(k=>[k,field(k).value]));
    const next=exploreSettings(candidate,prefs);
    for(const key of LIGHT_KEYS)prefs[key]=next[key];
    for(const key of LIGHT_KEYS.filter(k=>k!=='light')){
      dialog.querySelector('[data-light-value='+key+']').value=Number(prefs[key]).toFixed(2)+'×';
    }
    store(prefs);
    const url=new URL(location.href);
    for(const key of LIGHT_KEYS)url.searchParams.set(key,prefs[key]);
    history.replaceState(null,'',url.href);
    applyLight(prefs);
  }
  for(const key of LIGHT_KEYS)field(key).addEventListener(key==='light'?'change':'input',updateLive);
  const effects=field('effects');
  const supported=Boolean(navigator.gpu)&&new URL(location.href).searchParams.get('renderer')!=='webgl2';
  effects.disabled=!supported;
  dialog.querySelector('[data-fx-support]').textContent=supported
    ? 'Krever Høy eller Ultra, og er ikke maskinvare-raytracing.'
    : 'Ekstra WebGPU-effekter er utilgjengelige i denne økten. Lysinnstillingene over virker likevel.';
  dialog.querySelector('[data-apply-graphics]').onclick=()=>{
    const url=new URL(location.href);
    for(const k of GRAPHICS_KEYS){
      const v=k==='effects'?Number(!effects.disabled&&effects.checked).toString():field(k).value;
      url.searchParams.set(k,v);
    }
    const next=exploreSettings(url.searchParams,prefs);
    store(next);
    // Navigating to the same URL with no hash is not uniformly treated as a reload.
    if(url.href===location.href)location.reload(); else location.assign(url.href);
  };
  dialog.querySelector('[data-reset-settings]').onclick=()=>{
    const url=new URL(location.href);
    for(const k of [...GRAPHICS_KEYS,...LIGHT_KEYS])url.searchParams.delete(k);
    const next=exploreSettings(url.searchParams,{},matchMedia('(pointer: coarse)').matches);
    store(next);
    if(url.href===location.href)location.reload(); else location.assign(url.href);
  };
  dialog.querySelector('[data-settings-close]').onclick=()=>dialog.close();
  app.querySelector('[data-action=settings]').onclick=()=>dialog.showModal();
}
