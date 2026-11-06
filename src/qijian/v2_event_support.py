"""QX-01: causal, freshness-weighted spatial support, never overrides hard physics."""
import numpy as np
import pandas as pd
from .features import haversine


def evidence_features(frame, *, history_hours=48, neighbor_age_minutes=90, use_timeliness=True):
    """Every history/neighbor observation must have arrived by this row's decision time.

    Support is an evidence index, not a probability of independently verified weather.
    No labels, source QC, full-period statistics or future samples are consulted.
    """
    groups = {s: g.sort_values("time").reset_index(drop=True) for s, g in frame.groupby("station_id")}
    ns = {s: g.time.astype("int64").to_numpy() for s, g in groups.items()}
    meta = {s: g.iloc[0] for s, g in groups.items()}
    near = {}
    for s, a in meta.items():
        near[s] = []
        for t, b in meta.items():
            if s == t or not np.isfinite([a.latitude, a.longitude, a.elevation_m, b.latitude, b.longitude, b.elevation_m]).all():
                continue
            d = haversine(a.latitude, a.longitude, b.latitude, b.longitude)
            if d <= 150 and abs(a.elevation_m - b.elevation_m) <= 400:
                near[s].append((t, d))
    records = []
    for row in frame.itertuples(index=False):
        g = groups[row.station_id]
        end = np.searchsorted(ns[row.station_id], row.time.value)
        start = np.searchsorted(ns[row.station_id], (row.time - pd.Timedelta(hours=history_hours)).value)
        past = g.iloc[start:end]
        past = past[(past.available_at <= row.available_at) & past.temp_c.notna()]
        neighbors = []
        for station, distance in near[row.station_id]:
            ng = groups[station]
            nend = np.searchsorted(ns[station], row.time.value, side="right")
            nstart = np.searchsorted(ns[station], (row.time - pd.Timedelta(minutes=neighbor_age_minutes)).value)
            eligible = ng.iloc[nstart:nend]
            eligible = eligible[(eligible.available_at <= row.available_at) & eligible.temp_c.notna()]
            if eligible.empty:
                continue
            n = eligible.iloc[-1]
            age = (row.time - n.time).total_seconds() / 60
            delay = (n.available_at - n.time).total_seconds() / 60
            weight = np.exp(-(age + delay) / 90) if use_timeliness else 1.0
            neighbors.append(dict(station_id=station, time=n.time.isoformat(), available_at=n.available_at.isoformat(), temp_c=float(n.temp_c), age_minutes=age, delay_minutes=delay, distance_km=round(distance, 2), weight=float(weight)))
        vals = [n["temp_c"] for n in neighbors]
        median = float(np.median(vals)) if vals else np.nan
        agreement = np.average([max(0, 1 - abs(row.temp_c - n["temp_c"]) / 8) for n in neighbors], weights=[n["weight"] for n in neighbors]) if vals and pd.notna(row.temp_c) else 0
        freshness = float(np.mean([n["weight"] for n in neighbors])) if vals else 0
        coverage = min(1, len(vals) / 2)
        persistence = 0.0
        t = row.time
        for p in reversed(list(past.itertuples(index=False))):
            if (t - p.time).total_seconds() > 3 * 3600 or abs(p.temp_c - row.temp_c) > 4:
                break
            persistence = (row.time - p.time).total_seconds() / 3600
            t = p.time
        # Single sparse neighbor cannot receive maximum support; no future persistence.
        support = float(np.clip(agreement * freshness * coverage * (0.6 + 0.4 * min(1, persistence / 3)), 0, 1))
        prev = past.iloc[-1] if len(past) else None
        gap = (row.time - prev.time).total_seconds() / 3600 if prev is not None else np.nan
        rate = (row.temp_c - prev.temp_c) / gap if prev is not None and 0 < gap <= 3 else np.nan
        extreme = bool(row.temp_c >= 35 or row.temp_c <= -15 or (np.isfinite(rate) and abs(rate) >= 4))
        records.append(dict(row_id=row.row_id, support_index=support, neighbor_freshness=freshness,
            neighbor_count_v2=len(vals), neighbor_temp_v2=median, neighbor_residual=row.temp_c - median,
            neighbor_evidence_v2=neighbors, persistence_hours_v2=persistence, candidate_v2=extreme,
            support_status="有支持待核验" if extreme and support >= .45 else ("支持不足待核验" if extreme else "常规观测")))
    return pd.DataFrame(records).set_index("row_id", drop=False)


def gate(probability, hard, evidence, threshold, protected_threshold):
    p = np.asarray(probability, dtype=float)
    h = np.asarray(hard, dtype=bool)
    if not 0 <= threshold <= protected_threshold <= 1 or not np.isfinite(p).all():
        raise ValueError("Invalid gate thresholds/probabilities")
    supported = evidence.candidate_v2.to_numpy(bool) & (evidence.support_index.to_numpy() >= .45)
    return h | (p >= np.where(supported, protected_threshold, threshold))
