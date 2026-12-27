import { useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Maximize2, X } from "lucide-react";

import { VisionLab, type LabContext } from "./VisionLab";

// Example recognition stays separate from the event document store.
const photos = [
  {
    id: "davis", label: "设备近景", place: "美国 · 达勒姆", alt: "风向标和打开外罩的无线发射器",
    tip: "拍清传感器、接线和防护罩。另拍设备铭牌，方便核对编号。",
    source: "2010-02-19_Davis_6152_weather_station.jpg", author: "Ildar Sagdejev",
  },
  {
    id: "elgin", label: "观测场全景", place: "美国 · 埃尔金", alt: "开阔草地上的观测塔及远处山地",
    tip: "把仪器、地表和远处地形一起拍入，记录拍摄方向和时间。",
    source: "Wea03443_-_Flickr_-_NOAA_Photo_Library.jpg", author: "Brent French / NOAA",
  },
  {
    id: "millbrook", label: "周边环境", place: "美国 · 米尔布鲁克", alt: "观测仪器旁的木质围挡和远处树林",
    tip: "保留仪器和周围设施的相对位置，结合现场记录核对是否有新增遮挡。",
    source: "Wea03444_-_Flickr_-_NOAA_Photo_Library.jpg", author: "Brent French / NOAA",
  },
 ];
const records = [
  {
    "id": "inspection",
    "label": "设备巡检单",
    "place": "虚构数据",
    "alt": "设备巡检单",
    "tip": "核对站名、设备编号和巡检时段，区分发现的问题与已做的处理。",
    source: "", author: "",
  },
  {
    "id": "comparison",
    "label": "校准记录",
    "place": "虚构数据",
    "alt": "温度校准记录",
    "tip": "核对参考仪器、读数单位和偏差方向。示值偏差按设备示值减参考温度计算。",
    source: "", author: "",
  },
  {
    "id": "maintenance",
    "label": "维护工单",
    "place": "虚构数据",
    "alt": "设备维护工单",
    "tip": "核对维修前后读数和工单状态，确认是否仍有未完成的复测。",
    source: "", author: "",
  }
];
// These are local teaching assets only. Never preload event attachments.
let warmed = false;
export function preparePhotoExamples(){
  if(warmed || !("requestIdleCallback" in window))return;
  const idle=window.requestIdleCallback(()=>{
    warmed=true;
    const img=new Image();
    img.fetchPriority="low";
    img.src="/assets/field-examples/"+photos[0].id+".webp";
    void img.decode().catch(()=>{ warmed=false; });
  });
  return ()=>window.cancelIdleCallback(idle);
}

export function FieldExamples({context}:{context:LabContext}) {
  const [index, select] = useState(0);
  const modal = useRef<HTMLDialogElement>(null);
  const [actual, setActual] = useState(false);
  const [forms, setForms] = useState(false);
  const examples = forms ? records : photos;
  const current = examples[index];
  function changeKind(value: boolean) {
    if(value !== forms) { select(0); setForms(value); }
  }
  function browse(delta:number) {
    setActual(false);
    select(i=>(i + delta + examples.length) % examples.length);
  }
  const path = (id:string, thumbnail=false) => "/assets/field-examples/" + id + (thumbnail && forms ? "-thumb" : "") + ".webp";
  const source = forms ? <span className="photo-source">AI 生成的教学单据 · 不参与研判和复核</span> : <span className="photo-source">
    <a href={"https://commons.wikimedia.org/wiki/File:" + current.source} target="_blank" rel="noopener noreferrer">{current.author} ↗</a>
    {" · "}{current.id === "davis" ? <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a> : "公有领域"}
    {" · WebP 缩放版"}
  </span>;
  return <section className="photo-guide" aria-label="资料示例" data-forms={forms}>
    <div className="guide-kind">
      <button type="button" onClick={()=>changeKind(false)} aria-pressed={!forms}>现场照片</button>
      <button type="button" onClick={()=>changeKind(true)} aria-pressed={forms}>设备单据</button>
      <VisionLab key={current.id} id={current.id} name={current.label} src={path(current.id)} context={context} sheet={forms}/>
    </div>
    <button type="button" className="example-preview" aria-label={"放大示例图 · " + current.label} onClick={() => modal.current?.showModal()}>
      <img key={current.id} loading="lazy" src={path(current.id)} alt={current.alt} />
      <span>{forms?"教学模拟件":"拍摄示例"} · 非本事件证据</span><Maximize2 size={19}/>
      <strong>{current.label}<small>{current.place}</small></strong>
    </button>
    <div className="example-choices">
      {examples.map((photo,i) => <button key={photo.id} type="button" aria-pressed={index === i} onClick={() => select(i)}>
        <img loading="lazy" src={path(photo.id,true)} alt="" />{photo.label}
      </button>)}
    </div>
    <p aria-live="polite">{current.tip}</p>
    {source}
    <dialog ref={modal} className="place-view" aria-label="查看资料示例"
      onClick={e=>{if(e.target===modal.current) modal.current.close()}}
      onClose={()=>setActual(false)}
      onKeyDown={e=>{
        if (!actual && (e.key==="ArrowLeft" || e.key==="ArrowRight")) {
          e.preventDefault();
          browse(e.key==="ArrowLeft" ? -1 : 1);
        }
      }}>
      <div>
        <header>
          <b aria-live="polite">{current.label} · {forms?"教学模拟件":"拍摄示例"}</b>
          <div className="guide-nav">
            <button type="button" aria-label="上一张示例" onClick={()=>browse(-1)}><ChevronLeft size={19}/></button>
            <small>{index+1} / {examples.length}</small>
            <button type="button" aria-label="下一张示例" onClick={()=>browse(1)}><ChevronRight size={19}/></button>
            <button type="button" aria-pressed={actual} onClick={()=>setActual(!actual)}>{actual?"适应窗口":"原始大小"}</button>
            <button type="button" aria-label="关闭示例图" onClick={()=>modal.current?.close()}><X size={19}/></button>
          </div>
        </header>
        <div className="guide-zoom" key={current.id} data-actual={actual} tabIndex={actual?0:-1}>
          <img loading="lazy" src={path(current.id)} alt={current.alt} />
        </div>
        <footer>{current.place}{source}</footer>
      </div>
    </dialog>
  </section>;
}
