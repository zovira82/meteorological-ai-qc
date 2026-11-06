"""NOAA Global Hourly CSV adapter and explicitly bounded, optional anonymous retrieval."""

import csv
import io
import json
import re
from datetime import UTC, datetime
from hashlib import sha256
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from .paths import project_path
from .schema import normalize

DATA_URL = "https://noaa-global-hourly-pds.s3.amazonaws.com/{year}/{station}.csv"
REGISTRY_URL = "https://registry.opendata.aws/noaa-isd/"
FORMAT_URL = "https://www.ncei.noaa.gov/data/global-hourly/doc/isd-format-document.pdf"
LICENSE_URL = "https://www.noaa.gov/information-technology/open-data-dissemination"


def compound(value, position, missing, divisor, *, quality_position=None):
    if pd.isna(value) or str(value).strip() == "":
        return np.nan, ""
    parts = str(value).split(",")
    needed = max(position, quality_position if quality_position is not None else 0)
    if len(parts) <= needed:
        raise ValueError(f"NOAA 复合字段结构错误：{value!r}")
    text = parts[position].strip().lstrip("+")
    try:
        number = int(text)
    except ValueError as exc:
        raise ValueError(f"NOAA 复合字段数值错误：{value!r}") from exc
    qc = parts[quality_position] if quality_position is not None else ""
    return (np.nan if abs(number) == missing else number/divisor), qc


def parse_global_hourly(source, *, max_rows=20000, drop_empty_reports=False):
    if isinstance(source, bytes):
        source = io.BytesIO(source)
    elif isinstance(source, str) or hasattr(source, "__fspath__"):
        source = project_path(source)
    raw = pd.read_csv(source, dtype=str, nrows=max_rows+1)
    required = {"STATION", "DATE", "TMP", "DEW", "WND", "SLP"}
    if required-set(raw):
        raise ValueError(f"NOAA CSV 缺少字段：{sorted(required-set(raw))}")
    if len(raw) > max_rows:
        raise ValueError(f"NOAA CSV 超过 {max_rows} 行；请先按时间与报告类型切片")
    records = []
    for _, r in raw.iterrows():
        temp, tq = compound(r.TMP, 0, 9999, 10, quality_position=1)
        dew, dq = compound(r.DEW, 0, 9999, 10, quality_position=1)
        wind, wq = compound(r.WND, 3, 9999, 10, quality_position=4)
        pressure, pq = compound(r.SLP, 0, 99999, 10, quality_position=1)
        precip, aq = np.nan, ""
        # Only accept a one-hour accumulation. Do not divide 6/24-hour totals to fabricate hourly values.
        aa = r.get("AA1", "")
        if pd.notna(aa) and aa:
            period, _ = compound(aa, 0, 99, 1)
            amount, aq = compound(aa, 1, 9999, 10, quality_position=3)
            if period == 1:
                precip = amount
        # DATE is documented UTC in this adapter. Explicitly mark UTC before generic validation.
        date = pd.to_datetime(r.DATE, utc=True, errors="raise")
        records.append({"station_id": r.STATION, "time": date, "available_at": date,
                        "temp_c": temp, "dewpoint_c": dew, "wind_ms": wind,
                        "pressure_hpa": pressure, "precip_mm": precip,
                        "latitude": r.get("LATITUDE", np.nan), "longitude": r.get("LONGITUDE", np.nan),
                        "elevation_m": r.get("ELEVATION", np.nan),
                        "source_qc_temp": tq, "source_qc_dewpoint": dq, "source_qc_wind": wq,
                        "source_qc_pressure": pq, "source_qc_precip": aq,
                        "source_report_type": r.get("REPORT_TYPE", ""),
                        "source_mode": "NOAA historical (arrival time assumed)"})
    frame = pd.DataFrame(records)
    empty = frame[["temp_c", "dewpoint_c", "wind_ms", "pressure_hpa", "precip_mm"]].isna().all(axis=1)
    excluded = int(empty.sum()) if drop_empty_reports else 0
    if drop_empty_reports:
        frame = frame.loc[~empty].copy()
    result = normalize(frame, max_rows)
    result.attrs["empty_reports_excluded"] = excluded
    return result


def fetch_global_hourly(stations, year, *, max_bytes_per_station=12_000_000):
    if not 1 <= len(stations) <= 20 or len(set(stations)) != len(stations):
        raise ValueError("一次只允许 1–20 个不重复站点，推荐区域内 10–20 站")
    if any(not re.fullmatch(r"\d{11}", str(s)) for s in stations):
        raise ValueError("NOAA station 必须是 11 位 USAF+WBAN 数字字符串")
    if not 1901 <= year <= datetime.now(UTC).year:
        raise ValueError("年份越界")
    if not 0 < max_bytes_per_station <= 20_000_000:
        raise ValueError("每站下载上限应为 1–20 MB")
    entries = []
    for station in stations:
        url = DATA_URL.format(year=year, station=station)
        destination = project_path(f"data/raw/{year}/{station}.csv", mkdir=True)
        if destination.exists():
            raise FileExistsError(f"保留原始文件，拒绝覆盖：{destination.name}")
        request = Request(url, headers={"User-Agent": "qijian-offline-research/0.1"})
        with urlopen(request, timeout=45) as response:
            blob = response.read(max_bytes_per_station+1)
            if len(blob) > max_bytes_per_station:
                raise ValueError(f"{station} 超过下载上限，未保存该站文件")
            # The retired NCEI endpoint can return HTTP 200 with an HTML page.
            # Validate actual CSV columns, not words occurring anywhere in a page.
            content_type = response.headers.get("Content-Type", "").lower()
            try:
                first_line = blob.splitlines()[0].decode("utf-8-sig")
                columns = set(next(csv.reader([first_line])))
            except (IndexError, UnicodeDecodeError, csv.Error):
                columns = set()
            required = {"STATION", "DATE", "TMP", "DEW", "WND", "SLP"}
            if "html" in content_type or not required.issubset(columns):
                raise ValueError("响应不是预期 Global Hourly CSV；不保存登录页或错误页")
            entry = {"url": url, "station_id": station, "year": year, "bytes": len(blob),
                     "sha256": sha256(blob).hexdigest(),
                     "downloaded_at_utc": datetime.now(UTC).isoformat(),
                     "last_modified": response.headers.get("Last-Modified"),
                     "etag": response.headers.get("ETag"), "format": "NOAA Global Hourly CSV",
                     "license_reference": LICENSE_URL,
                     "use_basis": "NOAA public access; verify redistribution and attribution before submission",
                     "path": str(destination.relative_to(project_path("data").parent))}
        destination.write_bytes(blob)
        # Write provenance after every successful station, including a partially completed batch.
        project_path(f"data/raw/{year}/{station}.provenance.json", mkdir=True).write_text(
            json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
        entries.append(entry)
    return entries

