"""V7 multi-dimensional exploration, working from the exact current QC result dataframe."""
from __future__ import annotations
from pathlib import Path
import json
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

from qijian.v7_feature_engine import analysis_tables, FEATURES, export_audit_html, file_digest
from qijian.v6_console_engine import qc_from_source

PALETTE=['#52dac6','#6ca8f7','#e9b777','#f28d88','#957be8']
NAMES={'54511099999':'北京首都机场','54527099999':'天津','54527399999':'天津滨海机场'}

def plot(chart,height=280):
    st.altair_chart(chart.properties(height=height,background='#102033').configure_axis(labelColor='#aac1d0',titleColor='#b7cede',gridColor='#25394e').configure_legend(labelColor='#e8f2fa',titleColor='#e8f2fa').configure_view(stroke=None),width='stretch')


def render_v7_analytics(root:Path):
    st.markdown('<div style="color:#63dfc8;letter-spacing:3px;font-size:11px;margin:18px 0 4px">QUALITY INTELLIGENCE / V7</div><h1 style="margin:0 0 14px">多维特征分析</h1>',unsafe_allow_html=True)
    if 'qc_data' not in st.session_state:
        l,r=st.columns([2,1])
        with l:st.caption('尚未载入质检结果')
        with r:
            if st.button('载入真实历史检测结果',type='primary',width='stretch'):
                data,source,digest=qc_from_source(root,'NOAA真实观测 · 冻结结果')
                st.session_state.update(qc_data=data,qc_source=source,qc_data_sha=digest,qc_mode_loaded='NOAA真实观测 · 冻结结果')
                st.rerun()
        return
    data=st.session_state.qc_data
    if data.empty:st.info('无记录');return
    tables=analysis_tables(data)
    enriched=tables['full']
    choices=sorted(enriched.station_id.unique())
    a,b,c=st.columns([1.5,1.2,1],gap='medium')
    with a:
        station=st.selectbox('数据范围',['all']+choices,format_func=lambda s:'全部站点' if s=='all' else NAMES.get(s,s),key='v7_station')
    with b:
        lanes=st.multiselect('质检状态',['hard','review','candidate','retain'],default=['hard','review','candidate','retain'],format_func=lambda s:{'hard':'硬约束','review':'疑似异常','candidate':'极端候选','retain':'常规保留'}[s],key='v7_lanes')
    with c:
        st.caption('来源：'+st.session_state.get('qc_source','当前检测结果'))
        st.button('返回智能质检',width='stretch',on_click=lambda:st.session_state.update(workspace_view='智能质检'))
    x=enriched if station=='all' else enriched[enriched.station_id==station]
    x=x[x.lane.isin(lanes)]
    if x.empty:st.info('筛选后没有记录');return
    card=st.columns(4,gap='small')
    for col,(label,val) in zip(card,[('样本数',f'{len(x):,}'),('复核候选',f'{int(x.is_review.sum()):,}'),('当前站点',str(x.station_id.nunique())),('观测跨度',f'{(x.time.max()-x.time.min()).days+1} 天')]):
        with col:st.metric(label,val)
    t1,t2,t3,t4=st.tabs(['时空图谱','特征诊断','异常分布','报告导出'])
    with t1:
        left,right=st.columns([1.2,1],gap='medium')
        with left:
            st.markdown('#### 日历 · 异常密度')
            cal=x.groupby(['station_id','day_utc'],as_index=False).agg(n=('row_id','size'),alerts=('is_review','sum'))
            cal['ratio']=cal.alerts/cal.n
            cal['station']=cal.station_id.map(NAMES).fillna(cal.station_id)
            daily=alt.Chart(cal).mark_rect(cornerRadius=2).encode(x=alt.X('day_utc:O',title='UTC 日期',axis=alt.Axis(labelAngle=-55)),y=alt.Y('station:N',title='站点'),color=alt.Color('ratio:Q',title='候选比例',scale=alt.Scale(scheme='teals')),
                tooltip=['station','day_utc','n','alerts',alt.Tooltip('ratio:Q',format='.1%')])
            plot(daily,250)
        with right:
            st.markdown('#### 逐小时 · 温度热力图')
            heat=x.groupby(['station_id','hour_utc'],as_index=False).agg(temp=('temp_c','mean'),n=('row_id','size'))
            heat['station']=heat.station_id.map(NAMES).fillna(heat.station_id)
            plot(alt.Chart(heat).mark_rect().encode(x=alt.X('hour_utc:O',title='UTC小时'),y=alt.Y('station:N',title='站点'),color=alt.Color('temp:Q',scale=alt.Scale(scheme='viridis'),title='气温°C'),tooltip=['station','hour_utc',alt.Tooltip('temp:Q',format='.2f'),'n']),250)
        st.markdown('#### 气温轨迹 · 质检标记')
        frame=x.sort_values('time')
        if len(frame)>3500:frame=pd.concat([frame[frame.is_review],frame[~frame.is_review].iloc[::max(1,len(frame)//2500)]]).drop_duplicates('row_id').sort_values('time')
        frame=frame.copy();frame['station']=frame.station_id.map(NAMES).fillna(frame.station_id)
        line=alt.Chart(frame).mark_line(strokeWidth=1.5).encode(x=alt.X('time:T',title='UTC'),y=alt.Y('temp_c:Q',title='°C',scale=alt.Scale(zero=False)),color='station:N',tooltip=['time:T','station:N','temp_c:Q','lane_name:N'])
        scatter=alt.Chart(frame[frame.is_review]).mark_circle(size=65,color='#ffbd83',opacity=.9).encode(x='time:T',y='temp_c:Q',tooltip=['time:T','station:N','temp_c:Q','lane_name:N'])
        plot(line+scatter,315)
    with t2:
        c1,c2=st.columns([1.2,.8],gap='medium')
        with c1:
            st.markdown('#### 多变量相关矩阵')
            correlations=x[[col for col in FEATURES if col in x and x[col].notna().sum()>6]].corr(method='spearman',min_periods=6)
            if correlations.shape[0]>=2:
                matrix=correlations.stack().rename('corr').reset_index();matrix.columns=['x','y','corr']
                matrix['x']=matrix.x.map(FEATURES);matrix['y']=matrix.y.map(FEATURES)
                plot(alt.Chart(matrix).mark_rect().encode(x=alt.X('x:N',title=None,axis=alt.Axis(labelAngle=-40)),y=alt.Y('y:N',title=None),color=alt.Color('corr:Q',scale=alt.Scale(scheme='redblue',domain=[-1,1]),title='Spearman'),tooltip=['x','y',alt.Tooltip('corr:Q',format='.2f')]),340)
            else:st.info('有效变量不足')
        with c2:
            st.markdown('#### 变量完整率')
            v=pd.DataFrame([{'变量':FEATURES.get(k,k),'完整率':float(x[k].notna().mean())} for k in FEATURES if k in x])
            plot(alt.Chart(v).mark_bar(cornerRadiusEnd=5,color='#55cbb9').encode(x=alt.X('完整率:Q',scale=alt.Scale(domain=[0,1]),axis=alt.Axis(format='%')),y=alt.Y('变量:N',sort='-x'),tooltip=['变量',alt.Tooltip('完整率:Q',format='.1%')]),340)
        l,r=st.columns(2,gap='medium')
        with l:
            st.markdown('#### 温差 · 模型风险')
            fields={'neighbor_residual':'邻站残差°C','temperature_change_cph_v7':'小时变化率°C/h','run_hours':'连续读数时长h','drift_score':'漂移评分'}
            attr=st.selectbox('纵轴特征',[k for k in fields if k in x],format_func=lambda k:fields[k],key='v7_y')
            z=x[['model_probability',attr,'lane_name']].dropna() if 'model_probability' in x else pd.DataFrame()
            if len(z)>3500:z=z.sample(3500,random_state=7)
            if not z.empty:plot(alt.Chart(z).mark_circle(size=34,opacity=.55).encode(x=alt.X('model_probability:Q',title='模型分数'),y=alt.Y(f'{attr}:Q',title=fields[attr]),color='lane_name:N',tooltip=['model_probability',attr,'lane_name']),280)
        with r:
            st.markdown('#### 分状态的分数分布')
            z=x[['model_probability','lane_name']].dropna()
            plot(alt.Chart(z).mark_bar(opacity=.74).encode(x=alt.X('model_probability:Q',bin=alt.Bin(maxbins=24),title='风险分数'),y=alt.Y('count():Q',title='记录数'),color='lane_name:N',tooltip=['lane_name',alt.Tooltip('count():Q')]),280)
    with t3:
        l,r=st.columns(2,gap='medium')
        with l:
            st.markdown('#### 站点待复核比率')
            s=x.groupby('station_id').agg(n=('row_id','size'),alert=('is_review','sum')).reset_index();s['ratio']=s.alert/s.n;s['station']=s.station_id.map(NAMES).fillna(s.station_id)
            plot(alt.Chart(s).mark_bar(cornerRadiusEnd=6,color='#66d8c7').encode(x=alt.X('ratio:Q',axis=alt.Axis(format='%'),title='占比'),y=alt.Y('station:N',title=None,sort='-x'),tooltip=['station','n','alert',alt.Tooltip('ratio:Q',format='.1%')]),250)
        with r:
            st.markdown('#### 状态分布')
            status=x.groupby('lane_name',as_index=False).size();status.columns=['status','count']
            plot(alt.Chart(status).mark_arc(innerRadius=62).encode(theta='count:Q',color=alt.Color('status:N',scale=alt.Scale(range=PALETTE)),tooltip=['status','count']),250)
        st.markdown('#### 异常观测列表')
        audit=x[x.is_review].sort_values('time',ascending=False)
        cols=[c for c in ['station_id','time','temp_c','lane_name','suspected_type','model_probability','neighbor_residual','drift_score','temperature_change_cph_v7'] if c in audit]
        st.dataframe(audit[cols].head(1000),width='stretch',hide_index=True,height=320)
    with t4:
        st.markdown('#### 生成检测分析报告')
        st.download_button('下载HTML质检报告',export_audit_html(x,source=st.session_state.get('qc_source','本地检测结果')),
            file_name='气检V7_检测分析报告.html',mime='text/html',type='primary',width='stretch')
        st.download_button('导出当前特征数据CSV',x.to_csv(index=False).encode('utf-8-sig'),file_name='气检V7_特征分析数据.csv',mime='text/csv',width='stretch')
        st.json({'记录数':len(x),'来源指纹':file_digest(x),'站点数':x.station_id.nunique(),'状态统计':{str(k):int(v) for k,v in x.lane.value_counts().items()},'data_type':'真实历史观测 / 原型规则或模型推理；不含未经专家核验的设备故障真值'})
