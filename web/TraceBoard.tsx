import { useEffect, useRef, useState, useId } from "react";
import { ArrowRight, Lightbulb, Target } from "lucide-react";
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  ReferenceArea,
  ReferenceLine,
  Tooltip,
  ReferenceDot,
} from "recharts";
import type { Detail } from "./types";

type Obs = Detail["observations"][number];
const stamp = (t: string) => t.slice(5, 16).replace("T", " ");
const hour = (t: number) => new Date(t).toISOString().slice(11, 16);
const temp = (n?: number | null) => (n == null ? "—" : n.toFixed(1) + "°C");
const delta = (v: Obs) =>
  v.temp_c == null || v.neighbor_temp_v2 == null ? null : v.temp_c - v.neighbor_temp_v2;
const signed = (n: number | null) => (n == null ? "—" : (n > 0 ? "+" : "") + temp(n));
const scoreOf = (v: Obs) => v.model_probability?.toFixed(3) ?? "—";
export function StationBanner({ event: e }: { event: Detail["event"] }) {
  return (
    <div className="au-banner">
      <small>{e.title}</small>
      <h2>{e.station}</h2>
      <span>
        {stamp(e.start)}
        {e.end !== e.start &&
          " — " + (e.start.slice(0, 10) === e.end.slice(0, 10) ? e.end.slice(11, 16) : stamp(e.end))}{" "}
        UTC
      </span>
    </div>
  );
}
export function TraceBoard({
  detail: d,
  row,
  mark,
  pick,
  score,
}: {
  detail: Detail;
  row: number;
  mark: (n: number) => void;
  pick: (n: number) => void;
  score: boolean;
}) {
  const [bars, toggle] = useState(false),
    list = useRef<HTMLDivElement>(null),
    id = useId();
  const a = d.observations,
    e = d.event,
    chosen = a[row] ?? a[0];
  useEffect(() => {
    const el = list.current,
      item = el?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (
      el &&
      item &&
      (item.offsetTop < el.scrollTop || item.offsetTop + item.offsetHeight > el.scrollTop + el.clientHeight)
    )
      el.scrollTop = item.offsetTop - (el.clientHeight - item.offsetHeight) / 2;
  }, [row, score]);
  if (!chosen) return <p>事件暂无逐条读数。</p>;
  const gaps = a.map(delta),
    maxGap = Math.max(...gaps.map((x) => Math.abs(x ?? 0))),
    peak = gaps.findIndex((x) => x != null && Math.abs(x) === maxGap);
  const ranked = a
    .filter((x) => x.model_probability != null)
    .sort((x, y) => y.model_probability! - x.model_probability!);
  const rank = (r: Obs) => ranked.findIndex((x) => x.model_probability === r.model_probability) + 1;
  const top = a.indexOf(ranked[0]),
    target = score ? top : peak,
    diff = delta(chosen);
  const history = score || !d.history?.length ? a : d.history;
  const positions = new Map(a.map((x, i) => [Date.parse(x.time), i]));
  const samples = history
    .map((r) => ({
      t: Date.parse(r.time),
      value: score ? r.model_probability : r.temp_c,
      reference: r.neighbor_temp_v2,
    }))
    .sort((x, y) => x.t - y.t);
  const chart = samples.flatMap((p, i) =>
    !score && i && p.t - samples[i - 1].t > 5400000 ? [{ t: p.t - 1, value: null, reference: null }, p] : [p],
  );
  const color = score ? "var(--au-purple)" : "var(--au-accent)",
    at = Date.parse(chosen.time),
    val = score ? chosen.model_probability : chosen.temp_c;
  const ticks = samples.filter((_, i) => i % Math.ceil(samples.length / 8) === 0).map((p) => p.t);
  const rangemax = samples.at(-1)!.t,
    rangemin = samples[0].t;
  const nearest = (t: number) => {
    let index = 0,
      dist = Infinity;
    positions.forEach((i, x) => {
      if (Math.abs(t - x) < dist) {
        dist = Math.abs(t - x);
        index = i;
      }
    });
    mark(index);
  };
  const isBar = bars && score;
  const labels =
    score &&
    a.length <= 8 &&
    samples.every((p, i) => !i || (p.t - samples[i - 1].t) * 13 > rangemax - rangemin);
  return (
    <div className="aurora trace-board" data-score={score}>
      <div className="trace-main">
        <div className="au-row">
          <h2>
            {score ? "模型评分变化" : "本站与邻站气温"} <small>{score ? "0 – 1" : "°C"} / UTC</small>
          </h2>
          {score ? (
            <div className="au-toggle">
              {["折线", "柱形"].map((s, i) => (
                <button key={s} aria-pressed={!!i === bars} onClick={() => toggle(!!i)}>
                  {s}
                </button>
              ))}
            </div>
          ) : (
            <div className="trace-key">
              <i />
              本站气温
              <i />
              邻站参考
            </div>
          )}
        </div>
        <div className="trace-chart">
          <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
            <ComposedChart
              data={chart}
              margin={{ top: 24, right: 32, bottom: 0, left: 0 }}
              onClick={(p) => {
                if (p.activeLabel != null) nearest(Number(p.activeLabel));
              }}
            >
              <defs>
                <linearGradient id={id} x2="0" y2="1">
                  <stop stopColor={color} stopOpacity=".32" />
                  <stop offset="1" stopColor={color} stopOpacity=".01" />
                </linearGradient>
              </defs>
              <CartesianGrid vertical={false} stroke="var(--rule)" strokeDasharray="4 4" />
              <XAxis
                dataKey="t"
                type="number"
                domain={
                  rangemin === rangemax ? [rangemin - 3600000, rangemax + 3600000] : ["dataMin", "dataMax"]
                }
                ticks={ticks}
                padding={{ left: 16, right: 16 }}
                tickFormatter={(n) =>
                  rangemax - rangemin > 86400000 ? stamp(new Date(n).toISOString()) : hour(n)
                }
                tick={{ fontSize: 12, fill: "var(--dim)" }}
                tickLine={false}
                axisLine={false}
                minTickGap={13}
              />
              <YAxis
                domain={score ? [0, 1] : ["auto", "auto"]}
                tick={{ fontSize: 12, fill: "var(--dim)" }}
                width={49}
                axisLine={false}
                tickLine={false}
                tickFormatter={(v) => (score ? v : v + "°")}
              />
              <Tooltip
                labelFormatter={(t) => stamp(new Date(Number(t)).toISOString()) + " UTC"}
                formatter={(n) => (n == null ? "—" : score ? Number(n).toFixed(3) : temp(Number(n)))}
                contentStyle={{
                  background: "var(--surface)",
                  borderRadius: 12,
                  border: "1px solid var(--rule)",
                }}
                cursor={{ stroke: "var(--dim)", fill: "var(--rule)" }}
              />
              {!score && (
                <ReferenceArea
                  x1={Date.parse(e.start)}
                  x2={Date.parse(e.end)}
                  fill="var(--tone)"
                  fillOpacity={0.055}
                />
              )}
              {!score && (
                <Line
                  dataKey="reference"
                  name="邻站参考"
                  stroke="var(--au-purple)"
                  strokeDasharray="6 5"
                  strokeWidth={2.2}
                  isAnimationActive={false}
                  dot={false}
                />
              )}
              {isBar ? (
                <Bar
                  dataKey="value"
                  name="模型评分"
                  maxBarSize={28}
                  fill={color}
                  radius={[5, 5, 0, 0]}
                  animationDuration={360}
                  isAnimationActive={!matchMedia("(prefers-reduced-motion:reduce)").matches}
                />
              ) : (
                <Area
                  dataKey="value"
                  baseValue="dataMin"
                  name={score ? "模型评分" : "本站气温"}
                  stroke={color}
                  fill={`url(#${id})`}
                  strokeWidth={2.7}
                  isAnimationActive={false}
                  dot={(p) =>
                    positions.has(p.payload.t) && p.cy != null ? (
                      <circle
                        key={p.index}
                        cx={p.cx}
                        cy={p.cy}
                        stroke="var(--surface)"
                        fill={color}
                        strokeWidth={2}
                        r={4.5}
                      />
                    ) : (
                      <g key={p.index} />
                    )
                  }
                />
              )}
              {labels &&
                samples.map(
                  (p) =>
                    p.value != null &&
                    p.value < 0.9 && (
                      <ReferenceDot
                        key={p.t}
                        x={p.t}
                        y={p.value}
                        r={0}
                        label={{
                          value: p.value.toFixed(3),
                          position: "top",
                          fill: "var(--ink)",
                          className: "score-value",
                          fontSize: 12,
                          offset: 12,
                        }}
                      />
                    ),
                )}
              <ReferenceLine
                x={at}
                stroke="var(--dim)"
                strokeDasharray="4 4"
                label={{ value: hour(at), position: "top", fill: "var(--ink)", fontWeight: 600, fontSize: 13 }}
              />
              {val != null && (
                <ReferenceDot x={at} y={val} r={7} stroke="var(--surface)" strokeWidth={3} fill={color} />
              )}
              {!score && chosen.neighbor_temp_v2 != null && (
                <ReferenceDot
                  x={at}
                  y={chosen.neighbor_temp_v2}
                  r={5}
                  stroke="var(--surface)"
                  strokeWidth={2}
                  fill="var(--au-purple)"
                />
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="au-row">
          <h3>
            {score ? "逐条评分" : "事件记录"} <small>共 {a.length} 条</small>
          </h3>
          <button disabled={target < 0} onClick={() => mark(target)}>
            <Target size={16} />
            {target < 0 ? "暂无可比数据" : score ? "定位最高评分" : "定位最大温差"}
          </button>
        </div>
        <div className="trace-item trace-caption">
          {(score
            ? ["时间 (UTC)", "评分分布", "模型分数", "事件内排名"]
            : ["时间 (UTC)", "本站气温", "邻站参考", "温差方向", "温差"]
          ).map((t) => (
            <span key={t}>{t}</span>
          ))}
        </div>
        <div className="trace-list" ref={list}>
          {a.map((r, i) => {
            const n = gaps[i];
            return (
              <button key={i} className="trace-item" aria-pressed={chosen === r} onClick={() => mark(i)}>
                <span>{stamp(r.time)}</span>
                {score ? (
                  <>
                    <div className="score-track">
                      <i style={{ width: 100 * Math.max(0, Math.min(1, r.model_probability ?? 0)) + "%" }} />
                    </div>
                    <b>{scoreOf(r)}</b>
                    <span>{rank(r) ? rank(r) + " / " + ranked.length : "—"}</span>
                  </>
                ) : (
                  <>
                    <b>{temp(r.temp_c)}</b>
                    <span>{temp(r.neighbor_temp_v2)}</span>
                    <div className="delta-track">
                      {n != null && (
                        <i data-hot={n > 0} style={{ width: (Math.abs(n) * 48) / (maxGap || 1) + "%" }} />
                      )}
                    </div>
                    <b data-positive={n != null && n > 0}>{signed(n)}</b>
                  </>
                )}
              </button>
            );
          })}
        </div>
      </div>
      <aside className="trace-detail">
        <StationBanner event={e} />
        <div className="au-row">
          <h3>{score ? "所选评分" : "本站与邻站温差"}</h3>
          <small>{stamp(chosen.time)} UTC</small>
        </div>
        <div className="trace-number" data-positive={!score && diff != null && diff > 0}>
          {score ? scoreOf(chosen) : signed(diff)}
          <small>
            {score
              ? rank(chosen)
                ? "评分排名 " + rank(chosen) + " / " + ranked.length
                : "暂无分数"
              : diff == null
                ? "无有效配对"
                : Math.abs(diff) === maxGap
                  ? "温差最大"
                  : diff > 0
                    ? "高于邻站"
                    : diff < 0
                      ? "低于邻站"
                      : "与邻站一致"}
          </small>
        </div>
        <div className="trace-duo">
          {(score
            ? [
                ["事件最高分", ranked.length ? scoreOf(ranked[0]) : "—"],
                ["事件最低分", ranked.length ? scoreOf(ranked.at(-1)!) : "—"],
              ]
            : [
                ["本站气温", temp(chosen.temp_c)],
                ["邻站参考", temp(chosen.neighbor_temp_v2)],
              ]
          ).map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <b>{v}</b>
            </div>
          ))}
        </div>
        <div className="au-note">
          <h4>
            <Lightbulb size={17} />
            {score ? "如何理解评分" : "对照提示"}
          </h4>
          {score ? (
            <p>
              分数用于安排复核顺序，不代表设备故障概率。
              {d.fusion
                ? "融合对照中 " +
                  d.fusion.rows.filter((r) => r.fusion_candidate).length +
                  " 条达到阈值 " +
                  d.fusion.summary.threshold.toFixed(2) +
                  "。"
                : "本批暂无融合对照结果。"}
            </p>
          ) : (
            <p>
              {peak >= 0
                ? stamp(a[peak].time) + " 温差最大，达到 " + signed(gaps[peak]) + "。"
                : "缺少可配对的邻站气温。"}
              {top >= 0 && "模型在 " + stamp(a[top].time) + " 给出最高分 " + scoreOf(a[top]) + "。"}
            </p>
          )}
        </div>
        <div className="au-row">
          <button onClick={() => pick(score ? 0 : 4)}>{score ? "对照原始观测" : "查看模型评分"}</button>
          <button className="primary" onClick={() => pick(score ? 5 : 1)}>
            {score ? "图像与研判" : "规则检查"}
            <ArrowRight size={17} />
          </button>
        </div>
      </aside>
    </div>
  );
}
