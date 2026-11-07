"""V6 operational quality-control console. All existing V1–V5 views remain available.

Saved historical predictions are frozen and labeled as such; uploaded normalized CSVs
are assessed on demand by the trusted V2 model. No simulated ground truth is inferred.
"""
from __future__ import annotations
import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from qijian.v6_console_engine import qc_from_source, sample_csv
from qijian.v2_review_policy import receipt, append_receipt, DECISIONS

STATIONS = {'54511099999':'北京首都机场','54527099999':'天津站','54527399999':'天津滨海机场'}
LANES = {'hard':'硬约束异常','review':'疑似需复核','candidate':'极端候选待核验','retain':'常规保留'}
TYPES = {'stuck':'卡死','drift':'漂移','spike':'突刺','unit':'单位异常','normal':'未注入','unverified':'未经核验'}
C = {'hard':'#ef8f88','review':'#e9b76d','candidate':'#80a8f3','retain':'#3fc8b4'}


def _plot(chart:alt.Chart, height:int=250):
    st.altair_chart(chart.properties(height=height,background='#101e30').configure_axis(labelColor='#aabed0',titleColor='#aabed0',gridColor='#26374c').configure_legend(labelColor='#d9e8f3',titleColor='#d9e8f3').configure_view(stroke=None),width='stretch')


