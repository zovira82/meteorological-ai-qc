import { useState, useEffect, useMemo, useRef, type ReactNode, type CSSProperties } from "react";
import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
  Cell,
} from "recharts";
import { CalendarDays, Thermometer, Grid2X2, ClipboardCheck, ChartPie, ChartColumn } from "lucide-react";
import type { VisualData as V } from "./Analytics";
import type { Event } from "./types";
import { api } from "./api";

type Props = {
  v: V;
  events: Event[];
  open: (id: string, ids?: string[]) => void;
  color: (id: string) => string;
  day: (date: string) => void;
  station: string;
  lane: string;
  from: string;
  to: string;
};
const hrs = Array.from({ length: 24 }, (_, i) => i),
  H = 3600000;
const hh = (h: number) => String(h).padStart(2, "0");
const temp = (v?: number | null) => (v == null ? "—" : v.toFixed(1) + "°C");
const pct = (n: number, d: number) => (d ? +((100 * n) / d).toFixed(1) + "%" : "—");
const dayOf = (t: number) => new Date(t).toISOString().slice(0, 10);
const tone = (c: string) => ({ "--hue": c }) as CSSProperties;
const axis = { fontSize: 11, fill: "var(--dim)" };
const tip = {
  background: "var(--surface)",
  borderRadius: 12,
  border: "1px solid var(--rule)",
  fontSize: 13,
  color: "var(--ink)",
};
const motion = () => !matchMedia("(prefers-reduced-motion: reduce)").matches;
function Panel({
  title,
  sub,
  icon: Icon,
  tools,
  children,
}: {
  title: string;
  sub: string;
  icon: typeof CalendarDays;
  tools?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="metric-sheet">
      <header>
        <div>
          <h2>
            <Icon size={19} />
            {title}
          </h2>
          <small>{sub}</small>
        </div>
        {tools}
      </header>
      {children}
    </section>
  );
}
function Switch({ labels, value, set }: { labels: string[]; value: number; set: (v: number) => void }) {
  return (
    <div className="read-switch">
      {labels.map((l, i) => (
        <button key={l} aria-pressed={i === value} onClick={() => set(i)}>
          {l}
        </button>
      ))}
    </div>
  );
}
function Links({ events, open }: Pick<Props, "events" | "open">) {
  return (
    <div className="read-links">
      {events.length === 0 ? (
        <small>没有匹配的事件</small>
      ) : (
        events.map((e) => (
          <button
            key={e.id}
            onClick={() =>
              open(
                e.id,
                events.map((x) => x.id),
              )
            }
          >
            <b>{e.station}</b> {e.title} ↗<small>{e.start.slice(5, 16).replace("T", " ")} UTC</small>
          </button>
        ))
      )}
    </div>
  );
}
// Long ranges use coarse buckets. Ask for the exact window before drawing individual hours.
function useWindow({ v, station, lane }: Props, start: string, end: string): { data?: V; error?: boolean } {
  const [result, save] = useState<{ key: string; data?: V; error?: boolean }>();
  const key = [start, end, station, lane].join("/");
  useEffect(() => {
    if (v.bucket_hours === 1) return;
    const c = new AbortController();
    // Each response spans at most eleven UTC days, keeping the backend bucket at one hour.
    const chunks: Promise<V>[] = [];
    for (let t = Date.parse(start); t <= Date.parse(end); t += 264 * H) {
      const q = new URLSearchParams({
        station,
        lane,
        start: dayOf(t),
        end: dayOf(Math.min(t + 240 * H, Date.parse(end))),
      });
      chunks.push(api<V>("analytics?" + q, undefined, c.signal));
    }
    Promise.all(chunks)
      .then((parts) => {
        if (!c.signal.aborted)
          save({ key, data: { ...v, series: parts.flatMap((part) => part.series ?? []), bucket_hours: 1 } });
      })
      .catch(() => {
        if (!c.signal.aborted) save({ key, error: true });
      });
    return () => c.abort();
  }, [v, key]);
  return v.bucket_hours === 1 ? { data: v } : result?.key === key ? result : {};
}
export function Coverage(p: Props) {
  const { v, from, to } = p;
  const months = Array.from(new Set(v.monthly.map((m) => m.month))).sort();
  const [hover, inspect] = useState<number>();
  const [month, choose] = useState(months.at(-1)!),
    [sid, select] = useState(v.stations[0].id),
    [week, setWeek] = useState(0),
    [focus, move] = useState<number>();
  const rows = v.monthly.filter((m) => m.month === month).sort((a, b) => (a.value ?? 0) - (b.value ?? 0));
  const observed = rows.reduce((n, m) => n + m.observed, 0),
    expected = rows.reduce((n, m) => n + m.expected, 0);
  const lo = Math.max(Math.floor(Date.parse(from) / H) * H, Date.parse(month + "-01"));
  const stop = new Date(month + "-01");
  stop.setUTCMonth(stop.getUTCMonth() + 1);
  const hi = Math.min(Math.floor(Date.parse(to) / H) * H + H, +stop);
  const first = Date.parse(dayOf(lo)) + week * 168 * H,
    last = Math.min(first + 168 * H, hi);
  const days = Array.from(
    { length: Math.max(0, Math.ceil((last - first) / 24 / H)) },
    (_, i) => first + i * 24 * H,
  );
  const { data, error } = useWindow(p, dayOf(lo), dayOf(hi - 1));
  const stations = v.stations;
  const values = useMemo(
    () => new Map(data?.series?.map((r) => [r.station + "/" + r.time, r.value])),
    [data],
  );
  const value = (id: string, time: number) => values.get(id + "/" + time);
  const times = days.flatMap((t) => hrs.map((h) => t + h * H)).filter((t) => t >= lo && t < hi);
  const missing = useMemo(
    () =>
      Array.from({ length: Math.max(0, (hi - lo) / H) }, (_, i) => lo + i * H).filter((t) =>
        stations.some((s) => values.get(s.id + "/" + t) == null),
      ),
    [lo, hi, values, stations],
  );
  const gaps = missing.filter((t) => t >= first && t < last);
  const target = focus ?? gaps[0] ?? times[0];
  const absent = stations.filter((s) => value(s.id, target) == null);
  const selected = stations.find((s) => s.id === sid) ?? stations[0];
  const date = dayOf(target),
    hour = new Date(target).getUTCHours();
  const next = missing.find((t) => t > target) ?? missing[0];
  const weekOf = (t: number) => Math.floor((t - Date.parse(dayOf(lo))) / (168 * H));
  const jump = (time: number) => {
    setWeek(weekOf(time));
    move(time);
    select(stations.find((s) => value(s.id, time) == null)?.id ?? sid);
  };
  const advance = (n: number) => {
    setWeek(week + n);
    move(undefined);
  };
  return (
    <Panel
      title="气温观测覆盖"
      icon={Grid2X2}
      sub={p.lane ? "仅统计符合质检筛选的记录 · UTC" : "按站点统计每小时是否有气温记录 · UTC"}
      tools={
        <div className="read-switch">
          {(week > 0 || last < hi) && (
            <button aria-label="前七天" disabled={!week} onClick={() => advance(-1)}>
              ‹
            </button>
          )}
          <select
            aria-label="覆盖月份"
            value={month}
            onChange={(e) => {
              choose(e.target.value);
              setWeek(0);
              move(undefined);
            }}
          >
            {months.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
          {(week > 0 || last < hi) && (
            <button aria-label="后七天" disabled={last >= hi} onClick={() => advance(1)}>
              ›
            </button>
          )}
        </div>
      }
    >
      <div className="cover-summary">
        <strong>{pct(observed, expected)}</strong>
        <span>所选时段覆盖率</span>
        <span>
          已记录 <b>{observed.toLocaleString()}</b> / {expected.toLocaleString()} 站时
        </span>
        <span>
          缺测 <b>{(expected - observed).toLocaleString()}</b> 站时
        </span>
        <div>
          <i />
          有记录　
          <i />
          缺测
        </div>
      </div>
      {!data ? (
        <p>{error ? "小时数据读取失败" : "正在读取逐小时记录…"}</p>
      ) : (
        <>
          <div className="cover-scroll">
            <div
              className="cover-map"
              onPointerLeave={() => inspect(undefined)}
              style={{ "--days": days.length } as CSSProperties}
            >
              <div className="cover-line cover-labels">
                <span>站点</span>
                {days.map((t) => (
                  <span key={t} data-hover={hover != null && dayOf(hover) === dayOf(t)}>
                    {dayOf(t).slice(5).replace("-", " / ")}
                    {hover != null && dayOf(hover) === dayOf(t)
                      ? " · " + hh(new Date(hover).getUTCHours()) + "时"
                      : ""}
                  </span>
                ))}
                <span>月内覆盖率</span>
              </div>
              {stations.map((s) => {
                const record = rows.find((r) => r.station === s.id);
                return (
                  <div className="cover-line" key={s.id} data-current={selected === s}>
                    <button className="cover-site" onClick={() => select(s.id)}>
                      {s.name}
                    </button>
                    {days.map((t) => (
                      <div className="cover-day" key={t}>
                        {hrs.map((h) => {
                          const time = t + h * H,
                            x = value(s.id, time),
                            label =
                              s.name +
                              " " +
                              dayOf(time) +
                              " " +
                              hh(h) +
                              ":00 · " +
                              (x == null ? "缺测" : temp(x));
                          return time < lo || time >= hi ? (
                            <i key={h} />
                          ) : (
                            <button
                              key={h}
                              aria-label={label}
                              title={label}
                              data-current={time === target}
                              data-hover={time === hover}
                              onPointerEnter={(e) => {
                                if (e.pointerType === "mouse") inspect(time);
                              }}
                              data-gap={x == null}
                              tabIndex={time === target ? 0 : -1}
                              onClick={() => {
                                move(time);
                                select(s.id);
                              }}
                              onKeyDown={(ev) => {
                                if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") {
                                  ev.preventDefault();
                                  const next =
                                    times[times.indexOf(time) + (ev.key === "ArrowRight" ? 1 : -1)];
                                  if (next != null) {
                                    move(next);
                                    const el = ev.currentTarget;
                                    requestAnimationFrame(() =>
                                      el
                                        .closest(".cover-line")
                                        ?.querySelector<HTMLButtonElement>("[data-current=true]")
                                        ?.focus(),
                                    );
                                  }
                                }
                              }}
                            />
                          );
                        })}
                      </div>
                    ))}
                    <span>
                      <b>{record?.value ?? "—"}%</b>
                      <small>
                        {record?.observed} / {record?.expected}
                      </small>
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
          <div className="cover-focus">
            <div>
              <small>
                {date}　{hh(hour)}:00 UTC
              </small>
              <h3>
                {absent.length
                  ? absent.length + " 站" + (absent.length > 1 ? "同时" : "") + "缺测"
                  : "各站均有记录"}
              </h3>
              {missing.length > 0 && (
                <button onClick={() => jump(next)}>
                  {missing.length > 1 ? "下一缺测时次 →" : "定位缺测时次"}
                </button>
              )}
            </div>
            <div>
              <h3>
                {selected.name} <small>前后两小时</small>
              </h3>
              <div className="cover-zoom">
                {[-2, -1, 0, 1, 2].map((offset) => {
                  const t = target + offset * H,
                    x = value(sid, t),
                    within = t >= lo && t < hi;
                  return (
                    <button
                      key={offset}
                      disabled={!within}
                      data-at={!offset}
                      onClick={() => {
                        setWeek(weekOf(t));
                        move(t);
                      }}
                    >
                      <small>{hh(new Date(t).getUTCHours())}:00</small>
                      <b>{within ? (x == null ? "缺测" : temp(x)) : "—"}</b>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </>
      )}
    </Panel>
  );
}
export function Heat({ v, color }: Props) {
  const [numbers, set] = useState(0);
  const samples = v.heat.filter((c) => c.value != null).sort((a, b) => b.value! - a.value!);
  const [site, choose] = useState(samples[0]?.station_id ?? v.stations[0].id),
    [hour, focus] = useState(samples[0]?.hour ?? 0);
  const high = samples[0]?.value ?? 0,
    low = samples.at(-1)?.value ?? 0;
  const index = new Map(v.heat.map((c) => [c.station_id + "/" + c.hour, c]));
  const at = (id: string, h: number) => index.get(id + "/" + h);
  const active = v.stations.find((s) => s.id === site) ?? v.stations[0];
  const curve = hrs.map((h) => ({ h, value: at(site, h)?.value ?? null }));
  function paint(x?: number | null) {
    if (x == null) return "var(--rule)";
    const t = high === low ? 0.5 : (x - low) / (high - low);
    return (
      "color-mix(in oklab," +
      (t < 0.5 ? "#388ac8" : "#efa054") +
      " " +
      Math.abs(2 * t - 1) * 100 +
      "%,#a6e6da)"
    );
  }
  return (
    <Panel
      title="小时均温"
      icon={Thermometer}
      sub={"UTC · " + (samples.length ? temp(low) + " 至 " + temp(high) : "暂无气温数据")}
      tools={<Switch labels={["色阶", "数值"]} value={numbers} set={set} />}
    >
      <div className="read-scroll">
        <div className="hour-grid" data-numbers={numbers}>
          <small>站点</small>
          {hrs.map((h) => (
            <small key={h} data-on={hour === h}>
              {hh(h)}
            </small>
          ))}
          {v.stations.map((s) => (
            <div className="slot-line" key={s.id}>
              <b data-on={s.id === site}>{s.name}</b>
              {hrs.map((h) => {
                const c = at(s.id, h),
                  label = s.name + " " + hh(h) + " 时 " + temp(c?.value) + " · " + (c?.count ?? 0) + " 条";
                const show = () => {
                  choose(s.id);
                  focus(h);
                };
                return (
                  <button
                    key={h}
                    aria-label={label}
                    title={label}
                    style={tone(paint(c?.value))}
                    onPointerEnter={(e) => {
                      if (e.pointerType === "mouse") show();
                    }}
                    onClick={show}
                    onFocus={show}
                    data-on={h === hour}
                    aria-pressed={s.id === site && h === hour}
                  >
                    {numbers ? (c?.value?.toFixed(1) ?? "—") : ""}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <div className="heat-detail">
        <div>
          <h3>
            {active.name} · 24 小时均温 <small>{hh(hour)}:00 UTC</small>
          </h3>
          <div style={{ height: 124 }}>
            <ResponsiveContainer>
              <ComposedChart data={curve} margin={{ left: -22, right: 16, top: 10 }}>
                <CartesianGrid vertical={false} stroke="var(--rule)" />
                <XAxis dataKey="h" tick={axis} interval={3} />
                <YAxis tick={axis} domain={["auto", "auto"]} unit="°" />
                <ReferenceLine x={hour} stroke="var(--tone)" strokeDasharray="4 3" />
                <Line
                  dataKey="value"
                  stroke={color(site)}
                  strokeWidth={2.4}
                  isAnimationActive={false}
                  dot={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div>
          <h3>
            同一时刻 <small>均温 / 样本数</small>
          </h3>
          {v.stations.map((s) => (
            <button key={s.id} onClick={() => choose(s.id)} aria-pressed={s.id === site}>
              {s.name}
              <b>{temp(at(s.id, hour)?.value)}</b>
              <small>{at(s.id, hour)?.count ?? 0} 条</small>
            </button>
          ))}
        </div>
      </div>
    </Panel>
  );
}
type Bin = { label: string; total: number; flagged: number; rate: number | null; temp?: number | null };
function Bars({
  items,
  mode,
  select,
  active,
}: {
  items: Bin[];
  mode: number;
  select?: (i: number) => void;
  active?: number;
}) {
  const thermal = mode === 3;

  return (
    <div className="read-bars" data-action={!!select}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart
          data={items}
          onClick={(state) => {
            const i = Number(state?.activeTooltipIndex);
            if (state?.activeTooltipIndex != null && items[i]) select?.(i);
          }}
          margin={{ left: -16, right: 4, top: 14 }}
        >
          <CartesianGrid vertical={false} stroke="var(--rule)" />
          <XAxis dataKey="label" minTickGap={16} tick={axis} tickLine={false} axisLine={false} />
          <YAxis tick={axis} allowDecimals={false} hide={mode === 1} axisLine={false} tickLine={false} />
          {mode !== 0 && (
            <YAxis
              yAxisId="second"
              orientation="right"
              tick={axis}
              axisLine={false}
              tickLine={false}
              unit={thermal ? "°" : "%"}
              domain={thermal ? ["auto", "auto"] : [0, 100]}
              width={48}
            />
          )}
          <Tooltip cursor={{ fill: "var(--tone)", fillOpacity: 0.06 }} contentStyle={tip} />
          {mode !== 1 && !thermal && (
            <Bar
              name="观测总数"
              dataKey="total"
              fill="var(--series-b)"
              fillOpacity={0.55}
              radius={[5, 5, 0, 0]}
              maxBarSize={42}
              animationDuration={420}
              isAnimationActive={motion()}
            />
          )}
          {mode !== 1 && (
            <Bar
              name="待核查"
              dataKey="flagged"
              maxBarSize={36}
              radius={[5, 5, 0, 0]}
              fill="var(--caution)"
              animationDuration={440}
              isAnimationActive={motion()}
            >
              {items.map((r, i) => (
                <Cell key={i} fillOpacity={active === undefined || i === active ? 1 : 0.62} />
              ))}
            </Bar>
          )}
          {mode !== 0 && (
            <Line
              yAxisId="second"
              name={thermal ? "平均气温" : "待核查占比"}
              dataKey={thermal ? "temp" : "rate"}
              unit={thermal ? "°C" : "%"}
              strokeWidth={2.5}
              stroke="var(--tone)"
              dot={items.length <= 32 ? { r: 3 } : false}
              activeDot={{ r: 5 }}
              animationDuration={450}
              isAnimationActive={motion()}
            />
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
export function Calendar(p: Props) {
  const { v, events, open } = p;
  const best = v.daily.reduce((a, b) => (b.flagged > a.flagged ? b : a));
  const [date, choose] = useState(best.day);
  const d = v.daily.find((x) => x.day === date)!;
  const { data, error } = useWindow(p, date, date);
  const bins = useMemo(
    () =>
      hrs.map((h) => {
        const group = data?.series?.filter((r) => r.time === Date.parse(date) + h * H) ?? [];
        const n = group.reduce((a, b) => a + (b.count || 0), 0);
        return {
          label: hh(h),
          total: n,
          flagged: group.reduce((a, b) => a + (b.flagged || 0), 0),
          rate: null,
          temp: n ? +(group.reduce((a, b) => a + (b.value ?? 0) * b.count, 0) / n).toFixed(1) : null,
        };
      }),
    [date, data],
  );
  const matches = events.filter((e) => e.start.slice(0, 10) <= date && e.end.slice(0, 10) >= date);
  const long = v.daily.length > 7;
  const grid = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const box = grid.current,
      selected = box?.querySelector<HTMLElement>("[aria-pressed=true]");
    if (!box || !selected) return;
    const rect = selected.getBoundingClientRect(),
      viewport = box.getBoundingClientRect();
    if (rect.bottom > viewport.bottom || rect.top < viewport.top)
      box.scrollTop += rect.top - viewport.top - box.clientHeight / 2 + rect.height / 2;
    if (rect.right > viewport.right || rect.left < viewport.left) box.scrollLeft += rect.left - viewport.left;
  }, [date]);
  return (
    <Panel
      title="异常日历"
      icon={CalendarDays}
      sub="按天查看待核查占比和条数 · UTC"
      tools={<button onClick={() => choose(best.day)}>定位最多的一天</button>}
    >
      <div
        ref={grid}
        className="read-days"
        data-long={long}
        style={{ "--days": Math.max(3, v.daily.length) } as CSSProperties}
      >
        {long && ["一", "二", "三", "四", "五", "六", "日"].map((w) => <small key={w}>周{w}</small>)}
        {v.daily.map((x, i) => (
          <button
            key={x.day}
            title={x.day}
            disabled={!x.total}
            aria-pressed={x.day === date}
            onClick={() => choose(x.day)}
            style={{
              gridColumnStart: long && !i ? ((new Date(x.day).getUTCDay() + 6) % 7) + 1 : undefined,
              background: "color-mix(in srgb,var(--caution) " + (x.rate ?? 0) * 0.7 + "%,var(--fog))",
            }}
          >
            <span>{x.day.slice(5)}</span>
            <b>{x.rate == null ? "—" : x.rate + "%"}</b>
            {!long && (
              <small>
                {x.flagged} / {x.total} 条
              </small>
            )}
          </button>
        ))}
      </div>
      <div className="read-pair">
        <div>
          <h3>
            {date} · {d.flagged} 条待核查 <small>橙柱为待核查数，折线为均温</small>
          </h3>
          {data ? <Bars mode={3} items={bins} /> : <p>{error ? "无法读取时次" : "读取时次中…"}</p>}
        </div>
        <aside>
          <h3>
            当日相关事件 <button onClick={() => p.day(date)}>查看矩阵 ↗</button>
          </h3>
          <Links events={matches} open={open} />
        </aside>
      </div>
    </Panel>
  );
}
export function Completeness({ v }: Props) {
  const [sort, change] = useState(0),
    [selected, pick] = useState("");
  const rows = [...v.completeness];
  const groups = [
    ["temp_c", "dewpoint_c", "wind_ms", "pressure_hpa", "precip_mm"],
    ["support_index", "neighbor_residual", "run_hours"],
    ["model_probability", "stuck_score", "drift_score"],
  ];
  const current =
    rows.find((r) => r.key === selected) ?? rows.reduce((a, b) => (b.missing > a.missing ? b : a));
  const group = (key: string) =>
    ["气象观测", "时空特征", "模型评分"][groups.findIndex((g) => g.includes(key))];
  if (sort) rows.sort((a, b) => b.missing - a.missing);
  return (
    <Panel
      icon={ClipboardCheck}
      title="要素完整率"
      sub={v.rows.toLocaleString() + " 条观测 · 每项独立统计"}
      tools={<Switch labels={["按类别", "缺测优先"]} value={sort} set={change} />}
    >
      <div className="read-pair">
        <div className="read-list quality">
          <div className="quality-row">
            <small>指标</small>
            <small>完整率</small>
            <small>有效</small>
            <small>缺测</small>
            <small>占比</small>
          </div>
          {rows.map((r, i) => (
            <button
              className="quality-row"
              data-new={!sort && i > 0 && group(r.key) !== group(rows[i - 1].key)}
              key={r.key}
              aria-pressed={current === r}
              onClick={() => pick(r.key)}
              style={tone(!r.valid ? "var(--risk)" : r.missing ? "var(--caution)" : "var(--tone)")}
            >
              <span>{r.name}</span>
              <span className="meter">
                <i style={{ width: r.value + "%" }} />
              </span>
              <span>{r.valid}</span>
              <b>{r.missing}</b>
              <span>{r.value}%</span>
            </button>
          ))}
        </div>
        <aside>
          <small>{group(current.key)}</small>
          <h2>{current.name}</h2>
          <strong className="read-number">{current.value}%</strong>
          <p>
            {!current.valid
              ? "本次筛选中没有可用的" + current.name + "记录。"
              : current.missing
                ? "有 " + current.missing + " 条记录缺少" + current.name + "。"
                : "所有记录都有" + current.name + "。"}
          </p>
          {current.key === "precip_mm" && !current.valid && <p>无法据此判断是否降水。</p>}
          <div className="read-note">
            完整 {rows.filter((r) => !r.missing).length} 项　部分缺测{" "}
            {rows.filter((r) => r.valid && r.missing).length} 项
            <small>
              无有效值　
              {rows
                .filter((r) => !r.valid)
                .map((r) => r.name)
                .join("、") || "无"}
            </small>
          </div>
        </aside>
      </div>
    </Panel>
  );
}
export { Structure } from "./QualityStructure";
export function Frequency({ v, events, open, day, daily }: Props & { daily: boolean }) {
  const [mode, set] = useState(2);
  const bins: Bin[] = (daily ? v.daily : v.hourly).map((x) => ({
    ...x,
    label: "day" in x ? x.day : hh(x.hour) + ":00",
    rate: x.total ? +((x.flagged / x.total) * 100).toFixed(1) : null,
  }));
  const [idx, pick] = useState(bins.indexOf(bins.reduce((a, b) => (b.flagged > a.flagged ? b : a))));
  const current = bins[idx];
  const ids = new Set(v.points.filter((r) => new Date(r.time).getUTCHours() === idx).map((r) => r.event_id));
  const matches = events.filter((e) =>
    daily ? e.start.slice(0, 10) <= current.label && e.end.slice(0, 10) >= current.label : ids.has(e.id),
  );
  return (
    <Panel
      title={daily ? "每日待核查分布" : "逐小时待核查分布"}
      icon={ChartColumn}
      sub={
        [
          "蓝柱为观测总数，橙柱为待核查条数",
          "折线为待核查占比",
          "蓝柱为观测总数，橙柱为待核查条数，折线为占比",
        ][mode]
      }
      tools={<Switch labels={["条数", "占比", "叠加"]} value={mode} set={set} />}
    >
      <div className="read-pair">
        <div>
          <Bars mode={mode} items={bins} active={idx} select={pick} />
          <div className="read-steps">
            <button disabled={!idx} onClick={() => pick(idx - 1)}>
              ‹
            </button>
            <select aria-label="查看时段" value={idx} onChange={(e) => pick(+e.target.value)}>
              {bins.map((r, i) => (
                <option key={i} value={i}>
                  {r.label} UTC
                </option>
              ))}
            </select>
            <button disabled={idx === bins.length - 1} onClick={() => pick(idx + 1)}>
              ›
            </button>
          </div>
        </div>
        <aside>
          <h3>{current.label} UTC</h3>
          <strong className="read-number">{pct(current.flagged, current.total)}</strong>
          <p>
            {current.total} 条中有 {current.flagged} 条待核查
          </p>
          {daily && (
            <button disabled={!current.total} onClick={() => day(current.label)}>
              查看当日矩阵 ↗
            </button>
          )}
          <small>{v.sampled && !daily ? "抽样关联事件" : "相关事件"}</small>
          <Links events={matches} open={open} />
        </aside>
      </div>
    </Panel>
  );
}
