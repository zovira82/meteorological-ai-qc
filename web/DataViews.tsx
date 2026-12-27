import {checks} from "./visionChecks";
import {CasePath} from "./CasePath";
import TestMatrix from "./TestMatrix";
import RegionalValidation from "./RegionalValidation";
import type { ScopeProps } from "./WorkspaceTools";
import { useEffect, useState } from "react";
import type { Dataset } from "./types";
import { api, number, download } from "./api";
import Analytics from "./Analytics";
import ModelComparison from "./ModelComparison";
import WorkflowDiagram from "./WorkflowDiagram";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
type Method = {
  id: string;
  title: string;
  text: string;
  url?: string;
  source: string;
  section?: string;
  text_sha256?: string;
};
type Metric = {
  changed_detected: number;
  changed_points: number;
  synthetic_unchanged_flags: number;
  first_detection_hours: number | null;
};
type Evaluation = {
  scope?: string;
  cases?: {
    case: string;rows:number;
    methods: Record<string, Metric>;
    equal_review_budget: number;
    at_equal_budget: Record<string, Metric>;
  }[];
  live_ai?: {
    scope: string;
    runs: {
      case: string;
      mode: string;
      state: string;
      seconds: number | null;
      numeric_checks: number;
    }[];
  };
};
export default function DataViews({
  route,
  data,
  selected, demo, onFull,
  locked,
  onOpenEvent, scope, updateScope,
}: ScopeProps & {
  route: string;
  data: Dataset | null;
  selected:string;demo:()=>void;onFull: () => void;
  locked: boolean;
  onOpenEvent: (id: string, ids?:string[],stage?:string) => void;
}) {
  const [term,setTerm]=useState("");
  const [validationView,selectValidation]=useState("region");
  const [methods, setMethods] = useState<Method[]>([]),
    [methodTab, setMethodTab] = useState(()=>new URLSearchParams(location.search).get("section")==="regions"?"evaluation":"guide"),
    [evaluation, setEvaluation] = useState<Evaluation | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    const c = new AbortController();
    setError("");
    if (route === "methods") {
      Promise.all([
        api<{ methods: Method[] }>("methods", undefined, c.signal),
        api<Evaluation>("evaluation", undefined, c.signal),
      ])
        .then(([m, e]) => {
          setMethods(m.methods);
          setEvaluation(e);
        })
        .catch((e) => {
          if (e.name !== "AbortError") setError(e.message);
        });
    }
    return () => c.abort();
  }, [route, data?.digest, data?.trend_scan]);
  if (error) return <div className="error">{error}</div>;
  if (route === "methods")
    return (
      <>
        <div className="method-navigation" aria-label="方法与验证分类">{[["guide","事件回溯"],["models","模型对比"],["evaluation","分区与 AI 验证"],["sources","数据与方法来源"]].map(([id,title])=><button key={id} aria-pressed={methodTab===id} onClick={()=>setMethodTab(id)}>{title}</button>)}</div>
        {methodTab==="guide"&&<CasePath data={data} selected={selected} open={onOpenEvent} demo={demo} locked={locked}/>}
        {methodTab==="models"&&evaluation?.cases?.length?<TestMatrix cases={evaluation.cases}/>:null}
        {methodTab==="models" && <ModelComparison />}
        {methodTab==="guide" && <details className="panel guide-tools"><summary>示例数据、导入模板与判读方法</summary><section className="materials">
          <details><summary>四站冬季案例与判读方法</summary><WorkflowDiagram/></details>
          <details className="method-explanation"><summary>这段记录是怎样筛出来的？</summary>
            <p>四站示例收录了 2023 年 12 月 18 日至 22 日的 471 条观测。初筛沿用当时保存的模型结果。打开智能质检，选择补充筛查，才会在这批数据上重新计算温差。</p>
            <p>Hampel 检验用于找出突然偏离附近读数的点。双向 CUSUM 会把连续偏高或偏低的部分累加起来，帮助发现不太显眼的漂移。复核时还要看温差持续了多久。</p>
            <p>AI 可以调取原始记录、同一时段的邻站读数和已核对的现场资料。复核人决定如何处理，并单独保存结论。这个案例缺少设备日志，无法确认故障。</p>
          </details>
          <div className="example-actions"><span>四站冬季观测 · 471 条</span>
          <div className="page-actions">
            <a className="button" href="/api/demo-observations">
              下载示例观测
            </a>
            <a className="button" href="/api/template">
              下载 CSV 模板
            </a>
            <button disabled={locked} onClick={onFull}>
              读取完整历史归档
            </button>
          </div>
          </div>
          <details><summary>怎样导入自己的数据？</summary>
            <p>下载 CSV 模板，填好站号 station_id 和带时区的时间 time。气温 temp_c、露点 dewpoint_c 用摄氏度，风速 wind_ms 用米每秒。缺测项留空，文件最大 20 MB。</p>
            <p>导入后，网页会用现有模型筛查。分数反映需要关注的程度，不能直接当作故障概率。保存复核结果不会改写原始读数，也不会自动训练模型。</p>
            <p>复核草稿保存在当前浏览器，保存结论后清除。密钥可加密保存在本机。停止 AI 调查时，已经发出的请求需要等它返回。</p>
          </details>
        </section></details>}
        {methodTab==="evaluation" && <>
          <div className="validation-picker" aria-label="选择验证内容">
            {[["region","分区检出率"],["vision","图像与报告核对"],["tests","补充筛查与 AI 测试"]].map(([key,name])=>
              <button key={key} aria-pressed={validationView===key} onClick={()=>selectValidation(key)}>{name}</button>)}
          </div>
          {validationView==="region" && <RegionalValidation/>}
          {validationView==="vision" && <VisionChecks/>}
        </>}
        {methodTab==="evaluation" && validationView==="tests" && <section className="panel materials">
          <h2>补充筛查与 AI 测试</h2>
          <p>我们在观测序列中加入突刺、漂移和卡死等变化，对比补充筛查前后各找到了多少处。真实设备是否出过故障，还需要巡检记录来证实。</p>
          {evaluation ? (
            <>
              <p className="muted">{evaluation.scope}</p>
              <div className="evaluation-visual">
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart
                    data={evaluation.cases
                      ?.filter((c) => c.methods.frozen_model.changed_points > 0)
                      .map((c) => ({
                        name:
                          (
                            {
                              drift_up: "向上漂移",
                              drift_down: "向下漂移",
                              spike: "孤立突刺",
                              stuck: "读数卡死",
                            } as Record<string, string>
                          )[c.case] || c.case,
                        original: c.methods.frozen_model.changed_detected,
                        combined:
                          c.methods.model_plus_residual.changed_detected,
                        total: c.methods.frozen_model.changed_points,
                      }))}
                    margin={{ left: -12, right: 20 }}
                  >
                    <CartesianGrid stroke="var(--rule)" vertical={false} />
                    <XAxis
                      dataKey="name"
                      tick={{ fill: "var(--dim)", fontSize: 12 }}
                    />
                    <YAxis tick={{ fill: "var(--dim)", fontSize: 12 }} />
                    <Tooltip
                      contentStyle={{
                        background: "var(--surface)",
                        border: "1px solid #d7e3de",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar
                      dataKey="original"
                      name="原模型检出点"
                      fill="#759bd3"
                      radius={[3, 3, 0, 0]}
                      isAnimationActive={false}
                    />
                    <Bar
                      dataKey="combined"
                      name="补充后检出点"
                      fill="#79bcfa"
                      radius={[3, 3, 0, 0]}
                      isAnimationActive={false}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <p className="chart-note">
                柱高表示找出的模拟异常点数。下表同时列出了有多少未改动的记录被标记。
              </p>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>合成场景</th>
                      <th>原模型检出 / 改变点</th>
                      <th>补充后检出 / 改变点</th>
                      <th>未改变点标记：原 / 补充</th>
                    </tr>
                  </thead>
                  <tbody>
                    {evaluation.cases?.map((c) => (
                      <tr key={c.case}>
                        <td>
                          {
                            (
                              {
                                normal: "正常变化",
                                regional_warming: "区域同步升温",
                                drift_up: "向上漂移",
                                drift_down: "向下漂移",
                                spike: "孤立突刺",
                                stuck: "读数卡死",
                              } as Record<string, string>
                            )[c.case]
                          }
                        </td>
                        <td>
                          {c.methods.frozen_model.changed_detected} /{" "}
                          {c.methods.frozen_model.changed_points}
                        </td>
                        <td>
                          {c.methods.model_plus_residual.changed_detected} /{" "}
                          {c.methods.model_plus_residual.changed_points}
                        </td>
                        <td>
                          {c.methods.frozen_model.synthetic_unchanged_flags} /{" "}
                          {
                            c.methods.model_plus_residual
                              .synthetic_unchanged_flags
                          }
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <details>
                <summary>相同复核预算下的比较</summary>
                <p>
                  每个场景固定选择 3%
                  的观测点。该比较与实际阈值触发不同；正常场景仍会选满预算，因此不能把此项当作阈值误报率。
                </p>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>场景</th>
                        <th>预算</th>
                        <th>原模型命中</th>
                        <th>组合排序命中</th>
                      </tr>
                    </thead>
                    <tbody>
                      {evaluation.cases?.map((c) => (
                        <tr key={c.case}>
                          <td>{c.case}</td>
                          <td>{c.equal_review_budget}</td>
                          <td>
                            {c.at_equal_budget.frozen_model.changed_detected}
                          </td>
                          <td>
                            {
                              c.at_equal_budget.model_plus_residual
                                .changed_detected
                            }
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
              {evaluation.live_ai && (
                <>
                  <h3>真实模型运行记录</h3>
                  <p>{evaluation.live_ai.scope}</p>
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>事件</th>
                          <th>方式</th>
                          <th>状态</th>
                          <th>耗时</th>
                          <th>数值核验</th>
                        </tr>
                      </thead>
                      <tbody>
                        {evaluation.live_ai.runs.map((r, i) => (
                          <tr key={i}>
                            <td>{r.case}</td>
                            <td>
                              {r.mode === "tool_agent"
                                ? "工具调查"
                                : "固定证据"}
                            </td>
                            <td>{r.state === "done" ? "完成" : "未完成"}</td>
                            <td>{number(r.seconds)} 秒</td>
                            <td>{r.numeric_checks} 项</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
              <button
                onClick={() => download(evaluation, "气象智核_评估结果.json")}
              >
                下载完整评估记录
              </button>
            </>
          ) : (
            <p>加载评估记录…</p>
          )}
        </section>}
        {methodTab==="sources" && <section className="panel">
          <h2>观测资料</h2>
          <p>京津冀四站采用 2023 年 1 月至 2026 年 9 月的 NOAA GHCNh 和 METAR 历史归档。其他区域的中国站点采用 <a href="https://mesonet.agron.iastate.edu/request/download.phtml" target="_blank" rel="noreferrer">爱荷华州立大学 IEM 机场观测归档</a>，时段为 2023 年 1 月至 2026 年 9 月。</p>
          <p>各站按 UTC 小时分组，每小时取首条有气温的例行报告，缺测不补值。下载的 CSV 中，time 为小时起点，available_at 为记录时间。区域分组用于展示。空间支持仅选取相距不超过 150 公里、海拔相差不超过 400 米的合格站点。各区的模拟事件检出数见“测试结果”。</p>
          <p>回看筛查参考 <a href="https://arxiv.org/abs/1210.7191">HadISD 的突刺检查</a>和 <a href="https://asr.copernicus.org/articles/17/153/2020/">TITAN 的空间一致性检查</a>。本页采用小时序列与临近站点进行对照，阈值由本项目设定。</p>
          <p>站网地形取自 <a href="https://registry.opendata.aws/terrain-tiles/">Mapzen Terrain Tiles</a>（<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">数据署名</a>），包括 USGS SRTM、GMTED2010 和 NOAA ETOPO1。</p>
          <h2>质检依据</h2>
          <p className="muted">
            这里列出质检用到的方法和出处。引用规范时，请以链接中的原文为准。
          </p>
          <input aria-label="搜索参考资料" placeholder="按方法、关键词或来源查找" type="search" value={term} onChange={e=>setTerm(e.target.value)}/>
          <div className="method-grid">
            {methods.filter(m=>[m.title,m.id,m.text,m.source].join(" ").toLowerCase().includes(term.trim().toLowerCase())).map((m) => (
              <article key={m.id}>
                <span className="tag">{m.id}</span>
                <h3>{m.title}</h3>
                <details className="method-text">
                  <summary>阅读方法摘要</summary>
                  <p>{m.text}</p>
                </details>
                <small>
                  {m.source} / {m.section}
                </small>
                {m.url && (
                  <a href={m.url} target="_blank" rel="noreferrer">
                    查看来源
                  </a>
                )}
              </article>
            ))}
          </div>
        </section>}
      </>
    );
  if (!data)
    return (
      <section className="panel empty">
        请先通过“体验示例”或“导入 CSV”载入观测。
      </section>
    );
  return (
    <Analytics
      key={data.digest}
      data={data}
      mode={route} scope={scope} updateScope={updateScope}
      onOpenEvent={onOpenEvent}
    />
  );
}

function VisionChecks(){
  const [active,setActive]=useState(0)
  const run=checks[active]
  return <section className="panel vision-check">
    <div className="path-heading">
      <h2>图像与报告核对</h2>
      <div className="switch-station">{checks.map((item,i)=><button key={item.title} aria-pressed={i===active} onClick={()=>setActive(i)}>{item.title}</button>)}</div>
    </div>
    <div className="check-summary" key={run.title} aria-live="polite">
      <div><small>{run.kind}</small><h3>{run.status}</h3><span>{run.result}</span></div>
      <article><p>{run.detail}</p><p>{run.note}</p></article>
    </div>
    <small>三次独立的功能测试，使用模拟资料，未测算真实故障识别率。记录见 docs/{run.source}</small>
  </section>
}
