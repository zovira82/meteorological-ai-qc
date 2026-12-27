import {NeighborView} from "./NeighborView";
import {StationPhoto} from "./StationPhoto";
import {Calendar,Heat,Coverage,Completeness,Structure,Frequency} from "./Readings"
import {ChevronDown,ChevronRight,Maximize2,Minimize2} from 'lucide-react'
import {ChartFact} from "./ChartFact"
import {Distribution} from "./Distribution"
import {PanelLeftClose,PanelLeftOpen,LineChart as Trend,Map as MapIcon,CalendarRange,Table2,BarChart3,ScatterChart as ScatterIcon,LayoutGrid,Clock,Download,ChartNoAxesCombined,ChartPie,ClipboardCheck,ChartColumnIncreasing,Grid3X3,ChartSpline} from "lucide-react"
import {WeatherBoard,Replay,HourMatrix} from './WeatherBoard'
const sheets:Record<string,string[]>={
 overview:['气温与质检','逐日待查','各站温差'],
 space:['站网回放','温度轨迹','异常日历','小时均温','逐月覆盖','气温分布'],
 features:['交叉特征','相关矩阵','完整率','风险分布'],
 outcomes:['待查矩阵','质检结构','按小时','按日期']
}
const chartIcons:Record<string,typeof Activity[]>={
 overview:[ChartNoAxesCombined,ClipboardCheck,ChartSpline],space:[MapIcon,Trend,CalendarRange,Clock,Table2,Thermometer],
 features:[ScatterIcon,Grid3X3,ClipboardCheck,ChartColumnIncreasing],outcomes:[LayoutGrid,ChartPie,Clock,BarChart3]
}
const groups:Record<string,string>={overview:'概览',space:'时空图谱',features:'特征诊断',outcomes:'异常分布'}
import {Synoptic,DayOverview,type ComparisonCursor} from "./Explorers";
import type { ScopeProps } from "./WorkspaceTools";
import { memo, useRef } from "react";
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
  ScatterChart,
  Scatter,
  Brush,
  ReferenceLine,
  ComposedChart,
  Area,
} from "recharts";
import {
  Activity,
  CalendarDays,
  ChartScatter,
  Layers3,
  Thermometer,
  MapPin,
} from "lucide-react";
import { networks } from "./networks";
import { coord } from "./regionData";
import { api, number, download } from "./api";
import type { Dataset } from "./types";

