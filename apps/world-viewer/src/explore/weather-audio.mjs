import { rainFraction } from './rain.mjs';
import { audioMix, footstepCounter, weatherSettings, WEATHER_KEY } from './weather-state.mjs';
import { driveAcoustics, footfallPCM, passingTraffic, randomGenerator } from './soundscape.mjs';

function noiseBuffer(ctx,seconds,seed,profile){
  const buffer=ctx.createBuffer(1,Math.round(seconds*ctx.sampleRate),ctx.sampleRate);
  const output=buffer.getChannelData(0),rand=randomGenerator(seed);
  let low=0,mid=0,drop=0,last=0;
  for(let i=0;i<output.length;i++){
    const white=rand();
    low+=.007*(white-low);mid+=.105*(white-mid);
    if(profile==='rain'&&rand()>.9983)drop=.4+(rand()+1)*.52;
    drop*=.976;
    const dribble=profile==='rain'?drop*(white-last)*.74:0;
    output[i]=Math.min(1,i/256,(output.length-1-i)/256)*(
      (profile==='wind'?8*low+mid*.37:profile==='tire'?1.3*mid+white*.21:mid*.62+white*.38)+dribble);
    last=white;
  }
  return buffer;
}

function gain(ctx,target,initial=0){
  const g=ctx.createGain();g.gain.value=initial;g.connect(target);return g;
}
function filter(ctx,target,type,hz,q=.6){
  const f=ctx.createBiquadFilter();f.type=type;f.frequency.value=hz;f.Q.value=q;f.connect(target);return f;
}
function pan(ctx,target,initial=0){
  const p=ctx.createStereoPanner();p.pan.value=initial;p.connect(target);return p;
}
function loop(ctx,target,buffer,offset=0){
  const src=ctx.createBufferSource();src.buffer=buffer;src.loop=true;src.connect(target);src.start(0,offset%buffer.duration);return src;
}
function oscillator(ctx,target,type,hz){
  const o=ctx.createOscillator();o.type=type;o.frequency.value=hz;o.connect(target);o.start();return o;
}
function stereoBed(ctx,target,type,frequency,buffer,cutoff=.68){
  return [-cutoff,cutoff].map((side,i)=>loop(ctx,filter(ctx,pan(ctx,target,side),type,frequency,.62),buffer,i*2.79));
}

