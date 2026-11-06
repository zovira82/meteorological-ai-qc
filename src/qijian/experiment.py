import platform
from copy import deepcopy
from dataclasses import asdict

import numpy as np
import pandas as pd
import sklearn

from .config import QCConfig
from .evaluation import evaluate
from .features import build_features
from .models import choose_gated_threshold, choose_threshold, train_classifier, train_isolation
from .rules import check_rules, combine_model
from .schema import describe
from .split import temporal_split
from .synthetic import inject_faults


def run_experiment(frame, cfg: QCConfig, train_end, validation_end, *, embargo_hours=12,
                   observational=False, include_gated=False):
    assignments = temporal_split(frame, train_end, validation_end, embargo_hours=embargo_hours)
    modified = frame.copy(deep=True)
    labels_list, ledger = [], []
    for part in ("train", "validation", "test"):
        subset = frame[assignments == part]
        changed, labels, entries = inject_faults(subset, cfg, partition=part)
        modified.loc[subset.index, "temp_c"] = changed.temp_c
        labels_list.append(labels)
        ledger += entries
    labels = pd.concat(labels_list)
    # Excluded/embargo observations can be past context, but never training/evaluation labels.
    features = build_features(modified, cfg)
    ids = {p: frame.loc[assignments == p, "row_id"].tolist() for p in ("train", "validation", "test")}
    enhanced = check_rules(features, cfg)
    plain = check_rules(features, cfg, preserve_extremes=False, neighbors=False)
    isolation, cols = train_isolation(build_features(frame[assignments == "train"], cfg), cfg)
    isolation_pred = isolation.predict(features.loc[ids["test"], cols]) == -1
    pred = pd.DataFrame({"row_id": ids["test"], "flagged": isolation_pred,
                         "fault_type": np.where(isolation_pred, "unknown", "normal")}).set_index("row_id", drop=False)
    test_frame = modified.loc[assignments == "test"]
    extreme = None if observational else test_frame.get("verified_extreme")
    test_metrics = {"physical_rate_rules": evaluate(test_frame, labels, plain, extreme_verified=extreme),
                    "isolation_forest": evaluate(test_frame, labels, pred, extreme_verified=extreme),
                    "evidence_rules": evaluate(test_frame, labels, enhanced, extreme_verified=extreme)}
    variants = {"full": {}, "without_neighbors": {"neighbors": False, "events": False},
                "without_cross_variables": {"cross": False, "events": False},
                "without_event_features": {"events": False}}
    thresholds, models, full_prediction = {}, {}, None
    for name, options in variants.items():
        model = train_classifier(features.loc[ids["train"]], labels.loc[ids["train"], "fault_type"], cfg, **options)
        vp, _ = model.predict(features.loc[ids["validation"]])
        base = check_rules(features, cfg, preserve_extremes=False, neighbors=False,
                           cross=options.get("cross", True))
        # Use common physical/rate base for model comparisons; spatial/event information comes from model features.
        model.threshold, note = choose_threshold(vp, labels.loc[ids["validation"], "fault_type"],
                                                 base.loc[ids["validation"], "flagged"])
        tp, types = model.predict(features.loc[ids["test"]])
        prediction = combine_model(base.loc[ids["test"]], features.loc[ids["test"]], tp, model.threshold, types)
        test_metrics[name] = evaluate(test_frame, labels, prediction, extreme_verified=extreme)
        thresholds[name] = {"threshold": model.threshold, **note}
        models[name] = model
        if name == "full":
            full_prediction = prediction
    selected_model = models["full"]
    selected_prediction = full_prediction
    if include_gated:
        gated = deepcopy(models["full"])
        vp, _ = gated.predict(features.loc[ids["validation"]])
        gated.threshold, gated.extreme_threshold, note = choose_gated_threshold(
            vp, labels.loc[ids["validation"], "fault_type"], plain.loc[ids["validation"], "hard_violation"],
            features.loc[ids["validation"], "extreme_supported"])
        gated.policy = "gated"
        tp, types = gated.predict(features.loc[ids["test"]])
        gp = combine_model(plain.loc[ids["test"]], features.loc[ids["test"]], tp, gated.threshold, types,
                           policy="gated", extreme_threshold=gated.extreme_threshold)
        test_metrics["gated_fusion"] = evaluate(test_frame, labels, gp, extreme_verified=extreme)
        thresholds["gated_fusion"] = dict(threshold=gated.threshold, extreme_threshold=gated.extreme_threshold, **note)
        # Selection uses only validation F1 and validation budget, never test metrics.
        old = thresholds["full"]
        if note["budget_met"] and (not old["budget_met"] or note["validation_f1"] >= old["validation_f1"]):
            selected_model, selected_prediction = gated, gp
    truth = labels.loc[ids["test"], "fault_type"]
    wrong = (truth.ne("normal").to_numpy() != selected_prediction.flagged.to_numpy())
    failures = []
    for row in test_frame.loc[wrong].head(12).itertuples(index=False):
        failures.append({"row_id": row.row_id, "station_id": row.station_id, "time": row.time.isoformat(),
                         "truth": truth.loc[row.row_id],
                         "prediction": selected_prediction.loc[row.row_id, "fault_type"],
                         "flagged": bool(selected_prediction.loc[row.row_id, "flagged"])})
    result = {"mode": "历史观测片段注入故障（原始正常标签为代理、极端未核验）" if observational
              else "全合成天气与人工故障的模拟可行性测试",
              "config": asdict(cfg), "data": describe(frame),
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "pandas": pd.__version__, "scikit_learn": sklearn.__version__},
              "split": {"train_end": str(train_end), "validation_end": str(validation_end),
                        "embargo_hours": embargo_hours,
                        "counts": assignments.value_counts().to_dict()},
              "thresholds": thresholds, "test_metrics": test_metrics, "failures": failures,
              "real_extreme_verified": False, "selected_policy": getattr(selected_model, "policy", "union"),
              "caveats": ["训练负样本基于模拟正常或原始代理正常，无法替代真实设备标签",
                          "邻站一致性可能漏检区域共模故障，空间不一致可能误报局地强天气",
                          "无邻站消融同时关闭事件特征，避免通过事件一致性间接引入邻站",
                          "无跨变量消融同时关闭事件特征与跨变量规则；属于组合消融，不能单独归因",
                          "规则阈值为工程初值；尚未进行真实天气核验"]}
    return result, selected_model, ledger, selected_prediction, assignments

