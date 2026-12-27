import {useMemo,useState,type ReactNode} from "react";
import {ChevronLeft,ChevronRight,Crosshair,MapPin} from "lucide-react";
import {CartesianGrid,Line,LineChart,ReferenceLine,ReferenceDot,ResponsiveContainer,XAxis,YAxis} from "recharts";
import type {VisualData} from "./Analytics";
import type {Event} from "./types";
import {StationPhoto} from "./StationPhoto";
import {time} from "./api";

type Point = VisualData["series"][number] & {delta:number|null};
const temp=(n:number|null,sign=false)=>n==null?"—":(sign&&n>0?"+":"")+n.toFixed(1).replace("-","−")+"°C";
const stamp=(t:number)=>time(new Date(t).toISOString()).slice(5);

function stationRows(v:VisualData){
  const byId=new Map<string,Point[]>();
  for(const p of v.series){
    let rows=byId.get(p.station);
    if(!rows){rows=[];byId.set(p.station,rows)}
    rows.push({...p,delta:p.value==null||p.reference==null?null:p.value-p.reference});
  }
  return v.stations.map(s=>{
    const rows=byId.get(s.id)??[];
    let peak=-1,pairs=0;
    rows.forEach((p,i)=>{
      if(p.delta==null)return;
      pairs++;
      if(peak<0||Math.abs(p.delta)>Math.abs(rows[peak].delta!))peak=i;
    });
    return {id:s.id,name:s.name,rows,peak,pairs};
  });
}

export function NeighborView({v,events,open,children}:{
  v:VisualData;events:Event[];open:(id:string,ids?:string[])=>void;children:ReactNode
}){
  const stations=useMemo(()=>stationRows(v),[v]);
  const [focus,setFocus]=useState("");
  const [cursor,setCursor]=useState<number>();
  const [diff,setDiff]=useState(false);
  const [expanded,expand]=useState(false);
  const site=stations.find(s=>s.id===focus)??stations[0];
  if(!site?.rows.length)return <p>当前时段没有可供对照的站点记录。</p>;
  const {rows,peak,pairs}=site;
  const selected=cursor==null?-1:rows.findIndex(p=>p.time===cursor);
  const i=selected>=0?selected:peak>=0?peak:Math.max(0,rows.findIndex(p=>p.value!=null));
  const seek=(index:number)=>setCursor(rows[index]?.time);
  const p=rows[i];
  const deltaMode=diff&&pairs>0;
  const short=rows.at(-1)!.time-rows[0].time<86400000;
  const matches=events.filter(e=>e.station_id===site.id && Date.parse(e.start)<p.time+v.bucket_hours*3600000&&Date.parse(e.end)>=p.time);
  const tick={fontSize:12,fill:"var(--dim)"};
  return <>
    <section className="neighbor-view glass-sheet">
      <div className="neighbor-rail">
        <header><b>站点</b><span>最大偏差</span></header>
        <div className="neighbor-list">
          {stations.map(s=>{
            const max=s.rows[s.peak];
            return <button key={s.id} aria-pressed={site.id===s.id} onClick={()=>{setFocus(s.id);setCursor(undefined)}}>
              <StationPhoto mini id={s.id}/>
              <span><b>{s.name}</b><small>{max?stamp(max.time)+" UTC":"暂无有效配对"}</small></span>
              <strong>{temp(max?.delta,true)}</strong>
            </button>
          })}
        </div>
        <small>按温差绝对值取峰值，保留正负号。</small>
      </div>
      <div className="neighbor-plot">
        <header>
          <h2><MapPin size={19}/>{site.name} <span>与邻站参考</span></h2>
          <div className="two-way">
            <button aria-pressed={!deltaMode} onClick={()=>setDiff(false)}>气温对照</button>
            <button aria-pressed={deltaMode} disabled={!pairs} onClick={()=>setDiff(true)}>温差</button>
          </div>
        </header>
        <div className="neighbor-values">
          <span><small>本站气温</small><b>{temp(p.value)}</b></span>
          <span><small>邻站参考</small><b>{temp(p.reference)}</b></span>
          <span><small>本站减邻站</small><b>{temp(p.delta,true)}</b></span>
          <div><time>{stamp(p.time)} UTC</time>
            {matches.length?<button onClick={()=>open(matches[0].id,matches.map(e=>e.id))}>查看关联事件 · {matches.length} ↗</button>:
              <small>{p.delta==null?"当前时段缺少配对":"当前时段无关联事件"}</small>}
          </div>
        </div>
        <div className="neighbor-chart" onClick={e=>{
          // The categorical axis keeps a slot for each bucket, including gaps.
          const grid=e.currentTarget.querySelector(".recharts-cartesian-grid")?.getBoundingClientRect();
          if(!grid?.width)return;
          const fraction=Math.min(1,Math.max(0,(e.clientX-grid.left)/grid.width));
          seek(Math.round(fraction*(rows.length-1)));
        }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{left:0,right:24,top:10,bottom:0}}>
              <CartesianGrid vertical={false} stroke="var(--rule)"/>
              <XAxis dataKey="time" tick={tick} tickLine={false} minTickGap={38} tickFormatter={n=>short?stamp(n).slice(6):stamp(n)} interval="preserveStartEnd" stroke="var(--rule)"/>
              <YAxis tick={tick} width={44} unit="°" axisLine={false} tickLine={false} domain={["auto","auto"]}/>
              {deltaMode&&<ReferenceLine y={0} stroke="var(--dim)" strokeDasharray="4 4" ifOverflow="extendDomain"/>}
              <ReferenceLine x={p.time} stroke="var(--dim)" strokeDasharray="3 3"/>
              {!deltaMode&&<Line type="linear" dataKey="reference" stroke="var(--series-c)" strokeDasharray="6 4" strokeWidth={2} dot={pairs===1} isAnimationActive={false}/>}
              <Line type="linear" dataKey={deltaMode?"delta":"value"} stroke="var(--tone)" strokeWidth={2.5} dot={rows.length===1||(deltaMode&&pairs===1)} isAnimationActive={false}/>
              {!deltaMode&&p.reference!=null&&<ReferenceDot x={p.time} y={p.reference} r={4} fill="var(--series-c)" stroke="var(--surface)" />}
              {(deltaMode?p.delta:p.value)!=null&&<ReferenceDot x={p.time} y={(deltaMode?p.delta:p.value)!} r={5} fill="var(--tone)" stroke="var(--surface)" strokeWidth={2}/>}
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="neighbor-seek">
          <button aria-label="上一时段" disabled={i<=0} onClick={()=>seek(i-1)}><ChevronLeft size={17}/></button>
          <input type="range" aria-label="邻站分析时刻" aria-valuetext={stamp(p.time)+" UTC"} min={0} max={rows.length-1} value={i} onChange={e=>seek(e.currentTarget.valueAsNumber)}/>
          <button aria-label="下一时段" disabled={i>=rows.length-1} onClick={()=>seek(i+1)}><ChevronRight size={17}/></button>
          <button disabled={peak<0} onClick={()=>seek(peak)}><Crosshair size={15}/>定位最大偏差</button>
        </div>
        <small>{v.bucket_hours} 小时均温 · {pairs} / {rows.length} 个时段可对照 · 缺测断线</small>
      </div>
    </section>
    <details className="neighbor-more" onToggle={e=>expand(e.currentTarget.open)}>
      <summary>温度轨迹与各站对照图</summary>
      {expanded && <div className="analytics-grid">{children}</div>}
    </details>
  </>
}
