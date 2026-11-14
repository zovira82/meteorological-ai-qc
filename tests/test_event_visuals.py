import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from event_visuals import history_frame, evidence_times, evidence_chart, sparkline_svg


def test_missing_values_and_time_gaps_never_become_connected_measurements():
    rows=[{'time':f'2026-01-01T{hour:02}:00:00Z','temp_c':temp,'neighbor_temp_v2':neighbor}
          for hour,temp,neighbor in [(0,10,8),(1,None,8),(2,12,None),(5,15,9),(6,16,10)]]
    frame=history_frame(rows)
    assert frame.residual.iloc[0]==2
    assert pd.isna(frame.residual.iloc[1]) and pd.isna(frame.residual.iloc[2])
    assert frame.temp_c_segment.iloc[0] != frame.temp_c_segment.iloc[2]
    assert frame.temp_c_segment.iloc[2] != frame.temp_c_segment.iloc[3]
    assert frame.temp_c_segment.iloc[3] == frame.temp_c_segment.iloc[4]
    assert 'nan' not in sparkline_svg(rows)


def test_evidence_focus_uses_structured_timestamps_and_respects_display_cutoff():
    item={'result':{'observations':[{'time':'2026-01-01T00:00:00Z'},
                                   {'time':'2026-01-01T02:00:00Z'},{'time':'bad'}],
                    'summary':'模型声称 2026-01-01T01:00:00Z 有异常'}}
    times=evidence_times(item,pd.Timestamp('2026-01-01T00:00Z'),pd.Timestamp('2026-01-01T01:00Z'))
    assert times==[pd.Timestamp('2026-01-01T00:00Z')]
    assert not evidence_times({'result':{'items':[{'text':'2026-01-01T00:00Z'}]}},times[0],times[0])


def test_linked_chart_encodes_same_time_domain_and_explicit_selection_field():
    rows=[{'time':f'2026-01-01T0{i}:00Z','temp_c':10+i,'neighbor_temp_v2':10} for i in range(3)]
    data=history_frame(rows)
    charts=evidence_chart(data,{'start':rows[1]['time'],'end':rows[2]['time']},data.time_key.iloc[-1],[data.time.iloc[1]])
    spec,lower=[chart.to_dict() for chart in charts]
    assert spec['layer'][0]['data']==lower['layer'][0]['data']
    assert spec['params'][0]['select']['fields']==['time_key']
    assert spec['config']['axisY']['minExtent']==lower['config']['axisY']['minExtent']


def test_complete_report_text_and_every_claim_remain_visible_in_tabs(tmp_path,monkeypatch):
    import event_engine
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(event_engine,'ROOT',tmp_path)
    summary='完整分析内容。'*80+'分析末尾必须保留'
    uncertainty='完整边界内容。'*40+'边界末尾必须保留'
    report={'result':{'conclusion':'证据不足','priority':'中','summary':summary,'uncertainty':uncertainty,
        'claims':[{'statement':f'第{i}条真实测试依据','evidence_ids':[]} for i in range(8)],
        'counter_evidence':['反证完整保留'],'next_checks':['核查动作完整保留']},'evidence':{}}
    monkeypatch.setattr(event_engine,'event_reports',lambda source:{e['id']:report for e in source['events']})
    app=AppTest.from_string('''
import streamlit as st
import pandas as pd
from event_workspace import render_events
st.session_state.qc_data=pd.DataFrame([dict(row_id=str(i),station_id='A',time=pd.Timestamp('2026-01-01',tz='UTC')+pd.Timedelta(hours=i),temp_c=10.,neighbor_temp_v2=9.,lane='review',priority=1.,suspected_type='stuck') for i in range(3)])
st.session_state.qc_data_sha='test_visual_full_text'
render_events()
''',default_timeout=30).run()
    assert not app.exception
    text='\n'.join(element.value for element in app.markdown)
    assert summary in text and uncertainty in text
    assert all(f'第{i}条真实测试依据' in text for i in range(8))
    assert '核查动作完整保留' in text and '反证完整保留' in text
