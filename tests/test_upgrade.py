import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import pytest
from temporal_analysis import residual_features,event_diagnostics
from assessment_guard import validate_measurements
from knowledge_base import search
from agent import METHODS,run_agent
import event_engine as engine


def observations():
    t=pd.date_range('2026-01-01',periods=110,freq='h',tz='UTC')
    return pd.DataFrame({'row_id':[str(i) for i in range(110)],'station_id':'A','time':t,'available_at':t,
        'temp_c':np.r_[np.full(65,10.),10+np.arange(45)*.16],
        'neighbor_temp_v2':10.,'lane':'retain','priority':.1,'suspected_type':'drift'})


def test_causal_residual_features_and_no_weather_false_signal():
    frame=observations();before=frame.copy(deep=True)
    full=residual_features(frame)
    prefix=residual_features(frame.iloc[:85])
    np.testing.assert_allclose(full.trend_score.iloc[:85],prefix.trend_score)
    assert full.trend_candidate.iloc[80:].any()
    frame['neighbor_temp_v2']=frame.temp_c
    assert not residual_features(frame).trend_candidate.any()
    pd.testing.assert_frame_equal(before,observations())


def test_missing_neighbors_gaps_and_late_data_do_not_create_evidence():
    frame=observations();frame['neighbor_temp_v2']=np.nan
    assert not residual_features(frame).trend_candidate.any()
    frame=observations();frame.loc[60:,'available_at']=frame.loc[60:,'time']+pd.Timedelta(days=1)
    assert not residual_features(frame).trend_candidate.any()
    frame=observations();frame=frame.drop(range(60,90))
    assert not residual_features(frame).trend_candidate.loc[90:].any()


def test_event_window_excludes_future_and_late_neighbors():
    own=observations();own.loc[65:85,'lane']='review'
    event=engine.discover(own,'a')[0]
    neighbor=own.copy();neighbor['station_id']='B';neighbor['temp_c']=10
    neighbor.loc[80:,'available_at']=neighbor.loc[80:,'time']+pd.Timedelta(days=1)
    diag=event_diagnostics(pd.concat([own,neighbor],ignore_index=True),event)
    assert diag['computed_metrics']['residual_shift_c']>0
    assert all(pd.Timestamp(r['time'])<=own.iloc[79].time for r in diag['neighbor_observations'])
    assert diag['computed_metrics']['baseline_count']==48


def test_numeric_mismatch_wrong_unit_and_unknown_reference_rejected():
    evidence={'E1':{'result':{'computed_metrics':{'residual_shift_c':2.4}}}}
    item={'evidence_id':'E1','metric':'residual_shift_c','value':2.4,'unit':'°C'}
    result={'claims':[{'statement':'偏移2.4°C','evidence_ids':['E1'],'measurements':[item]}]}
    assert len(validate_measurements(result,evidence)['checked_measurements'])==1
    for key,bad in [('value',24),('unit','h'),('evidence_id','E2')]:
        modified={'claims':[{**result['claims'][0],'measurements':[{**item,key:bad}]}]}
        with pytest.raises(ValueError):validate_measurements(modified,evidence)
    assert validate_measurements({'claims':[{'statement':'偏移9°C'}]},evidence)['warnings']


def test_retrieval_has_provenance_and_can_abstain():
    result=search('附近观测 天气形势 站点环境',METHODS)
    assert any(x.get('url') for x in result['items'])
    assert all(x.get('text_sha256') and x.get('section') for x in result['items'])
    assert search('zzzzzzzzzzzz',METHODS)['items']==[]


def test_structured_review_requires_evidence_and_followup(tmp_path,monkeypatch):
    monkeypatch.setattr(engine,'ROOT',tmp_path)
    frame=observations();frame.loc[65:85,'lane']='review'
    session={'frame':frame,'digest':'a'*64,'events':engine.discover(frame,'a'*64)}
    payload={'event_id':session['events'][0]['id'],'review_schema':'v2','reviewer':'测试员','note':'软件测试的依据记录',
        'decision':'证据不足，继续观察','request_id':'r1','expected_previous':None,'evidence_ids':['OBS','TREND'],
        'followup_status':'open','followup_owner':'测试员','followup_due':'2026-11-15'}
    with pytest.raises(ValueError,match='证据'):engine.save_review(session,{**payload,'evidence_ids':['E999']})
    with pytest.raises(ValueError,match='日期'):engine.save_review(session,{**payload,'followup_due':''})
    receipt=engine.save_review(session,payload)
    assert receipt['evidence_snapshot']['TREND']['version']
    assert receipt==engine.save_review(session,payload)
    closed=engine.save_review(session,{**payload,'request_id':'r2','expected_previous':receipt['sha256'],
        'followup_status':'closed','closure_note':'软件测试：核对完成并关闭'})
    assert closed['revision']==2 and closed['followup_status']=='closed'


def test_cancel_does_not_create_report(monkeypatch):
    monkeypatch.setattr('agent.config',lambda:{'DEEPSEEK_API_KEY':'','DEEPSEEK_MODEL':''})
    job={'id':'cancel','cancel_requested':True}
    run_agent({'frame':observations(),'digest':'a'*64},'80',job,transport=lambda payload:pytest.fail('must not call model'))
    assert job['state']=='cancelled' and 'report' not in job


def test_hampel_detects_spike_and_cusum_requires_corroboration():
    frame=observations();frame['temp_c']=10.
    frame.loc[80,'temp_c']=25.
    result=residual_features(frame)
    assert result.loc[80,'hampel_candidate']
    assert not result.loc[:79,'supplemental_candidate'].any()
    assert not (result.cusum_corroborated & (result.trend_score<.75)).any()
    prefix=residual_features(frame.iloc[:85])
    for column in ['hampel_score','cusum_score','supplemental_score']:
        np.testing.assert_allclose(result[column].iloc[:85],prefix[column])


def test_numeric_repair_catalog_supports_direct_observation_fields():
    from assessment_guard import measurement_catalog
    evidence={'E1':{'result':{'temp_c':-4.5,'run_hours':2,'model_probability':.7}}}
    catalog=measurement_catalog(evidence)
    assert {x['unit'] for x in catalog}=={'°C','h','score'}
    claim={'statement':'读数-4.5°C','evidence_ids':['E1'],'measurements':[catalog[0]]}
    assert validate_measurements({'claims':[claim]},evidence)['checked_measurements']


def test_supplemental_member_changes_do_not_reuse_old_event_identity():
    f=observations().iloc[:3].copy()
    f.loc[[0,2],'lane']='review'
    old=engine.discover(f,'x')[0]
    f['original_lane']=f.lane
    f.loc[1,'lane']='review'
    new=engine.discover(f,'x')[0]
    assert new['start']==old['start'] and new['end']==old['end']
    assert new['id']!=old['id'] and new['count']==3
