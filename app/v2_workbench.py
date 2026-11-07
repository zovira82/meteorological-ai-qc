"""氣检 v2: offline evidence workbench, authentic weather is the default entry."""
import sys
from pathlib import Path
import json
import time
from hashlib import sha256
from html import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from qijian.paths import setup_runtime
setup_runtime()
import altair as alt
import pandas as pd
import streamlit as st
from ui_shell import shell

RUN = ROOT / "reports/v2_innovation/run_20261016"
CURRENT_REPORT = ROOT / "reports/continuous_four_station_20261029/evaluation.json"
NAMES = {"54511099999": "北京首都", "54527099999": "天津", "54527399999": "天津滨海"}
METHODS = {"rules": "物理与变化率规则", "original_gate": "原门控", "qx01": "QX-01 多证据门控", "qx02_only": "QX-02 分型检测", "full": "三模块完整方案", "without_qx01": "去 QX-01", "without_qx02": "去 QX-02", "without_timeliness": "去时效权重", "without_precision": "去精度感知"}
TYPES = {"stuck": "卡死", "drift": "漂移", "spike": "突刺", "unit": "单位异常", "normal": "未注入", "unverified": "未经核验"}

view = shell()

if not CURRENT_REPORT.exists() and not (RUN / "metrics.json").exists():
    st.info("历史观测检测结果正在生成。")
    st.stop()


@st.cache_data
def load_results(name):
    x = pd.read_csv(RUN / name, dtype={"station_id": str}, keep_default_na=True)
    x["time"] = pd.to_datetime(x.time, utc=True)
    x["available_at"] = pd.to_datetime(x.available_at, utc=True)
    for c in ["neighbor_evidence_v2", "rule_evidence"]:
        x[c] = x[c].map(json.loads)
    return x


def card(label, value, foot):
    st.markdown(f'<div class="metric"><div class="l">{escape(label)}</div><b>{escape(str(value))}</b><div class="f">{escape(foot)}</div></div>', unsafe_allow_html=True)


def evidence_card(code, title, body):
    st.markdown(f'<div class="evidence"><div class="id">{code}</div><b>{escape(title)}</b><p>{escape(body)}</p></div>', unsafe_allow_html=True)


metrics = json.loads((RUN / "metrics.json").read_text(encoding="utf-8")) if (RUN / "metrics.json").exists() else {}
manifest = metrics.get("model_manifest", {})
current_manifest = ROOT / "models/v2_innovation/continuous_four_station_20261029/bundle.json"
current_report = CURRENT_REPORT
qc_manifest = json.loads(current_manifest.read_text(encoding="utf-8")) if current_manifest.exists() and current_report.exists() else manifest

if view == "AI研判":
    from ai_workbench import render_ai_workspace
    render_ai_workspace(ROOT)

elif view == "首页":
    from ui_shell import render_home
    render_home(ROOT)

elif view == "智能质检":
    from qc_workspace import render_quality_control
    render_quality_control(ROOT,qc_manifest)

elif view == "案例复核":
    from qc_workspace import render_quality_control
    render_quality_control(ROOT,qc_manifest,review_only=True)

elif view == "多维分析":
    from v8_analytics_page import render_v7_analytics
    render_v7_analytics(ROOT)

elif view == "四站空间实验":
    from spatial_workspace import render_v94_spatial
    render_v94_spatial(ROOT)

elif view in {"项目总览", "历史案例", "实验评估", "数据溯源"} and current_report.exists():
    from continuous_experiments import render_current_experiment
    render_current_experiment(view, ROOT, qc_manifest)

elif view == "项目总览":
    from v4_sections import render_overview
    render_overview(metrics, ROOT)

