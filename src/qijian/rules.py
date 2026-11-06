import numpy as np
import pandas as pd

from .config import QCConfig

TYPE_NAMES = {"normal": "未检出故障", "spike": "疑似突刺", "drift": "疑似漂移",
              "stuck": "疑似卡值", "unit": "疑似单位异常", "unknown": "待复核异常"}


def check_rules(features: pd.DataFrame, cfg: QCConfig, *, preserve_extremes=True,
                neighbors=True, cross=True) -> pd.DataFrame:
    rows = []
    for r in features.itertuples(index=False):
        hard, soft = [], []
        ranges = {"temp_c": (cfg.temp_min_c, cfg.temp_max_c, "气温"),
                  "dewpoint_c": (cfg.dewpoint_min_c, cfg.dewpoint_max_c, "露点"),
                  "wind_ms": (0, cfg.wind_max_ms, "风速"),
                  "pressure_hpa": (cfg.pressure_min_hpa, cfg.pressure_max_hpa, "海平面气压"),
                  "precip_mm": (0, cfg.precip_max_mm, "1小时降水")}
        for field, (lo, hi, name) in ranges.items():
            if not cross and field != "temp_c":
                continue
            value = getattr(r, field)
            if pd.notna(value) and not lo <= value <= hi:
                hard.append(f"{name}={value:.2f} 超出配置范围 [{lo}, {hi}]")
        if cross and pd.notna(r.dewpoint_excess) and r.dewpoint_excess > 1:
            hard.append(f"露点超过气温 {r.dewpoint_excess:.2f}°C")
        if pd.notna(r.temp_rate) and abs(r.temp_rate) > cfg.temp_rate_c_per_hour:
            soft.append(f"气温变化率 {r.temp_rate:.2f}°C/h")
        if r.history_count >= 4 and pd.notna(r.temp_history_delta) and abs(r.temp_history_delta) > 8:
            soft.append(f"偏离过去气温中位数 {r.temp_history_delta:.2f}°C")
        if r.flat_hours >= cfg.flat_hours:
            soft.append(f"气温连续近似不变 {r.flat_hours:.1f}h")
        if neighbors and r.neighbor_count >= cfg.min_neighbors and abs(r.temp_neighbor_delta) > cfg.temp_neighbor_c:
            soft.append(f"偏离邻站气温中位数 {r.temp_neighbor_delta:.2f}°C")
        # A spatially coherent event is not a blanket exemption for hard physics or stuck sensors.
        supported = bool(preserve_extremes and neighbors and r.extreme_supported and not hard
                         and r.flat_hours < cfg.flat_hours)
        flagged = bool(hard or (soft and not supported))
        if not flagged:
            kind = "normal"
        elif r.flat_hours >= cfg.flat_hours:
            kind = "stuck"
        elif any("配置范围" in v for v in hard):
            kind = "unit" if r.temp_c > 60 or r.pressure_hpa > 2000 else "unknown"
        elif pd.notna(r.temp_rate) and abs(r.temp_rate) > cfg.temp_rate_c_per_hour:
            kind = "spike"
        elif neighbors and r.neighbor_count >= cfg.min_neighbors and abs(r.temp_neighbor_delta) > cfg.temp_neighbor_c:
            kind = "drift"
        else:
            kind = "unknown"
        status = "可疑待复核" if flagged else ("极端候选保留待核验" if r.extreme_candidate else "保留观测")
        rows.append({"row_id": r.row_id, "flagged": flagged, "fault_type": kind,
                     "status": status, "hard_violation": bool(hard),
                     "rule_score": float(min(1, 0.7*bool(hard)+0.2*len(soft))),
                     "evidence": hard+soft, "extreme_supported": bool(r.extreme_supported),
                     "suggestion": "保留原始值；核对设备、单位与邻站，不自动修复" if flagged
                     else "保留原始值；极端候选需独立事件资料核验" if r.extreme_candidate else "保留原始值"})
    return pd.DataFrame(rows).set_index("row_id", drop=False)


def combine_model(rules, features, probabilities, threshold, fault_types, *, policy="union", extreme_threshold=1.):
    out = rules.copy(deep=True)
    out["model_probability"] = np.asarray(probabilities)
    if policy not in ("union", "gated"):
        raise ValueError("Unknown fusion policy")
    if policy == "gated":
        from .models import gated_flags
        flags = gated_flags(probabilities, rules.hard_violation, features.extreme_supported, threshold, extreme_threshold)
        for i, row_id in enumerate(out.index):
            out.at[row_id, "flagged"] = bool(flags[i])
            if not flags[i]:
                out.at[row_id, "fault_type"] = "normal"
                out.at[row_id, "status"] = "极端候选保留待核验" if features.loc[row_id, "extreme_candidate"] else "保留观测"
                out.at[row_id, "suggestion"] = "保留原始值；软证据供人工复核，不强制判为故障"
            out.at[row_id, "evidence"] = list(out.at[row_id, "evidence"]) + ["分层融合：硬约束保留；空间一致极端候选采用较高模型阈值"]
    for i, row_id in enumerate(out.index):
        model_flag = bool(probabilities[i] >= threshold) if policy == "union" else bool(flags[i] and not out.at[row_id, "hard_violation"])
        # Model adds flags, but never overrules hard physics. Probabilities are uncalibrated votes.
        if model_flag:
            out.at[row_id, "flagged"] = True
            out.at[row_id, "fault_type"] = fault_types[i]
            out.at[row_id, "status"] = "可疑待复核"
            out.at[row_id, "suggestion"] = "保留原始值；模型提示疑似故障，请核对证据后复核"
            out.at[row_id, "evidence"] = list(out.at[row_id, "evidence"]) + [
                f"模拟故障分类器投票占比 {probabilities[i]:.3f}（未校准）"]
    return out