export const colors = ["var(--series-a)","var(--series-b)","var(--series-c)","var(--series-d)","var(--series-e)"];
const stationColors = new Map(networks.flatMap(r=>r.stations.map((s,i)=>[s.id,colors[i]] as const)));
function stationColor(id:string) {
  return stationColors.get(id)??colors[[...id].reduce((a,c)=>a+c.charCodeAt(0),0)%colors.length];
}
function blend(from:string,to:string,ratio:number){
  return "color-mix(in srgb, "+to+" "+100*Math.max(0,Math.min(1,ratio))+"%, "+from+")";
}
const lanes: Record<string, string> = {
  retain: "常规保留",
  candidate: "极端候选",
  review: "疑似异常",
  hard: "硬约束",
};
const laneColors: Record<string, string> = {
  retain: "var(--series-a)",
  candidate: "var(--series-c)",
  review: "var(--caution)",
  hard: "var(--risk)",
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
  background: "var(--surface)",
  border: "1px solid var(--rule)",
  borderRadius: 7,
  color: "var(--ink)",
  fontSize: 12,
};
const axis = { fill: "var(--dim)", fontSize: 12 };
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
          syncId="station-comparison" syncMethod="value"
          margin={{ left: -15, right: 12, top: 12, bottom: 0 }}
        >
          <CartesianGrid stroke="var(--rule)" vertical={false} />
          <XAxis
            dataKey="time"
            type="number"
            domain={["dataMin", "dataMax"]}
            ticks={ticks}
            tick={axis}
            tickFormatter={(v) =>
              new Date(v).toISOString().slice(last-first>31536000000 ? 0 : 5, last-first>604800000 ? 10 : 16).replace("T", " ")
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
            fill="var(--series-b)"
            fillOpacity={hidden.length ? 0 : 0.13}
            tooltipType="none"
            animationDuration={380} isAnimationActive={!window.matchMedia("(prefers-reduced-motion: reduce)").matches}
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
              animationDuration={380} isAnimationActive={!window.matchMedia("(prefers-reduced-motion: reduce)").matches}
            />
          ))}
          {!compact && points.length > 12 && (
            <Brush
              dataKey="time"
              height={22}
              stroke="var(--series-b)"
              fill="var(--surface)"
              travellerWidth={8}
              tickFormatter={(v) => new Date(v).toISOString().slice(5, 10)}
            />
          )}
        </ComposedChart>
      </Frame>
    </>
  );
}
export function StationMap({
  data,
  onStation, selected,replay,
}: {
  selected?:string;replay?:boolean;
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
    maxX===minX?230:75 + ((v - minX) / Math.max(0.5, maxX - minX)) * 300;
  const sy = (v: number) =>
    maxY===minY?140:220 - ((v - minY) / Math.max(0.5, maxY - minY)) * 155;
  return (
    <div className="station-map">
      <svg viewBox="0 0 460 285" role="group" aria-label="观测站经纬度分布">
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
              stroke="var(--rule)"
              strokeWidth=".6"
            />
          </pattern>
        </defs>
        <rect width="460" height="285" fill="url(#map-grid)" />
        <text x="418" y="30" fill="var(--dim)" fontSize="11">
          北 ↑
        </text>
        {[0, 0.5, 1].map((f) => (
          <text
            key={f}
            x={75 + 300 * f}
            y="275"
            textAnchor="middle"
            fill="var(--dim)"
            fontSize="10"
          >
            {coord(minX+(maxX-minX)*f)}
          </text>
        ))}
        {selected && valid.filter(s=>s.id===selected).map(a=><g key={a.id} pointerEvents="none">
          {valid.filter(b=>b.id!==selected).map(b=><line key={b.id} x1={sx(a.longitude!)} x2={sx(b.longitude!)} y1={sy(a.latitude!)} y2={sy(b.latitude!)} stroke="var(--sky)" strokeOpacity=".6" strokeDasharray="4 5"/>)}
        </g>)}
        {valid.map((s, i) => (
          <g
            key={s.id}
            role={onStation ? "button" : undefined}
            tabIndex={onStation ? 0 : undefined}
            aria-label={s.name} aria-pressed={selected===s.id}
            onClick={() => onStation?.(s.id)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {e.preventDefault();onStation?.(s.id)}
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
              fill="var(--ink)"
              fontSize="12"
            >
              {s.name}
            </text>
            <text
              x={sx(s.longitude!) + (i % 2 ? -16 : 16)}
              y={sy(s.latitude!) + 3}
              textAnchor={i % 2 ? "end" : "start"}
              fill="var(--dim)"
              fontSize="10"
            >
              {replay?(s.mean==null?"缺测":s.mean.toFixed(1)+" °C"):s.flagged+" / "+s.rows+" 待查"}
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
        className="heat-matrix" data-columns={xs.length}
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
                    background: c.value === null ? "var(--well)" : color(c.value),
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
export function StatusStrip({data,go}:{data:VisualData;go:(tab:string)=>void}) {
  return (
    <div className="visual-metrics">
      {[
        [Layers3, "观测记录", number(data.rows), "条"],
        [Activity, "待核查观测", number(data.flagged), "条"],
        [MapPin, "覆盖站点", data.stations.length, "站"],
        [CalendarDays, "观测日期", data.days, "天"],
      ].map(([Icon, label, value, unit],i) => {
        const I = Icon as typeof Activity;
        return (
          <button key={String(label)} title={["查看时空图谱","查看异常分布","查看站点排行","查看逐日分布"][i]} onClick={()=>go(["space","outcomes","overview","space"][i])}>
            <I size={19} />
            <span>
              {String(label)}
              <strong>
                {String(value)} <small>{String(unit)}</small>
              </strong>
            </span>
          </button>
        );
      })}
    </div>
  );
}
function Analytics({
  data,
  mode = "stats",
  onOpenEvent, scope, updateScope,
}: ScopeProps & {
  data: Dataset;
  mode?: string;
  onOpenEvent: (id: string, ids?:string[]) => void;
}) {
  const [stationTab,setStationTab]=useState("live");
  const [large,enlarge]=useState(false)
  useEffect(()=>{
    if(!large)return
    const key=(e:KeyboardEvent)=>{if(e.key==='Escape')enlarge(false)}
    window.addEventListener('keydown',key)
    return ()=>window.removeEventListener('keydown',key)
  },[large])
  const [filters,expand]=useState(false);
  const {station,lane,start,end,tab,chart} = scope;
  const [catalog,browse]=useState(false),[compact,collapse]=useState(false)
  const go=(tab:string,chart=0)=>{browse(false);updateScope({tab,chart})}
  const zoom=(start:string,end:string)=>updateScope({start,end})
  const setStation = (station:string)=>updateScope({station});
  const cursorRef=useRef<ComparisonCursor>(null);
  const [retry, retryNetwork]=useState(0);
  const networkKey=JSON.stringify([data.digest,data.trend_scan,data.fusion_scan,lane,start,end,retry]);
  const [network, setNetwork]=useState<{key:string; data:VisualData|null}>();
  const replay=mode==="stats" && tab==="space" && chart===0;
  const compare = (mode==="stations" && stationTab!=="neighbor") || (replay && !!station);
  const needsNetwork = !!station && (compare || (mode==="stats" && chart===0 && tab==="overview"));
  useEffect(()=>{
    if(!needsNetwork)return;
    const controller=new AbortController();
    const params=new URLSearchParams();
    if(lane)params.set("lane",lane);
    if(start)params.set("start",start);
    if(end)params.set("end",end);

    const complete=(data:VisualData|null)=>{
      if(!controller.signal.aborted)setNetwork({key:networkKey,data});
    };
    api<VisualData>("analytics?"+params,undefined,controller.signal).then(complete,()=>complete(null));
    return ()=>controller.abort();
  },[needsNetwork,networkKey,lane,start,end]);
  const [feature, setFeature] = useState("neighbor_residual");
  const first = data.start.slice(0,10), last = data.end.slice(0,10);
  const span = 1 + (Date.parse(last)-Date.parse(first))/86400000;
  const days = [1,3,7,30,90,180].filter(n=>n<span);
  const since = (n:number) => new Date(Date.parse(last)-(n-1)*86400000).toISOString().slice(0,10);
  const [v, setV] = useState<VisualData | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [selectedPoint, setSelectedPoint] = useState<
      VisualData["points"][number] | null
    >(null);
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
      .then(result => { if (!c.signal.aborted) setV(result); })
      .catch((e) => {
        if (e.name !== "AbortError") setError(e.message);
      })
      .finally(() => {
        if (!c.signal.aborted) setBusy(false);
      });
    return () => c.abort();
  }, [data.digest, data.trend_scan, data.fusion_scan, station, lane, start, end]);
  const filter = (
    <>
    <div className="scope-range" data-inline={mode==="stats"&&days.length<=3&&!filters&&!station&&!lane}>
      <button className="filter-switch" aria-expanded={filters} onClick={()=>expand(!filters)}>筛选{lane?" · "+lanes[lane]:""} {filters?"−":"＋"}</button>
      <span><CalendarDays size={16}/>观测时段</span>
      <div className="period">
        {days.map(n=><button key={n} aria-pressed={start===since(n) && end===last}
          onClick={()=>updateScope({start:since(n),end:last})}>{n===1?"最后一天":"最后 "+n+" 天"}</button>)}
        <button aria-pressed={!start && !end} onClick={()=>updateScope({start:"",end:""})}>全时段</button>
      </div>
      <span className="current-period">{start||first} — {end||last} UTC</span>
      {(start||end||station||lane)&&<button onClick={()=>updateScope({start:"",end:"",station:"",lane:""})}>清除筛选 ×</button>}
    </div>
    {filters&&<div className="analysis-filters">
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
          onChange={(e) => updateScope({lane:e.target.value})}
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
          onChange={(e) => updateScope({start:e.target.value})}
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
          onChange={(e) => updateScope({end:e.target.value})}
        />
      </label>
      <button
        onClick={() => {
          updateScope({station:"",lane:"",start:"",end:""});
        }}
      >
        重置
      </button>
      <span role="status">{busy ? "更新图表…" : "UTC / 同一批观测"}</span>
    </div>}
    </>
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
  const ids = new Set(v.points.map(p=>p.event_id).filter(Boolean));
  const linked = data.events.filter(e=>lane?ids.has(e.id):(!station||e.station_id===station)&&e.start.slice(0,10)<=v.end.slice(0,10)&&e.end.slice(0,10)>=v.start.slice(0,10));
  const matchingNetwork=needsNetwork && network?.key===networkKey ? network : undefined;
  const reference=matchingNetwork?.data ?? v;
  const networkPending=needsNetwork && !matchingNetwork;
  const networkFailed=matchingNetwork?.data===null;
  const caption=compare?reference:v;
  function exportComparison(){
    if(busy || networkPending || networkFailed)return;
    const comparison={
      view:replay?"replay":stationTab, selected_station:station||null, lane:lane||null,
      timezone:"UTC", temperature_unit:"°C", time_unit:"unix_ms",
      start_date:start||first, end_date:end||last,
      ...(!replay && stationTab==="live"?cursorRef.current:null)
    };
    download({...reference,comparison},"气象智核_站点对比.json");
  }
  const names = Object.fromEntries(v.stations.map((s) => [s.id, s.name]));
  const reader={v,events:linked,open:onOpenEvent,color:stationColor,station,lane,
    from:start&&start>first?start+'T00:00:00Z':data.start,
    to:end&&end<last?end+'T23:00:00Z':data.end,
    day:(date:string)=>updateScope({tab:'outcomes',chart:0,start:date,end:date})}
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
    <div className={"analytics-page "+(mode==="stats"?"stats-live":"station-live")}>
      {filter}
      <section className="analysis-output" data-large={large&&mode==="stats"} aria-busy={busy} inert={busy}>
      {station&&<button className="scope-clear" onClick={()=>setStation("")}>{names[station]||station}　× 返回全网</button>}
      {mode==="stats"&&<StatusStrip data={v} go={t=>go(t,t==="overview"?1:t==="space"?2:0)}/>}
      {mode==="stations"&&<div className="switch-station">
        {[["live","同步对比"],["map","站点分布"],["neighbor","邻站分析"]].map(([k,t])=><button key={k} aria-pressed={stationTab===k} onClick={()=>setStationTab(k)}>{t}</button>)}
      </div>}
      {mode !== "stations" && (
        <div className="study-head">
          <button className="fold-nav" aria-label={compact?"展开图表侧栏":"收起图表侧栏"} aria-expanded={!compact} onClick={()=>collapse(!compact)}>{compact?<PanelLeftOpen size={18}/>:<PanelLeftClose size={18}/>}</button>
          <div className="analysis-tabs"  role="tablist" aria-label="分析图表分组">
          {[
            ["overview","概览",Activity],["space", "时空图谱", CalendarDays],
            ["features", "特征诊断", ChartScatter],
            ["outcomes", "异常分布", Activity],
          ].map(([id, label, Icon]) => {
            const I = Icon as typeof Activity;
            return (
              <button
                role="tab"
                aria-selected={tab === id}
                key={String(id)}
                onClick={() => go(String(id))}
              >
                <I size={16} />
                {String(label)}
              </button>
            );
          })}

        </div>
        <select className="quick-chart" aria-label="切换统计图表" value={tab+"-"+chart} onChange={e=>{
          const [group,index]=e.target.value.split("-");go(group,Number(index))
        }}>
          {Object.entries(sheets).map(([group,labels])=><optgroup key={group} label={groups[group]}>
            {labels.map((label,i)=><option key={label} value={group+"-"+i}>{groups[group]} · {label}</option>)}
          </optgroup>)}
        </select>
        <button className="expand-plot" aria-pressed={large} onClick={()=>enlarge(!large)}>{large?<Minimize2 size={16}/>:<Maximize2 size={16}/>}{large?'退出大图':'大图'}</button>
        <button className="all-charts" aria-expanded={catalog} onClick={()=>browse(!catalog)}><Layers3 size={16}/> {catalog?'返回图表':'全部图表'} <small>17</small></button>
        </div>
      )}
      <div className={mode==="stats"?"study-layout":"compare-layout"} data-compact={compact} data-catalog={catalog}>
      {mode==="stats"&&!catalog&&<nav className="chart-menu" aria-label={groups[tab]}>
        <div className="dawn-tree"><div>分析视图 <small>17</small></div>{Object.keys(groups).map((key,i)=>{const Icon=[LayoutGrid,MapIcon,ChartScatter,ChartPie][i];return <div key={key}><button aria-expanded={tab===key} onClick={()=>go(key,tab===key?chart:0)}><Icon size={18}/>{groups[key]}{key===tab?<ChevronDown size={15}/>:<ChevronRight size={15}/>}</button>{key===tab&&<div className="tree-leaves">{sheets[key].map((label,k)=><button key={label} aria-pressed={chart===k} onClick={()=>go(key,k)}>{label}</button>)}</div>}</div>})}</div>
       {sheets[tab].map((n,i)=>{const Icon=chartIcons[tab][i];return <button key={n} aria-label={n} title={n} aria-pressed={chart===i} onClick={()=>go(tab,i)}><Icon size={18}/><span>{n}</span></button>})}{tab==="outcomes"&&chart===1?<div className="network-stamp"><b>{station?names[station]:"当前站网"}</b><small>{v.stations.length} 个观测站 · UTC</small></div>:<ChartFact v={v} tab={tab} chart={chart} feature={feature}/>}</nav>}
      <div className="figure-stack" key={mode==='stats'?tab+chart+catalog:stationTab}>
      {mode==="stats"&&catalog?<div className="catalog-live">{Object.entries(sheets).map(([t,list])=><section key={t}><h3>{groups[t]}</h3>{list.map((n,i)=><button key={n} onClick={()=>go(t,i)}>{n} ↗</button>)}</section>)}</div>:<>
      {mode==="stats"&&tab==="overview"&&chart===0&&<WeatherBoard key={v.start+v.end+station+lane} v={v} network={reference} events={linked} open={onOpenEvent} zoom={zoom} station={station} select={setStation}/>}
      {mode==="stats"&&tab==="space"&&chart===0&&<Replay key={v.start+v.end+lane} v={reference} station={station} select={setStation} map={d=><StationMap replay data={d} selected={station} onStation={id=>setStation(id===station?"":id)}/>}/>}
      {mode==="stats"&&tab==="outcomes"&&chart===0&&<section className="panel hour-board"><h2>待核查记录 · 日期与小时</h2><HourMatrix key={v.start+v.end+station+lane} v={v} zoom={zoom}/></section>}
      {mode==="stations"&&stationTab==="live"&&<Synoptic cursorRef={cursorRef} events={linked} open={onOpenEvent} data={reference} station={station} color={stationColor} select={setStation}/>}
      {mode==="stats"&&tab==="overview"&&chart>0&&<DayOverview initial={chart===2?2:0} events={linked} open={onOpenEvent} key={chart+v.start+v.end+station+lane} data={v} station={station} color={stationColor} select={setStation} zoom={(start,end)=>updateScope({start,end})}/>}
      <div className="analytics-grid" key={[mode,tab,chart,...(tab==="space"&&chart===5?[]:[v.start,v.end,station,lane])].join("/")} aria-busy={busy}>
        {mode === "stations" ? (
          <>
            {stationTab==="map"&&<>
            <PlotPanel
              title="站点空间分布"
              note="点击站点聚焦，再次点击返回全网。虚线表示空间位置关系。"
            >
              <StationMap data={reference} selected={station} onStation={id=>setStation(id===station?"":id)} />
            </PlotPanel>
            <PlotPanel
              title="全网观测概况"
              note="同一时段和质检状态下的均温、范围与待核查占比"
            >
              <div className="station-summaries">
                {reference.stations.map((s, i) => (
                  <button key={s.id} aria-pressed={s.id===station} onClick={() => setStation(s.id===station?"":s.id)}>
                    <span>
                      <StationPhoto mini id={s.id}/><i style={{ background: stationColor(s.id) }} />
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
            </>}
            {stationTab==="neighbor"&&<NeighborView v={v} events={linked} open={onOpenEvent}>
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
                    syncId="station-comparison" syncMethod="value"
                    margin={{ left: -15, right: 12 }}
                  >
                    <CartesianGrid stroke="var(--rule)" vertical={false} />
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
                      animationDuration={380} isAnimationActive={!window.matchMedia("(prefers-reduced-motion: reduce)").matches}
                    />
                    <Line
                      dataKey="reference"
                      name="邻站参考"
                      stroke="var(--dim)"
                      strokeDasharray="4 3"
                      dot={false}
                      connectNulls={false}
                      animationDuration={380} isAnimationActive={!window.matchMedia("(prefers-reduced-motion: reduce)").matches}
                    />
                  </LineChart>
                </Frame>
              </PlotPanel>
            ))}</NeighborView>}
          </>
        ) : (
          <>
            {tab === "space" && (
              <>
                {chart===1&&trajectory}
                {chart===2&&<Calendar {...reader}/>}
                {chart===3&&<Heat {...reader}/>}
                {chart===4&&<Coverage {...reader}/>}
                {chart===5&&<Distribution data={v} events={linked} open={onOpenEvent} color={stationColor}/>}
              </>
            )}
            {tab === "features" && (
              <>
                {chart===1&&<PlotPanel
                  title="Spearman 特征相关性"
                  note="每对指标至少需要 6 条有效样本。常量和样本不足的格子留空。"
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
                    color={(n)=>blend("var(--cell-base)",n>=0?"var(--cell-high)":"var(--cell-low)",Math.abs(n))}
                    format={(n) => (Math.abs(n) < 0.05 ? 0 : n).toFixed(1)}
                  />
                </PlotPanel>}
                {chart===2&&<Completeness {...reader}/>}
                {chart===0&&<PlotPanel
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
                      <CartesianGrid stroke="var(--rule)" />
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
                        cursor={{ stroke: "var(--dim)" }}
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
                          animationDuration={380} isAnimationActive={!window.matchMedia("(prefers-reduced-motion: reduce)").matches}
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
                          onClick={() => onOpenEvent(selectedPoint.event_id!,linked.map(x=>x.id))}
                        >
                          进入对应事件复核
                        </button>
                      ) : (
                        <small>此记录未归入待复核事件。</small>
                      )}
                    </div>
                  )}
                </PlotPanel>}
                {chart===3&&<PlotPanel
                  title="风险分数分布"
                  note="每 0.1 分一组，按质检状态分别计算组内占比。"
                >
                  <Frame height={280}>
                    <LineChart
                      data={v.scores}
                      margin={{ left: -12, right: 14 }}
                    >
                      <CartesianGrid stroke="var(--rule)" vertical={false} />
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
                            animationDuration={380} isAnimationActive={!window.matchMedia("(prefers-reduced-motion: reduce)").matches}
                          />
                        ))}
                    </LineChart>
                  </Frame>
                </PlotPanel>}
              </>
            )}
            {tab === "outcomes" && (
              <>
                {chart===1&&<Structure {...reader} lanes={lanes} colors={laneColors} inspectRange={(id,from,to,status)=>updateScope({station:id,start:from,end:to,lane:status||lane,tab:"outcomes",chart:0})}/>}
                {(chart===2||chart===3)&&<Frequency {...reader} daily={chart===3}/>}
              </>
            )}
          </>
        )}
      </div>
      </>}
      </div></div>
      <footer className="study-footer">
      {linked.length>0 && <details className="linked-events">
        <summary>{v.sampled ? "抽样观测" : "本次筛选"}关联 {linked.length} 个事件</summary>
        <div>{linked.map(e=><button disabled={busy} key={e.id} onClick={()=>onOpenEvent(e.id,linked.map(x=>x.id))}>
          <b>{e.station}</b> {e.title} <small>{e.start.slice(5,16).replace("T"," ")} UTC ↗</small>
        </button>)}</div>
      </details>}
      <div className="data-caption">
        {networkPending ? <span role="status">正在加载全网参照…</span> : networkFailed ?
          <><span role="alert">全网参照加载失败，当前仅显示所选站</span><button onClick={()=>retryNetwork(n=>n+1)}>重试</button></> :
          <span>{compare && caption.stations.length+" 站 · "}{caption.bucket_hours} 小时聚合 · {number(caption.rows)} 条观测{caption.sampled?" · 散点已抽样":""}</span>}
        {compare && !networkFailed && <button disabled={busy||networkPending} onClick={exportComparison}><Download size={15}/> 下载对比数据</button>}
        {(!compare || station) && <button disabled={busy} onClick={()=>download(v,"气象智核_图表数据.json")}><Download size={15}/>
          {compare?"仅下载"+(names[station]||station)+"（"+number(v.rows)+" 条）":"下载图表数据"}
        </button>}
      </div>
      </footer>
      </section>
    </div>
  );
}

export default memo(Analytics);