def render_quality_control(root:Path,manifest:dict):
    st.markdown('''<div style="display:flex;justify-content:space-between;align-items:center;margin-top:14px">
      <div><div style="font-size:12px;letter-spacing:3px;color:#51cbb6">OBSERVATION QUALITY CONTROL</div>
      <div style="font-size:35px;font-weight:780;margin-top:4px">智能质检台</div></div>
      <div style="border:1px solid #27605e;border-radius:16px;padding:10px 14px;color:#8be8d2">● 质检引擎就绪</div></div>''',unsafe_allow_html=True)
    b1,b2=st.columns([2.2,1],gap='medium')
    with b1:
        mode=st.radio('数据来源',['NOAA真实观测 · 冻结结果','人工故障挑战 · 冻结结果','上传CSV · 运行模型'],horizontal=True,key='qc_mode')
    with b2:
        st.caption('时间均为UTC · 原始观测不改写')
    file_bytes=None
    if mode=='上传CSV · 运行模型':
        uploader=st.file_uploader('上传规范CSV（需station_id、带时区time及至少一项气象观测）',type=['csv'],key='qc_upload')
        file_bytes=uploader.getvalue() if uploader else None
        st.download_button('↓ 下载示例CSV（含1条人工异常）',sample_csv(),'气检_上传格式示例_模拟数据.csv','text/csv',key='qc_sample_csv')
        st.caption('本地推理 · ≤20,000行 / 20站 / 20MB')
    act1,act2,act3=st.columns([1.15,1.0,3.25],gap='small')
    with act1:
        run=st.button('◉ 开始质检' if mode=='上传CSV · 运行模型' else '◉ 查看检测结果',type='primary',width='stretch',key='qc_run')
    with act2:
        st.button('↗ 进入案例复核',width='stretch',on_click=lambda:st.session_state.update(workspace_view='案例复核'))
    with act3:
        st.caption('上传CSV执行真实随机森林+物理规则+多证据检测；历史案例读取冻结检测结果。')
    if run:
        try:
            with st.spinner('计算时序、邻站与规则证据…' if mode.startswith('上传') else '读取冻结检测结果…'):
                data,meaning,data_sha=qc_from_source(root,mode,file_bytes)
            st.session_state['qc_data']=data
            st.session_state['qc_source']=meaning
            st.session_state['qc_mode_loaded']=mode
            st.session_state['qc_data_sha']=data_sha
        except (ValueError,OSError,KeyError,TypeError) as exc:
            st.error(f'质检失败：{exc}')
            return
    if 'qc_data' not in st.session_state:
        st.markdown('''<div style="padding:40px 30px;margin:24px 0;border:1px solid #285369;border-radius:18px;background:linear-gradient(120deg,#13354a,#102137)">
        <div style="font-size:36px;font-weight:730">上传观测，发现异常。</div>
        <div style="margin:12px 0 0;color:#a8bdcd">选择数据来源，点击「开始质检」查看异常记录与多维证据。</div></div>''',unsafe_allow_html=True)
        return
    data=st.session_state.qc_data
    meaning=st.session_state.qc_source
    if st.session_state.get('qc_mode_loaded')!=mode:
        st.warning('已切换数据来源。请点击「开始质检」加载新结果。')
        return
    st.caption(meaning)
    if st.button('◈ 进入多维分析 · 热力图 / 特征矩阵 / 检测报告',width='stretch',key='qc_analytics_jump'):
        st.session_state.workspace_view='多维分析'
        st.rerun()
    if data.empty:
        st.info('没有可检测记录。');return
    # filtered data is for inspection only; results were calculated on entire chronological dataset.
    f1,f2,f3,f4=st.columns([1.2,1.2,1.15,1.2],gap='medium')
    ids=sorted(data.station_id.astype(str).unique())
    with f1: selected=st.selectbox('站点',['全部站点']+ids,format_func=lambda x:STATIONS.get(str(x),x),key='qc_station')
    with f2: lane=st.selectbox('质检结论',['全部结论']+list(LANES),format_func=lambda x:LANES.get(x,x),key='qc_lane')
    with f3: kind=st.selectbox('疑似类型',['全部类型']+sorted(data.suspected_type.dropna().astype(str).unique().tolist()),format_func=lambda x:TYPES.get(x,x),key='qc_kind')
    with f4: only=st.toggle('只看待复核记录',value=False,key='qc_only')
    subset=data if selected=='全部站点' else data[data.station_id.astype(str)==selected]
    if lane!='全部结论':subset=subset[subset.lane==lane]
    if kind!='全部类型':subset=subset[subset.suspected_type==kind]
    if only:subset=subset[subset.lane!='retain']
    count=lambda name:int((subset.lane==name).sum())
    kpis=[('观测记录',f'{len(subset):,}','当前筛选'),('硬约束异常',count('hard'),'优先复核'),('疑似需复核',count('review'),'模型与证据'),('极端候选',count('candidate'),'保留原值待核验'),('常规保留',count('retain'),'非待办')]
    row=st.columns(5,gap='small')
    for col,(name,number,foot) in zip(row,kpis):
        with col:
            st.markdown(f'<div style="border:1px solid #2d4456;background:#15273a;border-radius:12px;padding:15px 10px;min-height:100px"><div style="color:#abc0d2;font-size:12px">{name}</div><div style="font-size:27px;font-weight:750">{number}</div><div style="font-size:11px;color:#6ccaba">{foot}</div></div>',unsafe_allow_html=True)
    if subset.empty:
        st.info('此筛选条件下没有观测。');return
    st.markdown('### 观测曲线与异常定位')
    curve=subset.copy()
    curve['站点']=curve.station_id.astype(str).map(STATIONS).fillna(curve.station_id.astype(str))
    # For large data, preserve abnormal records and selected station and downsample background only.
    if len(curve)>4000:
        baseline=curve[curve.lane=='retain'].iloc[::max(1,len(curve)//2500)]
        curve=pd.concat([baseline,curve[curve.lane!='retain']]).sort_values('time')
    curve['状态']=curve.lane.map(LANES)
    trend=alt.Chart(curve).encode(x=alt.X('time:T',title='观测时间（UTC）'),y=alt.Y('temp_c:Q',title='温度 °C',scale=alt.Scale(zero=False)),color=alt.Color('站点:N'),tooltip=['time:T','站点:N','temp_c:Q','状态:N','model_probability:Q'])
    abnormal=curve[curve.lane!='retain']
    base=trend.mark_line(strokeWidth=1.8)
    pts=alt.Chart(abnormal).mark_circle(size=66,stroke='#112031',strokeWidth=0.5).encode(x='time:T',y='temp_c:Q',color=alt.Color('状态:N',scale=alt.Scale(domain=list(LANES.values()),range=list(C.values()))),tooltip=['time:T','站点:N','temp_c:Q','状态:N'])
    _plot(base+pts,325)
    left,right=st.columns(2,gap='large')
    with left:
        st.markdown('#### 风险 × 空间支持')
        _plot(alt.Chart(subset).mark_circle(opacity=.62,size=45).encode(x=alt.X('model_probability:Q',title='随机森林分数',scale=alt.Scale(domain=[0,1])),y=alt.Y('support_index:Q',title='空间支持指数',scale=alt.Scale(domain=[0,1])),color=alt.Color('lane_label:N',title='分流结论'),tooltip=['station_id:N','time:T','temp_c:Q','model_probability:Q','support_index:Q']),252)
    with right:
        st.markdown('#### 状态构成')
        hist=pd.DataFrame([{'状态':LANES[x],'数量':count(x)} for x in LANES])
        _plot(alt.Chart(hist).mark_arc(innerRadius=60).encode(theta='数量:Q',color=alt.Color('状态:N',scale=alt.Scale(domain=list(LANES.values()),range=list(C.values()))),tooltip=['状态:N','数量:Q']),252)
    a,b,c=st.columns(3,gap='medium')
    with a:
        st.markdown('#### 故障线索')
        faults=subset.suspected_type.fillna('unverified').astype(str).map(lambda x:TYPES.get(x,x)).value_counts().rename_axis('类型').reset_index(name='数量')
        _plot(alt.Chart(faults).mark_bar(cornerRadiusEnd=4,color='#58bcb5').encode(x='数量:Q',y=alt.Y('类型:N',sort='-x'),tooltip=['类型:N','数量:Q']),220)
    with b:
        st.markdown('#### 证据强度分布')
        melted=subset[['stuck_score','drift_score']].melt(var_name='证据',value_name='强度').dropna()
        melted['证据']=melted['证据'].replace({'stuck_score':'卡死','drift_score':'漂移'})
        _plot(alt.Chart(melted).mark_area(opacity=.5,interpolate='monotone').encode(x=alt.X('强度:Q',bin=alt.Bin(maxbins=28)),y=alt.Y('count():Q'),color='证据:N',tooltip=['证据:N','count():Q']),220)
    with c:
        st.markdown('#### 观测数据完整性')
        cols=[x for x in ['temp_c','dewpoint_c','wind_ms','pressure_hpa','precip_mm'] if x in subset]
        names={'temp_c':'气温','dewpoint_c':'露点','wind_ms':'风速','pressure_hpa':'气压','precip_mm':'降水'}
        miss=pd.DataFrame([{'变量':names[x],'完整率':float(subset[x].notna().mean())} for x in cols])
        _plot(alt.Chart(miss).mark_bar(cornerRadiusEnd=4,color='#75a7e2').encode(x=alt.X('完整率:Q',axis=alt.Axis(format='%'),scale=alt.Scale(domain=[0,1])),y=alt.Y('变量:N',sort=None),tooltip=['变量:N',alt.Tooltip('完整率:Q',format='.1%')]),220)
    st.markdown('### 时段分布与空间偏差')
    f5,f6=st.columns(2,gap='large')
    with f5:
        temp=subset[['station_id','time','temp_c']].dropna().copy()
        temp['小时']=temp.time.dt.hour
        temp['站点']=temp.station_id.astype(str).map(STATIONS).fillna(temp.station_id.astype(str))
        temp=temp.groupby(['站点','小时'],as_index=False).agg(平均温度=('temp_c','mean'),样本数=('temp_c','size'))
        _plot(alt.Chart(temp).mark_rect().encode(x=alt.X('小时:O',title='观测小时 UTC'),
            y=alt.Y('站点:N',title=None),color=alt.Color('平均温度:Q',scale=alt.Scale(scheme='viridis')),
            tooltip=['站点:N','小时:O',alt.Tooltip('平均温度:Q',format='.1f'),'样本数:Q']),230)
    with f6:
        spatial=subset[['neighbor_residual','temp_c','lane']].dropna()
        spatial=spatial.sample(n=min(3000,len(spatial)),random_state=19) if len(spatial)>3000 else spatial
        _plot(alt.Chart(spatial).mark_circle(size=39,opacity=.55).encode(
            x=alt.X('temp_c:Q',title='气温 ℃'),y=alt.Y('neighbor_residual:Q',title='相对邻站温差 ℃'),
            color=alt.Color('lane:N',scale=alt.Scale(domain=list(C),range=list(C.values())),title='状态'),
            tooltip=['temp_c:Q','neighbor_residual:Q','lane:N']),230)
    st.markdown('### 异常记录 · 点击表格行定位')
    show=subset[subset.lane!='retain'] if not only else subset
    if show.empty:show=subset
    sort=show.sort_values(['priority','time'],ascending=[False,False]).head(500)
    tab=sort[['row_id','station_id','time','temp_c','lane','suspected_type','model_probability','support_index','stuck_score','drift_score']].copy()
    tab['station_id']=tab.station_id.map(STATIONS).fillna(tab.station_id)
    tab['lane']=tab.lane.map(LANES)
    tab['suspected_type']=tab.suspected_type.map(lambda x:TYPES.get(str(x),str(x)))
    tab['time']=tab.time.dt.strftime('%m-%d %H:%M')
    tab.columns=['记录ID','站点','时间 UTC','温度 °C','质检结论','疑似类型','模型分数','支持指数','卡死证据','漂移证据']
    table_state = st.dataframe(tab, hide_index=True, width='stretch', height=270,
                               on_select='rerun', selection_mode='single-row',
                               key='qc_record_table')
    names=show.sort_values(['priority','time'],ascending=[False,False]).head(500)
    selected_rows = getattr(getattr(table_state,'selection',None),'rows',[])
    table_ids = sort.row_id.tolist()
    chosen_id = table_ids[selected_rows[0]] if selected_rows and selected_rows[0] < len(table_ids) else None
    idx=st.selectbox('或按记录定位',names.row_id.tolist(),index=names.row_id.tolist().index(chosen_id) if chosen_id in names.row_id.values else 0,
                     format_func=lambda k:(lambda r:f"{STATIONS.get(str(r.station_id),r.station_id)} · {r.time:%m-%d %H:%M} UTC · {LANES.get(str(r.lane),r.lane)} · {r.temp_c:.1f}℃")(names.loc[names.row_id==k].iloc[0]),
                     key='qc_row')
    chosen = names.loc[names.row_id==(chosen_id or idx)].iloc[0]
    e1,e2,e3=st.columns([1.15,1.15,1.2])
    with e1:
        st.metric('观测气温',f'{chosen.temp_c:.1f} °C')
        st.metric('模型分数',f'{chosen.model_probability:.3f}')
    with e2:
        st.metric('邻站残差',f'{chosen.neighbor_residual:+.2f} °C' if pd.notna(chosen.neighbor_residual) else '缺少支持')
        st.metric('连续相同读数',f'{chosen.run_hours:.1f} h')
    with e3:
        st.metric('漂移证据',f'{chosen.drift_score:.3f}')
        st.metric('支持指数',f'{chosen.support_index:.1%}')
    history=data[(data.station_id==chosen.station_id) & (data.time>=chosen.time-pd.Timedelta(hours=48)) & (data.time<=chosen.time)].sort_values('time')
    ev=history[['time','temp_c','source_temp_c','neighbor_temp_v2','neighbor_residual','stuck_score','drift_score']].copy()
    t1,t2=st.columns(2,gap='large')
    with t1:
        st.markdown('#### 本站与邻站走势')
        cl=ev.melt('time',value_vars=['temp_c','neighbor_temp_v2'],var_name='来源',value_name='气温').dropna()
        cl['来源']=cl['来源'].replace({'temp_c':'本站','neighbor_temp_v2':'可用邻站参考'})
        _plot(alt.Chart(cl).mark_line(point=True).encode(x=alt.X('time:T',title='UTC'),y=alt.Y('气温:Q',title='°C',scale=alt.Scale(zero=False)),color='来源:N',tooltip=['time:T','来源:N','气温:Q']),225)
    with t2:
        st.markdown('#### 变化与故障证据')
        ev2=ev.melt('time',value_vars=['stuck_score','drift_score'],var_name='证据',value_name='强度')
        ev2['证据']=ev2['证据'].replace({'stuck_score':'卡死','drift_score':'漂移'})
        _plot(alt.Chart(ev2).mark_line(strokeWidth=2).encode(x=alt.X('time:T',title='UTC'),y=alt.Y('强度:Q',title='证据分数'),color='证据:N',tooltip=['time:T','证据:N','强度:Q']),225)
    with st.expander('观测原始证据与来源字段'):
        st.json({'记录ID':str(chosen.row_id),'时间UTC':chosen.time.isoformat(),'规则证据':chosen.rule_evidence if isinstance(chosen.rule_evidence,list) else str(chosen.rule_evidence),'邻站证据':chosen.neighbor_evidence_v2 if isinstance(chosen.neighbor_evidence_v2,list) else str(chosen.neighbor_evidence_v2),'数据性质':meaning})
    download=subset.copy()
    for col in ['neighbor_evidence_v2','rule_evidence']:
        if col in download:
            download[col]=download[col].apply(lambda v:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else str(v))
    st.download_button('↓ 导出质检结果 CSV',download.to_csv(index=False).encode('utf-8-sig'),'气检_逐条检测结果.csv','text/csv',width='stretch')
    with st.expander('保存人工复核回执（保留原始值）'):
        with st.form('qc_receipt_form'):
            reviewer=st.text_input('复核人',max_chars=100)
            decision=st.selectbox('结论',DECISIONS)
            note=st.text_area('复核依据',max_chars=2000)
            submit=st.form_submit_button('保存当前记录')
        if submit:
            try:
                versions={x:manifest[x] for x in ['model_sha256','rules_sha256','config_sha256']}
                versions['data_sha256']=st.session_state.qc_data_sha
                entry=receipt(chosen,reviewer=reviewer,decision=decision,note=note,versions=versions,test_only=True)
                saved=append_receipt(entry)
                st.success('测试回执保存成功，原始观测未修改。')
                st.download_button('下载回执JSON',json.dumps(saved,ensure_ascii=False,indent=2),'气检_人工复核回执.json','application/json')
            except (ValueError,OSError,KeyError) as exc:
                st.error(str(exc))
