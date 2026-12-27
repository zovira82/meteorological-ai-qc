import {useState,useEffect} from "react";
import {ArrowLeft,ArrowRight,Play,Pause,RotateCcw} from "lucide-react";

// 2023-12-22 UTC, CHI0000ZBAD. From the bundled winter demo, independent of the active batch.
const readings=[[-17,-11],[-16,-9],[-10,-7.5],[-7,-5.5],[-5,-4],[-5,-4],[-5,-3.5],[-5,-3.5],[-6,-4],[-6,-6],[-7,-7],[-11,-8],[-8,-9.5],[-13,-10],[-11,-10.5],[-16,-11.5],[-17,-11],[-17,-12.5],[-16,-13],[-17,-12],[-17,-10.5],[-18,-9],[-19,-12],[-19,-10.5]];
const chapters=[
  {hour:10,title:"先找一个共同的起点",text:"10 点，大兴站报出 −7 °C，邻站参考值也是 −7 °C。把这一刻当作起点，往后看一小时。",next:"看一小时后"},
  {hour:11,title:"大兴一小时降了 4 °C",text:"大兴从 −7 °C 降到 −11 °C，同期邻站只降了 1 °C。单看这一次跳变，还不能断定传感器出了问题。",next:"再看下一条"},
  {hour:12,title:"到了 12 点，温差反了过来",text:"大兴回升到 −8 °C，比邻站高出 1.5 °C。要是只截取前一小时，恰好就漏掉了这次回升。",next:"看温差最大时"},
  {hour:21,title:"还缺一份现场记录",text:"大兴测到 −18 °C，邻站为 −9 °C。AI 提示设备可能有问题，但这晚也可能出现局地降温。换作你值班，会怎么处理这条记录？",next:"从头再看"}
];
const x=(i:number)=>36+i*24;
const y=(n:number)=>20-n*10;
const fmt=(n:number)=>String(n).replace("-","−");
const line=(j:number)=>readings.map((r,i)=>(i?"L":"M")+x(i)+" "+y(r[j])).join(" ");
export default function WorkflowDiagram(){
  const [hour, setHour]=useState(10);
  const [playing,setPlaying]=useState(false);
  const [answer,setAnswer]=useState(-1);
  const step=chapters.findIndex(c=>c.hour===hour);
  const [site,neighbor]=readings[hour];
  const delta=site-neighbor;
  const stamp=String(hour).padStart(2,"0")+":00";
  const current=chapters[step];
  function seek(next:number){
    setPlaying(false);
    setAnswer(-1);
    setHour(next);
  }
  useEffect(()=>{
    if(!playing)return;
    const pause=()=>{if(document.hidden)setPlaying(false)};
    document.addEventListener("visibilitychange",pause);
    const timer=window.setTimeout(()=>{
      if(hour>=21)setPlaying(false);
      else setHour(hour+1);
    },step>=0 ? [5100,6800,6500,6800][step] : 600);
    return ()=>{window.clearTimeout(timer);document.removeEventListener("visibilitychange",pause)};
  },[playing,hour,step]);
  const nextHour=chapters.find(c=>c.hour>hour)?.hour??10;
  const backHour=chapters.slice().reverse().find(c=>c.hour<hour)?.hour??0;
  const title=current?.title??(delta===0?"两边温度相同":"大兴比邻站"+(delta>0?"高 ":"低 ")+Math.abs(delta)+" °C");
  const text=current?.text??(hour>12&&hour<21?"从 13 点到 20 点，大兴一直比邻站冷。中间有几次温差缩小，到了 20 点又拉大到 6.5 °C。":"此时大兴站记录为 "+fmt(site)+" °C，邻站参考值为 "+fmt(neighbor)+" °C。拖动时间条，可以逐小时对照两条曲线。");
  const selectHour=(e:React.PointerEvent<SVGSVGElement>)=>{
    const r=e.currentTarget.getBoundingClientRect();
    seek(Math.max(0,Math.min(23,Math.round(((e.clientX-r.left)/r.width*612-36)/24))));
  };
  return <article className="case-study">
    <div className="case-meta"><span>北京大兴</span><time>2023 年 12 月 22 日 · UTC</time></div>
    <h2><span>大兴比邻站冷了 9 °C，</span><span>温度计准吗？</span></h2>
    <div className="case-layout">
      <div className="story-plot">
        <div className="case-legend"><span>北京大兴　<b>{fmt(site)} °C</b></span><span>邻站参考　<b>{fmt(neighbor)} °C</b></span></div>
        <svg onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);selectHour(e)}} onPointerMove={e=>{if(e.currentTarget.hasPointerCapture(e.pointerId))selectHour(e)}} viewBox="0 0 612 262" aria-label="大兴与邻站全天逐小时气温" role="img">
          <defs><linearGradient id="story-fade" x2="0" y2="1"><stop stopColor="var(--sky)" stopOpacity=".22"/><stop offset="1" stopColor="var(--sky)" stopOpacity=".01"/></linearGradient></defs>
          {[0,-5,-10,-15,-20].map(n=><g key={n}><path d={"M36 "+y(n)+"H588"} stroke="var(--rule)"/><text x="0" y={y(n)+5}>{n}°</text></g>)}
          {[0,4,8,12,16,20,23].map(i=><text key={i} x={x(i)} y="248" textAnchor="middle">{String(i).padStart(2,"0")}:00</text>)}
          <path d={line(0)+"V220H36Z"} fill="url(#story-fade)"/>
          <path d={line(1)} fill="none" stroke="var(--lilac)" strokeWidth="2.5" strokeDasharray="6 5"/>
          <path d={line(0)} fill="none" stroke="var(--sky)" strokeWidth="3" strokeLinejoin="round"/>
          <g className="story-cursor" style={{transform:"translateX("+x(hour)+"px)"}}>
            <path d="M0 8V220" stroke="var(--dim)" strokeDasharray="3 3"/>
            <path d={"M0 "+y(site)+"V"+y(neighbor)} stroke="var(--amber)" strokeWidth="3"/>
            {[site,neighbor].map((v,i)=><circle key={i} cy={y(v)} r={i?5:7} fill={i?"var(--lilac)":"var(--sky)"} stroke="var(--surface)" strokeWidth="2"/>)}
            <text y="15" textAnchor={hour===23?"end":hour===0?"start":"middle"}>{stamp}</text>
          </g>
        </svg>
        <div className="story-transport">
          <button className="primary" aria-pressed={playing} onClick={()=>{
            if(!playing && (hour>=21||hour<10)){setHour(10);setAnswer(-1)}
            setPlaying(!playing)
          }}>{playing?<Pause size={16}/>:hour>=21?<RotateCcw size={16}/>:<Play size={16}/>}
            {playing?"暂停讲解":hour>=21?"重新播放":"播放讲解"}</button>
          <input type="range" min={0} max={23} value={hour} aria-label="案例观测时间" aria-valuetext={stamp+" UTC"} onChange={e=>seek(e.target.valueAsNumber)}/>
          <time>{stamp}</time>
        </div>
        <div className="story-times">{chapters.map((c,i)=><button key={c.hour} aria-pressed={step===i} onClick={()=>seek(c.hour)}>{c.hour}:00</button>)}</div>
      </div>
      <div className="story-copy">
        <div aria-live="polite" key={current?.hour??"free"}>
          <small>{stamp} UTC　·　本站与邻站的温差</small><strong>{site>neighbor?"+":""}{fmt(site-neighbor)} <span>°C</span></strong>
          <h3>{title}</h3><p>{text}</p>
        </div>
        {hour===21 ? <section className="case-quiz">
          <div>{["判为设备故障","保留读数，查巡检单"].map((t,j)=><button key={t} aria-pressed={answer===j} onClick={()=>{setPlaying(false);setAnswer(j)}}>{t}</button>)}</div>
          {answer>=0 && <p role="status">{answer===0?"仅凭温差还无法确认故障。只有一支温度计的读数，没有同址比对，也缺少维修记录。":"这样处理更稳妥。先保留原始读数，再查巡检记录，或用同址的另一支温度计做比对。"}<button onClick={()=>seek(10)}>回到开头</button></p>}
        </section> : <div><button disabled={hour===0} aria-label="上一个时刻" onClick={()=>seek(backHour)}><ArrowLeft size={17}/></button>
          <button onClick={()=>seek(nextHour)}>{current?.next??(hour>21?"回到开头":"下一处变化")}<ArrowRight size={17}/></button></div>}
      </div>
    </div>
  </article>
}
export function ThresholdLab(){
 const [cut,setCut]=useState(5),[duration,setDuration]=useState(2);
 const gaps=readings.map(([t,n])=>t-n);
 const flags=gaps.map(n=>Math.abs(n)>=cut);
 const runs:{start:number;end:number}[]=[];
 flags.forEach((f,i)=>{
   if(!f)return;
   if(flags[i-1])runs[runs.length-1].end=i;
   else runs.push({start:i,end:i});
 });
 const marked=runs.filter(r=>r.end-r.start+1>=duration);
 const hours=marked.reduce((s,r)=>s+r.end-r.start+1,0);
 const [hour,point]=useState(21);
 const stamp=(n:number)=>String(n).padStart(2,"0")+":00";
 return <section className="glass-sheet lab">
  <div className="case-meta"><span>北京大兴</span><time>2023 年 12 月 22 日 · UTC</time></div>
  <h2>温差持续多久，才值得再看一眼？</h2>
  <p>调节温差和连续时长，看看这一天有几段读数会被选中。试算只使用这 24 条记录，不改动质检结果。</p>
  <div className="lab-columns">
   <div>
    <div className="day-read"><b>{stamp(hour)}</b><span>本站 {readings[hour][0]}°</span><span>邻站 {readings[hour][1]}°</span><b>温差 {gaps[hour]}°</b></div>
    <div className="lab-plot">
     <i style={{bottom:cut*10+"%"}}><span>{cut}°</span></i>
     {gaps.map((n,i)=><button key={i} aria-label={stamp(i)+" 温差 "+n+" 度"} onFocus={()=>point(i)} onPointerEnter={()=>point(i)} onClick={()=>point(i)} aria-pressed={hour===i}>
      <i style={{height:Math.max(1,Math.abs(n)*10)+"%",background:marked.some(r=>r.start<=i&&r.end>=i)?"var(--amber)":flags[i]?"var(--lilac)":"var(--sky)"}}/>
      {i%4===0&&<small>{stamp(i)}</small>}
     </button>)}
    </div>
    <div className="chart-key"><span>温差绝对值</span><span>时长不足</span><span>选中时段</span></div>
   </div>
   <aside>
    <label>温差至少 <b>{cut} °C</b><input type="range" min="1" max="9" step=".5" value={cut} onChange={e=>setCut(e.target.valueAsNumber)}/></label>
    <label>连续达到 <b>{duration} 小时</b><input type="range" min="1" max="8" value={duration} onChange={e=>setDuration(e.target.valueAsNumber)}/></label>
    <div aria-live="polite"><h3>{marked.length} 个时段 · {hours} 条观测</h3>
     {marked.map(r=><button key={r.start} onClick={()=>point(r.start)}>{stamp(r.start)}{r.start!==r.end?" — "+stamp(r.end):""}</button>)}
    </div>
    <button onClick={()=>{setCut(5);setDuration(2);point(21)}}>重置条件</button>
   </aside>
  </div>
 </section>
}