elif view == "历史案例":
    from qijian.v2_pipeline import load_bundle, predict
    from qijian.v2_review_policy import dispatch, receipt, append_receipt, read_receipts, DECISIONS
    from qijian.schema import read_csv
    st.info("操作路线：①选择真实历史/人工挑战与案例 → ②选择站点和回放步 → ③查看因果证据 → ④重算并保存测试回执。复核按钮操作真实工程逻辑，而不是预设动画。")
    st.markdown('<div class="hero">保留天气变化，让每个疑点都有证据。</div><div class="sub">从观测到分型、从复核优先级到可追溯回执。所有时间标为 UTC，原始观测始终保留。</div>', unsafe_allow_html=True)
    mode = st.radio("资料模式", ["真实历史背景", "人工故障挑战"], horizontal=True, key="data_mode")
    real = mode == "真实历史背景"
    data = load_results("real_background_predictions.csv" if real else "holdout_predictions.csv")
    st.caption("真实 NOAA 观测，无人工注入；设备故障和极端真值未经核验。" if real else "真实 NOAA 天气＋独立人工注入温度故障；注入不是现场设备真值。新保留期：2025 年 7—8 月。")
    a, b, c, d = st.columns([1.25, 2.4, 1.1, 1.1])
    with a:
        budget = st.selectbox("复核预算 · 条 / UTC 日", [3, 1, 6], key="budget")
    with b:
        cases = ["高温候选 · 空间支持", "支持不足 · 谨慎保留", "自由选择观测"] if real else ["卡死 · 证据累积", "漂移 · 残差趋势", "突刺 · 瞬时变化", "单位异常 · 硬约束"]
        case = st.selectbox("案例", cases, key=f"case_{real}")
    with c:
        station = st.selectbox("本站", list(NAMES), format_func=lambda k: NAMES[k], key="station")
    own = data[data.station_id == station]
    if real:
        if case == cases[0]:
            pool = own[own.candidate_v2 & ~own.hard_violation].sort_values(["support_index", "temp_c"], ascending=False)
        elif case == cases[1]:
            pool = own[own.candidate_v2 & ~own.hard_violation].sort_values("support_index")
        else:
            pool = own.sort_values("time", ascending=False)
        if pool.empty:
            pool = own.sort_values("temp_c", ascending=False)
        anchor = pool.iloc[0]
        if case == cases[2]:
            chosen_date = st.date_input("自由回放 · UTC 日期", value=anchor.time.date(), min_value=own.time.min().date(), max_value=own.time.max().date())
            day_rows = own[own.time.dt.date == chosen_date]
            if day_rows.empty:
                st.info("该 UTC 日期没有本站观测，原始资料未作补值。请选择其他日期。")
                st.stop()
            chosen_time = st.selectbox("观测时刻 · UTC", day_rows.time.tolist(), format_func=lambda t: t.strftime("%H:%M UTC"))
            anchor = day_rows[day_rows.time == chosen_time].iloc[0]
    else:
        kind = ["stuck", "drift", "spike", "unit"][cases.index(case)]
        pool = own[own.fault_label == kind]
        if pool.empty:
            st.info("该站没有这一类型的人工注入事件；请选北京首都或天津滨海。")
            st.stop()
        # Default longest event is an objective display convention, not performance selection.
        event_ids = pool.groupby("injection_event").size().sort_values(ascending=False, kind="stable").index.tolist()
        event_id = st.selectbox("注入事件 · 默认最长持续时间", event_ids, format_func=lambda eid: f"{eid} · {int((pool.injection_event == eid).sum())} 个故障点", key=f"event_{kind}_{station}")
        anchor = pool[pool.injection_event == event_id].iloc[-1]
    points = own[(own.time >= anchor.time - pd.Timedelta(hours=30)) & (own.time <= anchor.time)].sort_values("time")
    with d:
        replay_step = st.number_input("回放步 · 观测序号", min_value=0, max_value=max(0, len(points) - 1), value=max(0, len(points) - 1), step=1, key=f"replay_{real}_{case}_{station}")
    current = points.iloc[int(replay_step)]
    cutoff = current.available_at
    context_key = f"{mode}:{case}:{current.row_id}"
    prefix = data[data.available_at <= cutoff]
    queue = dispatch(prefix, int(budget), policy="tiered")
    if len(queue):
        queue = queue[pd.to_datetime(queue.review_at, utc=True) <= cutoff]
    today = queue[pd.to_datetime(queue.review_at, utc=True).dt.floor("D") == cutoff.floor("D")] if len(queue) else queue
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        card("真实资料范围", f"{len(data):,} 条 / 3 站", "真实背景" if real else "独立人工故障挑战")
    with k2:
        card("当日已派 / 每日上限", f"{len(today)} / {budget}", "按已到达资料因果派单")
    with k3:
        card("当前气温 · °C", f"{current.temp_c:.1f}", NAMES[station] + " · 原值只读")
    with k4:
        card("当前支持指数", f"{current.support_index:.0%}", "证据指数；不是极端真实性概率")
    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    left, center, right = st.columns([1.05, 2.6, 1.35], gap="medium")
    with left:
        st.markdown('<div class="paneltitle">01 待办队列<small>QX-03</small></div>', unsafe_allow_html=True)
        st.caption("当日派单。硬约束优先，重复站点与类型降序；预算不会撤销硬约束标记。")
        if today.empty:
            st.info("当前时刻尚无已派任务。候选观测仍可展开复核。")
        else:
            shown = today[["station_id", "time", "lane_label", "temp_c"]].copy()
            shown["station_id"] = shown.station_id.map(NAMES)
            shown["time"] = shown.time.dt.strftime("%H:%M UTC")
            shown.columns = ["站点", "时间", "分流", "°C"]
            st.dataframe(shown, hide_index=True, width="stretch")
        choices = pd.concat([current.to_frame().T, today], ignore_index=True).drop_duplicates("row_id")
        selected_id = st.selectbox("展开观测", choices.row_id.tolist(), format_func=lambda rid: (NAMES[str(choices[choices.row_id == rid].iloc[0].station_id)] + " · " + str(choices[choices.row_id == rid].iloc[0].time)[5:16] + " · " + str(choices[choices.row_id == rid].iloc[0].lane_label)), key=f"record_{context_key}")
        chosen = data[data.row_id == selected_id].iloc[0]
        evidence_key = f"{context_key}:{chosen.row_id}"
        selected_class = "danger" if chosen.lane == "hard" else ("warning" if chosen.lane == "review" else "")
        st.markdown(f'<span class="state {selected_class}">{escape(chosen.lane_label)}</span>', unsafe_allow_html=True)
        st.caption(f"观测 {chosen.time:%Y-%m-%d %H:%M} UTC\n\n到达时刻：假设等于观测时刻")
        hard_backlog = int(prefix[(prefix.lane == "hard") & (prefix.available_at.dt.floor("D") == cutoff.floor("D"))].shape[0]) - (int((today.lane == "hard").sum()) if len(today) else 0)
        st.caption(f"当日未派硬约束观测 {max(0, hard_backlog)} 条 · 可导出全部标记")
        st.download_button("↓ 下载当前预算队列", queue.to_csv(index=False).encode("utf-8-sig"), "qijian_v2_queue.csv", "text/csv")
    with center:
        st.markdown('<div class="paneltitle">02 本站 / 邻站观测<small>QX-01 + QX-02</small></div>', unsafe_allow_html=True)
        reveal = st.session_state.get(f"reveal_{evidence_key}", False)
        chart_data = data[(data.time >= chosen.time - pd.Timedelta(hours=36)) & (data.time <= (chosen.time + pd.Timedelta(hours=8) if reveal else cutoff))].copy()
        chart_data["站点"] = chart_data.station_id.map(NAMES)
        chart_data["UTC"] = chart_data.time.dt.strftime("%Y-%m-%d %H:%M UTC")
        base = alt.Chart(chart_data).encode(x=alt.X("time:T", title="观测时刻（UTC）", scale=alt.Scale(type="utc"), axis=alt.Axis(format="%m-%d %H:%M", labelAngle=-25)), y=alt.Y("temp_c:Q", title="气温（°C）", scale=alt.Scale(zero=False)), color=alt.Color("站点:N", scale=alt.Scale(domain=list(NAMES.values()), range=["#46d8c5", "#7a91b2", "#c8a87a"]), legend=alt.Legend(orient="top")), tooltip=[alt.Tooltip("UTC:N"), alt.Tooltip("站点:N"), alt.Tooltip("temp_c:Q", title="气温 °C"), alt.Tooltip("lane_label:N", title="复核分流")])
        line = base.mark_line(strokeWidth=2.2, point=alt.OverlayMarkDef(size=12))
        marker = alt.Chart(pd.DataFrame({"time": [chosen.time]})).mark_rule(color="#b5d5e8", strokeDash=[5, 5]).encode(x=alt.X("time:T", scale=alt.Scale(type="utc")))
        plot = line + marker
        if reveal and not real:
            source = chart_data[chart_data.station_id == chosen.station_id]
            plot += alt.Chart(source).mark_line(color="#f0bc68", strokeDash=[5, 4]).encode(x=alt.X("time:T", scale=alt.Scale(type="utc")), y="source_temp_c:Q", tooltip=["UTC:N", "source_temp_c:Q"])
        st.altair_chart(plot.properties(height=310, background="#101c2c").configure_axis(labelColor="#9aacbf", titleColor="#c6d3e4", gridColor="#233248").configure_legend(labelColor="#b6c8dc", titleColor="#c6d3e4").configure_view(stroke=None), width="stretch")
        st.caption("实线：真实历史观测" if real else "实线：评估输入，包含明确标记的人工故障；揭示后金色虚线为注入前 NOAA 原值。")
        t1, t2 = st.columns(2)
        with t1:
            if st.button("↻ 重算当前时点", width="stretch"):
                with st.spinner("只读取当前时点已可用的历史与邻站…"):
                    raw_path = ROOT / ("data/real_noaa_v1/observations.csv" if real else "data/v2_innovation/holdout_reserved.csv")
                    original_frame = read_csv(raw_path)
                    source_frame = original_frame[original_frame.row_id.isin(prefix.row_id)].copy()
                    if not real:
                        source_frame["temp_c"] = source_frame.row_id.map(data.set_index("row_id").temp_c)
                    # Enough warm-up for all causal windows; no future values.
                    source_frame = source_frame[(source_frame.available_at <= cutoff) & (source_frame.time >= cutoff - pd.Timedelta(hours=72))]
                    start = time.perf_counter()
                    out, _ = predict(source_frame, load_bundle()[0])
                    match = out[out.row_id == chosen.row_id]
                    if match.empty:
                        st.error("当前展开记录不在重算窗口内，请选择当前观测。")
                    else:
                        st.session_state[f"computed_{evidence_key}"] = dict(seconds=time.perf_counter() - start, row_id=chosen.row_id, support=float(match.iloc[0].support_index))
        with t2:
            computed = st.session_state.get(f"computed_{evidence_key}")
            if st.button("揭示后续观测 / 注入对照", disabled=not bool(computed), width="stretch"):
                st.session_state[f"reveal_{evidence_key}"] = True
                st.rerun()
        if st.session_state.get(f"computed_{evidence_key}"):
            st.caption(f"本次因果重算 {st.session_state[f'computed_{evidence_key}']['seconds']:.3f} 秒 · 观测质检时效 0 小时。后续观测仅事后展示，不进入该判断。")
        else:
            st.caption("当前显示冻结的离线推理；点击重算后可揭示事后资料。这是观测质检，不是天气预报。")
        trace = prefix[(prefix.station_id == chosen.station_id) & (prefix.time >= chosen.time - pd.Timedelta(hours=24)) & (prefix.time <= chosen.time)][["time", "stuck_score", "drift_score"]].melt("time", var_name="证据", value_name="评分")
        trace["证据"] = trace["证据"].map({"stuck_score": "卡死证据", "drift_score": "漂移证据"})
        trace["UTC"] = trace.time.dt.strftime("%Y-%m-%d %H:%M UTC")
        st.altair_chart(alt.Chart(trace).mark_line(strokeWidth=2).encode(x=alt.X("time:T", title="因果证据累积（UTC）", scale=alt.Scale(type="utc")), y=alt.Y("评分:Q", scale=alt.Scale(domain=[0, 1])), color=alt.Color("证据:N", scale=alt.Scale(range=["#65d5c5", "#f1b867"])) , tooltip=["UTC:N", "证据:N", "评分:Q"]).properties(height=130, background="#101c2c").configure_axis(labelColor="#9aacbf", titleColor="#c6d3e4", gridColor="#233248").configure_legend(labelColor="#b6c8dc", titleColor="#c6d3e4").configure_view(stroke=None), width="stretch")
    with right:
        st.markdown('<div class="paneltitle">03 证据与回执<small>原值只读</small></div>', unsafe_allow_html=True)
        evidence_card("QX-01 / SUPPORT", f"空间支持 {chosen.support_index:.0%}", f"可用邻站 {int(chosen.neighbor_count_v2)} 个；新鲜度 {chosen.neighbor_freshness:.0%}；持续证据 {chosen.persistence_hours_v2:.1f} 小时。{chosen.support_status}。")
        typed_title = f"疑似{TYPES.get(chosen.suspected_type, chosen.suspected_type)}" if chosen.flagged else "当前未达故障告警门槛"
        evidence_card("QX-02 / TYPED", typed_title, f"报告台阶估计 {chosen.resolution_c:g} °C；近似不变 {chosen.run_hours:.1f} 小时；卡死分 {chosen.stuck_score:.2f}；漂移分 {chosen.drift_score:.2f}；残差斜率 {chosen.residual_slope_c_per_hour:+.2f} °C/h。漂移专用告警未被验证预算选用，分数仅供参考。")
        with st.expander("邻站记录与规则依据"):
            for n in chosen.neighbor_evidence_v2:
                st.write(f"{NAMES.get(n['station_id'], n['station_id'])} · {n['temp_c']:.1f} °C · 距离 {n['distance_km']:.0f} km · 龄期 {n['age_minutes']:.0f} min")
                st.caption(f"观测 {n['time']} / 可用 {n['available_at']}（假设）")
            st.write(chosen.rule_evidence or "没有触发物理 / 软规则")
        with st.form(f"review_{context_key}"):
            st.caption("QX-03 · 人工结论不回写观测")
            reviewer = st.text_input("复核人", max_chars=100)
            decision = st.selectbox("复核结论", DECISIONS)
            note = st.text_area("依据", max_chars=2000, height=70)
            software_test = st.checkbox("软件验收记录（非真实人工核验）", value=False)
            if st.form_submit_button("保存证据回执", width="stretch"):
                try:
                    versions = {k: manifest[k] for k in ["model_sha256", "rules_sha256", "config_sha256"]}
                    source = ROOT / ("data/real_noaa_v1/observations.csv" if real else "data/v2_innovation/holdout_reserved.csv")
                    versions["data_sha256"] = sha256(source.read_bytes()).hexdigest()
                    saved = append_receipt(receipt(chosen, reviewer=reviewer, decision=decision, note=note, versions=versions, test_only=software_test))
                    st.session_state["latest_receipt"] = saved
                    st.success("回执已追加保存；原始观测未改动。")
                except ValueError as exc:
                    st.error(str(exc))
        if st.session_state.get("latest_receipt"):
            st.download_button("↓ 下载最近回执 JSON", json.dumps(st.session_state.latest_receipt, ensure_ascii=False, indent=2), "qijian_evidence_receipt.json", "application/json")
    with st.expander("版本、来源与回执链"):
        st.json(dict(model_version=manifest["version"], frozen_at_utc=manifest["frozen_at_utc"], model_sha256=manifest["model_sha256"], source="NOAA Global Hourly historical CSV", source_time_assumption="available_at = observation time", verified_extreme_retention=None))
        receipts = read_receipts()
        st.caption(f"校验通过的追加回执 {len(receipts)} 条（含明确标记的软件验收记录）。SHA 链用于完整性核查，不代替签名认证。")

