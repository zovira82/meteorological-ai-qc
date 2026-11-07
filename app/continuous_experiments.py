"""Pages backed by the current four-station archive and its frozen evaluation."""
from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from ui_shell import page_heading, stat, plot, navigate


STATIONS = {
    'CHI0000ZBAD': '北京大兴', 'CHI0000ZBTJ': '天津滨海',
    'CHI0000ZBSJ': '石家庄正定', 'METAR_ZBAA': '北京首都',
}
TYPES = {'stuck': '连续相同读数', 'drift': '缓慢偏移', 'spike': '突变', 'unit': '单位异常'}
ARCHIVE = Path('data/continuous_four_station_2023_2026')
REPORT = Path('reports/continuous_four_station_20261029')


@st.cache_data(show_spinner=False)
def _predictions(path: str, stamp: int):
    frame = pd.read_csv(path, low_memory=False)
    frame['time'] = pd.to_datetime(frame.time, utc=True)
    return frame


def _result(root: Path):
    path = root / REPORT / 'real_background_predictions.csv'
    return _predictions(str(path), path.stat().st_mtime_ns)


def _event_table(report: dict):
    rows = []
    for key, label in [('validation', '2025 年验证'), ('test', '2026 年 1—9 月测试')]:
        item = report[key]
        rows.append({'时段': label, '观测数': item['rows'],
                     '注入事件': item['events'], '检出事件': item['events_detected'],
                     '事件覆盖率': item['events_detected'] / item['events'],
                     '未注入记录标记率': item['uninjected_flag_rate']})
    return pd.DataFrame(rows)


