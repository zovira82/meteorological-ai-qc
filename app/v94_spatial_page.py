"""V9.4 四站空间与2026漂移注入看板。来源真实，故障为合成，模型指标须单独复算。"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

DATA_SHA='f857e86476f8087c05178608f429508d3cd2ab724239a0b9c7b8c13d0a62b34f'
LABELS={'CHI0000ZBAD':'北京大兴','CHI0000ZBTJ':'天津滨海','METAR_ZBAA':'北京首都','CHI0000ZBSJ':'石家庄正定'}
SPATIAL={'CHI0000ZBAD':2,'CHI0000ZBTJ':2,'METAR_ZBAA':2,'CHI0000ZBSJ':0}

@st.cache_data(show_spinner=False)
def _load(path, sha):
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha:raise ValueError('V9.4数据哈希不匹配')
    df=pd.read_csv(__import__('io').BytesIO(data))
    df.time=pd.to_datetime(df.time,utc=True)
    return df


@st.cache_data(show_spinner=False)
def _candidate_points(path, modified_ns):
    del modified_ns
    points=pd.read_csv(path,dtype={'station_id':str})
    points.time=pd.to_datetime(points.time,utc=True)
    return points


def render_v94_spatial(root:Path):
    st.title('四站空间实验')
    st.caption('2026观测 · 多站证据 · 整数漂移挑战')
    raw=root/'data/v94_2026_four_station/observations.csv'
    ledger=root/'reports/v94_four_station/四站注入协议与事件账本.json'
    if not raw.exists() or not ledger.exists():
        st.error('四站观测或注入账本尚未放入V9.4工程');return
    df=_load(raw,DATA_SHA)
    meta=pd.DataFrame(json.loads(ledger.read_text(encoding='utf-8'))['events'])
    a,b,c,d=st.columns(4)
    for box,label,val in zip([a,b,c,d],['观测','站点','双邻站组','模拟漂移事件'],['11,802','4','3','8']):
        with box:st.metric(label,val)
    tab1,tab2,tab3=st.tabs(['站网分析','气温与时序','漂移挑战'])
    with tab1:
        pts=df.groupby('station_id',as_index=False).first()[['station_id','latitude','longitude','elevation_m']]
        pts['站点']=pts.station_id.map(LABELS)
        pts['合格邻站']=pts.station_id.map(SPATIAL)
        edges=[]
        for i,a in pts.iterrows():
            for _,b in pts.iloc[i+1:].iterrows():
                if a['合格邻站'] and b['合格邻站']:
                    from qijian.features import haversine
                    if haversine(a.latitude,a.longitude,b.latitude,b.longitude)<=150 and abs(a.elevation_m-b.elevation_m)<=400:
                        edges.extend([dict(latitude=a.latitude,longitude=a.longitude,group='可用邻站'),dict(latitude=b.latitude,longitude=b.longitude,group='可用邻站'),dict(latitude=np.nan,longitude=np.nan,group='可用邻站')])
        p=alt.Chart(pts).mark_circle(size=240).encode(x=alt.X('longitude:Q',title='经度'),y=alt.Y('latitude:Q',title='纬度'),
                color=alt.Color('合格邻站:N',title='合格邻站数',scale=alt.Scale(domain=[0,2],range=['#e2ae76','#52c7bd'])),
                tooltip=['站点','合格邻站','latitude','longitude','elevation_m'])
        labels=alt.Chart(pts).mark_text(dx=8,dy=-14,fontSize=12,color='#d3e8f6').encode(x='longitude:Q',y='latitude:Q',text='站点:N')
        lines=alt.Chart(pd.DataFrame(edges)).mark_line(stroke='#4b8d96',strokeWidth=1.8).encode(x='longitude:Q',y='latitude:Q',detail='group:N') if edges else None
        st.altair_chart(((lines+p+labels) if lines is not None else p+labels).properties(height=340),width='stretch')
        st.dataframe(pts[['站点','合格邻站','elevation_m']].rename(columns={'elevation_m':'海拔m'}),hide_index=True,width='stretch')
        st.download_button('下载四站观测CSV',raw.read_bytes(),file_name='气检V9.4_四站观测.csv',mime='text/csv',key='v94_download')
    with tab2:
        stations=st.multiselect('查看站点',list(LABELS),default=['CHI0000ZBAD','CHI0000ZBTJ','METAR_ZBAA'],format_func=lambda s:LABELS[s],key='v94_sites')
        day=st.date_input('起始日期（UTC）',value=pd.Timestamp('2026-06-20').date(),min_value=df.time.min().date(),max_value=df.time.max().date(),key='v94_date')
        from_time=pd.Timestamp(day,tz='UTC');to_time=from_time+pd.Timedelta(days=5)
        z=df[df.station_id.isin(stations)&df.time.between(from_time,to_time)].copy();z['站点']=z.station_id.map(LABELS)
        line=alt.Chart(z).mark_line(strokeWidth=2).encode(x=alt.X('time:T',title='UTC时间'),y=alt.Y('temp_c:Q',title='气温℃',scale=alt.Scale(zero=False)),color=alt.Color('站点:N',legend=alt.Legend(orient='bottom')),tooltip=['站点','time:T','temp_c:Q']).interactive()
        st.altair_chart(line.properties(height=310),width='stretch')
        hourly=df.assign(hour=df.time.dt.hour).groupby(['station_id','hour'],as_index=False).temp_c.mean();hourly['站点']=hourly.station_id.map(LABELS)
        heat=alt.Chart(hourly).mark_rect().encode(x=alt.X('hour:O',title='UTC小时'),y=alt.Y('站点:N',title=None),color=alt.Color('temp_c:Q',title='平均气温℃',scale=alt.Scale(scheme='tealblues')),tooltip=['站点','hour','temp_c'])
        st.altair_chart(heat.properties(height=180),width='stretch')
    with tab3:
        event=st.selectbox('模拟漂移事件',meta.event.tolist(),format_func=lambda s:f"{LABELS[s.split('_')[1]]} · {s.split('_')[-1]}" if s.split('_')[1] in LABELS else s)
        entry=meta.loc[meta.event.eq(event)].iloc[0]
        t0=pd.Timestamp(entry.onset_utc)
        s=df[df.station_id.eq(entry.station_id)&df.time.between(t0,t0+pd.Timedelta(hours=47))].sort_values('time').copy()
        elapsed=(s.time-t0).dt.total_seconds()/3600
        s['模拟气温']=np.rint(s.temp_c+np.clip(elapsed*entry.signed_slope_cph,-4,4))
        lines=s.melt(id_vars=['time'],value_vars=['temp_c','模拟气温'],var_name='数据类别',value_name='气温℃')
        ch=alt.Chart(lines).mark_line(point=True).encode(x=alt.X('time:T',title='UTC'),y=alt.Y('气温℃:Q',scale=alt.Scale(zero=False)),color=alt.Color('数据类别:N'),tooltip=['time:T','数据类别','气温℃'])
        candidate=root/'reports/v95_candidate/four_station_predictions.csv'
        receipt=root/'reports/v95_candidate/four_station_metrics.json'
        if candidate.exists() and receipt.exists():
            checked=json.loads(receipt.read_text(encoding='utf-8'))
            if checked.get('source_sha256')==DATA_SHA:
                flags=_candidate_points(candidate,candidate.stat().st_mtime_ns)
                event_flags=flags[flags.row_id.isin(s.row_id)&flags.v95_drift_candidate]
                marked=s[s.row_id.isin(event_flags.row_id)]
                if len(marked):
                    dots=alt.Chart(marked).mark_point(size=125,filled=True,color='#F58A5C',shape='diamond').encode(
                        x='time:T',y='模拟气温:Q',tooltip=['time:T','模拟气温:Q'])
                    ch=ch+dots
                st.caption('橙色菱形：候选算法标记')
        ch=ch.interactive()
        st.altair_chart(ch.properties(height=310),width='stretch')
        st.dataframe(meta[['event','station_id','spatial_neighbors','signed_slope_cph','physically_changed_points','first_changed_elapsed_hour']].rename(columns={'event':'事件','station_id':'站点ID','spatial_neighbors':'空间邻站','signed_slope_cph':'斜率℃/h','physically_changed_points':'变化点','first_changed_elapsed_hour':'首次变化h'}),hide_index=True,width='stretch')
