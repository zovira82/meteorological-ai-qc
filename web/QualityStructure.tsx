import { useId, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type { VisualData } from "./Analytics";
import type { Event } from "./types";

function Spark({ values }: { values: number[] }) {
  const id = useId(),
    max = Math.max(...values, 1);
  const coords = values.map((n, i) => [3 + (108 * i) / Math.max(values.length - 1, 1), 37 - (32 * n) / max]);
  const end = coords.at(-1);
  return (
    end && (
      <svg aria-hidden viewBox="0 0 115 44">
        <defs>
          <linearGradient id={id} x2="0" y2="1">
            <stop stopColor="currentColor" stopOpacity=".27" />
            <stop offset="1" stopColor="currentColor" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={`M${coords.join(" L")}V43H3Z`} fill={`url(#${id})`} />
        <polyline
          points={coords.join(" ")}
          stroke="currentColor"
          strokeWidth="2.3"
          strokeLinejoin="round"
          fill="none"
        />
        <circle cx={end[0]} cy={end[1]} r="3" fill="currentColor" />
      </svg>
    )
  );
}
const stamp = (s: string) => s.slice(5, 16).replace("T", " ");
const pct = (n: number, total: number) => ((100 * n) / total).toFixed(1);
type Props = {
  v: VisualData;
  events: Event[];
  open: (id: string, ids?: string[]) => void;
  inspectRange: (station:string, start:string, end:string, lane:string) => void;
  lanes: Record<string, string>;
  colors: Record<string, string>;
};
export function Structure({ v, events, open, inspectRange, lanes, colors }: Props) {
  const [percent, setPercent] = useState(true),
    [lane, setLane] = useState(""),
    [site, select] = useState(""),
    [page, setPage] = useState(0);
  const stations = useMemo(() => [...v.stations].sort((a, b) => b.flagged - a.flagged), [v]);
  const station = stations.find((s) => s.id === site) ?? stations[0];
  const keys = Object.keys(lanes),
    limit = percent ? 100 : Math.max(...stations.map((s) => s.rows)),
    label = lanes[lane] || "待核查";
  const { bins, related } = useMemo(() => {
    const size = Math.max(1, Math.ceil(v.daily.length / 10));
    const bins = Array.from({ length: Math.ceil(v.daily.length / size) }, (_, i) => ({
      day: v.daily[i * size].day,
      end: v.daily[Math.min((i + 1) * size, v.daily.length) - 1].day,
      n: 0,
    }));
    const days = new Map(v.daily.map((s, i) => [s.day, bins[Math.floor(i / size)]])),
      ids = new Set<string>();
    for (const r of v.points) {
      if (station.id !== r.station_id || (lane ? r.lane !== lane : r.lane === "retain")) continue;
      if (r.event_id) ids.add(r.event_id);
      const bin = days.get(r.time.slice(0, 10));
      if (bin) bin.n++;
    }
    return {
      bins,
      related: events.filter((e) => ids.has(e.id)).sort((a, b) => b.start.localeCompare(a.start)),
    };
  }, [v, events, station, lane]);
  const pages = Math.max(1, Math.ceil(related.length / 3)),
    current = Math.min(page, pages - 1);
  const max = Math.max(1, ...bins.map((b) => b.n));
  const stats = [
    ["观测总数", v.rows.toLocaleString(), "条", "total"],
    ["待核查观测", v.flagged.toLocaleString(), "条", "flagged"],
    ["待核查占比", pct(v.flagged, v.rows), "%", "rate"],
  ] as const;
  return (
    <section className="aurora qc-board">
      <div className="au-row">
        <h2>质检结构</h2>
        <div className="au-toggle">
          {["条数", "占比"].map((text, i) => (
            <button key={text} aria-pressed={percent === !!i} onClick={() => setPercent(!!i)}>
              {text}
            </button>
          ))}
        </div>
      </div>
      <div className="qc-kpi">
        {stats.map(([title, n, unit, k]) => (
          <div key={k} title="按日变化">
            <div>
              <small>{title}</small>
              <strong>
                {n}
                <em>{unit}</em>
              </strong>
            </div>
            <Spark values={v.daily.map((s) => s[k] ?? 0)} />
          </div>
        ))}
      </div>
      <div className="au-row qc-key">
        <h3>各站观测构成</h3>
        <div>
          {keys.map((k) => (
            <button
              key={k}
              aria-pressed={lane === k}
              onClick={() => {
                setLane(k === lane ? "" : k);
                setPage(0);
              }}
            >
              <i style={{ background: colors[k] }} />
              {lanes[k]} {v.lanes[k] || 0}
            </button>
          ))}
        </div>
      </div>
      <div className="qc-row qc-label">
        <span>站点</span>
        <div>
          {[0, 0.25, 0.5, 0.75, 1].map((t) => (
            <span key={t}>
              {Math.round(limit * t)}
              {percent ? "%" : ""}
            </span>
          ))}
        </div>
        <span>{label}</span>
        <span>{percent ? "占比" : "总记录"}</span>
      </div>
      <div className="qc-rows">
        {stations.map((s) => {
          const n = lane ? Number(s[lane] || 0) : s.flagged;
          const activate = () => {
            select(s.id);
            setPage(0);
          };
          return (
            <div className="qc-row" key={s.id} data-on={s === station}>
              <button aria-pressed={s === station} title={s.name} onClick={activate}>
                {s.name}
              </button>
              <div className="qc-track">
                {keys.map(
                  (k) =>
                    Number(s[k]) > 0 && (
                      <button
                        key={k}
                        aria-label={s.name + lanes[k] + s[k] + " 条"}
                        title={lanes[k] + " " + s[k] + " 条"}
                        onClick={() => {
                          activate();
                          setLane(lane === k && s === station ? "" : k);
                        }}
                        style={{
                          width: (100 * Number(s[k])) / (percent ? s.rows : limit) + "%",
                          background: colors[k],
                          opacity: lane && lane !== k ? 0.25 : 1,
                        }}
                      />
                    ),
                )}
              </div>
              <span>{n} 条</span>
              <b>{percent ? pct(n, s.rows) + "%" : s.rows + " 条"}</b>
            </div>
          );
        })}
      </div>
      <div className="qc-focus">
        <div>
          <div className="au-row">
            <h3>
              {station.name} · {label}趋势
            </h3>
            <small>{v.sampled ? "抽样 · " : "单位 · "}条</small>
          </div>
          <div className="qc-spark" key={station.id + lane}>
            {bins.map((b) => (
              <button
                key={b.day}
                onClick={() => inspectRange(station.id, b.day, b.end, lane)}
                title={
                  b.day === b.end ? "查看 " + station.name + " " + b.day + " 矩阵" : b.day + " 至 " + b.end + " 共 " + b.n + " 条"
                }
              >
                <b>{b.n}</b>
                <i style={{ height: Math.max(1, (56 * b.n) / max) + "%" }} />
                <small>{b.day.slice(5).replace("-", "/")}</small>
              </button>
            ))}
          </div>
        </div>
        <div>
          <div className="au-row">
            <h3>
              {v.sampled ? "抽样关联事件" : "关联事件"} <small>{related.length} 件</small>
            </h3>
            {pages > 1 && (
              <div className="qc-pages">
                <button disabled={!current} aria-label="上一页" onClick={() => setPage(current - 1)}>
                  <ChevronLeft size={16} />
                </button>
                {current + 1} / {pages}
                <button
                  aria-label="下一页"
                  disabled={current + 1 === pages}
                  onClick={() => setPage(current + 1)}
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            )}
          </div>
          {related.slice(current * 3, current * 3 + 3).map((e) => (
            <button
              key={e.id}
              className="qc-event"
              onClick={() =>
                open(
                  e.id,
                  related.map((x) => x.id),
                )
              }
            >
              <span data-warm={e.category !== "weather"}>{e.title}</span>
              <time>
                {stamp(e.start)}
                {e.end !== e.start &&
                  " — " + (e.start.slice(0, 10) === e.end.slice(0, 10) ? e.end.slice(11, 16) : stamp(e.end))}
              </time>
              <small>{e.count} 条</small>
              <ChevronRight size={15} />
            </button>
          ))}
          {!related.length && <p>当前站点与状态没有关联事件。</p>}
        </div>
      </div>
    </section>
  );
}
