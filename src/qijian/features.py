"""Causal history and neighbors; labels/source QC are never model features."""

import numpy as np
import pandas as pd

from .config import QCConfig
from .schema import VALUES

BASE_FEATURES = VALUES + ["temp_rate", "temp_history_delta", "temp_history_std", "flat_hours",
                         "history_count", "dewpoint_excess", "missing_count"]
NEIGHBOR_FEATURES = ["neighbor_count", "temp_neighbor_delta", "neighbor_temp_spread"]
EVENT_FEATURES = ["extreme_candidate", "extreme_supported", "extreme_persistence_hours"]


def haversine(lat1, lon1, lat2, lon2) -> float:
    a, b, c, d = np.radians([lat1, lon1, lat2, lon2])
    x = np.sin((c-a)/2)**2 + np.cos(a)*np.cos(c)*np.sin((d-b)/2)**2
    return float(6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(x, 0, 1))))


def is_extreme(row, cfg: QCConfig) -> bool:
    return bool(row.temp_c >= cfg.heat_c or row.temp_c <= cfg.cold_c
                or row.wind_ms >= cfg.extreme_wind_ms or row.precip_mm >= cfg.extreme_precip_mm)


def build_features(frame: pd.DataFrame, cfg: QCConfig) -> pd.DataFrame:
    records = []
    groups = {s: g.sort_values("time") for s, g in frame.groupby("station_id", sort=True)}
    times = {s: g.time.astype("int64").to_numpy() for s, g in groups.items()}
    stations = {s: g.iloc[0] for s, g in groups.items()}
    nearby = {}
    for s, a in stations.items():
        nearby[s] = []
        for other, b in stations.items():
            if other == s or pd.isna(a["latitude"]) or pd.isna(b["latitude"]):
                continue
            if pd.isna(a["longitude"]) or pd.isna(b["longitude"]):
                continue
            if pd.isna(a.elevation_m) or pd.isna(b.elevation_m):
                continue
            distance = haversine(a.latitude, a.longitude, b.latitude, b.longitude)
            if distance <= cfg.neighbor_radius_km and abs(a.elevation_m-b.elevation_m) <= cfg.neighbor_elevation_m:
                nearby[s].append((other, distance))
    for row in frame.itertuples(index=False):
        own = groups[row.station_id]
        end = np.searchsorted(times[row.station_id], row.time.value, side="left")
        start = np.searchsorted(times[row.station_id],
                                (row.time - pd.Timedelta(hours=cfg.history_hours)).value)
        past = own.iloc[start:end]
        past = past[past.available_at <= row.available_at]
        temp_past = past[past.temp_c.notna()]
        f = {c: getattr(row, c) for c in VALUES}
        f.update(row_id=row.row_id, temp_rate=np.nan, temp_history_delta=np.nan,
                 temp_history_std=np.nan, flat_hours=0.0, history_count=len(temp_past),
                 dewpoint_excess=row.dewpoint_c-row.temp_c,
                 missing_count=sum(pd.isna(getattr(row, c)) for c in VALUES))
        if len(temp_past):
            prev = temp_past.iloc[-1]
            gap = (row.time-prev.time).total_seconds()/3600
            if gap <= cfg.max_gap_hours:
                f["temp_rate"] = (row.temp_c-prev.temp_c)/gap
                f["temp_history_delta"] = row.temp_c-float(temp_past.temp_c.median())
                f["temp_history_std"] = float(temp_past.temp_c.std(ddof=0))
        # Continuous past run; missing temperature or a large sampling gap breaks evidence.
        last_time = row.time
        run_start = row.time
        extreme_start = row.time
        flat_open = pd.notna(row.temp_c)
        extreme_open = is_extreme(row, cfg)
        for prev in reversed(list(past.itertuples(index=False))):
            if (last_time-prev.time).total_seconds()/3600 > cfg.max_gap_hours:
                break
            if flat_open and pd.notna(prev.temp_c) and abs(prev.temp_c-row.temp_c) <= cfg.flat_tolerance_c:
                run_start = prev.time
            else:
                flat_open = False
            if extreme_open and is_extreme(prev, cfg):
                extreme_start = prev.time
            else:
                extreme_open = False
            last_time = prev.time
            if not flat_open and not extreme_open:
                break
        neighbors = []
        for other, distance in nearby[row.station_id]:
            g = groups[other]
            left = np.searchsorted(times[other],
                                   (row.time-pd.Timedelta(minutes=cfg.neighbor_age_minutes)).value)
            right = np.searchsorted(times[other], row.time.value, side="right")
            eligible = g.iloc[left:right]
            eligible = eligible[(eligible.available_at <= row.available_at) & eligible.temp_c.notna()]
            if len(eligible):
                n = eligible.iloc[-1]
                neighbors.append({"station_id": other, "distance_km": round(distance, 2),
                                  "time": n.time.isoformat(), "available_at": n.available_at.isoformat(),
                                  "temp_c": float(n.temp_c), "wind_ms": None if pd.isna(n.wind_ms) else float(n.wind_ms),
                                  "precip_mm": None if pd.isna(n.precip_mm) else float(n.precip_mm)})
        vals = [n["temp_c"] for n in neighbors]
        median = float(np.median(vals)) if vals else np.nan
        spread = float(np.ptp(vals)) if vals else np.nan
        corroborating = sum(
            (pd.notna(row.temp_c) and (row.temp_c >= cfg.heat_c or row.temp_c <= cfg.cold_c)
             and abs(n["temp_c"]-row.temp_c) <= cfg.temp_neighbor_c)
            or (row.wind_ms >= cfg.extreme_wind_ms and n["wind_ms"] is not None
                and n["wind_ms"] >= cfg.extreme_wind_ms * 0.8)
            or (row.precip_mm >= cfg.extreme_precip_mm and n["precip_mm"] is not None
                and n["precip_mm"] >= cfg.extreme_precip_mm * 0.7)
            for n in neighbors)
        f.update(flat_hours=(row.time-run_start).total_seconds()/3600,
                 neighbor_count=len(vals), neighbor_temp_c=median,
                 temp_neighbor_delta=row.temp_c-median, neighbor_temp_spread=spread,
                 neighbor_evidence=neighbors, extreme_candidate=int(is_extreme(row, cfg)),
                 extreme_supported=int(is_extreme(row, cfg) and corroborating >= cfg.min_neighbors),
                 extreme_persistence_hours=(row.time-extreme_start).total_seconds()/3600)
        records.append(f)
    return pd.DataFrame(records).set_index("row_id", drop=False)


def feature_columns(*, neighbors=True, cross=True, events=True) -> list[str]:
    cols = list(BASE_FEATURES)
    if not cross:
        cols = [c for c in cols if c not in {"dewpoint_c", "wind_ms", "pressure_hpa", "precip_mm",
                                            "dewpoint_excess", "missing_count"}]
    if neighbors:
        cols += NEIGHBOR_FEATURES
    if events:
        cols += EVENT_FEATURES
    return cols

