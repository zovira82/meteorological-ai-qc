"""Append-only review records. Decisions never mutate source observations."""

import json
import re
from datetime import UTC, datetime
from hashlib import sha256

from .paths import project_path

DECISIONS = ("保留原值", "疑似故障待核查", "极端天气待核验")


def dataset_digest(frame) -> str:
    columns = [c for c in ("station_id", "time", "available_at", "temp_c", "dewpoint_c", "wind_ms",
                            "pressure_hpa", "precip_mm", "latitude", "longitude", "elevation_m") if c in frame]
    return sha256(frame[columns].to_csv(index=False, float_format="%.12g").encode("utf-8")).hexdigest()


def append_review(frame, row_id, decision, reviewer, note, *, path="data/reviews/reviews.jsonl"):
    if decision not in DECISIONS or not reviewer.strip() or not note.strip():
        raise ValueError("必须选择有效结论并填写复核人和依据")
    if len(reviewer) > 100 or len(note) > 2000:
        raise ValueError("复核人最多 100 字，依据最多 2000 字")
    matching = frame[frame.row_id == row_id]
    if len(matching) != 1:
        raise ValueError("找不到唯一观测记录")
    row = matching.iloc[0]
    entry = {"reviewed_at_utc": datetime.now(UTC).isoformat(), "row_id": row_id,
             "dataset_sha256": dataset_digest(frame), "station_id": str(row.station_id),
             "observation_time_utc": row.time.isoformat(), "decision": decision,
             "reviewer": reviewer.strip(), "note": note.strip(), "original_value": {
                 c: None if row[c] != row[c] else float(row[c])
                 for c in ("temp_c", "dewpoint_c", "wind_ms", "pressure_hpa", "precip_mm")}}
    target = project_path(path)
    if not target.is_relative_to(project_path("data/reviews")):
        raise ValueError("复核日志必须保存在 data/reviews 内")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False, allow_nan=False)+"\n")
    return entry


def read_reviews(*, path="data/reviews/reviews.jsonl", dataset_sha256=None):
    target = project_path(path)
    if not target.is_relative_to(project_path("data/reviews")):
        raise ValueError("复核日志路径越界")
    if not target.exists():
        return []
    entries = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [e for e in entries if dataset_sha256 is None or e["dataset_sha256"] == dataset_sha256]


def validate_digest(digest):
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("无效 SHA256")

