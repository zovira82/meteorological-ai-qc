import {networks} from './networks';

export type Region = typeof networks[number];
export type Site = Region['stations'][number];
export const total = networks.reduce((sum,r)=>sum+r.stations.reduce((n,s)=>n+s.count,0),0);
export const hour = 3600000;
export const isoDay = (time:number)=>new Date(time).toISOString().slice(0,10);
export const finalDay = isoDay(Date.parse(networks[0].start)+(networks[0].hours-1)*hour);
export const coord = (v:number,lat=false)=>Math.abs(v).toFixed(2)+'°'+(lat?v<0?'S':'N':v<0?'W':'E');
export const degrees=(v:number|null)=>v===null?'缺测':v.toFixed(1)+'°C';
export function trace(values:(number|null)[],width:number,height:number){
 const actual=values.filter((v):v is number=>v!==null);
 const min=Math.min(...actual),span=Math.max(1,Math.max(...actual)-min);
 return values.map((v,i)=>v==null?'':(values[i-1]==null?'M':'L')+(i*width/(values.length-1)).toFixed(1)+','+(height-4-(v-min)/span*(height-8)).toFixed(1)).join(' ');
}
// One slot per station and UTC hour. Missing values remain gaps in charts and exports.
export function windowOf(region:Region,view:DataView,day:string,hours:number){
 const end=(Date.parse(day)-Date.parse(region.start))/hour+24;
 const start=end-hours;
 const value=(offset:number)=>{const raw=view.getInt16(offset,true);return raw===-32768?null:raw/100};
 const points=region.stations.map((_,s)=>Array.from({length:hours},(_,i)=>{
   const off=((s*region.hours)+start+i)*7;
   return {temp:value(off),dew:value(off+2),wind:value(off+4),minute:view.getUint8(off+6)};
 }));
 const count=points.reduce((n,p)=>n+p.filter(x=>x.temp!==null).length,0);
 function file(){
   const rows=['station_id,time,available_at,temp_c,dewpoint_c,wind_ms,latitude,longitude,elevation_m,source_station'];
   points.forEach((series,i)=>{
     const s=region.stations[i];
     series.forEach((r,j)=>{
       if(r.temp===null)return;
       const t=Date.parse(region.start)+(start+j)*hour;
       rows.push([s.id,new Date(t).toISOString(),new Date(t+r.minute*60000).toISOString(),r.temp,r.dew,r.wind,s.lat,s.lon,s.elev,s.code].join(','));
     });
   });
   return new File(['\ufeff',rows.join('\n')],region.name+'-'+isoDay(Date.parse(region.start)+start*hour)+'-'+day+'.csv',{type:'text/csv'});
 }
 return {count,file,temperatures:points.map(p=>p.map(r=>r.temp))};
}
