import {isIPv4} from 'node:net';
const asNumber=ip=>ip.split('.').reduce((n,p)=>(n<<8)|Number(p),0)>>>0;
export function privateLan(address){
  if(!isIPv4(address))return false;
  const [a,b]=address.split('.').map(Number);
  return a===10||(a===172&&b>=16&&b<=31)||(a===192&&b===168);
}
export function allowedClient(ip,lan){
  if(ip==='127.0.0.1')return true;
  if(!lan||!privateLan(ip))return false;
  const mask=asNumber(lan.netmask);
  return (asNumber(ip)&mask)===(asNumber(lan.address)&mask);
}
