import {useEffect,useState} from "react";
import {api,download} from "./api";
type Metric={events_detected:number;events:number;recall:number;uninjected_flag_rate:number;recall_at_3pct_budget:number};
type Comparison={selection:{selected:string;weights:number[]};models:Record<string,{validation:Metric;evaluation:Metric}>;protocol:{limitation:string};fit_seconds:Record<string,number>};
const names:Record<string,string>={rf:"随机森林",extra_trees:"极端随机树",hist_gb:"直方图梯度提升",mlp:"多层神经网络",weighted:"加权融合",stacked:"二层融合"};
const percent=(n:number)=>(n*100).toFixed(2)+"%";
export default function ModelComparison(){
 const [metric,setMetric]=useState<"events"|"budget"|"flag">("events");
 const [data,setData]=useState<Comparison|null>(null),[error,setError]=useState("");
 useEffect(()=>{const c=new AbortController();api<Comparison>("model-comparison",undefined,c.signal).then(setData).catch(e=>{if(e.name!=="AbortError")setError(e.message)});return()=>c.abort()},[]);
 if(error)return <section className="panel"><h2>候选模型对照</h2><p>{error}</p></section>;
 if(!data?.models)return null;
 return <section className="panel"><div className="panel-heading"><h2>候选模型对照</h2><span className="tag">验证集选择：{names[data.selection.selected]}</span></div>
 <p>我们用 2023 至 2024 年的观测训练模型，2025 年确定组合方式和筛查阈值。下图用 2026 年的数据比较六种方案。</p>
 <div className="segmented">{(["events","budget","flag"] as const).map((key,i)=><button key={key} aria-pressed={metric===key} onClick={()=>setMetric(key)}>{["模拟事件检出","相同复核预算","未注入标记率"][i]}</button>)}</div>
 <div className="model-visual"><div className="model-visual-heading"><b>时间外评估</b><span>{metric==="events"?"检出 / 注入事件数":metric==="budget"?"3% 复核预算下的检出率":"未注入记录的标记比例"}</span></div>
 {Object.entries(data.models).map(([name,r])=>{
   const m=r.evaluation;
   const value=metric==="events"?m.events_detected/Math.max(1,m.events):metric==="budget"?m.recall_at_3pct_budget:m.uninjected_flag_rate;
   return <div className={name===data.selection.selected?"model-bar selected":"model-bar"} key={name}><span>{names[name]}</span><div><i style={{width:value*100+"%"}}/></div>
   <b>{metric==="events"?m.events_detected+" / "+m.events:percent(value)}</b></div>
 })}</div>
 <details className="model-measures"><summary>查看完整数值与复核量对照</summary>
 <div className="table-scroll"><table><thead><tr><th>方案</th><th>事件检出</th><th>改变点检出率</th><th>未注入标记率</th><th>相同 3% 复核量检出率</th></tr></thead><tbody>{Object.entries(data.models).map(([name,r])=><tr key={name}><th>{names[name]}{name===data.selection.selected ? " · 候选" : ""}</th><td>{r.evaluation.events_detected} / {r.evaluation.events}</td><td>{percent(r.evaluation.recall)}</td><td>{percent(r.evaluation.uninjected_flag_rate)}</td><td>{percent(r.evaluation.recall_at_3pct_budget)}</td></tr>)}</tbody></table></div>
 </details><p className="chart-note">测试时，我们在真实气象记录中加入了模拟异常。其余记录缺少设备巡检结论，所以无法据此计算误报率。团队此前看过 2026 年的观测资料，本次评估不属于盲测。</p>
 <details className="method-text"><summary>融合权重与评估口径</summary><p>加权融合的随机森林 / 极端随机树 / 梯度提升权重为 {data.selection.weights.map(percent).join(" / ")}，由 2025 年上半年验证数据选择。二层融合使用逻辑回归学习四个基础模型的输出，系数不是这组三项权重。神经网络为 128 / 64 / 32 单元的三层结构。</p><p>表中随机森林按相同新特征重新训练，用于公平比较；不是旧版完整检测流程。二层融合在工作区作为独立对照，尚未替代原模型和规则。分数不是实际故障概率。</p></details>
 <button onClick={()=>download(data,"气象智核_候选模型对比.json")}>导出实验结果</button>
 </section>
}