export function createLandscapeAudio(AC=globalThis.AudioContext??globalThis.webkitAudioContext){
  let ctx,nodes,enabled=false,volume=.58,lastTick=0,level=0,stepNumber=0,trafficVoices=0;
  const footstep=footstepCounter();
  function open(){
    ctx=new AC({latencyHint:'interactive'});
    const meter=ctx.createAnalyser();meter.fftSize=512;meter.connect(ctx.destination);
    const compressor=ctx.createDynamicsCompressor();
    compressor.threshold.value=-20;compressor.knee.value=15;compressor.ratio.value=5;compressor.connect(meter);
    const master=gain(ctx,compressor);
    const exterior=filter(ctx,master,'lowpass',6200);
    const wind=gain(ctx,exterior),rustle=gain(ctx,exterior),road=gain(ctx,master),slip=gain(ctx,master),rain=gain(ctx,exterior);
    const engine=gain(ctx,master),induction=gain(ctx,master),rotor=gain(ctx,master);
    const windBuffer=noiseBuffer(ctx,9.1,82917,'wind'), grit=noiseBuffer(ctx,5.8,42314,'tire');
    const windFilter=filter(ctx,wind,'lowpass',760,.65);
    stereoBed(ctx,filter(ctx,windFilter,'highpass',43),'lowpass',1100,windBuffer,.48);
    stereoBed(ctx,rustle,'bandpass',1970,noiseBuffer(ctx,7.3,13867,'canopy'));
    const rainBuffer=noiseBuffer(ctx,11.09,739,'rain');
    stereoBed(ctx,rain,'highpass',1000,rainBuffer,.82);
    const tireFilter=filter(ctx,road,'bandpass',420,.7);
    stereoBed(ctx,tireFilter,'lowpass',1600,grit,.39);
    loop(ctx,filter(ctx,slip,'bandpass',1250,1.15),grit,2.1);
    const intakeFilter=filter(ctx,induction,'bandpass',390,.82);
    loop(ctx,intakeFilter,grit,.87);
    const engineFilter=filter(ctx,engine,'lowpass',480,.68);
    const eng=oscillator(ctx,gain(ctx,engineFilter,.61),'triangle',36);
    const engTone=oscillator(ctx,gain(ctx,engineFilter,.27),'sawtooth',71);
    const engThrum=oscillator(ctx,gain(ctx,engineFilter,.19),'sine',18);
    const spin=oscillator(ctx,filter(ctx,rotor,'lowpass',450),'triangle',96);
    const spinHarmonic=oscillator(ctx,gain(ctx,rotor,.18),'sine',192);
    const rotorBuffet=gain(ctx,rotor);
    loop(ctx,filter(ctx,rotorBuffet,'lowpass',280,.67),windBuffer,3.2);
    // One quieter motor per audible traffic vehicle; reusable four-voice budget.
    const passes=Array.from({length:4},(_,i)=>{
      const spatial=pan(ctx,exterior);
      const amp=gain(ctx,spatial);
      const eq=filter(ctx,amp,'lowpass',900);
      return {id:null,spatial,amp,eq,src:loop(ctx,eq,grit,i*.79),motor:oscillator(ctx,gain(ctx,eq,.22),'triangle',48)};
    });
    const steps=Object.fromEntries(['asphalt','gravel','grass'].map(surface=>[surface,Array.from({length:6},(_,i)=>{
      const wave=footfallPCM(surface,ctx.sampleRate,1617+i*733);
      const buffer=ctx.createBuffer(1,wave.length,ctx.sampleRate);buffer.getChannelData(0).set(wave);return buffer;
    })]));
    nodes={rainBuffer,rain,meter,master,exterior,wind,rustle,road,engine,induction,slip,rotor,rotorBuffet,
      windFilter,tireFilter,engineFilter,intakeFilter,eng,engTone,engThrum,spin,spinHarmonic,passes,steps,samples:new Float32Array(meter.fftSize)};
  }
  function target(param,value,at,tc=.12){param.setTargetAtTime(value,at,tc);}
  function playStep(speed,surface,wetness){
    const bank=nodes.steps[surface==='road'?'asphalt':surface]??nodes.steps.asphalt;
    const i=stepNumber++;
    const spatial=pan(ctx,nodes.master,i%2?.14:-.14);
    const amp=gain(ctx,spatial,Math.min(.78,.49+speed*.08));
    const src=ctx.createBufferSource();src.buffer=bank[i%bank.length];
    src.playbackRate.value=.92+(i%5)*.047;
    src.connect(amp);src.start();
    if(wetness>.01){
      // A short spray under the sole, using the existing rain noise bank.
      const spray=ctx.createBufferSource();
      spray.buffer=nodes.rainBuffer;
      const t=ctx.currentTime;
      const envelope=gain(ctx,amp);
      envelope.gain.linearRampToValueAtTime(.32*wetness,t+.012);
      envelope.gain.linearRampToValueAtTime(0,t+.13);
      spray.connect(envelope);
      spray.start(t,.5+(i%10),.14);
      spray.onended=()=>{spray.disconnect();envelope.disconnect();};
    }
    src.onended=()=>{src.disconnect();amp.disconnect();spatial.disconnect();};
  }
  function updateTraffic(s,t){
    const nearest=passingTraffic(s,s.traffic??[]);
    const ids=new Set(nearest.map(a=>a.id));
    for(const voice of nodes.passes)if(voice.id!=null&&!ids.has(voice.id)){
      voice.id=null;target(voice.amp.gain,0,t,.20);
    }
    for(const a of nearest){
      const voice=nodes.passes.find(v=>v.id===a.id)??nodes.passes.find(v=>v.id==null);
      voice.id=a.id;
      target(voice.spatial.pan,a.pan,t,.16);target(voice.amp.gain,a.level,t,.14);
      target(voice.eq.frequency,a.cutoff,t,.13);target(voice.src.playbackRate,a.rate,t,.14);
      target(voice.motor.frequency,42*a.rate,t,.14);
    }
    trafficVoices=nearest.length;
  }
  return {
    supported:typeof AC==='function',
    async toggle(){
      if(!this.supported)return false;
      try{
        if(!ctx)open();enabled=!enabled;
        if(enabled)await ctx.resume();
      }catch{
        enabled=false;return false;
      }
      target(nodes.master.gain,enabled?volume*.73:0,ctx.currentTime,.045);
      return enabled;
    },
    setVolume(v){volume=weatherSettings(null,v).volume;if(nodes)target(nodes.master.gain,enabled?volume*.73:0,ctx.currentTime,.045);},
    update(s){
      const stepping=footstep(s.mode,s.steps);
      if(!nodes||!enabled||ctx.state!=='running')return;
      if(stepping)playStep(Math.abs(s.speed),s.surface,s.wetness);
      const t=ctx.currentTime;if(t-lastTick<.05)return;lastTick=t;
      const mix=audioMix(s.mode,s.wind,s.height,s.speed);
      const car=s.mode==='car';
      const drive=driveAcoustics(s.speed,s.vehicle);
      for(const key of ['wind','rustle','rotor'])target(nodes[key].gain,mix[key],t);
      target(nodes.exterior.frequency,car?1250:6200,t);
      target(nodes.rain.gain,(s.rain??0)*.59,t);
      target(nodes.windFilter.frequency,360+45*s.wind+(s.mode==='drone'?Math.min(490,Math.abs(s.speed)*11):0),t);
      target(nodes.road.gain,car?drive.road:0,t);target(nodes.slip.gain,car?drive.slip:0,t,.065);
      target(nodes.tireFilter.frequency,car?drive.tireHz:620,t);
      target(nodes.engine.gain,car?drive.motor:0,t,.06);target(nodes.induction.gain,car?drive.induction:0,t,.06);
      target(nodes.engineFilter.frequency,car?315+drive.pulse*4:480,t,.08);
      target(nodes.intakeFilter.frequency,Math.min(1900,110+drive.pulse*6),t,.07);
      target(nodes.eng.frequency,drive.pulse,t,.06);target(nodes.engTone.frequency,drive.pulse*2.01,t,.06);
      target(nodes.engThrum.frequency,drive.pulse*.5,t,.09);
      target(nodes.spin.frequency,mix.rpm,t,.11);target(nodes.spinHarmonic.frequency,mix.rpm*2.05,t,.11);
      target(nodes.rotorBuffet.gain,s.mode==='drone'?.16+Math.min(.20,s.speed*.006):0,t);
      updateTraffic(s,t);
      nodes.meter.getFloatTimeDomainData(nodes.samples);
      level=Math.sqrt(nodes.samples.reduce((a,v)=>a+v*v,0)/nodes.samples.length);
    },
    status(){return {enabled,running:ctx?.state==='running',level:enabled?level:0,steps:stepNumber,trafficVoices:enabled?trafficVoices:0};},
    dispose(){if(ctx&&ctx.state!=='closed')void ctx.close();},
  };
}

