"""V6 quality-control engine used by the UI and reproducible tests.

The uploaded-data path executes the exact trusted, frozen V2 predictor.  Historical
paths ONLY read saved snapshots. This file has no Streamlit dependency.
"""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pandas as pd

from .schema import read_csv

FROZEN_SNAPSHOTS = {
    '快速演示 · 四站冬季片段': (
        'data/web_demo/predictions.csv', 'data/web_demo/observations.csv',
        '四站冬季片段 · 2023-12-18 至 12-22 · 471 条历史检测结果，非现场重算',
    ),
    '四站完整历史观测 · 已保存结果': (
        'reports/continuous_four_station_20261029/real_background_predictions.csv',
        'data/continuous_four_station_2023_2026/observations_hourly.csv',
        '四站历史观测 · 2023 年 1 月至 2026 年 9 月 · 已保存检测结果',
    ),
    'NOAA真实观测 · 冻结结果': (
        'reports/v2_innovation/run_20261016/real_background_predictions.csv',
        'data/real_noaa_v1/observations.csv',
        '真实历史观测 · 已保存的冻结检测结果，非现场重算',
    ),
    '人工故障挑战 · 冻结结果': (
        'reports/v2_innovation/run_20261016/holdout_predictions.csv',
        'data/v2_innovation/holdout_reserved.csv',
        '真实历史背景 + 人工注入故障 · 已保存的冻结检测结果',
    ),
}


def read_saved_snapshot(path: Path, *, decode_evidence: bool = True) -> pd.DataFrame:
    parquet = path.with_suffix('.parquet')
    sidecar = path.with_suffix('.parquet.json')
    if parquet.is_file() and sidecar.is_file():
        metadata = json.loads(sidecar.read_text(encoding='utf-8'))
        csv_digest = sha256(path.read_bytes()).hexdigest()
        parquet_digest = sha256(parquet.read_bytes()).hexdigest()
        if metadata.get('csv_sha256') == csv_digest and metadata.get('parquet_sha256') == parquet_digest:
            frame = pd.read_parquet(parquet)
        else:
            frame = pd.read_csv(path, dtype={'station_id': str}, low_memory=False)
    else:
        frame = pd.read_csv(path, dtype={'station_id': str}, low_memory=False)
    for field in ('time', 'available_at'):
        frame[field] = pd.to_datetime(frame[field], utc=True)
    if decode_evidence:
        for field in ('neighbor_evidence_v2', 'rule_evidence'):
            if field in frame:
                frame[field] = frame[field].apply(
                    lambda s: json.loads(s) if isinstance(s, str) and s.strip() else []
                )
    return frame


def qc_from_source(root: Path, mode: str, uploaded: bytes | None = None, *, decode_evidence: bool = True):
    """Return (predictions, source_label, raw_sha256); do not overwrite observations."""
    if mode == '上传CSV · 运行模型':
        from .v2_pipeline import predict, load_bundle
        if not uploaded:
            raise ValueError('请先选择CSV文件')
        if len(uploaded) > 20 * 1024 * 1024:
            raise ValueError('上传文件不得超过20MB')
        frame = read_csv(uploaded)  # reject duplicate keys, invalid units/times etc.
        bundle, _ = load_bundle()  # verified model digest and local trusted path
        out, _ = predict(frame, bundle)  # actual feature + RF + QX-01/02
        out['source_temp_c'] = out['temp_c']
        out['fault_label'] = 'unverified'
        out['injection_event'] = ''
        out['data_mode'] = '上传历史观测；无独立故障真值'
        return out, '上传资料 · 冻结模型即时检测', sha256(uploaded).hexdigest()
    if mode not in FROZEN_SNAPSHOTS:
        raise ValueError('不支持的数据模式')
    relative, digest_file, label = FROZEN_SNAPSHOTS[mode]
    return (read_saved_snapshot(root / relative, decode_evidence=decode_evidence), label,
            sha256((root / digest_file).read_bytes()).hexdigest())


def sample_csv() -> bytes:
    """A minimal synthetic input to exercise the upload flow; NOT weather evidence."""
    rows = []
    stations = [
        ('EXAMPLE_A', 40.08, 116.585, 35.4),
        ('EXAMPLE_B', 39.10, 117.167, 5.0),
    ]
    for hour in range(30):
        moment = (pd.Timestamp('2025-07-01T00:00:00Z')
                  + pd.Timedelta(hours=hour)).strftime('%Y-%m-%dT%H:%M:%SZ')
        for name, latitude, longitude, elevation in stations:
            value = round(24 + 3 * hour / 24 + (0.2 if name == 'EXAMPLE_B' else 0), 2)
            if name == 'EXAMPLE_A' and hour == 22:
                value = 92.0
            rows.append({
                'station_id': name, 'time': moment, 'temp_c': value,
                'dewpoint_c': 14.0, 'latitude': latitude, 'longitude': longitude,
                'elevation_m': elevation,
            })
    return pd.DataFrame(rows).to_csv(index=False).encode('utf-8-sig')
