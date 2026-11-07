"""V8 multivariate visual audit; same QC records, preserved V7 routes and exports.

All charts are descriptive and honor missing values. No retraining or model updates.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

from qijian.v7_feature_engine import forensic_frame, FEATURES, export_audit_html, file_digest
from ui_shell import page_heading, navigate
from qc_workspace import SOURCE_LABELS, _load_source, _open_review, selected_record_ids

# Shared semantics with the offline V8 HTML visualization.
COLORS={'hard':'#ff8792','review':'#f3bd75','candidate':'#b69cff','retain':'#5b91c7'}
HEAT=['#17283e','#24486d','#3475a4','#64afcf','#a8ece3']
DIVERGE=['#4d8ed9','#1c2d44','#51c5b3']
NAMES={'54511099999':'北京首都机场','54527099999':'天津站','54527399999':'天津滨海机场',
       'CHI0000ZBAD':'北京大兴','CHI0000ZBTJ':'天津滨海','CHI0000ZBSJ':'石家庄正定','METAR_ZBAA':'北京首都'}
F_LABEL={**FEATURES,'temperature_change_cph_v7':'小时温变率'}
LANE_LABEL={'hard':'硬约束','review':'疑似异常','candidate':'极端候选','retain':'常规保留'}


def plot(chart, height=280):
    """Identical restrained styling across V8 plots, not an annotation block."""
    theme=(chart.properties(height=height,background='#101c2c')
        .configure_axis(labelColor='#9aacbf',titleColor='#c6d3e4',gridColor='#233248',domain=False,tickColor='#34445b',labelFontSize=13,titleFontSize=14)
        .configure_legend(labelColor='#b6c8dc',titleColor='#c6d3e4',orient='bottom',symbolSize=95,columns=2)
        .configure_view(stroke=None))
    st.altair_chart(theme,width='stretch',theme=None)


def score_distribution(frame):
    """Ten fixed score bins; each present state's relative frequencies sum to one."""
    z=frame[['model_probability','lane']].dropna().copy()
    z=z[z.lane.isin(LANE_LABEL)]
    if z.empty:return pd.DataFrame()
    z['bin']=np.minimum((z.model_probability.clip(0,1)*10).astype(int),9)
    lanes=[lane for lane in LANE_LABEL if lane in set(z.lane)]
    index=pd.MultiIndex.from_product([lanes,range(10)],names=['lane','bin'])
    dist=z.groupby(['lane','bin']).size().reindex(index,fill_value=0).rename('n').reset_index()
    dist['share']=dist.n/dist.groupby('lane').n.transform('sum')
    dist['lane_name']=dist.lane.map(LANE_LABEL)
    dist['score']=(dist.bin+.5)/10
    dist['interval']=dist.bin.map(lambda b:f'{b/10:.1f}–{(b+1)/10:.1f}')
    return dist


def diagnostic_style(chart):
    return (chart.properties(height=380,background='#101c2c',padding={'left':8,'right':18,'top':8,'bottom':8})
        .configure_axis(labelColor='#9aacbf',titleColor='#c6d3e4',gridColor='#233248',domain=False,labelFontSize=13,titleFontSize=14,titlePadding=14)
        .configure_legend(orient='top',columns=2,title=None,labelFontSize=13,labelColor='#b6c8dc',symbolSize=90,padding=12)
        .configure_view(stroke=None))


def section(name):
    st.markdown(f'<div class="v8-section">{name}</div>',unsafe_allow_html=True)


def _calendar(x):
    daily=x.groupby('day_utc',as_index=False).agg(n=('row_id','size'),alerts=('is_review','sum'))
    daily['ratio']=daily.alerts/daily.n
    d=pd.to_datetime(daily.day_utc)
    daily['weekday']=d.dt.dayofweek
    daily['week']=((d-d.dt.dayofweek.map(lambda n: pd.Timedelta(days=int(n)))).dt.strftime('%m-%d'))
    daily['daylabel']=d.dt.strftime('%m-%d')
    # Do not silently discard dates; empty days remain an uncolored background.
    return daily


