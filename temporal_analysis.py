"""Causal residual diagnostics. Descriptive evidence, never a fault label."""
import numpy as np
import pandas as pd

VERSION = 'residual-ensemble-v4-gated'


def residual_features(frame):
    """Use only preceding observations. Reset windows across gaps > 90 minutes."""
    out = frame.copy()
    out['trend_score'] = 0.0
    out['trend_candidate'] = False
    out['residual_baseline_c'] = np.nan
    for name in ('hampel','cusum'):
        out[name+'_score']=0.0
        out[name+'_candidate']=False
    for _, original in frame.groupby('station_id', sort=False):
        ordered = original.sort_values('time')
        # Late observations are not used in historical screening at their nominal time.
        eligible = ordered.time.notna()
        if 'available_at' in ordered:
            eligible &= ordered.available_at <= ordered.time
        reference = pd.to_numeric(ordered.get('neighbor_temp_v2', pd.Series(np.nan, index=ordered.index)), errors='coerce')
        residual = (pd.to_numeric(ordered.temp_c, errors='coerce') - reference).where(eligible)
        blocks = ((ordered.time.diff() > pd.Timedelta(minutes=90)) | residual.isna()).cumsum()
        for _, idx in ordered.groupby(blocks).groups.items():
            r = residual.loc[idx]
            # Leave a full day between baseline and target; v1 (6 h) absorbed slow drift.
            # This is an explicit prototype parameter, not an official meteorological limit.
            base = r.shift(24).rolling(48, min_periods=18).median()
            mad = r.shift(24).rolling(48, min_periods=18).apply(lambda a: np.median(np.abs(a-np.median(a))), raw=True)
            delta = r - base
            threshold = (4 * 1.4826 * mad).clip(lower=2.5)
            positive = (delta > threshold).rolling(6, min_periods=6).sum()
            negative = (delta < -threshold).rolling(6, min_periods=6).sum()
            persistence = np.maximum(positive, negative) / 6
            score = (delta.abs() / threshold).clip(upper=8) * persistence
            out.loc[idx, 'trend_score'] = score.fillna(0)
            out.loc[idx, 'trend_candidate'] = ((persistence >= 4/6) & (delta.abs() > threshold)).fillna(False)
            out.loc[idx, 'residual_baseline_c'] = base
            # Hampel-style robust innovation: compare with a preceding window only.
            local=r.shift(1).rolling(24,min_periods=12)
            local_median=local.median()
            local_mad=local.apply(lambda a:np.median(np.abs(a-np.median(a))),raw=True)
            innovation=(r-local_median).abs()
            hampel=(innovation/(5*1.4826*local_mad).clip(lower=3.5)).fillna(0)
            out.loc[idx,'hampel_score']=hampel.clip(upper=8)
            out.loc[idx,'hampel_candidate']=hampel>1
            # Two-sided CUSUM with a robust scale floor. Each gap/missing value resets state.
            z=(delta/(1.4826*mad).clip(lower=.75)).to_numpy()
            pos=neg=0.;cusum=[]
            for value in z:
                if not np.isfinite(value):pos=neg=0.
                else:pos=max(0.,min(64.,pos+value-.5));neg=max(0.,min(64.,neg-value-.5))
                cusum.append(max(pos,neg)/8)
            out.loc[idx,'cusum_score']=cusum
            out.loc[idx,'cusum_candidate']=(np.array(cusum)>=1)&(delta.abs().fillna(0).to_numpy()>=1.5)
    # CUSUM can also fire during recovery as its baseline adapts. It cannot independently
    # enqueue observations: require corroboration from the persistence score.
    out['cusum_corroborated']=out.cusum_candidate & (out.trend_score>=.75)
    out['supplemental_candidate']=out[['trend_candidate','hampel_candidate','cusum_corroborated']].any(axis=1)
    out['supplemental_score']=np.maximum(out[['trend_score','hampel_score']].max(axis=1),
        out.cusum_score.where(out.trend_score>=.75,0))
    out['supplemental_methods']=[','.join(name for name in ('trend','hampel','cusum') if row[name+'_candidate']) for row in out.to_dict('records')]
    return out


def event_diagnostics(frame, event):
    start, end = pd.Timestamp(event['start']), pd.Timestamp(event['end'])
    # Both nominal time and availability must precede the investigation cutoff.
    eligible = frame[frame.time <= end]
    if 'available_at' in eligible:
        eligible = eligible[eligible.available_at <= end]
    own = eligible[(eligible.station_id == event['station_id']) & (eligible.time >= start-pd.Timedelta(hours=48))].sort_values('time')
    before = own[own.time < start]
    during = own[own.time >= start]

    def residual(df):
        return pd.to_numeric(df.temp_c, errors='coerce') - pd.to_numeric(df.get('neighbor_temp_v2', pd.Series(np.nan,index=df.index)), errors='coerce')

    baseline, observed = residual(before).dropna(), residual(during).dropna()
    median = float(baseline.median()) if len(baseline) >= 6 else None
    slope = None
    if len(observed) >= 4:
        hours = (during.loc[observed.index, 'time']-start).dt.total_seconds()/3600
        if hours.max() > hours.min():
            slope = float(np.polyfit(hours, observed, 1)[0])
    fields = [c for c in ['station_id','time','temp_c','neighbor_temp_v2'] if c in eligible]
    neighbors = eligible[(eligible.station_id != event['station_id']) & eligible.time.between(start-pd.Timedelta(hours=6),end)].sort_values(['time','station_id'])
    # Explicitly report sampling; preserve first/last observation of every station.
    parts = [g.iloc[sorted(set([0,len(g)-1]+list(range(0,len(g),max(1,len(g)//120)))))] for _,g in neighbors.groupby('station_id')]
    sample = pd.concat(parts) if parts else neighbors
    metrics = {
        'event_observation_count':len(during),
        'baseline_count':len(baseline), 'event_valid_pairs':len(observed),
        'baseline_residual_median_c':round(median,4) if median is not None else None,
        'event_residual_median_c':round(float(observed.median()),4) if len(observed) else None,
        'residual_shift_c':round(float(observed.median())-median,4) if len(observed) and median is not None else None,
        'residual_slope_c_per_hour':round(slope,4) if slope is not None else None,
        'neighbor_station_count':int(neighbors.station_id.nunique()),
        'missing_reference_count':int(residual(during).isna().sum()),
    }
    # The same causal algorithms exposed to the UI and AI, with explicit version identity.
    scored=residual_features(own)
    in_event=scored[scored.time>=start]
    algorithm_evidence={name:{'max_score':round(float(in_event[name+'_score'].max()),4) if len(in_event) else 0,
                             'flagged_observations':int(in_event[name+'_candidate'].sum())}
                        for name in ('trend','hampel','cusum')}
    limits = ['邻站代表值可能受站点距离、海拔和共同偏差影响；趋势是线索，不是设备故障真值。',
              '统计覆盖事件起止内全部可用观测，不仅是被标记成员；时间跨度不等于持续故障时长。']
    if median is None: limits.append('事前有效邻站配对少于 6 条，不计算基线偏移。')
    if len(neighbors)==0: limits.append('事件窗口没有可用邻站原始观测，不能排除区域天气变化。')
    return {'version':VERSION,'start':start.isoformat(),'end':end.isoformat(),'computed_metrics':metrics,'algorithms':algorithm_evidence,
            'neighbor_observations':__import__('json').loads(sample[fields].to_json(orient='records',date_format='iso')),
            'neighbor_rows_total':len(neighbors),'sampled':len(sample)<len(neighbors),'limitations':limits}