elif view == "技术机制":
    from ui_shell import render_mechanisms
    render_mechanisms(qc_manifest)

elif view == "使用指南":
    from ui_shell import render_guide
    render_guide()

elif view == "数据溯源":
    st.markdown('<div class="hero">从原始字节，追到当前这条观测。</div><div class="sub">原始文件封存；单位、缺测、报告选择、可用时点与标签分别留账。</div>', unsafe_allow_html=True)
    audit = json.loads((ROOT / "data/v2_innovation/source_audit.json").read_text(encoding="utf-8"))
    quality = json.loads((ROOT / "data/real_noaa_v1/quality_and_provenance.json").read_text(encoding="utf-8"))
    for col, label, value, foot in zip(st.columns(4), ["旧背景逐项哈希", "旧背景观测数", "海平面气压缺测", "小时降水缺测"], [f"{sum(i['passed'] for i in audit['checks'])} / {len(audit['checks'])}", "9,898", "87.70%", "100%"], ["当前文件与旧清单一致", "三站 / 站点时间键唯一", "原始缺测保留", "不由多小时累计量替造"]):
        with col:
            card(label, value, foot)
    st.subheader("原始来源与处理台账")
    st.dataframe(pd.DataFrame(quality["raw_files"])[["station_id", "year", "bytes", "downloaded_at_utc", "sha256", "url"]], hide_index=True, width="stretch")
    with st.expander("单位、时区、可用时点和许可", expanded=True):
        st.json({k: audit[k] for k in ["units", "timezone", "arrival", "missing_policy", "source_qc"]})
        st.markdown("来源：[NOAA ISD](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database) · [公共数据使用说明](https://www.noaa.gov/information-technology/open-data-dissemination)。公开可读不表示数据提供方认可本作品。")
    record = load_results("real_background_predictions.csv").iloc[100]
    st.subheader("可追溯处理实例")
    st.json(dict(row_id=record.row_id, station_id=record.station_id, observation_utc=str(record.time), raw_temperature_c=record.source_temp_c, assessed_temperature_c=record.temp_c, original_mutated=False, rules=record.rule_evidence, data_mode=record.data_mode))
    with st.expander("新保留资料与 2026 年取数响应"):
        st.json(json.loads((ROOT / "data/v2_innovation/holdout_amendment.json").read_text(encoding="utf-8")))
        st.json(json.loads((ROOT / "data/v2_innovation/holdout_receipt.json").read_text(encoding="utf-8")))
        st.json(json.loads((ROOT / "data/v2_innovation/holdout_reserved_receipt.json").read_text(encoding="utf-8")))
    st.download_button("↓ 下载数据质量与单位台账", (ROOT / "data/v2_innovation/source_audit.json").read_bytes(), "qijian_source_audit.json", "application/json")
    processing_path = ROOT / "data/v2_innovation/processing_ledger.csv"
    if processing_path.exists():
        with st.expander("逐条处理台账 · 原始复合字段与缺测掩码"):
            st.dataframe(pd.read_csv(processing_path, nrows=12, dtype={"station_id": str}), hide_index=True, width="stretch")
            st.download_button("↓ 下载完整处理台账 CSV", processing_path.read_bytes(), "qijian_v2_processing_ledger.csv", "text/csv")

