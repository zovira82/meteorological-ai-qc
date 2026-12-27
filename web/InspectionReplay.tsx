import {useRef,useState} from "react";
import {PlayCircle, X, ScanLine, Check, FileSearch, Wrench, ArrowLeft, ClipboardList, CircleHelp, MapPin} from "lucide-react";
import {record} from "./inspectionHistory";
import {time} from "./api";
import "./inspection-replay.css";

export function InspectionReplay(){
  const modal=useRef<HTMLDialogElement>(null);
  const [tab,select]=useState<"summary"|"source"|"detail">("summary");
  const {fields:f,impact:d}=record;
  return <>
    <button type="button" className="replay-open" onClick={()=>{select("summary");modal.current?.showModal()}}>
      <PlayCircle size={17}/>巡检单研判回放
    </button>
    <dialog className="inspection-replay" ref={modal} aria-label="巡检单研判回放"
      onClick={e=>{if(e.target===modal.current)modal.current.close()}}>
      <div className="ir-top"><ClipboardList size={23}/><b>巡检单研判回放</b><span>模拟案例</span>
        <button type="button" aria-label="关闭回放" onClick={()=>modal.current?.close()}><X size={21}/></button>
      </div>
      <div className="ir-grid">
        <div className="ir-left">
          <div className="ir-station">
            <span><MapPin size={15}/> 京津冀　/　ZBAD</span>
            <b>北京大兴</b>
            <small>{f.equipment}　·　历史事件</small>
            <a href="/assets/landmarks/credits.html#ZBAD" target="_blank" rel="noreferrer">地标配图 ↗</a>
          </div>
          <div className="ir-main">
            <div className="ir-title"><b>巡检记录</b>
              <button onClick={()=>select(tab==="source"?"summary":"source")} aria-pressed={tab==="source"}><ScanLine size={17}/>{tab==="source"?"收起原图":"查看原图"}</button>
            </div>
            <div className="ir-time"><em>18:00 巡检</em><div/><small>12 月 21 日 14:00</small><small>22 日 02:00 UTC</small></div>
            <dl>{[["巡检时间",f.record_time],["现场记录","核对接线，未发现明显松动。"],["处理情况",f.maintenance]].map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
          </div>
        </div>
        <div className="ir-main ir-right" key={tab} aria-live="polite">
          {tab==="summary"?<>
            <div className="ir-result"><small>历史 AI 研判</small><b>{record.conclusion}</b><span>这张单据没有改变判断</span></div>
            <div className="ir-reason"><Check/><div><b>能核对什么</b><p>站号与时段吻合。单据记载接线未见松动，未更换传感器。</p></div></div>
            <div className="ir-reason"><CircleHelp/><div><b>还缺什么证据</b><p>模拟单据不能证明现场情况。即使接线正常，气温持续低于邻站的原因仍未确定。</p></div></div>
            <div className="ir-reason"><Wrench/><div><b>下一步怎么查</b><p>确认传感器编号，用参考温度计同步比对，再核对清理前后的温差。</p></div></div>
          </>:tab==="source"?<>
            <div className="ir-title"><b>识别输入原图</b></div>
            <img src="/assets/field-examples/archived-inspection.png" alt="历史测试使用的模拟北京大兴巡检记录"/>
            <small>{time(record.checked)} UTC · {record.model} · {record.tokens} tokens</small>
            <p>原图为功能测试样张。左侧按识别结果整理，未上传新图片。</p>
          </>:<>
            <div className="ir-title"><b>研判原文 · {d.evidence_ids.join(" / ")}</b></div>
            <p>{d.reasoning}</p>
            <b>原始建议</b><p>{d.next_check}</p>
            <small>{record.matched} / {record.count} 项数值与引用一致，仅代表本次核对结果。</small>
            <small>读图　{time(record.checked)} UTC<br/>docs/multimodal_live_check.json<br/>研判　{time(record.reported)} UTC<br/>docs/document_impact_live_20261115.json</small>
          </>}
          <div className="ir-foot">{tab==="summary"?<button onClick={()=>select("detail")}><FileSearch size={17}/>核对原文与来源</button>:<button onClick={()=>select("summary")}><ArrowLeft size={17}/>返回研判</button>}<small>仅回放，不写入事件</small></div>
        </div>
      </div>
    </dialog>
  </>;
}
