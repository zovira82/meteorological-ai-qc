"""Validate structure, never silently repair or delete meteorological extremes."""

import io
from hashlib import sha256

import numpy as np
import pandas as pd

from .paths import project_path

VALUES = ["temp_c", "dewpoint_c", "wind_ms", "pressure_hpa", "precip_mm"]
LOCATION = ["latitude", "longitude", "elevation_m"]


def normalize(frame: pd.DataFrame, max_rows: int = 20000) -> pd.DataFrame:
    if frame.empty or len(frame) > max_rows:
        raise ValueError(f"观测应为 1–{max_rows} 行，当前 {len(frame)} 行")
    if frame.columns.duplicated().any():
        raise ValueError("列名重复")
    missing = {"station_id", "time"} - set(frame.columns)
    if missing:
        raise ValueError(f"缺少必需列：{sorted(missing)}")
    out = frame.copy(deep=True)
    if out.station_id.isna().any():
        raise ValueError("站号不能为空")
    out["station_id"] = out.station_id.astype(str).str.strip()
    if (out.station_id == "").any():
        raise ValueError("站号不能为空")
    if out.station_id.nunique() > 20:
        raise ValueError("首版限一个区域最多 20 站；请显式切片，不能载入全球全集")
    for col in ("time", "available_at"):
        if col not in out:
            out[col] = out["time"]
        # Naive timestamps are rejected rather than guessed as Beijing/local time.
        text = out[col].astype(str)
        if not text.str.contains(r"(?:Z|[+-]\d{2}:?\d{2})$", regex=True).all():
            raise ValueError(f"{col} 必须包含时区，例如 2024-01-01T00:00:00Z")
        out[col] = pd.to_datetime(out[col], utc=True, errors="coerce", format="mixed")
        if out[col].isna().any():
            raise ValueError(f"{col} 含无效时间")
    if (out.available_at < out.time).any():
        raise ValueError("available_at 不能早于观测 time")
    if out.duplicated(["station_id", "time"]).any():
        raise ValueError("同站同时间记录重复；请依据报告类型显式去重，不自动平均")
    for col in VALUES + LOCATION:
        if col not in out:
            out[col] = np.nan
        original = out[col]
        out[col] = pd.to_numeric(original, errors="coerce")
        invalid = original.notna() & out[col].isna()
        if invalid.any() or np.isinf(out[col]).any():
            raise ValueError(f"{col} 含非数值或无穷值；缺测请使用空值")
    if out[VALUES].isna().all(axis=1).any():
        raise ValueError("有记录全部气象变量缺测")
    for col, low, high in (("latitude", -90, 90), ("longitude", -180, 180),
                            ("elevation_m", -500, 9000)):
        if ((out[col] < low) | (out[col] > high)).any():
            raise ValueError(f"{col} 超出合法站点元数据范围")
    for col in LOCATION:
        if (out.groupby("station_id")[col].nunique(dropna=True) > 1).any():
            raise ValueError(f"同站 {col} 不一致；迁站必须拆分站点版本")
    ids = [sha256(f"{s}|{t.isoformat()}".encode()).hexdigest()[:24]
           for s, t in zip(out.station_id, out.time)]
    # Row identity is calculated from station/time, not user supplied ids or values.
    out["row_id"] = ids
    return out.sort_values(["time", "station_id"], kind="stable").reset_index(drop=True)


def read_csv(source, max_rows: int = 20000) -> pd.DataFrame:
    if isinstance(source, (str, bytes)) and isinstance(source, bytes):
        source = io.BytesIO(source)
    elif isinstance(source, str) or hasattr(source, "__fspath__"):
        source = project_path(source)
    frame = pd.read_csv(source, dtype={"station_id": str, "STATION": str}, nrows=max_rows + 1,
                        float_precision="round_trip")
    return normalize(frame, max_rows)


def describe(frame: pd.DataFrame) -> dict:
    intervals = frame.sort_values("time").groupby("station_id").time.diff().dt.total_seconds() / 3600
    return {
        "rows": len(frame), "stations": frame.station_id.nunique(),
        "start_utc": frame.time.min().isoformat(), "end_utc": frame.time.max().isoformat(),
        "median_interval_hours": None if intervals.dropna().empty else float(intervals.median()),
        "missing_fraction": {c: float(frame[c].isna().mean()) for c in VALUES + LOCATION},
        "availability_assumption": "如未提供 available_at，假设观测时刻即可获得；不代表实时到达验证",
    }

