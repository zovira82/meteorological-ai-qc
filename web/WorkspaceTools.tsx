import {StationPhoto} from "./StationPhoto";
import {ReportFile} from "./CaseLog";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowUpRight, ChevronLeft, ChevronRight, Clock3, FileCheck2, ListChecks } from "lucide-react";
import type { Dataset, Receipt, Detail, Event } from "./types";
import { api,time } from "./api";

export const baseScope = {station:"", lane:"", start:"", end:"", tab:"overview",chart:0};
export type Scope = typeof baseScope;
export type ScopeProps = {scope: Scope; updateScope: (patch: Partial<Scope>) => void};

export function useNavMotion(route: string) {
  const ref = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    const bar = ref.current!;
    const active = bar.querySelector<HTMLElement>("[aria-current=page]")!;
    const measure = () => {
      bar.style.setProperty("--nav-x",active.offsetLeft+"px");
      bar.style.setProperty("--nav-y",active.offsetTop+"px");
      bar.style.setProperty("--nav-w",active.offsetWidth+"px");
      bar.style.setProperty("--nav-h",active.offsetHeight+"px");
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(bar);
    observer.observe(active);
    return () => observer.disconnect();
  },[route]);
  return ref;
}

export function ReviewInbox({data, receipts, open, children}: {
  data: Dataset | null; receipts: Receipt[]; open: (id:string)=>void; children: React.ReactNode
}) {
  const [preview,setPreview]=useState("");
  const [tab,setTab] = useState("pending");
  const [search,setSearch] = useState("");
  const [page,setPage] = useState(0);
  const [sort,order]=useState("report");
  const [site,choose]=useState("");
  const pending=(data?.events||[]).filter(e=>!e.review);
  const list=pending.filter(e=>!site||e.station_id===site).filter(e=>tab!=="ready"||e.ai).filter(e=>[e.station,e.title,e.start,e.ai?.conclusion].join(" ").includes(search.trim()))
    .sort((a,b)=>sort==="long"?b.duration_hours-a.duration_hours:sort==="new"?b.start.localeCompare(a.start):Number(!!b.ai)-Number(!!a.ai));
  const end=Math.max(0,Math.ceil(list.length/6)-1),index=Math.min(page,end);
  const visible=list.slice(index*6,index*6+6);
  const chosen=visible.find(e=>e.id===preview)??visible[0];
  const n=data?.events.length||0;
  return <>
    <div className="review-stat">
      <svg viewBox="0 0 68 68" width="68" height="68" aria-label="复核完成比例">
       <circle cx="34" cy="34" r="29" fill="none" stroke="#ffffff30" strokeWidth="5"/>
       <circle cx="34" cy="34" r="29" fill="none" stroke="white" strokeWidth="5" pathLength="100" strokeDasharray={100*(n-pending.length)/Math.max(1,n)+" 100"} transform="rotate(-90 34 34)"/>
       <text x="34" y="39" textAnchor="middle" fill="white" fontSize="15">{Math.round(100*(n-pending.length)/Math.max(1,n))}%</text>
      </svg>
      <div><strong>复核进度</strong><span>已完成 {n-pending.length} / {n} 件</span></div>
      <div className="review-picks">
       {([["pending","待核对",pending.length],["ready","已有研判待复核",pending.filter(e=>e.ai).length],["saved","已保存",receipts.length]] as const).map(([id,label,count])=><button key={id} aria-pressed={tab===id} onClick={()=>{setTab(id);choose("");setPage(0);setSearch("");setPreview("")}}><b>{count}</b>{label}</button>)}
      </div>
    </div>
    <div className="mail-tools">
     {tab!=="saved"&&<><h2>{tab==="pending"?"待核对事件":"已有研判待复核"} · {list.length}</h2><input type="search" value={search} aria-label="查找待核对事件" placeholder="站点、日期或结论" onChange={e=>{setPreview("");setSearch(e.target.value);setPage(0)}}/>
     <select aria-label="复核站点" value={site} onChange={e=>{choose(e.target.value);setPreview("");setPage(0)}}><option value="">全部站点</option>{data?.stations.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select>
     <select aria-label="复核排序" value={sort} onChange={e=>{order(e.target.value);setPage(0);setPreview("")}}>
       <option value="report">已有研判优先</option><option value="new">最新事件优先</option><option value="long">持续最久优先</option>
     </select></>}
    </div>
    {tab==="saved"?children:!list.length?<p className="empty">{search||site?"没有匹配的事件":tab==="ready"?"当前没有已研判的待复核事件":"本批没有待核对的事件"}</p>:
    <div className="mail">
      <div><div onKeyDown={e=>{
        if(!["ArrowDown","ArrowUp"].includes(e.key))return;
        e.preventDefault();const adjacent=visible.indexOf(chosen)+(e.key==="ArrowDown"?1:-1);
        if(visible[adjacent]){setPreview(visible[adjacent].id);e.currentTarget.querySelectorAll("button")[adjacent].focus()}
      }}>
      {visible.map(e=><button className="mail-row" key={e.id} aria-pressed={chosen.id===e.id} onClick={()=>{setPreview(e.id);if(innerWidth<=970)requestAnimationFrame(()=>document.querySelector(".peek")?.scrollIntoView({block:"start"}))}}>
       <span><strong>{e.station}</strong><small>{time(e.start).slice(5)}</small></span>
       <span>{e.title}<small>{e.count===1?"单次观测":e.count+" 条 · "+e.duration_hours+" 小时"}</small></span>
       {e.ai?<b>已研判</b>:<Clock3 size={17}/>}
      </button>)}</div>
      {end>0&&<div className="pagination"><button aria-label="上一页" disabled={!index} onClick={()=>setPage(index-1)}><ChevronLeft/></button>{index+1} / {end+1}<button aria-label="下一页" disabled={index===end} onClick={()=>setPage(index+1)}><ChevronRight/></button></div>}
      </div>
      <Peek key={chosen.id} event={chosen} open={open} digest={data?.digest??""}/>
    </div>}
  </>;
}

function Peek({event:e,open,digest}:{event:Event;digest:string;open:(id:string)=>void}){
 const [detail,setDetail]=useState<Detail|null>(null),[error,fail]=useState(false);
 useEffect(()=>{
   const c=new AbortController();
   api<Detail>("event?id="+encodeURIComponent(e.id),undefined,c.signal).then(setDetail).catch(()=>{if(!c.signal.aborted)fail(true)});
   return ()=>c.abort();
 },[e.id]);
 const rows=detail?.history??[], ts=rows.map(p=>Date.parse(p.time));
 const values=rows.flatMap(r=>[r.temp_c,r.neighbor_temp_v2]).filter((v):v is number=>v!=null);
 const lo=Math.min(...values),hi=Math.max(...values);
 const x=(t:number)=>Math.min(494,Math.max(40,40+(t-ts[0])/Math.max(1,ts[ts.length-1]-ts[0])*454));
 const y=(v:number)=>150-122*(v-lo)/Math.max(.1,hi-lo);
 const line=(key:"temp_c"|"neighbor_temp_v2")=>rows.map((r,i)=>r[key]==null?"":(i&&rows[i-1][key]!=null&&ts[i]-ts[i-1]<=5400000?"L":"M")+x(ts[i])+" "+y(r[key]!)).join(" ");
 const start=x(Date.parse(e.start)),end=x(Date.parse(e.end));
 return <article className="peek"><StationPhoto id={e.station_id}/>
   <small>{time(e.start)} UTC · {e.count} 条观测</small>
   <div className="peek-foot">
     <h2>{e.station} · {e.title}</h2>
     <div className="peek-actions">
       <button className="primary" onClick={()=>open(e.id)}>打开事件 <ArrowUpRight size={16}/></button>
       <ReportFile id={e.id} digest={digest}/>
     </div>
   </div>
   {values.length?<><svg viewBox="0 0 504 180" role="img" aria-label="本站与邻站近期气温，阴影为事件时段">
    {[...new Set([lo,(lo+hi)/2,hi])].map(n=><g key={n}><path d={"M40 "+y(n)+"H494"} stroke="var(--rule)"/><text x="0" y={y(n)+4}>{Number(n.toFixed(1))}°</text></g>)}
    <rect x={start} width={Math.max(3,end-start)} y="10" height="152" fill="var(--amber)" opacity=".12"/>
    <path d={line("neighbor_temp_v2")} stroke="var(--lilac)" strokeWidth="2.6" strokeDasharray="6 4" fill="none"/>
    <path d={line("temp_c")} stroke="var(--sky)" strokeWidth="3" fill="none"/>
   </svg><div className="chart-key"><span>本站气温</span><span>邻站参照</span><span>事件时段</span></div></>:<p>{error?"预览加载失败":detail?"暂无可用气温":"正在读取曲线…"}</p>}
   <div className="review-glance"><span>{e.count===1?"单次观测":<>事件跨度 <b>{e.duration_hours} h</b></>}</span><span>已核对图片 <b>{detail?detail.confirmed_documents??0:"—"}</b></span><span>待核对 <b>{detail?detail.pending_documents??0:"—"}</b></span></div>
   <h3>{e.ai?"AI 研判 · "+e.ai.conclusion:"尚未调查"}</h3>
   {e.ai&&<details className="peek-summary"><summary>展开研判摘要</summary><p>{e.ai.summary}</p></details>}

 </article>
}
