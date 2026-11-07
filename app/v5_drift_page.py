"""QX-02 V5 read-only experiment dashboard; no formal alert is changed."""
from __future__ import annotations
import json
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

NAMES={'54511099999':'北京首都机场','54527099999':'天津','54527399999':'天津滨海机场'}


def render_v5_drift(root: Path):
    folder=root/'reports/v5_candidate'
    if not (folder/'selection.json').exists():
        st.error('V5实验结果缺失：运行 python scripts/run_v5_drift_experiment.py')
        return
    selection=json.loads((folder/'selection.json').read_text(encoding='utf8'))
    candidate=selection['accepted_validation_candidate']
    if not candidate:
        st.warning('验证期未找到合格的漂移候选方案；继续使用V2。')
        return
    labels={'validation':'2024验证期','diagnostic':'2025旧时期诊断','holdout':'2025已查看保留期'}
    st.markdown('<div class="v4-eyebrow">QX-02 · 漂移证据 / V5</div><div class="v4-hero">时间累积<span> · 站点基线</span></div>',unsafe_allow_html=True)
    st.caption('候选实验，不影响正式告警。2025资料为事后诊断，并非新的独立盲测。')
    period=st.selectbox('资料分区',list(labels),format_func=lambda x:labels[x])
    if period=='validation':
        m0=selection['baseline'];m1=candidate
        file=folder/'validation_v5_candidate_evidence.csv'
    else:
        report=json.loads((folder/'retrospective.json').read_text(encoding='utf8'))[period]
        m0=report['baseline'];m1=report['candidate_fixed_from_2024']
        file=folder/f'{period}_retrospective_v5_evidence.csv'
    c=st.columns(4)
    for column,title,old,new in zip(c,['漂移检出点','漂移事件','全部故障 F1','代理标记率'],
        [f'{m0["drift_hits"]}/{m0["drift_points"]}',f'{m0["drift_events"]}/6',f'{m0["f1"]:.3f}',f'{m0["proxy_rate"]:.2%}'],
        [f'{m1["drift_hits"]}/{m1["drift_points"]}',f'{m1["drift_events"]}/6',f'{m1["f1"]:.3f}',f'{m1["proxy_rate"]:.2%}']):
        with column:
            st.markdown(f'<div class="v4-stat"><div class="v4-stat-name">{title}</div><div class="v4-stat-number" style="font-size:23px">{old} → <span style="color:#57d4bd">{new}</span></div></div>',unsafe_allow_html=True)
    frame=pd.read_csv(file,dtype={'station_id':str})
    frame.time=pd.to_datetime(frame.time,utc=True)
    charts=st.tabs(['漂移事件','站点比较','阈值扫描'])
    with charts[0]:
        stn=st.selectbox('气象站',sorted(frame.station_id.unique()),format_func=lambda x:NAMES.get(x,x))
        site=frame[frame.station_id==stn].sort_values('time')
        events=site.loc[site.fault_label=='drift','injection_event'].dropna().unique()
        if len(events):
            event=st.selectbox('人工注入事件',events)
            selected=site[site.injection_event==event]
            vis=site[(site.time>=selected.time.min()-pd.Timedelta(hours=24)) & (site.time<=selected.time.max()+pd.Timedelta(hours=8))]
            line=alt.Chart(vis).transform_fold(['neighbor_residual','baseline_c_v5'],as_=['指标','温差']).mark_line(strokeWidth=2).encode(
                x=alt.X('time:T',title='UTC时间'),y=alt.Y('温差:Q',title='邻站残差 / 历史基线（℃）'),
                color=alt.Color('指标:N',scale=alt.Scale(domain=['neighbor_residual','baseline_c_v5'],range=['#4dd5c1','#d6b278'])),
                tooltip=['time:T','指标:N',alt.Tooltip('温差:Q',format='.2f')]).properties(height=240)
            st.altair_chart(line.interactive(),width='stretch')
            score=alt.Chart(vis).mark_line(color='#8cabee').encode(x='time:T',y=alt.Y('score_ewma_v5:Q',title='EWMA累计分数'),tooltip=['time:T','score_ewma_v5:Q'])
            rule=alt.Chart(pd.DataFrame({'threshold':[candidate['threshold']]})).mark_rule(strokeDash=[4,3],color='#d6b278').encode(y='threshold:Q')
            hit=alt.Chart(vis[vis.v5_combined_candidate]).mark_circle(size=70,color='#ed957a').encode(x='time:T',y='score_ewma_v5:Q',tooltip=['time:T','fault_label:N'])
            st.altair_chart((score+rule+hit).properties(height=210).interactive(),width='stretch')
        else: st.info('这个站点没有人工漂移事件。')
    with charts[1]:
        rows=[]
        for s,g in frame.groupby('station_id'):
            drift=g[g.fault_label=='drift']
            if len(drift):
                rows.extend([{'站点':NAMES.get(s,s),'方案':'V2','召回率':drift.flag_full.mean()},
                             {'站点':NAMES.get(s,s),'方案':'V5候选','召回率':drift.v5_combined_candidate.mean()}])
        if rows:
            st.altair_chart(alt.Chart(pd.DataFrame(rows)).mark_bar().encode(
                y='站点:N',x=alt.X('召回率:Q',axis=alt.Axis(format='%')),xOffset='方案:N',
                color=alt.Color('方案:N',scale=alt.Scale(domain=['V2','V5候选'],range=['#8da0bd','#4dd5c1'])),
                tooltip=['站点:N','方案:N',alt.Tooltip('召回率:Q',format='.1%')]).properties(height=260),width='stretch')
    with charts[2]:
        scan=pd.read_csv(folder/'validation_threshold_scan.csv')
        st.altair_chart(alt.Chart(scan).mark_circle(size=125).encode(
            x=alt.X('proxy_rate:Q',title='未注入代理标记率',axis=alt.Axis(format='.0%')),
            y=alt.Y('drift_hits:Q',title='漂移检出点'),color='lane:N',
            tooltip=['lane:N','threshold:Q','drift_hits:Q','drift_events:Q','f1:Q']).properties(height=270).interactive(),width='stretch')
    st.download_button('导出实验数据',file.read_bytes(),file.name,mime='text/csv')
    st.caption('2024验证选择EWMA阈值3.0；正式上线仍需新的独立测试。')
