"""Offline replay only. Run through scripts/start.ps1 for fixed port and process tracking."""

import sys
from pathlib import Path

import runpy
import streamlit as st

# Preserve the complete v1 upload/model workflow via ?version=v1.
if st.query_params.get("version") != "v1":
    runpy.run_path(str(Path(__file__).with_name("v2_workbench.py")), run_name="__main__")
    st.stop()

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qijian.paths import ROOT, setup_runtime

setup_runtime()

import json

import altair as alt
import pandas as pd
import streamlit as st

from qijian.config import QCConfig
from qijian.pipeline import assess, load_model
from qijian.review import DECISIONS, append_review, dataset_digest, read_reviews
from qijian.rules import TYPE_NAMES
from qijian.schema import describe, read_csv
from qijian.synthetic import demo_weather, inject_faults

st.set_page_config(page_title="气检 · 极端天气保真质检", page_icon="🌦️", layout="wide")
st.title("气检 · 极端天气保真质检")
st.caption("离线历史回放 · 观测质检时效 0 小时 · 保留原值，提供复核证据")


@st.cache_data(show_spinner=False)
def simulated_input():
    cfg = QCConfig()
    clean = demo_weather(cfg.seed, stations=6, hours=96)
    damaged, labels, ledger = inject_faults(clean, cfg, partition="test")
    return damaged, labels.reset_index(drop=True), ledger


@st.cache_data(show_spinner="正在计算历史与邻站证据…")
def assess_rules(frame):
    return assess(frame, QCConfig())[0]


def chart(frame):
    base = alt.Chart(frame).encode(x=alt.X("time:T", title="观测时间（UTC）"),
                                  y=alt.Y("temp_c:Q", title="气温（°C）", scale=alt.Scale(zero=False)),
                                  tooltip=["time:T", "temp_c:Q", "status:N", "fault_type:N"])
    line = base.mark_line(color="#137C82")
    points = base.transform_filter(alt.datum.flagged).mark_circle(size=65, color="#E06A39")
    return (line+points).properties(height=280).interactive()


with st.sidebar:
    st.header("观测与判断设置")
    source = st.radio("数据来源", ["内置模拟回放", "上传规范 CSV", "项目内 CSV"])
    model_files = sorted((ROOT/"models").glob("*.joblib"))
    engine = st.selectbox("判断方式", ["规则与证据"] + (["本项目已训练分类器"] if model_files else []), key="engine")
    model_file = None
    trust_model = False
    if engine != "规则与证据":
        model_file = st.selectbox("本项目模型", model_files, format_func=lambda p: p.name)
        trust_model = st.checkbox("确认该模型由本项目自行训练生成")
    st.caption("上传只在内存处理。下载标记表不会修改原文件。写入复核日志需点击保存。")

labels, ledger = None, []
try:
    if source == "内置模拟回放":
        frame, labels, ledger = simulated_input()
        st.info("模拟演示：天气、站点和故障均由程序生成；不是 NOAA 实测或真实设备故障。")
    elif source == "上传规范 CSV":
        uploaded = st.file_uploader("上传 UTF-8 CSV（最多 20 MB / 20,000 行）", type=["csv"])
        if uploaded is None:
            st.info("CSV 需要 station_id、带时区 time 和至少一项气象观测。字段说明见 docs/数据说明.md。")
            st.stop()
        frame = read_csv(uploaded.getvalue())
        st.info(f"用户上传：{uploaded.name}。来源、授权和真实极端事件核验由数据提供方补充。")
    else:
        csv_files = sorted((ROOT/"data/processed").glob("*.csv"))
        real_file = ROOT/"data/real_noaa_v1/observations.csv"
        if real_file.exists():
            csv_files = [real_file] + csv_files
        if not csv_files:
            st.info("data/processed 尚无 CSV；可使用模拟回放或上传规范 CSV。")
            st.stop()
        selected = st.selectbox("选择项目内观测文件", csv_files, format_func=lambda p: str(p.relative_to(ROOT)))
        frame = read_csv(selected)
        st.info(f"本地历史回放：{selected.name}；原始观测质量与极端标签尚需独立核验。")
    if model_file:
        if not trust_model:
            st.info("选择自行生成的可信模型并确认后可执行分类器。")
            st.stop()
        model, cfg, manifest = load_model(model_file, trusted=True)
        with st.spinner("分类器推理与证据计算…"):
            result = assess(frame, cfg, model)[0]
        st.caption(f"训练范围：{manifest['metadata'].get('mode', '人工注入温度故障')}；模型投票占比未校准。")
    else:
        result = assess_rules(frame)
except (ValueError, OSError, KeyError, pd.errors.ParserError) as exc:
    st.error(f"无法处理观测：{exc}")
    st.stop()

info = describe(frame)
with st.expander("来源、单位与可用时点", expanded=False):
    st.json(info)
    st.write("气温/露点 °C，风速 m/s，海平面气压 hPa，降水为 1 小时累计 mm。")
    st.write("判断时点为 available_at；不使用晚于观测时刻或尚未到达的邻站记录。"
             "未提供到达时间时假设 available_at=time，因此不能据此宣称实时表现。")
    st.write("极端候选由工程阈值触发，邻站支持只是一条证据，不能代替真实事件核验。")

