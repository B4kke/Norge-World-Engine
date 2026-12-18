import {drawProfile} from './profile-chart.mjs';
import {filters,kinds,roofs,sources,matches} from './inspection.mjs';

export function inspector({jump,layers,compare}){
  const panel=document.createElement('details');
  panel.id='inspector';
  panel.innerHTML=`<summary>Bygg og lag</summary>
    <div class="controls">
      <input id="find" type="search" aria-label="Søk etter bygg" placeholder="Søk på ID eller bygningstype">
      <select id="filter" aria-label="Filtrer bygg"></select>
      <div class="step"><button id="prev" aria-label="Forrige bygg">←</button>
        <button id="go">Vis treff</button><button id="next" aria-label="Neste bygg">→</button></div>
      <section id="spec" hidden><strong id="title"></strong>
        <details id="profile"><summary>Høydeprofil</summary><div id="graph"></div></details><dl></dl>
        <small>Materialer og detaljer er simulert</small>
        <button id="compare-map">Vis bygget i FKB</button></section>
      <fieldset><legend>Synlige lag</legend></fieldset>
    </div>`;
  document.body.append(panel);
  const get=id=>panel.querySelector('#'+id);
  const filter=get('filter'),find=get('find'),go=get('go');
  const controls=['Tak','Vegger','Detaljer','Terreng'].map((name,i)=>{
    const label=document.createElement('label'),input=document.createElement('input');
    input.type='checkbox';input.checked=true;input.id='layer-'+i;
    input.onchange=()=>layers(controls.map(c=>c.checked));
    label.append(input,name);panel.querySelector('fieldset').append(label);return input;
  });
  let rows=[],hits=[],current;
  function search(){
    hits=rows.filter(b=>matches(b,filter.value,find.value));
    const i=hits.indexOf(current);
    go.textContent=i>=0?(i+1)+' av '+hits.length:hits.length?'Vis '+hits.length+' treff':'Ingen treff';
    go.disabled=get('next').disabled=get('prev').disabled=!hits.length;
  }
  function move(step){
    if(!hits.length)return;
    const i=hits.indexOf(current);
    const j=i<0?(step<0?hits.length-1:0):(i+step+hits.length)%hits.length;
    jump(hits[j].id);
  }
  get('next').onclick=()=>move(1);get('prev').onclick=()=>move(-1);go.onclick=()=>move(0);
  find.oninput=filter.onchange=search;
  find.onkeydown=e=>{if(e.key==='Enter')move(0);};
  get('compare-map').onclick=()=>compare(current);
  window.addEventListener('keydown',e=>{
    if(e.ctrlKey||e.altKey||e.metaKey||e.composedPath().some(el=>['INPUT','SELECT','TEXTAREA'].includes(el.tagName)))return;
    if(e.key==='/'){e.preventDefault();panel.open=true;find.focus();}
    if(e.key==='Escape')panel.open=false;
  });
  return {
    reset(buildings){
      rows=buildings;current=null;get('spec').hidden=true;
      const rich=rows.some(b=>b.inspection);
      const old=filter.value;
      filter.replaceChildren(...Object.entries(filters).map(([key,name])=>new Option(name,key)));
      filter.value=rich&&old?old:'all';filter.hidden=!rich;
      controls.slice(0,3).forEach(c=>c.parentElement.hidden=!rich);
      search();
    },
    select(b){
      current=b;search();
      get('spec').hidden=!b;
      if(!b)return;
      const i=b.inspection;
      get('title').textContent=(kinds[i?.kind]??'Bygg')+' · '+b.id.split(':').at(-1);
      get('profile').hidden=!i?.profile;
      drawProfile(get('graph'),i?.profile);
      const finish={WoodSiding005:'Stående tre',WoodSiding009:'Liggende tre',Bricks104:'Tegl',plaster:'Puss'};
      const fields=i?{'Høyde':i.height.toFixed(1)+' m','Kilde':sources[i.height_source],
        ...(i.wall_material?{'Fasade':finish[i.wall_material]??i.wall_material}:{}),'Tak':i.roof_material==='standing-seam'?'Båndtekking':roofs[i.roof],'Utstikk':Math.round(i.overhang*100)+' cm',
        'Vinduer / dører':i.windows+' / '+i.doors,'Tillegg':[i.terrace?'Terrasse':'',i.chimney?'Pipe':''].filter(Boolean).join(', ')||'–'}:{'Trekanter':b.faces};
      panel.querySelector('dl').replaceChildren(...Object.entries(fields).flatMap(([k,v])=>{
        const a=document.createElement('dt'),d=document.createElement('dd');
        a.textContent=k;d.textContent=v;return [a,d];
      }));
      get('compare-map').hidden=!i||new URLSearchParams(location.search).get('fkb')==='0';
      panel.querySelector('small').hidden=!i;
      panel.open=true;
    }
  };
}
