"""Read-only, bounded visual aggregates of the active observations (UTC)."""
import json
import numpy as np
import pandas as pd

FEATURES = {'temp_c':'气温','dewpoint_c':'露点','wind_ms':'风速','pressure_hpa':'气压','precip_mm':'降水','support_index':'空间支持',
            'neighbor_residual':'邻站残差','run_hours':'连续时长','model_probability':'模型分数','stuck_score':'卡死评分','drift_score':'漂移评分'}
LANES = ['retain','candidate','review','hard']

def rows(frame):
    return json.loads(frame.to_json(orient='records',date_format='iso'))

def visual_summary(source, names, query=None):
    q=query or {}
    cols=list(dict.fromkeys(['station_id','time','lane','row_id','latitude','longitude','neighbor_temp_v2',*FEATURES]))
    x=source[[c for c in cols if c in source]].copy()
    x['time']=pd.to_datetime(x.time,utc=True)
    if x.empty:return {'rows':0}
    scope_start=x.time.min().floor('h');scope_end=x.time.max().floor('h')+pd.Timedelta(hours=1)
    if q.get('start'):scope_start=max(scope_start,pd.to_datetime(q['start'],utc=True))
    if q.get('end'):scope_end=min(scope_end,pd.to_datetime(q['end'],utc=True)+pd.Timedelta(days=1))
    if q.get('station'):x=x[x.station_id==q['station']]
    if q.get('start'):x=x[x.time>=pd.to_datetime(q['start'],utc=True)]
    if q.get('end'):x=x[x.time<pd.to_datetime(q['end'],utc=True)+pd.Timedelta(days=1)]
    if q.get('lane'):x=x[x.lane==q['lane']]
    if x.empty:return {'rows':0}
    for c in FEATURES:
        if c not in x:x[c]=np.nan
        x[c]=pd.to_numeric(x[c],errors='coerce').replace([np.inf,-np.inf],np.nan)
    if 'neighbor_temp_v2' not in x:x['neighbor_temp_v2']=np.nan
    x['flagged']=x.lane.ne('retain').astype(int)
    x['day']=x.time.dt.floor('D'); x['hour']=x.time.dt.hour
    start,end=x.time.min(),x.time.max()
    daily=x.groupby('day').agg(total=('lane','size'),flagged=('flagged','sum')).reindex(pd.date_range(start.floor('D'),end.floor('D'),freq='D'),fill_value=0)
    daily['rate']=(daily.flagged/daily.total.replace(0,np.nan)*100).round(1)
    daily['day']=daily.index.strftime('%Y-%m-%d')
    hourly=x.groupby('hour').agg(total=('lane','size'),flagged=('flagged','sum')).reindex(range(24),fill_value=0).reset_index()
    heat=x.groupby(['station_id','hour'],as_index=False).agg(value=('temp_c','mean'),count=('temp_c','count'))
    stations=[]; series=[]; monthly=[]
    # At most 300 time buckets per station. Missing buckets remain explicit gaps.
    bucket_hours=max(1,int(np.ceil((end-start).total_seconds()/3600/299)))
    frequency=f'{bucket_hours}h'
    ticks=pd.date_range(start.floor(frequency),end.floor(frequency),freq=frequency)
    for sid,p in x.groupby('station_id',sort=True):
        s={'id':sid,'name':names.get(sid,sid),'rows':len(p),'flagged':int(p.flagged.sum()),
           'min':p.temp_c.min(),'max':p.temp_c.max(),'mean':p.temp_c.mean(),
           'q1':p.temp_c.quantile(.25),'median':p.temp_c.median() if p.temp_c.notna().any() else None,'q3':p.temp_c.quantile(.75),
           'latitude':p.latitude.median() if 'latitude' in p else None,'longitude':p.longitude.median() if 'longitude' in p else None,
           **{lane:int(p.lane.eq(lane).sum()) for lane in LANES}}
        stations.append(s)
        b=p.set_index('time').resample(frequency,origin='epoch').agg(value=('temp_c','mean'),reference=('neighbor_temp_v2','mean'),low=('temp_c','min'),high=('temp_c','max'),flagged=('flagged','sum'),count=('temp_c','count')).reindex(ticks)
        b['time']=b.index.astype('int64')//10**6;b['station']=sid
        series.extend(rows(b))
        # Coverage uses unique station/hour slots, including expected missing hours.
        for month in pd.date_range(scope_start.normalize().replace(day=1),(scope_end-pd.Timedelta(seconds=1)).normalize().replace(day=1),freq='MS'):
            lo=max(scope_start,month);hi=min(scope_end,month+pd.offsets.MonthBegin(1))
            expected=int((hi-lo).total_seconds()/3600)
            observed=p[(p.time>=lo)&(p.time<hi)&p.temp_c.notna()].time.dt.floor('h').nunique()
            monthly.append({'station':sid,'month':month.strftime('%Y-%m'),'value':round(observed/expected*100,1) if expected else None,'observed':observed,'expected':expected})
    correlation=x[list(FEATURES)].corr(method='spearman',min_periods=6)
    counts=x[list(FEATURES)].notna().astype(int).T.dot(x[list(FEATURES)].notna().astype(int))
    corr=[{'x':a,'y':b,'value':correlation.loc[b,a],'n':int(counts.loc[b,a])} for a in FEATURES for b in FEATURES]
    complete=[{'key':k,'name':FEATURES[k],'value':round(x[k].notna().mean()*100,1),'valid':int(x[k].notna().sum()),'missing':int(x[k].isna().sum())} for k in FEATURES]
    score=[]
    valid=x[x.model_probability.between(0,1)].copy()
    valid['bin']=np.minimum((valid.model_probability*10).astype(int),9)
    for i in range(10):
        item={'bin':f'{i/10:.1f}–{(i+1)/10:.1f}'}
        for lane in LANES:
            subset=valid[valid.lane==lane];n=int(subset.bin.eq(i).sum())
            item[lane]=n;item[lane+'_pct']=round(n/len(subset)*100,2) if len(subset) else 0
        score.append(item)
    # Stratified deterministic samples, with explicit sample size in UI.
    points=pd.concat([p.sample(min(len(p),500),random_state=42) for _,p in x.groupby('lane')])
    result={'rows':len(x),'flagged':int(x.flagged.sum()),'start':start.isoformat(),'end':end.isoformat(),'days':x.day.nunique(),
        'stations':stations,'daily':rows(daily),'hourly':rows(hourly),'heat':rows(heat),'series':series,'bucket_hours':bucket_hours,
        'monthly':monthly,'correlation':corr,'features':FEATURES,'completeness':complete,'scores':score,
        'lanes':{k:int(x.lane.eq(k).sum()) for k in LANES},'points':rows(points[['row_id','station_id','time','temp_c','neighbor_residual','run_hours','drift_score','model_probability','lane']]),
        'sampled':len(points)<len(x)}
    # pandas converts NaN to JSON null, including unavailable correlations/coordinates.
    return json.loads(pd.Series(result).to_json())
