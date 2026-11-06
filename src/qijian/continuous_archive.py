"""Convert the audited four-station archive to the quality-control schema."""

from pathlib import Path

import pandas as pd

from .schema import normalize


def load_full_archive(root: Path) -> pd.DataFrame:
    path = root / "data/continuous_four_station_2023_2026/observations_hourly.csv"
    source = pd.read_csv(path, low_memory=False)
    source = source.rename(columns={"time_utc": "time"})
    source["available_at"] = source["time"]
    source["pressure_hpa"] = source["station_pressure_hpa"]
    source["precip_mm"] = float("nan")
    # One source METAR report is NIL, with no meteorological measurement.
    usable = source[["temp_c", "dewpoint_c", "wind_ms", "pressure_hpa", "precip_mm"]].notna().any(axis=1)
    frame = normalize(source.loc[usable], max_rows=150000)
    if len(frame) != 130358 or frame.station_id.nunique() != 4:
        raise ValueError("四站整年气象数据校验失败")
    return frame
