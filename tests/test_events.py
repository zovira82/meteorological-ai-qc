import sys, json
from pathlib import Path
import pandas as pd
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import event_engine as engine
from agent import Investigator, run_agent


def frame():
    rows=[]
    for rid,station,hour,lane in [('a','A',0,'review'),('b','A',1,'review'),('c','A',5,'review'),('d','A',6,'candidate'),('n','B',1,'hard'),('future','B',8,'hard')]:
        t=pd.Timestamp('2026-01-01',tz='UTC')+pd.Timedelta(hours=hour)
        rows.append(dict(row_id=rid,station_id=station,time=t,available_at=t,temp_c=20+hour,lane=lane,priority=1,suspected_type='stuck',run_hours=1))
    return pd.DataFrame(rows)


def test_groups_respect_station_time_gap_and_weather_category():
    source=frame();before=source.copy(deep=True);items=engine.discover(source,'x')
    assert len(items)==5
    assert next(e for e in items if e['representative']=='b')['row_ids']==['a','b']
    assert all(e['hard'] for e in items[:2])
    assert items==engine.discover(source,'x')
    assert engine.discover(source,'y')[0]['id']!=items[0]['id']
    pd.testing.assert_frame_equal(source,before)


def test_event_tool_excludes_future_and_requires_event_evidence():
    source=frame();event=next(e for e in engine.discover(source,'x') if e['representative']=='b')
    inv=Investigator(source,'b',event)
    result=inv.execute('inspect_event',{})
    assert result['eligible_members']==2
    assert max(pd.Timestamp(x['time']) for x in result['observations'])<=source.iloc[1].time
    assert result['sampled'] is False
    assert 'future' not in inv.frame.row_id.tolist()


def test_missing_temperature_is_not_fabricated_as_zero():
    source=frame()
    source['temp_c']=pd.Series([pd.NA]*len(source),dtype='Float64')
    assert all(e['temp_min'] is None and e['temp_max'] is None for e in engine.discover(source,'x'))


def test_event_feedback_keeps_scope_hash_and_does_not_modify_observations(tmp_path,monkeypatch):
    monkeypatch.setattr(engine,'ROOT',tmp_path)
    source=frame();before=source.copy(deep=True)
    events=engine.discover(source,'a'*64);session=dict(frame=source,digest='a'*64,events=events)
    event=events[0]
    bad={'event_id':event['id'],'reviewer':' ','note':'核查','decision':'保留观测'}
    with pytest.raises(ValueError):engine.save_review(session,bad)
    payload=dict(event_id=event['id'],reviewer='测试员',note='流程验证，不是实际设备结论',decision='证据不足，继续观察',agrees_with_ai=True)
    first=engine.save_review(session,payload);second=engine.save_review(session,payload)
    assert first['agrees_with_ai'] is None
    assert second['previous_sha256']==first['sha256']
    assert engine.event_list(session)[-1]['status']=='reviewed'
    assert not engine.reviews('b'*64)
    pd.testing.assert_frame_equal(source,before)


def test_event_agent_must_call_event_tool_before_final_result():
    source=frame();event=next(e for e in engine.discover(source,'x') if e['representative']=='b')
    result=dict(conclusion='证据不足',priority='中',summary='仅测试调度',claims=[dict(statement='已检查事件窗口',evidence_ids=['E5'])],counter_evidence=[],uncertainty='缺少设备日志',next_checks=['核对原报文'])
    calls=iter([('inspect_observation',{}),('inspect_time_window',{'hours':48}),('inspect_neighbors',{}),('search_methods',{'query':'卡死'}),('submit_assessment',result),('inspect_event',{}),('submit_assessment',result)])
    def transport(payload):
        assert 'inspect_event' in [t['function']['name'] for t in payload['tools']]
        name,args=next(calls)
        return {'model':'test-only','choices':[{'message':{'role':'assistant','tool_calls':[{'id':name,'type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}}]}
    job={'id':'test-event'}
    run_agent(dict(frame=source,digest='x',event=event),'b',job,transport=transport)
    assert job['state']=='done'
    assert job['report']['event']['id']==event['id']
    assert job['report']['live_model'] is False
    assert len(job['report']['evidence'])==5
