"""Train on all seasons of 2023-24, select on 2025, evaluate on 2026 Jan-Sep.

Fault labels are generated only by explicit artificial changes to copies of real
observations. Unmodified weather has no verified device-fault truth.
"""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from qijian.paths import setup_runtime
setup_runtime()

import joblib
import numpy as np
import pandas as pd

from qijian.config import QCConfig
from qijian.continuous_archive import load_full_archive
from qijian.models import train_classifier, choose_gated_threshold
from qijian.v2_event_support import gate
from qijian.v2_pipeline import components, predict


ARCHIVE = ROOT / "data/continuous_four_station_2023_2026/observations_hourly.csv"
OUT = ROOT / "reports/continuous_four_station_20261029"
MODEL = ROOT / "models/v2_innovation/continuous_four_station_20261029"
STATIONS = ("CHI0000ZBAD", "CHI0000ZBTJ", "CHI0000ZBSJ", "METAR_ZBAA")
KINDS = ("stuck", "drift", "spike", "unit")


def inject(frame: pd.DataFrame, seed: int, partition: str):
    rng = np.random.default_rng(seed)
    work = frame.copy(deep=True).reset_index(drop=True)
    work["source_temp_c"] = work.temp_c
    work["fault_label"] = "normal"
    work["injection_event"] = ""
    work["data_mode"] = "真实历史观测背景＋人工注入故障"
    used = {s: [] for s in STATIONS}
    ledger = []
    for station in STATIONS:
        own = work.loc[work.station_id.eq(station)].sort_values("time")
        moments = own.time.astype("int64").to_numpy()
        for quarter in sorted(own.time.dt.quarter.unique()):
            pool = own[own.time.dt.quarter.eq(quarter)]
            for ki, kind in enumerate(KINDS):
                duration = {"stuck": 18, "drift": 36, "spike": 1, "unit": 2}[kind]
                choices = pool.index.to_numpy()
                selected = None
                for idx in rng.permutation(choices):
                    position = own.index.get_indexer([idx])[0]
                    if position < 72 or position + duration > len(own):
                        continue
                    piece = own.iloc[position:position + duration]
                    if piece.time.dt.quarter.nunique() != 1 or int(piece.time.dt.quarter.iloc[0]) != quarter:
                        continue
                    if duration > 1 and not np.all(np.diff(moments[position:position + duration]) == 3_600_000_000_000):
                        continue
                    onset = piece.time.iloc[0]
                    if any(abs((onset - previous).total_seconds()) < 96 * 3600 for previous in used[station]):
                        continue
                    values = piece.temp_c.to_numpy(float)
                    if not np.isfinite(values).all():
                        continue
                    if kind == "stuck":
                        damaged = np.full(duration, values[0])
                    elif kind == "drift":
                        slope = (.12 if partition == "test" else .20) * (-1 if (ki + quarter) % 2 else 1)
                        damaged = np.rint(values + np.clip(slope * np.arange(duration), -5, 5))
                    elif kind == "spike":
                        damaged = values + (12 if quarter % 2 else -12)
                    else:
                        damaged = np.rint(values * 1.8 + 32)
                    changed = ~np.isclose(damaged, values)
                    if changed.sum() < (2 if kind in ("stuck", "drift", "unit") else 1):
                        continue
                    selected = piece, damaged, changed
                    used[station].append(onset)
                    break
                if selected is None:
                    raise ValueError(f"无法选出连续故障窗口：{station} / {quarter} / {kind}")
                piece, damaged, changed = selected
                event_id = f"{partition}-{station}-Q{quarter}-{kind}"
                work.loc[piece.index, "temp_c"] = damaged
                work.loc[piece.index[changed], "fault_label"] = kind
                work.loc[piece.index[changed], "injection_event"] = event_id
                ledger.append({"event_id": event_id, "station_id": station, "kind": kind,
                               "onset_utc": piece.time.iloc[0].isoformat(),
                               "end_utc": piece.time.iloc[-1].isoformat(),
                               "changed_points": int(changed.sum()),
                               "changed_row_ids": piece.loc[changed, "row_id"].tolist()})
    return work, ledger


def metrics(result: pd.DataFrame, ledger: list[dict]):
    changed = result.fault_label.ne("normal")
    flagged = result.flagged.astype(bool)
    real_mask = ~changed
    events = []
    hits = set(result.loc[flagged, "row_id"])
    for item in ledger:
        found = any(r in hits for r in item["changed_row_ids"])
        events.append({"event_id": item["event_id"], "kind": item["kind"], "detected": found})
    return {"rows": len(result), "changed_points": int(changed.sum()),
            "changed_detected": int((changed & flagged).sum()),
            "uninjected_flags": int((real_mask & flagged).sum()),
            "uninjected_flag_rate": float((real_mask & flagged).sum() / real_mask.sum()),
            "events": len(events), "events_detected": sum(e["detected"] for e in events),
            "event_details": events}


def save_frame(frame: pd.DataFrame, path: Path):
    output = frame.copy()
    for column in ("neighbor_evidence_v2", "rule_evidence"):
        if column in output:
            output[column] = output[column].map(lambda x: json.dumps(x, ensure_ascii=False, allow_nan=False))
    output.to_csv(path, index=False)


