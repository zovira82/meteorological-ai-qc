import {useState} from 'react'
type Sample={case:string;rows:number;methods:Record<string,{changed_detected:number;changed_points:number;synthetic_unchanged_flags:number}>}
const names:Record<string,string>={normal:'正常序列',drift_up:'向上漂移',drift_down:'向下漂移',spike:'孤立突刺',stuck:'读数卡死',weather:'区域天气变化',regional_warming:'区域天气变化'}
const pct=(n:number,d:number)=>d?(100*n/d).toFixed(1)+'%':'—'
export default function TestMatrix({cases}:{cases:Sample[]}){
 const [kind,select]=useState(''),[method,choose]=useState('model_plus_residual')
 const group=cases.filter(c=>!kind||kind===c.case)
 const counts=group.reduce((s,c)=>{const m=c.methods[method],p=m.changed_points
 return [s[0]+m.changed_detected,s[1]+p-m.changed_detected,s[2]+m.synthetic_unchanged_flags,s[3]+c.rows-p-m.synthetic_unchanged_flags]},[0,0,0,0])
 const [tp,fn,fp,tn]=counts
 return <section className="panel matrix-test"><div className="path-heading"><h2>模拟异常 · 逐条验证</h2>
 <select aria-label="测试方案" value={method} onChange={e=>choose(e.target.value)}><option value="model_plus_residual">模型与补充筛查</option><option value="frozen_model">冻结模型</option><option value="rules">基础规则</option></select>
 <select aria-label="异常类型" value={kind} onChange={e=>select(e.target.value)}><option value="">全部场景</option>{cases.map(c=><option key={c.case} value={c.case}>{names[c.case]??c.case}</option>)}</select></div>
 <div className="scoresheet"><div><small>精确率</small><b>{pct(tp,tp+fp)}</b></div><div><small>召回率</small><b>{pct(tp,tp+fn)}</b></div><div><small>F1</small><b>{pct(2*tp,2*tp+fp+fn)}</b></div>
 <table aria-label="合成观测混淆矩阵"><thead><tr><th>混淆矩阵</th><th>标记</th><th>未标记</th></tr></thead><tbody><tr><th>注入异常</th><td>{tp}</td><td>{fn}</td></tr><tr><th>未改动</th><td>{fp}</td><td>{tn}</td></tr></tbody></table></div>
 <small>共 {tp+fn+fp+tn} 条合成观测，以实际改动点为正类。分母为零的指标记为「—」。真实设备故障仍需现场核实。</small></section>
}