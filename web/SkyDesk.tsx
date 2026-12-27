import {memo,useImperativeHandle,type Ref,useEffect,useLayoutEffect,useRef,useState} from "react";
import {ChevronLeft,ChevronRight,ListFilter,Check,MapPin,Maximize2,X,Settings2,CloudSun,ArrowRight} from "lucide-react";
import {StationPhoto,placeFor} from "./StationPhoto";
import {CaseCurve,deg,facts} from "./CaseFacts";
import {time} from "./api";
import type {Event as CaseEvent, Detail, Observation} from "./types";

export function StationScene({event,detail,readRef,review}:{event:CaseEvent;detail:Detail|null;readRef:Ref<(row:Observation|undefined)=>void>;review:boolean}){
 const [reading,read]=useState<Observation>();
 useImperativeHandle(readRef,()=>read,[]);
 const place=placeFor(event.station_id);
 const [photo,setPhoto]=useState(""),[last,setLast]=useState("");
 const dialog=useRef<HTMLDialogElement>(null);
 const next=place?.url??"";
 useEffect(()=>{
   if(!next){setPhoto("");setLast("");return}
   let active=true; const img=new Image();
   img.onload=()=>{if(active){setLast(photo);setPhoto(next)}};
   img.onerror=()=>{if(active){setLast("");setPhoto("")}};
   img.src=next;
   return ()=>{active=false}
 },[next]);
 const [inspect,setInspect]=useState<Observation>();
 useEffect(()=>{setInspect(undefined)},[event.id]);
 const row=review?inspect??(detail?facts(detail).target:undefined):detail?reading:undefined;
 const sameDay=event.start.slice(0,10)===event.end.slice(0,10);
 return <>
 <div className="station-land" data-has={!!photo} data-airport={place?.code==="ZBAD"}>
 {last&&<img src={last} alt="" />}
 {photo&&<img key={photo} src={photo} alt="" onAnimationEnd={()=>setLast("")}/>}
 </div>
 <div className="station-id">
   <div><MapPin size={16}/> {place?.code??event.station_id} <span>{event.title}</span></div>
   <h2>{event.station}</h2>
   <time>{time(event.start)} — {time(event.end).slice(sameDay?11:0)} UTC</time>
 </div>
 {place&&photo===next&&<button className="land-zoom" onClick={()=>dialog.current?.showModal()} title="地标配图，非事件现场">{place.name}<Maximize2 size={15}/></button>}
 {place&&<dialog className="place-view" ref={dialog} onClick={e=>{if(e.target===dialog.current)dialog.current.close()}}><div>
 <header><b>{place.name}</b><button aria-label="关闭配图" onClick={()=>dialog.current?.close()}><X size={18}/></button></header>
 <img loading="lazy" src={place.url} alt={place.name}/>
 <footer><span>城市配图，非事件现场</span><a href={place.credit} target="_blank" rel="noopener">摄影来源与许可 ↗</a></footer>
 </div></dialog>}
 {row&&<div className="station-numbers">
 <time>{time(row.time).slice(sameDay?11:5)} UTC</time>
 {([["本站气温",row.temp_c],["邻站参考",row.neighbor_temp_v2],["本站温差",row.neighbor_residual]] as const).map(([label,n])=>
 <div key={label}><span>{label}</span><strong>{n==null?"缺测":deg(n).slice(0,-2)}{n!=null&&<small>°C</small>}</strong></div>)}</div>}
 {detail&&<div className="review-plot" hidden={!review}><CaseCurve key={detail.event.id} detail={detail} onRead={setInspect}/></div>}
 </>
}

const RailPhoto=memo(StationPhoto);

