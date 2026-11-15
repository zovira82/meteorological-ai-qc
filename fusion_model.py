"""Causal feature branch for independently evaluated candidate ensembles."""
from pathlib import Path
import numpy as np
import pandas as pd
import joblib

VERSION = 'causal-tabular-fusion-v1'


def features(frame):
    x = frame.reset_index(drop=True).copy()
    valid = x.available_at.le(x.time) if 'available_at' in x else pd.Series(True, index=x.index)
    numeric = ['temp_c', 'dewpoint_c', 'wind_ms', 'pressure_hpa']
    out = x.reindex(columns=numeric).apply(pd.to_numeric, errors='coerce').where(valid, np.nan)
    out['dewpoint_excess'] = out.dewpoint_c - out.temp_c
    out['hour_sin'] = np.sin(x.time.dt.hour * np.pi / 12)
    out['hour_cos'] = np.cos(x.time.dt.hour * np.pi / 12)
    out['season_sin'] = np.sin(x.time.dt.dayofyear * 2*np.pi/366)
    out['season_cos'] = np.cos(x.time.dt.dayofyear * 2*np.pi/366)
    out['neighbor_temp'] = np.nan
    out['neighbor_spread'] = np.nan
    out['neighbor_count'] = 0.
    from qijian.features import haversine
    groups = {s:g.sort_values('time') for s,g in x.groupby('station_id')}
    for station,g in groups.items():
        refs=[]
        a=g.iloc[0]
        for other,h in groups.items():
            b=h.iloc[0]
            if other==station or not np.isfinite([a.latitude,a.longitude,a.elevation_m,b.latitude,b.longitude,b.elevation_m]).all():continue
            if haversine(a.latitude,a.longitude,b.latitude,b.longitude)>150 or abs(a.elevation_m-b.elevation_m)>400:continue
            usable=h[valid.loc[h.index] & h.temp_c.notna()]
            paired=pd.merge_asof(g[['time']],usable[['time','temp_c']],on='time',direction='backward',tolerance=pd.Timedelta(minutes=90))
            refs.append(paired.temp_c.to_numpy())
        if refs:
            arr=pd.DataFrame(np.array(refs).T)
            out.loc[g.index,'neighbor_temp']=arr.median(axis=1).to_numpy()
            out.loc[g.index,'neighbor_spread']=(arr.max(axis=1)-arr.min(axis=1)).to_numpy()
            out.loc[g.index,'neighbor_count']=arr.count(axis=1).to_numpy()
    out['residual']=out.temp_c-out.neighbor_temp
    for _,g in groups.items():
        blocks=(g.time.diff().gt(pd.Timedelta(minutes=90)) | ~valid.loc[g.index] | g.temp_c.isna()).cumsum()
        for _,idx in g.groupby(blocks).groups.items():
            temp=out.loc[idx,'temp_c'];res=out.loc[idx,'residual'];past=temp.shift(1);rp=res.shift(1)
            out.loc[idx,'delta_1h']=temp-past
            out.loc[idx,'delta_6h']=temp-temp.shift(6)
            out.loc[idx,'history_offset']=temp-past.rolling(24,min_periods=6).median()
            out.loc[idx,'history_std']=past.rolling(24,min_periods=6).std()
            out.loc[idx,'residual_offset']=res-rp.rolling(24,min_periods=6).median()
            out.loc[idx,'residual_mean_6']=res.rolling(6,min_periods=4).mean()
            out.loc[idx,'residual_std_6']=res.rolling(6,min_periods=4).std()
            out.loc[idx,'residual_delta_6']=res-res.shift(6)
            out.loc[idx,'recent_range']=temp.rolling(6,min_periods=4).max()-temp.rolling(6,min_periods=4).min()
            changes=(temp.diff().abs().gt(.05)|temp.isna()).cumsum()
            out.loc[idx,'repeat_count']=temp.groupby(changes).cumcount().clip(upper=48)
    return out.replace([np.inf,-np.inf],np.nan)


def model_scores(bundle, matrix):
    return np.column_stack([bundle['models'][n].predict_proba(matrix)[:,1] for n in bundle['names']])


def score(bundle, matrix):
    name=bundle['selected']
    if name not in ('weighted','stacked'):return bundle['models'][name].predict_proba(matrix)[:,1]
    all_scores=model_scores(bundle,matrix)
    if name=='weighted':return all_scores[:,:3] @ np.array(bundle['weights'])
    if name=='stacked':return bundle['stacker'].predict_proba(all_scores)[:,1]
    return all_scores[:,bundle['names'].index(name)]


def load(root):
    import hashlib,json
    p=Path(root)/'models/web_fusion/candidate.joblib'
    meta=json.loads(p.with_suffix('.json').read_text(encoding='utf8'))
    if hashlib.sha256(p.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('融合模型摘要不匹配')
    return joblib.load(p),meta


def compare_frame(frame,root):
    bundle,meta=load(root)
    matrix=features(frame)
    values=score(bundle,matrix)
    out=frame.copy()
    out['fusion_score']=values
    out['fusion_candidate']=values>=bundle['threshold']
    return out,dict(selected=bundle['selected'],threshold=bundle['threshold'],version=VERSION,
        model_sha256=meta['sha256'],candidate_rows=int(out.fusion_candidate.sum()),
        note='独立候选模型对照，不改原队列、原始观测或旧AI报告；分数不是实际故障概率。')
