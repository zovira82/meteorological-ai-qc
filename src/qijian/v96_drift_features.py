"""Past-only features for integer-resolution temperature drift research.

This module does not use event labels or future observations. Scores trained on
these features are candidates, not verified sensor-fault probabilities.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


FEATURES = [
    "spread_offset_96h", "spread_recent_offset_96h", "spread_slope_24h",
    "spread_delta_6h", "spread_delta_12h", "spread_delta_24h",
    "spread_step_consistency_24h", "spread_support_96h",
    "neighbor_offset_96h", "neighbor_recent_offset_96h",
    "neighbor_slope_24h", "neighbor_support_96h", "neighbor_available",
    "temp_delta_6h", "temp_delta_24h", "dew_delta_6h",
    "hour_sin", "hour_cos",
]


def _window(t: np.ndarray, v: np.ndarray, now: int, lo: int, hi: int) -> np.ndarray:
    left = np.searchsorted(t, now - hi, side="left")
    right = np.searchsorted(t, now - lo, side="right")
    return v[left:right]


def _last(t: np.ndarray, v: np.ndarray, now: int, lag: int) -> float:
    pos = np.searchsorted(t, now - lag, side="right") - 1
    return float(v[pos]) if pos >= 0 and now - t[pos] <= lag + 2 else np.nan


def _median(a: np.ndarray, *, minimum: int = 1) -> float:
    finite = a[np.isfinite(a)]
    return float(np.median(finite)) if len(finite) >= minimum else np.nan


def _slope(t: np.ndarray, v: np.ndarray, now: int) -> float:
    start = np.searchsorted(t, now - 24, side="left")
    y = v[start:]
    x = t[start:].astype(float) - now
    ok = np.isfinite(y)
    if ok.sum() < 8 or np.ptp(x[ok]) < 8:
        return np.nan
    x = x[ok]
    y = y[ok]
    return float(np.sum((x - x.mean()) * (y - y.mean())) / np.sum((x - x.mean()) ** 2))


def drift_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Return features in original row order using current and prior arrivals."""
    required = {"row_id", "station_id", "time", "available_at", "temp_c", "dewpoint_c"}
    missing = required - set(frame)
    if missing:
        raise ValueError(f"Missing fields: {sorted(missing)}")
    if frame.row_id.isna().any() or frame.row_id.duplicated().any():
        raise ValueError("row_id must be unique and present")
    x = frame.copy()
    x["time"] = pd.to_datetime(x.time, utc=True)
    x["available_at"] = pd.to_datetime(x.available_at, utc=True)
    if x[["time", "available_at"]].isna().any().any():
        raise ValueError("Invalid timestamps")
    if (x.available_at < x.time).any():
        raise ValueError("An observation cannot arrive before it was made")
    if "neighbor_residual" not in x:
        x["neighbor_residual"] = np.nan
    x = x.sort_values(["station_id", "time", "row_id"], kind="stable")
    records = []
    for _, station in x.groupby("station_id", sort=False):
        times = station.time.astype("int64").to_numpy() // 3_600_000_000_000
        arrival = station.available_at.astype("int64").to_numpy() // 3_600_000_000_000
        temp = station.temp_c.to_numpy(float)
        dew = station.dewpoint_c.to_numpy(float)
        spread = temp - dew
        neighbor = station.neighbor_residual.to_numpy(float)
        for i, row in enumerate(station.itertuples(index=False)):
            now = int(times[i])
            # Earlier records arriving after this decision are ineligible.
            eligible = arrival[:i + 1] <= arrival[i]
            t = times[:i + 1]
            s = np.where(eligible, spread[:i + 1], np.nan)
            n = np.where(eligible, neighbor[:i + 1], np.nan)
            tm = np.where(eligible, temp[:i + 1], np.nan)
            dw = np.where(eligible, dew[:i + 1], np.nan)
            old_s = _window(t, s, now, 24, 96)
            recent_s = _window(t, s, now, 0, 12)
            old_n = _window(t, n, now, 24, 96)
            recent_n = _window(t, n, now, 0, 12)
            base_s = _median(old_s, minimum=24)
            base_n = _median(old_n, minimum=24)
            latest_s = _median(recent_s, minimum=4)
            latest_n = _median(recent_n, minimum=4)
            s24 = _window(t, s, now, 0, 24)
            finite = s24[np.isfinite(s24)]
            steps = np.diff(finite)
            positive = int(np.sum(steps > 0))
            negative = int(np.sum(steps < 0))
            record = {
                "row_id": row.row_id,
                "spread_offset_96h": spread[i] - base_s,
                "spread_recent_offset_96h": latest_s - base_s,
                "spread_slope_24h": _slope(t, s, now),
                "spread_delta_6h": spread[i] - _last(t, s, now, 6),
                "spread_delta_12h": spread[i] - _last(t, s, now, 12),
                "spread_delta_24h": spread[i] - _last(t, s, now, 24),
                "spread_step_consistency_24h": abs(positive - negative) / max(1, positive + negative),
                "spread_support_96h": int(np.isfinite(old_s).sum()),
                "neighbor_offset_96h": neighbor[i] - base_n,
                "neighbor_recent_offset_96h": latest_n - base_n,
                "neighbor_slope_24h": _slope(t, n, now),
                "neighbor_support_96h": int(np.isfinite(old_n).sum()),
                "neighbor_available": int(np.isfinite(neighbor[i])),
                "temp_delta_6h": temp[i] - _last(t, tm, now, 6),
                "temp_delta_24h": temp[i] - _last(t, tm, now, 24),
                "dew_delta_6h": dew[i] - _last(t, dw, now, 6),
                "hour_sin": np.sin(2 * np.pi * row.time.hour / 24),
                "hour_cos": np.cos(2 * np.pi * row.time.hour / 24),
            }
            records.append(record)
    out = pd.DataFrame(records).set_index("row_id", drop=False).loc[frame.row_id].reset_index(drop=True)
    return out
