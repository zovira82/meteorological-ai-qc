"""Lightweight baselines and supervised simulated fault classifier."""

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from .config import QCConfig
from .features import feature_columns


@dataclass
class FaultModel:
    estimator: Pipeline
    columns: list[str]
    threshold: float = 0.5
    policy: str = "union"
    extreme_threshold: float = 1.0

    def predict(self, features):
        p = self.estimator.predict_proba(features[self.columns])
        classes = self.estimator.named_steps["forest"].classes_
        normal_pos = np.where(classes == "normal")[0]
        fault_probability = 1-p[:, normal_pos[0]] if len(normal_pos) else np.ones(len(p))
        faulty = np.where(classes != "normal")[0]
        types = classes[faulty[np.argmax(p[:, faulty], axis=1)]]
        return fault_probability, types


def train_classifier(features, labels, cfg: QCConfig, *, neighbors=True, cross=True, events=True):
    cols = feature_columns(neighbors=neighbors, cross=cross, events=events)
    if not {"normal", "spike", "drift", "stuck", "unit"}.issubset(set(labels)):
        raise ValueError("训练数据必须包含正常样本和四种模拟故障；当前注入样本不足")
    estimator = Pipeline([
        ("impute", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
        ("forest", RandomForestClassifier(n_estimators=cfg.trees, max_depth=10,
                                          min_samples_leaf=2, class_weight="balanced_subsample",
                                          n_jobs=1, random_state=cfg.seed)),
    ])
    estimator.fit(features[cols], np.asarray(labels))
    return FaultModel(estimator, cols)


def train_isolation(features, cfg):
    cols = feature_columns(neighbors=False, cross=True, events=False)
    model = Pipeline([
        ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("forest", IsolationForest(n_estimators=cfg.trees, contamination=cfg.contamination,
                                    n_jobs=1, random_state=cfg.seed)),
    ])
    model.fit(features[cols])
    return model, cols


def choose_threshold(probabilities, labels, base_flags, *, normal_fpr_limit=0.05):
    """Select ONLY on validation, maximize F1 under a declared normal false-positive budget."""
    actual = np.asarray(labels) != "normal"
    normal = ~actual
    if not actual.any() or not normal.any():
        raise ValueError("验证集需要正常和故障样本")
    candidates = []
    for threshold in np.linspace(.05, 1, 40):
        pred = np.asarray(base_flags) | (np.asarray(probabilities) >= threshold)
        tp, fp, fn = np.sum(pred & actual), np.sum(pred & normal), np.sum(~pred & actual)
        f1 = float(2*tp/(2*tp+fp+fn)) if 2*tp+fp+fn else 0.0
        fpr = float(fp/normal.sum())
        candidates.append((fpr <= normal_fpr_limit, f1, -fpr, float(threshold)))
    feasible = [c for c in candidates if c[0]]
    if feasible:
        selected = max(feasible, key=lambda x: (x[1], x[3]))
    else:
        selected = max(candidates, key=lambda x: (x[2], x[1], x[3]))
    return selected[3], {"budget_met": bool(selected[0]), "validation_f1": selected[1],
                          "validation_normal_fpr": -selected[2], "normal_fpr_limit": normal_fpr_limit}


def gated_flags(probabilities, hard_flags, extreme_supported, threshold, extreme_threshold):
    """Soft rule evidence does not force flags; coherent extremes use a higher threshold."""
    p = np.asarray(probabilities, dtype=float)
    hard = np.asarray(hard_flags, dtype=bool)
    supported = np.asarray(extreme_supported, dtype=bool)
    if not (p.shape == hard.shape == supported.shape) or not np.isfinite(p).all() or not ((p >= 0) & (p <= 1)).all():
        raise ValueError("Invalid gated-fusion inputs")
    if not 0 <= threshold <= extreme_threshold <= 1:
        raise ValueError("Thresholds must be ordered in [0,1]")
    return hard | (p >= np.where(supported, extreme_threshold, threshold))


def choose_gated_threshold(probabilities, labels, hard_flags, extreme_supported, *, normal_fpr_limit=0.05):
    actual = np.asarray(labels) != "normal"
    normal = ~actual
    if not actual.any() or not normal.any():
        raise ValueError("Validation needs both classes")
    candidates = []
    for threshold in np.linspace(.05, 1, 40):
        for extreme in (max(float(threshold), .8), max(float(threshold), .9), max(float(threshold), .95), 1.):
            pred = gated_flags(probabilities, hard_flags, extreme_supported, float(threshold), extreme)
            tp, fp, fn = int(np.sum(pred & actual)), int(np.sum(pred & normal)), int(np.sum(~pred & actual))
            f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.
            fpr = fp/int(normal.sum())
            candidates.append((fpr <= normal_fpr_limit, f1, -fpr, float(threshold), extreme))
    feasible = [c for c in candidates if c[0]]
    selected = max(feasible, key=lambda x:(x[1], x[3], x[4])) if feasible else max(candidates, key=lambda x:(x[2], x[1], x[3], x[4]))
    return selected[3], selected[4], {"budget_met": bool(selected[0]), "validation_f1": float(selected[1]), "validation_normal_fpr": float(-selected[2]), "normal_fpr_limit": normal_fpr_limit, "policy": "hard_physics_plus_gated_model"}