def render_current_experiment(view: str, root: Path, manifest: dict):
    report = json.loads((root / REPORT / 'evaluation.json').read_text(encoding='utf-8'))
    audit = json.loads((root / ARCHIVE / 'audit.json').read_text(encoding='utf-8'))

    if view == '项目总览':
        page_heading('项目总览', '2023 年 1 月 1 日至 2026 年 9 月 30 日，四站逐时观测的整理、质检与复核。')
        total = sum(audit['retained_rows'].values())
        expected = audit['expected_hours_per_station'] * audit['station_count']
        a, b, c = st.columns(3)
        for box, label, value, note in [
            (a, '实际观测', f'{total:,} 条', '四站源报告'),
            (b, '缺报时次', f'{expected-total:,}', f'应有 {expected:,} 站点小时'),
            (c, '气温质检输入', f"{report['real_background']['rows']:,} 条", '有气温的记录'),
        ]:
            with box: stat(label, value, note)
        st.markdown('<div class="archive-section-label">项目要解决什么</div>', unsafe_allow_html=True)
        left, right = st.columns(2, gap='large')
        with left:
            st.markdown('<div class="archive-panel"><h3>识别异常，保留真实天气</h3><p>逐时气温受到天气过程、站点位置和报告精度共同影响。单看一条读数，突变可能是真实天气，也可能是记录错误。系统结合物理范围、时间连续性和邻站参考筛出需要关注的观测，保留原值供复核。</p></div>', unsafe_allow_html=True)
        with right:
            st.markdown('<div class="archive-panel"><h3>给出可追溯的判断依据</h3><p>待核查记录会连同本站前后变化、邻站温差、规则触发和模型分数展示。复核人可以保存自己的结论；软件不会悄悄改写原始观测。历史观测中的告警只是待核查线索，不能当作已证实的设备故障。</p></div>', unsafe_allow_html=True)
        st.markdown('<div class="archive-section-label">从资料到复核</div>', unsafe_allow_html=True)
        st.markdown('<div class="archive-flow"><div><b>01 · 整理资料</b><span>四站统一到 UTC 整点；缺报保留为空，不插值造数。</span></div><div><b>02 · 检测与举证</b><span>物理规则、时间变化与邻站证据共同生成待核查记录。</span></div><div><b>03 · 人工复核</b><span>查看原值和证据，记录结论，再导出结果与回执。</span></div></div>', unsafe_allow_html=True)
        st.markdown('<div class="archive-section-label">实验怎样使用这些资料</div>', unsafe_allow_html=True)
        st.write(f"2023—2024 年的 {report['train_rows']:,} 条有气温记录用于训练；2025 年 {report['validation_rows']:,} 条用于选择参数；2026 年 1—9 月 {report['test_rows']:,} 条留作跨期测试。训练、验证和测试按时间分开。")
        st.write('为检验卡死、缓慢偏移、突变和单位异常的检出能力，实验在历史观测的副本上注入已知故障；这些注入记录不是现场设备故障。系统展示的四站历史资料、实验注入数据和人工复核结论各有不同用途。')
        a, b = st.columns(2)
        with a: st.button('查看实验评估', on_click=navigate, args=('实验评估',), width='stretch')
        with b: st.button('查看数据来源与缺测', on_click=navigate, args=('数据溯源',), width='stretch')

    elif view == '历史案例':
        page_heading('历史案例', '按站点和年份查看冻结的历史检测结果，并对照本站与邻站的同期变化。')
        st.info('这里展示的是实际历史观测中的待核查线索。没有人工注入故障，也没有已核验的设备故障真值；模型标记不等于最终结论。')
        result = _result(root)
        a, b = st.columns(2)
        with a: station = st.selectbox('站点', list(STATIONS), format_func=STATIONS.get, key='archive_case_station')
        with b: year = st.selectbox('年份', [2023, 2024, 2025, 2026], index=3, key='archive_case_year')
        cases = result[(result.station_id == station) & (result.time.dt.year == year) & (result.lane != 'retain')].sort_values('priority', ascending=False)
        if cases.empty:
            st.info('该站该年没有保存的待核查记录。')
            return
        st.caption(f'该站该年共有 {len(cases):,} 条待核查记录；下方按优先级展示前 120 条。')
        cases = cases.head(120).copy()
        cases['显示'] = cases.time.dt.strftime('%Y-%m-%d %H:%M UTC') + ' · ' + cases.lane_label.astype(str)
        idx = st.selectbox('选择记录', list(cases.index), format_func=lambda i: cases.loc[i, '显示'], key='archive_case_row')
        row = cases.loc[idx]
        around = result[(result.station_id == station) & result.time.between(row.time - pd.Timedelta(hours=48), row.time + pd.Timedelta(hours=12))]
        around = around[['time', 'temp_c', 'neighbor_temp_v2']].melt('time', var_name='来源', value_name='气温').dropna()
        around['来源'] = around['来源'].replace({'temp_c': '本站', 'neighbor_temp_v2': '邻站参考'})
        st.subheader(f'{STATIONS[station]} · {row.time:%Y-%m-%d %H:%M} UTC')
        st.caption(f'{row.lane_label} · {row.suspected_type} · 原始气温 {row.temp_c:.1f} °C')
        chart = alt.Chart(around).mark_line(point=True).encode(
            x=alt.X('time:T', title='时间 UTC', scale=alt.Scale(type='utc')),
            y=alt.Y('气温:Q', title='气温 °C', scale=alt.Scale(zero=False)),
            color='来源:N', tooltip=['time:T', '来源:N', alt.Tooltip('气温:Q', format='.1f')])
        plot(chart, 330)
        st.write(f'邻站温差：{row.neighbor_residual:+.1f} °C' if pd.notna(row.neighbor_residual) else '该时点无可用邻站温差。')
        st.write(f'模型分数：{row.model_probability:.3f}；连续相同读数：{row.run_hours:.1f} 小时；空间支持：{row.support_index:.1%}。')

    elif view == '实验评估':
        page_heading('实验评估', '在按时间分开的验证集和测试集上，比较四类已知注入故障的检出情况。')
        st.write('实验以真实逐时观测为背景，只在副本中改动部分气温读数。2025 年用于选择阈值，2026 年 1—9 月作为跨期测试；以下“检出”均指已知注入事件，不能直接推断真实设备故障的检出率。')
        table = _event_table(report)
        a, b, c = st.columns(3)
        test = report['test']
        for box, label, value, note in [
            (a, '跨期测试事件', str(test['events']), '2026 年 1—9 月'),
            (b, '检出事件', str(test['events_detected']), f"覆盖 {test['events_detected']/test['events']:.1%}"),
            (c, '未注入记录标记率', f"{test['uninjected_flag_rate']:.2%}", '复核工作量参考'),
        ]:
            with box: stat(label, value, note)
        st.markdown('<div class="archive-section-label">验证与跨期测试</div>', unsafe_allow_html=True)
        st.dataframe(table.style.format({'事件覆盖率': '{:.1%}', '未注入记录标记率': '{:.2%}'}), hide_index=True, width='stretch')
        st.caption('事件覆盖率：一个注入事件中至少一条被修改的记录进入检测结果，即计为该事件检出。单点检出率与事件覆盖率并非同一指标。')
        typed = []
        for key, label in [('validation', '2025 年验证'), ('test', '2026 年 1—9 月测试')]:
            for kind in TYPES:
                subset = [x for x in report[key]['event_details'] if x['kind'] == kind]
                typed.append({'时段': label, '故障类型': TYPES[kind], '覆盖率': sum(x['detected'] for x in subset) / len(subset)})
        st.markdown('<div class="archive-section-label">按故障类型查看</div>', unsafe_allow_html=True)
        chart = alt.Chart(pd.DataFrame(typed)).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X('覆盖率:Q', scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format='%')),
            y=alt.Y('故障类型:N', sort=list(TYPES.values())), color='时段:N', xOffset='时段:N',
            tooltip=['时段:N', '故障类型:N', alt.Tooltip('覆盖率:Q', format='.1%')])
        plot(chart, 300)
        drift_validation = next(x for x in typed if x['时段'] == '2025 年验证' and x['故障类型'] == TYPES['drift'])
        drift_test = next(x for x in typed if x['时段'] == '2026 年 1—9 月测试' and x['故障类型'] == TYPES['drift'])
        st.warning(f"缓慢偏移仍是薄弱项：验证集事件覆盖率 {drift_validation['覆盖率']:.1%}，跨期测试 {drift_test['覆盖率']:.1%}。图中的高覆盖类型不能掩盖这项不足。")
        with st.expander('查看缓慢偏移的逐事件记录'):
            st.caption('每行是注入到观测副本中的一段缓慢偏移；“检测到事件”只表示该段至少有一个修改点被标记。')
            _drift_detail(root, report)

    elif view == '数据溯源':
        page_heading('数据溯源', '从原始文件到统一逐时表，说明每个站点的数据来源、缺测与校验记录。')
        total = sum(audit['retained_rows'].values())
        expected = audit['expected_hours_per_station'] * audit['station_count']
        a, b, c = st.columns(3)
        for box, label, value in [(a, '原始文件', '27 份'), (b, '源报告', f'{total:,} 条'),
                                  (c, '未取得的站点小时', f'{expected-total:,}')]:
            with box: stat(label, value)
        st.markdown('<div class="archive-section-label">资料来源与处理</div>', unsafe_allow_html=True)
        st.write('北京大兴、天津滨海和石家庄正定使用 NOAA GHCNh 逐时资料；北京首都使用 Ogimet 历史 METAR。四站统一按 UTC 整点整理，保留原始来源标记。缺报时次保持为空，不插值；另有一条源报告缺少气温，因此可用于气温质检的记录为 130,358 条。')
        station_rows = [{'站点': STATIONS[k], '保留报告': v,
                         '有气温的报告': audit['temperature_rows'][k],
                         '时间覆盖率': v / audit['expected_hours_per_station']}
                        for k, v in audit['retained_rows'].items()]
        st.dataframe(pd.DataFrame(station_rows).style.format({'时间覆盖率': '{:.2%}'}), hide_index=True, width='stretch')
        st.markdown('<div class="archive-section-label">逐月覆盖情况</div>', unsafe_allow_html=True)
        coverage = pd.read_csv(root / ARCHIVE / 'coverage_by_month.csv')
        coverage['站点'] = coverage.station_id.map(STATIONS)
        coverage['覆盖率'] = coverage.observed_hours / coverage.expected_hours
        coverage['缺报小时'] = coverage.expected_hours - coverage.observed_hours
        months = sorted(coverage.month.unique().tolist())
        chart = alt.Chart(coverage).mark_rect(stroke='#101c2c', strokeWidth=1.5).encode(
            x=alt.X('month:N', title='月份', sort=months,
                    axis=alt.Axis(labelAngle=-30, values=months[::3], labelOverlap=False)),
            y=alt.Y('站点:N', title=None, sort=list(STATIONS.values()), axis=alt.Axis(labelPadding=10)),
            color=alt.Color('覆盖率:Q', scale=alt.Scale(domain=[0, 1], scheme='tealblues'),
                            legend=alt.Legend(orient='top', format='.0%', gradientLength=240)),
            tooltip=['站点:N', alt.Tooltip('month:N', title='月份'),
                     alt.Tooltip('observed_hours:Q', title='取得报告'),
                     alt.Tooltip('expected_hours:Q', title='应有时次'), '缺报小时:Q',
                     alt.Tooltip('覆盖率:Q', format='.2%')])
        plot(chart, 340)
        st.caption(f'四行对应四个站，横向包含 {len(months)} 个月，每格代表一个站点月。悬停可查看取得报告数和缺报小时；各格覆盖率为 {coverage["覆盖率"].min():.2%}—{coverage["覆盖率"].max():.0%}。')
        with st.expander('下载记录与文件校验值'):
            receipts = pd.read_json(root / ARCHIVE / 'download_receipts.json')
            st.dataframe(receipts[['file', 'bytes', 'sha256', 'url']], hide_index=True, width='stretch')
            st.json({'统一资料 SHA256': audit['normalized_sha256'], '时间网格 SHA256': audit['common_hourly_grid_sha256'],
                     '缺测站点小时': expected-total, '气温缺测源报告': total-report['real_background']['rows']})


def _drift_detail(root: Path, report: dict):
    """Show the drift ledger within the evaluation page."""
    rows = []
    for key, label in [('validation', '2025 年'), ('test', '2026 年 1—9 月')]:
        ledger = json.loads((root / REPORT / f'{key}_injection_events.json').read_text(encoding='utf-8'))
        found = {x['event_id']: x['detected'] for x in report[key]['event_details']}
        for e in ledger:
            if e['kind'] == 'drift':
                rows.append({'时段': label, '站点': STATIONS[e['station_id']], '开始 UTC': e['onset_utc'],
                             '结束 UTC': e['end_utc'], '修改读数': e['changed_points'], '检测到事件': '是' if found[e['event_id']] else '否'})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')
