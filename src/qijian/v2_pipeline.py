"""Persisted v2 inference with independent module ablations."""
from hashlib import sha256
import json
import joblib
import numpy as np
from .config import QCConfig
from .features import build_features
from .rules import check_rules
from .models import gated_flags
from .paths import project_path
from .v2_event_support import evidence_features, gate
from .v2_fault_detectors import typed_scores
from .v2_review_policy import triage


def components(frame):
    cfg = QCConfig(trees=120, seed=20261016)
    features = build_features(frame, cfg)
    rules = check_rules(features, cfg, preserve_extremes=False)
    evidence = evidence_features(frame)
    typed = typed_scores(frame, evidence)
    return features, rules, evidence, typed


def predict(frame, bundle, *, precomputed=None, include_ablations=True):
    features, rules, evidence, typed = precomputed if precomputed is not None else components(frame)
    probability, types = bundle["classifier"].predict(features)
    h = rules.hard_violation.to_numpy(bool)
    thresholds = bundle["thresholds"]
    original = gated_flags(probability, h, features.extreme_supported, thresholds["original"], thresholds["original_protected"])
    qx01 = gate(probability, h, evidence, thresholds["qx01"], thresholds["qx01_protected"])
    type_flag = (typed.stuck_score.to_numpy() >= thresholds["stuck"]) | (typed.drift_score.to_numpy() >= thresholds["drift"])
    variants = {"full": qx01 | type_flag}
    if include_ablations:
        without_time = evidence.copy()
        # Reconstruct support excluding only the causal freshness multiplier.
        without_time["support_index"] = np.divide(evidence.support_index, evidence.neighbor_freshness, out=np.zeros(len(evidence)), where=evidence.neighbor_freshness.to_numpy() > 0)
        no_precision = typed_scores(frame, evidence, precision=False)
        variants = dict(rules=rules.flagged.to_numpy(bool), original_gate=original, qx01=qx01,
            qx02_only=h | type_flag, full=variants["full"], without_qx01=original | type_flag,
            without_qx02=qx01,
            without_timeliness=gate(probability, h, without_time, thresholds["qx01"], thresholds["qx01_protected"]) | type_flag,
            without_precision=qx01 | (no_precision.stuck_score.to_numpy() >= thresholds["stuck"]) | (no_precision.drift_score.to_numpy() >= thresholds["drift"]))
    out = frame.copy(deep=True)
    out = out.merge(evidence.reset_index(drop=True), on="row_id", validate="one_to_one")
    out = out.merge(typed.reset_index(drop=True), on="row_id", validate="one_to_one")
    out["hard_violation"] = h
    out["rule_evidence"] = rules.evidence.to_list()
    out["model_probability"] = probability
    out["suspected_type"] = np.where(typed.stuck_score.to_numpy() >= thresholds["stuck"], "stuck", np.where(typed.drift_score.to_numpy() >= thresholds["drift"], "drift", types))
    out["flagged"] = variants["full"]
    for name, flags in variants.items():
        out[f"flag_{name}"] = flags
    return triage(out), variants


def load_bundle(path=None):
    pin = project_path('configs/web_model.json')
    pinned = json.loads(pin.read_text(encoding='utf-8')) if path is None and pin.exists() else None
    if pinned:
        path = pinned['bundle_path']
    if path is None:
        current = project_path("models/v2_innovation/continuous_four_station_20261029/bundle.joblib")
        complete = project_path("reports/continuous_four_station_20261029/evaluation.json")
        path = "models/v2_innovation/continuous_four_station_20261029/bundle.joblib" if current.exists() and complete.exists() else "models/v2_innovation/bundle.joblib"
    target = project_path(path)
    if not target.is_relative_to(project_path("models/v2_innovation")):
        raise ValueError("Only trusted project v2 model directory accepted")
    manifest = json.loads(target.with_suffix(".json").read_text(encoding="utf-8"))
    if sha256(target.read_bytes()).hexdigest() != manifest["model_sha256"]:
        raise ValueError("Frozen model digest mismatch")
    if pinned and manifest['model_sha256'] != pinned['model_sha256']:
        raise ValueError('WEB model version does not match the pinned configuration')
    return joblib.load(target), manifest
