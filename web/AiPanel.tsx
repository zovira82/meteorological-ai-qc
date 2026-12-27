import type {PreviewImage} from "./DeskMotion";
import {CaseCurve,facts,deg,sourceLabel} from "./CaseFacts";
import {Investigation} from "./CaseLog";
import { useEffect, useState } from "react";
import { ScanSearch, CircleHelp, ListChecks, FileSearch, GitBranch, ArrowDown, CheckCircle2, CircleDashed, Sparkles, SquarePen } from "lucide-react";
import type { Detail, Job } from "./types";
import { api, toolNames, time, download } from "./api";
export default function AiPanel({
  active, preview, onDocuments,
  detail,
  job,
  configured,
  busy,
  otherRunning,
  onRun, onReview,
  onEvidence, onPin,
}: {
  active: boolean;
  preview?: PreviewImage;
  onDocuments: () => void;
  detail: Detail;
  job?: Job;
  configured: boolean;
  busy: boolean;
  otherRunning: boolean;
  onRun: () => void; onReview:(id?:string)=>void;
  onPin:(time:string)=>void;
  onEvidence: (id: string) => void;
}) {
  const linkedText = (text:string) => text.split(/(\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?:Z)?)/g).map((t,i)=>{
    if(i%2===0)return t;
    const p=detail.history.find(row=>time(row.time)===t.replace("T"," ").slice(0,16));
    return p?<button className="time-link" title="回到该时刻的气温曲线" key={i} onClick={()=>onPin(p.time)}>{t} ↗</button>:t;
  });
  const [tab, setTab] = useState("analysis"),
    [error, setError] = useState("");
  const report = detail.report,
    result = report?.result,
    running = !!job && ["running", "queued"].includes(job.state);
  useEffect(()=>{setTab("analysis");expand(false)},[report?.created_at_utc]);
  const {target,pairs,negative}=facts(detail);
  const [expanded,expand]=useState(false);
  const support=result?.claims[0];
  const event=detail.event;
  function showReport(){
    expand(true);
    requestAnimationFrame(()=>document.querySelector(".briefing .brief-full")?.scrollIntoView({block:"start",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"}));
  }
  const citation=(id:string)=><button key={id} disabled={detail.documents_changed||running} title={sourceLabel(detail,id)} onClick={()=>onReview(id)}>引用 {id} 到复核</button>;
  return (
    <section inert={!active} className="panel ai-panel briefing">
      <div className="brief-heading">
        <svg className="signal-lines" viewBox="0 0 480 110" aria-hidden="true" preserveAspectRatio="none">
          {Array.from({length:18},(_,i)=><path key={i} d={`M0 ${55+i*3} C110 ${60-i*5},145 ${-8+i*10},235 ${57+i*2} S365 ${-58+i*5},480 ${30+i*5}`}/>)}
        </svg>
        {preview && <button className="brief-preview" onClick={onDocuments} title="回到资料查看原图">
          <img src={preview.src} alt=""/><span>{preview.label} ↗</span>
        </button>}
        <div className="brief-site"><Sparkles size={16}/> {event.station}　·　{time(event.start)} UTC 起　·　{event.title}</div>
        <h2>{result?.conclusion??(running?"正在调查":"等待 AI 调查")}</h2>
        {result&&<span>{result.priority}优先级　{detail.reviews.length?"已复核":"待人工确认"}</span>}
        {report&&!report.assessment_version&&<small>旧版报告 · 未运行新增数值核验</small>}
        {!!report?.validation?.warnings.length&&<button onClick={()=>{expand(true);requestAnimationFrame(()=>{const el=document.querySelector<HTMLDetailsElement>(".briefing .validation");if(el){el.open=true;el.scrollIntoView({block:"center"})}})}}>数值核验有疑点 · 查看报告</button>}
      </div>
      {running && <p className="document-stale" role="status">新调查已启动。{result ? "下方暂时显示上一次报告，完成并通过校验后会自动更新。" : "正在读取事件、邻站和方法证据。"}</p>}
      {job?.state === "error" && <p className="error" role="alert">本次调查未生成新报告：{job.error || "请稍后重试"}。{result ? "下方仍是上一次报告。" : ""}</p>}
      {detail.documents_changed && <p className="document-stale" role="status">图片资料已更新。当前报告使用的是旧版证据，请重新调查后再核对结论。</p>}
      {!!detail.pending_documents && <p className="document-stale" role="status">{detail.pending_documents} 份图片尚未核对，本次调查不会使用。请在“现场照片与检测单”确认纳入。</p>}
      {running&&<Investigation detail={detail} job={job} open={onEvidence}/>}
      <div className="brief-grid">
        <div>
         <div className="brief-facts">
          <div><small>代表时刻温差</small><b>{deg(target?.neighbor_residual)}</b></div>
          <div><small>低于邻站 / 有效配对</small><b>{pairs.length?negative+" / "+pairs.length:"无配对"}</b></div>
          <div><small>事件跨度</small><b>{detail.event.duration_hours} 小时</b></div>
         </div>
         <CaseCurve detail={detail}/>
        </div>
        <aside className="brief-notes">
         {result?<>
         {support&&<div><b><ScanSearch size={18}/>判断依据</b><p>{linkedText(support.statement)}</p>
         {support.evidence_ids.map(id=><span key={id}><button onClick={()=>onEvidence(id)}>查看 {id}</button>{citation(id)}</span>)}</div>}
         <div><b><CircleHelp size={18}/>尚存疑点</b><p>{result.counter_evidence[0]||result.uncertainty||"报告未列出反证，仍需人工核实。"}</p></div>
         {result.next_checks[0]&&<div><b><ListChecks size={18}/>优先核查</b><p>{result.next_checks[0]}</p></div>}
         </>:<>
           <div><b><ScanSearch size={18}/>观测对照</b><p>{event.count} 条事件观测，其中 {pairs.length} 条有邻站参考。可先在曲线上核对温差。</p></div>
           <div><b><CircleHelp size={18}/>待核实的问题</b><p>邻站是否同步变化？本站是否出现连续相同读数或持续偏差？</p></div>
           <div><b><ListChecks size={18}/>现场资料</b><p>{detail.confirmed_documents ? detail.confirmed_documents+" 份已确认资料可供调查。" : "尚无已确认资料。可先补充照片，也可以直接核对观测。"}</p></div>
         </>}
        </aside>
       </div>
       {result&&<div className="brief-actions">
         <button aria-expanded={expanded} onClick={()=>expanded?expand(false):showReport()}>{expanded?"收起报告":"完整报告与依据"} · {Object.keys(report!.evidence).length} 项 {expanded?"⌃":"⌄"}</button>
         {!!result.document_impacts?.length&&<button onClick={()=>{setTab("attachments");showReport()}}>资料作用</button>}
         <button disabled={running||busy||otherRunning} onClick={onRun}>{configured?"重新调查":"连接 DeepSeek"}</button>
         <button className="primary" onClick={()=>onReview()}><SquarePen size={16}/>进入人工复核</button>
       </div>}
      {expanded&&result&&<div className="brief-full">
      {!running&&<Investigation detail={detail} job={job} open={onEvidence}/>}
      {result&&<>
      <div className="segmented" aria-label="AI 报告视图">
        {[
          ["analysis", "完整分析"],
          ...(result?.document_impacts?.length ? [["attachments", "资料作用"]] : []),
          ["claims", `依据 ${result?.claims.length || 0}`],
          ["checks", "反证与核查"],
        ].map(([id, label]) => (
          <button key={id} aria-pressed={tab === id} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>
      </>}
      {result ? (
        <div className="ai-content">
          {tab === "analysis" || tab === "attachments" ? (
            <>
              {tab === "analysis" && <><h3 className="verdict">{result.conclusion}</h3><p className="ai-summary">{linkedText(result.summary)}</p></>}
              {tab === "attachments" && !!result.document_impacts?.length && <div className="attachment-impacts">
                <h3><FileSearch size={17}/> 新增资料的作用</h3>
                {result.document_impacts.map(impact => <article className="attachment-impact" key={impact.document_id}>
                  <div className="impact-heading"><strong>{impact.effect}</strong><span>{impact.scope}</span></div>
                  <p className="impact-finding">{impact.finding}</p>
                  <p>{impact.reasoning}</p>
                  <div className="citations">{impact.evidence_ids.map(id => <button key={id} onClick={() => onEvidence(id)}>{id} 原证据</button>)}</div>
                  <div className="impact-check"><GitBranch size={16}/><div><b>下一步如何区分</b><p>{impact.next_check}</p></div></div>
                  <div className="impact-paths"><div><CheckCircle2 size={15}/><p>{impact.if_supported}</p></div><div><CircleDashed size={15}/><p>{impact.if_not_supported}</p></div></div>
                </article>)}
              </div>}
              {!!detail.confirmed_documents && !result.document_impacts?.length && <p className="chart-note">重新调查后，将逐份展示已确认资料对判断的作用。</p>}
              {tab === "analysis" && <details className="assessment-limits"><summary>判断范围与信息缺口</summary><p>{result.uncertainty}</p></details>}
              {!result.document_impacts?.length && !!result.next_checks.length && <div className="next-action"><ArrowDown size={16}/><div><b>优先核查</b><p>{result.next_checks[0]}</p></div></div>}
            </>
          ) : tab === "claims" ? (
            result.claims.map((c, i) => (
              <article className="report-claim" key={i}>
                <p>{c.statement}</p>
                <div className="citations">
                  {c.evidence_ids.map((id) => (
                    <span key={id}><button onClick={()=>onEvidence(id)}>{id} 查看原证据</button>{citation(id)}</span>
                  ))}
                </div>
              </article>
            ))
          ) : (
            <>
              <h3>反证</h3>
              {result.counter_evidence.length ? (
                result.counter_evidence.map((x, i) => <p key={i}>{x}</p>)
              ) : (
                <p className="muted">报告未列出反证，不等于不存在反证。</p>
              )}
              <h3>下一步核查</h3>
              <ol>
                {result.next_checks.map((x, i) => (
                  <li key={i}>{x}</li>
                ))}
              </ol>
            </>
          )}
        </div>
      ) : null}
      {report?.validation && (
        <details className="validation">
          <summary>
            数值核验 · {report.validation.checked_measurements.length} 项匹配
            {report.validation.warnings.length ? " / 需人工核对" : ""}
          </summary>
          <p>{report.validation.scope}</p>
          {report.validation.warnings.map((w, i) => (
            <p key={i}>{w}</p>
          ))}
        </details>
      )}
      {report&&<div className="brief-source"><button onClick={()=>download(report,"气象智核_AI调查报告.json")}>导出研判 JSON</button><small>{report.live_model?"真实模型报告":"软件测试报告"} · {time(report.created_at_utc)} UTC · {report.model} · {report.seconds} 秒 · {report.usage_tokens.toLocaleString()} tokens</small></div>}
      </div>}
      {running && (
        <div className="progress" role="status">
          <p>
            {job?.cancel_requested
              ? "正在停止模型响应"
              : job?.stage || "等待开始"}{" "}
            · 第 {job?.round || 0} 轮
            {!!job?.received_chars && <small> · 已接收 {job.received_chars.toLocaleString()} 字符，完成核验后展示结论</small>}
          </p>
          {Object.entries(toolNames).filter(([id]) => id !== "inspect_documents" || !!detail.confirmed_documents).map(([id, name]) => (
            <div key={id}>
              <span>{job!.trace.some((t) => t.tool === id) ? "✓" : "·"}</span>
              {name}
              <small>
                {job!.trace.some((t) => t.tool === id) ? "已取证" : "待取证"}
              </small>
            </div>
          ))}
          {!!detail.pending_documents && !detail.confirmed_documents && <p className="muted">图片资料尚未人工确认，本轮调查不调用图片取证。请在“现场照片与检测单”核对确认后重新调查。</p>}
          <button
            disabled={job?.cancel_requested}
            onClick={async () => {
              try {
                await api("cancel-investigation", { id: job!.id });
              } catch (e) {
                setError((e as Error).message);
              }
            }}
          >
            停止本次调查
          </button>
        </div>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {job?.state === "cancelled" && (
        <p className="muted">本次调查已停止，之前保存的报告不变。</p>
      )}
      {!report&&<div className="brief-actions">
       <button onClick={()=>onReview()}>直接人工复核</button>
       <button className="primary" disabled={running||busy||otherRunning} onClick={onRun}>{busy?"正在提交任务":otherRunning?"其他调查进行中":running?"正在调查":configured?"开始 AI 调查":"连接 DeepSeek"}</button>
      </div>}
    </section>
  );
}
