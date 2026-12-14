import survey from '../../../../engine/world/nannestad/teiealleen.json' with {type:'json'};

// Local presentation only. Three older OSM outlines intersect newer DOM roofs.
// Keep their source records intact, including the plane estimate at no. 12.
const replaced=new Set(['osm:way:617884800','osm:way:1006508440','osm:way:1006505755','dom:plane:4','osm:way:1006509696']);
const blocks=survey.rows.map(({number,center:[e,n],length,depth,azimuth})=>{
  const a=azimuth*Math.PI/180,s=Math.sin(a),c=Math.cos(a);
  const polygon=[[-1,-1],[-1,1],[1,1],[1,-1],[-1,-1]].map(([i,j])=>{
    const u=i*length/2,v=j*depth/2;
    return [e-u*s-v*c,n-u*c+v*s];
  });
  return {source_id:'smedhagen:'+number,polygon,building:'apartments',height_m:12,levels:4};
});
export const streetRow=features=>features.filter(f=>!replaced.has(f.source_id)).concat(blocks);
export const isStreetBlock=f=>f.source_id.startsWith('smedhagen:');
export function streetGarden(x,z){
  return survey.rows.some(({center:[e,n],length,depth,azimuth})=>{
    const a=azimuth*Math.PI/180,s=Math.sin(a),c=Math.cos(a);
    const dx=x-(e-611500),dz=z-(6677500-n);
    return Math.abs(dx*s-dz*c)<length*.5+1.6&&Math.abs(dx*c+dz*s)<depth*.5+5;
  });
}

// Local east/south stations on the two compiled Fortau paths. Positive offset
// points towards the houses. The clear width and reveal are estimates.
const stations=[[185.67,-34.85],[180.38,-27.08],[172.54,-14],[164.65,-.86],[151.65,20.63],[145.23,31.56],[141.03,38.6],[137.44,45.66],[136.36,47.6],[133.62,52.33],[130.84,56.77],[126.06,64.01],[121.94,70.46],[114.43,82.8],[103.6,101.13],[97.53,111.34],[92.86,119.73],[88.19,129.48],[82.45,142.94],[77.29,155.06]];
function offset(i,d){
  const [x,z]=stations[i],[a,b]=stations[Math.max(i-1,0)],[c,e]=stations[Math.min(i+1,stations.length-1)];
  const scale=d/Math.hypot(e-b,c-a);
  return [x+(e-b)*scale,z+(a-c)*scale];
}
export function teieCurbs([e,n]){
  return [[0,7],[9,19]].map(([a,b])=>({source_type_id:9,placement:'estimated-footpath',
    properties:{Materialtype:'Granitt'},points:stations.slice(a,b+1).map((_,i)=>{
      const [x,z]=offset(a+i,-1.11);return [e+x,n-z];
    })}));
}
export function gardens([e,n],patches){
  for(let i=0;i<stations.length-1;i++){
    const [x,z]=offset(i,1.76),[a,b]=offset(i+1,1.76);
    const count=Math.ceil(Math.hypot(a-x,b-z)/.51);
    for(let j=0;j<count;j++){
      const t=j/count,u=x+t*(a-x),v=z+t*(b-z);
      if(v>69&&v<152&&!(v>104&&v<113))patches.push([e+u,n-v,.73+.08*Math.sin(v*3),.08,.93,1.33]);
      if(v>-23&&v<43&&j%13===1)patches.push([e+u+1.61,n-v-.94,.82,.05,.72,1.15]);
    }
  }
}
export function kiwiPoint(u,d){return [238.654+.8585*u-.5128*d,-62.225+.5128*u+.8585*d];}
const pavement=[[3.7,9.35,37.8,42],[37.8,12,52,34],[-15.8,34.8,3.7,42]];
export function alleyPaved(x,z){
  if(x<70||x>285||z< -60||z>158)return false;
  const a=x-238.654,b=z+62.225,u=.8585*a+.5128*b,d=.8585*b-.5128*a;
  if(pavement.some(([l,t,r,h])=>u>=l&&u<=r&&d>=t&&d<=h))return true;
  if(z< -35||z>156)return false;
  return stations.some(([a,b],i)=>{
    if(!i||z<b-1.5&&z<stations[i-1][1]-1.5||z>b+1.5)return false;
    const [c,d]=stations[i-1],t=Math.max(0,Math.min(1,((x-c)*(a-c)+(z-d)*(b-d))/((a-c)**2+(b-d)**2)));
    return Math.hypot(x-c-(a-c)*t,z-d-(b-d)*t)<1.31;
  });
}
function triangles(a,b,c,d){return [a,b,c,a,c,d].flatMap(p=>p.map(v=>(v+500)*100));}
export const forecourt=()=>pavement.flatMap(([l,t,r,b])=>triangles(kiwiPoint(l,t),kiwiPoint(l,b),kiwiPoint(r,b),kiwiPoint(r,t)));
export const walkSurface=()=>stations.slice(1).flatMap((_,i)=>triangles(offset(i,-1.11),offset(i+1,-1.11),offset(i+1,1.34),offset(i,1.34)));
export function kiwiBays(){
  const angle=Math.atan2(.5128,.8585),bays=[];
  for(const [u,d,rotation,count] of [[7.25,15,1,6],[22,29,0,6],[39.4,26,0,5],[12.5,12.69,0,3]]){
    for(let i=0;i<count;i++){
      const [x,z]=kiwiPoint(u+(rotation?0:i*2.68),d+(rotation?i*2.68:0));
      bays.push([x,z,angle+rotation*Math.PI/2,[3,8,14].includes(bays.length)?-1:7*bays.length+3]);
    }
  }
  return bays;
}

// Fill between the level terrace decks and DTM. Taper to the local terrain
// before the footway. No changes to the terrain height artifact.
export function terraceGrades(ground,up){
  const positions=[],colors=[],indices=[],uvs=[];
  for(const {center:[e,n],length,depth,azimuth,number,floor} of survey.rows){
    const az=azimuth*Math.PI/180,s=Math.sin(az),c=Math.cos(az);
    const steps=Math.ceil(length/.48);
    for(let i=0;i<=steps;i++){
      const u=length*(i/steps-.5);
      for(let j=0;j<3;j++){
        const v=depth/2+(number===12?2.34:2.14)+[-.43,.12,number<12?2.16:1.35][j];
        const x=e-611500-u*s-v*c,z=6677500-n+u*c-v*s;
        const base=ground(x,z);
        const y=j===2?base-.105:Math.max(base-.05,floor-up-.058-j*.052);
        const k=positions.length/3;
        positions.push(x,y,z);uvs.push(x,-z);
        const f=(.92+.08*Math.sin(i*1.27))*(j===0?.47:1);
        colors.push(f*.64,f*.96,f*.86);
        if(i&&j)indices.push(k-4,k,k-1,k-4,k-3,k);
      }
    }
  }
  return {positions:new Float32Array(positions),colors:new Float32Array(colors),
    indices:new Uint16Array(indices),uvs:new Float32Array(uvs)};
}
