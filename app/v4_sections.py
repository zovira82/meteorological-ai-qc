"""AIC competition-facing V4 pages; read-only views of frozen V2/V3 evidence.

These pages deliberately don't modify data, models, or experiment artifacts.
The actual Streamlit review functionality stays in v2_workbench.py.
"""
from __future__ import annotations

from html import escape
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from qijian.v4_summary import summarize_v2

COLOR = {"main": "#4dd5c1", "muted": "#829ab6", "gold": "#e7b779", "blue": "#7ca3e2", "red": "#e28a88"}
POLICIES = {"binary_fifo": "先来先复核", "score": "风险分数排序", "tiered": "三级分流"}
METHODS = {"rules": "物理与变化率规则", "original_gate": "原门控", "full": "完整方案", "without_qx01": "去QX-01", "without_qx02": "去QX-02", "without_precision": "去精度感知", "qx01": "QX-01", "qx02_only": "QX-02", "without_timeliness": "去时效权重"}
TYPES = {"stuck": "卡死", "drift": "漂移", "spike": "突刺", "unit": "单位错换"}


def _metric(title: str, number: str, detail: str):
    st.markdown(
        f'<div class="v4-stat"><div class="v4-stat-name">{escape(title)}</div>'
        f'<div class="v4-stat-number">{escape(number)}</div>'
        f'<div class="v4-stat-note">{escape(detail)}</div></div>',
        unsafe_allow_html=True,
    )


def _section(title: str, subtitle: str = ""):
    st.markdown(f'<div class="v4-head">{escape(title)}</div><div class="v4-description">{escape(subtitle)}</div>', unsafe_allow_html=True)


def render_overview(metrics: dict, root: Path) -> None:
    v = summarize_v2(metrics)
    b = v["budget"]
    st.markdown(
        '<div class="v4-eyebrow">AIC · 智慧气象主题赛</div>'
        '<div class="v4-hero">观测异常值得关注，<span>真实极端也值得保留。</span></div>'
        '<div class="v4-intro">气检将气象观测的物理规则、机器学习、邻站证据和人工复核任务连接起来。'
        '不自动删改极端读数，而是展示疑点、依据与可追溯的复核结论。</div>',
        unsafe_allow_html=True,
    )
    a, bb, c, d = st.columns(4)
    with a: _metric("使用的气象观测站", "3站", "NOAA真实历史资料 · 并非全国站网")
    with bb: _metric("V2独立评价样本", "3,002条", "2025年7—8月 · 真实背景 + 故障注入")
    with c: _metric("人工注入事件检出", f'{v["full_event_detected"]}/{v["injected_event_total"]}', "完整告警 · 不能称真实故障检出")
    with d:
        extra = b["extra_events"] if b else 0
        _metric("同预算额外覆盖事件", f'+{extra}个', "三级队列 vs 分数排序 · 每日3条")

    _section("从一条观测到一张可追溯回执", "下面是已经实现的处理链条；点击“案例复核”可以真正操作、生成和下载测试回执。")
    items = [
        ("01", "观测输入", "NOAA原始记录、来源、时间与单位"),
        ("02", "规则与AI判别", "物理约束、随机森林风险分数"),
        ("03", "多证据解释", "邻站一致性、卡死及漂移线索"),
        ("04", "有限名额复核", "三级队列、人工结论、版本哈希"),
    ]
    cols = st.columns(4)
    for col, (no, title, body) in zip(cols, items):
        with col:
            st.markdown(f'<div class="v4-process"><small>{no}</small><b>{title}</b><p>{body}</p></div>', unsafe_allow_html=True)

    left, right = st.columns([1.1, 1], gap="large")
    with left:
        _section("为什么需要这套系统？", "把最关键的业务矛盾变成可查看的证据。")
        st.markdown("**真实极端，不等于仪器出错。** 高温可能来自真实天气过程，也可能是单位错换；不能只靠罕见程度删掉观测。")
        st.markdown("**数值正常，不等于仪器正常。** 卡死和慢漂移可能长期不越界，却偏离邻站和自身历史变化。")
        st.markdown("**候选过多，需要排序。** 有限复核名额下，系统不只输出一个异常分数，还说明应该优先查看什么。")
        st.info("使用建议：先到『案例复核』选择真实背景；再选人工故障挑战；最后到『实验对比』核查性能与代价。")
    with right:
        _section("关键成果，同时呈现代价", "全部读取冻结的V2实验结果，而非新的模型训练成绩。")
        data = pd.DataFrame([
            {"方案": "物理规则", "点召回": v["rules"]["recall"], "未注入标记率": v["rules"]["uninjected_proxy_flag_rate"]},
            {"方案": "完整方案", "点召回": v["full"]["recall"], "未注入标记率": v["full"]["uninjected_proxy_flag_rate"]},
            {"方案": "去QX-01", "点召回": v["without_qx01"]["recall"], "未注入标记率": v["without_qx01"]["uninjected_proxy_flag_rate"]},
        ])
        chart = alt.Chart(data).mark_circle(opacity=0.88, size=270).encode(
            x=alt.X("未注入标记率:Q", axis=alt.Axis(format=".0%", title="未注入代理标记率（越低越好）")),
            y=alt.Y("点召回:Q", axis=alt.Axis(format=".0%", title="人工注入故障点召回率")),
            color=alt.Color("方案:N", scale=alt.Scale(domain=["物理规则", "完整方案", "去QX-01"], range=[COLOR["muted"], COLOR["main"], COLOR["gold"]])),
            tooltip=["方案:N", alt.Tooltip("点召回:Q", format=".2%"), alt.Tooltip("未注入标记率:Q", format=".2%")],
        ).properties(height=268)
        st.altair_chart(chart.interactive(), width="stretch")
        st.caption("规则基线召回更高，完整方案未注入标记率更低；现有结果不能证明完整方案所有指标最优。")

    _section("三项核心技术", "极端候选保护、故障提示和预算复核。")
    for col, name, summary, evidence in zip(
        st.columns(3),
        ["QX-01 · 极端候选保护", "QX-02 · 隐蔽故障提示", "QX-03 · 预算复核闭环"],
        ["从邻站、时效、覆盖和历史持续性解释罕见读数。", "用量化精度与因果残差辨识卡死、漂移线索。", "有限预算下优先派单，并追加版本化人工回执。"],
        ["降低标记负担，但存在漏检取舍。", "卡死有效；慢漂移早期识别仍薄弱。", "每日3条、均复核140条时覆盖20→23事件。"],
    ):
        with col:
            st.markdown(f'<div class="v4-feature"><b>{escape(name)}</b><p>{escape(summary)}</p><em>{escape(evidence)}</em></div>', unsafe_allow_html=True)


