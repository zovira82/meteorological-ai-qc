import { memo } from "react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  BarChart,
  Bar,
  ScatterChart,
  Scatter,
  Brush,
  ReferenceLine,
  ComposedChart,
  Area,
  LabelList,
} from "recharts";
import {
  Activity,
  CalendarDays,
  ChartScatter,
  Layers3,
  Thermometer,
  MapPin,
} from "lucide-react";
import { api, number, download } from "./api";
import type { Dataset } from "./types";

export const colors = ["#66c9bf", "#7da9ee", "#d9b37e", "#b59fe8", "#e88f9b"];
function stationColor(id: string) {
  const known: Record<string, string> = {
    CHI0000ZBAD: colors[0],
    CHI0000ZBSJ: colors[1],
    CHI0000ZBTJ: colors[2],
    METAR_ZBAA: colors[3],
  };
  return (
    known[id] ||
    colors[[...id].reduce((a, c) => a + c.charCodeAt(0), 0) % colors.length]
  );
}
function mix(a: number[], b: number[], t: number) {
  return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * Math.max(0, Math.min(1, t)))).join(",")})`;
}
const lanes: Record<string, string> = {
  retain: "常规保留",
  candidate: "极端候选",
  review: "疑似异常",
  hard: "硬约束",
};
const laneColors: Record<string, string> = {
  retain: "#6399ce",
  candidate: "#b39be1",
  review: "#e3b375",
  hard: "#ef8b99",
};
type Station = {
  id: string;
  name: string;
  rows: number;
  flagged: number;
  min: number | null;
  max: number | null;
  mean: number | null;
  q1: number | null;
  median: number | null;
  q3: number | null;
  latitude: number | null;
  longitude: number | null;
  [k: string]: string | number | null;
};
export type VisualData = {
  rows: number;
  flagged: number;
  days: number;
  start: string;
  end: string;
  stations: Station[];
  daily: { day: string; total: number; flagged: number; rate: number | null }[];
  hourly: { hour: number; total: number; flagged: number }[];
  heat: {
    station_id: string;
    hour: number;
    value: number | null;
    count: number;
  }[];
  series: {
    time: number;
    station: string;
    value: number | null;
    reference: number | null;
    low: number | null;
    high: number | null;
    flagged: number;
    count: number;
  }[];
  bucket_hours: number;
  monthly: {
    station: string;
    month: string;
    value: number | null;
    observed: number;
    expected: number;
  }[];
  correlation: { x: string; y: string; value: number | null; n: number }[];
  features: Record<string, string>;
  completeness: {
    key: string;
    name: string;
    value: number;
    valid: number;
    missing: number;
  }[];
  scores: ({ bin: string } & Record<string, string | number>)[];
  lanes: Record<string, number>;
  points: {
    row_id: string;
    event_id: string | null;
    station_id: string;
    time: string;
    temp_c: number | null;
    neighbor_residual: number | null;
    run_hours: number | null;
    drift_score: number | null;
    model_probability: number | null;
    lane: string;
  }[];
  sampled: boolean;
};
const tip = {
  background: "#152b3e",
  border: "1px solid #436077",
  borderRadius: 7,
  color: "#e5edf5",
  fontSize: 12,
};
const axis = { fill: "#9bb3c5", fontSize: 11 };
export function PlotPanel({
  title,
  note,
  children,
  wide = false,
  extra,
}: {
  title: string;
  note?: string;
  children: ReactNode;
  wide?: boolean;
  extra?: ReactNode;
}) {
  const category = /异常|风险|质检状态/.test(title)
    ? "alerts"
    : /相关|特征/.test(title)
      ? "features"
      : /温|轨迹/.test(title)
        ? "temperature"
        : "coverage";
  const Icon =
    category === "temperature"
      ? Thermometer
      : category === "alerts"
        ? Activity
        : category === "features"
          ? ChartScatter
          : CalendarDays;
  return (
    <section
      data-visual={category}
      className={"panel plot-panel" + (wide ? " plot-wide" : "")}
    >
      <div className="plot-heading">
        <div>
          <h2>
            <Icon size={16} />
            {title}
          </h2>
          {note && <p>{note}</p>}
        </div>
        {extra}
      </div>
      {children}
    </section>
  );
}
function Frame({
  children,
  height = 245,
}: {
  children: ReactNode;
  height?: number;
}) {
  return (
    <div className="plot-frame" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        {children as React.ReactElement}
      </ResponsiveContainer>
    </div>
  );
}
export function Trajectory({
  data,
  compact = false,
}: {
  data: VisualData;
  compact?: boolean;
}) {
  const [hidden, setHidden] = useState<string[]>([]);
  const points = useMemo(() => {
    const m = new Map<number, Record<string, number | number[] | null>>();
    for (const r of data.series) {
      const p = m.get(r.time) || { time: r.time };
      p[r.station] = r.value;
      if (r.value !== null) {
        const band = p.range as number[] | undefined;
        p.range = band
          ? [Math.min(band[0], r.value), Math.max(band[1], r.value)]
          : [r.value, r.value];
      }
      m.set(r.time, p);
    }
    return [...m.values()].sort((a, b) => Number(a.time) - Number(b.time));
  }, [data]);
  const first = Number(points[0]?.time || 0),
    last = Number(points.at(-1)?.time || 0);
  const step =
    Math.max(6, Math.ceil((last - first) / 3600000 / 5 / 6) * 6) * 3600000;
  const ticks: number[] = [];
  for (let t = Math.ceil(first / step) * step; t <= last; t += step)
    ticks.push(t);
  return (
    <>
      <div className="plot-legend">
        {data.stations.map((s, i) => (
          <button
            key={s.id}
            aria-pressed={!hidden.includes(s.id)}
            onClick={() =>
              setHidden((old) =>
                old.includes(s.id)
                  ? old.filter((x) => x !== s.id)
                  : [...old, s.id],
              )
            }
          >
            <i style={{ background: stationColor(s.id) }} />
            {s.name}
          </button>
        ))}
        <span>气温 °C / UTC</span>
      </div>
      <Frame height={compact ? 205 : 300}>
        <ComposedChart
          data={points}
          margin={{ left: -15, right: 12, top: 12, bottom: 0 }}
        >
          <CartesianGrid stroke="#243c50" vertical={false} />
          <XAxis
            dataKey="time"
            type="number"
            domain={["dataMin", "dataMax"]}
            ticks={ticks}
            tick={axis}
            tickFormatter={(v) =>
              new Date(v).toISOString().slice(5, 16).replace("T", " ")
            }
            minTickGap={65}
          />
          <YAxis tick={axis} domain={["auto", "auto"]} />
          <Tooltip
            contentStyle={tip}
            labelFormatter={(v) =>
              new Date(Number(v)).toISOString().slice(0, 16).replace("T", " ") +
              " UTC"
            }
            formatter={(v) =>
              typeof v === "number" ? v.toFixed(2) + " °C" : v
            }
          />
          <Area
            dataKey="range"
            name="站点温度范围"
            stroke="none"
            fill="#567ba5"
            fillOpacity={hidden.length ? 0 : 0.13}
            tooltipType="none"
            isAnimationActive={false}
          />
          {data.stations.map((s, i) => (
            <Line
              key={s.id}
              hide={hidden.includes(s.id)}
              dataKey={s.id}
              name={s.name}
              stroke={stationColor(s.id)}
              strokeWidth={1.8}
              dot={false}
              connectNulls={false}
              isAnimationActive={false}
            />
          ))}
          {!compact && points.length > 12 && (
            <Brush
              dataKey="time"
              height={22}
              stroke="#426078"
              fill="#102232"
              travellerWidth={8}
              tickFormatter={(v) => new Date(v).toISOString().slice(5, 10)}
            />
          )}
        </ComposedChart>
      </Frame>
    </>
  );
}
function TemperatureRanges({ data }: { data: VisualData }) {
  const valid = data.stations.filter((s) => s.min !== null && s.max !== null);
  if (!valid.length) return <p className="muted">当前没有有效气温。</p>;
  const low = Math.floor(Math.min(...valid.map((s) => s.min!)) / 5) * 5,
    high = Math.ceil(Math.max(...valid.map((s) => s.max!)) / 5) * 5;
  const x = (n: number) => 105 + ((n - low) / Math.max(1, high - low)) * 385;
  return (
    <div className="temperature-ranges">
      <svg
        viewBox={`0 0 550 ${75 + valid.length * 44}`}
        role="img"
        aria-label="各站气温范围与四分位数"
      >
        {Array.from({ length: 5 }, (_, i) => low + ((high - low) * i) / 4).map(
          (n, i) => (
            <g key={i}>
              <path
                d={`M${x(n)} 20v${valid.length * 44}`}
                stroke="#294356"
                strokeDasharray="2 4"
              />
              <text
                x={x(n)}
                y={52 + valid.length * 44}
                textAnchor="middle"
                fill="#92b0c5"
                fontSize="11"
              >
                {n.toFixed(0)}°
              </text>
            </g>
          ),
        )}
        {valid.map((s, i) => (
          <g key={s.id}>
            <title>
              {s.name} · 最低 {s.min}°C · Q1 {s.q1}°C · 中位数 {s.median}°C · Q3{" "}
              {s.q3}°C · 最高 {s.max}°C
            </title>
            <text x="2" y={39 + i * 44} fill="#bcd0df" fontSize="12">
              {s.name}
            </text>
            <path
              d={`M${x(s.min!)} ${35 + i * 44}H${x(s.max!)}`}
              stroke={stationColor(s.id)}
              strokeWidth="2"
            />
            <path
              d={`M${x(s.min!)} ${28 + i * 44}v14M${x(s.max!)} ${28 + i * 44}v14`}
              stroke={stationColor(s.id)}
            />
            <rect
              x={x(s.q1!)}
              y={24 + i * 44}
              width={Math.max(2, x(s.q3!) - x(s.q1!))}
              height="22"
              rx="3"
              fill={stationColor(s.id)}
              fillOpacity=".5"
              stroke={stationColor(s.id)}
            />
            <path
              d={`M${x(s.median!)} ${23 + i * 44}v24`}
              stroke="#edf6fb"
              strokeWidth="2"
            />
          </g>
        ))}
      </svg>
    </div>
  );
}
export function StationMap({
  data,
  onStation,
}: {
  data: VisualData;
  onStation?: (id: string) => void;
}) {
  const valid = data.stations.filter(
    (s) => s.latitude !== null && s.longitude !== null,
  );
  if (!valid.length)
    return <div className="empty">当前资料未提供站点坐标。</div>;
  const minX = Math.min(...valid.map((s) => s.longitude!)),
    maxX = Math.max(...valid.map((s) => s.longitude!));
  const minY = Math.min(...valid.map((s) => s.latitude!)),
    maxY = Math.max(...valid.map((s) => s.latitude!));
  const sx = (v: number) =>
    75 + ((v - minX) / Math.max(0.5, maxX - minX)) * 300;
  const sy = (v: number) =>
    220 - ((v - minY) / Math.max(0.5, maxY - minY)) * 155;
  return (
    <div className="station-map">
      <svg viewBox="0 0 460 285" role="img" aria-label="观测站经纬度分布">
        <defs>
          <pattern
            id="map-grid"
            width="40"
            height="40"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M40 0H0V40"
              fill="none"
              stroke="#294153"
              strokeWidth=".6"
            />
          </pattern>
        </defs>
        <rect width="460" height="285" fill="url(#map-grid)" />
        <text x="418" y="30" fill="#8ca7bb" fontSize="11">
          北 ↑
        </text>
        {[0, 0.5, 1].map((f) => (
          <text
            key={f}
            x={75 + 300 * f}
            y="275"
            textAnchor="middle"
            fill="#6f91a9"
            fontSize="10"
          >
            {(minX + (maxX - minX) * f).toFixed(2)}°E
          </text>
        ))}
        {valid.map((s, i) => (
          <g
            key={s.id}
            role={onStation ? "button" : undefined}
            tabIndex={onStation ? 0 : undefined}
            aria-label={s.name}
            onClick={() => onStation?.(s.id)}
            onKeyDown={(e) => {
              if (e.key === "Enter") onStation?.(s.id);
            }}
            className={onStation ? "map-point interactive" : "map-point"}
          >
            <title>
              {s.name} · {s.latitude}°N, {s.longitude}°E · {s.rows} 条观测 ·{" "}
              {s.flagged} 条待查
            </title>
            <circle
              cx={sx(s.longitude!)}
              cy={sy(s.latitude!)}
              r="21"
              fill={stationColor(s.id)}
              opacity=".08"
            />
            <circle
              cx={sx(s.longitude!)}
              cy={sy(s.latitude!)}
              r="11"
              fill="none"
              stroke={stationColor(s.id)}
              opacity=".4"
            />
            <circle
              cx={sx(s.longitude!)}
              cy={sy(s.latitude!)}
              r="4"
              fill={stationColor(s.id)}
            />
            <text
              x={sx(s.longitude!) + (i % 2 ? -16 : 16)}
              y={sy(s.latitude!) - 13}
              textAnchor={i % 2 ? "end" : "start"}
              fill="#d5e7f1"
              fontSize="12"
            >
              {s.name}
            </text>
            <text
              x={sx(s.longitude!) + (i % 2 ? -16 : 16)}
              y={sy(s.latitude!) + 3}
              textAnchor={i % 2 ? "end" : "start"}
              fill="#8ca7bb"
              fontSize="10"
            >
              {s.flagged} / {s.rows} 待查
            </text>
          </g>
        ))}
      </svg>
      <small>
        经纬度位置示意 · 非行政地图 ·{" "}
        {onStation ? "点击站点筛选" : "来自观测元数据"}
      </small>
    </div>
  );
}
function HeatCells({
  xs,
  ys,
  get,
  color,
  format,
}: {
  xs: string[];
  ys: string[];
  get: (x: string, y: string) => { value: number | null; tip: string };
  color: (n: number) => string;
  format?: (n: number) => string;
}) {
  return (
    <div className="heat-scroll">
      <div
        className="heat-matrix"
        style={{
          gridTemplateColumns: `80px repeat(${xs.length}, minmax(${xs.length === 24 ? 14 : 28}px,1fr))`,
        }}
      >
        <span />
        {xs.map((x) => (
          <span
            className={"heat-col" + (/^\d/.test(x) ? " numeric" : "")}
            key={x}
          >
            {x}
          </span>
        ))}
        {ys.map((y) => (
          <div className="heat-row" key={y}>
            <span className="heat-label">{y}</span>
            {xs.map((x) => {
              const c = get(x, y);
              return (
                <div
                  key={x}
                  tabIndex={0}
                  className="heat-cell"
                  style={{
                    background: c.value === null ? "#1b2b3a" : color(c.value),
                  }}
                  aria-label={c.tip}
                >
                  <span>{c.value === null ? "—" : format?.(c.value)}</span>
                  <div className="heat-tip" role="tooltip">
                    {c.tip}
                  </div>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}
const thermal = (v: number) =>
  `hsl(${210 - Math.max(0, Math.min(1, (v + 25) / 60)) * 180} 45% ${27 + Math.max(0, Math.min(1, (v + 25) / 60)) * 24}%)`;
const intensity = (v: number) => mix([25, 43, 62], [119, 172, 226], v / 100);
const alertIntensity = (v: number) =>
  mix([35, 43, 53], [215, 152, 88], v / 100);
export function StatusStrip({ data }: { data: VisualData }) {
  return (
    <div className="visual-metrics">
      {[
        [Layers3, "观测记录", number(data.rows), "条"],
        [Activity, "待核查观测", number(data.flagged), "条"],
        [MapPin, "覆盖站点", data.stations.length, "站"],
        [CalendarDays, "观测日期", data.days, "天"],
      ].map(([Icon, label, value, unit]) => {
        const I = Icon as typeof Activity;
        return (
          <div key={String(label)}>
            <I size={19} />
            <span>
              {String(label)}
              <strong>
                {String(value)} <small>{String(unit)}</small>
              </strong>
            </span>
          </div>
        );
      })}
    </div>
  );
}
function Analytics({
  data,
  mode = "stats",
  onOpenEvent,
}: {
  data: Dataset;
  mode?: string;
  onOpenEvent: (id: string) => void;
}) {
  const [station, setStation] = useState(""),
    [lane, setLane] = useState(""),
    [start, setStart] = useState(""),
    [end, setEnd] = useState(""),
    [tab, setTab] = useState("space"),
    [feature, setFeature] = useState("neighbor_residual");
  const [v, setV] = useState<VisualData | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [selectedPoint, setSelectedPoint] = useState<
      VisualData["points"][number] | null
    >(null);
  useEffect(() => {
    setStation("");
    setLane("");
    setStart("");
    setEnd("");
  }, [data.digest]);
  useEffect(() => {
    const c = new AbortController();
    setBusy(true);
    setError("");
    setSelectedPoint(null);
    const q = new URLSearchParams();
    if (station) q.set("station", station);
    if (lane) q.set("lane", lane);
    if (start) q.set("start", start);
    if (end) q.set("end", end);
    api<VisualData>("analytics?" + q, undefined, c.signal)
      .then(setV)
      .catch((e) => {
        if (e.name !== "AbortError") setError(e.message);
      })
      .finally(() => {
        if (!c.signal.aborted) setBusy(false);
      });
    return () => c.abort();
  }, [data.digest, data.trend_scan, station, lane, start, end]);
  const filter = (
    <div className="analysis-filters">
      <label>
        站点
        <select
          aria-label="分析站点"
          value={station}
          onChange={(e) => setStation(e.target.value)}
        >
          <option value="">全部站点</option>
          {data.stations.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        质检状态
        <select
          aria-label="分析状态"
          value={lane}
          onChange={(e) => setLane(e.target.value)}
        >
          <option value="">全部状态</option>
          {Object.entries(lanes).map(([k, n]) => (
            <option key={k} value={k}>
              {n}
            </option>
          ))}
        </select>
      </label>
      <label>
        开始日期 UTC
        <input
          aria-label="分析开始日期"
          type="date"
          value={start}
          min={data.start.slice(0, 10)}
          max={end || data.end.slice(0, 10)}
          onChange={(e) => setStart(e.target.value)}
        />
      </label>
      <label>
        结束日期 UTC
        <input
          aria-label="分析结束日期"
          type="date"
          value={end}
          min={start || data.start.slice(0, 10)}
          max={data.end.slice(0, 10)}
          onChange={(e) => setEnd(e.target.value)}
        />
      </label>
      <button
        onClick={() => {
          setStation("");
          setLane("");
          setStart("");
          setEnd("");
        }}
      >
        重置
      </button>
      <span role="status">{busy ? "更新图表…" : "UTC / 同一批观测"}</span>
    </div>
  );
  if (!v || error)
    return (
      <>
        {filter}
        <div className={error ? "error" : "chart-skeleton"}>{error}</div>
      </>
    );
  if (!v.rows)
    return (
      <>
        {filter}
        <div className="panel empty">
          当前筛选没有观测，请调整站点、状态或日期。
        </div>
      </>
    );
  const names = Object.fromEntries(v.stations.map((s) => [s.id, s.name]));
  const temperatures = v.heat.flatMap((c) =>
    c.value === null ? [] : [c.value],
  );
  const tempLow = Math.min(...temperatures),
    tempHigh = Math.max(...temperatures);
  const temperatureColor = (n: number) =>
    mix(
      [64, 107, 168],
      [222, 183, 124],
      (n - tempLow) / Math.max(0.1, tempHigh - tempLow),
    );
  const trajectory = (
    <PlotPanel
      title="温度轨迹与时间探索"
      note={`${v.bucket_hours === 1 ? "逐小时均温" : v.bucket_hours + " 小时聚合均温"} · 缺测断线 · 拖动下方时间条缩放，点击图例显示或隐藏站点`}
      wide
    >
      <Trajectory data={v} />
    </PlotPanel>
  );
  return (
    <div className="analytics-page">
      {filter}
      <div className="analytics-scope">
        <span>
          {v.start.slice(0, 10)} 至 {v.end.slice(0, 10)} · {data.label}
        </span>
        <button onClick={() => download(v, "气象智核_图表数据.json")}>
          下载图表数据
        </button>
      </div>
      <StatusStrip data={v} />
      {mode !== "stations" && (
        <div className="analysis-tabs" role="tablist" aria-label="分析图表分组">
          {[
            ["space", "时空图谱", CalendarDays],
            ["features", "特征诊断", ChartScatter],
            ["outcomes", "异常分布", Activity],
          ].map(([id, label, Icon]) => {
            const I = Icon as typeof Activity;
            return (
              <button
                role="tab"
                aria-selected={tab === id}
                key={String(id)}
                onClick={() => setTab(String(id))}
              >
                <I size={16} />
                {String(label)}
              </button>
            );
          })}
          <span>标记 ≠ 已确认故障</span>
        </div>
      )}
      <div className="analytics-grid" key={mode + tab} aria-busy={busy}>
        {mode === "stations" ? (
          <>
            <PlotPanel
              title="站点空间分布"
              note="坐标来自原始观测，点击圆点切换站点"
            >
              <StationMap data={v} onStation={setStation} />
            </PlotPanel>
            <PlotPanel
              title="站点观测概况"
              note="平均温度、观测范围与待核查占比"
            >
              <div className="station-summaries">
                {v.stations.map((s, i) => (
                  <button key={s.id} onClick={() => setStation(s.id)}>
                    <span>
                      <i style={{ background: stationColor(s.id) }} />
                      {s.name}
                      <small>{s.rows} 条观测</small>
                    </span>
                    <strong>
                      {number(s.mean)}
                      <small> °C 均温</small>
                    </strong>
                    <div className="range-track">
                      <span
                        style={{
                          width: (s.flagged / s.rows) * 100 + "%",
                          background: laneColors.review,
                        }}
                      />
                    </div>
                    <small>
                      {number(s.min)} 至 {number(s.max)} °C{" "}
                      <b>{((s.flagged / s.rows) * 100).toFixed(1)}% 待查</b>
                    </small>
                  </button>
                ))}
              </div>
            </PlotPanel>
            {trajectory}
            {v.stations.map((s, i) => (
              <PlotPanel
                key={s.id}
                title={s.name + " · 本站与邻站"}
                note={v.bucket_hours + " 小时聚合均温 · 缺测不连线"}
              >
                <Frame height={220}>
                  <LineChart
                    data={v.series.filter((r) => r.station === s.id)}
                    syncId="station-comparison"
                    margin={{ left: -15, right: 12 }}
                  >
                    <CartesianGrid stroke="#243c50" vertical={false} />
                    <XAxis
                      dataKey="time"
                      tick={axis}
                      minTickGap={65}
                      tickFormatter={(v) =>
                        new Date(v).toISOString().slice(5, 10)
                      }
                    />
                    <YAxis tick={axis} unit="°" domain={["auto", "auto"]} />
                    <Tooltip
                      contentStyle={tip}
                      labelFormatter={(v) =>
                        new Date(Number(v))
                          .toISOString()
                          .slice(0, 16)
                          .replace("T", " ") + " UTC"
                      }
                      formatter={(v) =>
                        typeof v === "number" ? v.toFixed(2) + " °C" : v
                      }
                    />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line
                      dataKey="value"
                      name="本站气温"
                      stroke={stationColor(s.id)}
                      strokeWidth={1.7}
                      dot={false}
                      connectNulls={false}
                      isAnimationActive={false}
                    />
                    <Line
                      dataKey="reference"
                      name="邻站参考"
                      stroke="#9baec6"
                      strokeDasharray="4 3"
                      dot={false}
                      connectNulls={false}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </Frame>
              </PlotPanel>
            ))}
          </>
        ) : (
          <>
            {tab === "space" && (
              <>
                {trajectory}
                <PlotPanel
                  title="异常密度日历"
                  note="每格一天；颜色表示待核查占比，无记录的日期保持空白"
                >
                  <div className="calendar-grid">
                    {v.daily.map((d) => (
                      <button
                        key={d.day}
                        style={{
                          background:
                            d.rate === null
                              ? "#142333"
                              : alertIntensity(d.rate),
                        }}
                        title={`${d.day} · ${d.flagged}/${d.total} 条待查 · ${d.rate ?? "无数据"}%`}
                        onClick={() => {
                          setStart(d.day);
                          setEnd(d.day);
                        }}
                      >
                        <small>{d.day.slice(5)}</small>
                        <b>{d.rate === null ? "—" : d.rate + "%"}</b>
                      </button>
                    ))}
                  </div>
                  <div className="heat-scale">
                    <span>0%</span>
                    <span />
                    <span>100% 待核查</span>
                  </div>
                  {v.daily.length <= 14 && (
                    <Frame height={140}>
                      <BarChart
                        data={v.daily}
                        margin={{ left: -25, right: 8, top: 18 }}
                      >
                        <XAxis
                          dataKey="day"
                          tick={axis}
                          tickFormatter={(v) => v.slice(5)}
                        />
                        <YAxis tick={axis} />
                        <Tooltip contentStyle={tip} />
                        <Bar
                          dataKey="flagged"
                          name="待核查条数"
                          fill="#70aaa9"
                          barSize={24}
                          isAnimationActive={false}
                        />
                      </BarChart>
                    </Frame>
                  )}
                </PlotPanel>
                <PlotPanel
                  title="小时温度热力图"
                  note="UTC 小时均温；色阶对应当前范围，悬停查看有效样本数"
                >
                  <HeatCells
                    xs={Array.from({ length: 24 }, (_, i) => String(i))}
                    ys={v.stations.map((s) => s.name)}
                    get={(x, y) => {
                      const c = v.heat.find(
                        (c) => names[c.station_id] === y && c.hour === +x,
                      );
                      return {
                        value: c?.value ?? null,
                        tip: `${y} ${x}:00 UTC · ${c?.value?.toFixed(2) ?? "缺测"} °C · ${c?.count ?? 0} 条有效观测`,
                      };
                    }}
                    color={temperatureColor}
                  />
                  <div className="heat-scale temperature">
                    <span>
                      {Number.isFinite(tempLow) ? tempLow.toFixed(1) : "—"}°C
                    </span>
                    <span />
                    <span>
                      {Number.isFinite(tempHigh) ? tempHigh.toFixed(1) : "—"}°C
                    </span>
                  </div>
                </PlotPanel>
                <PlotPanel
                  title="逐月气温时次覆盖"
                  note="唯一有效气温小时 / 当前资料与所选日期交集的应有小时"
                  wide={v.monthly.length / v.stations.length > 12}
                >
                  <HeatCells
                    xs={[...new Set(v.monthly.map((x) => x.month))]}
                    ys={v.stations.map((s) => s.name)}
                    get={(x, y) => {
                      const c = v.monthly.find(
                        (c) => c.month === x && names[c.station] === y,
                      );
                      return {
                        value: c?.value ?? null,
                        tip: `${y} ${x} · ${c?.observed ?? 0}/${c?.expected ?? 0} 小时 · ${c?.value ?? "缺测"}%`,
                      };
                    }}
                    color={intensity}
                    format={(n) => n.toFixed(0) + "%"}
                  />
                </PlotPanel>
                <PlotPanel
                  title="各站气温分布"
                  note="横线为最小至最大值，箱体为中间 50%，白线为中位数"
                >
                  <TemperatureRanges data={v} />
                </PlotPanel>
              </>
            )}
            {tab === "features" && (
              <>
                <PlotPanel
                  title="Spearman 特征相关性"
                  note="成对有效样本至少 6 条；常量或不足样本显示空缺，相关不等于因果"
                >
                  <HeatCells
                    xs={Object.values(v.features)}
                    ys={Object.values(v.features)}
                    get={(x, y) => {
                      const c = v.correlation.find(
                        (c) => v.features[c.x] === x && v.features[c.y] === y,
                      );
                      return {
                        value: c?.value ?? null,
                        tip: `${x} / ${y} · ρ ${c?.value?.toFixed(3) ?? "不可计算"} · n=${c?.n ?? 0}`,
                      };
                    }}
                    color={(n) =>
                      mix(
                        [27, 43, 60],
                        n >= 0 ? [103, 176, 190] : [219, 137, 133],
                        Math.abs(n),
                      )
                    }
                    format={(n) => (Math.abs(n) < 0.05 ? 0 : n).toFixed(1)}
                  />
                </PlotPanel>
                <PlotPanel
                  title="气象要素与特征完整率"
                  note="分母为当前筛选的观测行数；缺测值未补零"
                >
                  <Frame height={400}>
                    <BarChart
                      data={v.completeness}
                      layout="vertical"
                      margin={{ left: 20, right: 45 }}
                    >
                      <CartesianGrid stroke="#243c50" horizontal={false} />
                      <XAxis
                        type="number"
                        domain={[0, 100]}
                        tick={axis}
                        unit="%"
                      />
                      <YAxis
                        type="category"
                        dataKey="name"
                        tick={axis}
                        width={72}
                      />
                      <Tooltip
                        contentStyle={tip}
                        formatter={(v) => (typeof v === "number" ? v + "%" : v)}
                      />
                      <Bar
                        name="完整率"
                        dataKey="value"
                        fill="#7cabc9"
                        barSize={10}
                        radius={[0, 3, 3, 0]}
                        background={{ fill: "#1b3448" }}
                        isAnimationActive={false}
                      >
                        <LabelList
                          dataKey="value"
                          position="right"
                          formatter={(v: unknown) => String(v) + "%"}
                          fill="#b7cfdf"
                          fontSize={10}
                        />
                      </Bar>
                    </BarChart>
                  </Frame>
                </PlotPanel>
                <PlotPanel
                  title="交叉特征与异常点"
                  note={`${v.sampled ? "按状态确定性抽样" : "全部观测"} · ${v.points.length} 条（缺坐标的点不绘制）`}
                  extra={
                    <select
                      aria-label="散点纵轴"
                      value={feature}
                      onChange={(e) => setFeature(e.target.value)}
                    >
                      <option value="neighbor_residual">邻站残差 °C</option>
                      <option value="run_hours">连续读数 h</option>
                      <option value="drift_score">漂移评分</option>
                    </select>
                  }
                >
                  <Frame height={280}>
                    <ScatterChart margin={{ left: -12, right: 14, bottom: 12 }}>
                      <CartesianGrid stroke="#243c50" />
                      <XAxis
                        dataKey="model_probability"
                        type="number"
                        domain={[0, 1]}
                        name="模型分数"
                        tick={axis}
                      />
                      <YAxis
                        dataKey={feature}
                        type="number"
                        name={v.features[feature]}
                        tick={axis}
                      />
                      <Tooltip
                        contentStyle={tip}
                        cursor={{ stroke: "#8ca7bb" }}
                        content={({ active, payload }) => {
                          const p = payload?.[0]?.payload;
                          return active && p ? (
                            <div className="scatter-tooltip">
                              <b>{names[p.station_id]}</b>
                              <p>
                                {p.time?.slice(0, 16).replace("T", " ")} UTC
                              </p>
                              <p>
                                模型分数 {number(p.model_probability)}
                                <br />
                                {v.features[feature]} {number(p[feature])}
                              </p>
                              <small>{lanes[p.lane]}</small>
                            </div>
                          ) : null;
                        }}
                      />
                      {Object.keys(lanes).map((k) => (
                        <Scatter
                          key={k}
                          name={lanes[k]}
                          data={v.points.filter(
                            (p) =>
                              p.lane === k &&
                              p.model_probability !== null &&
                              p[feature as keyof typeof p] !== null,
                          )}
                          fill={laneColors[k]}
                          fillOpacity={0.5}
                          onClick={(entry) =>
                            setSelectedPoint(
                              entry.payload as VisualData["points"][number],
                            )
                          }
                          isAnimationActive={false}
                        />
                      ))}
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                    </ScatterChart>
                  </Frame>
                  <div className="point-selector">
                    <label>
                      点击图中散点，或选择记录
                      <select
                        aria-label="选择散点记录"
                        value={selectedPoint?.row_id || ""}
                        onChange={(e) =>
                          setSelectedPoint(
                            v.points.find((p) => p.row_id === e.target.value) ||
                              null,
                          )
                        }
                      >
                        <option value="">选择一条观测</option>
                        {v.points
                          .filter(
                            (p) =>
                              p.model_probability !== null &&
                              p[feature as keyof typeof p] !== null,
                          )
                          .map((p) => (
                            <option key={p.row_id} value={p.row_id}>
                              {names[p.station_id]}{" "}
                              {p.time.slice(5, 16).replace("T", " ")} ·{" "}
                              {lanes[p.lane]}
                            </option>
                          ))}
                      </select>
                    </label>
                  </div>
                  {selectedPoint && (
                    <div className="selected-observation" role="status">
                      <div>
                        <b>{names[selectedPoint.station_id]}</b>
                        <span>
                          {selectedPoint.time.slice(0, 16).replace("T", " ")}{" "}
                          UTC
                        </span>
                        <small>
                          气温 {number(selectedPoint.temp_c)} °C · 模型分数{" "}
                          {number(selectedPoint.model_probability)}
                        </small>
                      </div>
                      {selectedPoint.event_id ? (
                        <button
                          onClick={() => onOpenEvent(selectedPoint.event_id!)}
                        >
                          进入对应事件复核
                        </button>
                      ) : (
                        <small>此记录未归入待复核事件。</small>
                      )}
                    </div>
                  )}
                </PlotPanel>
                <PlotPanel
                  title="风险分数分布"
                  note="0.1 分一组，每个状态内部占比；模型分数不是设备故障概率"
                >
                  <Frame height={280}>
                    <LineChart
                      data={v.scores}
                      margin={{ left: -12, right: 14 }}
                    >
                      <CartesianGrid stroke="#243c50" vertical={false} />
                      <XAxis dataKey="bin" tick={axis} interval={1} />
                      <YAxis tick={axis} unit="%" />
                      <Tooltip contentStyle={tip} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      {Object.keys(lanes)
                        .filter((k) => v.lanes[k] > 0)
                        .map((k) => (
                          <Line
                            key={k}
                            dataKey={k + "_pct"}
                            name={lanes[k]}
                            stroke={laneColors[k]}
                            strokeWidth={2}
                            dot={{ r: 3 }}
                            isAnimationActive={false}
                          />
                        ))}
                    </LineChart>
                  </Frame>
                </PlotPanel>
              </>
            )}
            {tab === "outcomes" && (
              <>
                <PlotPanel
                  title="质检状态结构"
                  note="各站观测条数，颜色在所有图表中保持一致"
                >
                  <Frame>
                    <BarChart
                      data={v.stations}
                      layout="vertical"
                      margin={{ left: 18, right: 18 }}
                    >
                      <XAxis type="number" tick={axis} />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={82}
                        tick={axis}
                      />
                      <Tooltip contentStyle={tip} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      {Object.keys(lanes).map((k) => (
                        <Bar
                          key={k}
                          dataKey={k}
                          name={lanes[k]}
                          stackId="lanes"
                          fill={laneColors[k]}
                          barSize={22}
                          isAnimationActive={false}
                        />
                      ))}
                    </BarChart>
                  </Frame>
                </PlotPanel>
                <PlotPanel
                  title="异常记录小时分布"
                  note="UTC 小时；统计待核查观测条数，不是事件数"
                >
                  <Frame>
                    <BarChart data={v.hourly} margin={{ left: -18, right: 14 }}>
                      <CartesianGrid stroke="#243c50" vertical={false} />
                      <XAxis dataKey="hour" tick={axis} interval={3} />
                      <YAxis tick={axis} allowDecimals={false} />
                      <Tooltip contentStyle={tip} />
                      <Bar
                        dataKey="flagged"
                        name="待核查观测"
                        fill="#e3b375"
                        radius={[3, 3, 0, 0]}
                        isAnimationActive={false}
                      />
                    </BarChart>
                  </Frame>
                </PlotPanel>
                <PlotPanel
                  title="异常记录日期分布"
                  note="保留零告警日期；没有观测与有观测但未标记是不同情况"
                  wide
                >
                  <Frame>
                    <BarChart data={v.daily} margin={{ left: -10, right: 16 }}>
                      <CartesianGrid stroke="#243c50" vertical={false} />
                      <XAxis dataKey="day" tick={axis} minTickGap={40} />
                      <YAxis tick={axis} />
                      <Tooltip contentStyle={tip} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar
                        dataKey="total"
                        name="观测总数"
                        fill="#355a7c"
                        isAnimationActive={false}
                      />
                      <Bar
                        dataKey="flagged"
                        name="待核查观测"
                        fill="#d6ae76"
                        isAnimationActive={false}
                      />
                    </BarChart>
                  </Frame>
                </PlotPanel>
              </>
            )}
          </>
        )}
      </div>
      <p className="chart-note">
        所有图表使用当前载入资料及筛选条件。完整率、分布和相关性基于全量筛选记录；仅曲线聚合、散点抽样用于控制绘图开销。
      </p>
    </div>
  );
}

export default memo(Analytics);
