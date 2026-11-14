import json
import sys
from pathlib import Path
import pandas as pd
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from analytics import visual_summary

def source():
    return pd.DataFrame({'station_id':['A']*4+['B']*2,'row_id':list('abcdef'),
        'time':pd.to_datetime(['2025-01-01T00:00Z','2025-01-01T01:00Z','2025-01-01T01:30Z','2025-01-03T00:00Z','2025-01-01T00:00Z','2025-01-03T00:00Z']),
        'temp_c':[1,None,2,3,8,8],'model_probability':[0,.1,.2,1,.7,None],
        'lane':['retain','review','candidate','hard','review','retain']})

def test_full_counts_and_missing_day():
    x=source();before=x.copy(deep=True);v=visual_summary(x,{})
    assert v['rows']==6 and v['flagged']==4
    assert v['daily'][1]=={'day':'2025-01-02','total':0,'flagged':0,'rate':None}
    assert sum(r['total'] for r in v['hourly'])==6
    assert sum(v['lanes'].values())==6
    pd.testing.assert_frame_equal(before,x)
    json.dumps(v,allow_nan=False)

def test_scope_and_empty():
    v=visual_summary(source(),{},dict(station='A',start='2025-01-01',end='2025-01-01',lane='review'))
    assert v['rows']==1 and v['flagged']==1
    assert v['completeness'][0]['value']==0
    assert visual_summary(source(),{},dict(start='2026-01-01'))=={'rows':0}

def test_coverage_counts_unique_hours_and_score_one():
    v=visual_summary(source(),{})
    assert v['monthly'][0]['observed']==3 and v['monthly'][0]['expected']==49
    assert v['scores'][9]['hard']==1
    assert sum(s['hard_pct'] for s in v['scores'])==100
    # Explicit absent time buckets and unavailable correlations, not invented zeroes.
    assert any(p['value'] is None for p in v['series'])
    assert all(c['value'] is None for c in v['correlation'])

def test_long_series_is_bounded_and_aggregates_still_complete():
    x=pd.DataFrame({'station_id':['A']*10000,'row_id':range(10000),'time':pd.date_range('2023-01-01',periods=10000,freq='h',tz='UTC'),
        'temp_c':range(10000),'lane':['retain']*10000,'model_probability':[.5]*10000})
    v=visual_summary(x,{})
    assert len(v['series'])<=301 and len(v['points'])==500 and v['sampled']
    assert sum(d['total'] for d in v['daily'])==10000
    assert sum(m['observed'] for m in v['monthly'])==10000

def test_coverage_window_does_not_shrink_when_filtering_status():
    v=visual_summary(source(),{},dict(station='A',lane='hard'))
    assert v['monthly'][0]['expected']==49 and v['monthly'][0]['observed']==1
    assert v['stations'][0]['median']==3