elif view == "实验对比":
    from v4_sections import render_experiment_intro
    render_experiment_intro(metrics)
    st.divider()
    st.markdown('<div class="hero">把每一种检出，与它的代价放在一起。</div><div class="sub">相同数据总体、人工注入台账和因果输入；所有阈值只在 2024 年选择。真实设备与极端真值指标留空。</div>', unsafe_allow_html=True)
    period = st.session_state["v4_insight_partition"]  # 与上方的交互对比保持同一资料分区
    rows = []
    for name, m in metrics["point_and_event_metrics"][period].items():
        rows.append({"方案": METHODS[name], "F1": m["f1"], "点召回": m["recall"], "未注入标记率（代理）": m["uninjected_proxy_flag_rate"], "事件覆盖": m["event_coverage"], "检出/总事件": f"{m['event_detected']}/{m['event_total']}", "漏事件": m["missed_events"], "已检出中位延迟 h": m["detected_only_median_delay_hours"]})
    table = pd.DataFrame(rows)
    st.dataframe(table.style.format({"F1": "{:.3f}", "点召回": "{:.1%}", "未注入标记率（代理）": "{:.2%}", "事件覆盖": "{:.1%}", "已检出中位延迟 h": "{:.1f}"}), hide_index=True, width="stretch")
    col1, col2 = st.columns([1.3, 1])
    with col1:
        st.subheader("分类型事件检出")
        typed = []
        for name in ["rules", "original_gate", "full"]:
            for kind, m in metrics["point_and_event_metrics"][period][name]["by_type"].items():
                typed.append({"方案": METHODS[name], "类型": TYPES[kind], "事件覆盖": m["event_detected"] / m["events"], "已检出": m["event_detected"], "总事件": m["events"]})
        st.altair_chart(alt.Chart(pd.DataFrame(typed)).mark_bar().encode(x=alt.X("类型:N", axis=alt.Axis(labelAngle=0)), xOffset="方案:N", y=alt.Y("事件覆盖:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%")), color=alt.Color("方案:N", scale=alt.Scale(domain=[METHODS["rules"], METHODS["original_gate"], METHODS["full"]], range=["#607c9d", "#bd9b74", "#44d3be"])), tooltip=["类型:N", "方案:N", "已检出:Q", "总事件:Q"]).properties(height=260, background="#101c2c").configure_axis(labelColor="#9aacbf", titleColor="#c6d3e4", gridColor="#233248").configure_legend(labelColor="#b6c8dc", titleColor="#c6d3e4").configure_view(stroke=None), width="stretch")
    with col2:
        st.subheader("同预算复核结果")
        b = pd.DataFrame(metrics["budget_metrics"])
        b = b[b.partition == period]
        if b.empty:
            st.info("旧时期只作模型诊断；预算评价使用验证期与新保留期。")
        else:
            shown_budget = b[["budget_per_day", "policy", "reviews", "covered_events", "events", "detected_only_median_delay_hours"]].copy()
            shown_budget["policy"] = shown_budget.policy.map({"binary_fifo": "FIFO", "score": "分数", "tiered": "三级"})
            shown_budget.columns = ["每日上限", "排序", "复核条数", "覆盖事件", "总事件", "延迟h"]
            st.dataframe(shown_budget.round(2), hide_index=True, width="stretch")
            st.caption("延迟为已覆盖事件的中位数（小时）；漏事件另列。")
    with st.expander("完整逐点、逐事件与稳定天气代理"):
        st.json(metrics["point_and_event_metrics"][period])
    supplement = ROOT / "reports/v2_innovation/budget_supplement"
    if supplement.exists():
        with st.expander("原二元标记基线 / 分类型固定预算"):
            st.caption("冻结结果的补充汇总，无重训、无阈值调整。原二元基线只收原门控标记，候选池与三级策略不同；上方主比较保持相同候选池。")
            original_budget = pd.read_csv(supplement / "original_binary_budget.csv")
            ob = original_budget[original_budget.partition == period][["daily_limit", "reviews", "covered_events", "total_events", "detected_only_median_delay_hours"]].copy()
            ob.columns = ["每日上限", "原二元复核条数", "覆盖事件", "总事件", "已覆盖中位延迟h"]
            st.dataframe(ob.round(2), hide_index=True, width="stretch")
            typed_budget = pd.read_csv(supplement / "per_type_fixed_budget.csv")
            tb = typed_budget[(typed_budget.partition == period) & (typed_budget.daily_limit == 3)][["variant", "kind", "detected_events", "total_events", "missed_events", "detected_only_median_delay_hours", "all_type_review_count"]].copy()
            tb["variant"] = tb.variant.map(METHODS)
            tb["kind"] = tb.kind.map(TYPES)
            tb.columns = ["方案", "类型", "覆盖事件", "总事件", "漏事件", "已覆盖中位延迟h", "全部类型复核数"]
            st.dataframe(tb.round(2), hide_index=True, width="stretch")
            st.download_button("↓ 下载分类型固定预算表", (supplement / "per_type_fixed_budget.csv").read_bytes(), "qijian_fixed_budget_by_type.csv", "text/csv")
    st.download_button("↓ 下载完整实验 JSON", (RUN / "metrics.json").read_bytes(), "qijian_v2_metrics.json", "application/json")
    st.download_button("↓ 下载逐事件结果 CSV", (RUN / "event_metrics.csv").read_bytes(), "qijian_v2_events.csv", "text/csv")

if view != "首页":
    st.divider()
    st.caption("气检 QX · 智慧气象观测质量分析")


if view == "扩展证据" and not current_report.exists():
    from v4_sections import render_extension
    render_extension(ROOT)
elif view == "漂移实验" and not current_report.exists():
    from v5_drift_page import render_v5_drift
    render_v5_drift(ROOT)
