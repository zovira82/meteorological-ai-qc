"""QX-02: resolution-aware stuck and causal residual-trend detectors."""
import numpy as np
import pandas as pd


def infer_resolution(values):
    """Causal empirical reporting step; never estimated from the evaluation future."""
    a = np.asarray(values, float)
    a = a[np.isfinite(a)]
    if len(a) < 6:
        return .1
    for step in [1., .5, .2]:
        if np.mean(np.abs(a / step - np.round(a / step)) < .01) >= .9:
            return step
    return .1


def typed_scores(frame, evidence, *, precision=True):
    x = frame.merge(evidence[["row_id", "neighbor_temp_v2", "neighbor_residual"]].reset_index(drop=True), on="row_id", validate="one_to_one")
    records = []
    for _, g in x.groupby("station_id"):
        g = g.sort_values("time").reset_index(drop=True)
        times = g.time.astype("int64").to_numpy()
        arrivals = g.available_at.astype("int64").to_numpy()
        temp = g.temp_c.to_numpy(float)
        neighbor = g.neighbor_temp_v2.to_numpy(float)
        residual = g.neighbor_residual.to_numpy(float)
        dewpoint = g.dewpoint_c.to_numpy(float)
        row_ids = g.row_id.to_numpy()
        hour_ns = pd.Timedelta(hours=1).value
        for i in range(len(g)):
            now = times[i]
            start = np.searchsorted(times, now - 48 * hour_ns)
            eligible = np.arange(start, i)[arrivals[start:i] <= arrivals[i]]
            q = infer_resolution(temp[eligible]) if precision else .1
            tol = q * .51 if precision else .05
            run_start = now
            last = now
            for j in eligible[::-1]:
                if (last - times[j]) > 3 * hour_ns or not np.isfinite(temp[j]) or abs(temp[j] - temp[i]) > tol:
                    break
                run_start = times[j]
                last = times[j]
            duration = (now - run_start) / hour_ns
            window = eligible[times[eligible] >= now - max(6, duration) * hour_ns]
            neigh = neighbor[window]
            neigh = neigh[np.isfinite(neigh)]
            neighbor_motion = float(np.ptp(np.append(neigh, neighbor[i]))) if len(neigh) and np.isfinite(neighbor[i]) else 0.
            dew = dewpoint[window]
            dew = dew[np.isfinite(dew)]
            cross_motion = float(np.ptp(np.append(dew, dewpoint[i]))) if len(dew) and np.isfinite(dewpoint[i]) else 0.
            pre = temp[eligible[times[eligible] < run_start]]
            pre = pre[np.isfinite(pre)]
            history_motion = float(np.std(pre, ddof=0)) if len(pre) >= 3 else 0.
            motion = max(neighbor_motion / max(1.5, 3 * q), cross_motion / max(2, 4 * q), history_motion / 2)
            stuck = float(np.clip(duration / (5 + 2 * q) * min(1, motion), 0, 1))
            recent = eligible[times[eligible] >= now - 12 * hour_ns]
            recent = np.append(recent, i)
            recent = recent[np.isfinite(residual[recent])]
            slope = change = consistency = 0.
            if len(recent) >= 5 and times[recent].max() - times[recent].min() >= 4 * hour_ns:
                hours = (times[recent] - now) / hour_ns
                recent_residual = residual[recent]
                fit = np.polyfit(hours, recent_residual, 1)
                slope = float(fit[0])
                fitted = np.polyval(fit, hours)
                variance = float(np.var(recent_residual))
                consistency = max(0, 1 - float(np.var(recent_residual - fitted)) / max(.01, variance))
                change = float(np.median(recent_residual[-3:]) - np.median(recent_residual[:3]))
            # Local spatial offsets are removed by a past-only median, no full-period fit.
            baseline_values = residual[eligible[times[eligible] < now - 6 * hour_ns]]
            baseline_values = baseline_values[np.isfinite(baseline_values)]
            baseline = float(np.median(baseline_values)) if len(baseline_values) >= 4 else 0.
            offset = abs(residual[i] - baseline) if np.isfinite(residual[i]) else 0.
            drift = float(np.clip(abs(slope) / .35 * consistency * min(1, abs(change) / 2) * min(1, offset / 2), 0, 1))
            records.append(dict(row_id=row_ids[i], resolution_c=q, run_hours=duration,
                neighbor_motion_c=neighbor_motion, cross_motion_c=cross_motion, history_motion_c=history_motion,
                stuck_score=stuck, drift_score=drift, residual_slope_c_per_hour=slope,
                residual_change_c=change, trend_consistency=consistency, causal_residual_baseline_c=baseline))
    return pd.DataFrame(records).set_index("row_id", drop=False).loc[frame.row_id]
