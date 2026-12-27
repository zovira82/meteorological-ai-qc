import {useState,useMemo,useEffect} from 'react'
import type {VisualData} from './Analytics'
import type {Event} from './types'
import {ArrowUpRight,MoveHorizontal,Play,Pause} from 'lucide-react'
import {Area,CartesianGrid,ComposedChart,ResponsiveContainer,XAxis,YAxis,Bar,Tooltip,Line,ReferenceLine} from 'recharts'
const stamp=(t:number)=>new Date(t).toISOString().slice(0,16).replace('T',' ')
const deg=(v?:number|null)=>v==null?'—':v.toFixed(1)+'°C'
const pct=(n:number,d:number)=>d?(100*n/d).toFixed(1)+'%':'—'
type Props={v:VisualData;events:Event[];open:(id:string,ids:string[])=>void;zoom:(start:string,end:string)=>void;select:(s:string)=>void;station:string;network:VisualData}
export function WeatherBoard({v,events,open,zoom,select,station,network}:Props){
 const [pos,focus]=useState<number|null>(null),[begin,hold]=useState<number|null>(null),[pin,lock]=useState<number|null>(null)
 const groups=useMemo(()=>{
  const byTime=new Map<number,VisualData['series']>()
  for(const r of v.series){const g=byTime.get(r.time)??[];g.push(r);byTime.set(r.time,g)}
  return [...byTime].sort(([a],[b])=>a-b).map(([time,g])=>{
    const values=g.flatMap(p=>p.value==null?[]:[p.value])
    return {time,avg:values.length?values.reduce((s,n)=>s+n,0)/values.length:null,range:values.length?[Math.min(...values),Math.max(...values)]:null,flag:g.reduce((s,p)=>s+(p.flagged??0),0)}
  })
 },[v])
 if(!groups.length)return null
 const dayTicks=v.days>1?groups.filter((g,i)=>!i||Math.floor(g.time/86400000)!==Math.floor(groups[i-1].time/86400000)).map(g=>g.time):undefined
 const peak=groups.reduce((j,p,i)=>p.flag>groups[j].flag?i:j,0)
 const idx=pos??pin??peak,item=groups[idx]??groups[peak],end=item.time+v.bucket_hours*3600000
 const cases=events.filter(e=>Date.parse(e.start)<end&&Date.parse(e.end)>=item.time)
 const rank=network.stations.slice().sort((a,b)=>b.flagged-a.flagged)
 const mark=(i:number)=>{if(Number.isInteger(i)&&groups[i])focus(i)}
 function finish(i:number){
  hold(null);if(!groups[i])return
  if(begin!=null&&begin!==i&&groups[begin]){
   const from=groups[Math.min(i,begin)].time,to=groups[Math.max(i,begin)].time+(v.bucket_hours-1)*3600000
   zoom(stamp(from).slice(0,10),stamp(to).slice(0,10));lock(null)
  }else lock(i===pin?null:i)
 }
 return <div className="weather-board">
 <section className="wb-plot"><div className="wb-head"><div><h2>{station?v.stations[0].name:'各站'}均温</h2><strong>{deg(item.avg)}</strong> <time>{stamp(item.time)} UTC</time></div>
 <span>{v.bucket_hours} 小时均值　<i/>各站范围　<i/>待查条数</span></div>
 <div className="wb-area" tabIndex={0} role="group" aria-label="左右键逐时查看，回车锁定" onKeyDown={e=>{
 if(e.key==='Enter')lock(pin===idx?null:idx)
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();mark(Math.max(0,Math.min(groups.length-1,idx+(e.key==='ArrowLeft'?-1:1))))}
 if(e.key==='Escape'){lock(null);focus(null)}
 }} onBlur={()=>focus(null)}>
 <ResponsiveContainer width="100%" height="100%"><ComposedChart data={groups} margin={{right:4,left:-8,top:12}} onMouseDown={e=>hold(e.activeTooltipIndex==null?null:Number(e.activeTooltipIndex))} onMouseMove={e=>{if(e.activeTooltipIndex!=null)mark(Number(e.activeTooltipIndex))}} onMouseUp={e=>{if(e.activeTooltipIndex!=null)finish(Number(e.activeTooltipIndex));else hold(null)}} onMouseLeave={()=>{focus(null);hold(null)}}>
 <defs><linearGradient id="wbf" x2="0" y2="1"><stop stopColor="var(--tone)" stopOpacity=".3"/><stop offset="1" stopColor="var(--tone)" stopOpacity=".02"/></linearGradient></defs>
 <CartesianGrid vertical={false} stroke="var(--rule)" strokeDasharray="3 4"/>
 <XAxis dataKey="time" ticks={dayTicks} tickFormatter={t=>v.days===1?stamp(t).slice(11):v.days>365?stamp(t).slice(0,10):stamp(t).slice(5,10)} tick={{fill:"var(--dim)",fontSize:12}} minTickGap={42} axisLine={false} tickLine={false}/>
 <YAxis domain={["auto","auto"]} unit="°" tick={{fill:"var(--dim)",fontSize:12}} tickLine={false} axisLine={false}/>
 <YAxis hide yAxisId="count" domain={[0,Math.max(1,groups[peak].flag)*5]}/>
 <Tooltip content={()=>null} cursor={false}/>
 <Area dataKey="range" stroke="none" fill="var(--series-b)" fillOpacity={.19} animationDuration={460}/>
 <Area baseValue="dataMin" dataKey="avg" stroke="var(--tone)" strokeWidth={2.7} dot={groups.length===1} fill="url(#wbf)" animationDuration={470}/>
 <Bar dataKey="flag" yAxisId="count" fill="var(--caution)" maxBarSize={18} radius={[3,3,0,0]} animationDuration={430}/>
 <ReferenceLine x={item.time} stroke="var(--dim)" strokeDasharray="4 4"/>
 {begin!=null&&groups[begin]&&<ReferenceLine x={groups[begin].time} stroke="var(--tone)"/>}
 </ComposedChart></ResponsiveContainer></div>
 <div className="wb-foot"><small><MoveHorizontal size={16}/> 拖选日期放大 · 单击锁定时刻</small><button disabled={!cases.length} onClick={()=>open(cases[0].id,cases.map(e=>e.id))}>{item.flag} 条待查 · {cases.length} 个关联事件 {cases.length>0&&<ArrowUpRight size={14}/>}</button></div>
 </section>
 <aside className="wb-side"><div><div><span>{station?v.stations[0].name:'全网'}待核查</span><strong>{v.flagged.toLocaleString()} <small>/ {v.rows.toLocaleString()} 条</small></strong></div><b style={{background:'conic-gradient(#ffc38c '+pct(v.flagged,v.rows)+',#ffffff22 0)'}}><span>{pct(v.flagged,v.rows)}</span></b></div>
 <section><h3>各站待查</h3>{rank.map(s=><button key={s.id} aria-pressed={station===s.id} onClick={()=>select(s.id===station?'':s.id)}><span>{s.name}</span><small>{deg(network.series.find(p=>p.station===s.id&&p.time===item.time)?.value)}</small><span>{s.flagged} / {s.rows}</span><i><i style={{width:pct(s.flagged,s.rows)}}/></i></button>)}</section>
 <button disabled={!events.length} onClick={()=>open(events[0].id,events.map(e=>e.id))}>{events.length?'查看 '+events.length+' 个关联事件':'当前时段没有关联事件'} <ArrowUpRight size={16}/></button></aside>
 </div>
}
export function Replay({v,station,select,map}:{v:VisualData;station:string;select:(s:string)=>void;map:(v:VisualData)=>React.ReactNode}){
 const [i,seek]=useState(0),[play,run]=useState(false)
 const times=useMemo(()=>[...new Set(v.series.map(p=>p.time))].sort((a,b)=>a-b),[v])
 const index=Math.min(i,Math.max(0,times.length-1)),t=times[index]
 useEffect(()=>{if(!play||!times.length)return;const timer=setInterval(()=>seek(x=>(x+1)%times.length),520);return()=>clearInterval(timer)},[play,times.length])
 if(!times.length)return null
 const sample={...v,stations:v.stations.map(s=>({...s,mean:v.series.find(p=>p.time===t&&p.station===s.id)?.value??null}))}
 const id=station||v.stations[0].id
 return <div className="wb-replay"><div>{map(sample)}</div><div>
 <strong>{stamp(t)} UTC · {v.bucket_hours} 小时均温</strong>
 <div style={{height:110}}><ResponsiveContainer width="100%" height="100%"><ComposedChart data={v.series.filter(p=>p.station===id)}><XAxis hide dataKey="time"/><YAxis hide domain={['auto','auto']}/><Line dataKey="value" stroke="var(--tone)" strokeWidth={2.5} dot={false} isAnimationActive={false}/><ReferenceLine x={t} stroke="var(--dim)"/></ComposedChart></ResponsiveContainer></div>
 <div className="wb-transport"><button aria-label={play?'暂停':'播放'} onClick={()=>run(!play)}>{play?<Pause size={16}/>:<Play size={16}/>}</button><input type="range" aria-label="观测时刻" min={0} max={times.length-1} value={index} onChange={e=>{run(false);seek(+e.target.value)}}/></div>
 {sample.stations.map(s=><button key={s.id} aria-pressed={s.id===id} onClick={()=>select(s.id===station?'':s.id)}>{s.name}<b>{deg(s.mean)}</b></button>)}</div></div>
}
export function HourMatrix({v,zoom}:{v:VisualData;zoom:(start:string,end:string)=>void}){
 const [day,setDay]=useState(''),[read,set]=useState('')
 const dates=v.daily.map(d=>d.day)
 const origin=Math.max(0,dates.indexOf(day))
 const bins=new Map<string,{n:number;c:number}>()
 for(const p of v.series){const k=stamp(p.time).slice(0,13);const g=bins.get(k)??{n:0,c:0};g.n+=p.flagged||0;g.c+=p.count||0;bins.set(k,g)}
 const max=Math.max(1,...[...bins.values()].map(p=>p.n))
 return <><div className="hm-tools"><button disabled={origin===0} onClick={()=>setDay(dates[Math.max(0,origin-7)])}>上七天</button><span>{read||'UTC · 选择日期查看当日分析'}</span><button disabled={origin+7>=dates.length} onClick={()=>setDay(dates[origin+7])}>下七天</button></div>
 {v.bucket_hours!==1&&<p>当前数据按 {v.bucket_hours} 小时聚合，请点选日期查看逐小时分布。</p>}
 <div className="hm-wrap">{v.daily.slice(origin,origin+7).map(d=><div key={d.day}><button onClick={()=>zoom(d.day,d.day)}>{d.day.slice(5)}</button>{Array.from({length:24},(_,h)=>{
 const k=d.day+' '+String(h).padStart(2,'0'),g=bins.get(k),text=k+' 时 · '+(!g?.c?'无有效气温':g.n+' 条待查')
 return <button key={h} disabled={v.bucket_hours!==1||!g?.c} aria-label={text} onPointerEnter={()=>set(text)} onClick={()=>set(text)} onFocus={()=>set(text)} style={{background:g?.c&&v.bucket_hours===1?'color-mix(in srgb,var(--tone) '+(10+g.n/max*57)+'%,var(--surface))':'transparent'}}>{v.bucket_hours===1?g?.n||'':''}</button>})}<b>{d.flagged}</b></div>)}
 <div><span>UTC</span>{Array.from({length:24},(_,h)=><small key={h}>{h%3?'':h}</small>)}<span>全天</span></div></div></>
}
