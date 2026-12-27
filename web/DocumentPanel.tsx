import {InspectionReplay} from "./InspectionReplay";
import {useEventCursor} from "./CaseFacts";
import ObservationPlot from "./ObservationPlot";
import type { Detail } from "./types";

import { Sparkles, CloudUpload } from "lucide-react";
import { ImageCrosscheck, EvidenceImage, type Anchor } from "./ImageCrosscheck";
import { useEffect, useRef, useState } from "react";
import { FileImage, Upload, CheckCircle2, ScanEye, FileCheck2, ArrowRight } from "lucide-react";
import { FieldExamples, preparePhotoExamples } from "./FieldExamples";
import { api, time } from "./api";

type Fields = Record<string, string>;
type Document = {
  id: string;
  filename: string;
  state: string;
  revision: number;
  error?: string;
  extraction: Fields;
  confirmed_fields?: Fields;
  reviewer?: string;
  relation_note?: string;
  image_sha256: string;
  anchors?: Anchor[];
  model?: string;
  live_model?: boolean;
  usage_tokens?: number;
};
const labels: [string, string][] = [
  ["image_kind", "图片类别"],
  ["document_type", "资料类型"],
  ["station", "原文站点"],
  ["record_time", "原文时间与时区"],
  ["equipment", "设备"],
  ["visible_findings", "现场可见事实"],
  ["possible_impacts", "可能影响（待验证）"],
  ["recommended_checks", "建议核查动作"],
  ["observed_text", "文档原文与可见读数"],
  ["maintenance", "文档记载的维护内容"],
  ["uncertainty", "不清楚或缺失的内容"],
];
const states: Record<string, string> = {
  queued: "等待识别",
  running: "识别中",
  draft: "已识别 · 待核对",
  confirmed: "已纳入证据",
  revoked: "已移出证据",
  error: "识别失败",
};

function DocumentTrend({detail}: {detail: Detail}) {
  const rows = detail.observations;
  const [cursor, setCursor] = useState<number>();
  const {lockedTime,lock}=useEventCursor();
  if (!rows.length) return null;
  const target = rows.findIndex(r => r.row_id === detail.event.representative);
  const fixed=lockedTime?rows.findIndex(r=>r.time===lockedTime):-1;
  const index = fixed>=0?fixed:Math.min(cursor ?? (target < 0 ? rows.length-1 : target),rows.length-1);
  return <div className="document-trend">
    <div className="line-key"><span>本站气温</span><span>邻站参考</span>
      {lockedTime && fixed<0 && <small>定位时刻不在事件记录中</small>}
      <button type="button" onClick={()=>{setCursor(index);lock(fixed>=0?undefined:rows[index].time)}}>{fixed>=0?"解除定位":"锁定时刻"}</button>
    </div>
    <ObservationPlot rows={rows} index={index} select={(i,pin)=>{
      const next=Math.max(0,Math.min(rows.length-1,i));
      setCursor(next);
      if(pin)lock(rows[next].time);
    }} difference={false} locked={fixed>=0} band/>
  </div>;
}

