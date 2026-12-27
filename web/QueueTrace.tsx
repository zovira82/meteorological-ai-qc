import {useEffect,useState} from "react";
import type {Dataset,Event} from "./types";
import type {VisualData} from "./Analytics";
import {api} from "./api";

type Series=VisualData["series"];
export function useQueueSeries(data:Dataset|null){
 const [series,setSeries]=useState<Series>([]);
 const key=data&&data.rows<=5000?data.digest:null;
 useEffect(()=>{
   setSeries([]);
   if(!key)return;
   const controller=new AbortController();
   api<VisualData>("analytics",undefined,controller.signal).then(v=>{
     if(!controller.signal.aborted&&v.bucket_hours===1)setSeries(v.series);
   }).catch(()=>{/* The queue uses text when the optional hourly overview is unavailable. */});
   return ()=>controller.abort();
 },[key]);
 return series;
}
export function QueueTrace({event,series}:{event:Event;series:Series}){
 const end=Date.parse(event.end);
 const points=series.filter(p=>p.station===event.station_id&&p.time<=end&&p.time>end-18*3600000&&p.value!=null).sort((a,b)=>a.time-b.time);
 const hint=event.review?"已复核":event.ai?"已研判":"待调查";
 if(points.length<2||event.review)return <small>{hint}</small>;
 const values=points.map(p=>p.value!),lo=Math.min(...values),span=Math.max(...values)-lo;
 const path=points.map((p,i)=>(i&&p.time-points[i-1].time<=3600000?"L":"M")+(1+(p.time-points[0].time)*68/(points[points.length-1].time-points[0].time))+" "+(span?16-(p.value!-lo)*13/span:9)).join(" ");
 return <svg width="70" height="19" viewBox="0 0 70 19" role="img" aria-label={hint+"，事件结束前气温走势"}><title>{hint} · 事件结束前 18 小时</title><path d={path} stroke="currentColor" fill="none" strokeWidth="1.6" strokeLinejoin="round"/></svg>
}