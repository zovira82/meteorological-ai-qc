import { TraceBoard, StationBanner } from "./TraceBoard";
import { useEffect, useState } from "react";
import {
  Database,
  ScanLine,
  ChartSpline,
  MapPinned,
  Layers,
  Images,
  ClipboardCheck,
  ArrowUpRight,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ReferenceArea,
  CartesianGrid,
  ReferenceLine,
} from "recharts";
import { api } from "./api";
import type { Dataset, Detail } from "./types";

const tests: Record<string, string> = {
  trend: "连续变化",
  hampel: "Hampel 离群检测",
  cusum: "累计偏移",
  fusion: "融合筛查",
};
const stages = ["原始观测", "规则检查", "时间变化", "邻站对照", "模型评分", "图像与研判", "人工复核"];
const icons = [Database, ScanLine, ChartSpline, MapPinned, Layers, Images, ClipboardCheck];
const stamp = (t: string) => t.slice(5, 16).replace("T", " ");
const reading = (x: number | null | undefined) => (x == null ? "缺测" : x.toFixed(1) + "°C");
type Photo = { id: string; filename: string; status: string };
export function CasePath({
  data,
  open,
  demo,
  locked,
  selected,
}: {
  data: Dataset | null;
  open: (id: string, ids?: string[], stage?: string) => void;
  demo: () => void;
  locked: boolean;
  selected: string;
}) {
  const [id, set] = useState(selected),
    [at, pick] = useState(0),
    [detail, show] = useState<Detail>(),
    [error, fail] = useState(""),
    [photos, images] = useState<Photo[]>([]);
  const [row, mark] = useState(0),
    [neighbor, compare] = useState("");
  const [photoError, notify] = useState(false);
  const [loadingPhotos,loading]=useState(true);
  const events = data?.events ?? [];
  const e = events.find((x) => x.id === id) ?? events.find((x) => x.ai) ?? events[0];
  const eid = e?.id;
  useEffect(() => {
    const c = new AbortController();
    show(undefined);
    images([]);
    fail("");
    mark(0);
    compare("");
    notify(false);
    loading(true);
    if (!eid) return;
    api<Detail>("event?id=" + encodeURIComponent(eid), undefined, c.signal)
      .then((d) => {
        if (!c.signal.aborted) {
          show(d);
          const deltas = d.observations.map((r) =>
            r.temp_c == null || r.neighbor_temp_v2 == null ? -1 : Math.abs(r.temp_c - r.neighbor_temp_v2),
          );
          mark(Math.max(0, deltas.indexOf(Math.max(...deltas))));
        }
      })
      .catch((err) => {
        if (!c.signal.aborted) fail(err.message);
      });
    api<Photo[]>("documents?event_id=" + encodeURIComponent(eid), undefined, c.signal)
      .then((d) => {
        if (!c.signal.aborted) images(d);
      })
      .catch(() => {
        if (!c.signal.aborted) notify(true);
      }).finally(()=>{if(!c.signal.aborted)loading(false)});
    return () => c.abort();
  }, [eid, data?.digest, data?.fusion_scan, data?.trend_scan]);
  if (!e)
    return (
      <section className="panel path-empty">
        <h2>一条异常读数是怎么发现的？</h2>
        <p>
          {data
            ? "当前批次没有待核查事件。可先查看下方的四站案例。"
            : "载入四站示例，可沿着真实观测查看各项检查和已有的复核记录。"}
        </p>
        {!data && (
          <button disabled={locked} className="primary" onClick={demo}>
            载入京津冀示例
          </button>
        )}
      </section>
    );
  const d = detail?.event.id === eid ? detail : null;
  const obs = d?.observations ?? [],
    history = d?.history?.length ? d.history : obs;
  const points = history
    .map((r) => ({
      ...r,
      t: Date.parse(r.time),
      delta: r.temp_c != null && r.neighbor_temp_v2 != null ? r.temp_c - r.neighbor_temp_v2 : null,
    }))
    .sort((a, b) => a.t - b.t);
  const ticks = points
    .filter((_, i) => i % Math.max(1, Math.ceil((points.length - 1) / 4)) === 0)
    .map((p) => p.t);
  const values = obs.flatMap((r) => (r.temp_c == null ? [] : [r.temp_c]));
  const diff = obs.flatMap((r) =>
    r.temp_c == null || r.neighbor_temp_v2 == null ? [] : [r.temp_c - r.neighbor_temp_v2],
  );
  const peak = diff.sort((a, b) => Math.abs(b) - Math.abs(a))[0];
  const scores = obs.flatMap((r) => (r.model_probability == null ? [] : [r.model_probability]));
  const gaps = points
    .slice(1)
    .flatMap((p, i) =>
      p.t - points[i].t > 5400000
        ? [{ ...p, t: p.t - 1, temp_c: null, neighbor_temp_v2: null, delta: null }]
        : [],
    );
  const alg = Object.entries(d?.diagnostics.algorithms ?? {});
  const report = d?.report?.result,
    review = e.review ?? d?.reviews?.at(-1);
  const brief = [
    e.count + " 条",
    e.hard ? "触及硬约束" : "未触及硬约束",
    e.duration_hours + " 小时",
    peak == null ? "无配对" : reading(peak),
    scores.length ? Math.max(...scores).toFixed(3) : "无分数",
    d?.documents_changed ? "资料已变更" : report ? "已有报告" : "未调查",
    review ? "已保存" : "待复核",
  ];
  const metrics = d?.diagnostics.computed_metrics;
  const selectedRow = obs[Math.min(row, obs.length - 1)];
  const neighbors = d?.diagnostics.neighbor_observations ?? [];
  const ids = [...new Set(neighbors.map((n) => n.station_id).filter(Boolean))];
  const stationName = (id?: string) => data?.stations.find((s) => s.id === id)?.name ?? id;
  const nearby = new Map(
    neighbors.filter((n) => n.station_id === neighbor).map((n) => [Date.parse(n.time), n.temp_c]),
  );
  const chart = [...points, ...gaps]
    .sort((a, b) => a.t - b.t)
    .map((r) => ({ ...r, nearby: nearby.get(r.t) ?? null }));
  const inclusion =
    e.category === "weather"
      ? "这 " + e.count + " 条读数被标记为极端天气候选，需核对周边站点是否也有变化。"
      : e.hard
        ? "记录中有硬约束标记，已进入异常队列。"
        : "初筛或补充筛查标记了 " + e.count + " 条疑点，归为“" + e.title + "”。";
  const peakRow = obs.find(
    (r) => r.temp_c != null && r.neighbor_temp_v2 != null && r.temp_c - r.neighbor_temp_v2 === peak,
  );
  const label = [
    "事件记录",
    "入选依据",
    "气温变化",
    "同一时刻的站点气温",
    "逐条模型评分",
    "现场资料",
    "复核记录",
  ][at];
  return (
    <section className="panel case-path" data-board={at === 0 || at === 4}>
      <div className="path-heading">
        <select aria-label="回溯事件" value={eid} onChange={(ev) => set(ev.target.value)}>
          {events.map((o) => (
            <option key={o.id} value={o.id}>
              {o.station} · {o.title}　{stamp(o.start)}
            </option>
          ))}
        </select>
        <div className="trace-arrows">
          {[-1, 1].map((step) => (
            <button
              key={step}
              aria-label={step < 0 ? "上一事件" : "下一事件"}
              onClick={() => set(events[(events.indexOf(e) + step + events.length) % events.length].id)}
            >
              {step < 0 ? "‹" : "›"}
            </button>
          ))}
        </div>
        <button onClick={() => open(e.id)}>
          进入事件 <ArrowUpRight size={15} />
        </button>
      </div>
      <div className="path-nodes">
        {stages.map((title, i) => {
          const Icon = icons[i];
          return (
            <button key={title} title={brief[i]} aria-pressed={at === i} onClick={() => pick(i)}>
              <Icon size={19} />
              <b>{title}</b>
              <small>{d ? brief[i] : "…"}</small>
            </button>
          );
        })}
      </div>
      {!d ? (
        <p>{error || "读取事件记录…"}</p>
      ) : at === 0 || at === 4 ? (
        <TraceBoard key={eid} detail={d} score={at === 4} row={row} mark={mark} pick={pick} />
      ) : (
        <div className="path-body" data-proof={at} key={at + "-" + eid}>
          <div className="proof-view">
            <h3>
              {label}
              <small>
                {stamp(e.start)} — {stamp(e.end)} UTC
              </small>
            </h3>
            {at === 1 && (
              <div className="proof-checks">
                <p>{inclusion}</p>
                <small>同站、同类的相邻标记相隔不超过 3 小时，合并为一次事件。</small>
                <h4>事件时段内的温差检查</h4>
                {alg.map(([k, z]) => (
                  <div key={k}>
                    <b>{tests[k] ?? k}</b>
                    <span>最高分 {z.max_score.toFixed(3)}</span>
                    <strong>{z.flagged_observations ? z.flagged_observations + " 条触发" : "未触发"}</strong>
                  </div>
                ))}
              </div>
            )}
            {(at === 2 || at === 3) && (
              <>
                {at === 3 && (
                  <div className="proof-pick">
                    <button aria-pressed={!neighbor} onClick={() => compare("")}>
                      邻站参考
                    </button>
                    {ids.map((id) => (
                      <button key={id} aria-pressed={id === neighbor} onClick={() => compare(id!)}>
                        {stationName(id)}
                      </button>
                    ))}
                  </div>
                )}
                <div className="path-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chart} margin={{ left: -12, right: 28, top: 10 }}>
                      <CartesianGrid vertical={false} stroke="var(--rule)" />
                      <XAxis
                        dataKey="t"
                        ticks={ticks}
                        type="number"
                        domain={["dataMin", "dataMax"]}
                        tickFormatter={(t) => stamp(new Date(t).toISOString())}
                        tick={{ fontSize: 11, fill: "var(--dim)" }}
                        minTickGap={40}
                      />
                      <YAxis domain={["auto", "auto"]} tick={{ fontSize: 12, fill: "var(--dim)" }} unit="°" />
                      <Tooltip
                        contentStyle={{ background: "var(--surface)", color: "var(--ink)" }}
                        labelFormatter={(t) => stamp(new Date(Number(t)).toISOString())}
                      />
                      <ReferenceArea
                        x1={Date.parse(e.start)}
                        x2={Date.parse(e.end)}
                        fill="var(--caution)"
                        fillOpacity={0.12}
                      />
                      {selectedRow && at === 2 && (
                        <ReferenceLine
                          x={Date.parse(selectedRow.time)}
                          stroke="var(--tone)"
                          strokeDasharray="4 4"
                        />
                      )}
                      <Line
                        animationDuration={420}
                        isAnimationActive={!matchMedia("(prefers-reduced-motion: reduce)").matches}
                        dataKey="temp_c"
                        name={e.station}
                        stroke="var(--tone)"
                        strokeWidth={2.6}
                        dot={{ r: 1.8 }}
                        unit="°C"
                      />
                      {at === 3 && (
                        <Line
                          animationDuration={380}
                          isAnimationActive={!matchMedia("(prefers-reduced-motion: reduce)").matches}
                          dataKey={neighbor ? "nearby" : "neighbor_temp_v2"}
                          name={neighbor ? stationName(neighbor) : "邻站参考"}
                          stroke="var(--series-c)"
                          strokeDasharray="5 4"
                          strokeWidth={2}
                          dot={{ r: 2 }}
                          unit="°C"
                        />
                      )}
                    </LineChart>
                  </ResponsiveContainer>
                </div>
                <small>
                  {at === 2
                    ? "阴影为事件时段，竖线标出所选记录。"
                    : "实线为本站，虚线为" + (neighbor ? stationName(neighbor) : "邻站参考") + "。"}
                  {at === 3 && d.diagnostics.sampled ? "邻站数据已抽样。" : ""}
                </small>
              </>
            )}
            {at === 5 && (
              <div className="proof-record">
                <div className="file-totals">
                  <span>已核对 <b>{d.confirmed_documents ?? 0}</b> 份</span>
                  <span>待核对 <b>{d.pending_documents ?? 0}</b> 份</span>
                  <button onClick={()=>open(e.id,undefined,"documents")}>{photos.length?"核对资料":"添加资料"} ↗</button>
                </div>
                <div className="case-photos">
                  {photos.map((p) => (
                    <a
                      key={p.id}
                      href={
                        "/api/document-image?event_id=" +
                        encodeURIComponent(e.id) +
                        "&id=" +
                        encodeURIComponent(p.id)
                      }
                      target="_blank"
                      rel="noreferrer"
                    >
                      <img
                        src={
                          "/api/document-image?event_id=" +
                          encodeURIComponent(e.id) +
                          "&id=" +
                          encodeURIComponent(p.id)
                        }
                        alt={p.filename || "事件资料"}
                      />
                      {p.filename}
                    </a>
                  ))}
                </div>
                {loadingPhotos ? <p>正在读取现场资料…</p> : photoError ? (
                  <p>无法读取图片列表。</p>
                ) : (
                  !photos.length && (
                    <div className="path-missing">
                      <Images size={22} />
                      <div><b>暂无现场资料</b>
                      <p>可添加设备照片、巡检记录或校准单，核对站点和时间。</p></div>
                    </div>
                  )
                )}
                <h4>建议核查</h4>
                {report?.next_checks?.length && !d.documents_changed ?
                  <>
                    <ol>{report.next_checks.slice(0,2).map((check,i)=><li key={i}>{check}</li>)}</ol>
                    {report.next_checks.length>2&&<details>
                      <summary>其余 {report.next_checks.length-2} 项核查建议</summary>
                      <ol start={3}>{report.next_checks.slice(2).map((check,i)=><li key={i}>{check}</li>)}</ol>
                    </details>}
                  </> :
                  <p>{d.documents_changed?"现场资料已更新，请重新核对后再研判。":"核对事件时段的设备记录，并对照本站与邻站气温变化。"}</p>}
                {report && <details>
                  <summary>{d.documents_changed?"查看原研判":"研判依据与反证"}</summary>
                  <p>{report.summary}</p>
                  {report.uncertainty&&<><h4>尚存疑点</h4><p>{report.uncertainty}</p></>}
                  {report.counter_evidence?.map((x,i)=><p key={i}>{x}</p>)}
                </details>}
                {report?.document_impacts?.map((p) => (
                  <div key={p.document_id}>
                    <b>{p.finding}</b>
                    <p>{p.reasoning}</p>
                  </div>
                ))}
                {!!d.decisions?.length && (
                  <details>
                    <summary>历次研判与图片引用</summary>
                    {d.decisions.map((r) => (
                      <p key={r.time}>
                        {stamp(r.time)}　{r.documents} 份　{r.conclusion}
                      </p>
                    ))}
                  </details>
                )}

              </div>
            )}
            {at === 6 && (
              <div className="proof-record">
                <h4>最初标记　{e.title}</h4>
                <p>{inclusion}</p>
                <h4>AI 研判　{report?.conclusion ?? "未调查"}</h4>
                {d.documents_changed && <strong>资料已更新，当前研判引用的是旧资料。</strong>}
                {report && <p>{report.uncertainty || report.summary}</p>}
                <h4>人工结论　{review?.decision ?? "待复核"}</h4>
                {[...d.reviews].reverse().map((r) => (
                  <p key={r.sha256}>
                    第 {r.revision} 版 · {stamp(r.created_at_utc)} UTC　{r.decision}
                    <br />
                    {r.note}
                  </p>
                ))}
              </div>
            )}
          </div>
          <article>
            <StationBanner event={e} />
            <h3>
              {
                ["所选读数", "为什么进入队列", "事件前后", "邻站温差", "模型与融合对照", "AI 研判", "最终处理"][
                  at
                ]
              }
            </h3>
            {at === 1 && (
              <>
                <strong>{e.title}</strong>
                <p>
                  {brief[1]}。
                  {alg.some(([, z]) => z.flagged_observations)
                    ? "温差检查覆盖事件时段内的全部观测。"
                    : "这几项温差检查没有触发，入选还取决于原始质检标记。"}
                </p>
                <p>
                  {data?.trend_scan ? "本批已运行补充筛查。" : "本批尚未运行补充筛查。"}窗口内共有{" "}
                  {metrics?.event_observation_count ?? "—"} 条观测，列入事件的有 {e.count} 条。
                </p>
              </>
            )}
            {at === 2 && (
              <>
                <strong>{brief[2]}</strong>
                <p>
                  首条 {reading(obs[0]?.temp_c)}，末条 {reading(obs.at(-1)?.temp_c)}。
                </p>
                <p>
                  事件前温差中位数　{reading(metrics?.baseline_residual_median_c)}
                  <br />
                  事件中温差中位数　{reading(metrics?.event_residual_median_c)}
                </p>
                <p>
                  {metrics?.residual_shift_c == null
                    ? "有效配对不足，无法估计偏移。"
                    : "两者相差 " + reading(metrics.residual_shift_c) + "。"}
                </p>
              </>
            )}
            {at === 3 && (
              <>
                <strong>{neighbor ? stationName(neighbor) : reading(peak)}</strong>
                {neighbor ? (
                  <p>
                    这一站与本站有 {points.filter((x) => nearby.get(x.t) != null && x.temp_c != null).length}{" "}
                    个同时有读数的时次。
                  </p>
                ) : (
                  <p>
                    {peakRow
                      ? stamp(peakRow.time) +
                        " UTC 的绝对温差最大。本站 " +
                        reading(peakRow.temp_c) +
                        "，邻站参考 " +
                        reading(peakRow.neighbor_temp_v2) +
                        "。"
                      : "没有可配对的邻站读数。"}
                  </p>
                )}
                <p>事件内有 {diff.length} 条记录可与邻站参考配对。</p>
              </>
            )}
            {at === 5 && (
              <>
                <strong>{report?.conclusion||"尚未研判"}</strong>
                <p>{d.documents_changed?"资料已变更，以上为旧结论。":!report?"可先核对观测和现场资料，再发起调查。":
                  !d.report?.validation?"旧版报告，未运行数值核验。":d.report.validation.warnings.length?
                  "数值核验有 "+d.report.validation.warnings.length+" 项疑点。":
                  "已核验 "+d.report.validation.checked_measurements.length+" 项数值，结论需人工确认。"}</p>
                <button onClick={() => open(e.id, undefined, "ai")}>{report?"查看 AI 研判":"进入 AI 研判"} ↗</button>
              </>
            )}
            {at === 6 && (
              <>
                <strong>{review?.decision ?? "待复核"}</strong>
                <p>{review?.note || "还没有保存人工处理意见。"}</p>
                {review?.disagreement_reason && <p>{review.disagreement_reason}</p>}
                <p>原始观测保留，复核意见单独保存。</p>
              </>
            )}
            <button className="next-proof" onClick={() => (at < 6 ? pick(at + 1) : open(e.id,undefined,"review"))}>
              {at < 6 ? "下一步 · " + stages[at + 1] : "打开事件复核"} →
            </button>
          </article>
        </div>
      )}
    </section>
  );
}
