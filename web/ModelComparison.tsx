import {useEffect,useState} from "react";
import {api,download} from "./api";
type Metric={events_detected:number;events:number;recall:number;uninjected_flag_rate:number;recall_at_3pct_budget:number};
type Comparison={selection:{selected:string;weights:number[]};models:Record<string,{validation:Metric;evaluation:Metric}>;protocol:{limitation:string};fit_seconds:Record<string,number>};
const names:Record<string,string>={rf:"随机森林",extra_trees:"极端随机树",hist_gb:"直方图梯度提升",mlp:"多层神经网络",weighted:"加权融合",stacked:"二层融合"};
const percent=(n:number)=>(n*100).toFixed(2)+"%";
export default function ModelComparison(){
 const [data,setData]=useState<Comparison|null>(null),[error,setError]=useState("");
 useEffect(()=>{const c=new AbortController();api<Comparison>("model-comparison",undefined,c.signal).then(setData).catch(e=>{if(e.name!=="AbortError")setError(e.message)});return()=>c.abort()},[]);
 if(error)return <section className="panel"><h2>候选模型对照</h2><p>{error}</p></section>;
 if(!data?.models)return null;
 return <section className="panel"><div className="panel-heading"><h2>候选模型对照</h2><span className="tag">验证集选择：{names[data.selection.selected]}</span></div>
 <p>2023—2024 年训练；2025 年上半年学习融合，后半年选择阈值和方案；以下展示固定后的 2026 年时间外评估。</p>
 <div className="model-visual"><div className="model-visual-heading"><b>模拟事件检出</b><span>检出 / 注入事件数</span></div>{Object.entries(data.models).map(([name,r])=><div className={name===data.selection.selected?"model-bar selected":"model-bar"} key={name}><span>{names[name]}</span><div><i style={{width:`${r.evaluation.events_detected/Math.max(1,r.evaluation.events)*100}%`}}/></div><b>{r.evaluation.events_detected}<small> / {r.evaluation.events}</small></b></div>)}</div>
 <details className="model-measures"><summary>查看完整数值与复核量对照</summary>
 <div className="table-scroll"><table><thead><tr><th>方案</th><th>事件检出</th><th>改变点检出率</th><th>未注入标记率</th><th>相同 3% 复核量检出率</th></tr></thead><tbody>{Object.entries(data.models).map(([name,r])=><tr key={name}><th>{names[name]}{name===data.selection.selected ? " · 候选" : ""}</th><td>{r.evaluation.events_detected} / {r.evaluation.events}</td><td>{percent(r.evaluation.recall)}</td><td>{percent(r.evaluation.uninjected_flag_rate)}</td><td>{percent(r.evaluation.recall_at_3pct_budget)}</td></tr>)}</tbody></table></div>
 </details><p className="chart-note">使用真实天气背景和人工注入标签。未注入记录没有设备正常真值，标记率不能直接称为误报率。2026 年背景曾被查看，不是未见盲测。</p>
 <details className="method-text"><summary>融合权重与评估口径</summary><p>加权融合的随机森林 / 极端随机树 / 梯度提升权重为 {data.selection.weights.map(percent).join(" / ")}，由 2025 年上半年验证数据选择。二层融合使用逻辑回归学习四个基础模型的输出，系数不是这组三项权重。神经网络为 128 / 64 / 32 单元的三层结构。</p><p>表中随机森林按相同新特征重新训练，用于公平比较；不是旧版完整检测流程。二层融合在工作区作为独立对照，尚未替代原模型和规则。分数不是实际故障概率。</p></details>
 <button onClick={()=>download(data,"气象智核_候选模型对比.json")}>导出实验结果</button>
 </section>
}
