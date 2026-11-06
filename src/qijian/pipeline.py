import json
from dataclasses import asdict
from hashlib import sha256

import joblib

from .config import QCConfig
from .features import build_features
from .paths import project_path
from .review import dataset_digest
from .rules import check_rules, combine_model


def assess(frame, cfg: QCConfig, model=None):
    reserved = {"flagged", "fault_type", "status", "hard_violation", "rule_score", "evidence",
                "extreme_supported", "suggestion", "model_probability", "neighbor_count", "neighbor_temp_c",
                "neighbor_evidence", "temp_rate", "temp_neighbor_delta", "flat_hours", "extreme_candidate",
                "decision_at_utc", "qc_mode", "forecast_lead_hours", "dataset_sha256"}
    if reserved.intersection(frame.columns):
        raise ValueError(f"输入含质检输出保留字段，请使用原始观测列：{sorted(reserved.intersection(frame.columns))}")
    features = build_features(frame, cfg)
    if model is None:
        predictions = check_rules(features, cfg)
    else:
        rules = check_rules(features, cfg, preserve_extremes=False, neighbors=False)
        probabilities, types = model.predict(features)
        predictions = combine_model(rules, features, probabilities, model.threshold, types,
                                    policy=getattr(model, "policy", "union"),
                                    extreme_threshold=getattr(model, "extreme_threshold", 1.))
    summary = predictions.reset_index(drop=True).merge(
        features[["row_id", "neighbor_count", "neighbor_temp_c", "neighbor_evidence",
                  "temp_rate", "temp_neighbor_delta", "flat_hours", "extreme_candidate"]].reset_index(drop=True),
        on="row_id", validate="one_to_one")
    out = frame.merge(summary, on="row_id", validate="one_to_one", suffixes=("", "_qc"))
    out["decision_at_utc"] = out.available_at
    out["qc_mode"] = "规则与证据" if model is None else ("注入故障分类器＋分层证据融合" if getattr(model, "policy", "union") == "gated" else "模拟故障分类器＋物理与变化率规则")
    out["forecast_lead_hours"] = 0
    out["dataset_sha256"] = dataset_digest(frame)
    return out, features


def export_assessment(result, path):
    out = result.copy(deep=True)
    for col in ("evidence", "neighbor_evidence"):
        out[col] = out[col].map(lambda x: json.dumps(x, ensure_ascii=False, allow_nan=False))
    out.to_csv(project_path(path, mkdir=True), index=False, encoding="utf-8-sig")


def save_model(model, cfg, *, name="fault_model", metadata=None):
    if not name.replace("_", "").replace("-", "").isalnum():
        raise ValueError("模型名称只能包含字母、数字、下划线和短横线")
    path = project_path(f"models/{name}.joblib", mkdir=True)
    manifest_path = path.with_suffix(".json")
    if path.exists() or manifest_path.exists():
        raise FileExistsError("拒绝覆盖已有模型；请使用新的 --model-name")
    joblib.dump(model, path)
    manifest = {"model_sha256": sha256(path.read_bytes()).hexdigest(), "config": asdict(cfg),
                "model_file": path.name, "feature_columns": model.columns,
                "threshold": model.threshold, "policy": getattr(model, "policy", "union"),
                "extreme_threshold": getattr(model, "extreme_threshold", 1.),
                "training_scope": "artificially injected temperature faults",
                "metadata": metadata or {}}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_model(path, *, trusted=False):
    # joblib is a pickle format; only explicitly trusted project-local artifacts may be loaded.
    if not trusted:
        raise ValueError("模型仅限本项目自行生成的可信文件；CLI 加 --trust-model 后加载")
    path = project_path(path)
    if not path.is_relative_to(project_path("models")) or path.suffix != ".joblib":
        raise ValueError("只接受本项目 models 目录内的 .joblib 文件")
    manifest = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    if sha256(path.read_bytes()).hexdigest() != manifest["model_sha256"]:
        raise ValueError("模型 SHA256 与清单不一致")
    model = joblib.load(path)
    return model, QCConfig(**manifest["config"]), manifest

