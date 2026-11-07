"""Verified four-station archive for the home page and station comparison."""

from hashlib import sha256
from io import BytesIO
import json

import pandas as pd
import streamlit as st


@st.cache_data(show_spinner=False)
def load_continuous(root):
    archive = root / "data/continuous_four_station_2023_2026"
    audit = json.loads((archive / "audit.json").read_text(encoding="utf-8"))
    path = archive / audit["normalized_file"]
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != audit["normalized_sha256"]:
        raise ValueError("四站历史资料校验失败")
    data = pd.read_csv(BytesIO(raw), low_memory=False)
    data = data.rename(columns={"time_utc": "time"})
    data["time"] = pd.to_datetime(data.time, utc=True)
    if data.station_id.nunique() != 4 or len(data) != 130359:
        raise ValueError("四站历史资料的站点或记录数不符")
    return data
