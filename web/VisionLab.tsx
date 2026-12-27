import { useEffect, useRef, useState } from "react";
import { ScanSearch, X } from "lucide-react";
import { api, time } from "./api";
import type { Event as CaseEvent } from "./types";
import type { Anchor } from "./ImageCrosscheck";

type Word = {text:string; score:number; box:Anchor["box"]};
type Playback = {sha256:string; engine:string; words:Word[]};
type Answer = {
  model:string; usage_tokens:number; live_model:boolean;
  extraction:Record<string,string>; anchors:Anchor[];
  alignment:{station:"same"|"check"|"unknown"; time:"inside"|"outside"|"unknown"|"date"};
};
export type LabContext = {event:CaseEvent; digest:string; model:string; available:boolean; configured:boolean};
const labels = {
  image_kind:"图片类别", document_type:"资料类型", station:"站名", record_time:"记录时间",
  equipment:"设备", visible_findings:"可见事实", observed_text:"可核对原文",
  maintenance:"已记载的操作", possible_impacts:"可能影响（待验证）", uncertainty:"无法确认",
  recommended_checks:"核查建议"
};
function boxStyle([x,y,right,bottom]:Anchor["box"]) {
  return {left:x/10+"%",top:y/10+"%",width:(right-x)/10+"%",height:(bottom-y)/10+"%"};
}
async function playback(url:string):Promise<Playback> {
  const [data,image]=await Promise.all([fetch(url.replace(/\.webp$/, ".json")),fetch(url)]);
  if(!image.ok || !data.ok) throw Error("未找到识别记录");
  const record:Playback=await data.json();
  const digest=await crypto.subtle.digest("SHA-256",await image.arrayBuffer());
  const hex=Array.from(new Uint8Array(digest), b=>b.toString(16).padStart(2,"0")).join("");
  if(hex!==record.sha256) throw Error("原图已变动，请重新生成识别记录");
  return record;
}

