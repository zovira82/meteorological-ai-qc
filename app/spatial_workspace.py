"""Four-station exploration with shared chart styles and scoped comparisons."""
import json
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st
from v94_spatial_page import LABELS, SPATIAL
from continuous_data import load_continuous
from ui_shell import page_heading, plot, stat, PALETTE
from qijian.features import haversine


def render_v94_spatial(root):
    page_heading('站点对比', '对照京津冀四站观测，查看气温变化与邻站关系。')
    archive=root/'data/continuous_four_station_2023_2026/observations_hourly.csv'
    ledger=root/'reports/continuous_four_station_20261029/test_injection_events.json'
    if not ledger.exists() or not archive.exists():
        st.error('未找到四站观测文件。')
        return
    df=load_continuous(root)
    meta=pd.DataFrame(json.loads(ledger.read_text(encoding='utf-8')))
    meta=meta[meta.kind.eq('drift')].copy()
    stats=[('观测记录',f'{len(df):,}','2023—2026 年逐时观测'), ('观测站点',df.station_id.nunique(),'京津冀地区'),
           ('可相互参照的站点',sum(v>0 for v in SPATIAL.values()),'距离与海拔条件筛选'), ('漂移回放案例',len(meta),'2026 年跨季节测试')]
    for col,(label,value,note) in zip(st.columns(4),stats):
        with col:
            stat(label,value,note)
    st.markdown('')
    tab1,tab2,tab3=st.tabs(['站点分布','气温对比','漂移案例回放'],key='spatial_tabs',on_change='rerun')
    if tab1.open:
        with tab1:
            pts=df.groupby('station_id',as_index=False).first()[['station_id','latitude','longitude','elevation_m']]
            pts['站点']=pts.station_id.map(LABELS)
            pts['可用邻站']=pts.station_id.map(SPATIAL)
            edges=[]
            for i,a in pts.iterrows():
                for j,b in pts.iloc[i+1:].iterrows():
                    if haversine(a.latitude,a.longitude,b.latitude,b.longitude)<=150 and abs(a.elevation_m-b.elevation_m)<=400:
                        edges.extend([{'longitude':r.longitude,'latitude':r.latitude,'edge':f'{i}-{j}','order':k} for k,r in enumerate([a,b])])
            left,right=st.columns([1.3,1],gap='large')
            with left,st.container(border=True, key='panel_spatial_workspace_1'):
                st.markdown('### 站点位置与参照关系')
                x=alt.X('longitude:Q',title='经度 °E',scale=alt.Scale(domain=[float(pts.longitude.min()-.45),float(pts.longitude.max()+.55)],zero=False),axis=alt.Axis(format='.1f',tickCount=4))
                y=alt.Y('latitude:Q',title='纬度 °N',scale=alt.Scale(domain=[float(pts.latitude.min()-.35),float(pts.latitude.max()+.35)],zero=False),axis=alt.Axis(format='.1f',tickCount=4))
                points=alt.Chart(pts).mark_circle(size=180,stroke='white',strokeWidth=2).encode(x=x,y=y,
                    color=alt.Color('站点:N',scale=alt.Scale(domain=list(LABELS.values()),range=PALETTE),legend=None),
                    tooltip=['站点:N','可用邻站:Q',alt.Tooltip('elevation_m:Q',title='海拔 m')])
                labels=alt.Chart(pts).mark_text(dy=-19,fontSize=14,color='#b6c8dc').encode(x=x,y=y,text='站点:N')
                chart=points+labels
                if edges:
                    lines=alt.Chart(pd.DataFrame(edges)).mark_line(stroke='#a5c5cc',strokeWidth=2,strokeDash=[5,5]).encode(x=x,y=y,detail='edge:N',order='order:Q')
                    chart=lines+chart
                plot(chart,320)
                st.caption('虚线连接可相互参照的站点。')
            with right,st.container(border=True, key='panel_spatial_workspace_2'):
                st.markdown('### 四站概况')
                counts=df.groupby('station_id').size()
                for _,station in pts.iterrows():
                    name=station['站点']
                    neighbors=int(station['可用邻站'])
                    st.markdown(f'**{name}**')
                    st.caption(f'{int(counts[station.station_id]):,} 条观测 · 海拔 {station.elevation_m:g} m · {neighbors} 个可用邻站')
                st.download_button('导出四站观测 CSV',archive.read_bytes(),'气检_四站观测_2023至2026.csv','text/csv',width='stretch')
    if tab2.open:
        with tab2:
            with st.container(border=True, key='panel_spatial_all_months'):
                st.markdown('### 四站月度气温 · 全部资料')
                monthly=df.dropna(subset=['temp_c']).copy()
                monthly['month']=pd.to_datetime(monthly.time.dt.strftime('%Y-%m-01'),utc=True)
                monthly=monthly.groupby(['station_id','month'],as_index=False).agg(temp_c=('temp_c','mean'),hours=('temp_c','size'))
                monthly['站点']=monthly.station_id.map(LABELS)
                monthly['月份']=monthly['month'].dt.strftime('%Y-%m')
                overview=alt.Chart(monthly).mark_line(point=alt.OverlayMarkDef(size=38),strokeWidth=2.3).encode(
                    x=alt.X('month:T',title='月份 UTC',scale=alt.Scale(type='utc'),axis=alt.Axis(format='%Y-%m',tickCount=8,labelAngle=0)),
                    y=alt.Y('temp_c:Q',title='月平均气温 °C',scale=alt.Scale(zero=False)),
                    color=alt.Color('站点:N',title=None,scale=alt.Scale(domain=list(LABELS.values()),range=PALETTE)),
                    tooltip=['站点:N','月份:N',alt.Tooltip('temp_c:Q',title='月平均气温 °C',format='.1f'),alt.Tooltip('hours:Q',title='有效小时数')])
                plot(overview.interactive(bind_y=False),270)
                st.caption('每个月使用当月实际取得的整点气温；缺报小时不参与平均。下方可选任意日期查看逐时曲线。')
            with st.container(border=True, key='panel_spatial_workspace_3'):
                f1,f2=st.columns([2,1])
                with f1:
                    stations=st.multiselect('对比站点',list(LABELS),default=list(LABELS)[:3],format_func=lambda s:LABELS[s],key='v94_sites')
                with f2:
                    day=st.date_input('起始日期 · UTC',value=pd.Timestamp('2026-06-20').date(),min_value=df.time.min().date(),max_value=df.time.max().date(),key='v94_date')
                start=pd.Timestamp(day,tz='UTC')
                end=start+pd.Timedelta(days=5)
                z=df[df.station_id.isin(stations)&(df.time>=start)&(df.time<end)].copy()
                z['站点']=z.station_id.map(LABELS)
                z['时间 UTC']=z.time.dt.strftime('%Y-%m-%d %H:%M')
                if z.empty:
                    st.info('请选择有观测的站点和日期。')
                else:
                    st.markdown('### 五天气温走势')
                    line=alt.Chart(z).mark_line(strokeWidth=2.4).encode(
                        x=alt.X('time:T',title='时间 UTC',scale=alt.Scale(type='utc'),axis=alt.Axis(format='%m-%d %H:%M',labelAngle=0,tickCount=5)),
                        y=alt.Y('temp_c:Q',title='气温 °C',scale=alt.Scale(zero=False)),
                        color=alt.Color('站点:N',title=None,scale=alt.Scale(domain=list(LABELS.values()),range=PALETTE)),
                        tooltip=['站点:N',alt.Tooltip('时间 UTC:N'),alt.Tooltip('temp_c:Q',title='气温 °C',format='.1f')])
                    plot(line.interactive(bind_y=False),330)
                    with st.expander('按小时比较平均气温'):
                        hourly=z.assign(hour=z.time.dt.hour).groupby(['站点','hour'],as_index=False).temp_c.mean()
                        heat=alt.Chart(hourly).mark_rect(cornerRadius=3).encode(
                            x=alt.X('hour:O',title='小时 UTC',axis=alt.Axis(labelAngle=0),scale=alt.Scale(paddingInner=.08)),
                            y=alt.Y('站点:N',title=None,scale=alt.Scale(paddingInner=.12)),
                            color=alt.Color('temp_c:Q',title='平均气温 °C',scale=alt.Scale(scheme='tealblues'),legend=alt.Legend(orient='bottom')),
                            tooltip=['站点:N',alt.Tooltip('hour:O',title='小时 UTC'),alt.Tooltip('temp_c:Q',title='平均气温 °C',format='.1f')])
                        plot(heat,max(120,60*len(stations)))
                        st.caption('统计范围与上方所选站点、五天时段一致。')
    if tab3.open:
        with tab3:
            st.caption('事件来自 2026 年 1—9 月逐时观测。只在实验副本中加入模拟漂移，原始观测不变。')
            with st.container(border=True, key='panel_spatial_workspace_4'):
                event=st.selectbox('选择模拟事件',meta.event_id.tolist(),key='spatial_event',
                    format_func=lambda eid:(lambda r:f'{LABELS[r.station_id]} · {pd.Timestamp(r.onset_utc):%m月%d日} · 缓慢偏移')(meta.loc[meta.event_id.eq(eid)].iloc[0]))
                entry=meta.loc[meta.event_id.eq(event)].iloc[0]
                t0=pd.Timestamp(entry.onset_utc)
                slope=.12 * (-1 if (1+t0.quarter)%2 else 1)
                s=df[df.station_id.eq(entry.station_id)&df.time.between(t0-pd.Timedelta(hours=8),t0+pd.Timedelta(hours=47))].sort_values('time').copy()
                elapsed=(s.time-t0).dt.total_seconds()/3600
                inside=(elapsed>=0)&(elapsed<36)
                s['原始观测']=s.temp_c
                s['模拟漂移']=s.temp_c
                s.loc[inside,'模拟漂移']=np.rint(s.loc[inside,'temp_c']+np.clip(elapsed[inside]*slope,-5,5))
                lines=s.melt(id_vars=['time'],value_vars=['原始观测','模拟漂移'],var_name='数据',value_name='气温')
                lines['时间 UTC']=lines.time.dt.strftime('%Y-%m-%d %H:%M')
                chart=alt.Chart(lines).mark_line(strokeWidth=2.5).encode(
                    x=alt.X('time:T',title='时间 UTC',scale=alt.Scale(type='utc'),axis=alt.Axis(format='%m-%d %H:%M',tickCount=6,labelAngle=0)),
                    y=alt.Y('气温:Q',title='气温 °C',scale=alt.Scale(zero=False)),
                    color=alt.Color('数据:N',title=None,scale=alt.Scale(domain=['原始观测','模拟漂移'],range=['#43d4c0','#f2b66d'])),
                    strokeDash=alt.StrokeDash('数据:N',scale=alt.Scale(domain=['原始观测','模拟漂移'],range=[[1,0],[5,3]]),legend=None),
                    tooltip=['时间 UTC:N','数据:N',alt.Tooltip('气温:Q',format='.1f')])
                plot(chart.interactive(bind_y=False),340)
                st.caption('青色：原始观测；金色：加入人工漂移后的实验副本。')
                result_file=root/'reports/continuous_four_station_20261029/evaluation.json'
                detected=None
                if result_file.exists():
                    result=json.loads(result_file.read_text(encoding='utf-8'))
                    detected=next((x['detected'] for x in result['test']['event_details'] if x['event_id']==event),None)
                a,b,c=st.columns(3)
                a.metric('模拟变化速率',f'{slope:+.2f} °C / h')
                b.metric('发生变化的观测',int(entry.changed_points))
                c.metric('事件检测结果','检出' if detected else ('未检出' if detected is False else '计算中'))
            with st.expander('查看全部模拟漂移事件'):
                table=meta[['station_id','onset_utc','changed_points']].copy()
                table.station_id=table.station_id.map(LABELS)
                table.columns=['站点','开始时间 UTC','发生变化的观测']
                st.dataframe(table,hide_index=True,width='stretch')
