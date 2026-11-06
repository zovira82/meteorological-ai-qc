"""V5 candidate QX-02 evidence: causal, past-only station-normalized residual drift.

IMPORTANT: this module does not certify a real sensor fault and does not alter
any observation.  Its scores are development evidence, not calibrated probabilities.
Evaluation/threshold selection is implemented separately and never inside here.
"""
from __future__ import annotations

from collections import deque
import numpy as np
import pandas as pd


def _theil_sen_hourly(values: np.ndarray, hours: np.ndarray) -> float:
    """Median pairwise historical slopes; already restricted to a trailing window."""
    if len(values) < 5 or np.ptp(hours) < 4:
        return 0.
    delta_h = hours[None, :] - hours[:, None]
    mask = delta_h > 0.01
    delta_v = values[None, :] - values[:, None]
    return float(np.median((delta_v / np.where(mask, delta_h, 1))[mask]))


def candidate_evidence(frame: pd.DataFrame) -> pd.DataFrame:
    """Compute per-observation evidence using only information available by that time.

    Expects precomputed *causal* V2 neighbor residuals; this preserves the
    original QX-01 neighbor matching logic and never rereads labeled outcomes.
    No label/injection_event/flagged columns are referenced by this function.
    A missing or stale neighbor suppresses spatial inference, not interpreted
    as 'normal'.  Invalid arrivals in the future are not silently accepted.
    """
    mandatory = {'row_id', 'station_id', 'time', 'available_at', 'neighbor_residual',
                 'neighbor_count_v2'}
    missing = mandatory - set(frame)
    if missing:
        raise ValueError(f'V5 missing input fields: {sorted(missing)}')
    if frame.row_id.isna().any() or frame.row_id.duplicated().any():
        raise ValueError('row_id must be non-null and unique')
    x = frame[list(mandatory) + (['neighbor_freshness'] if 'neighbor_freshness' in frame else [])].copy()
    x['time'] = pd.to_datetime(x.time, utc=True)
    x['available_at'] = pd.to_datetime(x.available_at, utc=True)
    if x.time.isna().any() or x.available_at.isna().any():
        raise ValueError('time / available_at cannot be null')
    x = x.sort_values(['station_id', 'time', 'row_id'], kind='stable')
    result = []
    for _, station in x.groupby('station_id', sort=True):
        hist = deque()  # (observation_time, arrival_time, residual)
        ewma = 0.
        pos = neg = 0.
        last_active = None
        last_arrival = None
        for r in station.itertuples(index=False):
            t = pd.Timestamp(r.time)
            a = pd.Timestamp(r.available_at)
            residual = float(r.neighbor_residual) if pd.notna(r.neighbor_residual) else np.nan
            neighbor_n = int(r.neighbor_count_v2) if pd.notna(r.neighbor_count_v2) else 0
            freshness = float(getattr(r, 'neighbor_freshness', 1.))
            while hist and (t - hist[0][0]).total_seconds() > 72 * 3600:
                hist.popleft()
            # A future arrival is not eligible even if observation timestamp is earlier.
            past = [(ht, hv) for ht, ha, hv in hist if ht < t and ha <= a and ha >= ht
                    and np.isfinite(hv)]
            older = np.array([v for ht, v in past if 6 <= (t-ht).total_seconds()/3600 <= 72], float)
            window = [(ht, v) for ht,v in past if 0 < (t-ht).total_seconds()/3600 <= 18]
            n_support = len(older)
            n_recent = len(window)
            base = float(np.median(older)) if n_support >= 8 else np.nan
            mad = float(np.median(np.abs(older-base))) if np.isfinite(base) else np.nan
            # Set a noise floor to prevent 0.1-degree rounding from exploding scores.
            sigma = max(1.0, 1.4826*mad) if np.isfinite(mad) else np.nan
            usable = bool(neighbor_n >= 1 and freshness >= .15 and np.isfinite(residual)
                          and np.isfinite(sigma) and a >= t)
            gap = (t - last_active).total_seconds()/3600 if last_active is not None else np.inf
            if gap > 3 or gap <= 0 or (last_arrival is not None and a < last_arrival):
                ewma = pos = neg = 0.
            offset = float((residual-base)/sigma) if usable else 0.
            if usable:
                z = float(np.clip(offset, -5, 5))
                # Candidate directions are predetermined, threshold tuning is done in a separate file.
                ewma = .80 * ewma + .20 * z
                pos = max(0., .92 * pos + z - .55)
                neg = max(0., .92 * neg - z - .55)
                last_active = t
            else:
                ewma = pos = neg = 0.
                last_active = None
            if usable and n_recent >= 4:
                recent = window + [(t, residual)]
                time_h = np.array([(ht - t).total_seconds()/3600 for ht, _ in recent], float)
                values = np.array([v for _, v in recent], float)
                slope = _theil_sen_hourly(values, time_h)
                # Require temporal evidence; sign consistency is deliberately soft
                # so quantized observations are not discarded completely.
                steps = np.diff(values)
                nonzero = steps[np.abs(steps) >= .05]
                aligned = float(np.mean(np.sign(nonzero) == np.sign(slope))) if len(nonzero) else 0.
            else:
                slope = aligned = 0.
            persistent = min(1., max(0., (n_recent-3)/8))
            trend_score = (abs(slope)/.12) * max(0., aligned) * persistent if usable else 0.
            # Three independent evidence lanes. Avoid any future-based normalization.
            ev = dict(row_id=r.row_id, baseline_support_v5=n_support, recent_support_v5=n_recent,
                      baseline_c_v5=base, baseline_sigma_c_v5=sigma,
                      offset_z_v5=offset if usable else np.nan,
                      theil_sen_slope_cph_v5=slope, trend_alignment_v5=aligned,
                      ewma_signed_v5=ewma,
                      cusum_positive_v5=pos, cusum_negative_v5=neg,
                      score_cusum_v5=max(pos, neg) if usable else 0.,
                      score_ewma_v5=abs(ewma) if usable else 0.,
                      score_trend_v5=trend_score if usable else 0.,
                      evidence_usable_v5=usable)
            result.append(ev)
            if np.isfinite(residual) and neighbor_n >= 1 and a >= t:
                hist.append((t, a, residual))
            last_arrival = a
    out = pd.DataFrame(result).set_index('row_id', drop=False).loc[frame.row_id].reset_index(drop=True)
    return out


def add_candidate_flag(frame: pd.DataFrame, evidence: pd.DataFrame, *, lane: str, threshold: float) -> pd.DataFrame:
    """Non-destructively attach a separately labeled *candidate* warning flag."""
    allowed = {'cusum': 'score_cusum_v5', 'ewma': 'score_ewma_v5', 'trend': 'score_trend_v5'}
    if lane not in allowed or threshold <= 0 or not np.isfinite(threshold):
        raise ValueError('Invalid candidate lane or threshold')
    if not frame.row_id.reset_index(drop=True).equals(evidence.row_id.reset_index(drop=True)):
        raise ValueError('frame/evidence order mismatch')
    out = frame.copy()
    out['v5_drift_candidate'] = evidence.evidence_usable_v5.to_numpy(bool) & (evidence[allowed[lane]].to_numpy(float) >= threshold)
    out['v5_combined_candidate'] = out.flag_full.to_numpy(bool) | out.v5_drift_candidate.to_numpy(bool)
    return out
