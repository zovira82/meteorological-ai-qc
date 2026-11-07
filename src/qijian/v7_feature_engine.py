"""V7 forensic feature analytics for real frozen predictions or live V2 inference.

No model or source mutation. Derived quantities are descriptive, NEVER independent labels.
"""
from __future__ import annotations
import json
from hashlib import sha256
import numpy as np
import pandas as pd

FEATURES = {
    'temp_c':'气温', 'dewpoint_c':'露点', 'wind_ms':'风速',
    'pressure_hpa':'气压', 'precip_mm':'降水',
    'model_probability':'模型分数', 'support_index':'空间支持',
    'neighbor_residual':'邻站残差', 'run_hours':'连续读数时长',
    'stuck_score':'卡死评分', 'drift_score':'漂移评分'
}
LANES = {'hard':'硬约束','review':'疑似异常','candidate':'极端候选','retain':'常规保留'}


def forensic_frame(data: pd.DataFrame) -> pd.DataFrame:
    """Append causal descriptive features; preserves row IDs and input order."""
    if not {'row_id','station_id','time','temp_c','lane'}.issubset(data):
        raise ValueError('缺少分析所需的质检列')
    # Only add/replace columns below; share untouched columns instead of copying
    # the large evidence strings and every model intermediate into a new table.
    df=data.copy(deep=False)
    df['time']=pd.to_datetime(df.time,utc=True)
    if df.time.isna().any(): raise ValueError('检测记录包含无效时间')
    df['station_id']=df.station_id.astype(str)
    df['hour_utc']=df.time.dt.hour
    df['day_utc']=df.time.dt.strftime('%Y-%m-%d')
    df['weekday_utc']=df.time.dt.dayofweek
    df['is_review']=df.lane.ne('retain')
    df['lane_name']=df.lane.map(LANES).fillna(df.lane.astype(str))
    if df.row_id.duplicated().any():
        raise ValueError('检测记录包含重复 row_id')
    ordered=df[['row_id','station_id','time','temp_c']].sort_values(['station_id','time'],kind='stable')
    prev=ordered.groupby('station_id').temp_c.shift()
    prev_time=ordered.groupby('station_id').time.shift()
    delta=(ordered.time-prev_time).dt.total_seconds()/3600
    ordered['step_hours_v7']=delta
    ordered['temperature_change_cph_v7']=((ordered.temp_c-prev)/delta).where((delta>0)&(delta<=3))
    result=ordered.set_index('row_id')
    for column in ['step_hours_v7','temperature_change_cph_v7']:
        df[column]=df.row_id.map(result[column])
    return df


def analysis_tables(data: pd.DataFrame):
    """Return reproducible tables. No supervised accuracy claims on unlabeled data."""
    f=forensic_frame(data)
    by_station=(f.groupby('station_id',as_index=False).agg(
        records=('row_id','size'), pending=('is_review','sum'),
        temp_mean=('temp_c','mean'),temp_min=('temp_c','min'),temp_max=('temp_c','max'),
        risk_mean=('model_probability','mean') if 'model_probability' in f else ('temp_c','mean')))
    by_station['pending_rate']=by_station.pending/by_station.records
    calendar=f.groupby(['station_id','day_utc'],as_index=False).agg(records=('row_id','size'),alerts=('is_review','sum'),mean_temp=('temp_c','mean'))
    calendar['alert_rate']=calendar.alerts/calendar.records
    hourly=f.groupby(['station_id','hour_utc'],as_index=False).agg(records=('row_id','size'),alerts=('is_review','sum'),mean_temp=('temp_c','mean'))
    hourly['alert_rate']=hourly.alerts/hourly.records
    status=f.groupby(['station_id','lane_name'],as_index=False).size().rename(columns={'size':'records'})
    present=[c for c in list(FEATURES)+['temperature_change_cph_v7'] if c in f and pd.api.types.is_numeric_dtype(f[c]) and f[c].notna().sum()>=5]
    correlation=f[present].corr(method='spearman',min_periods=5) if present else pd.DataFrame()
    completeness=pd.DataFrame([{'feature':FEATURES.get(k,k),'count':int(f[k].notna().sum()),'rate':float(f[k].notna().mean())} for k in list(FEATURES) if k in f])
    return {'full':f,'stations':by_station,'calendar':calendar,'hourly':hourly,'status':status,'correlation':correlation,'completeness':completeness}


