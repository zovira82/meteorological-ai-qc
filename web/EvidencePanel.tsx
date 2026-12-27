import { useLayoutEffect, useRef } from "react";
import { useMemo, useState } from "react";
import {facts,useEventCursor} from "./CaseFacts";
import ObservationPlot from "./ObservationPlot";
import type { Detail, Observation } from "./types";
import { number, time, toolNames } from "./api";
import { ChevronLeft,ChevronRight,Sparkles,ArrowRight,Images,Crosshair } from "lucide-react";

export function ObservationTable({ rows }: { rows: Observation[] }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>时间 UTC</th>
            <th>站点</th>
            <th>气温 °C</th>
            <th>邻站参考 °C</th>
            <th>温差 °C</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.row_id || r.time + i}>
              <td>{time(r.time)}</td>
              <td>{r.station_id || "本站"}</td>
              <td>{number(r.temp_c)}</td>
              <td>{number(r.neighbor_temp_v2)}</td>
              <td>{number(r.neighbor_residual)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export default function EvidencePanel({
  jump, onArrive, onRead, pin,
  active,
  detail,
  focus,
  onClear,
  digest,
  configured,
  onChanged,
  onDocuments, onStage, running,
}: {
  active: boolean;
  detail: Detail;
  focus: string | null;
  onClear: () => void;
  digest: string;
  configured: boolean;
  onChanged: () => void;
  onDocuments: () => void; onStage:(stage:string)=>void; running:boolean;
  pin: {time:string} | null;
  jump: {id:string} | null;
  onArrive: () => void;
  onRead: (v:Observation|undefined)=>void;
}) {
  const [tab, setTab] = useState("chart"),
    [point, setPoint] = useState<Observation | null>(null);
  const [scope,setScope]=useState("day");
  const {event,history}=detail;
  const interval = useMemo(()=>history.filter(p=>p.time>=event.start && p.time<=event.end),[history,event]);
  const {peak,target}=useMemo(()=>facts(detail),[detail]);
  const {lockedTime,lock}=useEventCursor();
  const range=useMemo(()=>{
    if(scope==="all")return history;
    if(scope==="event")return interval;
    const day=history.filter(r=>r.time.slice(0,10)>=event.start.slice(0,10));
    return day.length>1?day:history;
  },[history,event,interval,scope]);
  const fixed=lockedTime && range.find(p=>p.time===lockedTime);
  const locked=!!fixed;
  const cursor = fixed || range.find(p=>p.time===point?.time) || range.find(p=>p.time===peak?.time) || range[0];
  useLayoutEffect(()=>onRead(cursor),[cursor,onRead]);
  useLayoutEffect(()=>{
    if(!pin)return;
    const match=history.find(row=>row.time===pin.time);
    if(match){setTab("chart");setScope("all");setPoint(match);lock(match.time)}
  },[pin]);
  const panel = useRef<HTMLElement>(null);
  useLayoutEffect(()=>{
    if(!jump || !panel.current) return;
    panel.current.scrollTop=0;
    onArrive();
  },[jump,onArrive]);
  const item = focus ? detail.report?.evidence[focus] : null,
    metrics = detail.diagnostics.computed_metrics;
  const index=cursor?range.indexOf(cursor):-1;
  const seek=(i:number,pin=true)=>{
    const row=range[Math.max(0,Math.min(i,range.length-1))];
    setPoint(row);
    if(pin)lock(row.time);
  };
  const analysis=detail.report?.result;
  const note=detail.documents_changed?"资料已更新，请重新调查。":running?"正在调查事件和邻站记录。":
    peak?.neighbor_residual!=null?time(peak.time).slice(11)+" 本站"+(peak.neighbor_residual===0?"与邻站气温一致":"比邻站"+(peak.neighbor_residual>0?"高 ":"低 ")+Math.abs(peak.neighbor_residual).toFixed(1)+" °C")+"。":"事件期间缺少可比的邻站气温。";

  return (
    <section ref={panel} inert={!active} className="panel evidence-panel">

      <section className="readout">
       <div className="readout-top">
        <div className="line-key">{tab==="chart"?<><span>本站气温</span><span>邻站参考</span></>:tab==="diff"?<span>本站减邻站</span>:tab==="rows"?event.count+" 条事件观测":event.title}</div>
        <div className="readout-modes" aria-label="观测视图">
         {[["chart","气温"],["diff","温差"],["rows","原始记录"],["trend","整段分析"]].map(([id,label])=>
           <button key={id} aria-pressed={tab===id} onClick={()=>setTab(id)}>{label}</button>)}
        </div>
       </div>
       {tab==="chart"||tab==="diff"?cursor?<><ObservationPlot rows={range} index={index} difference={tab==="diff"} select={seek} locked={locked}/>
        <div className="readout-foot">
          <div><button aria-label="上一条观测" disabled={index<=0} onClick={()=>seek(index-1)}><ChevronLeft size={17}/></button>
           <time>{time(cursor.time).slice(range[0].time.slice(0,10)===range[range.length-1].time.slice(0,10)?11:5)} UTC</time>
           <button aria-label="下一条观测" disabled={index+1>=range.length} onClick={()=>seek(index+1)}><ChevronRight size={17}/></button></div>
          <div>{locked&&<button onClick={()=>{setPoint(cursor);lock()}}>解除定位</button>}
           <select aria-label="曲线时段" value={scope} onChange={e=>{setScope(e.target.value);lock()}}>
             <option value="day">事件当日</option><option value="event" disabled={!interval.length}>事件时段</option><option value="all">含前 24 小时</option>
           </select>
           {target&&<button aria-pressed={target.time===cursor.time} onClick={()=>lock(target.time)}>代表时刻 {time(target.time).slice(11)}</button>}
           <button disabled={!peak} aria-pressed={peak?.time===cursor.time} onClick={()=>peak&&lock(peak.time)}><Crosshair size={16}/>最大偏差 {peak&&time(peak.time).slice(11)}</button>
          </div>
        </div></>:<p>暂无可用观测</p>:tab==="rows"?<ObservationTable rows={detail.observations}/>:(<>
      <div className="facts">
        <div>
          <small>气温范围</small>
          <b>
            {number(detail.metrics.temp_min_c)} 至{" "}
            {number(detail.metrics.temp_max_c)} °C
          </b>
        </div>
        <div>
          <small>事件跨度</small>
          <b>{number(detail.metrics.span_hours)} 小时</b>
        </div>
        <div>
          <small>残差偏移 / 事前基线</small>
          <b>{number(metrics.residual_shift_c)} °C</b>
        </div>
      </div>
          <div className="diagnostic-grid">
            {[
              ["事前有效配对", "baseline_count", "条"],
              ["事件有效配对", "event_valid_pairs", "条"],
              ["事前残差中位数", "baseline_residual_median_c", "°C"],
              ["事件残差中位数", "event_residual_median_c", "°C"],
              ["残差趋势", "residual_slope_c_per_hour", "°C/h"],
              ["可用邻站", "neighbor_station_count", "个"],
            ].map(([label, key, unit]) => (
              <div key={key}>
                <small>{label}</small>
                <b>
                  {number(metrics[key])} {unit}
                </b>
              </div>
            ))}
          </div>
          {detail.diagnostics.limitations.map((x, i) => (
            <p className="chart-note" key={i}>
              {x}
            </p>
          ))}
          <h3>补充算法证据</h3>
          <div className="signal-ribbon" aria-label="本事件算法触发情况">{Object.entries(detail.diagnostics.algorithms || {}).map(([name,value])=><div key={name}>
            <span>{{trend:"持续偏移",hampel:"局部突刺",cusum:"累积偏差"}[name] || name}</span>
            <div className="signal-track"><i style={{width:`${Math.min(100,value.flagged_observations/Math.max(1,Number(metrics.event_observation_count)||0)*100)}%`}}/></div>
            <b>{value.flagged_observations}<small> 条触发</small></b>
          </div>)}</div>
          <p className="signal-scope">条形表示事件时段内全部观测的触发占比，各算法可重复触发。</p>

          <div className="diagnostic-grid">
            {Object.entries(detail.diagnostics.algorithms || {}).map(
              ([name, value]) => (
                <div key={name}>
                  <small>
                    {
                      (
                        {
                          trend: "残差持续性",
                          hampel: "稳健突刺筛查",
                          cusum: "双向累积偏差",
                        } as Record<string, string>
                      )[name]
                    }
                  </small>
                  <b>{value.flagged_observations} 条触发</b>
                  <small>最高分 {number(value.max_score)}</small>
                </div>
              ),
            )}
          </div>
          <p className="chart-note">
            各算法分别检查，同一条可能重复触发。分数不是故障概率。
          </p>
          <h3>事件期间各邻站原始观测</h3>
          <ObservationTable rows={detail.diagnostics.neighbor_observations} />
          {detail.diagnostics.sampled && (
            <p>邻站表已按站点抽样，保留首末点。</p>
          )}
        </>
      )}
      </section>
      <section className="case-action">
        <button className="report-link" onClick={()=>onStage("ai")}>
          <span><Sparkles size={22}/></span>
          <div><b>{running?"AI 调查中":analysis?"AI 研判 · "+analysis.conclusion:"打开 AI 研判"} <ChevronRight size={16}/></b>
          <p>{note}</p></div>
        </button>
        <div><button onClick={onDocuments}><Images size={17}/>资料{detail.pending_documents?" · "+detail.pending_documents+" 待核对":""}</button>
        <button className="primary" onClick={()=>onStage("review")}>{detail.reviews.length?"查看复核":"开始复核"}<ArrowRight size={17}/></button></div>
      </section>

      {detail.fusion && <details className="method-text"><summary>融合模型对照 · 本事件 {detail.fusion.rows.filter(r => r.fusion_candidate).length} 条触发</summary>
        <p className="chart-note">二层融合阈值 {detail.fusion.summary.threshold.toFixed(2)}。与旧模型分数口径不同，均不是已校准故障概率；本次对照不更改事件队列。</p>
        <div className="table-scroll"><table><thead><tr><th>UTC 时间</th><th>原模型分数</th><th>融合分数</th><th>融合线索</th></tr></thead><tbody>{detail.fusion.rows.map(r => <tr key={r.time}><td>{time(r.time)}</td><td>{r.model_probability.toFixed(3)}</td><td>{r.fusion_score.toFixed(3)}</td><td>{r.fusion_candidate ? "待核查" : "未触发"}</td></tr>)}</tbody></table></div>
      </details>}
      {item && (
        <div className="evidence-focus" aria-live="polite">
          <div className="panel-heading">
            <h3>
              {focus} · {toolNames[item.tool] || item.tool}
            </h3>
            <button onClick={onClear}>关闭证据</button>
          </div>
          <p>本次报告保存的实际取证结果，可与原始观测交叉核对。</p>
          <pre>{JSON.stringify(item.result, null, 2)}</pre>
        </div>
      )}
    </section>
  );
}
