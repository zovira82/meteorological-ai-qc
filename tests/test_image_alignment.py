from evidence_alignment import time_status, alignment, anchors
import pytest

EVENT=dict(station_id='CHI0000ZBAD',station='北京大兴',
           start='2023-12-21T14:00:00+00:00',end='2023-12-22T02:00:00Z')

@pytest.mark.parametrize('raw,status',[
 ('2023-12-21 14:00 UTC','inside'),('2023年12月22日 08:00 北京时间','inside'),
 ('2023/12/22 03:00 UTC','outside'),('2023-12-22 UTC','date'),
 ('2023-12-23 UTC','outside'),('2023-12-21','unknown'),('2023-12-22 11:00','unknown'),
 ('2023-12-22T10:00:00+08:00','inside'),('2023-12-22 10:01 UTC+8','outside'),
 ('2023-13-22 12:00 UTC','unknown'),('2023-12-22 00:00–03:00 UTC','unknown')])
def test_document_time(raw,status):
    assert time_status(raw,EVENT['start'],EVENT['end'])==status

def test_station_scope():
    for name in ['北京大兴气象观测站','ZBAD','CHI0000ZBAD']:
        assert alignment(dict(station=name),EVENT)['station']=='same'
    assert alignment(dict(station='北京首都'),EVENT)['context_only']
    assert alignment(dict(record_time='2026-01-02 UTC'),EVENT)['context_only']
    assert alignment({},EVENT)['station']=='unknown'

def test_location_grounding():
    a=dict(field='station',quote='北京大兴',box=[1,2,234,150])
    assert anchors({'anchors':[a,dict(a,quote='北京首都'),dict(a,box=[1,1,1001,25]),dict(a,box=[1,2,3,4])]},dict(station='北京大兴站'))==[a]
