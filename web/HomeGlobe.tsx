import {useState} from 'react'
import {MapPin,ChevronDown} from 'lucide-react'
import StationRelief from "./StationRelief";
import Earth from "./Earth";
import {coord,degrees,type Region} from "./regionData";

export default function Atlas({network,onSelect,site,values,change,stamp,moment}:{
 network:Region;onSelect:(index:number)=>void;site:number;stamp:string;moment:number;values:(number|null)[];change:(index:number)=>void
}){
 const stations=network.stations,active=stations[site];
 const [expanded,toggle]=useState(false)
 return <div className="atlas-network globe-scene" onKeyDown={e=>{if(e.key==='Escape')toggle(false)}}>
   <Earth station={active} change={change}/>
   <button className="atlas-trigger" title="查看区域地图" aria-expanded={expanded} onClick={()=>toggle(!expanded)}><MapPin size={16}/>{active.name}　{degrees(values[moment]??null)} <ChevronDown size={16}/></button>
   {expanded&&<div className="atlas-pop">
    <header><b>{network.name}站网</b><button aria-label="关闭站网地图" onClick={()=>toggle(false)}>×</button></header>
    <svg viewBox="356 148 392 255" role="group" aria-label={network.name+"站点分布"}>
      <StationRelief network={network} site={site} onSelect={onSelect}/>
    </svg>
    <small>{active.name} · {active.code.replace(/^(METAR_|CHI0000)/,'')}　{coord(active.lat,true)} / {coord(active.lon)}</small>
    <small>{stamp} UTC</small>
   </div>}
 </div>
}