type RailProps={
 review:boolean;events:CaseEvent[]; selected:string; pick:(id:string)=>void; filters:React.ReactNode;
 reset:()=>void; filtered:boolean; tools:()=>void; next:()=>void;
}
export function EventRail({review,events,selected,pick,filters,reset,filtered,tools,next}:RailProps){
 const list=useRef<HTMLDivElement>(null),dialog=useRef<HTMLDialogElement>(null);
 const [bounds,setBounds]=useState([false,false]);
 const [expanded,expand]=useState(false);
 const [page,setPage]=useState(0);
 const [pages,setPages]=useState(1);
 const position=events.findIndex(e=>e.id===selected);
 function navigate(offset:number){
  const el=list.current;if(!el)return;
  el.scrollBy({top:offset*el.clientHeight,left:offset*(el.firstElementChild?.getBoundingClientRect().width??0)+offset*10,behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"instant":"smooth"})
 }
 useLayoutEffect(()=>{
   const el=list.current!;
   function measure(){
     const vertical=el.scrollHeight>el.clientHeight+2;
     const origin=vertical?el.scrollTop:el.scrollLeft;
     const before=origin>2,after=(vertical?el.scrollHeight-el.clientHeight:el.scrollWidth-el.clientWidth)>origin+2;
     setBounds(prev=>prev[0]===before&&prev[1]===after?prev:[before,after]);
     const count=Math.max(1,Math.ceil(el.scrollHeight/Math.max(1,el.clientHeight)-.01));
     setPages(count);setPage(origin+el.clientHeight>=el.scrollHeight-2?count-1:Math.floor((origin+2)/Math.max(1,el.clientHeight)))
   }
   function reveal(){
     const current=el.querySelector<HTMLElement>('[aria-pressed=true]');
     if(current){
       const top=current.offsetTop;
       if(top<el.scrollTop||top+current.offsetHeight>el.scrollTop+el.clientHeight)el.scrollTop=Math.floor(top/Math.max(1,el.clientHeight))*el.clientHeight;
       const left=current.offsetLeft,right=left+current.offsetWidth;
       if(left<el.scrollLeft||right>el.scrollLeft+el.clientWidth)el.scrollLeft=left-(el.clientWidth-current.offsetWidth)/2
     }
     measure()
   }
   function wheel(e:WheelEvent){
     if(e.ctrlKey||Math.abs(e.deltaX)>=Math.abs(e.deltaY)||el.scrollWidth<=el.clientWidth)return;
     const before=el.scrollLeft;el.scrollLeft+=e.deltaY*(e.deltaMode===1?25:1);
     if(before!==el.scrollLeft)e.preventDefault()
   }
   // The observer runs after layout, including its initial delivery. Reading
   // offsets here as well would force a second layout during the snapshot.
   const ro=new ResizeObserver(reveal);ro.observe(el);
   el.addEventListener("wheel",wheel,{passive:false});el.addEventListener("scroll",measure);
   return ()=>{ro.disconnect();el.removeEventListener("wheel",wheel);el.removeEventListener("scroll",measure)}
 },[selected,position,events.length,review]);
 const tiles=(expanded:boolean)=>events.map((e,i)=><button type="button" className="rail-event" key={e.id} title={[e.station,time(e.start),e.title].join(" · ")}
 aria-pressed={selected===e.id} onClick={()=>{pick(e.id);dialog.current?.close()}}
 onKeyDown={ev=>{
  if(!["ArrowLeft","ArrowRight","ArrowDown","ArrowUp","Home","End"].includes(ev.key))return;
  ev.preventDefault();const j=ev.key==="Home"?0:ev.key==="End"?events.length-1:i+(["ArrowLeft","ArrowUp"].includes(ev.key)?-1:1);
  if(!events[j])return;
  (ev.currentTarget.parentElement?.children[j] as HTMLElement)?.focus();
  if(!expanded)pick(events[j].id);
 }}>
 {placeFor(e.station_id)?<RailPhoto mini id={e.station_id}/>:<CloudSun size={24}/>}
 <span><b>{e.station}</b><time>{time(e.start).slice(5)}</time>
 <small>{e.title}{e.review&&<i><Check size={13}/>已复核</i>}</small></span></button>);
 return <section className="event-rail" aria-label="事件切换">
 <div className="rail-title"><button aria-label="打开事件队列与筛选" onClick={()=>{expand(true);dialog.current?.showModal()}}><ListFilter size={19}/>{filtered?"已筛选":"事件队列"}<small>{position+1} / {events.length}</small></button>
 <button title="导入、筛查与导出" onClick={tools}><Settings2 size={16}/>数据工具</button></div>
 <div className="queue-side-head"><div><strong>事件队列</strong><button onClick={next} disabled={!events.some(e=>e.id!==selected&&!e.review)}>下一件 <ArrowRight size={15}/></button><small>{events.length}</small></div>
 <div>{!expanded&&filters}</div></div>
 <button className="rail-shift" aria-label="向前浏览事件" disabled={!bounds[0]} onClick={()=>navigate(-1)}><ChevronLeft/></button>
 <div className="rail-list" ref={list}>{tiles(false)}{!events.length&&<button onClick={reset}>没有匹配的事件，清除筛选</button>}</div>
 <button className="rail-shift" aria-label="向后浏览事件" disabled={!bounds[1]} onClick={()=>navigate(1)}><ChevronRight/></button>
 <div className="rail-pages"><button aria-label="上一页" disabled={!bounds[0]} onClick={()=>navigate(-1)}><ChevronLeft size={19}/></button>
 <span>{page+1} / {pages}</span><button aria-label="下一页" disabled={!bounds[1]} onClick={()=>navigate(1)}><ChevronRight size={19}/></button></div>
 <dialog onClose={()=>expand(false)} className="sky-dialog" ref={dialog} onClick={ev=>{if(ev.target===dialog.current)dialog.current.close()}}>
 <header><h2>事件队列 · {events.length}</h2><button disabled={!events.some(e=>e.id!==selected&&!e.review)} onClick={()=>{next();dialog.current?.close()}}>下一件待复核 <ArrowRight size={16}/></button><button aria-label="关闭队列" onClick={()=>dialog.current?.close()}><X/></button></header>
 <div className="rail-filters">{expanded&&filters}<button onClick={reset}>重置</button></div>
 <div className="rail-expanded">{expanded&&tiles(true)}{!events.length&&<p>没有匹配的事件</p>}</div>
 </dialog>
 </section>
}
