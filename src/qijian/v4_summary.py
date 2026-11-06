"""V4 read-only presentation aggregates from frozen experiment results.

No model inference, threshold modification, label modification, or file writes.
The function serves the Streamlit competition overview and independent tests.
"""
from __future__ import annotations

from typing import Any


def summarize_v2(metrics: dict[str, Any], partition: str = "holdout", budget: int = 3) -> dict[str, Any]:
    if partition not in metrics["point_and_event_metrics"]:
        raise ValueError(f"Unknown experiment partition: {partition}")
    point = metrics["point_and_event_metrics"][partition]
    full = point["full"]
    rules = point["rules"]
    without = point["without_qx01"]
    budget_rows = [
        row for row in metrics["budget_metrics"]
        if row["partition"] == partition and row["budget_per_day"] == budget
    ]
    policies = {row["policy"]: row for row in budget_rows}
    required = {"score", "tiered"}
    if not required.issubset(policies):
        # Diagnostic partition has no queue experiment; don't fabricate figures.
        budget_result = None
    else:
        score, tiered = policies["score"], policies["tiered"]
        budget_result = {
            "budget": budget,
            "score": score,
            "tiered": tiered,
            "extra_events": int(tiered["covered_events"] - score["covered_events"]),
            "coverage_delta_pp": 100 * (tiered["event_coverage"] - score["event_coverage"]),
            "equal_completed_reviews": int(score["reviews"]) == int(tiered["reviews"]),
        }
    return {
        "partition": partition,
        "full": full,
        "rules": rules,
        "without_qx01": without,
        "budget": budget_result,
        "verified_extreme_retention": metrics.get("verified_extreme_retention"),
        "injected_event_total": int(full["event_total"]),
        "full_point_recall": float(full["recall"]),
        "full_proxy_flag_rate": float(full["uninjected_proxy_flag_rate"]),
        "full_event_detected": int(full["event_detected"]),
    }
