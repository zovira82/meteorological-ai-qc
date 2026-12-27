import { facts,sourceLabel } from "./CaseFacts";
import {CircleCheck,Eye,Wrench,Sparkles,ChevronLeft,ArrowRight,Quote} from "lucide-react";
import { useState,useRef,useEffect } from "react";
import type { Detail, Receipt } from "./types";
import { api, download, time } from "./api";
import {ReportFile} from "./CaseLog";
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
  active,
  detail,
  digest,
  onSaved,citation,clearCitation,onEvidence,canNext,
}: {
  active: boolean;
  detail: Detail;
  digest: string;
  onSaved: (next:boolean)=>void; citation:{id:string;event:string;hash:string|null}|null; clearCitation:()=>void; onEvidence:(id:string)=>void;canNext:boolean;
}) {
  const storageKey = "observatory:review:v2:" + digest + ":" + detail.event.id,
    latest = detail.reviews.at(-1);
  const blank = (): Draft => ({
    expected_ai_report_sha256: detail.report_sha256,
    reviewer: latest?.reviewer || "",
    note: "",
    decision: latest?.decision || "",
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
  const [writing,write]=useState(false);
  const scroll=useRef<HTMLDivElement>(null);
  const step=(value:boolean)=>{write(value);if(scroll.current)scroll.current.scrollTop=0};
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [saved, setSaved] = useState<Receipt | null>(null);
  function update(values: Partial<Draft>) {
    const next = { ...draft, ...values, request_id: crypto.randomUUID() };
    setDraft(next);
    setSaved(null);setDirty(true);setError("");
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));fail(false);
    } catch {
      fail(true);
    }
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if(!writing||blocked)return;const next=(e.nativeEvent as SubmitEvent).submitter?.getAttribute("value")==="next";
    setBusy(true);
    setError("");
    try {
      const receipt = await api<Receipt>("event-review", {
        ...draft,
        followup_due:closed?"":draft.followup_due,followup_owner:closed?"":draft.followup_owner,closure_note:closed?draft.closure_note:"",
        disagreement_reason:draft.agreement==="no"?draft.disagreement_reason:"",
        review_schema: "v2",
        event_id: detail.event.id,
        data_sha256: digest,
        agrees_with_ai:
          draft.agreement === "unknown" ? null : draft.agreement === "yes",
      });
      setSaved(receipt);
      try{localStorage.removeItem(storageKey)}catch{fail(true)}setDirty(false);
      setDraft({
        ...draft,
        request_id: crypto.randomUUID(),
        expected_previous: receipt.sha256,
      });
      onSaved(next);
    } catch (e) {
      setError((e as Error).message);
      requestAnimationFrame(()=>document.querySelector(".review-scroll .error")?.scrollIntoView({block:"nearest"}));
    } finally {
      setBusy(false);
    }
  }
  const {obs,trend}=facts(detail);
  const stale=draft.expected_ai_report_sha256!==detail.report_sha256;
  const outdated=!!detail.documents_changed;
  const [dirty,setDirty]=useState(()=>{try{return !!localStorage.getItem(storageKey)}catch{return false}});
  const [failed,fail]=useState(false);
  const [more,setMore]=useState(false);
  const notes=useRef<HTMLTextAreaElement>(null);
  const selected=draft.evidence_ids;
  const refs=Object.keys(detail.report?.evidence??{});
  const hasExpired=selected.some(id=>id!=="OBS"&&id!=="TREND"&&(!refs.includes(id)||outdated));
  useEffect(()=>{
    if(!citation)return;
    if(citation.event===detail.event.id&&citation.hash===detail.report_sha256&&!stale&&!outdated&&refs.includes(citation.id)){
      if(!selected.includes(citation.id))update({evidence_ids:[...selected,citation.id]});
      step(false);setMore(false)
    }
    clearCitation()
  },[citation]);
  const closed=draft.followup_status==="closed";
  const missing=[
    !selected.length&&"选择依据",
    !draft.decision&&"处理结论",
    !draft.note.trim()&&"判断依据",
    !draft.reviewer.trim()&&"复核人",
    draft.agreement==="no"&&draft.disagreement_reason.trim().length<5&&"分歧原因至少 5 字",
    draft.decision&&(closed?draft.closure_note.trim().length<5&&"核查结果至少 5 字":!draft.followup_owner.trim()&&"负责人"),
    draft.decision&&!closed&&!draft.followup_due&&"计划日期",
    stale&&"重新核对报告",
    hasExpired&&"移除失效证据"
  ].filter(Boolean);
  const firstMissing=[!draft.decision&&"处理结论",!selected.length&&"依据",draft.agreement==="no"&&draft.disagreement_reason.trim().length<5&&"分歧原因至少 5 字",stale&&"核对新报告",hasExpired&&"移除失效证据"].filter(Boolean)
  const blocked=busy||!!saved||!!missing.length;
  function toggle(id:string){
    update({evidence_ids:selected.includes(id)?selected.filter(k=>k!==id):[...selected,id]})
  }
  const citeFacts=()=>{
    const lines=[
      selected.includes("OBS")?obs+"。":"",
      selected.includes("TREND")?trend+"。":"",
      ...selected.filter(id=>refs.includes(id)).map(id=>"〔"+id+" "+sourceLabel(detail,id)+"〕")
    ].filter(x=>x&&!draft.note.includes(x));
    const note=[draft.note,...lines].filter(Boolean).join("\n");
    if(note.length>2000){setError("引用后将超过 2000 字，请先精简内容。");return}
    if(lines.length)update({note});
    requestAnimationFrame(()=>notes.current?.focus());
  };
  function due(days:number){
    const date=new Date();date.setDate(date.getDate()+days);
    return [date.getFullYear(),String(date.getMonth()+1).padStart(2,"0"),String(date.getDate()).padStart(2,"0")].join("-");
  }
  const option=(id:string,title:string,text:string)=><label className="source-row" key={id}>
    <input type="checkbox" checked={selected.includes(id)} onChange={()=>toggle(id)} disabled={stale||(outdated&&refs.includes(id)&&!selected.includes(id))}/>
    <span><b>{title}</b><small>{text}</small></span>
  </label>;
  return (<section inert={!active} className="panel review-panel decision-sheet" id="human-review" tabIndex={-1}>
  <form onSubmit={submit}><div className="review-scroll" ref={scroll}><fieldset disabled={busy} className="edit-fields">
    {stale&&<div className="error">AI 报告已更新，原草稿已保留。请重新核对引用和文字。<button type="button" onClick={()=>update({expected_ai_report_sha256:detail.report_sha256,evidence_ids:[]})}>清空选择并核对新报告</button></div>}
    {outdated&&<p className="document-stale">现场资料已更新，请移除旧报告引用或重新调查。</p>}
    <div className="decision-grid">
      <div className="decision-form">
        {!writing?<>
        <div className="decision-heading"><b>{latest?"修订第 "+(latest.revision+1)+" 版":"处理结论"}</b><small>1 / 2　·　{detail.event.count} 条观测</small></div>
        <div className="decision-pick" role="group" aria-label="处理结论">
          {(["保留观测","证据不足，继续观察","标记待维护核查"] as const).map((v,i)=><button key={v} type="button" aria-pressed={draft.decision===v} onClick={()=>update({decision:v})}>{i===0?<CircleCheck size={18}/>:i===1?<Eye size={18}/>:<Wrench size={18}/>}{["保留观测","继续观察","维护核查"][i]}</button>)}
        </div>
        {detail.report&&<div className="agreement"><span><Sparkles size={15}/> AI 研判 · {detail.report.result.conclusion}</span>
        <div role="group" aria-label="与 AI 判断">{[["yes","认同"],["no","不认同"],["unknown","暂不评价"]].map(([id,title])=>
        <button type="button" key={id} aria-pressed={draft.agreement===id} onClick={()=>update({agreement:id})}>{title}</button>)}</div></div>}
        {draft.agreement==="no"&&<label>分歧原因<textarea required minLength={5} rows={2} value={draft.disagreement_reason} onChange={e=>update({disagreement_reason:e.target.value})} placeholder="哪项证据不足，或哪一步判断不成立"/></label>}
      <div className="decision-facts">

        <div className="proof-title"><b>采用的依据</b><small>已选 {selected.length} 项</small>
        </div>
        {option("OBS","原始观测",obs)}
        {option("TREND","趋势与邻站",trend)}
        {selected.filter(id=>refs.includes(id)).map(id=><div className="picked-ref" key={id}><span>{id} · {sourceLabel(detail,id)}</span><button type="button" onClick={()=>toggle(id)}>移除</button></div>)}
        {!!refs.length&&<details open={more} onToggle={e=>setMore(e.currentTarget.open)}>
          <summary>AI 取证记录 · {refs.length} 项 {selected.filter(id=>refs.includes(id)).length?"（已选 "+selected.filter(id=>refs.includes(id)).join("、")+"）":""}</summary>
          {refs.map(id=><div className="proof-entry" key={id}>{option(id,id+"　"+sourceLabel(detail,id),detail.report?.result.claims.find(c=>c.evidence_ids.includes(id))?.statement||"查看原始记录后再选择")}<button type="button" onClick={()=>onEvidence(id)}>原文 ↗</button></div>)}
        </details>}
      </div>
        </>:<>
        <div className="decision-heading"><b>复核意见</b><small>2 / 2　·　{draft.decision}</small></div>
        <div className="proof-title"><b>判断依据</b><button type="button" onClick={citeFacts} disabled={!selected.length||stale||hasExpired}><Quote size={15}/>引用所选依据（{selected.length}）</button></div>
        <label><textarea aria-label="判断依据" ref={notes} required maxLength={2000} rows={2} value={draft.note} onChange={e=>update({note:e.target.value})} placeholder="可引用已选依据，再写下你的核查结果和理由"/></label>
        <div className="decision-pair">
          <label>复核人<input required maxLength={100} placeholder="本机填写，身份未验证" value={draft.reviewer} onChange={e=>update({reviewer:e.target.value})}/></label>
          {draft.decision?<label>后续核查状态<select value={draft.followup_status} onChange={e=>update({followup_status:e.target.value})}><option value="open">待核查</option><option value="investigating">核查中</option><option value="closed">已核查并关闭</option></select></label>:<small className="plan-hint">选择处理结论后安排核查</small>}
        </div>
        {draft.decision&&(closed?<label>核查结果<textarea rows={2} required minLength={5} placeholder="记录查到的事实与关闭理由" value={draft.closure_note} onChange={e=>update({closure_note:e.target.value})}/></label>:<>
        <div className="decision-pair">
          <label>核查负责人<input required value={draft.followup_owner} onChange={e=>update({followup_owner:e.target.value})}/></label>
          <label>计划复核日期<input required type="date" value={draft.followup_due} onChange={e=>update({followup_due:e.target.value})}/></label>
        </div>
        <div className="decision-pair quick-fill"><button type="button" disabled={!draft.reviewer.trim()} onClick={()=>update({followup_owner:draft.reviewer})}>由我负责</button>
          <div>{[1,3,7].map(n=><button type="button" key={n} onClick={()=>update({followup_due:due(n)})}>{n===1?"明天":n+" 天后"}</button>)}</div>
        </div></>)}
        </>}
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
                  onSaved(false);
                }}
              >
                载入最新修订
              </button>
            )}
          </div>
        )}

      </fieldset>
      {saved && (
        <div className="success" role="status">
          第 {saved.revision} 版复核已保存{" "}
          <button type="button" onClick={() => download(saved, "气象智核_复核回执.json")}>
            下载回执
          </button>
          <ReportFile id={detail.event.id} digest={digest}/>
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
      </div><footer className="decision-footer">
       <div role="status">{failed?<strong>本机无法保存草稿，请勿切换事件</strong>:dirty?<small>草稿已存本机</small>:null}
       {!writing?<small>{firstMissing.length?"还需"+firstMissing.join("、"):"已选 "+selected.length+" 项依据"}</small>:!saved&&<small>{missing.length?"还需"+missing.join("、"):"已填完整，请确认后保存"}</small>}</div>
       {!writing?<button type="button" className="primary to-opinion" disabled={busy||!!firstMissing.length} onClick={()=>step(true)}>下一步 · 填写意见 <ArrowRight size={18}/></button>:<>
       <button type="button" onClick={()=>step(false)} disabled={busy} aria-label="返回处理结论"><ChevronLeft size={18}/>返回</button>
       <button disabled={blocked} className={canNext?"":"primary"} type="submit">{busy?"保存中…":saved?"已保存":latest?"保存修订":"保存"}</button>
       {canNext&&<button className="primary" value="next" type="submit" disabled={blocked}>保存并下一件 →</button>}
       </>}
      </footer>
    </form>
    </section>
  );
}