def render_experiment_intro(metrics: dict):
    _section("不止看准确率，还要看标记代价与复核覆盖", "图表由冻结的逐点和队列结果计算，下面原有完整实验页仍提供所有基线、消融和导出。")
    mode = st.selectbox("比较的实验资料", ["holdout", "validation", "diagnostic"],
        format_func=lambda k: {"holdout": "V2独立保留期（2025年7—8月）", "validation": "验证期（2024年5—6月）", "diagnostic": "旧时期诊断（非独立测试）"}[k], key="v4_insight_partition")
    methods = [x for x in ["rules", "original_gate", "full", "without_qx01", "without_qx02", "without_precision"] if x in metrics["point_and_event_metrics"][mode]]
    picked = st.multiselect("选择要比较的方案", methods, default=["rules", "full", "without_qx01"], format_func=lambda k: METHODS[k], key=f"v4_picked_{mode}")
    if not picked:
        st.info("至少选择一个方案，才能显示实验对比图。")
        return
    tbl = []
    for key in picked:
        m = metrics["point_and_event_metrics"][mode][key]
        tbl += [dict(方案=METHODS[key], F1=m["f1"], 点召回=m["recall"], 未注入代理标记率=m["uninjected_proxy_flag_rate"], 事件覆盖=m["event_coverage"])]
    df = pd.DataFrame(tbl)
    a, b = st.columns([1.4, 1], gap="large")
    with a:
        long = df.melt(id_vars="方案", value_vars=["F1", "点召回", "未注入代理标记率", "事件覆盖"], var_name="指标", value_name="数值")
        bars = alt.Chart(long).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("方案:N", axis=alt.Axis(labelAngle=-20, title=None)),
            xOffset="指标:N", y=alt.Y("数值:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%")),
            color=alt.Color("指标:N", scale=alt.Scale(domain=["F1", "点召回", "未注入代理标记率", "事件覆盖"],range=[COLOR["blue"],COLOR["main"],COLOR["red"],COLOR["gold"]])),
            tooltip=["方案:N", "指标:N", alt.Tooltip("数值:Q",format=".2%")],
        ).properties(height=285)
        st.altair_chart(bars, width="stretch")
    with b:
        st.markdown("**同一总体，不同判断目标**")
        st.markdown("- **点召回**：注入故障过程中有多少个点被发现。")
        st.markdown("- **事件覆盖**：24个人工注入事件中有多少至少命中一次。")
        st.markdown("- **未注入标记率**：未注入数据的代理指标，不是经过专家核验的误报率。")
        st.markdown("- **F1**：精确率与召回率的综合衡量，不能取代业务价值判断。")
        st.caption("不同的指标不能简单相加成一个没有依据的总得分。")

    # Show what the training pipeline actually did, without inventing learning curves.
    _section("模型是怎样训练、验证和冻结的？", "没有保存逐轮训练损失曲线，就不生成虚构的Loss曲线。")
    for col, no, label, detail in zip(st.columns(4),["训练","验证","冻结","评价"],
            ["2023年5—6月", "2024年5—6月", "2026年10月16日", "2025年7—8月"],
            ["随机森林 · 人工故障注入特征训练", "只在验证期选择门槛", "版本哈希与门槛固定", "冻结后首次进行保留期评价"]):
        with col: st.markdown(f'<div class="v4-process"><small>{no}</small><b>{label}</b><p>{detail}</p></div>', unsafe_allow_html=True)

    available = [x for x in metrics["budget_metrics"] if x["partition"] == mode]
    if not available:
        st.info("该分区没有独立预算队列结果；不补造队列效果数据。")
        return
    _section("相同每日名额，哪种复核安排覆盖更多事件？", "按固定时间槽派单，每次仅使用已到达的记录；不同方案实际复核条数必须一同检查。")
    budget = st.select_slider("每日复核上限 · 条", options=[1,3,6], value=3, key="v4_budget")
    rows = [r for r in available if r["budget_per_day"] == budget and r["policy"] in POLICIES]
    dfb = pd.DataFrame([dict(策略=POLICIES[r["policy"]], 覆盖事件=r["covered_events"], 实际复核=r["reviews"], 已覆盖事件中位延迟=r["detected_only_median_delay_hours"], 漏事件=r["missed_events"]) for r in rows])
    q1, q2 = st.columns([1.5,1],gap="large")
    with q1:
        st.altair_chart(alt.Chart(dfb).mark_bar(cornerRadiusEnd=6).encode(
            x=alt.X("覆盖事件:Q", scale=alt.Scale(domain=[0,24]), axis=alt.Axis(tickMinStep=2, title="覆盖人工注入事件数（总24）")),
            y=alt.Y("策略:N", sort=["先来先复核","风险分数排序","三级分流"], title=None),
            color=alt.Color("策略:N", scale=alt.Scale(domain=["先来先复核","风险分数排序","三级分流"], range=[COLOR["muted"],COLOR["gold"],COLOR["main"]]), legend=None),
            tooltip=["策略:N","覆盖事件:Q","实际复核:Q",alt.Tooltip("已覆盖事件中位延迟:Q",format=".1f"),"漏事件:Q"],
        ).properties(height=215),width="stretch")
    with q2:
        st.dataframe(dfb,hide_index=True,width="stretch")
        st.caption("已覆盖事件延迟的中位数针对各方案各自覆盖到的事件计算，不能直接解释为相同事件提前了多少小时。")
    if mode == "holdout" and budget == 3:
        st.success("V2同预算核心结果：分数排序与三级分流均实际复核140条，分别覆盖20/24和23/24个人工注入事件。")


