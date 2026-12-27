import {reassemble, type PreviewImage} from "./DeskMotion";
import {StationScene,EventRail} from "./SkyDesk";
import type {Observation} from "./types";
import {EventCursor} from "./CaseFacts";
import {useFieldMotion} from "./Motion";
import {CaseLog,ReportFile} from "./CaseLog";
import { BatchShortcuts, StartBatch, QuickFind } from "./Desk";
import { Search, ChartSpline, Images, Sparkles, ClipboardCheck } from "lucide-react";
import Appearance,{useAppearance} from "./Appearance";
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
  Ellipsis,
  FileCheck2,
  House, ArrowLeft,
  Layers3,
  MapPin,
  Settings2,
  Upload,
  X,
} from "lucide-react";
import { api, download, time, number } from "./api";
import type { Dataset, Detail, Job, Receipt, Status } from "./types";

import RegionalPreview, {type Preview} from "./RegionalPreview";
import ArchivePlayer from "./ArchivePlayer";
import { baseScope, ReviewInbox, useNavMotion, type Scope } from "./WorkspaceTools";
import AiPanel from "./AiPanel";
import ReviewPanel from "./ReviewPanel";
import Connection from "./Connection";
import EventQuery from "./EventQuery";
import DocumentPanel from "./DocumentPanel";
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
  const [route, setRoute] = useState(()=>nav.find(n=>n.id===location.hash.slice(1))?.id || "home"),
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

    [focus, setFocus] = useState<string | null>(null),
    [settings, setSettings] = useState(false),
    [ledgerFilter, setLedgerFilter] = useState("all");
  const toolsDialog=useRef<HTMLDialogElement>(null);
  const workspace=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    const desk=workspace.current;
    if(!desk)return;
    const measure=()=>desk.style.setProperty("--sky-top", (desk.getBoundingClientRect().top+window.scrollY)+"px");
    measure();
    const ob=new ResizeObserver(measure);
    const bar=document.querySelector(".sidebar");
    if(bar)ob.observe(bar);
    return ()=>ob.disconnect()
  },[route,!!data,!!error]);
  // Cursor movement updates the station readout, not the whole workspace.
  const sceneRead=useRef<(row:Observation|undefined)=>void>(null);
  const read=useCallback((value:Observation|undefined)=>sceneRead.current?.(value),[]);
  const [find,setFind]=useState(false);
  const selectedRef=useRef(selected);
  selectedRef.current=selected;
  const [citation,setCitation]=useState<{id:string;event:string;hash:string|null}|null>(null);
  const [view,setView]=useState("evidence");
  const [previewImage,setPreviewImage]=useState<PreviewImage>();
  const showStage=(stage:string, onCommit?:()=>void)=>reassemble(workspace.current,stage,()=>{
    if(view==="documents" && detail){
      const image=workspace.current?.querySelector<HTMLImageElement>(".example-preview img, .doc-media .image-viewport img");
      const label=image?.closest(".photo-guide") ? "教学示例" : "事件资料";
      setPreviewImage(image ? {eventId:detail.event.id,src:image.src,label} : undefined);
    }
    setView(stage);
    onCommit?.();
    if(stage==="documents")setDocumentsOpen(true);
    if(innerWidth>980 && !window.scrollY)return;
    if(stage==="review"&&innerWidth>980)window.scrollTo({top:0,behavior:"instant"});
    requestAnimationFrame(()=>{
      const desk=document.querySelector(".case-file");
      if(desk && desk.getBoundingClientRect().top < (document.querySelector(".sidebar")?.getBoundingClientRect().bottom||0))
        desk.scrollIntoView({block:"start"});
    });
  });
  useEffect(()=>{
    function keys(e:KeyboardEvent){
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!document.querySelector(".connection-dialog")){
        e.preventDefault();setFind(v=>!v);
      }
    }
    const change=()=>{const id=location.hash.slice(1);setRoute(nav.find(n=>n.id===id)?.id||"home");setOrigin("");setJump(null)};
    window.addEventListener("keydown",keys);window.addEventListener("hashchange",change);
    return ()=>{window.removeEventListener("keydown",keys);window.removeEventListener("hashchange",change)};
  },[]);
  const appearance=useAppearance();
  const [pin,setPin]=useState<{time:string}|null>(null);
  const [linkedIds,setLinkedIds]=useState<Set<string>|null>(null);
  const [origin,setOrigin]=useState("");
  const [preview,setPreview]=useState<Preview|null>(null);
  const [archiveSite,setArchiveSite]=useState(0);
  const navRef = useNavMotion(route);
  useFieldMotion(route);
  const [scope,setScope] = useState(baseScope);
  const updateScope = useCallback((patch: Partial<Scope>) => setScope(old=>({...old,...patch})),[]);
  const [jump,setJump] = useState<{id:string} | null>(null);
  const file = useRef<HTMLInputElement>(null),
    signature = useRef(""),
    generation = useRef(0);
  async function refresh(advance?:{id:string;from:string}) {
    const epoch = generation.current;
    const [dataset, records] = await Promise.all([
      api<Dataset>("events"),
      api<Receipt[]>("event-reviews"),
    ]);
    if (epoch !== generation.current) return;
    setData(dataset);
    setReceipts(records);
    if(advance && selectedRef.current===advance.from){setSelected(advance.id);showStage("review")}else setSelected((old) =>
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
  useEffect(()=>{setFocus(null);setPin(null);setPreviewImage(undefined)},[selected,data?.digest]);

  async function load(raw?: File, full = false, region?:Preview, stay=false) {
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
      setPreview(region??null);
      generation.current++;
      signature.current = "";
      setJump(null);
      setOrigin("");
      setLinkedIds(null);
      setScope(baseScope);
      setFilter("all");
      setQuery("");

      setData(null);
      setDetail(null);
      setSelected("");
      setReceipts([]);
      setStatus((s) => ({ ...s, state: "running" }));
      setView("evidence");navigate(stay?"methods":region?"stats":full||route==="home"||route==="methods"?"work":route);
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
    showStage("evidence",()=>{
      setFocus(id);
      requestAnimationFrame(()=>document.querySelector(".evidence-focus")?.scrollIntoView({block:"start"}));
    });
  }
  const working = jobs.some((j) => ["running", "queued"].includes(j.state)),
    loading = status.state === "running",
    locked = busy || working || loading;
  const events = (data?.events || []).filter(
    (e) =>
      (!linkedIds || linkedIds.has(e.id)) &&
      (filter === "all" || (filter === "ai" ? !!e.ai : e.status === filter)) &&
      (e.station + e.title + e.start).includes(query.trim()),
  );
  const activeJob = [...jobs].reverse().find((j) => j.event_id === selected);
  const currentSelection = events.find(e=>e.id===selected) ?? events[0];
  const activeDetail=detail?.event.id===currentSelection?.id?detail:null;
  useEffect(() => {
    if (data && route === "work" && selected !== (currentSelection?.id ?? "")) {
      setSelected(currentSelection?.id ?? "");
      setJump(null);
    }
  },[data, route, selected, currentSelection?.id]);
  const [documentsOpen, setDocumentsOpen] = useState(false);
  const openDocuments = () => showStage("documents");
  useEffect(() => {
    if (!jump) window.scrollTo({ top: 0, behavior: "instant" });
  }, [route]);
  useEffect(()=>{
    history.replaceState(null,"",location.pathname+location.search+"#"+route);
  },[route]);
  const navigate = (id: string) => {
    setJump(null);
    if(route!==id)history.pushState(null,"","#"+id);
    setRoute(id);
    setOrigin("");
    setError("");
  };
  const allLatestReceipts = Object.values(
    Object.fromEntries(receipts.map((r) => [r.event_id, r])),
  );
  const openChartEvent = useCallback((id: string, ids?:string[], stage="evidence") => {
    setLinkedIds(ids ? new Set(ids) : null);
    if(route!=="work")setOrigin(route);
    setQuery("");
    setFilter("all");
    setView(stage);
    if(stage==="documents")setDocumentsOpen(true);
    if(route!=="work")history.pushState(null,"","#work");
    setJump(stage==="evidence"?{id}:null);
    setSelected(id);
    setRoute("work");
    setError("");
  }, [route]);
  const nextPending=()=>{
    const i=events.findIndex(e=>e.id===selected);
    const target=[...events.slice(i+1),...events.slice(0,i)].find(e=>!e.review);
    if(!target)return;
    setSelected(target.id);setJump(null);
  };
  useEffect(()=>{
   const handler=(e:KeyboardEvent)=>{
    if(route!=="work"||document.querySelector("dialog[open]")||!e.altKey||e.repeat||e.ctrlKey||e.metaKey)return;
    if(e.code==="KeyN"){e.preventDefault();nextPending()}
    if(["Digit1","Digit2","Digit3","Digit4"].includes(e.code)){e.preventDefault();showStage(["evidence","documents","ai","review"][+e.code.slice(-1)-1])}
   };
   window.addEventListener("keydown",handler);return()=>window.removeEventListener("keydown",handler);
  });
  const latestReceipts = allLatestReceipts.filter(
    (r) =>
      ledgerFilter === "all" ||
      (ledgerFilter === "open"
        ? r.followup_status !== "closed"
        : r.followup_status === "closed"),
  );
  return (
    <div style={appearance.style} data-palette={appearance.name} data-theme={appearance.light?"ice":"night"} className={"app-shell route-" + route + " " + (route === "home" ? "home-mode" : "workspace-mode")}>
      {find&&<QuickFind pages={nav} data={data} close={()=>setFind(false)} navigate={navigate} open={openChartEvent}/>}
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
            <svg viewBox="0 0 40 40" width="38" height="38" fill="none" aria-hidden="true">
              <circle cx="21" cy="19" r="13.5" stroke="currentColor" strokeWidth="2.3"/>
              <path d="M6 18C8 13 16 12 20 15S31 19 36 13M3 24C6 18 14 18 19 21S30 25 37 18M7 29Q12 24 19 27T34 26" stroke="#a4e4ff" strokeWidth="2.5" strokeLinecap="round"/>
              <circle cx="32.5" cy="8" r="3" fill="#b2e8ff"/>
            </svg>
          </span>
          <span>
            气象智核
          </span>
        </a>
        <div className="utilities">
        <button className="open-search" onClick={()=>setFind(true)} aria-label="搜索页面或事件" title="搜索页面或事件 (Ctrl + K)"><Search size={18}/></button>
        <Appearance appearance={appearance}/>
        <button className="compact-connect" aria-label="模型连接设置" onClick={()=>setSettings(true)}>
          <Settings2 size={16}/>{working ? "调查中" : status.ai_configured ? "DeepSeek 已配置" : "模型连接"}
        </button>
        </div>
        <nav ref={navRef} aria-label="工作空间">
          {nav.map(({ id, title, icon: Icon }) => (
            <button
              key={id}
              aria-current={route === id ? "page" : undefined}
              className={route === id ? "selected" : ""}
              onClick={() => navigate(id)}
            >
              <Icon size={18} />
              <span>{title}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main>
        <div key={route} className={"page page-" + route}>
          <div className="page-title">
            <div>
              <h1>{nav.find((n) => n.id === route)?.title}</h1>
              {data&&route!=="home"&&route!=="methods"&&<span className="batch-label">{data.start.slice(0,10)} — {data.end.slice(0,10)} · {data.stations.length} 站 · {number(data.rows)} 条观测</span>}
            </div>
            {route==="work"&&data&&(origin||linkedIds)&&<div className="case-breadcrumb">
              {origin && <button className="back-source" onClick={()=>navigate(origin)}><ArrowLeft size={16}/>返回{nav.find(n=>n.id===origin)?.title}</button>}
              {linkedIds && <button className="scope-clear" onClick={()=>{setLinkedIds(null)}}>清除筛选（{linkedIds.size}）</button>}
            </div>}
            <div className={"page-actions"+(!data||route==="methods"?" inactive-actions":"")}>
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
          {loading && preview && route==="stats" ? <RegionalPreview preview={preview}/> : loading && (
            <div className="loading" role="status">
              正在处理观测数据，页面导航仍可使用。
            </div>
          )}
          {route === "home" && (
            <>
              <section className="panel restored-home">
                <ArchivePlayer locked={locked} analyze={(file,summary)=>load(file,false,summary)} site={archiveSite} select={setArchiveSite} data={data} open={openChartEvent} compare={(station)=>{
                  setScope({...baseScope,station});navigate("stations")
                }}>
                  <div className="hero-copy">
                    <h2>气象智核</h2>
                    <h3>气象观测质检与复核</h3>
                    <p>从一条异常读数，追溯到周边气象站。</p>
                    <div className="page-actions">
                      <button className="primary" disabled={locked} onClick={()=>load()}><Layers3 size={18}/>京津冀示例</button>
                      <button disabled={locked} onClick={()=>file.current?.click()}><Upload size={18}/>导入数据</button>
                    </div>
                    {data && <button className="home-text-link" onClick={()=>navigate("work")}>继续本次质检 · {data.rows.toLocaleString()} 条观测　→</button>}
                  </div>
                </ArchivePlayer>
              </section>
              {data&&<section className="home-task-grid"><BatchShortcuts data={data} navigate={navigate} open={openChartEvent}/></section>}
            </>
          )}
          {!data&&!loading&&route!=="home"&&route!=="methods"&&<StartBatch route={route} locked={locked} demo={()=>load()} upload={()=>file.current?.click()} importFile={f=>{if(f.size>20*1024*1024)setError("文件不得超过 20MB");else void load(f)}}/>}
          {route === "work" && (
            <>
              {data && (
                <>

                  <div ref={workspace} className="sky-work" data-stage={view} data-review={view==="review"&&!!currentSelection}>
                    <div className="sky-room">
                    <button className="open-work-tools" onClick={()=>toolsDialog.current?.showModal()}><Settings2 size={17}/>筛查与导出</button>
                    <EventCursor eventId={currentSelection?.id} digest={data.digest}>
                    {currentSelection&&<StationScene event={currentSelection} detail={activeDetail} readRef={sceneRead} review={view==="review"}/>}
                    <div className="case-file" data-stage={view}>
                    {detail && detail.event.id === currentSelection?.id ? (
                      <>
                        <header className="sky-tabs">
                          <nav aria-label="事件处理">
                            {([["evidence","观测",ChartSpline,""],["documents","资料",Images,detail.pending_documents||detail.confirmed_documents||""],["ai","AI 研判",Sparkles,activeJob&&["queued","running"].includes(activeJob.state)?"…":detail.documents_changed?"!":detail.report?"✓":""],["review","人工复核",ClipboardCheck,detail.reviews.length?"✓":""]] as const).map(([id,title,Icon,badge])=>
                              <button key={id} aria-pressed={view===id} onClick={()=>showStage(id)}><Icon size={17}/>{title}{badge&&<small>{badge}</small>}</button>)}
                          </nav>
                          <div className="sky-extras"><button onClick={()=>{setScope({...baseScope,station:detail.event.station_id,start:detail.event.start.slice(0,10),end:detail.event.end.slice(0,10)});navigate("stations")}}>同期对比 ↗</button><CaseLog detail={detail} go={showStage} digest={data.digest}/><ReportFile id={detail.event.id} digest={data.digest}/></div>
                          <button className="sky-options" aria-label="事件工具" onClick={()=>toolsDialog.current?.showModal()}><Ellipsis size={20}/></button>
                        </header>
                        <Suspense
                          fallback={
                            <div inert={view!=="evidence"} className="panel loading">加载曲线…</div>
                          }
                        >
                          <EvidencePanel active={view==="evidence"}
                            key={detail.event.id}
                            detail={detail}
                            pin={pin}
                            jump={jump?.id===detail.event.id ? jump : null}
                            onArrive={()=>setJump(null)}
                            onRead={read}
                            focus={focus}
                            digest={data.digest}
                            configured={status.ai_configured}
                            onChanged={() => void refresh()}
                            onClear={() => setFocus(null)}
                            onStage={showStage} running={!!activeJob&&["running","queued"].includes(activeJob.state)}
                            onDocuments={openDocuments}
                          />
                        </Suspense>
                        <AiPanel active={view==="ai"}
                          preview={previewImage?.eventId===detail.event.id ? previewImage : undefined} onDocuments={openDocuments}
                          key={detail.event.id}
                          detail={detail}
                          job={activeJob}
                          configured={status.ai_configured}
                          busy={busy}
                          otherRunning={working && !["running", "queued"].includes(activeJob?.state || "")}
                          onRun={() => void investigate()}
                          onReview={(id?:string)=>{if(id)setCitation({id,event:detail.event.id,hash:detail.report_sha256});showStage("review")}} onPin={time=>showStage("evidence",()=>{setPin({time});setJump({id:detail.event.id})})}
                          onEvidence={showEvidence}
                        />
                        <section inert={view!=="documents"} className="panel related-documents">
                          <DocumentPanel model={status.ai_model} exampleVision={!!status.example_vision} detail={detail} onStage={showStage} key={data.digest + detail.event.id} digest={data.digest} eventId={detail.event.id} configured={status.ai_configured} onChanged={() => void refresh()} open={documentsOpen} onOpen={openDocuments} onToggle={() => setDocumentsOpen(v => !v)} />
                        </section>

                        <ReviewPanel active={view==="review"}
                          key={data.digest + detail.event.id}
                          detail={detail}
                          digest={data.digest}
                          citation={citation} clearCitation={()=>setCitation(null)} onEvidence={showEvidence}
                          canNext={events.some(e=>e.id!==selected&&!e.review)}
                          onSaved={(next) => {
                            if(next){
                              const i=events.findIndex(e=>e.id===selected);
                              const target=[...events.slice(i+1),...events.slice(0,i)].find(e=>!e.review);
                              if(target){
                                void refresh({id:target.id,from:selected}).catch(()=>setError("已保存，队列刷新失败，请重新打开本批事件。"));return;
                              }
                            }
                            void refresh()
                          }}
                        />
                      </>
                    ) : (
                      <div className="panel empty">
                        {currentSelection ? "正在读取观测…" : "没有符合当前条件的事件。"}
                      </div>
                    )}
                    </div>
                    </EventCursor>
                    </div>
                    <EventRail review={view==="review"} events={events} selected={selected} pick={id=>{setJump(null);setSelected(id)}} next={nextPending}
                      filtered={!!(query||filter!=="all"||linkedIds)} reset={()=>{setLinkedIds(null);setQuery("");setFilter("all")}}
                      tools={()=>toolsDialog.current?.showModal()} filters={<><input
                        aria-label="搜索事件"
                        placeholder="站点或日期"
                        value={query}
                        onChange={(e) => {setQuery(e.target.value)}}
                      />
                      <select
                        aria-label="事件状态"
                        value={filter}
                        onChange={(e) => {setFilter(e.target.value)}}
                      >
                        {Object.entries({all:"全部",pending:"待调查",ai:"已研判",assessed:"待复核",reviewed:"已复核"}).map(([id,label])=>
                          <option key={id} value={id}>{label} {data.events.filter(e=>id==="all"||(id==="ai"?!!e.ai:e.status===id)).length}</option>)}
                      </select></>}/>
                    <dialog ref={toolsDialog} className="sky-dialog data-tools" onClick={e=>{if(e.target===toolsDialog.current)toolsDialog.current.close()}}>
                      <header><h2>事件与数据工具</h2><button aria-label="关闭工具" onClick={()=>toolsDialog.current?.close()}><X/></button></header>
                      {activeDetail&&<div className="tools-links">{(()=>{const detail=activeDetail;return <><button onClick={()=>{setScope({...baseScope,station:detail.event.station_id,start:detail.event.start.slice(0,10),end:detail.event.end.slice(0,10)});toolsDialog.current?.close();navigate("stations")}}>同期对比 ↗</button><CaseLog detail={detail} go={stage=>{toolsDialog.current?.close();showStage(stage)}} digest={data.digest}/><ReportFile id={detail.event.id} digest={data.digest}/></>})()}</div>}
                      <p>{data.start.slice(0,10)} — {data.end.slice(0,10)} · {data.stations.length} 站 · {number(data.rows)} 条观测</p>
                      <div className="tools-links"><button disabled={locked} onClick={()=>{toolsDialog.current?.close();void load()}}>体验示例</button>
                      <button disabled={locked} onClick={()=>{toolsDialog.current?.close();file.current?.click()}}>导入 CSV</button></div>
                      <div className="work-utilities">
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
                  <EventQuery key={data.digest} digest={data.digest} configured={status.ai_configured} onSelect={(...args)=>{toolsDialog.current?.close();openChartEvent(...args)}} />

                      </div>
                    </dialog>
                  </div>
                </>
              )}
            </>
          )}
          {route === "reviews" && data && (
            <section className="panel ledger">
              <div className="panel-heading">
                <h2>本批事件</h2>
                <button
                  disabled={!receipts.length}
                  onClick={() => download(receipts, "气象智核_复核记录.json")}
                >
                  导出全部修订
                </button>
              </div>
              <ReviewInbox data={data} receipts={allLatestReceipts} open={openChartEvent}>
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
                          {data.events.find(e=>e.id===r.event_id)?.station} · {r.decision}{" "}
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
                        {receipts.filter(v=>v.event_id===r.event_id).length>1 && <details><summary>对照历史修订</summary>
                          {receipts.filter(v=>v.event_id===r.event_id).sort((a,b)=>b.revision-a.revision).map(v=>
                            <div className="revision" key={v.sha256}><b>第 {v.revision} 版 · {v.decision}</b><small>{time(v.created_at_utc)} UTC · {v.reviewer}</small><p>{v.note}</p></div>)}
                        </details>}
                        {r.closure_note && <p>核查结果：{r.closure_note}</p>}
                        <small>
                          {r.reviewer} · {time(r.created_at_utc)} UTC ·{" "}
                          {r.scope.rows} 条观测
                          {r.followup_due
                            ? ` · ${r.followup_owner} 于 ${r.followup_due} 复核`
                            : ""}
                        </small>
                      </div>
                      <ReportFile id={r.event_id} digest={data.digest}/>
                      <button
                        onClick={() => openChartEvent(r.event_id)}
                      >
                        查看与修订
                      </button>
                    </article>
                  ))
              )}
              </ReviewInbox>
            </section>
          )}
          {(route==="methods"|| (data && ["stations","stats"].includes(route))) && (
            <Suspense fallback={<div className="loading">加载页面…</div>}>
              <DataViews selected={selected} demo={()=>void load(undefined,false,undefined,true)}
                route={route}
                data={data}
                onFull={() => load(undefined, true)}
                scope={scope} updateScope={updateScope}
                onOpenEvent={openChartEvent}
                locked={locked}
              />
            </Suspense>
          )}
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
