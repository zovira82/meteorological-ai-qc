import { useEffect, useState } from "react";
import { FileSearch, GitBranch, ArrowDown, CheckCircle2, CircleDashed } from "lucide-react";
import type { Detail, Job } from "./types";
import { api, toolNames, time, download } from "./api";
export default function AiPanel({
  detail,
  job,
  configured,
  onRun,
  onEvidence,
}: {
  detail: Detail;
  job?: Job;
  configured: boolean;
  onRun: () => void;
  onEvidence: (id: string) => void;
}) {
  const [tab, setTab] = useState(detail.report?.result.document_impacts?.length ? "attachments" : "analysis"),
    [error, setError] = useState("");
  const report = detail.report,
    result = report?.result,
    running = !!job && ["running", "queued"].includes(job.state);
  useEffect(()=>{if(result?.document_impacts?.length)setTab("attachments");},[report?.created_at_utc]);
  return (
    <section className="panel ai-panel">
      <div className="panel-heading">
        <h2>AI 研判</h2>
        <span className="tag">
          {running ? "调查中" : result ? result.priority + "优先级" : "待调查"}
        </span>
      </div>
      {detail.documents_changed && <p className="document-stale" role="status">图片资料已更新。当前报告使用的是旧版证据，请重新调查后再核对结论。</p>}
      {!!detail.pending_documents && <p className="document-stale" role="status">{detail.pending_documents} 份图片尚未核对，本次调查不会使用。请在“现场照片与检测单”确认纳入。</p>}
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
      {result ? (
        <div className="ai-content">
          {tab === "analysis" || tab === "attachments" ? (
            <>
              {tab === "analysis" && <><h3 className="verdict">{result.conclusion}</h3><p className="ai-summary">{result.summary}</p></>}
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
                    <button key={id} onClick={() => onEvidence(id)}>
                      {id} 查看原证据
                    </button>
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
      ) : (
        <div className="ai-content empty-ai">
          <h3>从观测中核查两种可能</h3>
          <p>
            区域天气变化，或本站设备异常。AI
            将对照整个事件的时间变化、邻站和方法资料，保留反证与信息缺口。
          </p>
          <p>未配置接口时仍可查看观测和人工复核。</p>
        </div>
      )}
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
      {running && (
        <div className="progress" role="status">
          <p>
            {job?.cancel_requested
              ? "正在停止模型响应"
              : job?.stage || "等待开始"}{" "}
            · 第 {job?.round || 0} 轮
            {!!job?.received_chars && <small> · 已接收 {job.received_chars.toLocaleString()} 字符，完成核验后展示结论</small>}
          </p>
          {Object.entries(toolNames).map(([id, name]) => (
            <div key={id}>
              <span>{job!.trace.some((t) => t.tool === id) ? "✓" : "·"}</span>
              {name}
              <small>
                {job!.trace.some((t) => t.tool === id) ? "已取证" : "待取证"}
              </small>
            </div>
          ))}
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
      {(job?.state === "error" || error) && (
        <p className="error" role="alert">
          {error || job?.error}
        </p>
      )}
      {job?.state === "cancelled" && (
        <p className="muted">本次调查已停止，之前保存的报告不变。</p>
      )}
      <div className="ai-actions">
        <button className="primary" disabled={running} onClick={onRun}>
          {running
            ? "正在调查"
            : configured
              ? report
                ? "重新调查"
                : "开始 AI 调查"
              : "连接 DeepSeek"}
        </button>
        {report && (
          <button onClick={() => download(report, "气象智核_AI调查报告.json")}>
            导出报告
          </button>
        )}
      </div>
      {report && (
        <small className="report-meta">
          {report.live_model ? "真实模型报告" : "软件测试报告"} ·{" "}
          {time(report.created_at_utc)} UTC
          <br />
          {report.model} · {report.seconds} 秒 ·{" "}
          {report.usage_tokens.toLocaleString()} tokens
          {!report.assessment_version ? " · 旧版报告，未运行新增数值核验" : ""}
        </small>
      )}
    </section>
  );
}
