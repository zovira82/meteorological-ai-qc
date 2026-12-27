import {useEffect,useState} from 'react';
import {LoaderCircle} from 'lucide-react';
import {degrees,trace,type Region} from './regionData';
export type Preview={region:Region;start:string;end:string;temperatures:(number|null)[][];count:number;since:number};

export default function RegionalPreview({preview}:{preview:Preview}){
 const [elapsed,setElapsed]=useState(0);
 useEffect(()=>{
   const timer=window.setInterval(()=>setElapsed(Math.floor((Date.now()-preview.since)/1000)),1000);
   return ()=>clearInterval(timer);
 },[preview]);
 return <section className="regional-preview glass-sheet">
  <div className="sync-title">
    <h2>{preview.region.name} · 原始气温</h2>
    <span>{preview.start} 至 {preview.end} UTC　{preview.count.toLocaleString()} 条</span>
  </div>
  <div className="preview-stations">
   {preview.temperatures.map((readings,i)=>{
    const valid=readings.filter((v):v is number=>v!==null);
    const min=Math.min(...valid),max=Math.max(...valid);
    const site=preview.region.stations[i];
    return <article key={site.id}>
     <div><strong>{site.name}</strong><small>{valid.length} / {readings.length} 小时</small></div>
     <svg viewBox="0 0 400 70" role="img" aria-label={site.name+"气温走势"} preserveAspectRatio="none">
      <path d={trace(readings,400,70)} fill="none" stroke="currentColor" vectorEffect="non-scaling-stroke" strokeWidth="1.7"/>
     </svg>
     <div>{valid.length?degrees(min)+" 至 "+degrees(max):"这段时间没有气温记录"}</div>
    </article>
   })}
  </div>
  <div className="progress-note"><LoaderCircle size={18}/><span role="status">正在核对各站读数，完成后自动显示统计结果</span><time>{elapsed} 秒</time></div>
 </section>
}
