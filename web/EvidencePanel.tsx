import { useMemo, useState } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceArea,
  ReferenceLine,
  Legend,
} from "recharts";
import type { Detail, Observation } from "./types";
import { number, time, toolNames } from "./api";
import DocumentPanel from "./DocumentPanel";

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
export function SeriesChart({
  observations,
  start,
  end,
  residual = false,
  onPoint,
}: {
  observations: Observation[];
  start?: string;
  end?: string;
  residual?: boolean;
  onPoint?: (row: Observation) => void;
}) {
  const rows = useMemo(() => {
    const sorted = [...observations].sort(
      (a, b) => Date.parse(a.time) - Date.parse(b.time),
    );
    return sorted.flatMap((r, i) => {
      const row = { ...r, timestamp: Date.parse(r.time) };
      return i && Date.parse(r.time) - Date.parse(sorted[i - 1].time) > 5400000
        ? [
            {
              ...row,
              timestamp: Date.parse(sorted[i - 1].time) + 1,
              temp_c: null,
              neighbor_temp_v2: null,
              neighbor_residual: null,
            },
            row,
          ]
        : [row];
    });
  }, [observations]);
  const stamps = rows.map((r) => r.timestamp);
  const min = stamps[0] || 0,
    max = stamps.at(-1) || 0;
  const step =
    Math.max(6, Math.ceil((max - min) / 3600000 / 5 / 6) * 6) * 3600000;
  const ticks: number[] = [];
  for (let t = Math.ceil(min / step) * step; t <= max; t += step) ticks.push(t);
  return (
    <div className={"chart " + (residual ? "residual" : "")}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={rows}
          syncId="observations"
          margin={{ top: 10, right: 12, left: -18, bottom: 0 }}
          onClick={(state) => {
            const index = Number(state?.activeTooltipIndex);
            if (Number.isInteger(index) && rows[index] && onPoint)
              onPoint(rows[index]);
          }}
        >
          <CartesianGrid stroke="#263c50" vertical={false} />
          <XAxis
            dataKey="timestamp"
            type="number"
            domain={["dataMin", "dataMax"]}
            ticks={ticks}
            tickFormatter={(v) => time(new Date(v).toISOString()).slice(5)}
            tick={{ fontSize: 10, fill: "#93a8ba" }}
            minTickGap={55}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#93a8ba" }}
            domain={["auto", "auto"]}
            unit="°"
          />
          <Tooltip
            labelFormatter={(v) =>
              time(new Date(Number(v)).toISOString()) + " UTC"
            }
            contentStyle={{
              background: "#142536",
              border: "1px solid #38536a",
              fontSize: 12,
              color: "#dce7f0",
            }}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          {start && end && (
            <ReferenceArea
              x1={Date.parse(start)}
              x2={Date.parse(end)}
              fill="#d3ad67"
              fillOpacity={0.1}
            />
          )}
          {residual ? (
            <>
              <ReferenceLine y={0} stroke="#8092a4" strokeDasharray="3 4" />
              <Line
                name="本站减邻站 °C"
                dataKey="neighbor_residual"
                stroke="#d3ad67"
                strokeWidth={1.8}
                dot={false}
                isAnimationActive={false}
                connectNulls={false}
              />
            </>
          ) : (
            <>
              <Line
                name="本站气温 °C"
                dataKey="temp_c"
                stroke="#69c5c2"
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
                connectNulls={false}
              />
              <Line
                name="邻站参考 °C"
                dataKey="neighbor_temp_v2"
                stroke="#91aac5"
                strokeWidth={1.6}
                dot={false}
                isAnimationActive={false}
                connectNulls={false}
              />
            </>
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
export default function EvidencePanel({
  detail,
  focus,
  onClear,
  digest,
  configured,
  onChanged,
}: {
  detail: Detail;
  focus: string | null;
  onClear: () => void;
  digest: string;
  configured: boolean;
  onChanged: () => void;
}) {
  const [tab, setTab] = useState("chart"),
    [point, setPoint] = useState<Observation | null>(null);
  const item = focus ? detail.report?.evidence[focus] : null,
    metrics = detail.diagnostics.computed_metrics;
  return (
    <section className="panel evidence-panel">
      <div className="panel-heading">
        <div>
          <h2>
            {detail.event.station} · {detail.event.title}
          </h2>
          <p className="range">
            {time(detail.event.start)} — {time(detail.event.end)} UTC
          </p>
        </div>
        <span className="tag">{detail.event.count} 条</span>
      </div>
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
      <div className="segmented" aria-label="观测视图">
        {[
          ["chart", "曲线对照"],
          ["rows", "原始观测"],
          ["attachments", "现场资料"],
          ["trend", "整段分析"],
        ].map(([id, label]) => (
          <button key={id} aria-pressed={tab === id} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>
      <DocumentPanel key={digest + detail.event.id} digest={digest} eventId={detail.event.id} configured={configured} onChanged={onChanged} open={tab==="attachments"} onOpen={()=>setTab("attachments")} onToggle={()=>setTab(tab==="attachments"?"chart":"attachments")} />
      {tab === "chart" ? (
        <>
          <div className="signal-ribbon" aria-label="本事件算法触发情况">{Object.entries(detail.diagnostics.algorithms || {}).map(([name,value])=><div key={name}>
            <span>{{trend:"持续偏移",hampel:"局部突刺",cusum:"累积偏差"}[name] || name}</span>
            <div className="signal-track"><i style={{width:`${Math.min(100,value.flagged_observations/Math.max(1,Number(metrics.event_observation_count)||0)*100)}%`}}/></div>
            <b>{value.flagged_observations}<small> 条触发</small></b>
          </div>)}</div>
          <p className="signal-scope">条形表示事件时段内全部观测的触发占比，各算法可重复触发。</p>
          <div className="chart-caption"><strong>本站与邻站温度</strong><span>看异常是否同步发生</span></div>
          <SeriesChart
            observations={detail.history}
            start={detail.event.start}
            end={detail.event.end}
            onPoint={setPoint}
          />
          <SeriesChart
            observations={detail.history}
            start={detail.event.start}
            end={detail.event.end}
            residual
            onPoint={setPoint}
          />
          <p className="chart-note">
            UTC · 阴影为事件时段 · 点击曲线查看读数 · 缺测和超过 90
            分钟的间隔断线
          </p>
          {point && (
            <div className="point-readout">
              {time(point.time)} UTC　本站 {number(point.temp_c)} °C　邻站{" "}
              {number(point.neighbor_temp_v2)} °C
            </div>
          )}
        </>
      ) : tab === "attachments" ? null : tab === "rows" ? (
        <ObservationTable rows={detail.observations} />
      ) : (
        <>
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
