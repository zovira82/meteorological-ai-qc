import base64
import io
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import multimodal as mm
from assessment_guard import validate_measurements
from model_transport import compact, streamed_completion, InvestigationCancelled, TruncatedResponse
from knowledge_base import search, index
from agent import METHODS, Investigator
from test_web_agent import frame
from event_query import validate_plan, execute_plan, ask


@pytest.fixture
def uploaded(tmp_path, monkeypatch):
    monkeypatch.setattr(mm, 'ROOT', tmp_path)
    out=io.BytesIO();Image.new('RGB',(120,80),'white').save(out,format='PNG')
    return mm.prepare_upload(base64.b64encode(out.getvalue()).decode(),'a'*64,'event_1','模拟维护.png')


def fields():
    return dict(document_type='模拟记录',station='A',record_time='2026-01-01 01:00 UTC',equipment='温度传感器',
                observed_text='模拟测试：核查设备',maintenance='核查连接',uncertainty='此记录仅用于流程测试')


def test_invalid_files_and_path_traversal_rejected(tmp_path,monkeypatch):
    monkeypatch.setattr(mm,'ROOT',tmp_path)
    with pytest.raises(ValueError):mm.prepare_upload(base64.b64encode(b'<svg/>').decode(),'a'*64,'test','photo.png')
    with pytest.raises(ValueError):mm.folder('../outside','test')
    with pytest.raises(ValueError):mm.get('a'*64,'test','../outside')


def test_draft_excluded_then_confirmed_revised_revoked(uploaded):
    def transport(payload):
        assert payload['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,')
        return {'choices':[{'message':{'content':json.dumps(fields())}}]}
    mm.extract(uploaded,'unit-key','deepseek-flash',transport)
    assert uploaded['state']=='draft'
    assert mm.confirmed_evidence('a'*64,'event_1')==[]
    event=dict(station_id='A',start='2026-01-01T01:00:00Z',end='2026-01-01T02:00:00Z')
    with pytest.raises(ValueError):mm.confirm(uploaded,fields(),'','已核对站点时间',event)
    mm.confirm(uploaded,fields(),'测试核对人','软件测试资料；不作为真实故障记录',event)
    first=mm.evidence_digest(mm.confirmed_evidence('a'*64,'event_1'))
    mm.confirm(uploaded,{**fields(),'maintenance':'修正后的转录'},'测试核对人','软件测试资料；不作为真实故障记录',event)
    assert first!=mm.evidence_digest(mm.confirmed_evidence('a'*64,'event_1'))
    assert uploaded['original_extraction']['maintenance']=='核查连接'
    uploaded['state']='revoked';mm.save(uploaded)
    assert mm.confirmed_evidence('a'*64,'event_1')==[]


def test_bad_model_output_not_confirmable(uploaded):
    mm.extract(uploaded,'test','deepseek-flash',lambda _: {'choices':[{'message':{'content':'not JSON'}}]})
    assert uploaded['state']=='error'
    assert not mm.confirmed_evidence('a'*64,'event_1')


def test_restart_marks_interrupted_upload_retryable(uploaded):
    mm.recover_interrupted()
    recovered=mm.get('a'*64,'event_1',uploaded['id'])
    assert recovered['state']=='error' and '重启' in recovered['error']


def test_document_tool_required_and_cached():
    inv=Investigator(frame(),'b',documents=[{'document_id':'test','fields':fields()}])
    one=inv.execute('inspect_documents',{});two=inv.execute('inspect_documents',{})
    assert one==two and len(inv.evidence)==1
    assert one['documents'][0]['fields']['document_type']=='模拟记录'


def test_document_impacts_require_real_refs_scope_and_complete_coverage():
    from agent import validate_document_impacts
    docs=[{'document_id':'photo-1','fields':fields()}]
    evidence={'E1':{'tool':'inspect_observation','result':{}},
              'E2':{'tool':'inspect_documents','result':{'documents':docs}}}
    impact=dict(document_id='photo-1',scope='模拟演示',effect='缩小排查范围',finding='记载接线核查',
                reasoning='在模拟场景中，若记录属实，先查复测差异',next_check='对照参考仪器复测',
                if_supported='差异持续则检查校准',if_not_supported='差异消失则查间歇问题',evidence_ids=['E1','E2'])
    assert validate_document_impacts({'document_impacts':[impact]},docs,evidence)==[impact]
    for changed in ({'scope':'实际复核'},{'document_id':'invented'},{'evidence_ids':['E1']},
                    {'evidence_ids':['E2']},{'evidence_ids':['E9']},{'next_check':''},{'next_check':'偏差超过1°C即维修'}):
        with pytest.raises(ValueError):validate_document_impacts({'document_impacts':[{**impact,**changed}]},docs,evidence)
    with pytest.raises(ValueError):validate_document_impacts({},docs,evidence)
    with pytest.raises(ValueError):validate_document_impacts({'document_impacts':[impact,impact]},docs,evidence)
    with pytest.raises(ValueError):validate_document_impacts({'document_impacts':[impact]},[],evidence)
    assert validate_document_impacts({},[],{})==[]