def render_extension(root: Path):
    folder = root / "reports/v3_evidence"
    heat_path, drift_path = folder/"heatwave_evidence.json", folder/"drift.json"
    if not heat_path.exists() or not drift_path.exists():
        st.warning("V3证据结果文件尚未生成；请先核查reports/v3_evidence目录。")
        return
    heat, drift = [json.loads(p.read_text(encoding="utf-8")) for p in (heat_path,drift_path)]
    _section("V3扩展：真实过程与慢漂移挑战", "北京高温记录与冬季人工漂移事件。")
    htab, dtab = st.tabs(["北京高温历史过程", "冬季慢漂移挑战"])
    with htab:
        a, b = st.columns([1,1.5])
        with a:
            _metric("2023年6月22日高温候选",f'{heat["selected_candidate_rows"]}条',"区域高温公开报道有佐证；逐点真值未独立核验")
            st.write("北京区域高温报道与NOAA站点记录放在一起分析，但不可用区域报道替代对每条气温的仪器核验。")
            for item in heat.get("evidence", []):
                if item.get("url"):
                    st.markdown(f'公开报道：[来源链接]({item["url"]}) · {escape(str(item.get("status", "")))}')
        with b:
            candidates = folder/"heatwave_candidates.csv"
            if candidates.exists():
                data = pd.read_csv(candidates,dtype={"station_id":str})
                useful = [x for x in ["station_id","time","temp_c","flag_full","flagged"] if x in data.columns]
                st.dataframe(data[useful] if useful else data,hide_index=True,width="stretch",height=280)
                st.download_button("下载高温候选记录",candidates.read_bytes(),"qijian_heatwave_candidates.csv","text/csv")
    with dtab:
        st.markdown("**独立挑战：2025年1—2月历史天气背景，12个慢漂移人工注入事件。**")
        b = drift.get("budgets",[])
        if b:
            df = pd.DataFrame(b)
            st.dataframe(df,hide_index=True,width="stretch")
        with st.expander("查看逐事件挑战详情"):
            st.json(drift.get("events",[]))
