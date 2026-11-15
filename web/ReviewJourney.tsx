import { ListFilter, ChartNoAxesCombined, BrainCircuit, ClipboardCheck, Check } from "lucide-react";
import type { Detail } from "./types";

export default function ReviewJourney({detail, running, onRun}:{detail:Detail;running:boolean;onRun:()=>void}) {
  const move=(target:string)=>document.querySelector(target)?.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});
  const openDocuments=()=>{const button=document.querySelector<HTMLButtonElement>('.document-toggle');if(button?.getAttribute('aria-expanded')!=='true')button?.click();move('.document-panel');};
  const steps=[
    {label:"选事件",note:detail.event.station,icon:ListFilter,target:".queue",done:true},
    {label:"对照观测",note:`${detail.event.count} 条原始记录`,icon:ChartNoAxesCombined,target:".evidence-panel",done:false},
    {label:"AI 调查",note:running?"正在分析证据":detail.documents_changed?"资料已更新，需重查":detail.report?"报告已生成":"等待调查",icon:BrainCircuit,target:".ai-panel",done:!!detail.report&&!detail.documents_changed},
    {label:"保存复核",note:detail.reviews.length?"已保存，可继续修订":"人工确认并留痕",icon:ClipboardCheck,target:".review-panel",done:!!detail.reviews.length},
  ];
  return <div className="review-journey">
    <nav aria-label="事件处理步骤">{steps.map(({label,note,icon:Icon,target,done})=><button key={label} className={done?"complete":""} onClick={()=>move(target)}><span className="journey-icon">{done?<Check size={18}/>:<Icon size={18}/>}</span><span><b>{label}</b><small>{note}</small></span></button>)}</nav>
    <div className="journey-next"><span><b>当前任务</b>{detail.reviews.length?"已保存本事件结论，可从左侧选择下一件。":detail.pending_documents?`${detail.pending_documents} 份图片尚未核对；先确认资料，才能用于下一次调查。`:detail.report&&!detail.documents_changed?"对照 AI 依据，填写并保存你的复核结论。":"先看本站与邻站走势，再让 AI 结合证据调查。"}</span>
      {!detail.reviews.length && <button className="primary" disabled={running} onClick={detail.pending_documents?openDocuments:detail.report&&!detail.documents_changed?()=>move('.review-panel'):onRun}>{running?"调查进行中":detail.pending_documents?"核对图片资料":detail.report&&!detail.documents_changed?"填写复核结论":detail.documents_changed?"用新证据重新调查":"开始 AI 调查"}</button>}
    </div>
  </div>;
}
