import {useRef,useState} from 'react';
import {FileDown,History,X,ArrowRight} from "lucide-react";
import {time,toolNames} from './api';
import type {Detail,Job} from './types';

export function ReportFile({id,digest}:{id:string;digest:string}){
 const [busy,lock]=useState(false),[error,fail]=useState('');
 async function download(){
  fail('');lock(true);
  try{
   const r=await fetch("/api/event-pdf?"+new URLSearchParams({id,digest}));
   if(!r.ok||!r.headers.get("content-type")?.includes("application/pdf"))throw Error("报告生成失败，请刷新事件后重试");
   const a=document.createElement("a");a.download="气象智核-复核报告-"+id+".pdf";
   a.href=URL.createObjectURL(await r.blob());a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
  }catch(e){fail((e as Error).message)}finally{lock(false)}
 }
 return <><button type="button" className="case-pdf" disabled={busy} onClick={download} title="导出已保存的复核内容，未保存的输入不包含在报告中"><FileDown size={16}/>{busy?"生成中…":"导出 PDF"}</button>{error&&<span role="alert">{error}</span>}</>
}

export function CaseLog({detail,go,digest}:{detail:Detail;go:(v:string)=>void;digest:string}){
 const dialog=useRef<HTMLDialogElement>(null);
 const e=detail.event;
 const steps=[
  {at:e.start,label:e.title,text:e.station+" · "+e.count+" 条观测，持续 "+e.duration_hours+" 小时",page:"evidence"},
  ...(detail.decisions??[]).map(r=>({at:r.time,label:"AI 研判 · "+r.conclusion,text:r.priority+"优先级 · 使用 "+r.documents+" 份图片资料",page:"ai"})),
  ...detail.reviews.map(r=>({at:r.created_at_utc,label:"复核第 "+r.revision+" 版 · "+r.decision,text:r.reviewer+"　"+r.note,page:"review"}))
 ].sort((a,b)=>Date.parse(a.at)-Date.parse(b.at));
 return <><button className="case-log-open" onClick={()=>dialog.current?.showModal()}><History size={16}/>事件时间线</button>
 <dialog className="case-log" ref={dialog} onClick={ev=>{if(ev.target===dialog.current)dialog.current?.close()}}>
 <div><header><h2>{e.station} · 事件时间线</h2><button aria-label="关闭事件时间线" onClick={()=>dialog.current?.close()}><X size={17}/></button></header>
 <ol>{steps.map((s,i)=><li key={i}><button onClick={()=>{dialog.current?.close();go(s.page)}}><small>{time(s.at)} UTC</small><b>{s.label} ↗</b><span>{s.text}</span></button></li>)}</ol>
 <footer><button onClick={()=>{dialog.current?.close();go("documents")}}>图片资料 · 已确认 {detail.confirmed_documents||0} 份</button><ReportFile digest={digest} id={e.id}/></footer></div>
 </dialog></>
}

export function Investigation({detail,job,open}:{detail:Detail;job?:Job;open:(id:string)=>void}){
 const running=job&&["running","queued"].includes(job.state);
 const trace=running?job.trace.map(t=>t.tool):Object.values(detail.report?.evidence??{}).map(t=>t.tool);
 const history=detail.decisions??[],last=history.at(-1),prev=history.at(-2);
 if(!trace.length&&!running)return null;
 return <div className="trace-flow">
  {prev&&last&&!running&&<p>上次使用 {prev.documents} 份图片，研判为「{prev.conclusion}」。本次使用 {last.documents} 份，{prev.conclusion===last.conclusion?"结论不变":"调整为「"+last.conclusion+"」"}{prev.priority===last.priority?"。":"，优先级从"+prev.priority+"变为"+last.priority+"。"}</p>}
  <strong>{running?"正在取证":"调查过程"} · {trace.length} 次调用</strong>
  <div>{[...new Set(trace)].map((name,i)=>{
   const ids=Object.keys(detail.report?.evidence??{}).filter(k=>detail.report?.evidence[k].tool===name);
   return <details key={name}><summary>{i+1}　{toolNames[name]||name}　×{trace.filter(t=>t===name).length}</summary>
   {running?"已取得资料，报告完成后可查看。":ids.map(k=><button key={k} onClick={()=>open(k)}>查看依据 {k}<ArrowRight size={14}/></button>)}</details>
  })}</div>
 </div>
}
