import {useState, type CSSProperties} from 'react'
import {ArrowUpRight,ArrowDownWideNarrow, Thermometer, Pin} from 'lucide-react'
import {Line,LineChart,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts'
import type {VisualData} from './Analytics'
import type {Event} from './types'

type Station=VisualData['stations'][number]
type Complete=Station & Record<'min'|'max'|'median'|'q1'|'q3',number>
type Props={data:VisualData;events:Event[];open:(id:string,ids:string[])=>void;color:(id:string)=>string}
const orders=['站点顺序','中位数从高到低','温差从大到小','四分位距从大到小']
const fmt=(v:number)=>v.toFixed(1).replace('-','−')
const span=(s:Complete)=>s.max-s.min
const iqr=(s:Complete)=>s.q3-s.q1
const stamp=(t:number)=>new Date(t).toISOString().slice(5,16).replace('T',' ')

export function Distribution({data,events,open,color}:Props){
 const [order,sort]=useState(0),[pin,lock]=useState(''),[hover,preview]=useState('')
 const rows=data.stations.filter((s):s is Complete=>[s.min,s.max,s.median,s.q1,s.q3].every(Number.isFinite))
 if(!rows.length)return <p className="panel empty">所选时段没有可比较的气温记录。</p>
 const ranked=[...rows].sort((a,b)=>order===1?b.median-a.median:order===2?span(b)-span(a):order===3?iqr(b)-iqr(a):0)
 const min=Math.min(...rows.map(s=>s.min)),max=Math.max(...rows.map(s=>s.max))
 const step=[.1,.2,.5,1,2,5,10,20,50,100].find(n=>n>=(max-min)/6)??Math.ceil((max-min)/6)
 const lo=Math.floor(min/step)*step-(min===max?step:0),hi=Math.ceil(max/step)*step+(min===max?step:0)
 const x=(n:number)=>(n-lo)/(hi-lo)*100+'%'
 const right=(n:number)=>(hi-n)/(hi-lo)*100+'%'
 const ticks=Array.from({length:Math.round((hi-lo)/step)+1},(_,i)=>lo+i*step)
 const cold=rows.reduce((a,b)=>a.min<=b.min?a:b),wide=rows.reduce((a,b)=>span(a)>=span(b)?a:b),variable=rows.reduce((a,b)=>iqr(a)>=iqr(b)?a:b)
 const fixed=rows.find(s=>s.id===pin),active=rows.find(s=>s.id===hover)??fixed??wide
 const list=events.filter(e=>e.station_id===active.id)
 const series=data.series.filter(p=>p.station===active.id).sort((a,b)=>a.time-b.time)
 const curve=series.flatMap((p,i)=>i&&p.time-series[i-1].time>data.bucket_hours*3600000?[{time:p.time-1,value:null},p]:[p])
 const choose=(s:Complete)=>{lock(s.id===pin?'':s.id);preview('')}
 const metrics=[['最低气温',cold,cold.min],['最大温差',wide,span(wide)],['最大四分位距',variable,iqr(variable)]] as const
 return <section className="distribution">
 <article className="dist-plot">
  <header><h2><Thermometer size={20}/>各站气温分布 <small>°C</small></h2>
   <label><ArrowDownWideNarrow size={16}/><select aria-label="气温分布排序" value={order} onChange={e=>sort(+e.target.value)}>{orders.map((t,i)=><option key={t} value={i}>{t}</option>)}</select></label>
  </header>
  <div className="dist-legend"><span>最低至最高</span><span>中间 50%</span><span>中位数</span></div>
  <div className="dist-rows" style={{'--n':rows.length} as CSSProperties} onPointerLeave={()=>preview('')}>
    {ranked.map((s,i)=><button type="button" key={s.id} aria-pressed={s.id===pin} data-lit={active.id===s.id} data-muted={!!(hover||fixed)&&s.id!==active.id}
     aria-label={s.name+'，最低 '+s.min+'，下四分位 '+s.q1+'，中位数 '+s.median+'，上四分位 '+s.q3+'，最高 '+s.max+' 摄氏度'}
     style={{'--hue':color(s.id),transform:'translateY('+100*i+'%)'} as CSSProperties}
     onPointerEnter={e=>{if(e.pointerType==='mouse')preview(s.id)}} onFocus={e=>{if(e.currentTarget.matches(':focus-visible'))preview(s.id)}} onBlur={()=>preview('')} onClick={()=>choose(s)}>
     <b>{s.name}</b>
     <span className="dist-axis">{ticks.map(t=><span className="dist-tick" key={t} style={{left:x(t)}}/>)}
      <span className="whisker" style={{left:x(s.min),right:right(s.max)}}/>
      <span className="quartile" style={{left:x(s.q1),right:right(s.q3)}}/>
      <span className="midmark" style={{left:x(s.median)}}/>
     </span>
     <strong>{fmt(s.median)}°</strong>
    </button>)}
  </div>
  <div className="dist-scale"><span>站点</span><div>{ticks.map(t=><span key={t} style={{left:x(t)}}>{+t.toFixed(1)}°</span>)}</div><span>中位数</span></div>
  <footer>{metrics.map(([name,s,v])=><button key={name} onClick={()=>choose(s)}><small>{name}</small><strong>{fmt(v)}°</strong><span>{s.name}</span></button>)}</footer>
 </article>
 <aside className="dist-detail">
  <header><h3>{active.name}</h3><button onClick={()=>choose(active)} aria-pressed={fixed?.id===active.id}><Pin size={14}/>{fixed?.id===active.id?'取消固定':'固定站点'}</button></header>
  <div className="dist-readings">
   <small>气温中位数</small><strong>{fmt(active.median)} °C</strong>
   <div>{([['最低',active.min],['下四分位',active.q1],['上四分位',active.q3],['最高',active.max]] as const).map(([label,v])=><span key={label}><small>{label}</small><b>{fmt(v)}°</b></span>)}</div>
  </div>
  <div className="dist-curve"><small>{data.bucket_hours} 小时均温 · UTC</small>
   <div><ResponsiveContainer width="100%" height="100%"><LineChart data={curve} margin={{left:3,right:3,top:6,bottom:6}}>
    <XAxis hide dataKey="time" type="number" domain={['dataMin','dataMax']}/><YAxis hide domain={['auto','auto']}/>
    <Tooltip labelFormatter={n=>stamp(Number(n))} contentStyle={{background:'#122e48',border:'none',borderRadius:10,fontSize:12}} itemStyle={{color:'#adf1f1'}}/>
    <Line name="气温" dataKey="value" type="linear" stroke="#93ede1" strokeWidth={2} unit=" °C" dot={curve.length===1} isAnimationActive={false}/>
   </LineChart></ResponsiveContainer></div>
   {series.length>0&&<div className="curve-period"><small>{stamp(series[0].time)}</small><small>{stamp(series[series.length-1].time)}</small></div>}
  </div>
  <button className="dist-open" disabled={!list.length} onClick={()=>open(list[0].id,list.map(e=>e.id))}>{list.length?'查看本站 '+list.length+' 个关联事件':'本站暂无关联事件'}<ArrowUpRight size={16}/></button>
 </aside></section>
}