export function bindWeather(app,audio,initial,apply){
  const wind=app.querySelector('[data-wind-speed]'), volume=app.querySelector('[data-sound-volume]'), speaker=app.querySelector('[data-action=sound]');
  let saved={};try{saved=JSON.parse(localStorage.getItem(WEATHER_KEY)??'{}');}catch{}
  const rain=app.querySelector('[data-rain]');
  rain.value=100*rainFraction(initial.get('rain')??(saved?.rain??0)*100);
  const wet=app.querySelector('[data-wet]');
  let override=initial.has('wet');
  wet.value=override?100*rainFraction(initial.get('wet')):rain.value;
  let prefs=weatherSettings(initial.get('wind')??saved?.wind,saved?.volume);
  wind.value=prefs.wind; volume.value=prefs.volume;
  function update(event){
    if(event?.target===rain)override=false;
    if(event?.target===wet)override=true;
    if(!override)wet.value=rain.value;
    app.querySelector('[data-wet-value]').value=override?wet.value+' %':'Auto';
    prefs={wet:override?rainFraction(wet.value):null,...weatherSettings(wind.value,volume.value),rain:rainFraction(rain.value)};
    app.querySelector('[data-rain-value]').value=rain.value+' %';
    app.querySelector('[data-wind-value]').value=prefs.wind+' m/s';
    app.querySelector('[data-volume-value]').value=Math.round(prefs.volume*100)+' %';
    const badge=app.querySelector('[data-wind-badge]');
    badge.textContent=prefs.wind===0?'Vindstille':prefs.wind+' m/s fra nordvest';
    if(prefs.rain)badge.textContent+=' · Regn '+rain.value+' %';
    audio.setVolume(prefs.volume);apply(prefs);
  }
  update();
  for(const slider of [wind,volume,rain,wet]){
    slider.addEventListener('input',update);
    slider.addEventListener('change',()=>{
      try{localStorage.setItem(WEATHER_KEY,JSON.stringify(prefs));}catch{}
      const url=new URL(location.href);
      if(override)url.searchParams.set('wet',wet.value);else url.searchParams.delete('wet');
      url.searchParams.set('rain',rain.value);
      url.searchParams.set('wind',wind.value);
      history.replaceState(null,'',url);
    });
  }
  speaker.setAttribute('aria-label','Slå på lyd');
  speaker.setAttribute('aria-pressed','false');speaker.disabled=!audio.supported;
  speaker.addEventListener('click',async()=>{
    const enabled=await audio.toggle();
    speaker.setAttribute('aria-pressed',String(enabled));
    speaker.setAttribute('aria-label',enabled?'Slå av lyd':'Slå på lyd');
    speaker.title=enabled?'Lyd på':'Lyd av';
  });
}
