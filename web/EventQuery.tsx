import { useRef, useState, useEffect } from "react";
import { Search } from "lucide-react";
import { api, number, time } from "./api";
type Result = { total: number; scope: string; filters: Record<string, unknown>; unsupported?: boolean;
  events: { id: string; station: string; start: string; count: number; duration_hours: number; mean_residual_c: number | null; neighbor_change_c: number | null }[] };
const labels: Record<string,string> = {station_ids:"站点",categories:"类别",status:"复核状态",min_duration_hours:"最小跨度（小时）",max_mean_residual_c:"平均温差上限（°C）",max_abs_neighbor_change_c:"邻站起止变化绝对值上限（°C）",start:"开始 UTC",end:"结束 UTC（不含）",sort:"排序",limit:"最多展示"};
const values:Record<string,string>={all:"全部",pending:"待调查",assessed:"AI 已调查",reviewed:"已复核",latest:"最近事件",duration:"跨度最长",count:"观测最多",residual:"温差最低"};
export default function EventQuery({digest,configured,onSelect}:{digest:string;configured:boolean;onSelect:(id:string)=>void}) {
  const [query,setQuery]=useState(""),[busy,setBusy]=useState(false),[error,setError]=useState(""),[result,setResult]=useState<Result|null>(null);
  const controller=useRef<AbortController|null>(null);
  useEffect(()=>()=>controller.current?.abort(),[]);
  async function run() {
    if (busy) return;
    setBusy(true);setError("");setResult(null);controller.current=new AbortController();
    try {setResult(await api<Result>("event-query",{digest,query},controller.current.signal));}
    catch(e){if((e as Error).name!=="AbortError")setError((e as Error).message);}
    finally{setBusy(false);}
  }
  return <details className="event-query"><summary><Search size={16}/> 按描述查找事件 <span>例如：北京大兴跨度超过 6 小时、平均低于邻站 3°C 的事件</span></summary>
    <form onSubmit={e=>{e.preventDefault();void run();}}><input aria-label="自然语言事件查询" maxLength={600} value={query} onChange={e=>setQuery(e.target.value)} placeholder="描述站点、时间、温差或复核状态"/><button className="primary" disabled={busy||!configured||query.trim().length<2}>{busy?"正在解析条件…":"查找事件"}</button></form>
    {!configured&&<p className="chart-note">连接模型后可按描述查找。也可以直接搜索站点和日期。</p>}
    {error&&<p role="alert" className="error">{error}</p>}
    {result&&<div className="query-results"><p>{result.unsupported?"请调整查询条件":`本机计算匹配 ${result.total} 个事件`}</p><div className="query-conditions">{Object.entries(result.filters).filter(([,v])=>v!==null&&v!==undefined).map(([k,v])=><span key={k}>{labels[k]||k}：{Array.isArray(v)?v.join("、")||"不限":values[String(v)]||String(v)}</span>)}</div>
      <p className="chart-note">{result.scope} 请核对上方实际执行条件，模糊表述可能由模型转换为具体阈值。</p>
      {!!result.events.length&&<div className="table-scroll"><table><thead><tr><th>事件</th><th>跨度</th><th>平均温差</th><th>邻站起止变化</th><th>操作</th></tr></thead><tbody>{result.events.map(e=><tr key={e.id}><td>{e.station}<small>{time(e.start)} UTC</small></td><td>{number(e.duration_hours)} h</td><td>{number(e.mean_residual_c)} °C</td><td>{number(e.neighbor_change_c)} °C</td><td><button onClick={()=>onSelect(e.id)}>查看证据</button></td></tr>)}</tbody></table></div>}
    </div>}
  </details>;
}