def main():
    if MODEL.exists() or OUT.exists():
        raise FileExistsError("已存在同名模型或结果；不覆盖既有实验")
    OUT.mkdir(parents=True)
    MODEL.mkdir(parents=True)
    started = time.perf_counter()
    source_sha = sha256(ARCHIVE.read_bytes()).hexdigest()
    source = load_full_archive(ROOT)
    train_original = source[source.time.dt.year.isin((2023, 2024))].reset_index(drop=True)
    val_original = source[source.time.dt.year.eq(2025)].reset_index(drop=True)
    test_original = source[source.time.dt.year.eq(2026)].reset_index(drop=True)
    train, train_events = inject(train_original, 20261029, "train")
    validation, val_events = inject(val_original, 20261030, "validation")
    test, test_events = inject(test_original, 20261031, "test")
    for name, events in (("train", train_events), ("validation", val_events), ("test", test_events)):
        (OUT / f"{name}_injection_events.json").write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
    print("prepared", len(train), len(validation), len(test), flush=True)
    train_components = components(train)
    print("train features", time.perf_counter() - started, flush=True)
    classifier = train_classifier(train_components[0], train.fault_label, QCConfig(trees=80, seed=20261029))
    del train_components
    val_components = components(validation)
    print("validation features", time.perf_counter() - started, flush=True)
    probability, _ = classifier.predict(val_components[0])
    hard = val_components[1].hard_violation.to_numpy(bool)
    original_t, original_protected, _ = choose_gated_threshold(
        probability, validation.fault_label, hard, val_components[0].extreme_supported,
        normal_fpr_limit=.05)
    actual = validation.fault_label.ne("normal").to_numpy()
    candidates = []
    for threshold in np.linspace(.1, 1., 37):
        for protected in sorted({max(float(threshold), .8), max(float(threshold), .95), 1.}):
            flags = gate(probability, hard, val_components[2], float(threshold), float(protected))
            tp, fp, fn = int((flags & actual).sum()), int((flags & ~actual).sum()), int((~flags & actual).sum())
            f1 = 2 * tp / max(1, 2 * tp + fp + fn)
            fpr = fp / max(1, (~actual).sum())
            candidates.append((fpr <= .05, f1, -fpr, float(threshold), float(protected)))
    best = max((x for x in candidates if x[0]), default=None) or max(candidates)
    qx_flags = gate(probability, hard, val_components[2], best[3], best[4])
    pairs = []
    for stuck in (.5, .7, .85, .95, 1.01):
        for drift in (.5, .7, .85, .95, 1.01):
            flags = qx_flags | (val_components[3].stuck_score.to_numpy(float) >= stuck) | (val_components[3].drift_score.to_numpy(float) >= drift)
            tp, fp, fn = int((flags & actual).sum()), int((flags & ~actual).sum()), int((~flags & actual).sum())
            f1 = 2 * tp / max(1, 2 * tp + fp + fn)
            fpr = fp / max(1, (~actual).sum())
            pairs.append((fpr <= .05, f1, -fpr, stuck, drift))
    pair = max((x for x in pairs if x[0]), default=None) or max(pairs)
    thresholds = {"original": original_t, "original_protected": original_protected,
                  "qx01": best[3], "qx01_protected": best[4], "stuck": pair[3], "drift": pair[4]}
    bundle = {"classifier": classifier, "thresholds": thresholds,
              "version": "full-four-station-2023-2026", "config": {"train": "2023-2024", "validation": "2025", "test": "2026-01..09"}}
    model_path = MODEL / "bundle.joblib"
    joblib.dump(bundle, model_path)
    manifest = {"version": bundle["version"], "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
                "model_sha256": sha256(model_path.read_bytes()).hexdigest(),
                "data_sha256": source_sha, "rules_sha256": sha256((ROOT / "src/qijian/rules.py").read_bytes()).hexdigest(),
                "config_sha256": sha256(json.dumps(bundle["config"], sort_keys=True).encode()).hexdigest(),
                "thresholds": thresholds, "training_scope": "2023-2024 all months; 2025 validation; 2026 Jan-Sep temporal evaluation"}
    model_path.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("model frozen", time.perf_counter() - started, flush=True)
    validation_result, _ = predict(validation, bundle, precomputed=val_components, include_ablations=False)
    del val_components
    test_result, _ = predict(test, bundle, include_ablations=False)
    print("test evaluated", time.perf_counter() - started, flush=True)
    real_result, _ = predict(source, bundle, include_ablations=False)
    real_result["source_temp_c"] = real_result.temp_c
    real_result["fault_label"] = "unverified"
    real_result["injection_event"] = ""
    real_result["data_mode"] = "四站真实历史观测；未经人工核验的故障真值"
    save_frame(real_result, OUT / "real_background_predictions.csv")
    report = {"source_sha256": source_sha, "model_sha256": manifest["model_sha256"],
              "train_rows": len(train), "validation_rows": len(validation), "test_rows": len(test),
              "train_events": len(train_events), "validation": metrics(validation_result, val_events),
              "test": metrics(test_result, test_events),
              "real_background": {"rows": len(real_result), "flagged": int(real_result.flagged.sum())},
              "elapsed_seconds": time.perf_counter() - started,
              "note": "Injected failures on real weather background; unmodified observations are not verified clean labels. 2026 May-Aug was previously inspected, so temporal evaluation is not an untouched blind test."}
    (OUT / "evaluation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"validation": {k: report["validation"][k] for k in ("rows", "events_detected", "events", "uninjected_flag_rate")},
                      "test": {k: report["test"][k] for k in ("rows", "events_detected", "events", "uninjected_flag_rate")},
                      "elapsed_seconds": report["elapsed_seconds"]}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
