import {useState} from "react";
import results from "./regionalResults.json";

const all=results.windows;
const regions=Array.from(new Set(all.map(w=>w.area)));
const ratio=(n:number,m:number)=>m?(100*n/m).toFixed(1)+"%":"—";
export default function RegionalValidation(){
 const [area,pick]=useState("新增九区"),[period,choose]=useState("");
 const [focus,focusOn]=useState("");
 const windows=all.filter(w=>(area==="新增九区"?w.area!=="京津冀":w.area===area)&&(period==="extra"?!["05","08"].includes(w.start.slice(5,7)):w.start.includes(period)));
 const planned=windows.flatMap(w=>w.events);
 const actual=planned.filter(e=>e.changed);
 const events=actual.filter(e=>!focus||e.kind===focus);
 const hits=events.filter(e=>e.hit).length,found=events.filter(e=>e.combined).length;
 const sum=(key:"rows"|"review"|"extraReview"|"previousReview"|"added"|"extraUntouched")=>windows.reduce((n,w)=>n+w[key],0);
 return <section className="panel regional-test">
  <header><h2>各地站点能检出多少异常？</h2>
   <select value={area} aria-label="验证区域" onChange={e=>pick(e.target.value)}>
    {["新增九区",...regions].map(a=><option key={a}>{a}</option>)}
   </select>
   <select value={period} aria-label="验证时段" onChange={e=>choose(e.target.value)}>
    <option value="">全部六段</option><option value="2026-05">5 月 7–16 日</option><option value="2026-08">8 月 17–26 日</option>{[["02","2 月 4–13 日"],["04","4 月 14–23 日"],["06","6 月 12–21 日"],["09","9 月 1–10 日"]].map(([m,text])=><option key={m} value={"2026-"+m}>{text}</option>)}<option value="extra">新增四段</option>
   </select>
  </header>
  <p>在 2026 年的逐小时观测中模拟异常，对比原模型和加上事后回看后的检出数。仅统计实际改动的事件。</p>
  <div className="region-eval-body">
   <div>
    <small>{focus||"全部类型"} · 模拟事件检出率 · 原模型与加入回看后</small>
    <strong>{ratio(hits,events.length)} → {ratio(found,events.length)}</strong>
    <p>共 {events.length} 次模拟，原模型检出 {hits} 次，加上旧版回看检出 {events.filter(e=>e.previous).length} 次，新版检出 {found} 次。</p>
    <p>全部类型合计，原始观测 {sum("rows").toLocaleString()} 条，原队列 {sum("review")} 条，旧版回看另提示 {sum("previousReview")} 条，新版另提示 {sum("extraReview")} 条。</p>
   </div>
   <div>
    {["突刺","漂移","卡死"].map(kind=>{
      const group=actual.filter(e=>e.kind===kind),before=group.filter(e=>e.hit).length,after=group.filter(e=>e.combined).length;
      return <button className="region-bar" key={kind} aria-pressed={focus===kind} onClick={()=>focusOn(focus===kind?"":kind)}><b>{kind}</b>
       <span><i style={{width:ratio(before,group.length)}}/><i style={{width:ratio(after-before,group.length)}}/></span>
       <span>{before} → {after} / {group.length}</span></button>
    })}
    <div className="test-legend"><i/>原模型<i/>回看补检　{focus?"再次点击查看全部":"点击异常类型查看明细"}</div>
   </div>
  </div>
  <details><summary>漏检明细 · {events.length-found} 次</summary>
   {events.filter(e=>!e.combined).map(e=><div key={e.station+e.time}>{e.station}　{e.time} UTC　{e.kind} · {e.duration} 小时{e.amplitude?" · "+e.amplitude+"°C":""}</div>)}
   {found===events.length&&<p>本组模拟事件全部命中。</p>}
  </details>
  <details><summary>实验方法与逐条结果</summary>
   <p>每站每段安排 3 次变化，最初 48 小时不改动。突刺为单小时 ±5、7 或 9°C，卡死保持首值 10 小时，漂移持续 9、12 或 15 小时，累计 ±6°C 后恢复。缺测或未改变读数的 {planned.length-actual.length} 次不计入。</p>
   <p>同一方法在改动点新增至少一次提示才算命中。回看检查急升急降和偏移后的反转，比较 6、8、12、18 小时的变化，参考本站前几天同时段与近期波动幅度，附近测站同步跳变时跳过。需要后续读数，无法用于实时预警。模拟结果不代表真实故障准确率。</p>
   <p>注入后，未改动的观测中有 {sum("added")} 条新进入原模型复核队列，回看另提示 {sum("extraUntouched")} 条。真实观测没有逐条设备故障标签，不能据此计算误报率。</p>
   <a href={"data:application/json;charset=utf-8,"+encodeURIComponent(JSON.stringify({...results,windows},null,2))} download={area+"-模拟检出明细.json"}>下载本组实验记录</a>
  </details>
 </section>
}