def render_v7_analytics(root:Path):
    page_heading('统计分析','从时空分布、观测特征和异常结构，交叉查看本次质检结果。')
    if 'qc_data' not in st.session_state:
        prompt=st.empty()
        with prompt.container():
            l,r=st.columns([2,1])
            with l:st.caption('尚未载入质检结果')
            with r:loaded=st.button('载入历史检测结果',type='primary',width='stretch')
        if not loaded:
            return
        mode='四站完整历史观测 · 已保存结果' if (root/'reports/continuous_four_station_20261029/real_background_predictions.csv').exists() else 'NOAA真实观测 · 冻结结果'
        with st.spinner('正在载入历史检测结果…'):
            _load_source(root,mode)
        prompt.empty()
    data=st.session_state.qc_data
    if data.empty:st.info('无记录');return
    data_sha=st.session_state.get('qc_data_sha')
    if st.session_state.get('_analytics_data_sha')!=data_sha or '_analytics_full' not in st.session_state:
        st.session_state['_analytics_full']=forensic_frame(data)
        st.session_state['_analytics_data_sha']=data_sha
    x=st.session_state['_analytics_full']
    choices=sorted(x.station_id.unique())
    a,b,c=st.columns([1.4,1.4,1],gap='medium')
    with a: station=st.selectbox('站点',['all']+choices,format_func=lambda s:'全部站点' if s=='all' else NAMES.get(s,s),key='v8_station')
    with b: lanes=st.multiselect('状态',list(LANE_LABEL),default=list(LANE_LABEL),format_func=lambda s:LANE_LABEL[s],key='v8_lanes')
    with c:
        st.caption(SOURCE_LABELS.get(st.session_state.get('qc_mode_loaded'),'当前质检结果'))
        st.button('返回智能质检',width='stretch',on_click=navigate,args=('智能质检',))
    if station!='all':x=x[x.station_id==station]
    if set(lanes)!=set(LANE_LABEL):
        x=x[x.lane.isin(lanes)]
    if x.empty:st.info('筛选后无记录');return
    default_start=max(x.time.min().date(),(x.time.max()-pd.Timedelta(days=29)).date())
    dates=st.date_input('分析时段 · UTC',value=(default_start,x.time.max().date()),min_value=x.time.min().date(),max_value=x.time.max().date(),key='v8_date_'+st.session_state.get('qc_data_sha','')[:10])
    if isinstance(dates,(tuple,list)) and len(dates)==2:
        begin=pd.Timestamp(dates[0],tz='UTC')
        end=pd.Timestamp(dates[1],tz='UTC')+pd.Timedelta(days=1)
        x=x[x.time.ge(begin)&x.time.lt(end)]
    elif isinstance(dates,(tuple,list)) and len(dates)==1:
        st.info('请再选择结束日期。');return
    if x.empty:st.info('当前时段没有观测。');return
    with st.container(key='analytics_metrics'):
        card=st.columns(4)
        for col,(label,val) in zip(card,[('观测记录',f'{len(x):,}'),('复核候选',f'{int(x.is_review.sum()):,}'),('覆盖站点',str(x.station_id.nunique())),('观测天数',str(x.day_utc.nunique()))]):
            with col:st.metric(label,val)
    with st.container(key='analytics_canvas'):
        t1,t2,t3,t4=st.tabs(['时空图谱','特征诊断','异常分布','报告导出'],key='analytics_tabs',on_change='rerun')
        if t1.open:
            with t1:
                with st.container(key='analytics_row_spacetime'):
                    l,r=st.columns([1.1,1],gap='medium')
                    with l,st.container(key='analytics_card_calendar'):
                        section('异常密度日历')
                        daily=_calendar(x)
                        cal=alt.Chart(daily).mark_rect(cornerRadius=3).encode(
                            x=alt.X('weekday:O',title=None,sort=list(range(7)),axis=alt.Axis(labelAngle=0,labelExpr="['一','二','三','四','五','六','日'][datum.value]")),
                            y=alt.Y('week:O',title='周起始',sort='ascending'),
                            color=alt.Color('ratio:Q',title='复核候选占比',scale=alt.Scale(domain=[0,1],range=HEAT),legend=alt.Legend(format='%')),
                            tooltip=[alt.Tooltip('day_utc:N',title='日期 UTC'),alt.Tooltip('n:Q',title='观测'),alt.Tooltip('alerts:Q',title='候选'),alt.Tooltip('ratio:Q',title='占比',format='.1%')])
                        plot(cal,290)
                    with r,st.container(key='analytics_card_hourly'):
                        section('小时温度热力图')
                        hourly=x.groupby(['station_id','hour_utc'],as_index=False).agg(temp=('temp_c','mean'),n=('row_id','size'))
                        hourly['station']=hourly.station_id.map(NAMES).fillna(hourly.station_id)
                        heat=alt.Chart(hourly).mark_rect(cornerRadius=2).encode(
                            x=alt.X('hour_utc:O',title='UTC小时',sort=list(range(24)),axis=alt.Axis(labelAngle=0,labelExpr="datum.value%4===0?datum.value:''")),
                            y=alt.Y('station:N',title=None),
                            color=alt.Color('temp:Q',title='均温 °C',scale=alt.Scale(range=HEAT)),
                            tooltip=['station',alt.Tooltip('hour_utc:Q',title='小时'),alt.Tooltip('temp:Q',title='均温°C',format='.2f'),alt.Tooltip('n:Q',title='记录数')])
                        plot(heat,290)
                with st.container(key='analytics_card_trajectory'):
                    section('温度轨迹与质检标记')
                    frame=x.sort_values('time')
                    if len(frame)>3500:
                        step=max(1,len(frame)//2500)
                        frame=pd.concat([frame[frame.is_review],frame[~frame.is_review].iloc[::step]]).drop_duplicates('row_id').sort_values('time')
                    frame=frame[['row_id','station_id','time','temp_c','is_review','lane_name']].copy();frame['station']=frame.station_id.map(NAMES).fillna(frame.station_id)
                    frame['时间 UTC']=frame.time.dt.strftime('%Y-%m-%d %H:%M')
                    base=alt.Chart(frame).encode(x=alt.X('time:T',title='UTC观测时间',scale=alt.Scale(type='utc')),y=alt.Y('temp_c:Q',title='气温 °C',scale=alt.Scale(zero=False)))
                    line=base.mark_line(strokeWidth=1.65,opacity=.83).encode(color=alt.Color('station:N',legend=alt.Legend(title=None),scale=alt.Scale(range=['#65c4b9','#86a6cc','#ddb783','#ac96da'])),tooltip=['station','时间 UTC:N','temp_c:Q'])
                    marks=alt.Chart(frame[frame.is_review]).mark_point(filled=True,size=66,stroke='#122437',strokeWidth=.9).encode(x='time:T',y='temp_c:Q',color=alt.Color('lane_name:N',scale=alt.Scale(domain=list(LANE_LABEL.values()),range=list(COLORS.values())),legend=alt.Legend(title='质检结果')),tooltip=['station','时间 UTC:N','temp_c:Q','lane_name:N'])
                    plot((line+marks).resolve_scale(color='independent').interactive(bind_y=False),340)
                    st.caption('滚轮缩放时间轴，拖动平移；悬停查看站点观测。')
        if t2.open:
            with t2:
                with st.container(key='analytics_row_features'):
                    l,r=st.columns([1.1,0.9],gap='medium')
                    with l,st.container(key='analytics_card_correlation'):
                        section('Spearman特征相关性')
                        keys=[k for k in FEATURES if k in x and pd.api.types.is_numeric_dtype(x[k]) and x[k].notna().sum()>=6]
                        corr=x[keys].corr(method='spearman',min_periods=6) if keys else pd.DataFrame()
                        if len(corr)>=2:
                            m=corr.stack(future_stack=True).dropna().rename('rho').reset_index();m.columns=['x','y','rho'];m['x']=m.x.map(F_LABEL);m['y']=m.y.map(F_LABEL)
                            heat=alt.Chart(m).mark_rect(cornerRadius=2).encode(x=alt.X('x:N',sort=[F_LABEL[k] for k in keys],title=None,axis=alt.Axis(labelAngle=-30)),y=alt.Y('y:N',sort=[F_LABEL[k] for k in keys],title=None),color=alt.Color('rho:Q',title='相关系数',scale=alt.Scale(domain=[-1,0,1],range=DIVERGE)),tooltip=['x','y',alt.Tooltip('rho:Q',format='.2f')])
                            labels=alt.Chart(m).mark_text(fontSize=12).encode(x='x:N',y='y:N',text=alt.Text('rho:Q',format='.2f'),color=alt.value('#e4edf4'))
                            plot(heat+labels,365)
                        else:st.info('有效变量不足')
                    with r,st.container(key='analytics_card_completeness'):
                        section('气象要素完整率')
                        feat=[{'name':F_LABEL[k],'rate':float(x[k].notna().mean()),'missing':1-float(x[k].notna().mean())} for k in ('temp_c','dewpoint_c','wind_ms','pressure_hpa','precip_mm') if k in x]
                        complete=pd.DataFrame(feat)
                        a=alt.Chart(complete).mark_bar(cornerRadiusEnd=5,color='#58bfb0').encode(y=alt.Y('name:N',title=None,sort=None),x=alt.X('rate:Q',title='数据完整率',scale=alt.Scale(domain=[0,1.12]),axis=alt.Axis(format='%',values=[0,.2,.4,.6,.8,1])),tooltip=['name',alt.Tooltip('rate:Q',format='.1%'),alt.Tooltip('missing:Q',format='.1%')])
                        b=alt.Chart(complete).mark_text(align='left',dx=7,fontSize=11,color='#d6e9ec').encode(y='name:N',x='rate:Q',text=alt.Text('rate:Q',format='.0%'))
                        plot(a+b,365)
                with st.container(key='diagnostic_toolbar'):
                    heading,control=st.columns([1.45,1],vertical_alignment='bottom')
                    with heading:
                        st.markdown('<div class="diagnostic-heading">特征关系与风险分布</div><p class="diagnostic-subtitle">同一批观测，从特征关系到分数结构。</p>',unsafe_allow_html=True)
                    with control:
                        choices={'neighbor_residual':'邻站残差 °C','temperature_change_cph_v7':'小时温变率 °C/h','run_hours':'连续读数时长 h','drift_score':'漂移评分'}
                        attr=st.selectbox('散点纵轴',[k for k in choices if k in x],format_func=lambda k:choices[k],key='v8_feature')
                with st.container(key='diagnostic_pair'):
                    l,r=st.columns([1.45,1],gap='medium')
                    with l,st.container(key='diagnostic_scatter'):
                        section('交叉特征与异常点')
                        scatter=x[['row_id','station_id','time','temp_c','model_probability',attr,'lane','lane_name']].dropna()
                        scatter['时间 UTC']=scatter.time.dt.strftime('%Y-%m-%d %H:%M')
                        scatter['站点']=scatter.station_id.map(NAMES).fillna(scatter.station_id)
                        if len(scatter)>3500:scatter=scatter.sample(3500,random_state=8)
                        marks=alt.Chart(scatter).mark_circle(size=35,opacity=.5,strokeWidth=.4).encode(x=alt.X('model_probability:Q',title='模型分数',scale=alt.Scale(domain=[0,1]),axis=alt.Axis(values=[0,.2,.4,.6,.8,1],format='.1f')),y=alt.Y(f'{attr}:Q',title=choices[attr]),color=alt.Color('lane_name:N',scale=alt.Scale(domain=list(LANE_LABEL.values()),range=list(COLORS.values())),legend=alt.Legend(title=None)),tooltip=['站点:N','时间 UTC:N',alt.Tooltip('model_probability:Q',title='模型分数',format='.3f'),alt.Tooltip(f'{attr}:Q',title=choices[attr],format='.2f'),'lane_name:N'])
                        selection=alt.selection_point(name='diagnostic_record',fields=['row_id'],nearest=True,on='click',empty=False)
                        chart=diagnostic_style(marks.encode(size=alt.condition(selection,alt.value(150),alt.value(40))).add_params(selection))
                        event=st.altair_chart(chart,width='stretch',theme=None,on_select='rerun',key='diagnostic_'+st.session_state.get('qc_data_sha','')[:10]+'_'+attr)
                        selected=selected_record_ids(event.selection,'diagnostic_record') if event else []
                        st.caption('点击散点查看单条记录；颜色对应质检状态。')
                        if selected:
                            picked=x[x.row_id.astype(str)==str(selected[0])]
                            if not picked.empty:
                                row=picked.iloc[0]
                                st.write(f'{NAMES.get(row.station_id,row.station_id)} · {row.time:%m-%d %H:%M} UTC · {row.temp_c:.1f} °C')
                                if row.lane!='retain':st.button('打开这条记录的复核证据',key='v8_scatter_review',type='primary',on_click=_open_review,args=(str(row.row_id),))
                                else:st.caption('这条记录的质检结果为常规保留。')
                    with r,st.container(key='diagnostic_distribution'):
                        section('风险分数分布')
                        dist=score_distribution(x)
                        if not dist.empty:
                            focus=alt.selection_point(name='risk_state',fields=['lane_name'],bind='legend')
                            base=alt.Chart(dist).encode(
                                x=alt.X('score:Q',title='模型分数',scale=alt.Scale(domain=[0,1]),axis=alt.Axis(values=[0,.2,.4,.6,.8,1],format='.1f')),
                                y=alt.Y('share:Q',title='状态内占比',axis=alt.Axis(format='.0%',tickCount=5)),
                                color=alt.Color('lane_name:N',scale=alt.Scale(domain=list(LANE_LABEL.values()),range=list(COLORS.values())),legend=alt.Legend(title=None)),
                                opacity=alt.condition(focus,alt.value(1),alt.value(.12)),
                                tooltip=[alt.Tooltip('lane_name:N',title='记录状态'),alt.Tooltip('interval:N',title='分数区间'),alt.Tooltip('n:Q',title='记录数'),alt.Tooltip('share:Q',title='状态内占比',format='.1%')])
                            chart=(base.mark_line(strokeWidth=2.3,interpolate='linear')+base.mark_circle(size=38)).add_params(focus)
                            st.altair_chart(diagnostic_style(chart),width='stretch',theme=None)
                            st.caption('每 0.1 分为一组 · 点击图例聚焦状态，双击图面恢复。')
                        else:st.info('当前数据没有模型分数')
        if t3.open:
            with t3:
                with st.container(key='analytics_row_outcomes'):
                    l,r=st.columns(2,gap='medium')
                    with l,st.container(key='analytics_card_composition'):
                        section('站点质检结果 · 结构占比')
                        z=x.groupby(['station_id','lane','lane_name'],as_index=False).size().rename(columns={'size':'n'})
                        z['station']=z.station_id.map(NAMES).fillna(z.station_id)
                        z['share']=z.n/z.groupby('station_id').n.transform('sum')
                        p=alt.Chart(z).mark_bar(cornerRadiusEnd=2).encode(y=alt.Y('station:N',title=None),x=alt.X('share:Q',title='各类记录占比',axis=alt.Axis(format='%'),stack='zero'),color=alt.Color('lane_name:N',scale=alt.Scale(domain=list(LANE_LABEL.values()),range=list(COLORS.values())),legend=alt.Legend(title='结果')),tooltip=['station','lane_name','n',alt.Tooltip('share:Q',format='.1%')])
                        plot(p,255)
                    with r,st.container(key='analytics_card_counts'):
                        section('站点候选数量')
                        z=x.groupby('station_id',as_index=False).agg(n=('row_id','size'),candidate=('is_review','sum'))
                        z['station']=z.station_id.map(NAMES).fillna(z.station_id)
                        q=alt.Chart(z).mark_bar(color='#61c0b4',cornerRadiusEnd=5).encode(y=alt.Y('station:N',title=None),x=alt.X('candidate:Q',title='需复核的观测条数'),tooltip=['station','candidate','n'])
                        plot(q,255)
                with st.container(key='analytics_card_records'):
                    section('异常观测列表')
                    audit=x[x.is_review].sort_values('time',ascending=False)
                    cols=[c for c in ['station_id','time','temp_c','lane_name','suspected_type','model_probability','neighbor_residual','drift_score','temperature_change_cph_v7'] if c in audit]
                    st.dataframe(audit[cols].head(1000),width='stretch',hide_index=True,height=335)
        if t4.open:
            with t4:
                with st.container(key='analytics_card_report'):
                    section('检测分析报告')
                    source_label=st.session_state.get('qc_source','本地检测结果')
                    st.download_button('下载HTML质检报告',lambda:export_audit_html(x,source=source_label),file_name='气检_检测分析报告.html',mime='text/html',type='primary',width='stretch',on_click='ignore')
                    st.download_button('导出当前特征数据CSV',lambda:x.to_csv(index=False).encode('utf-8-sig'),file_name='气检_特征数据.csv',mime='text/csv',width='stretch',on_click='ignore')
                    with st.expander('分析来源与版本信息'):
                        st.json({'记录数':len(x),'来源指纹':file_digest(x),'站点数':x.station_id.nunique(),'状态统计':{str(k):int(v) for k,v in x.lane.value_counts().items()},'data_type':'历史观测 / 离线判别；未由专家确证设备故障'})
