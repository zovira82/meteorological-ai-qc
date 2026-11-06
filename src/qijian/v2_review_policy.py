"""QX-03: causal quota dispatch and append-only, versioned evidence receipts."""
from datetime import datetime, UTC
from hashlib import sha256
import json
import sqlite3
import numpy as np
import pandas as pd
from .paths import project_path

LANES = {"hard": "⛔ 硬约束异常", "review": "◇ 疑似需复核", "candidate": "◉ 保留候选 · 待核验", "retain": "✓ 保留观测"}
DECISIONS = ("保留原值", "疑似设备故障", "极端候选待核验", "证据不足待补充")


def triage(frame):
    out = frame.copy(deep=True)
    out["lane"] = np.select([out.hard_violation, out.flagged, out.candidate_v2], ["hard", "review", "candidate"], default="retain")
    out["lane_label"] = out.lane.map(LANES)
    out["risk"] = np.maximum(out.model_probability, np.maximum(out.stuck_score, out.drift_score))
    out["priority"] = out.risk * (1 - .35 * out.support_index) + .08 * out.neighbor_freshness
    out.loc[out.lane == "hard", "priority"] = 2 + out.loc[out.lane == "hard", "risk"]
    return out


def dispatch(frame, budget_per_day=3, *, policy="tiered"):
    """Same causal slots/eligible rows for FIFO, score and tiered policies.

    At each fixed UTC slot only rows already available, no older than 24h are
    ranked. One task/slot, no borrowing from future slots. Hard overflow is kept.
    Tiered uses station/type cooldown, without injected event identifiers.
    """
    if not isinstance(budget_per_day, int) or not 1 <= budget_per_day <= 24:
        raise ValueError("Daily budget must be an integer in 1..24")
    if policy not in {"binary_fifo", "score", "tiered"}:
        raise ValueError("Unknown dispatch policy")
    eligible = frame[frame.lane.isin(["hard", "review", "candidate"])].copy()
    if eligible.empty:
        return pd.DataFrame(columns=list(frame.columns) + ["review_at", "queue_policy", "budget_per_day", "hard_pending_at_dispatch"])
    chosen, reviewed, last = [], set(), {}
    slots = np.ceil(np.arange(1, budget_per_day + 1) * 24 / budget_per_day).astype(int) - 1
    start = frame.available_at.min().floor("D")
    end = frame.available_at.max().ceil("D")
    for day in pd.date_range(start, end, freq="D"):
        for hour in slots:
            cutoff = day + pd.Timedelta(hours=int(hour), minutes=59, seconds=59)
            pool = eligible[(eligible.available_at <= cutoff) & (eligible.available_at > cutoff - pd.Timedelta(hours=24)) & ~eligible.row_id.isin(reviewed)].copy()
            if pool.empty:
                continue
            hard_pending = int((pool.lane == "hard").sum())
            if policy == "binary_fifo":
                pool = pool.sort_values(["available_at", "row_id"], kind="stable")
            elif policy == "score":
                pool = pool.sort_values(["risk", "available_at", "row_id"], ascending=[False, True, True], kind="stable")
            else:
                pool["cooldown"] = [int((str(s), str(t)) in last and cutoff - last[(str(s), str(t))] < pd.Timedelta(hours=18)) for s, t in zip(pool.station_id, pool.suspected_type)]
                pool["hard_order"] = (pool.lane != "hard").astype(int)
                pool = pool.sort_values(["hard_order", "cooldown", "priority", "available_at", "row_id"], ascending=[True, True, False, True, True], kind="stable")
            r = pool.iloc[0].to_dict()
            reviewed.add(r["row_id"])
            last[(str(r["station_id"]), str(r["suspected_type"]))] = cutoff
            r.update(review_at=cutoff, queue_policy=policy, budget_per_day=budget_per_day, hard_pending_at_dispatch=max(0, hard_pending - int(r["lane"] == "hard")))
            for c in ["cooldown", "hard_order"]:
                r.pop(c, None)
            chosen.append(r)
    return pd.DataFrame(chosen)


def receipt(row, *, reviewer, decision, note, versions, test_only=False):
    if decision not in DECISIONS or not reviewer.strip() or not note.strip():
        raise ValueError("Reviewer, decision and evidence note are required")
    if len(reviewer) > 100 or len(note) > 2000:
        raise ValueError("Review text too long")
    required = {"model_sha256", "data_sha256", "rules_sha256", "config_sha256"}
    if not required.issubset(versions) or any(len(versions[k]) != 64 or any(c not in "0123456789abcdef" for c in versions[k]) for k in required):
        raise ValueError("Four SHA256 version identifiers required")
    def finite(v):
        return float(v) if pd.notna(v) and np.isfinite(v) else None
    return dict(schema="qijian.evidence-receipt.v2", created_at_utc=datetime.now(UTC).isoformat(),
        row_id=str(row["row_id"]), station_id=str(row["station_id"]), observation_time=str(row["time"]), decision_at=str(row["available_at"]),
        reviewer=reviewer.strip(), decision=decision, note=note.strip(), test_only=bool(test_only), versions=versions,
        source_temperature_c=finite(row.get("source_temp_c", row["temp_c"])), assessed_temperature_c=finite(row["temp_c"]),
        lane=str(row["lane"]), suspected_type=str(row["suspected_type"]),
        evidence={k: finite(row[k]) for k in ["model_probability", "support_index", "neighbor_freshness", "resolution_c", "run_hours", "stuck_score", "drift_score", "residual_slope_c_per_hour"]},
        neighbor_evidence=row.get("neighbor_evidence_v2", []),
        data_mode=str(row.get("data_mode", "NOAA真实历史背景；极端和设备真值未核验")),
        original_mutated=False, receipt_meaning="Human statement or explicitly marked software test, not independent verification of device/weather truth")


def append_receipt(entry, *, path="data/reviews/v2_receipts.sqlite3"):
    target = project_path(path, mkdir=True)
    if not target.is_relative_to(project_path("data/reviews")):
        raise ValueError("Receipts must stay in project data/reviews")
    with sqlite3.connect(target) as db:
        db.execute("CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY, payload TEXT NOT NULL, digest TEXT UNIQUE NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT digest FROM receipts ORDER BY id DESC LIMIT 1").fetchone()
        enriched = {**entry, "previous_receipt_sha256": previous[0] if previous else "0" * 64}
        payload = json.dumps(enriched, ensure_ascii=False, sort_keys=True, allow_nan=False)
        digest = sha256(payload.encode()).hexdigest()
        db.execute("INSERT INTO receipts(payload,digest) VALUES (?,?)", (payload, digest))
        db.commit()
    return {**enriched, "receipt_sha256": digest}


def read_receipts(*, path="data/reviews/v2_receipts.sqlite3"):
    target = project_path(path)
    if not target.is_relative_to(project_path("data/reviews")):
        raise ValueError("Receipt path outside project review directory")
    if not target.exists():
        return []
    out, previous = [], "0" * 64
    with sqlite3.connect(target) as db:
        for payload, digest in db.execute("SELECT payload,digest FROM receipts ORDER BY id"):
            item = json.loads(payload)
            if sha256(payload.encode()).hexdigest() != digest or item["previous_receipt_sha256"] != previous:
                raise ValueError("Receipt chain integrity failed")
            previous = digest
            out.append({**item, "receipt_sha256": digest})
    return out
