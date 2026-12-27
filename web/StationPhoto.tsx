import {networks} from "./networks";
import landmarks from "./landmarks.json";
import {useRef} from "react";
import {X} from "lucide-react";
const stations=networks.flatMap(n=>n.stations)
const path="/assets/landmarks/";
export function placeFor(id:string){
  const station=stations.find(s=>s.id===id||s.code===id||s.code.slice(-4)===id);
  if(!station)return;
  const code=station.code.slice(-4) as keyof typeof landmarks;
  const name=landmarks[code];
  if(name)return {station,code,name,url:path+code+'.webp',credit:path+'credits.html#'+code};
}
export function StationPhoto({id,mini=false,preview=false}:{id:string;mini?:boolean;preview?:boolean}){
 const dialog=useRef<HTMLDialogElement>(null);
 const place=placeFor(id);if(!place)return null;
 const {station,code,name,url,credit}=place;
 const img=<img key={code} src={url} alt="" loading="lazy" onError={e=>e.currentTarget.hidden=true}/>;
 if(mini)return <span className="airport-mini" title={name+" · 城市配图"}>{img}</span>;
 return <><button type="button" data-code={code} className={preview?"place-preview":"airport-photo"} onClick={()=>dialog.current?.showModal()} title={name+" · 地标配图，非事件现场"} aria-label={"查看地标配图 "+name}>{!preview&&<img src={url} alt="" loading="lazy" className="photo-ambience"/>}{img}{!preview&&<span>{name} ↗</span>}</button>
 <dialog ref={dialog} className="place-view" onClick={e=>{if(e.target===dialog.current)dialog.current.close()}}><div>
 <header><b>{name}</b><button type="button" onClick={()=>dialog.current?.close()} aria-label="关闭配图"><X size={18}/></button></header>
 <img src={url} loading="lazy" alt={name}/>
 <footer><span>{station.name} · {code}　城市配图，非事件现场</span><a href={credit} target="_blank" rel="noopener">摄影来源与许可 ↗</a></footer>
 </div></dialog></>
}
