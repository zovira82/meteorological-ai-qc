import { useEffect, useState } from "react";
import type { Dataset, Observation } from "./types";
import { api, number, download } from "./api";
import { SeriesChart, ObservationTable } from "./EvidencePanel";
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
    case: string;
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
type Stats = {
  stations: {
    station: string;
    rows: number;
    flagged: number;
    temperature_complete: number;
    min_c: number | null;
    max_c: number | null;
  }[];
  daily: { day: string; count: number }[];
  lanes: Record<string, number>;
  rows: number;
};
export default function DataViews({
  route,
  data,
  onFull,
  locked,
}: {
  route: string;
  data: Dataset | null;
  onFull: () => void;
  locked: boolean;
}) {
  const [methods, setMethods] = useState<Method[]>([]),
    [evaluation, setEvaluation] = useState<Evaluation | null>(null),
    [series, setSeries] = useState<Record<string, Observation[]>>({}),
    [stats, setStats] = useState<Stats | null>(null),
    [error, setError] = useState(""),
    [station, setStation] = useState("all");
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
    } else if (data && route === "stations") {
      Promise.all(
        data.stations.map(
          async (s) =>
            [
              s.id,
              await api<Observation[]>(
                "series?station=" + encodeURIComponent(s.id),
                undefined,
                c.signal,
              ),
            ] as const,
        ),
      )
        .then((x) => setSeries(Object.fromEntries(x)))
        .catch((e) => {
          if (e.name !== "AbortError") setError(e.message);
        });
    } else if (data && route === "stats") {
      api<Stats>("statistics", undefined, c.signal)
        .then(setStats)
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
        <section className="panel materials">
          <h2>方法、数据与验证</h2>
          <p>
            冻结模型负责初步筛查，补充筛查使用残差持续性、Hampel 稳健筛查和双向
            CUSUM 累积偏差。AI
            使用整段事件、原始观测、时间窗口、邻站和可溯源资料进行调查，人工负责核对和保存结论。
          </p>
          <p>
            四站示例覆盖 2023-12-18 至 12-22，共 471
            条真实历史观测。初始检测结果来自已保存的历史计算；点击补充筛查才执行本版残差算法。历史疑点没有经过设备日志确认。
          </p>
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
          <details>
            <summary>导入与使用指南</summary>
            <p>
              CSV 包含 station_id、time；时间带时区。气温 temp_c、露点
              dewpoint_c、风速 wind_ms
              使用摄氏度和米每秒；缺测留空。上传后冻结模型即时检测。最多 20
              MB，具体字段验证以接口返回为准。
            </p>
            <p>
              模型连接可加密记住在本机，密钥不会回显。AI
              调查可停止，当前请求返回后停止处理。复核草稿在本机浏览器持久保存，保存回执后清除该草稿。
            </p>
            <p>
              事件分组不是故障真值；风险分数不是校准概率。人工反馈不会自动训练或改写检测模型。
            </p>
          </details>
        </section>
        <section className="panel materials">
          <h2>可复现的当前评估</h2>
          <p>
            以下为脚本实际输出。合成故障用于检验算法行为，不能当作真实故障准确率；无人工标签时不报告真实误报率。API
            模型效果与本地程序测试分开记录。
          </p>
          {evaluation ? (
            <>
              <p className="muted">{evaluation.scope}</p>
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
        </section>
        <section className="panel">
          <h2>检索资料</h2>
          <p className="muted">
            小规模资料摘要与项目方法卡。外部链接可查来源，摘要不是原文规范条款。
          </p>
          <div className="method-grid">
            {methods.map((m) => (
              <article key={m.id}>
                <span className="tag">{m.id}</span>
                <h3>{m.title}</h3>
                <p>{m.text}</p>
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
        </section>
      </>
    );
  if (!data)
    return (
      <section className="panel empty">
        请先通过“体验示例”或“导入 CSV”载入观测。
      </section>
    );
  if (route === "stations")
    return (
      <>
        <section className="panel materials">
          <div className="panel-heading">
            <h2>多站气温与邻站参考</h2>
            <select
              aria-label="筛选站点"
              value={station}
              onChange={(e) => setStation(e.target.value)}
            >
              <option value="all">全部站点</option>
              {data.stations.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>
          <p className="muted">
            统一 UTC；各站最多显示最近 720
            条。可同时对照本站与邻站参考，缺测保持断线。
          </p>
        </section>
        <div className="station-grid">
          {data.stations
            .filter((s) => station === "all" || s.id === station)
            .map((s) => (
              <section className="panel" key={s.id}>
                <h2>{s.name}</h2>
                <SeriesChart observations={series[s.id] || []} />
                <details>
                  <summary>查看对应读数</summary>
                  <ObservationTable rows={series[s.id] || []} />
                </details>
              </section>
            ))}
        </div>
      </>
    );
  if (!stats) return <div className="loading">正在汇总观测…</div>;
  return (
    <>
      <section className="panel">
        <h2>当前资料完整性与筛查结果</h2>
        <p className="muted">
          共 {number(stats.rows)} 条；标记表示需要检查，不代表已确认错误。
        </p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>站点</th>
                <th>观测数</th>
                <th>标记数</th>
                <th>气温完整率</th>
                <th>气温范围 °C</th>
              </tr>
            </thead>
            <tbody>
              {stats.stations.map((s) => (
                <tr key={s.station}>
                  <td>{s.station}</td>
                  <td>{number(s.rows)}</td>
                  <td>{number(s.flagged)}</td>
                  <td>{s.temperature_complete}%</td>
                  <td>
                    {number(s.min_c)} 至 {number(s.max_c)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel materials">
        <h2>标记观测的日期分布</h2>
        <div className="daily-bars">
          {stats.daily.map((d) => (
            <div key={d.day}>
              <span>{d.day}</span>
              <meter
                min={0}
                max={Math.max(...stats.daily.map((x) => x.count), 1)}
                value={d.count}
              />
              <b>{d.count}</b>
            </div>
          ))}
        </div>
        <p className="chart-note">
          此处为观测条数，不是事件数；缺少日期表示当天没有标记记录。
        </p>
      </section>
    </>
  );
}
