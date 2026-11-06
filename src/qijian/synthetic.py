"""Deterministic simulated weather and temperature faults. Never presented as NOAA data."""

import numpy as np
import pandas as pd

from .config import QCConfig
from .schema import normalize

FAULTS = ("spike", "drift", "stuck", "unit")


def demo_weather(seed=20261014, stations=12, hours=288) -> pd.DataFrame:
    if not 1 <= stations <= 20 or not 48 <= hours <= 720:
        raise ValueError("模拟数据限 1–20 站、48–720 小时")
    rng = np.random.default_rng(seed)
    times = pd.date_range("2024-07-01", periods=hours, freq="h", tz="UTC")
    t = np.arange(hours)
    # Three coherent regional heat events, one in each default chronological partition.
    heat = np.zeros(hours)
    event = np.full(hours, "", dtype=object)
    for k, center in enumerate((36, 132, 228)):
        bump = 17*np.maximum(0, 1-abs(t-center)/12)
        heat += bump
        event[bump > 0] = f"sim-heat-{k+1}"
    frames = []
    for i in range(stations):
        temp = 23+4*np.sin(2*np.pi*t/24)+heat+i*0.08+rng.normal(0, .18, hours)
        frames.append(pd.DataFrame({
            "station_id": f"SIM{i+1:03d}", "time": times, "available_at": times,
            "temp_c": temp, "dewpoint_c": temp-5-rng.uniform(0, 2, hours),
            "wind_ms": 3+np.sin(t/8)+rng.uniform(0, 1, hours),
            "pressure_hpa": 1011+3*np.sin(t/30)+rng.normal(0, .2, hours),
            "precip_mm": np.where((t % 48) < 3, rng.uniform(0, 4, hours), 0),
            "latitude": 31+(i//4)*.15, "longitude": 121+(i % 4)*.15,
            "elevation_m": 10+i*2, "event_id": event, "source_mode": "synthetic",
            "verified_extreme": temp >= 35,
        }))
    return normalize(pd.concat(frames, ignore_index=True))


def inject_faults(frame: pd.DataFrame, cfg: QCConfig, *, partition: str,
                  windows_per_station=4) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """Modify a copy; ledger is separate from features. No event is silently excluded from original data."""
    if not 1 <= windows_per_station <= 12:
        raise ValueError("每站注入窗口数必须为 1–12")
    injection_seed = cfg.seed + {"train": 0, "validation": 1, "test": 2}[partition]
    rng = np.random.default_rng(injection_seed)
    corrupt = frame.copy(deep=True)
    labels = pd.DataFrame({"row_id": frame.row_id, "fault_type": "normal", "fault_id": "",
                           "partition": partition}).set_index("row_id", drop=False)
    ledger = []
    for station, group in frame.groupby("station_id", sort=True):
        indexes = group.sort_values("time").index.to_numpy()
        occupied = set()
        for window in range(windows_per_station):
            kind = FAULTS[window % len(FAULTS)]
            length = 1 if kind == "spike" else int(rng.integers(8, 13))
            candidates = []
            for start in range(6, len(indexes)-length-1):
                selected = indexes[start:start+length]
                # Require complete temp/dewpoint and no hard physical failure in the original snippet.
                snippet = frame.loc[selected]
                good = (snippet.temp_c.between(-80, 55)
                        & snippet.dewpoint_c.between(-100, 55)
                        & (snippet.dewpoint_c <= snippet.temp_c+1)).all()
                regular = snippet.time.diff().dropna().dt.total_seconds().le(cfg.max_gap_hours*3600).all()
                # Preserve event samples for evaluation; exclusion is only from injection candidates.
                in_event = bool(snippet.get("event_id", pd.Series(dtype=str)).fillna("").ne("").any())
                padded = indexes[max(0, start-2):start+length+2]
                if good and regular and not in_event and not occupied.intersection(padded):
                    candidates.append(start)
            if not candidates:
                continue
            start = int(rng.choice(candidates))
            selected = indexes[start:start+length]
            original = frame.loc[selected, "temp_c"].to_numpy(copy=True)
            if kind == "spike":
                magnitude = float(rng.choice([-1, 1])*rng.uniform(10, 22))
                modified = original+magnitude
                params = {"offset_c": magnitude}
            elif kind == "drift":
                magnitude = float(rng.choice([-1, 1])*rng.uniform(8, 15))
                modified = original+np.linspace(0.5, magnitude, length)
                params = {"end_offset_c": magnitude, "ramp": "linear"}
            elif kind == "stuck":
                modified = np.full(length, original[0])
                params = {"stuck_value_c": float(original[0])}
            else:
                conversion = str(rng.choice(["C_to_F", "C_to_K"]))
                modified = original*1.8+32 if conversion == "C_to_F" else original+273.15
                params = {"conversion": conversion}
            fault_id = f"{partition}-{station}-{window}-{kind}"
            corrupt.loc[selected, "temp_c"] = modified
            ids = frame.loc[selected, "row_id"]
            labels.loc[ids, "fault_type"] = kind
            labels.loc[ids, "fault_id"] = fault_id
            occupied.update(indexes[max(0, start-2):start+length+2])
            ledger.append({"fault_id": fault_id, "type": kind, "station_id": station,
                           "partition": partition, "seed": injection_seed, "base_seed": cfg.seed,
                           "start_utc": frame.loc[selected[0], "time"].isoformat(),
                           "end_utc": frame.loc[selected[-1], "time"].isoformat(),
                           "row_ids": ids.tolist(), "original_temp_c": original.tolist(),
                           "injected_temp_c": modified.tolist(), "parameters": params})
    return corrupt, labels, ledger