export function VisionLab({context, id, name, src, sheet}:{
  context:LabContext; id:string; name:string; src:string; sheet:boolean
}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [opened,setOpened]=useState(false);
  const [mode,setMode]=useState<"ocr"|"vision">(sheet?"ocr":"vision");
  const [ocr, setOCR]=useState<Playback>();
  const [answer,setAnswer]=useState<Answer>();
  const [reading,setReading]=useState(false);
  const [error,setError]=useState("");
  const [localError,setLocalError]=useState("");
  const [active,highlight]=useState<number>(0);
  const {event,digest,model,configured,available}=context;
  useEffect(()=>{
    if(!sheet||!opened) return;
    let live=true;
    playback(src).then(data=>{
      if(!live) return;
      setOCR(data);
      const station=data.words.findIndex(w=>w.text.includes("演示站"));
      highlight(station<0?0:station);
    }).catch(e=>{if(live)setLocalError(e.message)});
    return ()=>{live=false};
  },[src,sheet,opened]);
  async function readImage(){
    setReading(true);setError("");setAnswer(undefined);
    try{
      const data=await api<Answer>("example-vision",{digest,event_id:event.id,example:id});
      if(!data.live_model) throw Error("未获得在线模型返回，未生成识别结果");
      setAnswer(data);highlight(0);
    }catch(e){setError((e as Error).message)}
    finally{setReading(false)}
  }
  const words=ocr?.words??[];
  const focus:[string,RegExp][]=[
    ["单据编号", /^(XJ|WX|JZ)-/], ["站点",/演示站/], ["设备编号",/DEMO-/i],
    ["记录日期",/\d{4}年/],["供电读数",/\d\s*V$/], ["参考仪器",/REF-/],
    ["记录意见",/建议|安排当日|同条件/]
  ];
  const marks=mode==="ocr"?words:answer?.anchors??[];
  const selected=marks[active];
  const date=words.map(w=>w.text.match(/(\d{4})年(\d{1,2})月(\d{1,2})日/)).find(Boolean);
  const day=date && [date[1],date[2].padStart(2,"0"),date[3].padStart(2,"0")].join("-");
  const outOfRange=day && (day<event.start.slice(0,10)||day>event.end.slice(0,10));
  return <>
   <button className="lab-open" type="button" onClick={()=>{setOpened(true);dialog.current?.showModal()}}><ScanSearch size={16}/>{sheet?"核对识别结果":"AI 读图"}</button>
   <dialog className="vision-lab" ref={dialog} aria-label="多模态核对" onClick={e=>{if(e.target===dialog.current)dialog.current.close()}}>
     <header><b>{name} · 多模态核对</b><button type="button" aria-label="关闭识别" onClick={()=>dialog.current?.close()}><X size={18}/></button></header>
     <div className="lab-layout">
      <section>
        <div className="lab-image">
          <img src={src} alt={name}/>
          {selected&&<span style={boxStyle(selected.box)}/>}
        </div>
        <p aria-live="polite">{selected?<><b>{"text" in selected?selected.text:selected.quote}</b>　{"score" in selected?"文字识别置信度 "+(selected.score*100).toFixed(1)+"%":"模型标注位置，需人工核实"}</>:"示例图片不会写入当前事件"}</p>
      </section>
      <aside>
       {sheet&&<div className="lab-tabs">
        <button type="button" aria-pressed={mode==="ocr"} onClick={()=>{setMode("ocr");highlight(0)}}>本地文字识别</button>
        <button type="button" aria-pressed={mode==="vision"} onClick={()=>{setMode("vision");highlight(0)}}>在线 AI 读图</button>
       </div>}
       <div className="lab-event"><b>当前事件 · {event.station}</b>
       <small>{time(event.start)} — {time(event.end)} UTC</small>
       {mode==="ocr"&&outOfRange&&<p>单据日期 {day} 与事件 UTC 日期不一致，请核对时区。</p>}
       {mode==="vision"&&answer&&<p>{{same:"站名一致",check:"站名不匹配",unknown:"站名无法确认"}[answer.alignment.station]} · {{inside:"时间相符",outside:"时间不符",date:"日期重合",unknown:"时间或时区不明"}[answer.alignment.time]}</p>}
       <small>仅作演示，排除在事件证据之外。</small></div>
       {mode==="ocr"?<>
         <b>{ocr?ocr.engine+" · "+words.length+" 个文字区域":"本地文字识别"}</b>
         <p>{localError||(ocr?"本地识别回放，原图已校验。点选字段核对手写内容，勾选状态需人工确认。":"正在核对原图与识别记录…")}</p>
         <div className="lab-fields">
           {focus.map(([label,pattern])=>{
             const i=words.findIndex(w=>pattern.test(w.text));
             return i<0?null:<button type="button" key={label} onClick={()=>highlight(i)} aria-pressed={active===i}><span>{label}</span>{words[i].text}</button>;
           })}
         </div>
         <details><summary>查看全部识别文字 · {words.length}</summary>
         <div className="lab-words">{words.map((w,i)=><button type="button" key={i} onClick={()=>highlight(i)} aria-pressed={i===active}>{w.text}</button>)}</div></details>
       </>:<>
         <b>{answer?"模型返回 · "+answer.model:"识别这张"+(sheet?"模拟单据":"实景照片")}</b>
         <p>只向 {model} 发送当前示例图片，可能产生费用。站点与事件时间在本机比对。</p>
         {available?<button type="button" className="primary" disabled={reading||!configured} onClick={readImage}>{reading?"模型识别中…":!configured?"请先配置支持图片的模型":answer?"重新识别":"发送示例并识别"}</button>
           :<p>当前服务尚未加载读图接口，请在新版服务中体验。</p>}
         {error&&<p role="alert">{error}</p>}
         {answer&&<>
           <small>本次在线识别 · {answer.usage_tokens} tokens</small>
           <div className="lab-words">{answer.anchors.map((a,i)=><button key={i} type="button" onClick={()=>highlight(i)} aria-pressed={i===active}>{a.quote}</button>)}</div>
           {Object.entries(labels).map(([key,title])=>answer.extraction[key]&&<div key={key}><b>{title}</b><p>{answer.extraction[key]}</p></div>)}
         </>}
       </>}
      </aside>
     </div>
   </dialog>
  </>;
}
