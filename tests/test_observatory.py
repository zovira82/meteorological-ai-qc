import hashlib
import json
import sys
from pathlib import Path
import pytest
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import event_engine as engine
from evidence_metrics import event_metrics

@pytest.fixture
def sample(tmp_path,monkeypatch):
    monkeypatch.setattr(engine,'ROOT',tmp_path)
    frame=pd.DataFrame([dict(row_id=str(i),station_id='A',time=pd.Timestamp('2026-01-01T00:00Z')+pd.Timedelta(hours=i),temp_c=t,neighbor_residual=-2,lane='review',priority=1,suspected_type='drift') for i,t in enumerate([1,None,3])])
    source=dict(frame=frame,digest='a'*64,events=engine.discover(frame,'a'*64))
    payload=dict(event_id=source['events'][0]['id'],reviewer='测试人员',note='仅测试存储，不是业务结论',decision='证据不足，继续观察',request_id='request-1',expected_previous=None,data_sha256=source['digest'])
    return source,payload

def test_retry_is_idempotent_and_mutation_rejected(sample):
    source,payload=sample
    first=engine.save_review(source,payload)
    assert first==engine.save_review(source,payload)
    assert len(engine.reviews(source['digest']))==1
    with pytest.raises(ValueError,match='其他内容'):engine.save_review(source,{**payload,'note':'changed'})

def test_revision_conflict_and_data_scope(sample):
    source,payload=sample
    before=source['frame'].copy(deep=True)
    first=engine.save_review(source,payload)
    with pytest.raises(ValueError,match='新复核'):engine.save_review(source,{**payload,'request_id':'r2'})
    second=engine.save_review(source,{**payload,'request_id':'r2','expected_previous':first['sha256'],'note':'核对后的修订'})
    assert second['revision']==2 and second['supersedes']==first['sha256']
    assert second['previous_sha256']==first['sha256']
    with pytest.raises(ValueError,match='数据已经更换'):engine.save_review(source,{**payload,'data_sha256':'b'*64})
    pd.testing.assert_frame_equal(before,source['frame'])

def test_numeric_evidence_preserves_missingness(sample):
    source,_=sample
    metrics=event_metrics(source['frame'])
    assert metrics['missing_temperature_count']==1
    assert metrics['temp_min_c']==1 and metrics['temp_max_c']==3
    assert metrics['span_hours']==2 and metrics['observation_count']==3
    detail=engine.event_detail(source,source['events'][0]['id'])
    assert detail['observations'][1]['temp_c'] is None

def test_demo_provenance_and_scope():
    root=Path(__file__).resolve().parents[1]/'data/web_demo'
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    for name in ['predictions','observations']:
        assert hashlib.sha256((root/(name+'.csv')).read_bytes()).hexdigest()==manifest[name+'_sha256']
    df=pd.read_csv(root/'predictions.csv')
    assert len(df)==471 and df.station_id.nunique()==4
