import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pandas as pd
import pytest
from agent import Investigator,run_agent

def frame():
    return pd.DataFrame([{'row_id':rid,'station_id':station,'time':pd.Timestamp(t,tz='UTC'),'available_at':pd.Timestamp(t,tz='UTC'),'temp_c':temp,'run_hours':1,'model_probability':.2,'lane':'review'} for rid,station,t,temp in [('a','A','2026-01-01 00:00',21),('b','A','2026-01-01 01:00',22),('n','B','2026-01-01 01:00',23),('future','B','2026-01-01 02:00',99)]])
def result():
    return dict(conclusion='证据不足',priority='中',summary='软件流程测试，不是模型效果验证',claims=[{'statement':'已取得观测','evidence_ids':['E1']}],counter_evidence=[],uncertainty='没有设备维护记录',next_checks=['核对原始报文'])
def test_causal_tools_exclude_future():
    inv=Investigator(frame(),'b');n=inv.execute('inspect_neighbors',{});assert all(x['temp_c']!=99 for x in n['observations']);h=inv.execute('inspect_time_window',{'hours':48});assert len(h['observations'])==2
def test_missing_tools_and_invented_citations_rejected():
    inv=Investigator(frame(),'b')
    with pytest.raises(ValueError):inv.validate(result())
    for name,args in [('inspect_observation',{}),('inspect_time_window',{'hours':48}),('inspect_neighbors',{}),('search_methods',{'query':'卡死 精度'})]:inv.execute(name,args)
    assert inv.validate(result())['priority']=='中'
    bad=result();bad['claims'][0]['evidence_ids']=['E999']
    with pytest.raises(ValueError):inv.validate(bad)
    with pytest.raises(ValueError):inv.execute('inspect_time_window',{'hours':999})
def test_actual_tool_loop_with_scripted_transport():
    calls=iter([('inspect_observation',{}),('inspect_time_window',{'hours':48}),('inspect_neighbors',{}),('search_methods',{'query':'温差'}),('submit_assessment',result())])
    def transport(payload):
        name,args=next(calls);return {'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':name,'type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}}],'usage':{'total_tokens':10}}
    job={'id':'unit-test','trace':[]};s={'frame':frame(),'digest':'0'*64};before=s['frame'].copy(deep=True)
    run_agent(s,'b',job,transport=transport)
    assert job['state']=='done';assert len(job['report']['evidence'])==4;assert job['report']['live_model'] is False;pd.testing.assert_frame_equal(s['frame'],before)
def test_no_key_cannot_fabricate_ai_result(monkeypatch):
    monkeypatch.setattr('agent.config',lambda:{'DEEPSEEK_API_KEY':'','DEEPSEEK_MODEL':''})
    job={'id':'no-key'};run_agent({'frame':frame(),'digest':'0'*64},'b',job)
    assert job['state']=='error';assert 'report' not in job