tabs = st.tabs(["观测回放", "复核日志", "方法与限制"])
with tabs[0]:
    col_a, col_b = st.columns([1, 2])
    station = col_a.selectbox("站点", sorted(result.station_id.unique()), key="station")
    timestamps = sorted(result.available_at.unique())
    stop_time = col_b.select_slider("回放到（UTC，可用时间）", options=timestamps, value=timestamps[-1],
                                   format_func=lambda t: pd.Timestamp(t).strftime("%m-%d %H:%M"))
    visible = result[(result.time <= stop_time) & (result.available_at <= stop_time)]
    chosen = visible[visible.station_id == station].copy()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("已回放观测", len(visible))
    c2.metric("可疑待复核", int(visible.flagged.sum()))
    c3.metric("极端候选", int(visible.extreme_candidate.sum()))
    c4.metric("极端候选获邻站支持", int((visible.extreme_candidate.astype(bool) & visible.extreme_supported).sum()))
    st.altair_chart(chart(chosen), width="stretch")
    only_flags = st.checkbox("仅查看可疑点", value=False)
    displayed = chosen[chosen.flagged] if only_flags else chosen
    st.dataframe(displayed[["time", "temp_c", "dewpoint_c", "wind_ms", "pressure_hpa", "precip_mm",
                            "status", "fault_type", "neighbor_count", "temp_rate", "flat_hours"]],
                 hide_index=True, width="stretch")
    if len(displayed):
        row_id = st.selectbox("选择观测查看证据", displayed.row_id.tolist(), key="observation",
                              format_func=lambda rid: f"{displayed.set_index('row_id').loc[rid, 'time']} / "
                              f"{displayed.set_index('row_id').loc[rid, 'temp_c']:.2f}°C")
        point = displayed.set_index("row_id").loc[row_id]
        left, right = st.columns(2)
        with left:
            st.subheader(TYPE_NAMES.get(point.fault_type, point.fault_type))
            st.write(point.suggestion)
            for evidence in point.evidence:
                st.write("• " + evidence)
            if not point.evidence:
                st.caption("当前规则未检出异常；不等于已证实观测无故障。")
            st.caption(f"判断时点 {point.available_at.isoformat()} · 记录 {row_id}")
        with right:
            st.subheader("邻站证据")
            if point.neighbor_evidence:
                st.dataframe(pd.DataFrame(point.neighbor_evidence), hide_index=True, width="stretch")
            else:
                st.caption("缺少满足站距、海拔、时效与到达条件的邻站；不据此判故障。")
        with st.form("review_form"):
            st.write("复核记录（保留原值）")
            decision = st.selectbox("复核结论", DECISIONS)
            reviewer = st.text_input("复核人", max_chars=100)
            note = st.text_area("依据或待查资料", max_chars=2000)
            save = st.form_submit_button("保存复核日志")
        if save:
            try:
                append_review(frame, row_id, decision, reviewer, note)
                st.success("复核日志已追加到 data/reviews/reviews.jsonl，原始观测未修改。")
            except (ValueError, OSError) as exc:
                st.error(str(exc))
    exported = visible.copy(deep=True)
    for field in ("evidence", "neighbor_evidence"):
        exported[field] = exported[field].map(lambda v: json.dumps(v, ensure_ascii=False))
    st.download_button("下载已回放观测与标记 CSV", exported.to_csv(index=False).encode("utf-8-sig"),
                       file_name="qijian_review.csv", mime="text/csv")
    if labels is not None:
        with st.expander("模拟故障真值（仅用于展示与测试，不进入判断特征）"):
            truth = labels[labels.fault_type != "normal"]
            st.dataframe(truth, hide_index=True, width="stretch")
            st.caption(f"当前演示共注入 {len(ledger)} 个窗口；完整实验请运行 experiment 命令。")

with tabs[1]:
    try:
        reviews = read_reviews(dataset_sha256=dataset_digest(frame))
        if reviews:
            st.dataframe(pd.DataFrame(reviews).drop(columns="original_value"), hide_index=True, width="stretch")
        else:
            st.info("当前数据版本暂无复核记录。日志通过数据 SHA256 与记录 ID 关联。")
    except (ValueError, OSError, KeyError) as exc:
        st.error(f"复核日志读取失败：{exc}")

with tabs[2]:
    st.write("先检查物理范围、露点约束、气温变化率与卡值，再显示过去 12 小时和邻站证据。"
             "空间一致且物理合理的极端候选可降低软规则误报；硬物理异常和卡值仍需复核。")
    st.write("AI 实验采用 Isolation Forest 基线与随机森林故障分类器；训练、阈值选择、测试按时间分离。"
             "未训练时界面运行规则与证据，模型不会自动下载或训练。")
    st.write("主要限制：局地极端天气、地形差异、区域共模故障、迟到观测和模拟标签偏差。"
             "本版本不自动修复、不输出预报或预警。真实设备故障与真实极端保留率尚未验证。")

