import {StationPhoto} from "./StationPhoto";
import {screenStations} from "./spikeCheck";
import {useLayoutEffect,useRef,useEffect,useMemo,useState,type ReactNode} from "react";
import {ArrowUpRight,ChevronLeft,ChevronRight,Globe2,Download} from "lucide-react";
import type {Preview} from './RegionalPreview';
import type {Dataset} from "./types";
import Atlas from "./HomeGlobe";
import {networks} from "./networks";
import {degrees,trace,isoDay,finalDay,hour,total,windowOf} from "./regionData";

const periods=[24,72,168,720];
const stationCount=networks.reduce((n,r)=>n+r.stations.length,0);
export default function ArchivePlayer({children,site,select,data,open,compare,locked,analyze}:{
 children:ReactNode;site:number;select:(index:number)=>void;data:Dataset|null;open:(id:string)=>void;compare:(station:string)=>void;locked:boolean;analyze:(f:File,preview:Preview)=>void
}){
 const hero=useRef<HTMLDivElement>(null)
 useLayoutEffect(()=>{
   const el=hero.current, page=el?.closest<HTMLElement>('.page-home')
   if(!el||!page)return
   const fit=()=>{
     const box=page.getBoundingClientRect()
     const room=Math.floor(window.innerHeight-box.bottom-window.scrollY+el.getBoundingClientRect().height)
     el.style.setProperty('--hero-room',room+'px')
   }
   const ro=new ResizeObserver(fit)
   ro.observe(page)
   ro.observe(el)
   fit()
   window.addEventListener('resize',fit)
   return ()=>{ro.disconnect();window.removeEventListener('resize',fit)}
 },[])
 const [index,setIndex]=useState(()=>Math.max(0,networks.findIndex(r=>r.name===sessionStorage.getItem("network-name"))));
 const [hours,setHours]=useState(()=>periods.find(h=>h===Number(sessionStorage.getItem("network-period")))??168);
 const [date,setDate]=useState(()=>sessionStorage.getItem("network-date")||finalDay);
 const [pack,setPack]=useState<{file:string;view:DataView}>();
 const [hover,setHover]=useState<number|null>(null);
 const [problem,setProblem]=useState(false), [retry,reload]=useState(0);
 const network=networks[index],current=network.stations[site];
 useEffect(()=>{setHover(null)},[index,date,hours]);
 const earliest=isoDay(Date.parse(network.start)+(hours-24)*hour);
 const day=date>=earliest&&date<=finalDay?date:date<earliest?earliest:finalDay;
 useEffect(()=>{
   sessionStorage.setItem("network-name",network.name);
   sessionStorage.setItem("network-period",String(hours));
   sessionStorage.setItem("network-date",day);
 },[network,hours,day]);
 useEffect(()=>{
   const controller=new AbortController();
   setProblem(false);
   fetch('/assets/domestic/'+network.file,{signal:controller.signal}).then(async r=>{
     if(!r.ok)throw Error();
     const buffer=await r.arrayBuffer();
     if(buffer.byteLength!==network.hours*network.stations.length*7)throw Error();
     if(!controller.signal.aborted)setPack({file:network.file,view:new DataView(buffer)});
   }).catch(()=>{if(!controller.signal.aborted)setProblem(true)});
   return()=>controller.abort();
 },[network,retry]);
 const series=useMemo(()=>pack?.file===network.file?windowOf(network,pack.view,day,hours):null,[network,pack,day,hours]);
 const [inspect,setInspect]=useState(false);
 const hints=useMemo(()=>series?screenStations(series.temperatures,network.stations).flatMap(({spikes,drift},i)=>
  [...spikes,...drift].map(t=>({t,i,kind:spikes.includes(t)?"孤立突刺":"偏移后回落"}))).sort((a,b)=>a.t-b.t):[],[series,network]);
 const start=isoDay(Date.parse(day)-(hours-24)*hour);
 const moment=Math.min(hours-1,hover??hours-1);
 const stamp=new Date(Date.parse(start)+moment*hour).toISOString().slice(0,16).replace("T"," ");
 const curves=useMemo(()=>series?.temperatures.map(temps=>{
  const v=temps.filter((t):t is number=>t!==null);
  return {path:trace(temps,96,40),min:Math.min(...v),span:Math.max(1,Math.max(...v)-Math.min(...v))};
 }),[series]);
 const station=data?.start.slice(0,10)===start&&data.end.slice(0,10)===day?data.stations.find(s=>s.id===current.id):undefined;
 const events=station?data?.events.filter(e=>e.station_id===station.id)??[]:[];
 const change=(i:number)=>{setIndex((i+networks.length)%networks.length);select(0)};
 const download=()=>{
   if(!series)return;
   const file=series.file(),a=document.createElement('a');a.href=URL.createObjectURL(file);a.download=file.name;
   a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500);
 };
 return <div>
  <div ref={hero} className="restored-hero"><div className="intro-wrap"><div className="home-dateline"><i/>历史站网 · {network.name}　{stamp} UTC</div>{children}</div><div className="atlas-viewport"><Atlas network={network} site={site} change={change} onSelect={select} stamp={stamp} values={series?.temperatures[site]??[]} moment={moment}/></div></div>
  <section className="replay network-card" aria-label="区域历史观测">
   <div className="replay-heading">
    <div className="network-picker">
     <button aria-label="上一区域" onClick={()=>change(index-1)}><ChevronLeft size={16}/></button>
     <Globe2 size={18}/><select aria-label="切换站网" value={index} onChange={e=>change(+e.target.value)}>
      {networks.map((r,i)=><option key={r.name} value={i}>{r.name}</option>)}
     </select>
     <button aria-label="下一区域" onClick={()=>change(index+1)}><ChevronRight size={16}/></button>
    </div>
    <span className="network-total">{networks.length} 个区域 · 国内 {stationCount} 站 · {total.toLocaleString()} 条观测</span>
    <input aria-label="观测截止日期 UTC" title="截至当天 23 时 UTC" type="date" min={earliest} max={finalDay} value={day} onChange={e=>{if(e.target.validity.valid&&e.target.value)setDate(e.target.value)}}/>
    <div className="period">
     {periods.map(n=><button key={n} aria-pressed={hours===n} onClick={()=>setHours(n)}>{n===24?"24 小时":n/24+" 天"}</button>)}
    </div>
    <button className="analyze-region" disabled={locked||!series?.count} title="按当前时段建立新的区域质检批次，打开统计分析" onClick={()=>series&&analyze(series.file(),{region:network,start,end:day,temperatures:series.temperatures,count:series.count,since:Date.now()})}>分析本区 <ArrowUpRight size={16}/></button>
   </div>
   <div className="site-readings" data-size={network.stations.length} onPointerLeave={()=>setHover(null)} onBlur={()=>setHover(null)}>
    {network.stations.map((s,i)=>{
     const temps=series?.temperatures[i]??[];
     const curve=curves?.[i],x=96*moment/(hours-1),v=temps[moment];
     return <button key={s.id} onKeyDown={e=>{
       if(e.key==="Escape")setHover(null);
       if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();setHover(Math.min(hours-1,Math.max(0,moment+(e.key==="ArrowLeft"?-1:1))))}
     }} aria-pressed={site===i} onClick={()=>select(i)} aria-label={s.name+" "+(series?degrees(v??null):"")}>
      <span><i className="site-color" style={{background:"var(--series-"+("abcd"[i])+")"}}/>{s.name}<strong key={network.file+day+hours+String(!!series)}>{series?degrees(v??null):'—'}</strong></span>
      <svg viewBox="0 0 96 40" aria-hidden="true" onPointerMove={e=>{
       const b=e.currentTarget.getBoundingClientRect();
       const w=Math.min(b.width,2.4*b.height);
       const t=(e.clientX-b.left-(b.width-w)/2)/w;
       setHover(Math.round(Math.min(1,Math.max(0,t))*(hours-1)));
      }}><path d={curve?.path} fill="none" stroke={"var(--series-"+("abcd"[i])+")"} strokeWidth={hours>168?1.1:1.6}/>
       {hover!=null&&curve&&<g pointerEvents="none">
        <path d={"M"+x+" 0v40"} stroke="var(--dim)" strokeDasharray="2 2"/>
        {v!=null&&<circle cx={x} cy={36-(v-curve.min)*32/curve.span} r="3.8" fill="var(--ink)" stroke="var(--surface)" strokeWidth="1.5"/>}
       </g>}
      </svg>
     </button>
    })}
   </div>
  <div className="site-shortcuts network-context">
   {problem?<button onClick={()=>reload(retry+1)}>观测读取失败，重试</button>:<>
    <StationPhoto preview id={current.id}/><strong>{current.name}</strong>{hover!=null&&<time className="snapshot-marker">{stamp.slice(5)} UTC</time>}
    <span title="按 UTC 小时保留首条有效气温，缺测不插值。新增站点使用 IEM 归档的国内机场例行气象报告。">{index===0?"京津冀历史归档":"机场例行观测"}　{start} 至 {day} · {series?series.count.toLocaleString()+" 条":"读取中"}</span>
    <button aria-expanded={inspect} disabled={!series?.count} onClick={()=>setInspect(!inspect)}>{inspect?"收起线索":"回看线索"} · {hints.length}</button>
    <button disabled={!series?.count} onClick={download}><Download size={15}/> 本区 CSV</button>
    {station&&<button onClick={()=>compare(station.id)}>本批站点对比 ↗</button>}
    {events.length>0&&<button onClick={()=>open((events.find(e=>!e.review)??events[0]).id)}>本批事件 · {events.length} ↗</button>}
   </>}
  </div>
  </section>
  {inspect&&series&&<section className="panel regional-hints"><button className="close-hints" onClick={()=>setInspect(false)}>收起线索 ×</button>
   <strong>{hints.length?"点击记录定位测站":"当前时段未发现突刺或偏移回落线索"}</strong>
   <p>按前后小时的读数回看，邻站同步变化时不提醒。偏移回落至少需要 56 小时历史，缺测跳过。线索供复核，不改写原始数据。</p>
   {hints.map(({t,i,kind})=><button key={i+"-"+t} onClick={()=>select(i)} aria-pressed={i===site}>
      {network.stations[i].name} · {new Date(Date.parse(start)+t*hour).toISOString().slice(5,16).replace("T"," ")} UTC · {kind}　{series.temperatures[i].slice(t-1,t+2).map(degrees).join(" → ")}
   </button>)}
   <a href="/?section=regions#methods" target="_blank" rel="noreferrer">查看分区检出结果 ↗</a>
  </section>}
 </div>
}
