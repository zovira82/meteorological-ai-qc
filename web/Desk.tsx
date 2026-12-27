import {useState,useRef,useEffect} from "react";
import {Search, ArrowUpRight, Layers3, FileUp, ArrowRight, CloudSun, X, ChartSpline,ClipboardCheck,ChartNoAxesCombined} from "lucide-react";
import type {Dataset} from "./types";
import {time} from "./api";

export function StartBatch({route,locked,demo,upload,importFile}:{route:string;locked:boolean;demo:()=>void;upload:()=>void;importFile:(f:File)=>void}){
 const [drag,setDrag]=useState(false);
 return <section className="batch-start">
  <div>
    <CloudSun size={34}/>
    <h2>{{work:"从一批气温读数开始",reviews:"哪些事件还要复核？",stations:"同一小时，四地相差几度？",stats:"哪一天的疑点最多？"}[route]}</h2>
    <p>京津冀四站 · 2023 年 12 月 18 日至 22 日<br/>用 471 条历史观测体验{({work:"异常筛查",reviews:"逐条复核",stations:"多站对照",stats:"按天分析"} as Record<string,string>)[route]}。</p>
    <button disabled={locked} className="primary" onClick={demo}><Layers3 size={18}/>打开四站示例 <ArrowRight size={17}/></button>
  </div>
  <div className={drag?"dropping":""} onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);const f=e.dataTransfer.files[0];if(f&&!locked)importFile(f)}}>
    <FileUp size={32}/><h3>导入自己的观测</h3><p>拖入 CSV 文件，最大 20 MB</p>
    <button disabled={locked} onClick={upload}>选择文件</button><a href="/api/template">下载 CSV 模板</a>
  </div>
 </section>
}

export function QuickFind({pages,data,close,navigate,open}:{pages:{id:string;title:string}[];data:Dataset|null;close:()=>void;navigate:(id:string)=>void;open:(id:string)=>void}){
 const dialog=useRef<HTMLDialogElement>(null);
 const [q,query]=useState(""), [idx,select]=useState(0);
 useEffect(()=>{const d=dialog.current!;d.showModal();return()=>d.close()},[]);
 const options=[...pages.map(p=>({label:p.title,hint:"页面",run:()=>navigate(p.id)})),...(data?.events??[]).map(e=>({label:e.station+" · "+e.title,hint:time(e.start)+" UTC",run:()=>open(e.id)}))].filter(o=>q.trim().split(/\s+/).every(w=>(o.label+o.hint).toLowerCase().includes(w.toLowerCase()))).slice(0,60);
 const choose=(i:number)=>{if(options[i]){close();options[i].run()}};
 return <dialog ref={dialog} className="quick-find" aria-label="快速查找" onCancel={close} onClick={e=>{if(e.target===dialog.current)close()}} onKeyDown={e=>{
   if(e.key==="Enter"&&e.target instanceof HTMLInputElement){e.preventDefault();choose(idx)}
   if(["ArrowDown","ArrowUp"].includes(e.key)&&options.length&&e.target instanceof HTMLInputElement){
     e.preventDefault();const next=(idx+(e.key==="ArrowDown"?1:-1)+options.length)%options.length;select(next);dialog.current?.querySelectorAll(".found button")[next]?.scrollIntoView({block:"nearest"});
   }
 }}>
 <div><div className="find-entry"><Search size={20}/><input autoFocus aria-label="搜索" placeholder="搜索页面、站点、日期或事件" value={q} onChange={e=>{query(e.target.value);select(0);dialog.current?.querySelector(".found")?.scrollTo(0,0)}}/><button aria-label="关闭搜索" onClick={close}><X size={18}/></button></div>
 <div className="found">{options.map((o,i)=><button key={i} data-active={i===idx} onClick={()=>choose(i)}><span>{o.label}</span><small>{o.hint}</small><ArrowUpRight size={16}/></button>)}{!options.length&&<p>没有找到匹配项</p>}</div>
 <small>↑ ↓ 选择　Enter 打开　Esc 退出</small></div>
 </dialog>
}
export function BatchShortcuts({data,navigate,open}:{data:Dataset;navigate:(id:string)=>void;open:(id:string)=>void}){
 const pending=data.events.filter(e=>!e.review),ready=pending.filter(e=>e.ai),first=ready[0]||pending[0];
 return <>
   <article className="panel batch-link"><ChartSpline size={26}/><h3>下一件待核对</h3><p>{first?first.station+" · "+first.title+" · "+time(first.start).slice(5):"当前批次已核对完毕"}</p>
   <button className="home-text-link" onClick={()=>first?open(first.id):navigate("reviews")}>{first?"查看观测":"查看记录"} →</button></article>
   <article className="panel batch-link"><ClipboardCheck size={26}/><h3>复核进度　{data.events.length-pending.length} / {data.events.length}</h3>
   <p>还有 {pending.length} 个事件，其中 {ready.length} 个已有研判。</p>
   <button className="home-text-link" onClick={()=>navigate("reviews")}>打开复核队列 →</button></article>
   <article className="panel batch-link"><ChartNoAxesCombined size={26}/><h3>当前质检批次　{data.rows.toLocaleString()} 条</h3><p>{data.stations.length} 站 · {data.start.slice(0,10)} 至 {data.end.slice(0,10)}</p>
   <button className="home-text-link" onClick={()=>navigate("stats")}>查看统计分布 →</button></article>
 </>
}
