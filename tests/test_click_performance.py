"""Behavior checks for the low-allocation analytics and deferred event exports."""
import sys
from pathlib import Path
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from qijian.v7_feature_engine import forensic_frame


def test_analytics_features_preserve_order_values_missingness_and_source():
    source=pd.DataFrame({
        'row_id':['a2','b0','a0','a1','a9'],
        'station_id':['A','B','A','A','A'],
        'time':pd.to_datetime(['2026-01-01T02:00Z','2026-01-01T00:00Z',
                               '2026-01-01T00:00Z','2026-01-01T01:00Z','2026-01-01T09:00Z']),
        'temp_c':[24.,10.,20.,21.,30.],
        'lane':['review','retain','retain','retain','candidate'],
        'evidence':['keep unchanged']*5,
    },index=[9,2,7,4,0])
    original=source.copy(deep=True)
    result=forensic_frame(source)
    assert result.row_id.tolist()==source.row_id.tolist()
    assert result.loc[9,'temperature_change_cph_v7']==3.
    assert result.loc[4,'temperature_change_cph_v7']==1.
    assert result.loc[[2,7,0],'temperature_change_cph_v7'].isna().all()
    assert result.loc[0,'step_hours_v7']==7.
    assert_frame_equal(source,original)
    with pytest.raises(ValueError,match='重复'):
        forensic_frame(pd.concat([source,source.iloc[:1]]))


def test_event_selection_does_not_generate_export_and_review_navigation_works(monkeypatch):
    import event_workspace
    def forbidden(*args):
        raise AssertionError('CSV must not be generated during event selection')
    monkeypatch.setattr(event_workspace,'export_events',forbidden)
    app=AppTest.from_string('''
import pandas as pd
import streamlit as st
from event_workspace import render_events
st.session_state.setdefault('workspace_view','智能质检')
if 'qc_data' not in st.session_state:
    t=pd.date_range('2026-01-01',periods=2,freq='24h',tz='UTC')
    st.session_state.qc_data=pd.DataFrame(dict(row_id=['a','b'],station_id=['A','A'],time=t,
        temp_c=[20.,25.],lane=['review','review'],priority=[1.,2.],suspected_type=['stuck','drift']))
    st.session_state.qc_data_sha='performance-test'
st.header(st.session_state.workspace_view)
render_events(review_only=st.session_state.workspace_view=='案例复核')
''',default_timeout=30).run()
    assert not app.exception
    initial=app.session_state['event_selected']
    target=next(b for b in app.button if b.key and b.key.startswith('event_pick_') and b.key!='event_pick_'+initial)
    target.click().run()
    assert not app.exception
    assert app.session_state['event_selected']!=initial
    next(b for b in app.button if b.label=='处理当前事件').click().run()
    assert not app.exception
    assert app.header[0].value=='案例复核'
    assert any(b.label=='确认并保存' for b in app.button)
