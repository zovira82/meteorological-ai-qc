import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest
import event_engine


def test_native_event_review_roundtrip_and_data_version_isolation(tmp_path, monkeypatch):
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root/'app'))
    monkeypatch.setattr(event_engine,'ROOT',tmp_path)
    app=AppTest.from_string('''
import pandas as pd
import streamlit as st
from event_workspace import render_events
if 'qc_data' not in st.session_state:
    rows=[]
    for i in range(4):
        t=pd.Timestamp('2026-01-01',tz='UTC')+pd.Timedelta(hours=i)
        rows.append(dict(row_id=str(i),station_id='A',time=t,available_at=t,temp_c=20.,neighbor_temp_v2=19.,lane='review',priority=1.,suspected_type='stuck',run_hours=i+1))
    st.session_state.qc_data=pd.DataFrame(rows)
    st.session_state.qc_data_sha='a'*64
render_events(review_only=True)
''',default_timeout=30).run()
    assert not app.exception
    def save():
        next(b for b in app.button if b.label=='确认并保存').click().run()
    save()
    assert app.error and not event_engine.reviews('a'*64)
    next(x for x in app.text_input if x.label=='复核人').set_value('软件自检')
    next(x for x in app.text_area if x.label=='判断依据').set_value('仅验证复核闭环，非实际气象结论')
    save()
    assert not app.exception
    assert len(event_engine.reviews('a'*64))==1
    assert app.session_state['qc_data'].temp_c.tolist()==[20.]*4
    assert app.session_state['event_last_saved']['scope']['rows']==4
    app.session_state['qc_data_sha']='b'*64
    app.run()
    assert not app.exception
    assert not event_engine.reviews('b'*64)
    assert not any(x.label=='下载本次回执' for x in app.get('download_button'))
