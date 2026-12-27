import {useEffect,useMemo,useRef,useState} from "react";
import {RotateCcw,FlaskConical} from "lucide-react";
import {api,time} from "./api";
import {networks} from "./networks";
import {windowOf,hour} from "./regionData";
import {screenStations} from "./spikeCheck";
const modes=["突刺","漂移","卡死","同步降温"];
const stamp=(h:number)=>time(new Date(Date.parse("2026-05-07")+h*hour).toISOString()).slice(5);
type Result={total:number;original:number;hours:number[]};
const bound=(n:number,a:number,b:number)=>Math.max(a,Math.min(b,n));
export default function SignalLab(){
 const [region,change]=useState(0),[station,choose]=useState(0),[type,set]=useState(0);
 const [start,move]=useState(202),[duration,stretch]=useState(12),[amount,shift]=useState(8);
 const [pack,store]=useState<{file:string;data:(number|null)[][]}>(),[error,fail]=useState("");
 const cache=useRef(new Map<string,Result>());
 const [answer,respond]=useState<{key:string;data:Result}>(),[busy,run]=useState(false);
 const area=networks[region],mode=modes[type],site=area.stations[station],span=type===0?1:duration;
 const data=pack?.file===area.file?pack.data:null;
 useEffect(()=>{
  const c=new AbortController();fail("");
  fetch("/assets/domestic/"+area.file,{signal:c.signal}).then(r=>r.arrayBuffer()).then(b=>{
   if(!c.signal.aborted)store({file:area.file,data:windowOf(area,new DataView(b),"2026-05-16",240).temperatures});
  }).catch(()=>{if(!c.signal.aborted)fail("未能读取站点归档，请重新选择区域。")});
  return ()=>c.abort();
 },[area]);
 const current=data?.[station]??[];
 const visible=useMemo(()=>data?.map((s,k)=>s.map((v,j)=>{
  if(v===null||j<start||j>=start+span||(k!==station&&type!==3))return v;
  return type===2?s[start]:v+amount*(j-start+1)/span;
 }))??[],[data,start,span,amount,type,station]);
 const original=useMemo(()=>data?screenStations(data,area.stations):[],[data,area]);
 const flagged=useMemo(()=>data?screenStations(visible,area.stations):[],[data,visible,area]);
 const altered=visible[station]??[],valid=!!data&&current.slice(start,start+span).every(v=>v!=null);
 const spec={area:area.name,station:site.id,start,duration:span,mode,amount},key=JSON.stringify(spec);
 const res=answer?.key===key?answer.data:cache.current.get(key);
 const check=async()=>{
  run(true);fail("");
  try{const result=cache.current.get(key)??await api<Result>("experiment",spec);cache.current.set(key,result);respond({key,data:result})}
  catch(e){fail((e as Error).message)}finally{run(false)}
 };
 const isNew=(h:number)=>h>=start&&h<start+span&&current[h]!==altered[h];
 const finds=(kind:"spikes"|"drift")=>flagged[station]?.[kind].filter(t=>isNew(t)&&!original[station][kind].includes(t))??[];
 const flat=(s:(number|null)[],j:number)=>j>=5&&s[j]!=null&&s.slice(j-5,j).every(v=>v===s[j]);
 const checks=[finds("spikes"),finds("drift"),altered.flatMap((_,j)=>isNew(j)&&flat(altered,j)&&!flat(current,j)?[j]:[])];
 const first=168,end=239,steps=Array.from({length:72},(_,i)=>i+first);
 const range=current.slice(first).filter((v):v is number=>v!=null);
 const lo=range.length?Math.floor(Math.min(...range))-13:0,hi=range.length?Math.ceil(Math.max(...range))+13:40;
 const x=(i:number)=>46+(i-first)*690/71,y=(v:number)=>258-230*(v-lo)/(hi-lo);
 const line=(s:(number|null)[])=>steps.map(i=>s[i]==null?"":(i===first||s[i-1]==null?"M":"L")+x(i)+" "+y(s[i]!)).join(" ");
 const cut=start+span-1;
 const startAt=(h:number)=>move(bound(h,first,238-span+1));
 const drag=useRef({i:0,value:0,y:0});
 function reset(n:number){set(n);move(202);stretch(12);shift([8,6,0,-6][n]);fail("");respond(undefined)}
 function coords(e:React.PointerEvent<SVGSVGElement>){
   const pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(e.currentTarget.getScreenCTM()!.inverse());
   return {i:Math.round((pt.x-46)/690*71)+first,y:pt.y};
 }
 return <section className="panel signal-lab">
  <div className="signal-title"><h2><FlaskConical size={21}/> 异常实验室</h2>
   <select aria-label="试验区域" value={region} onChange={e=>{change(+e.target.value);choose(0);reset(type)}}>{networks.map((n,i)=><option value={i} key={i}>{n.name}</option>)}</select>
   <select aria-label="试验站点" value={station} onChange={e=>choose(+e.target.value)}>{area.stations.map((s,i)=><option value={i} key={s.id}>{s.name}</option>)}</select>
   <button onClick={()=>reset(type)}><RotateCcw size={15}/> 还原</button>
  </div>
  <div className="signal-grid"><div>
   <div className="signal-modes">{modes.map((m,n)=><button key={m} aria-pressed={n===type} onClick={()=>reset(n)}>{m}</button>)}</div>
   <div className="signal-caption"><b>{stamp(start)} UTC</b><span>末值 {current[cut]??"—"}° → <b>{altered[cut]?.toFixed(1)??"—"}°C</b></span></div>
   <svg className="signal-plot" viewBox="0 0 756 299" aria-label="拖动曲线上的圆点调节发生时刻和幅度" onPointerDown={e=>{
    if(!e.isPrimary)return;
    e.preventDefault();const {i,y}=coords(e);e.currentTarget.setPointerCapture(e.pointerId);
    const anchor=Math.abs(i-cut)<3?start:bound(i,first,239-span);
    drag.current={i:i-anchor,y,value:amount};move(anchor)
   }} onPointerMove={e=>{
    if(!e.currentTarget.hasPointerCapture(e.pointerId))return;
    const {i,y}=coords(e);startAt(i-drag.current.i);
    if(type!==2)shift(bound(Math.round((drag.current.value+(drag.current.y-y)*(hi-lo)/230)*2)/2,-12,type===3?-1:12));
   }}>
    {[0,1,2,3,4].map(i=>{const v=lo+(hi-lo)*i/4;return <g key={i}><path d={"M46 "+y(v)+"H736"} stroke="var(--rule)"/><text x="0" y={y(v)+5}>{Math.round(v)}°</text></g>})}
    {[168,192,216,239].map((t,i)=><text key={i} x={x(t)} y="286" textAnchor={i===3?"end":i===0?"start":"middle"}>{stamp(t)}</text>)}
    <rect x={x(start)-5} width={x(cut)-x(start)+10} y="22" height="239" fill="#ed9630" opacity=".14"/>
    <path d={line(current)} stroke="var(--dim)" strokeWidth="2.5" strokeDasharray="5 5" fill="none"/>
    <path className="signal-data" d={line(altered)} fill="none" strokeWidth="3.4" stroke="var(--tone)" strokeLinejoin="round"/>
    {valid&&<g transform={"translate("+x(cut)+","+y(altered[cut]!)+")"}><circle r="17" fill="#fc952d" opacity=".24"/><circle r="8" stroke="#fff" strokeWidth="3" fill="#ef8920"/></g>}
   </svg>
   <p>虚线为原始气温。{type===2?"左右拖动橙点选择卡死起点。":"左右拖动橙点调整时刻，上下拖动调整幅度。"}只改实验副本。</p>
   <div className="signal-sliders">
    <label>起点 <input type="range" min={first} max={239-span} value={start} onChange={e=>startAt(+e.target.value)}/></label>
    {type!==2&&<label>偏移 {amount}°C<input type="range" min="-12" max={type===3?-1:12} step=".5" value={amount} onChange={e=>shift(+e.target.value)}/></label>}
    {type!==0&&<label>持续 {duration} 小时<input type="range" min="3" max="20" value={duration} onChange={e=>{stretch(+e.target.value);move(Math.min(start,239-Number(e.target.value)))}}/></label>}
   </div>
  </div>
  <aside><h3>哪些方法发现了变化？</h3>
   <p>{["单小时偏离，下一小时回到原曲线。","偏移逐小时累积，结束后恢复原值。","从起点开始重复同一读数。","各站同时降温再恢复，用来观察同步天气变化是否触发提示。"][type]}</p>
   {checks.map((list,k)=><div className="signal-read" key={k}><span>{["突刺回看","多尺度漂移","连续 6 小时同值"][k]}</span><b data-on={!!list.length}>{!valid?"—":list.length?stamp(list[0]):"无新增提示"}</b></div>)}
   <button className="primary" disabled={!valid||busy||!!res} onClick={check}>{busy?"正在对照原始与模拟读数…":res?"已完成模型对照":"用原模型对照"}</button>
   {busy&&<div className="scan-pulse" role="progressbar" aria-label="模型计算中"/>}
   <p role="status">{error||(!data?"正在读取归档…":!valid?"所选时段有缺测，请移动起点。":res?res.total?"改动 "+res.total+" 条，原模型新增标记 "+res.hours.length+" 条。"+(res.hours.length?"首条在 "+stamp(res.hours[0])+" UTC。":""):"这段读数没有变化。":"切换参数即时回看。点击上方按钮对照模型改动前后的标记。")}</p>
  </aside></div>
 </section>
}
