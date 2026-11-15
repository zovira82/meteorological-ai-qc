import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
  useCallback,
} from "react";
import {
  Activity,
  BookOpen,
  ChartNoAxesCombined,
  ChevronLeft,
  ChevronRight,
  FileCheck2,
  House,
  Layers3,
  MapPin,
  Settings2,
  Upload,
  X,
} from "lucide-react";
import { api, download, time, number } from "./api";
import type { Dataset, Detail, Job, Receipt, Status } from "./types";
import HomeGlobe, { homeArchive, homeFeatures } from "./HomeGlobe";
import AiPanel from "./AiPanel";
import ReviewPanel from "./ReviewPanel";
import Connection from "./Connection";
import EventQuery from "./EventQuery";
import ReviewJourney from "./ReviewJourney";
const EvidencePanel = lazy(() => import("./EvidencePanel"));
const DataViews = lazy(() => import("./DataViews"));
const nav = [
  { id: "home", title: "首页", icon: House },
  { id: "work", title: "智能质检", icon: Activity },
  { id: "reviews", title: "异常复核", icon: FileCheck2 },
  { id: "stations", title: "站点对比", icon: MapPin },
  { id: "stats", title: "统计分析", icon: ChartNoAxesCombined },
  { id: "methods", title: "方法与验证", icon: BookOpen },
];
export default function Observatory() {
  const [route, setRoute] = useState("home"),
    [status, setStatus] = useState<Status>({
      state: "empty",
      ai_configured: false,
      remembered: false,
      ai_model: "deepseek-flash",
    }),
    [data, setData] = useState<Dataset | null>(null),
    [jobs, setJobs] = useState<Job[]>([]),
    [selected, setSelected] = useState(""),
    [detail, setDetail] = useState<Detail | null>(null),
    [receipts, setReceipts] = useState<Receipt[]>([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [tick, setTick] = useState(0),
    [filter, setFilter] = useState("all"),
    [query, setQuery] = useState(""),
    [page, setPage] = useState(0),
    [focus, setFocus] = useState<string | null>(null),
    [settings, setSettings] = useState(false),
    [ledgerFilter, setLedgerFilter] = useState("all");
  const file = useRef<HTMLInputElement>(null),
    signature = useRef(""),
    generation = useRef(0);
  async function refresh() {
    const epoch = generation.current;
    const [dataset, records] = await Promise.all([
      api<Dataset>("events"),
      api<Receipt[]>("event-reviews"),
    ]);
    if (epoch !== generation.current) return;
    setData(dataset);
    setReceipts(records);
    setSelected((old) =>
      dataset.events.some((e) => e.id === old)
        ? old
        : dataset.events[0]?.id || "",
    );
    setTick((x) => x + 1);
  }
  useEffect(() => {
    let live = true,
      inflight = false;
    async function poll() {
      if (inflight) return;
      inflight = true;
      try {
        const [s, j] = await Promise.all([
          api<Status>("status"),
          api<Job[]>("agent-jobs"),
        ]);
        if (!live) return;
        setStatus((old) =>
          JSON.stringify(old) === JSON.stringify(s) ? old : s,
        );
        setJobs((old) => (JSON.stringify(old) === JSON.stringify(j) ? old : j));
        const key =
          s.state +
          "|" +
          s.digest +
          "|" +
          j.map((x) => x.id + x.state).join(",");
        if (s.state === "ready" && signature.current !== key) {
          await refresh();
          signature.current = key;
        }
        if (s.error) setError(s.error);
      } catch (e) {
        if (live) setError((e as Error).message);
      } finally {
        inflight = false;
      }
    }
    void poll();
    const timer = setInterval(poll, 1500);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, []);
  useEffect(() => {
    setDetail((old) => (old?.event.id === selected ? old : null));
    setFocus(null);
    if (!selected) return;
    const controller = new AbortController();
    api<Detail>(
      "event?id=" + encodeURIComponent(selected),
      undefined,
      controller.signal,
    )
      .then(setDetail)
      .catch((e) => {
        if (e.name !== "AbortError") setError(e.message);
      });
    return () => controller.abort();
  }, [selected, tick]);
  useEffect(() => {
    setPage(0);
  }, [filter, query]);
  async function load(raw?: File, full = false) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const r = await fetch(
        "/api/" + (raw ? "analyze" : full ? "history" : "demo"),
        { method: "POST", body: raw },
      );
      const payload = await r.json();
      if (!r.ok) throw Error(payload.error);
      generation.current++;
      signature.current = "";
      setData(null);
      setDetail(null);
      setSelected("");
      setReceipts([]);
      setStatus((s) => ({ ...s, state: "running" }));
      setRoute("work");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function investigate() {
    if (!status.ai_configured) {
      setSettings(true);
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api("event-investigate", { event_ids: [selected] });
      setJobs(await api<Job[]>("agent-jobs"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function trendScan(endpoint = "trend-scan") {
    setBusy(true);
    try {
      await api(endpoint, {});
      signature.current = "";
      setStatus((s) => ({ ...s, state: "running" }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function showEvidence(id: string) {
    setFocus(id);
    document
      .querySelector(".evidence-panel")
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  const working = jobs.some((j) => ["running", "queued"].includes(j.state)),
    loading = status.state === "running",
    locked = busy || working || loading;
  const events = (data?.events || []).filter(
    (e) =>
      (filter === "all" || e.status === filter) &&
      (e.station + e.title + e.start).includes(query),
  );
  const pageCount = Math.max(1, Math.ceil(events.length / 8)),
    currentPage = Math.min(page, pageCount - 1),
    activeJob = [...jobs].reverse().find((j) => j.event_id === selected);
  const navigate = (id: string) => {
    setRoute(id);
    setError("");
  };
  const allLatestReceipts = Object.values(
    Object.fromEntries(receipts.map((r) => [r.event_id, r])),
  );
  const openChartEvent = useCallback((id: string) => {
    setSelected(id);
    setRoute("work");
    setError("");
    window.scrollTo({ top: 0, behavior: "instant" });
  }, []);
  const latestReceipts = allLatestReceipts.filter(
    (r) =>
      ledgerFilter === "all" ||
      (ledgerFilter === "open"
        ? r.followup_status !== "closed"
        : r.followup_status === "closed"),
  );
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            navigate("home");
          }}
        >
          <span className="brand-icon">
            <Activity size={24} />
          </span>
          <span>
            气象智核<small>气象观测智能复核</small>
          </span>
        </a>
        <div className="sidebar-label">工作空间</div>
        <nav>
          {nav.map(({ id, title, icon: Icon }) => (
            <button
              key={id}
              className={route === id ? "selected" : ""}
              onClick={() => navigate(id)}
            >
              <Icon size={18} />
              <span>{title}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="local-badge">
            <i />
            本地工作空间
          </div>
          <p>发现 · 取证 · 复核 · 留痕</p>
          <button onClick={() => setSettings(true)}>
            <Settings2 size={16} />
            模型连接
            <span
              className={
                "connection-dot " + (status.ai_configured ? "connected" : "")
              }
            />
          </button>
          <small>独立 WEB 版本 0.3</small>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <span>工作空间 / {nav.find((n) => n.id === route)?.title}</span>
          <button className="top-status" onClick={() => setSettings(true)}>
            <i />
            {working
              ? "AI 调查进行中"
              : status.ai_configured
                ? "DeepSeek 已配置"
                : "连接 DeepSeek"}
          </button>
        </header>
        <div className={"page page-" + route}>
          <div className="page-title">
            <div>
              <h1>{nav.find((n) => n.id === route)?.title}</h1>
              <p>
                {route === "work"
                  ? "从原始观测到可追溯的处理结论"
                  : route === "home"
                    ? "气象智核：AI驱动的气象观测质控与复核系统"
                    : route === "reviews"
                      ? "核对证据、处理待办，并保留每次修订"
                      : route === "stations" ? "先看站点空间关系，再对照同一时段的气温变化"
                        : route === "stats" ? "从时间、站点和要素分布定位值得复核的观测"
                        : "了解处理流程，比较模型效果，核对资料来源"}
              </p>
            </div>
            <div className="page-actions">
              <button disabled={locked} onClick={() => load()}>
                <Layers3 size={15} />
                体验示例
              </button>
              <button
                className="primary"
                disabled={locked}
                onClick={() => file.current?.click()}
              >
                <Upload size={15} />
                导入 CSV
              </button>
              <input
                ref={file}
                hidden
                type="file"
                accept=".csv"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    if (f.size > 20 * 1024 * 1024)
                      setError("文件不得超过 20MB");
                    else void load(f);
                  }
                  e.target.value = "";
                }}
              />
            </div>
          </div>
          {error && (
            <div className="error global-error" role="alert">
              {error}
              <button aria-label="关闭提示" onClick={() => setError("")}>
                <X size={16} />
              </button>
            </div>
          )}
          {loading && (
            <div className="loading" role="status">
              正在处理观测数据，页面导航仍可使用。
            </div>
          )}
          {route === "home" && (
            <>
              <section className="panel restored-home">
                <div className="restored-hero">
                  <div className="hero-copy">
                    <h2>气象智核</h2>
                    <h3>AI驱动的气象观测质控与复核</h3>
                    <p>识别异常观测，对照时空证据。<br/>让真实天气变化被看见、被保留。</p>
                    <div className="page-actions">
                      <button className="primary" disabled={locked} onClick={()=>load()}>体验示例</button>
                      <button disabled={locked} onClick={()=>file.current?.click()}>导入数据</button>
                    </div>
                    {data && <button className="home-text-link" onClick={()=>navigate("work")}>继续本次质检 · {data.rows.toLocaleString()} 条观测</button>}
                  </div>
                  <HomeGlobe/>
                </div>
                <div className="home-archive-metrics">
                  <div><strong>4 <small>站</small></strong><span>京津冀观测网络</span></div>
                  <div><strong>{homeArchive.count.toLocaleString()} <small>条</small></strong><span>历史气象观测</span></div>
                  <div><strong>{homeArchive.days} <small>天</small></strong><span>观测覆盖时间</span></div>
                  <div><span>历史资料时段</span><b>{homeArchive.period}</b></div>
                </div>
              </section>
              <section className="home-task-grid">
                {[
                  ["观测质检","检测突刺、卡死与漂移，定位需要关注的记录。","work","进入智能质检"],
                  ["站点对比","对照气温走势与空间关系，查看邻站参照。","stations","打开站点对比"],
                  ["证据复核","查看规则与观测证据，保存判断并导出结果。","reviews","进入异常复核"],
                ].map(([title,description,target,label],i)=><article className="panel" key={target}>
                  <div className="home-task-top"><h3>{title}</h3><div dangerouslySetInnerHTML={{__html:homeFeatures[i]}}/></div>
                  <p>{description}</p><button className="home-text-link" onClick={()=>navigate(target)}>{label} →</button>
                </article>)}
              </section>
            </>
          )}
          {route === "work" && (
            <>
              {!data && !loading && (
                <section className="panel empty">
                  <h2>载入一批观测开始复核</h2>
                  <p>体验四站历史示例，或导入你自己的 CSV。</p>
                  <button
                    disabled={locked}
                    className="primary"
                    onClick={() => load()}
                  >
                    载入示例
                  </button>
                </section>
              )}
              {data && (
                <>
                  <div className="source-bar">
                    <span>{data.label}</span>
                    <span>UTC · 原始读数保留</span>
                  </div>
                  <div className="metrics">
                    {[
                      ["载入观测", number(data.rows)],
                      [
                        "待查证事件",
                        number(
                          data.events.filter((e) => e.status === "pending")
                            .length,
                        ),
                      ],
                      [
                        "AI 已调查",
                        number(data.events.filter((e) => e.ai).length),
                      ],
                      [
                        "已复核事件",
                        number(data.events.filter((e) => e.review).length),
                      ],
                    ].map(([label, value]) => (
                      <div key={label}>
                        <span>{label}</span>
                        <strong>{value}</strong>
                      </div>
                    ))}
                  </div>
                  <details className="work-toolbar advanced-tools">
                    <summary><Settings2 size={15}/> 补充筛查与数据导出</summary>
                    <div>
                      <button
                        disabled={locked || !!data.trend_scan}
                        onClick={() => void trendScan()}
                      >
                        {data.trend_scan ? "补充筛查已完成" : "多算法补充筛查"}
                      </button>
                      <button disabled={locked || !!data.fusion_scan} onClick={() => void trendScan("fusion-scan")}>{data.fusion_scan ? "融合对照已完成" : "融合模型对照"}</button>
                      <a className="button" href="/api/event-export">
                        导出事件
                      </a>
                      <a className="button" href="/api/export">
                        导出检测结果
                      </a>
                    </div>
                  </details>
                  {data.fusion_scan && <p className="scan-note">候选融合模型标记 {data.fusion_scan.candidate_rows} 条。{data.fusion_scan.note}选中事件后可查看分数对照。</p>}
                  {data.trend_scan && (
                    <p className="scan-note">
                      补充 {data.trend_scan.added_rows} 条待核查观测。
                      {data.trend_scan.note}
                    </p>
                  )}
                  <EventQuery key={data.digest} digest={data.digest} configured={status.ai_configured} onSelect={id => { setSelected(id); setFilter("all"); setQuery(""); setPage(0); }} />
                  {detail && <ReviewJourney detail={detail} running={!!activeJob && ["queued","running"].includes(activeJob.state)} onRun={()=>void investigate()}/>}
                  <div className="work-grid">
                    <section className="panel queue">
                      <div className="panel-heading">
                        <h2>事件队列</h2>
                        <span className="tag">{events.length}</span>
                      </div>
                      <input
                        aria-label="搜索事件"
                        placeholder="搜索站点、日期或疑点"
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                      />
                      <select
                        aria-label="事件状态"
                        value={filter}
                        onChange={(e) => setFilter(e.target.value)}
                      >
                        <option value="all">全部事件</option>
                        <option value="pending">待调查</option>
                        <option value="assessed">待人工复核</option>
                        <option value="reviewed">已复核</option>
                      </select>
                      <div className="event-list">
                        {events
                          .slice(currentPage * 8, currentPage * 8 + 8)
                          .map((e) => (
                            <button
                              key={e.id}
                              className={
                                "event-item " +
                                (selected === e.id ? "selected" : "")
                              }
                              onClick={() => setSelected(e.id)}
                            >
                              <div>
                                <b>{e.station}</b>
                                <small>{e.count} 条</small>
                              </div>
                              <span>{e.title}</span>
                              <div>
                                <small>{time(e.start).slice(5)}</small>
                                <small className={e.review ? "done" : ""}>
                                  {e.review
                                    ? "已复核"
                                    : e.ai
                                      ? "AI 已调查"
                                      : "待查证"}
                                </small>
                              </div>
                            </button>
                          ))}
                        {!events.length && (
                          <p className="empty">没有匹配的事件</p>
                        )}
                      </div>
                      <div className="pagination">
                        <button
                          aria-label="上一页"
                          disabled={!currentPage}
                          onClick={() => setPage(currentPage - 1)}
                        >
                          <ChevronLeft size={16} />
                        </button>
                        <small>
                          {currentPage + 1} / {pageCount}
                        </small>
                        <button
                          aria-label="下一页"
                          disabled={currentPage + 1 >= pageCount}
                          onClick={() => setPage(currentPage + 1)}
                        >
                          <ChevronRight size={16} />
                        </button>
                      </div>
                    </section>
                    {detail ? (
                      <>
                        <Suspense
                          fallback={
                            <div className="panel loading">加载曲线…</div>
                          }
                        >
                          <EvidencePanel
                            key={detail.event.id}
                            detail={detail}
                            focus={focus}
                            digest={data.digest}
                            configured={status.ai_configured}
                            onChanged={() => void refresh()}
                            onClear={() => setFocus(null)}
                          />
                        </Suspense>
                        <AiPanel
                          key={detail.event.id}
                          detail={detail}
                          job={activeJob}
                          configured={status.ai_configured}
                          onRun={() => void investigate()}
                          onEvidence={showEvidence}
                        />
                        <ReviewPanel
                          key={data.digest + detail.event.id}
                          detail={detail}
                          digest={data.digest}
                          onSaved={() => void refresh()}
                        />
                      </>
                    ) : (
                      <div className="panel empty">
                        {selected ? "正在读取观测…" : "当前没有待复核事件。"}
                      </div>
                    )}
                  </div>
                </>
              )}
            </>
          )}
          {route === "reviews" && (
            <section className="panel ledger">
              <div className="panel-heading">
                <h2>复核待办与处理记录</h2>
                <button
                  disabled={!receipts.length}
                  onClick={() => download(receipts, "气象智核_复核记录.json")}
                >
                  导出全部修订
                </button>
              </div>
              <div className="review-pipeline">
                {[
                  ["待核对", data?.events.filter((e) => !e.review).length || 0],
                  [
                    "待跟进",
                    allLatestReceipts.filter(
                      (r) => r.followup_status !== "closed",
                    ).length,
                  ],
                  [
                    "已关闭",
                    allLatestReceipts.filter(
                      (r) => r.followup_status === "closed",
                    ).length,
                  ],
                ].map(([label, count]) => (
                  <div key={String(label)}>
                    <FileCheck2 size={19} />
                    <span>{label}</span>
                    <strong>{count}</strong>
                  </div>
                ))}
              </div>
              <div className="segmented">
                {[
                  ["all", "全部"],
                  ["open", "待跟进"],
                  ["closed", "已关闭"],
                ].map(([id, label]) => (
                  <button
                    key={id}
                    aria-pressed={ledgerFilter === id}
                    onClick={() => setLedgerFilter(id)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {!latestReceipts.length ? (
                <div className="empty">
                  <p>当前筛选没有记录。请在智能质检中核对事件并保存复核。</p>
                  <button onClick={() => navigate("work")}>进入智能质检</button>
                </div>
              ) : (
                latestReceipts
                  .slice()
                  .reverse()
                  .map((r) => (
                    <article key={r.sha256}>
                      <div>
                        <h3>
                          {r.decision}{" "}
                          <span className="tag">第 {r.revision || 1} 版</span>{" "}
                          <span className="tag">
                            {r.followup_status === "closed"
                              ? "已关闭"
                              : r.followup_status === "investigating"
                                ? "核查中"
                                : "待核查"}
                          </span>
                        </h3>
                        <p>{r.note}</p>
                        {r.closure_note && <p>核查结果：{r.closure_note}</p>}
                        <small>
                          {r.reviewer} · {time(r.created_at_utc)} UTC ·{" "}
                          {r.scope.rows} 条观测
                          {r.followup_due
                            ? ` · ${r.followup_owner} 于 ${r.followup_due} 复核`
                            : ""}
                        </small>
                      </div>
                      <button
                        onClick={() => {
                          setSelected(r.event_id);
                          navigate("work");
                        }}
                      >
                        查看与修订
                      </button>
                    </article>
                  ))
              )}
            </section>
          )}
          {["stations", "stats", "methods"].includes(route) && (
            <Suspense fallback={<div className="loading">加载页面…</div>}>
              <DataViews
                route={route}
                data={data}
                onFull={() => load(undefined, true)}
                onOpenEvent={openChartEvent}
                locked={locked}
              />
            </Suspense>
          )}
          <footer>
            气象智核 · AI驱动的气象观测质控与复核系统
            <span>本地运行 / 原始观测保留</span>
          </footer>
        </div>
      </main>
      {settings && (
        <Connection
          status={status}
          onClose={() => setSettings(false)}
          onChanged={async () => setStatus(await api<Status>("status"))}
        />
      )}
    </div>
  );
}
