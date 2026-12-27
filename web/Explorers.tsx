import {StationPhoto} from "./StationPhoto";
import type {Event} from "./types";
import {LineChart,Line,XAxis,YAxis,CartesianGrid,Tooltip,ResponsiveContainer} from "recharts";
import {useImperativeHandle,type Ref,useLayoutEffect,useMemo,useState,useEffect,useRef} from "react";
import {Play, Pause, ChevronLeft, ChevronRight, ArrowUpRight} from "lucide-react";
import type {VisualData} from "./Analytics";
import {number} from "./api";

type Input={events:Event[];open:(id:string,ids:string[])=>void;data:VisualData;station:string;select:(id:string)=>void;color:(id:string)=>string};
const fmt=(n:number)=>new Date(n).toISOString().slice(0,16).replace("T"," ");
const temp=(n:number|null|undefined)=>n==null?"—":n.toFixed(1).replace("-","−")+"°";

export type ComparisonCursor = {
  metric: "temperature" | "neighbor_difference";
  reference_station: string | null;
  time: number | null;
  anchor_time: number | null;
};

export function Synoptic({data,station,select,color,events,open,cursorRef}:Input & {cursorRef:Ref<ComparisonCursor>}){
 const [diff,toggle]=useState(false),[cursor,setCursor]=useState<number|null>(null),[play,run]=useState(false);
 const box=useRef<SVGSVGElement>(null), [{width,height},resize]=useState({width:740,height:268});
 useEffect(()=>{const ob=new ResizeObserver(([e])=>resize({width:Math.max(240,e.contentRect.width),height:e.contentRect.height||268}));ob.observe(box.current!);return()=>ob.disconnect()},[]);
 const {times,lines,lo,hi}=useMemo(()=>{
   const times=[...new Set(data.series.map(p=>p.time))].sort((a,b)=>a-b);
   const indexed=new Map(data.series.map(p=>[p.station+"#"+p.time,p]));
   let lo=Infinity,hi=-Infinity;
   const lines=data.stations.map(s=>{
     const values=times.map(t=>{
       const p=indexed.get(s.id+"#"+t);
       if(p?.value==null||diff&&p.reference==null)return null;
       const v=diff?p.value-p.reference!:p.value;
       lo=Math.min(lo,v);hi=Math.max(hi,v);return v;
     });
     return {...s,values};
   });
   return {times,lines,lo:isFinite(lo)?Math.floor(lo)-1:0,hi:isFinite(hi)?Math.ceil(hi)+1:1};
 },[data,diff]);
 const [anchor,saveAnchor]=useState<number|null>(null)
 const [trace,highlight]=useState("")
 useEffect(()=>saveAnchor(null),[times[0],times.at(-1),times.length,diff])
 const last=times.length-1,index=Math.min(cursor??last,last);
 useEffect(()=>{if(!play)return;if(index>=last){run(false);return}
   const id=setTimeout(()=>setCursor(index+1),Math.max(85,Math.min(600,15000/last)));
   return()=>clearTimeout(id);
 },[play,index,last]);
 useEffect(()=>{setCursor(null);run(false)},[times[0],times.length,times.at(-1)]);
 const [frozen,freeze]=useState(false);
 const [baseId,setBase]=useState("");
 const current=times[index],w=width-58;
 const x=(i:number)=>42+(last?w*(times[i]-times[0])/(times[last]-times[0]):w/2);
 const y=(v:number)=>height-36-(height-61)*(v-lo)/(hi-lo);
 const seek=(i:number)=>{run(false);setCursor(Math.max(0,Math.min(i,last)))};
 const pointer=(e:React.PointerEvent<SVGSVGElement>)=>{
   const px=e.clientX-e.currentTarget.getBoundingClientRect().left;
   let i=0;while(i<last&&px>(x(i)+x(i+1))/2)i++;seek(i);
 };

 const ticks=Math.min(width<350?2:width<620?3:5,last+1);
 const ranked=lines.filter(l=>l.values[index]!=null).sort((a,b)=>a.values[index]!-b.values[index]!);
 const low=ranked[0],high=ranked.at(-1);
 const spread=high&&low&&ranked.length>1?high.values[index]!-low.values[index]!:null;
 const widest=useMemo(()=>times.reduce((best,_,i)=>{
   const vals=lines.flatMap(l=>l.values[i]==null?[]:[l.values[i]!]);
   const range=vals.length>=2?Math.max(...vals)-Math.min(...vals):-1;
   return range>best.range?{i,range}:best;
 },{i:-1,range:-1}),[times,lines]);
 const baseline=lines.find(l=>l.id===baseId)??lines[0];
 // Read the committed cursor at download time without re-rendering the parent on every pointer move.
 useImperativeHandle(cursorRef,():ComparisonCursor=>({
   metric:diff?"neighbor_difference":"temperature",
   reference_station:diff?null:baseline?.id??null,
   time:current??null,
   anchor_time:anchor===null?null:times[anchor]??null
 }),[diff,baseline?.id,current,anchor,times]);
 const baseVal=baseline?.values[index];
 const marked=events.filter(e=>Date.parse(e.start)<current+data.bucket_hours*3600000&&Date.parse(e.end)>=current&&(!station||e.station_id===station));
 if(last<0)return <p>暂无对应的逐时记录</p>;
 return <div className="synoptic glass-sheet">
   <div className="sync-title"><div><h2>多站同步观测</h2><small>{data.bucket_hours} 小时均值 · °C　{diff?"本站减邻站":"断线处缺测"}</small></div>
   <div className="two-way">{["气温","邻站温差"].map((n,i)=><button key={n} aria-pressed={diff===!!i} onClick={()=>toggle(!!i)}>{n}</button>)}</div></div>
   <div className="station-insight">
     {(station||baseline)&&<StationPhoto id={station||baseline!.id}/>}
     <div><small>{fmt(current)} UTC</small><b>{diff?"各站温差极差":"站间气温差"}　{spread==null?"—":spread.toFixed(1)+" °C"}</b></div>
     {low&&high&&<><div><small>最高 · {high.name}</small><b>{temp(high.values[index])}</b></div>
        <div><small>最低 · {low.name}</small><b>{temp(low.values[index])}</b></div></>}
     <button disabled={widest.i<0} onClick={()=>{seek(widest.i);freeze(true)}}>定位最大差值 <ArrowUpRight size={15}/></button>
   </div>
   <div className="sync-layout"><div>
    <svg ref={box} viewBox={"0 0 "+width+" "+height} height="268" width="100%" tabIndex={0} role="group" onKeyDown={e=>{
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();seek(index+(e.key==="ArrowRight"?1:-1));freeze(true)}
      if(e.key==="Escape"){freeze(false);saveAnchor(null)}
    }} onPointerMove={e=>{if((!frozen&&!play&&e.pointerType==="mouse")||e.currentTarget.hasPointerCapture(e.pointerId))pointer(e)}} onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);pointer(e);freeze(true)}} aria-label="多站温度曲线，移动指针或按左右键切换时刻">
     {[0,1,2,3,4].map(j=>{const v=lo+(hi-lo)*j/4;return <g key={j}><path d={"M42 "+y(v)+"h"+w} stroke="var(--rule)"/><text x="0" y={y(v)+4}>{+v.toFixed(1)}°</text></g>})}
     {diff&&hi>0&&lo<0&&<path d={"M42 "+y(0)+"h"+w} stroke="var(--dim)" strokeDasharray="5 4"/>}
     {Array.from({length:ticks},(_,j)=>{const k=ticks>1?Math.round(j*last/(ticks-1)):0;return <text key={j} x={x(k)} y={height-10} textAnchor={j===0?"start":j===ticks-1?"end":"middle"}>{fmt(times[k]).slice(5,data.bucket_hours>12?10:16)}</text>})}
     {anchor!=null&&times[anchor]!=null&&<g pointerEvents="none">
       <rect x={x(Math.min(anchor,index))} y="26" height={height-62} width={Math.abs(x(index)-x(anchor))} fill="var(--tone)" opacity=".08"/>
       <path d={"M"+x(anchor)+" 26V"+(height-35)} stroke="var(--tone)" strokeDasharray="4 3"/>
       {lines.map(l=>l.values[anchor]!=null&&<circle key={l.id} cx={x(anchor)} cy={y(l.values[anchor]!)} fill="var(--surface)" stroke={color(l.id)} strokeWidth={2} r="4"/>)}
     </g>}
     {lines.map(l=><g key={l.id} opacity={(trace||station)&&l.id!==(trace||station) ? .2:1} style={{transition:"opacity .2s"}}>
       <path fill="none" stroke={color(l.id)} strokeWidth={l.id===(trace||station)?3.3:2.2} strokeLinejoin="round" d={l.values.map((v,i)=>v==null?"":(i&&l.values[i-1]!=null&&times[i]-times[i-1]<=data.bucket_hours*3600000?"L":"M")+x(i)+" "+y(v)).join(" ")}/>
       {l.values.map((v,i)=>v!=null&&l.values[i-1]==null&&l.values[i+1]==null?<circle key={i} fill={color(l.id)} cx={x(i)} cy={y(v)} r="3"/>:null)}
     </g>)}
     <path d={"M"+x(index)+" 15V"+(height-34)} stroke="var(--dim)" strokeDasharray="4 3"/>
     <g transform={"translate("+Math.min(width-64,Math.max(57,x(index)))+" 13)"} pointerEvents="none">
      <rect x="-50" y="-12" width="100" height="23" rx="9" fill="var(--ink)"/>
      <text y="4" textAnchor="middle" style={{fill:"var(--surface)",fontSize:12,fontWeight:600}}>{fmt(current).slice(5)}</text>
     </g>
     {lines.map(l=>l.values[index]!=null&&<circle key={l.id} cx={x(index)} cy={y(l.values[index]!)} fill={color(l.id)} stroke="var(--surface)" strokeWidth="2" r={station===l.id?7:5}/>)}
    </svg>
    <div className="transport">
     <button className="anchor-time" aria-pressed={anchor!==null} onClick={()=>{saveAnchor(anchor==null?index:null);run(false);freeze(false)}}>{anchor===null?'记下此刻':'清除对照'}</button>
     <button className="freeze-hour" aria-pressed={frozen} title="点击曲线锁定时刻" onClick={()=>{freeze(!frozen);run(false)}}>{frozen?"解锁":"锁定"}</button>
     <button aria-label="上一时刻" disabled={!index} onClick={()=>seek(index-1)}><ChevronLeft size={18}/></button>
     <button aria-label={play?"暂停":"回放观测"} disabled={!last} onClick={()=>{if(index===last)setCursor(0);run(!play)}}>{play?<Pause size={18}/>:<Play size={18}/>}</button>
     <button aria-label="下一时刻" disabled={index===last} onClick={()=>seek(index+1)}><ChevronRight size={18}/></button>
     <input type="range" aria-label="对比时刻" min={0} max={last} value={index} onChange={e=>seek(e.currentTarget.valueAsNumber)}/>
    </div>
   </div>
   <aside><label hidden={diff} className="station-base">参照站<select aria-label="差值参照站" value={baseline?.id} onChange={e=>setBase(e.target.value)}>{lines.map(l=><option key={l.id} value={l.id}>{l.name}</option>)}</select></label><time>{diff?"各站与邻站之差":"各站气温"} · °C</time>
    {anchor!==null&&times[anchor]!=null&&<small className="time-compare">相对 {fmt(times[anchor]).slice(5)} UTC 的变化</small>}
    {lines.map(l=><button key={l.id} onPointerEnter={()=>highlight(l.id)} onPointerLeave={()=>highlight("")} onFocus={()=>highlight(l.id)} onBlur={()=>highlight("")} aria-pressed={l.id===station} onClick={()=>select(l.id===station?"":l.id)}>
      <i style={{background:color(l.id)}}/><StationPhoto mini id={l.id}/><span>{l.name}<small>{anchor!==null?(l.values[index]==null||l.values[anchor]==null?"缺测":((l.values[index]!-l.values[anchor]!)>0?"+":"")+(l.values[index]!-l.values[anchor]!).toFixed(1)+" °C"):diff?l.flagged+" 条待查":l.id===baseline.id?"参照站":l.values[index]==null||baseVal==null?"无法对照":"相差 "+(l.values[index]!-baseVal>0?"+":"")+(l.values[index]!-baseVal).toFixed(1)+"°"}</small></span><strong>{temp(l.values[index])}</strong>
    </button>)}
    <button className="event-drill" disabled={!marked.length} onClick={()=>open(marked[0].id,marked.map(e=>e.id))}>{marked.length?"查看此刻事件 · "+marked.length+" ↗":"此刻没有关联事件"}</button>
   </aside></div>
 </div>
}