export default function DocumentPanel({
  detail,
  onStage,
  digest,
  eventId,
  configured, model, exampleVision,
  onChanged,
  open,
  onOpen,
  onToggle,
}: {
  detail: Detail;
  onStage: (stage: string) => void;
  digest: string;
  eventId: string;
  configured: boolean;
  model: string;
  exampleVision: boolean;
  onChanged: () => void;
  open: boolean;
  onOpen: () => void;
  onToggle: () => void;
}) {
  const [items, setItems] = useState<Document[]>([]),
    [selected, setSelected] = useState(""),
    [fields, setFields] = useState<Fields>({}),
    [reviewer, setReviewer] = useState(""),
    [relation, setRelation] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  const [ready, setReady] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const item = items.find((x) => x.id === selected);
  const signature = item ? `${item.id}:${item.state}:${item.revision}` : "";
  useEffect(()=>{
    if(ready && !items.length && !open && !error)return preparePhotoExamples();
  },[ready,items.length,open,error]);
  const running = items.some((x) => ["queued", "running"].includes(x.state));
  const awaitingReview = items.filter((x) => x.state === "draft").length;
  useEffect(() => {
    let live = true,
      fetching = false;
    const controller = new AbortController();
    async function refresh() {
      if (fetching) return;
      fetching = true;
      try {
        const data = await api<Document[]>(
          `documents?event_id=${encodeURIComponent(eventId)}`,
          undefined,
          controller.signal,
        );
        if (live) {
          setItems((old) => (JSON.stringify(old) === JSON.stringify(data) ? old : data));
          setSelected((old) => (data.some((x) => x.id === old) ? old : data.at(-1)?.id || ""));
        }
      } catch (e) {
        if (live && (e as Error).name !== "AbortError") setError((e as Error).message);
      } finally {
        fetching = false;
        if (live) setReady(true);
      }
    }
    void refresh();
    const timer = setInterval(refresh, running ? 1500 : 8000);
    return () => {
      live = false;
      controller.abort();
      clearInterval(timer);
    };
  }, [eventId, digest, running]);
  useEffect(() => {
    setFields(item?.confirmed_fields || item?.extraction || {});
    setReviewer(item?.reviewer || "");
    setRelation(item?.relation_note || "");
  }, [signature]);
  const base = { digest, event_id: eventId };
  async function upload(raw: File) {
    setError("");
    setNotice("");
    if (raw.size > 8 * 1024 * 1024) {
      setError("图片不得超过 8MB");
      return;
    }
    setBusy(true);
    onOpen();
    try {
      const encoded = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(",")[1]);
        reader.onerror = () => reject(new Error("图片读取失败"));
        reader.readAsDataURL(raw);
      });
      const record = await api<Document>("document-upload", {
        ...base,
        image_base64: encoded,
        filename: raw.name,
      });
      setItems((old) => [...old, record]);
      setSelected(record.id);
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function update(action: string) {
    if (!item) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const record = await api<Document>(`document-${action}`, {
        ...base,
        id: item.id,
        revision: item.revision,
        fields,
        reviewer,
        relation_note: relation,
      });
      setItems((old) => old.map((x) => (x.id === record.id ? record : x)));
      setNotice(
        action === "confirm"
          ? "资料已保存。重新运行 AI 调查后，新报告将使用本次确认的资料。"
          : action === "revoke"
            ? "已移出后续调查；已有报告保留当时证据，请重新调查。"
            : "已重新开始识别。",
      );
      onChanged();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const imageUrl = item ? `/api/document-image?event_id=${encodeURIComponent(eventId)}&id=${item.id}` : "";
  const comparable = items.filter((x) => x.id !== item?.id && ["draft", "confirmed"].includes(x.state));
  const repeated = comparable.some((x) => x.image_sha256 === item?.image_sha256);
  const simulated = /模拟|AI生成|非真实/.test(JSON.stringify(fields) + (item?.filename || ""));
  const isDocument = fields.image_kind === "文档";
  const paired = detail.observations.flatMap((r) =>
    r.temp_c == null || r.neighbor_temp_v2 == null ? [] : [Math.abs(r.temp_c - r.neighbor_temp_v2)],
  );
  const ai = (
    <div className="au-note doc-ai">
      <h4>
        <Sparkles size={17} /> AI 研判
      </h4>
      <p>
        {detail.documents_changed
          ? "资料已变更，请重新调查。"
          : detail.report?.result?.conclusion || "尚未生成报告。可先核对观测曲线和现场资料。"}
      </p>
      <div>
        {detail.report && !detail.documents_changed ? <button onClick={()=>onStage("review")}>进入人工复核</button> : <button onClick={() => onStage("evidence")}>回看事件曲线</button>}
        <button onClick={() => onStage("ai")}>
          {detail.documents_changed ? "前往重新调查" : detail.report ? "查看研判" : "前往 AI 研判"} <ArrowRight size={16} />
        </button>
      </div>
    </div>
  );
  return (
    <div className="document-panel" data-ready={!!item && open}>
      <div className="file-context"><strong>{detail.event.station} · 现场资料</strong><time>{time(detail.event.start)} UTC 起 · {detail.event.title}</time></div>
      <div className="document-heading">
        <button className="document-toggle" aria-expanded={open} onClick={onToggle}>
          <FileImage size={17} /> 现场照片与检测单{" "}
          <span className="tag">
            {items.filter((x) => x.state === "confirmed").length} 份已确认
            {awaitingReview ? ` · ${awaitingReview} 份待核对` : ""}
          </span>
        </button>
        <button
          disabled={!configured || busy || running || items.length >= 12}
          onClick={() => file.current?.click()}
        >
          <Upload size={15} /> 上传图片
        </button>
        <input
          ref={file}
          hidden
          type="file"
          accept="image/png,image/jpeg"
          onChange={(e) => {
            const raw = e.target.files?.[0];
            e.target.value = "";
            if (raw) void upload(raw);
          }}
        />
      </div>
      {awaitingReview > 0 && !open && (
        <p className="document-review-hint" role="status">
          图片识别已完成。点击下方图片，核对原图并填写资料关联、核对人；确认后重新调查，AI
          才会使用该资料。模拟图片仅用于演示。
        </p>
      )}
      {!open && (
        <div className="document-gallery">
          {items.length ? (
            items.slice(0, 3).map((x) => (
              <button
                key={x.id}
                className="document-thumbnail"
                onClick={() => {
                  setSelected(x.id);
                  onOpen();
                }}
              >
                <img
                  loading="lazy"
                  src={`/api/document-image?event_id=${encodeURIComponent(eventId)}&id=${x.id}`}
                  alt={x.filename}
                />
                <span>{x.filename}</span>
                <small>{states[x.state]}</small>
              </button>
            ))
          ) : (
            <div className="document-empty">
              <FileImage size={36} />
              <h3>让现场资料与观测相互印证</h3>
              <p>上传设备照片、巡检或校准记录，核对后纳入本事件的 AI 调查。</p>
              <span>PNG / JPEG · 单张不超过 8 MB</span>
            </div>
          )}
        </div>
      )}
      {open && (
        <>
          {!ready ? (
            <p>读取现场资料…</p>
          ) : (
            !items.length &&
            !error && (
              <div className="doc-blank">
                <FieldExamples context={{event:detail.event, digest, model, configured, available:exampleVision}}/>
                <aside>
                  <div className="add-material">
                    <CloudUpload size={32}/>
                    <h2>添加本事件资料</h2>
                    {configured ? <div className="ir-actions">
                      <button className="primary" disabled={busy} onClick={() => file.current?.click()}>
                        <Upload size={16}/>{busy ? "上传中…" : "选择图片"}
                      </button>
                      <InspectionReplay/>
                    </div> : <>
                      <p>上传现场照片、巡检记录或校准单。核对并确认后，重新调查即可引用。</p>
                      <InspectionReplay/>
                    </>}
                    <small>{configured?"上传 PNG / JPEG，单张 ≤ 8 MB，图片将发送给所连模型。":"回放无需密钥。上传新图需先连接视觉模型。"}</small>
                  </div>
                  <h3>关联观测</h3>
                  <div className="trace-duo">
                    <div>
                      <small>事件记录</small>
                      <b>{detail.event.count} 条</b>
                    </div>
                    <div>
                      <small>最大绝对温差</small>
                      <b>{paired.length ? Math.max(...paired).toFixed(1) + "°C" : "无配对"}</b>
                    </div>
                  </div>
                  <DocumentTrend detail={detail}/>
                  {ai}
                </aside>
              </div>
            )
          )}
          {(items.length > 0 || error) && <div className="chart-note"><InspectionReplay/> 上传会发送图片给已连接的模型。PNG / JPEG，单张 ≤ 8 MB。</div>}
          {!configured && !!items.length && <p className="muted">请在模型连接中配置支持图片的模型，例如 deepseek-flash。</p>}

          {item && (
            <div className="document-body">
              <div className="doc-media">
                <EvidenceImage
                  key={item.id}
                  src={imageUrl}
                  filename={item.filename}
                  anchors={(item.anchors || []).filter((a) => fields[a.field]?.includes(a.quote))}
                />
                <div className="doc-strip">
                  {items.map((x) => (
                    <button
                      key={x.id}
                      title={x.filename}
                      aria-pressed={item.id === x.id}
                      onClick={() => setSelected(x.id)}
                    >
                      <img
                        alt=""
                        src={"/api/document-image?" + new URLSearchParams({ event_id: eventId, id: x.id })}
                      />
                      <span>
                        {x.filename}
                        <small>{states[x.state]}</small>
                      </span>
                    </button>
                  ))}
                </div>
              </div>
              <div className="document-fields" key={item.id}>
                <div className="doc-head">
                  <h3>资料核对</h3>
                  {["draft", "confirmed", "revoked"].includes(item.state) && (
                    <button
                      onClick={(event) => {
                        const form = event.currentTarget
                          .closest(".document-fields")
                          ?.querySelector<HTMLDetailsElement>(".confirm-record");
                        if (form) {
                          form.open = true;
                          form.scrollIntoView({ block: "center" });
                          form.querySelector("textarea")?.focus({ preventScroll: true });
                        }
                      }}
                    >
                      {item.state === "confirmed" ? "修改确认" : "核对并确认"} <ArrowRight size={14} />
                    </button>
                  )}
                </div>
                {["queued", "running"].includes(item.state) ? (
                  <p role="status">正在识别记录。可以继续查看观测曲线或切换页面。</p>
                ) : item.state === "error" ? (
                  <>
                    <p className="error">{item.error}</p>
                    <button disabled={busy} onClick={() => void update("retry")}>
                      重新识别
                    </button>
                  </>
                ) : (
                  <>
                    <div className="document-stage" role="status">
                      <ScanEye size={16} />
                      <span>已识别</span>
                      <ArrowRight size={13} />
                      <FileCheck2 size={16} />
                      <strong>
                        {item.state === "confirmed" ? "已纳入 · 重新调查后生效" : "待核对 · 尚未用于研判"}
                      </strong>
                    </div>
                    <div className="document-reading">
                      <small>{item.live_model ? "在线模型识别 · "+item.model+" · "+(item.usage_tokens??0)+" tokens" : item.model==="manual_demo_transcription"?"人工转录 · 演示资料":"未验证识别来源"}</small>
                      <div className="document-meta">
                        <span>{fields.image_kind || "图片资料"}</span>
                        {simulated && <span className="simulation-label">模拟示例</span>}
                        <span>{fields.equipment || "设备待核对"}</span>
                      </div>
                      <dl>
                        <div>
                          <dt>站点</dt>
                          <dd>{fields.station || "图片未注明"}</dd>
                        </div>
                        <div>
                          <dt>时间</dt>
                          <dd>{fields.record_time || "图片未注明"}</dd>
                        </div>
                      </dl>
                      {repeated && <p role="status">同一张图片已上传，重复资料不构成独立证据。</p>}
                      <ImageCrosscheck
                        eventId={eventId}
                        digest={digest}
                        station={fields.station}
                        record_time={fields.record_time}
                      />
                      <h4>{isDocument ? "记录中的关键信息" : "画面中的可见现象"}</h4>
                      <p>
                        {(isDocument
                          ? fields.maintenance || fields.observed_text
                          : fields.visible_findings || fields.observed_text) || "请展开识别内容核对"}
                      </p>
                    </div>
                    {!!comparable.length && (
                      <details className="document-edit">
                        <summary>对照其他图片 · {comparable.length} 份</summary>
                        {comparable.map((x) => {
                          const other = x.confirmed_fields || x.extraction;
                          const differs = (k: string) =>
                            fields[k] && other[k] && fields[k].trim() !== other[k].trim();
                          return (
                            <button className="compare-photo" key={x.id} onClick={() => setSelected(x.id)}>
                              <img
                                alt=""
                                src={
                                  "/api/document-image?" + new URLSearchParams({ event_id: eventId, id: x.id })
                                }
                              />
                              <span>
                                {x.filename} · {states[x.state]}
                                <br />
                                {other.station || "站名缺失"}　{other.record_time || "时间缺失"}
                                <br />
                                {x.image_sha256 === item.image_sha256
                                  ? "原图相同"
                                  : differs("station") || differs("record_time")
                                    ? "站名或时间写法不同，需核对"
                                    : "未发现直接冲突"}
                              </span>
                            </button>
                          );
                        })}
                      </details>
                    )}
                    <details className="document-edit">
                      <summary>核对或修正完整识别内容</summary>
                      {labels.map(([key, label]) => (
                        <label key={key}>
                          {label}
                          <textarea
                            rows={key === "observed_text" ? 4 : 2}
                            maxLength={2500}
                            value={fields[key] || ""}
                            onChange={(e) => setFields((old) => ({ ...old, [key]: e.target.value }))}
                          />
                        </label>
                      ))}
                    </details>
                    <details className="document-edit confirm-record">
                      <summary>
                        {item.state === "confirmed" ? "修改核对信息或移出证据" : "填写关联说明并核对资料"}
                      </summary>
                      <label>
                        资料与当前事件的关联
                        <textarea
                          rows={2}
                          maxLength={1000}
                          placeholder="说明站点、时段和时区；模拟资料请明确写明仅用于演示"
                          value={relation}
                          onChange={(e) => setRelation(e.target.value)}
                          aria-describedby="document-relation-help"
                        />
                      </label>
                      <div id="document-relation-help" className="document-relation-help">
                        <span>
                          至少填写 5 个字，说明资料与当前事件的关系；当前 {relation.trim().length} 字。
                        </span>
                        {simulated && (
                          <button
                            type="button"
                            onClick={() =>
                              setRelation("模拟演示图片，与当前事件无真实维护关联；仅用于界面取证流程演示。")
                            }
                          >
                            填入模拟资料说明
                          </button>
                        )}
                      </div>
                      <label>
                        核对人
                        <input maxLength={100} value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
                      </label>
                      {item.state === "draft" && (
                        <p className="document-review-hint">
                          识别已经结束。请对照原图核对内容；模拟资料需在关联说明中写明“仅用于演示，非真实维护记录”，再填写核对人并确认。
                        </p>
                      )}
                      <div className="document-actions">
                        <button
                          className="primary"
                          disabled={busy || !reviewer.trim() || relation.trim().length < 5}
                          title={
                            !reviewer.trim()
                              ? "请填写核对人"
                              : relation.trim().length < 5
                                ? "资料关联说明至少 5 个字"
                                : undefined
                          }
                          onClick={() => void update("confirm")}
                        >
                          <CheckCircle2 size={15} /> 确认并纳入证据
                        </button>
                        {item.state === "confirmed" && (
                          <button disabled={busy} onClick={() => void update("revoke")}>
                            移出证据
                          </button>
                        )}
                      </div>
                      <small className="muted">
                        纳入证据后，可前往 AI 研判重新调查。原图和修订记录保存在本机。
                      </small>
                    </details>
                  </>
                )}
                {ai}
              </div>
            </div>
          )}
        </>
      )}
      {running && !open && (
        <p role="status" className="chart-note">
          图片正在识别，展开后可查看。
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="chart-note" role="status">
          {notice}
        </p>
      )}
    </div>
  );
}
