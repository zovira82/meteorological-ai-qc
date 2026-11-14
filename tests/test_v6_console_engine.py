"""Functional checks for the actual Streamlit-backed quality-control engine."""
import io
import pandas as pd
import pytest

from qijian.v6_console_engine import sample_csv, qc_from_source
from qijian.schema import read_csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def test_csv_example_is_valid_and_has_no_future_label():
    frame = read_csv(sample_csv())
    assert len(frame) == 60
    assert frame.station_id.nunique() == 2
    assert (frame.temp_c > 60).sum() == 1
    assert 'fault_label' not in frame.columns


def test_real_model_is_called_and_identifies_extreme():
    detected, label, digest = qc_from_source(ROOT, '上传CSV · 运行模型', sample_csv())
    assert len(detected) == 60
    assert len(digest) == 64
    case = detected[detected.temp_c > 60].iloc[0]
    assert bool(case.hard_violation)
    assert case.lane == 'hard'
    assert pd.notna(case.model_probability)
    assert detected.fault_label.eq('unverified').all()
    assert detected.source_temp_c.equals(detected.temp_c)


def test_historical_snapshot_does_not_train_or_recompute():
    for mode, expected in [('NOAA真实观测 · 冻结结果', 3324), ('人工故障挑战 · 冻结结果', 3002)]:
        df, label, digest = qc_from_source(ROOT,mode)
        assert len(df) == expected
        assert len(digest) == 64
        assert '已保存' in label


def test_upload_rejects_bad_structure():
    with pytest.raises(ValueError):
        qc_from_source(ROOT, '上传CSV · 运行模型', b'station_id,time,temp_c\nA,2025-01-01,22\n')
    with pytest.raises(ValueError):
        qc_from_source(ROOT, '上传CSV · 运行模型', b'station_id,time,temp_c\nA,2025-01-01T00:00Z,22\nA,2025-01-01T00:00Z,23\n')
    with pytest.raises(ValueError):
        qc_from_source(ROOT, 'unrecognized', b'x')