def test_lossless_compaction_and_size():
    rows=[dict(time=f'2026-01-01T{i:02}:00Z',temp_c=i,neighbor_temp_v2=None) for i in range(20)]
    packed=compact(rows)
    restored=[dict(zip(packed['columns'],r)) for r in packed['rows']]
    assert restored==rows
    assert len(json.dumps(packed))<len(json.dumps(rows))*.75


class Stream:
    status_code=200
    def __init__(self,events):self.events=events
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def iter_lines(self,**kwargs):
        for e in self.events:yield b'data: '+(e if isinstance(e,bytes) else json.dumps(e).encode())


def test_stream_tool_arguments_usage_and_cancellation():
    events=[{'choices':[{'delta':{'tool_calls':[{'index':0,'id':'x','function':{'name':'submit_assessment','arguments':'{"a":'}}]}}]},
            {'choices':[{'delta':{'tool_calls':[{'index':0,'function':{'arguments':'1}'}}]},'finish_reason':'tool_calls'}]},
            {'choices':[],'usage':{'total_tokens':44}},b'[DONE]']
    job={};result=streamed_completion({'model':'test'},'test',job,lambda *a,**k:Stream(events))
    assert result['choices'][0]['message']['tool_calls'][0]['function']['arguments']=='{"a":1}'
    assert result['usage']['total_tokens']==44 and job['received_chars']>0
    with pytest.raises(InvestigationCancelled):streamed_completion({'model':'test'},'test',{'cancel_requested':True},lambda *a,**k:Stream(events))
    with pytest.raises(ValueError):streamed_completion({'model':'test'},'test',{},lambda *a,**k:Stream(events[:1]))
    with pytest.raises(TruncatedResponse):streamed_completion({'model':'test'},'test',{},lambda *a,**k:Stream([{'choices':[{'delta':{},'finish_reason':'length'}]},b'[DONE]']))


def test_strict_quantitative_claim_and_domain_retrieval():
    with pytest.raises(ValueError):validate_measurements({'claims':[{'statement':'偏差达到9°C','evidence_ids':['E1']}]},{},strict=True)
    for query,expected in [('stuck','M2'),('missing','NCEI-CRN'),('probability','M1'),('maintenance','M5')]:
        assert expected in [r['id'] for r in search(query,METHODS)['items']]
    assert search('zzzzzz',METHODS)['items']==[]
    assert index.cache_info().hits>0
    with pytest.raises(ValueError):
        validate_measurements({'claims':[{'statement':'偏移9°C','evidence_ids':['E1'],'measurements':[{'evidence_id':'E1','metric':'temp_c','value':2.4,'unit':'°C'}]}]}, {'E1':{'result':{'temp_c':2.4}}},strict=True)


def test_query_rejects_unknown_fields_and_computes_real_rows():
    for bad in [{'sql':'delete from data'}, {'station_ids':['missing']}, {'max_mean_residual_c':float('nan')}, {'limit':200}, {'start':'2026-02-01','end':'2026-01-01'}]:
        with pytest.raises(ValueError):validate_plan(bad,{'A':'A'},['weather'])
    f=frame();f['neighbor_residual']=-4.;f['neighbor_temp_v2']=20.
    events=[dict(id='one',station='A',station_id='A',category='weather',title='天气变化候选',status='pending',
                 row_ids=['a','b'],start='2026-01-01T00:00:00Z',end='2026-01-01T01:00:00Z',count=2,duration_hours=1)]
    result=execute_plan({'max_mean_residual_c':-3,'max_abs_neighbor_change_c':1},events,f)
    assert result['total']==1 and result['events'][0]['mean_residual_c']==-4
    f['neighbor_temp_v2']=float('nan')
    assert execute_plan({'max_abs_neighbor_change_c':1},events,f)['total']==0
    answer=ask('预测明天天气',events,f,'test','test',lambda p:{'choices':[{'message':{'content':'{"unsupported":true,"filters":{}}'}}]})
    assert answer['unsupported'] and answer['events']==[]
