"""Extract an auditable small historical demo; never invent fault ground truth."""
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

def main():
    source = ROOT / 'reports/continuous_four_station_20261029/real_background_predictions.csv'
    raw = ROOT / 'data/continuous_four_station_2023_2026/observations_hourly.csv'
    out = ROOT / 'data/web_demo'
    out.mkdir(exist_ok=True)
    frame = pd.read_csv(source, low_memory=False)
    times = pd.to_datetime(frame.time, utc=True)
    subset = frame[times.between('2023-12-18T00:00:00Z', '2023-12-22T23:00:00Z')]
    subset.to_csv(out / 'predictions.csv', index=False)
    observations = pd.read_csv(raw, low_memory=False)
    times = pd.to_datetime(observations.time_utc, utc=True)
    observations = observations[times.between('2023-12-18T00:00:00Z', '2023-12-22T23:00:00Z')]
    observations.to_csv(out / 'observations.csv', index=False)
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    metadata = dict(kind='historical_subset', label='四站冬季观测片段 · 历史检测结果',
        source_predictions=str(source.relative_to(ROOT)), source_predictions_sha256=digest(source),
        source_observations=str(raw.relative_to(ROOT)), source_observations_sha256=digest(raw),
        predictions_sha256=digest(out/'predictions.csv'), observations_sha256=digest(out/'observations.csv'),
        rows=len(subset), observation_rows=len(observations), stations=int(subset.station_id.nunique()),
        start=str(subset.time.min()), end=str(subset.time.max()),
        limitation='从既有历史检测结果截取；特征继承原历史计算上下文。不是现场重新检测，没有已确认设备故障标签。')
    (out/'manifest.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(metadata,ensure_ascii=False))

if __name__ == '__main__': main()