def file_digest(data: pd.DataFrame)->str:
    fields=[x for x in ['row_id','time','station_id','temp_c','lane','model_probability'] if x in data]
    return sha256(data[fields].to_csv(index=False).encode()).hexdigest()


def export_audit_html(data: pd.DataFrame, *, source: str = '原型质检输出') -> bytes:
    """Self-contained interactive report without remote JS/assets; never fabricated truth."""
    from html import escape
    tables=analysis_tables(data)
    x=tables['full']
    rows=[]
    for r in x.sort_values('time',ascending=False).head(1500).itertuples(index=False):
        rows.append({'s':str(r.station_id),'t':pd.Timestamp(r.time).strftime('%Y-%m-%d %H:%M'),
                     'v':round(float(r.temp_c),2) if pd.notna(r.temp_c) else None,
                     'l':str(r.lane),'p':round(float(r.model_probability),3) if hasattr(r,'model_probability') and pd.notna(r.model_probability) else None})
    payload=json.dumps(rows,ensure_ascii=False).replace('</','<\\/')
    stats=tables['stations']
    station_rows=''.join(f'<tr><td>{escape(str(r.station_id))}</td><td>{int(r.records):,}</td><td>{int(r.pending)}</td><td>{float(r.pending_rate):.1%}</td><td>{float(r.temp_mean):.1f} °C</td></tr>' for r in stats.itertuples(index=False))
    num=int(x.is_review.sum());total=len(x)
    html=f'''<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>气检 · 检测分析报告</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#081523;color:#e5f1f8;font:14px/1.6 "Microsoft YaHei",sans-serif}}.wrap{{max-width:1180px;margin:0 auto;padding:36px}}h1{{font-size:34px}}p,small{{color:#91aabe}}.metrics{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.card{{background:#102439;border:1px solid #284358;border-radius:16px;padding:22px;margin:16px 0}}.card b{{font-size:30px;color:#57d3bd}}table{{border-collapse:collapse;width:100%}}th,td{{padding:11px;text-align:left;border-bottom:1px solid #2b4054}}th{{color:#a5bbce}}select{{padding:10px;background:#132b42;border:1px solid #3a5b73;border-radius:8px;color:white}}.tag{{padding:3px 9px;border-radius:5px;background:#224457;color:#b7ecdb}}.sub{{display:flex;gap:10px;align-items:center;justify-content:space-between}}@media(max-width:640px){{.metrics{{grid-template-columns:1fr}}}}</style></head><body><div class="wrap"><small>气检 / 检测结果 / 独立HTML报告</small><h1>观测智能质检 · 分析报告</h1><p>{escape(source)} · 数据指纹 {file_digest(data)[:16]} · 历史质检/原型分析，不构成真实设备故障鉴定</p>
<section class="metrics"><div class="card"><small>观测总数</small><br><b>{total:,}</b></div><div class="card"><small>复核候选</small><br><b>{num:,}</b></div><div class="card"><small>站点总数</small><br><b>{x.station_id.nunique()}</b></div></section>
<div class="card"><h2>各站点概况</h2><table><thead><tr><th>站点</th><th>观测</th><th>待复核</th><th>候选占比</th><th>平均气温</th></tr></thead><tbody>{station_rows}</tbody></table></div>
<div class="card"><div class="sub"><h2>逐条记录</h2><select id="status"><option value="all">全部状态</option><option value="issues">仅复核候选</option><option value="hard">硬约束</option><option value="review">疑似异常</option><option value="candidate">极端候选</option><option value="retain">常规保留</option></select></div><table><thead><tr><th>站点</th><th>时间UTC</th><th>气温°C</th><th>模型分数</th><th>状态</th></tr></thead><tbody id="records"></tbody></table><small id="n"></small></div></div>
<script>const rows={payload};const sel=document.getElementById('status');function render(){{let v=sel.value;let a=rows.filter(r=>v==='all'||(v==='issues'?r.l!=='retain':r.l===v));let el=document.getElementById('records');el.textContent='';for(let r of a.slice(0,250)){{let tr=document.createElement('tr');for(let z of [r.s,r.t,r.v??'—',r.p??'—',r.l]){{let td=document.createElement('td');td.textContent=String(z);tr.append(td)}}el.append(tr)}}document.getElementById('n').textContent='显示 '+Math.min(a.length,250)+' / '+a.length+' 条；全部记录请使用同时导出的CSV。'}}sel.onchange=render;render();</script></body></html>'''
    return html.encode('utf-8')
