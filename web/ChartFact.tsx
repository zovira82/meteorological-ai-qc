import type {VisualData} from './Analytics'

function top<T>(items:T[],value:(x:T)=>number){
 return items.reduce<T|undefined>((best,row)=>!best||value(row)>value(best)?row:best,undefined)
}

function fact(v:VisualData,tab:string,chart:number,feature:string):string[]|null {
 const name=(id:string)=>v.stations.find(s=>s.id===id)?.name??id
 const range=(s:VisualData['stations'][number])=>s.max!-s.min!
 const stations=v.stations.filter(s=>s.max!=null&&s.min!=null)
 if(tab==='overview'&&chart===0){
  return ['待查占比',(100*v.flagged/v.rows).toFixed(1)+'%',v.flagged+' 条待核查']
 }
 if((tab==='space'&&chart===2)||(tab==='overview'&&chart===1)||(tab==='outcomes'&&[0,3].includes(chart))){
  const d=top(v.daily,d=>d.flagged)
  if(d?.flagged)return ['待查最多的一天',d.day.slice(5),d.flagged+' / '+d.total+' 条']
 }
 if(tab==='space'&&chart===3){
  const p=top(v.heat.filter(h=>h.value!=null),h=>h.value!)
  if(p)return ['最高小时均温',p.value!.toFixed(1)+'°C',name(p.station_id)+' · '+p.hour+' 时 UTC']
 }
 if(tab==='space'&&chart===4){
  const p=top(v.monthly.filter(m=>m.value!=null),m=>-m.value!)
  if(p)return ['最低时次覆盖',p.value+'%',name(p.station)+' · '+p.month]
 }
 if(tab==='space'&&chart===5){
  const p=top(stations,s=>s.median??-Infinity)
  if(p?.median!=null)return ['最高中位数',p.median.toFixed(1)+'°C',p.name]
 }
 if(tab==='space'||tab==='overview'){
  const s=top(stations,range)
  if(s)return ['最大站内温差',range(s).toFixed(1)+'°C',s.name]
 }
 if(tab==='features'&&chart===0){
  const n=v.points.filter(p=>p.model_probability!=null&&p[feature as 'run_hours'|'neighbor_residual'|'drift_score']!=null).length
  return ['有效坐标',n.toLocaleString(),v.sampled?'抽样观测':'条观测']
 }
 if(tab==='features'&&chart===1){
  const c=top(v.correlation.filter(c=>c.x!==c.y&&c.value!=null),c=>Math.abs(c.value!))
  if(c)return ['最强秩相关','ρ '+c.value!.toFixed(2),v.features[c.x]+' / '+v.features[c.y]]
 }
 if(tab==='features'&&chart===2){
  const n=v.completeness.filter(p=>p.missing===0).length
  return ['无缺测的指标',n+' / '+v.completeness.length,'按当前筛选统计']
 }
 if(tab==='features'&&chart===3){
  const s=top(v.scores.filter(x=>Number(x.review)>0),x=>Number(x.review))
  if(s)return ['疑似异常最集中',s.bin,s.review+' 条 · '+s.review_pct+'%']
 }
 if(tab==='outcomes'&&chart===2){
  const h=top(v.hourly,h=>h.flagged)
  if(h?.flagged)return ['待查最多的时段',h.hour+' 时',h.flagged+' 条 · UTC']
 }
 const s=top(v.stations,s=>s.flagged)
 return s?.flagged?['待查最多的站',s.flagged+' 条',s.name]:null
}

export function ChartFact(props:{v:VisualData;tab:string;chart:number;feature:string}){
 const info=fact(props.v,props.tab,props.chart,props.feature)
 if(!info)return null
 return <div className="chart-fact" key={info.join('/')}>
  <small>{info[0]}</small><strong>{info[1]}</strong><span>{info[2]}</span>
 </div>
}
