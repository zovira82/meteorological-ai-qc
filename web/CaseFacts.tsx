import {memo,createContext,useContext,useEffect,useMemo,useState,type ReactNode} from "react";
import {Crosshair} from "lucide-react";
import ObservationPlot from "./ObservationPlot";
import type {Observation,Detail} from "./types";
import {time,toolNames,number} from "./api";
export const deg=(v?:number|null)=>v==null?"缺测":v.toFixed(1).replace("-","−")+"°C";
// Keep deliberate pins across tabs. Hover stays local, and another event cannot inherit a pin.
const CursorContext=createContext<{lockedTime?:string;lock:(time?:string)=>void}>({lock:()=>{}});
export const useEventCursor=()=>useContext(CursorContext);
export function EventCursor({eventId,digest,children}:{eventId?:string;digest:string;children:ReactNode}){
 const [pin,setPin]=useState<{eventId?:string;digest:string;time:string}>();
 const value=useMemo(()=>({
   lockedTime:pin && pin.eventId===eventId && pin.digest===digest ? pin.time : undefined,
   lock:(time?:string)=>setPin(time?{eventId,digest,time}:undefined)
 }),[pin,eventId,digest]);
 useEffect(()=>setPin(current=>current?.eventId===eventId && current?.digest===digest?current:undefined),[eventId,digest]);
 return <CursorContext.Provider value={value}>{children}</CursorContext.Provider>
}
export function facts(d:Detail){
 const rows=d.observations, pairs=rows.filter(r=>r.neighbor_residual!=null);
 const negative=pairs.filter(r=>r.neighbor_residual!<0).length;
 const peak=pairs.reduce<Observation|undefined>((best,row)=>
   !best || Math.abs(row.neighbor_residual!)>Math.abs(best.neighbor_residual!)?row:best,undefined);
 const target=rows.find(r=>r.row_id && r.row_id===d.event.representative)??rows.at(-1);
 const obs="事件含 "+d.event.count+" 条观测"+(d.metrics.temp_min_c!=null?"，气温 "+number(d.metrics.temp_min_c)+" 至 "+number(d.metrics.temp_max_c)+"°C":"");
 const trend=peak?pairs.length+" 条配对中 "+negative+" 条低于邻站，最大绝对温差 "+Math.abs(peak.neighbor_residual!).toFixed(1)+"°C":"事件内无有效邻站配对";
 return {target,peak,negative,pairs,obs,trend};
}
export function sourceLabel(d:Detail,id:string){
 const item=d.report?.evidence[id];
 if(!item)return id;
 const arg=item.arguments?.query??(item.arguments?.hours?item.arguments.hours+" 小时":"");
 return (toolNames[item.tool]||item.tool)+(arg?" · "+String(arg):"");
}
export const CaseCurve=memo(function CaseCurve({detail:d,onRead}:{detail:Detail;onRead?:(row:Observation|undefined)=>void}){
 const {peak,target}=useMemo(()=>facts(d),[d]);
 const rows=useMemo(()=>{const start=Date.parse(d.event.start),end=Date.parse(d.event.end);
 const event=d.history.filter(r=>Date.parse(r.time)>=start&&Date.parse(r.time)<=end);
 const history=event.length>=3?event:d.history;
 const timeline=new Map(history.map(r=>[Date.parse(r.time),r]));
 for(const row of d.observations)timeline.set(Date.parse(row.time),row);
 return Array.from(timeline.values()).sort((a,b)=>Date.parse(a.time)-Date.parse(b.time))},[d]);
 const [mode,setMode]=useState(0);
 const {lockedTime,lock}=useEventCursor();
 const [stamp,setStamp]=useState(target?.time);
 const fixed=lockedTime ? rows.findIndex(r=>r.time===lockedTime) : -1;
 const pinned=fixed>=0;
 const idx=pinned?fixed:Math.max(0,rows.findIndex(r=>r.time===stamp));
 const r=rows[idx];
 useEffect(()=>{onRead?.(r)},[r,onRead]);
 const values=useMemo(()=>mode!==2?rows:rows.map((row,i)=>{
 const prev=rows[i-1];
 const step=(k:"temp_c"|"neighbor_temp_v2")=>prev&&Date.parse(row.time)-Date.parse(prev.time)===3600000&&row[k]!=null&&prev[k]!=null?row[k]!-prev[k]!:null;
 return {...row,temp_c:step("temp_c"),neighbor_temp_v2:step("neighbor_temp_v2")}}),[mode,rows]);
 if(!r)return <p>当前无可用观测</p>;
 function locate(t:string){lock(t);setStamp(t)}
 return <div className="case-curve">
 <div className="curve-tools"><b>{mode===1?"本站减邻站":mode===2?"逐小时变化":"气温对照"}</b>
 <div>{["气温","温差","变化"].map((x,i)=><button type="button" key={x} aria-pressed={mode===i} onClick={()=>setMode(i)}>{x}</button>)}</div></div>
 <div className="curve-key"><time>{time(r.time).slice(5)} UTC</time>{mode!==1?<><span>本站 {deg(values[idx].temp_c)}</span><span>邻站 {deg(values[idx].neighbor_temp_v2)}</span></>:<span>温差 {deg(r.neighbor_residual)}</span>}</div>
 <div className="curve-area" onPointerLeave={()=>{if(!pinned) setStamp(target?.time)}}>
 <ObservationPlot rows={values} index={idx} difference={mode===1} band={mode===0} locked={pinned} select={(i,l)=>{if(l||!pinned){const t=rows[Math.max(0,Math.min(rows.length-1,i))].time;setStamp(t);if(l)lock(t)}}}/>
 </div>
 <div className="curve-jumps">{target&&<button type="button" onClick={()=>{setMode(0);locate(target.time)}} aria-pressed={r.time===target.time}><Crosshair size={14}/>代表时刻 {time(target.time).slice(11)}</button>}
 {peak&&<button type="button" onClick={()=>{setMode(1);locate(peak.time)}} aria-pressed={r.time===peak.time}>最大偏差 {time(peak.time).slice(11)} · {deg(peak.neighbor_residual)}</button>}
 <button type="button" onClick={()=>{setStamp(r.time);lock(pinned?undefined:r.time)}}>{pinned?"跟随鼠标":"锁定时刻"}</button></div></div>
});
