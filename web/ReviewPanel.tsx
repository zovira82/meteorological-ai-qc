import { useState } from "react";
import type { Detail, Receipt } from "./types";
import { api, download, time, toolNames } from "./api";
type Draft = {
  expected_ai_report_sha256: string | null;
  reviewer: string;
  note: string;
  decision: string;
  agreement: string;
  request_id: string;
  expected_previous: string | null;
  evidence_ids: string[];
  disagreement_reason: string;
  followup_status: string;
  followup_owner: string;
  followup_due: string;
  closure_note: string;
};
export default function ReviewPanel({
  detail,
  digest,
  onSaved,
}: {
  detail: Detail;
  digest: string;
  onSaved: () => void;
}) {
  const storageKey = "observatory:review:v2:" + digest + ":" + detail.event.id,
    latest = detail.reviews.at(-1);
  const blank = (): Draft => ({
    expected_ai_report_sha256: detail.report_sha256,
    reviewer: latest?.reviewer || "",
    note: "",
    decision: latest?.decision || "证据不足，继续观察",
    agreement: "unknown",
    request_id: crypto.randomUUID(),
    expected_previous: latest?.sha256 || null,
    evidence_ids: [],
    disagreement_reason: "",
    followup_status: latest?.followup_status || "open",
    followup_owner: latest?.followup_owner || "",
    followup_due: latest?.followup_due || "",
    closure_note: "",
  });
  const [draft, setDraft] = useState<Draft>(() => {
    try {
      const saved = localStorage.getItem(storageKey);
      return saved ? { ...blank(), ...JSON.parse(saved) } : blank();
    } catch {
      return blank();
    }
  });
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [saved, setSaved] = useState<Receipt | null>(null);
  function update(values: Partial<Draft>) {
    const next = { ...draft, ...values, request_id: crypto.randomUUID() };
    setDraft(next);
    setSaved(null);
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
    } catch {
      setError("浏览器无法保存草稿，请勿离开当前事件。");
    }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const receipt = await api<Receipt>("event-review", {
        ...draft,
        review_schema: "v2",
        event_id: detail.event.id,
        data_sha256: digest,
        agrees_with_ai:
          draft.agreement === "unknown" ? null : draft.agreement === "yes",
      });
      setSaved(receipt);
      localStorage.removeItem(storageKey);
      setDraft({
        ...draft,
        request_id: crypto.randomUUID(),
        expected_previous: receipt.sha256,
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const evidence = [
    ["OBS", "事件原始观测与统计"],
    ["TREND", "整段趋势与邻站对照"],
    ...Object.entries(detail.report?.evidence || {}).map(([id, e]) => [
      id,
      toolNames[e.tool] || e.tool,
    ]),
  ];
  return (
    <section className="panel review-panel">
      <div className="panel-heading">
        <div>
          <h2>人工复核</h2>
          <p className="muted">
            处理范围：{detail.event.station}，本事件全部 {detail.event.count}{" "}
            条观测。原始读数不改写。
          </p>
        </div>
        <span className="tag">
          {latest ? "修订第 " + (latest.revision + 1) + " 版" : "待保存"}
        </span>
      </div>
      <form onSubmit={submit}>
        {draft.expected_ai_report_sha256 !== detail.report_sha256 && (
          <div className="error">
            AI 报告已更新，请重新核对依据。
            <button
              type="button"
              onClick={() =>
                update({
                  expected_ai_report_sha256: detail.report_sha256,
                  evidence_ids: [],
                })
              }
            >
              清空选择并核对新报告
            </button>
          </div>
        )}
        <div className="review-columns">
          <div>
            <h3>采用的依据</h3>
            <div className="evidence-checklist">
              {evidence.map(([id, label]) => (
                <label className="checkbox" key={id}>
                  <input
                    type="checkbox"
                    checked={draft.evidence_ids.includes(id)}
                    onChange={(e) =>
                      update({
                        evidence_ids: e.target.checked
                          ? [...draft.evidence_ids, id]
                          : draft.evidence_ids.filter((x) => x !== id),
                      })
                    }
                  />
                  <span>
                    {id}　{label}
                  </span>
                </label>
              ))}
            </div>
            <label>
              判断依据
              <textarea
                required
                maxLength={2000}
                rows={3}
                placeholder="写明核对结果，不只重复 AI 结论"
                value={draft.note}
                onChange={(e) => update({ note: e.target.value })}
              />
            </label>
          </div>
          <div className="review-fields">
            <div className="form-row">
              <label>
                处理结论
                <select
                  value={draft.decision}
                  onChange={(e) => update({ decision: e.target.value })}
                >
                  {["证据不足，继续观察", "保留观测", "标记待维护核查"].map(
                    (x) => (
                      <option key={x}>{x}</option>
                    ),
                  )}
                </select>
              </label>
              <label>
                复核人
                <input
                  required
                  maxLength={100}
                  value={draft.reviewer}
                  onChange={(e) => update({ reviewer: e.target.value })}
                />
              </label>
            </div>
            <small>
              “保留观测”表示本次建议接受其可用性；所有选项都保留原始数据。姓名为本机填写，未认证身份。
            </small>
            {detail.report && (
              <>
                <label>
                  与 AI 判断
                  <select
                    value={draft.agreement}
                    onChange={(e) => update({ agreement: e.target.value })}
                  >
                    <option value="unknown">尚未评价</option>
                    <option value="yes">一致</option>
                    <option value="no">存在分歧</option>
                  </select>
                </label>
                {draft.agreement === "no" && (
                  <label>
                    分歧原因
                    <textarea
                      required
                      minLength={5}
                      value={draft.disagreement_reason}
                      onChange={(e) =>
                        update({ disagreement_reason: e.target.value })
                      }
                      placeholder="哪项证据不足，或哪一步判断不成立"
                    />
                  </label>
                )}
              </>
            )}
            <label>
              后续核查状态
              <select
                value={draft.followup_status}
                onChange={(e) => update({ followup_status: e.target.value })}
              >
                <option value="open">待核查</option>
                <option value="investigating">核查中</option>
                <option value="closed">已核查并关闭</option>
              </select>
            </label>
            {draft.followup_status !== "closed" ? (
              <div className="form-row">
                <label>
                  核查负责人
                  <input
                    required
                    value={draft.followup_owner}
                    onChange={(e) => update({ followup_owner: e.target.value })}
                  />
                </label>
                <label>
                  计划复核日期
                  <input
                    required
                    type="date"
                    value={draft.followup_due}
                    onChange={(e) => update({ followup_due: e.target.value })}
                  />
                </label>
              </div>
            ) : (
              <label>
                核查结果
                <textarea
                  required
                  minLength={5}
                  rows={2}
                  value={draft.closure_note}
                  onChange={(e) => update({ closure_note: e.target.value })}
                  placeholder="记录查到的事实与关闭理由"
                />
              </label>
            )}
          </div>
        </div>
        {error && (
          <div className="error" role="alert">
            {error}
            {error.includes("新复核") && (
              <button
                type="button"
                onClick={() => {
                  update({ expected_previous: latest?.sha256 || null });
                  setError("请核对下方最新结论后再提交。");
                  onSaved();
                }}
              >
                载入最新修订
              </button>
            )}
          </div>
        )}
        <div className="review-footer">
          <small>
            草稿仅存本机浏览器，可跨刷新恢复。已保存结论追加修订，不覆盖历史。
          </small>
          <button
            className="primary"
            disabled={
              busy ||
              !!saved ||
              !draft.evidence_ids.length ||
              draft.expected_ai_report_sha256 !== detail.report_sha256
            }
          >
            {busy
              ? "保存中…"
              : saved
                ? "已保存"
                : latest
                  ? "保存修订"
                  : "确认并保存"}
          </button>
        </div>
      </form>
      {saved && (
        <div className="success" role="status">
          第 {saved.revision} 版复核已保存{" "}
          <button onClick={() => download(saved, "气象智核_复核回执.json")}>
            下载回执
          </button>
        </div>
      )}
      {!!detail.reviews.length && (
        <details>
          <summary>查看 {detail.reviews.length} 次历史复核</summary>
          {detail.reviews
            .slice()
            .reverse()
            .map((r) => (
              <article className="receipt" key={r.sha256}>
                <b>
                  第 {r.revision || 1} 版 · {r.decision}
                </b>
                <p>{r.note}</p>
                <small>
                  {r.reviewer} · {time(r.created_at_utc)} UTC ·{" "}
                  {r.followup_status === "closed"
                    ? "已关闭"
                    : r.followup_status === "investigating"
                      ? "核查中"
                      : "待核查"}
                </small>
              </article>
            ))}
        </details>
      )}
    </section>
  );
}
