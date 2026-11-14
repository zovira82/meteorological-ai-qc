"""Deterministic measurements. These describe observations, not fault truth."""
import pandas as pd

def event_metrics(frame):
    def extent(column):
        values=pd.to_numeric(frame.get(column,pd.Series(dtype=float)),errors='coerce').dropna()
        return [round(float(values.min()),4),round(float(values.max()),4)] if len(values) else [None,None]
    times=pd.to_datetime(frame.time,utc=True)
    temp=extent('temp_c');residual=extent('neighbor_residual')
    return {'observation_count':len(frame),'span_hours':round((times.max()-times.min()).total_seconds()/3600,4) if len(frame) else 0,
            'temp_min_c':temp[0],'temp_max_c':temp[1], 'residual_min_c':residual[0],'residual_max_c':residual[1],
            'missing_temperature_count':int(frame.temp_c.isna().sum()),
            'definition':'事件成员观测的计数、时间跨度及极值。跨度不等于每小时连续异常；缺测不填零。'}
