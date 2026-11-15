import { useEffect, useRef, useState } from "react";
import { FileImage, Upload, CheckCircle2, ScanEye, FileCheck2, ArrowRight } from "lucide-react";
import { api } from "./api";

type Fields = Record<string, string>;
type Document = {
  id: string; filename: string; state: string; revision: number; error?: string;
  extraction: Fields; confirmed_fields?: Fields; reviewer?: string; relation_note?: string;
  image_sha256: string; model?: string;
};
const labels: [string, string][] = [
  ["image_kind", "图片类别"], ["document_type", "资料类型"], ["station", "原文站点"], ["record_time", "原文时间与时区"],
  ["equipment", "设备"], ["visible_findings", "现场可见事实"], ["possible_impacts", "可能影响（待验证）"], ["recommended_checks", "建议核查动作"], ["observed_text", "文档原文与可见读数"], ["maintenance", "文档记载的维护内容"], ["uncertainty", "不清楚或缺失的内容"],
];
const states: Record<string, string> = { queued: "等待识别", running: "识别中", draft: "待核对", confirmed: "已纳入证据", revoked: "已移出证据", error: "识别失败" };

export default function DocumentPanel({ digest, eventId, configured, onChanged, open, onOpen, onToggle }: {
  digest: string; eventId: string; configured: boolean; onChanged: () => void;
  open: boolean; onOpen: () => void; onToggle: () => void;
}) {
  const [items, setItems] = useState<Document[]>([]), [selected, setSelected] = useState(""),
    [fields, setFields] = useState<Fields>({}), [reviewer, setReviewer] = useState(""),
    [relation, setRelation] = useState(""), [busy, setBusy] = useState(false),
    [error, setError] = useState(""), [notice, setNotice] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const item = items.find(x => x.id === selected);
  const signature = item ? `${item.id}:${item.state}:${item.revision}` : "";
  const running = items.some(x => ["queued", "running"].includes(x.state));
  useEffect(() => {
    let live = true, fetching = false;
    const controller = new AbortController();
    async function refresh() {
      if (fetching) return;
      fetching = true;
      try {
        const data = await api<Document[]>(`documents?event_id=${encodeURIComponent(eventId)}`, undefined, controller.signal);
        if (live) {
          setItems(old => JSON.stringify(old) === JSON.stringify(data) ? old : data);
          setSelected(old => data.some(x => x.id === old) ? old : data.at(-1)?.id || "");
        }
      } catch (e) { if (live && (e as Error).name !== "AbortError") setError((e as Error).message); }
      finally { fetching = false; }
    }
    void refresh();
    const timer = setInterval(refresh, running ? 1500 : 8000);
    return () => { live = false; controller.abort(); clearInterval(timer); };
  }, [eventId, digest, running]);
  useEffect(() => {
    setFields(item?.confirmed_fields || item?.extraction || {});
    setReviewer(item?.reviewer || ""); setRelation(item?.relation_note || "");
  }, [signature]);
  const base = { digest, event_id: eventId };
  async function upload(raw: File) {
    setError(""); setNotice("");
    if (raw.size > 8 * 1024 * 1024) { setError("图片不得超过 8MB"); return; }
    setBusy(true); onOpen();
    try {
      const encoded = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(",")[1]);
        reader.onerror = () => reject(new Error("图片读取失败")); reader.readAsDataURL(raw);
      });
      const record = await api<Document>("document-upload", { ...base, image_base64: encoded, filename: raw.name });
      setItems(old => [...old, record]); setSelected(record.id);
      onChanged();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function update(action: string) {
    if (!item) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const record = await api<Document>(`document-${action}`, { ...base, id: item.id, revision: item.revision, fields, reviewer, relation_note: relation });
      setItems(old => old.map(x => x.id === record.id ? record : x));
      setNotice(action === "confirm" ? "资料已保存。重新运行 AI 调查后，新报告将使用本次确认的资料。" : action === "revoke" ? "已移出后续调查；已有报告保留当时证据，请重新调查。" : "已重新开始识别。");
      onChanged();
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const imageUrl = item ? `/api/document-image?event_id=${encodeURIComponent(eventId)}&id=${item.id}` : "";
  const simulated = /模拟|AI生成|非真实/.test(JSON.stringify(fields));
  const isDocument = fields.image_kind === "文档";
  return <div className="document-panel">
    <div className="document-heading">
      <button className="document-toggle" aria-expanded={open} onClick={onToggle}><FileImage size={17} /> 现场照片与检测单 <span className="tag">{items.filter(x => x.state === "confirmed").length} 份已确认</span></button>
      <button disabled={!configured || busy || running || items.length >= 12} onClick={() => file.current?.click()}><Upload size={15} /> 上传图片</button>
      <input ref={file} hidden type="file" accept="image/png,image/jpeg" onChange={e => { const raw = e.target.files?.[0]; e.target.value = ""; if (raw) void upload(raw); }} />
    </div>
    {open && <>
      <p className="chart-note">支持设备现场照片，以及维护、检测、校准记录。AI分别提取可见事实与文档内容，核对确认后关联到当前事件。图片将发至已连接的模型。PNG/JPEG，最大 8MB。</p>
      {!configured && <p className="muted">请在模型连接中配置支持图片的模型，例如 deepseek-flash。</p>}
      {!!items.length && <div className="document-list">{items.map(x => <button key={x.id} aria-pressed={selected === x.id} onClick={() => setSelected(x.id)}><span>{x.filename}</span><small>{states[x.state]}</small></button>)}</div>}
      {item && <div className="document-body">
        <a href={imageUrl} target="_blank" rel="noreferrer" className="document-preview" title="打开原图核对"><img src={imageUrl} alt={`原始资料：${item.filename}`} /><span>打开原图</span></a>
        <div className="document-fields">
          {["queued", "running"].includes(item.state) ? <p role="status">正在识别记录。可以继续查看观测曲线或切换页面。</p> : item.state === "error" ? <><p className="error">{item.error}</p><button disabled={busy} onClick={() => void update("retry")}>重新识别</button></> : <>
            <div className="document-stage" role="status"><ScanEye size={16}/><span>已识别</span><ArrowRight size={13}/><FileCheck2 size={16}/><strong>{item.state === "confirmed" ? "已纳入 · 重新调查后生效" : "待核对 · 尚未用于研判"}</strong></div>
            <div className="document-reading">
              <div className="document-meta"><span>{fields.image_kind || "图片资料"}</span>{simulated && <span className="simulation-label">模拟示例</span>}<span>{fields.equipment || "设备待核对"}</span></div>
              <dl><div><dt>站点</dt><dd>{fields.station || "图片未注明"}</dd></div><div><dt>时间</dt><dd>{fields.record_time || "图片未注明"}</dd></div></dl>
              <h4>{isDocument ? "记录中的关键信息" : "画面中的可见现象"}</h4>
              <p>{(isDocument ? fields.maintenance || fields.observed_text : fields.visible_findings || fields.observed_text) || "请展开识别内容核对"}</p>
            </div>
            <details className="document-edit"><summary>核对或修正完整识别内容</summary>
              {labels.map(([key, label]) => <label key={key}>{label}<textarea rows={key === "observed_text" ? 4 : 2} maxLength={2500} value={fields[key] || ""} onChange={e => setFields(old => ({ ...old, [key]: e.target.value }))} /></label>)}
            </details>
            <label>资料与当前事件的关联<textarea rows={2} maxLength={1000} placeholder="核对站点、时段和时区；不一致、时间不明或模拟资料请注明" value={relation} onChange={e => setRelation(e.target.value)} /></label>
            <label>核对人<input maxLength={100} value={reviewer} onChange={e => setReviewer(e.target.value)} /></label>
            <div className="document-actions"><button className="primary" disabled={busy || !reviewer.trim() || relation.trim().length < 5} onClick={() => void update("confirm")}><CheckCircle2 size={15} /> 确认并纳入证据</button>{item.state === "confirmed" && <button disabled={busy} onClick={() => void update("revoke")}>移出证据</button>}</div>
            <small className="muted">核对后纳入，再点击右侧“重新调查”查看资料对判断的作用。原图和修订记录保存在本机。</small>
          </>}
        </div>
      </div>}
    </>}
    {running && !open && <p role="status" className="chart-note">图片正在识别，展开后可查看。</p>}
    {error && <p className="error" role="alert">{error}</p>}{notice && <p className="chart-note" role="status">{notice}</p>}
  </div>;
}