export function DayOverview({initial,data,station,select,color,zoom,events,open}:Input&{initial:number;zoom:(start:string,end:string)=>void}){
 const listBox=useRef<HTMLElement>(null),positions=useRef(new Map<string,number>());
 useLayoutEffect(()=>{
  const container=listBox.current;if(!container)return;
  const next=new Map<string,number>();
  for(const row of container.querySelectorAll<HTMLElement>("[data-rank]")){
    const id=row.dataset.rank!,pos=row.offsetTop,old=positions.current.get(id);
    next.set(id,pos);
    if(old!=null&&old!==pos&&!matchMedia("(prefers-reduced-motion: reduce)").matches){
      row.getAnimations().filter(a=>a.id==="ranking").forEach(a=>a.cancel());
      row.animate([{translate:"0 "+(old-pos)+"px"},{translate:"0 0"}],{id:"ranking",duration:290,easing:"cubic-bezier(.2,.7,.3,1)"});
    }
  }
  positions.current=next;
 });
 const [mode,switchMode]=useState(initial),[hover,setHover]=useState<number|null>(null);
 const rate=mode===1,weather=mode===2;
 const history=useMemo(()=>{
   const map=new Map<number,Record<string,number|null>>();
   data.series.forEach(row=>{
     const bucket=map.get(row.time)??{time:row.time};
     bucket['s'+row.station]=row.value;
     map.set(row.time,bucket);
   });
   return [...map.values()].sort((a,b)=>a.time!-b.time!);
 },[data]);
 const low=Math.min(...data.stations.map(s=>s.min??Infinity));
 const high=Math.max(...data.stations.map(s=>s.max??-Infinity));
 const scale=(n:number)=>100*(n-low)/Math.max(.1,high-low);

 const size=Math.ceil(data.daily.length/28)||1;
 const bins=[];
 for(let i=0;i<data.daily.length;i+=size){
   const a=data.daily.slice(i,i+size),n=a.reduce((s,d)=>s+d.flagged,0),total=a.reduce((s,d)=>s+d.total,0);
   bins.push({start:a[0].day,end:a[a.length-1].day,n,total,v:rate?(total?100*n/total:0):n});
 }
 if(!bins.length)return null;
 const max=Math.max(...bins.map(b=>b.v)),peak=bins.findIndex(b=>b.v===max);
 const idx=hover!=null&&bins[hover]?hover:peak,b=bins[idx];
 const daySplit=hover!=null&&24%data.bucket_hours===0;
 const totals=new Map<string,{n:number;total:number}>();
 if(daySplit)for(const p of data.series){
    const t=fmt(p.time).slice(0,10);
    if(t<b.start||t>b.end)continue;
    const old=totals.get(p.station)??{n:0,total:0};
    old.n+=p.flagged||0;old.total+=p.count||0;totals.set(p.station,old);
 }
 const useDay=daySplit&&[...totals.values()].reduce((n,s)=>n+s.n,0)===b.n&&(!rate||[...totals.values()].reduce((n,s)=>n+s.total,0)===b.total);
 const rankRows=data.stations.map(s=>{
   const v=useDay?totals.get(s.id):{n:s.flagged,total:s.rows};
   return {...s,v:v?(rate?100*v.n/Math.max(v.total,1):v.n):0};
 });
 const dayEvents=events.filter(e=>e.start.slice(0,10)<=b.end&&e.end.slice(0,10)>=b.start);
 const format=(n:number)=>rate?n.toFixed(1)+"%":number(n);
 return <div className="summary-layout">
  <article className="glass-sheet daily-focus">
   <div className="sync-title"><h2>{weather?"气温走势":"待核查趋势"}</h2><div className="two-way">{["条数","占比","气温"].map((s,i)=><button key={i} aria-pressed={mode===i} onClick={()=>switchMode(i)}>{s}</button>)}</div></div>
   {weather?<><div className="day-read"><b>{data.bucket_hours} 小时均温</b><span>{Number.isFinite(low)?temp(low)+" 至 "+temp(high):"暂无有效气温"}</span></div>
   <div className="temperature-lines">
    <ResponsiveContainer width="100%" height="100%">
     <LineChart data={history} margin={{top:9,bottom:0,right:15,left:-18}}>
      <CartesianGrid vertical={false} stroke="var(--rule)"/>
      <XAxis dataKey="time" ticks={history.filter((_,i)=>i===0||i===history.length-1||i%Math.ceil(history.length/5)===0).map(row=>row.time!)} interval="preserveStartEnd" minTickGap={18} tick={{fill:"var(--dim)",fontSize:12}} tickFormatter={n=>data.days===1?fmt(n).slice(11,16):data.days<=7?fmt(n).slice(5,13)+"时":data.days>365?fmt(n).slice(0,7):fmt(n).slice(5,10)} axisLine={false} tickLine={false}/>
      <YAxis domain={["auto","auto"]} tick={{fill:"var(--dim)",fontSize:12}} tickFormatter={n=>n+"°"} axisLine={false} tickLine={false}/>
      <Tooltip labelFormatter={n=>fmt(Number(n))+" UTC"} formatter={v=>temp(Number(v))}/>
      {data.stations.map(s=><Line key={s.id} name={s.name} dataKey={"s"+s.id} dot={history.length===1} stroke={color(s.id)} strokeWidth={2} isAnimationActive={false}/>)}
     </LineChart>
    </ResponsiveContainer>
   </div>
   <small>时间为 UTC，缺测处断开</small></>:<><div className="day-read"><b>{b.start}{b.end!==b.start?" 至 "+b.end:""}</b><span>{b.n} / {b.total} 条待查</span></div>
   <div className="bar-days">{bins.map((d,i)=><button key={d.start} aria-label={d.start+" 至 "+d.end+" 待查 "+d.n+" 条"} data-mark={i===idx} onFocus={()=>setHover(i)} onPointerEnter={()=>setHover(i)} onClick={()=>zoom(d.start,d.end)}>
    <i style={{height:Math.max(2,78*d.v/(max||1))+"%"}}>{(bins.length<=6||idx===i)&&<b>{d.total?format(d.v):"—"}</b>}</i>
    <small>{bins.length<=6||i===0||i===bins.length-1?d.start.slice(5):""}</small>
   </button>)}</div>
   <div className="day-drill"><small>{24%data.bucket_hours===0?"悬停对照各站，点击筛选日期":"点击柱形筛选日期"}</small><button className="event-drill" disabled={!dayEvents.length} onClick={()=>open(dayEvents[0].id,dayEvents.map(e=>e.id))}>{b.start.slice(5)}{b.end!==b.start?" 至 "+b.end.slice(5):""} · {dayEvents.length} 个事件 ↗</button></div></>}
  </article>
  {weather?<article className="glass-sheet rank temperature-range"><h2>各站最低与最高气温</h2>
   {data.stations.map(s=><button key={s.id} aria-pressed={s.id===station} onClick={()=>select(s.id===station?"":s.id)}>
    <span><em style={{background:color(s.id)}}/>{s.name}</span><b>{temp(s.min)} – {temp(s.max)}<ArrowUpRight size={14}/></b>
    <i>{s.min!=null&&s.max!=null&&<i style={{marginLeft:Math.min(99,scale(s.min))+"%",width:Math.max(1,scale(s.max)-scale(s.min))+"%",background:color(s.id)}}/>}</i>
   </button>)}
  </article>:<article ref={listBox} className="glass-sheet rank"><div className="rank-heading"><h2>各站待核查{rate?"占比":"条数"}</h2>{useDay&&<button onClick={()=>setHover(null)} aria-label="恢复整个时段的排名">{b.start.slice(5)}{b.end===b.start?"":" 至 "+b.end.slice(5)} ×</button>}</div>
   {rankRows.sort((a,b)=>b.v-a.v).map(s=>
    <button data-rank={s.id} key={s.id} aria-pressed={s.id===station} onClick={()=>select(s.id===station?"":s.id)}>
      <span>{s.name}</span><b>{format(s.v)}<ArrowUpRight size={14}/></b>
      <i><i style={{width:Math.min(100,rate?s.v:s.v/Math.max(useDay?b.n:data.flagged,1)*100)+"%",background:color(s.id)}}/></i>
    </button>)}
  </article>}
 </div>
}
