"""Causal features and optional candidate model for quantized temperature drift."""

from hashlib import sha256
import json

import joblib
import numpy as np
import pandas as pd

from .paths import project_path
from .v2_event_support import evidence_features
from .v5_drift_detector import candidate_evidence


FEATURE_COLUMNS = [
    "score_ewma_v5", "score_cusum_v5", "score_trend_v5", "offset_z_v5",
    "theil_sen_slope_cph_v5", "trend_alignment_v5", "recent_support_v5",
    "baseline_sigma_c_v5", "neighbor_count_v2", "neighbor_freshness",
    "neighbor_residual",
]


def candidate_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Use current and already arrived observations; outcome fields are ignored."""
    required = {"row_id", "station_id", "time", "available_at"}
    missing = required - set(frame)
    if missing:
        raise ValueError(f"Missing fields: {sorted(missing)}")
    context = {"neighbor_residual", "neighbor_count_v2", "neighbor_freshness"}
    if context.issubset(frame):
        x = frame[["row_id", "station_id", "time", "available_at", *sorted(context)]].copy()
    else:
        evidence = evidence_features(frame)
        x = frame[["row_id", "station_id", "time", "available_at"]].merge(
            evidence[["row_id", *sorted(context)]].reset_index(drop=True),
            on="row_id", validate="one_to_one", sort=False,
        )
    x = x.reset_index(drop=True)
    v5 = candidate_evidence(x)
    if not x.row_id.equals(v5.row_id):
        raise ValueError("Candidate evidence order mismatch")
    return pd.concat([x, v5.drop(columns="row_id")], axis=1)


def load_candidate(path="models/v95_candidate/candidate.joblib"):
    target = project_path(path)
    if not target.is_relative_to(project_path("models/v95_candidate")):
        raise ValueError("Candidate must reside in its project model directory")
    manifest = json.loads(target.with_suffix(".json").read_text(encoding="utf-8"))
    if sha256(target.read_bytes()).hexdigest() != manifest["model_sha256"]:
        raise ValueError("Candidate model digest mismatch")
    import sklearn
    if sklearn.__version__ != manifest["sklearn_version"]:
        raise RuntimeError("Candidate model requires its saved scikit-learn version")
    bundle = joblib.load(target)
    if bundle["features"] != FEATURE_COLUMNS or not 0 < bundle["threshold"] < 1:
        raise ValueError("Candidate feature contract mismatch")
    return bundle, manifest


def predict_candidate(frame: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    features = candidate_features(frame)
    if bundle["features"] != FEATURE_COLUMNS:
        raise ValueError("Candidate feature contract mismatch")
    score = bundle["classifier"].predict_proba(features[FEATURE_COLUMNS])[:, 1]
    if not np.isfinite(score).all():
        raise ValueError("Non-finite candidate score")
    return pd.DataFrame({"row_id": features.row_id.to_numpy(),
                         "v95_drift_score": score,
                         "v95_drift_candidate": score >= bundle["threshold"]})
