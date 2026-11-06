import numpy as np

from .synthetic import FAULTS


def safe_div(a, b):
    return float(a/b) if b else None


def evaluate(frame, labels, predictions, *, extreme_verified=None):
    """Binary fault detection and exact type classification are reported separately."""
    labels = labels.loc[frame.row_id]
    predictions = predictions.loc[frame.row_id]
    truth = labels.fault_type.to_numpy()
    detected = predictions.flagged.to_numpy(dtype=bool)
    actual = truth != "normal"
    tp, fp, fn, tn = (int(x) for x in (np.sum(actual & detected), np.sum(~actual & detected),
                                       np.sum(actual & ~detected), np.sum(~actual & ~detected)))
    types = {}
    predicted_kind = predictions.fault_type.to_numpy()
    for kind in FAULTS:
        gt = truth == kind
        exact = (predicted_kind == kind) & detected
        types[kind] = {"support": int(gt.sum()), "detection_recall": safe_div(np.sum(gt & detected), gt.sum()),
                       "type_precision": safe_div(np.sum(gt & exact), exact.sum()),
                       "type_recall": safe_div(np.sum(gt & exact), gt.sum())}
    delays = []
    drift = labels[labels.fault_type == "drift"]
    lookup = frame.set_index("row_id")
    misses = 0
    for _, event in drift.groupby("fault_id"):
        hit = event.row_id[predictions.loc[event.row_id].flagged.to_numpy()]
        if len(hit):
            # Detection occurs at arrival, not the retrospective observation timestamp.
            delay = (lookup.loc[hit, "available_at"].min()-lookup.loc[event.row_id, "time"].min()).total_seconds()/3600
            delays.append(float(delay))
        else:
            misses += 1
    # Fault-injected rows are never counted as preserved true weather.
    extreme = np.zeros(len(frame), dtype=bool) if extreme_verified is None else np.asarray(extreme_verified, bool)
    extreme &= ~actual
    return {"samples": len(frame), "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
            "precision": safe_div(tp, tp+fp), "recall": safe_div(tp, tp+fn),
            "f1": safe_div(2*tp, 2*tp+fp+fn), "normal_fpr": safe_div(fp, fp+tn),
            "fault_types": types,
            "drift_delay": {"detected_events": len(delays), "missed_events": misses,
                            "median_hours_detected_only": float(np.median(delays)) if delays else None,
                            "individual_hours": delays},
            "verified_extreme_samples": int(extreme.sum()),
            "extreme_false_positive_rate": safe_div(np.sum(extreme & detected), extreme.sum()),
            "extreme_retention_rate": safe_div(np.sum(extreme & ~detected), extreme.sum())}


def render_report(result):
    lines = ["# 气检实验报告", "", f"实验性质：**{result['mode']}**。",
             "原始观测不自动删除或修复；模型输出是复核建议。", "",
             "真实设备故障与真实极端天气效果未验证。原始观测上的正常标签仅是代理假设。", "",
             "| 方法 | 故障精确率 | 故障召回率 | F1 | 正常误报率 | 极端保留率 |",
             "|---|---:|---:|---:|---:|---:|"]
    def fmt(v):
        return "无可用真值" if v is None else f"{v:.4f}"
    for name, metric in result["test_metrics"].items():
        lines.append("| " + name + " | " + " | ".join(fmt(metric[k]) for k in
                     ("precision", "recall", "f1", "normal_fpr", "extreme_retention_rate")) + " |")
    lines += ["", "阈值仅用验证集选择；测试集未参与拟合或阈值选择。",
              "漂移延迟只统计被检出的窗口，漏检数单独报告。完整分类指标、切分与种子由实验结果结构提供；显式保存时生成 metrics.json。",
              "", "## 失败案例", ""]
    for failure in result["failures"]:
        lines.append(f"- {failure['station_id']} / {failure['time']}：真值 {failure['truth']}，"
                     f"判断 {failure['prediction']}，标记 {failure['flagged']}。")
    if not result["failures"]:
        lines.append("该测试切分未发现二分类错误；不能据此推断真实业务表现。")
    return "\n".join(lines)+"\n"

