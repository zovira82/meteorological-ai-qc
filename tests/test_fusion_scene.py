import sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'src')]
import numpy as np
import pandas as pd
import pytest
from fusion_model import features
import multimodal as mm


def sample():
    return pd.DataFrame([dict(station_id=s,time=t,available_at=t,temp_c=12+i*.05+j,dewpoint_c=5,wind_ms=2,pressure_hpa=1010,
        latitude=39+j*.1,longitude=116,elevation_m=20) for j,s in enumerate(['A','B']) for i,t in enumerate(pd.date_range('2025-01-01',periods=90,freq='h',tz='UTC'))])


def test_candidate_features_ignore_future_and_late_neighbor():
    x=sample();cut=pd.Timestamp('2025-01-03',tz='UTC')
    a=features(x);y=x.copy();y.loc[y.time>cut,'temp_c']=10000
    pd.testing.assert_frame_equal(a.loc[x.time<=cut],features(y).loc[x.time<=cut])
    y=x.copy();row=y.index[(y.station_id=='B') & (y.time==cut)][0]
    y.loc[row,'available_at']=cut+pd.Timedelta(hours=1);b=features(y)
    y.loc[row,'temp_c']=10000
    own=x.index[(x.station_id=='A') & (x.time==cut)]
    pd.testing.assert_frame_equal(b.loc[own],features(y).loc[own])


def test_scene_without_text_is_valid_but_empty_output_is_rejected():
    f=mm.clean_fields({'image_kind':'现场照片','visible_findings':'右侧塑料膜遮挡罩体间隙','uncertainty':'站点与时间无法从图中确认'})
    assert f['station']=='' and f['observed_text']==''
    with pytest.raises(ValueError):mm.clean_fields({'image_kind':'无法识别'})


def test_simulation_marker_cannot_be_removed_on_confirmation(tmp_path,monkeypatch):
    monkeypatch.setattr(mm,'ROOT',tmp_path)
    record={'state':'draft','original_extraction':{'observed_text':'AI生成 模拟现场'}}
    with pytest.raises(ValueError,match='来源标识'):
        mm.confirm(record,{'visible_findings':'罩体有遮挡'},'测试员','尚未关联实际站点',{})
