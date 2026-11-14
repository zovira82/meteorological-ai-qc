"""Guided observation QC and review using the existing verified Python engine."""
from __future__ import annotations
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st
from qijian.v6_console_engine import FROZEN_SNAPSHOTS, qc_from_source, sample_csv
from qijian.v2_review_policy import receipt, append_receipt, DECISIONS
from ui_shell import navigate, page_heading, plot, stat, PALETTE

STATIONS = {'54511099999':'北京首都机场','54527099999':'天津站','54527399999':'天津滨海机场',
            'CHI0000ZBAD':'北京大兴','CHI0000ZBTJ':'天津滨海','CHI0000ZBSJ':'石家庄正定','METAR_ZBAA':'北京首都'}
LANES = {'hard':'硬约束异常','review':'疑似异常','candidate':'极端天气候选','retain':'常规保留'}
TYPES = {'stuck':'卡死','drift':'漂移','spike':'突刺','unit':'单位异常','normal':'未注入','unverified':'待核验'}
COLORS = {'hard':'#ff8792','review':'#f3bd75','candidate':'#b69cff','retain':'#5b91c7'}
FULL_MODE = '四站完整历史观测 · 已保存结果'
MODES = {'快速演示 · 四站冬季片段':'快速演示 · 471 条',FULL_MODE:'四站完整历史观测', '上传CSV · 运行模型':'导入 CSV'}
SOURCE_LABELS = {'快速演示 · 四站冬季片段':'四站冬季片段 · 2023-12-18 至 12-22 · 历史检测结果',FULL_MODE:'四站历史观测 · 2023 年 1 月至 2026 年 9 月',
                 'NOAA真实观测 · 冻结结果':'历史观测 · 已保存检测结果',
                 '人工故障挑战 · 冻结结果':'历史观测 + 模拟故障 · 已保存检测结果',
                 '上传CSV · 运行模型':'导入观测 · 本次模型检测'}


@st.cache_resource(show_spinner=False)
def _saved_source(root, mode, result_stamp, observation_stamp):
    """Share the immutable built-in snapshot across local page reruns."""
    return qc_from_source(root, mode, decode_evidence=False)


def _load_source(root, mode, file_bytes=None):
    if mode in FROZEN_SNAPSHOTS:
        result_file, observation_file, _ = FROZEN_SNAPSHOTS[mode]
        data, meaning, digest = _saved_source(
            root, mode, (root / result_file).stat().st_mtime_ns,
            (root / observation_file).stat().st_mtime_ns,
        )
    else:
        data, meaning, digest = qc_from_source(root, mode, file_bytes)
    st.session_state.update(qc_data=data, qc_source=meaning, qc_data_sha=digest, qc_mode_loaded=mode)
    st.session_state.pop('review_row_id', None)
    st.session_state.pop('qc_review_scope', None)


def _export(data):
    result = data.copy()
    for col in ['neighbor_evidence_v2', 'rule_evidence']:
        if col in result:
            result[col] = result[col].map(lambda x: json.dumps(x, ensure_ascii=False) if isinstance(x, (list, dict)) else str(x))
    return result.to_csv(index=False).encode('utf-8-sig')


def source_is_ready(state):
    if 'qc_data' not in state or state.get('qc_mode_loaded')!=state.get('qc_mode'):
        return False
    if str(state.get('qc_mode','')).startswith('上传'):
        upload=state.get('qc_upload')
        return upload is not None and sha256(upload.getvalue()).hexdigest()==state.get('qc_data_sha')
    return True


def _open_review(row_id):
    st.session_state.review_row_id = row_id
    navigate('案例复核')


def _record_table(data, namespace, preferred=None):
    pending = data[data.lane != 'retain']
    if preferred is not None:
        pending = pending[pending.row_id.astype(str) == str(preferred)]
    if pending.empty:
        st.success('当前范围内没有待复核记录。')
        return None
    from ai_workbench import order_for_review
    rows = order_for_review(pending).head(500)
    visible = rows[['station_id','time','temp_c','lane','suspected_type']].copy()
    visible.station_id = visible.station_id.astype(str).map(lambda x: STATIONS.get(x, x))
    visible.time = visible.time.dt.strftime('%Y-%m-%d %H:%M')
    visible.lane = visible.lane.map(LANES)
    visible.suspected_type = visible.suspected_type.map(lambda x: TYPES.get(str(x), str(x)))
    visible.columns = ['站点','时间 UTC','气温 °C','质检结论','疑似类型']
    selection = st.dataframe(visible, hide_index=True, width='stretch', height=min(330, 40+len(rows)*35),
                             on_select='rerun', selection_mode='single-row', key=f'records_{namespace}',
                             column_config={'气温 °C':st.column_config.NumberColumn(format='%.1f')})
    selected = selection.selection.rows
    index = selected[0] if selected and selected[0] < len(rows) else 0
    return rows.iloc[index]


def _review_detail(data, chosen, manifest, namespace):
    from ai_workbench import assessments, render_assessment
    report = assessments().get(chosen.row_id)
    if report:
        with st.expander('AI 研判依据与复核优先级', expanded=True):
            render_assessment(report, compact=True)
    chosen=chosen.copy()
    for field in ('neighbor_evidence_v2','rule_evidence'):
        value=chosen.get(field)
        if isinstance(value,str):
            chosen[field]=json.loads(value) if value.strip() else []
    st.markdown(f'### {STATIONS.get(str(chosen.station_id), str(chosen.station_id))} · {chosen.time:%m月%d日 %H:%M}')
    st.markdown(f'<div class="review-tag">{escape(LANES.get(chosen.lane, str(chosen.lane)))}</div>', unsafe_allow_html=True)
    history = data[(data.station_id == chosen.station_id) & data.time.between(chosen.time-pd.Timedelta(hours=48), chosen.time)].sort_values('time')
    left, right = st.columns([2.1,1], gap='large')
    with left, st.container(border=True, key='panel_qc_workspace_1'):
        st.markdown('**本站与邻站 · 过去 48 小时**')
        frame = history.melt(id_vars='time', value_vars=['temp_c','neighbor_temp_v2'], var_name='来源', value_name='气温').dropna()
        frame['时间 UTC'] = frame.time.dt.strftime('%Y-%m-%d %H:%M')
        frame['来源'] = frame['来源'].replace({'temp_c':'本站观测','neighbor_temp_v2':'邻站参考'})
        line = alt.Chart(frame).mark_line(strokeWidth=2.5, point=alt.OverlayMarkDef(size=25)).encode(
            x=alt.X('time:T', title='时间 UTC', scale=alt.Scale(type='utc'), axis=alt.Axis(format='%m-%d %H:%M', labelAngle=0, tickCount=5)),
            y=alt.Y('气温:Q', title='气温 °C', scale=alt.Scale(zero=False)),
            color=alt.Color('来源:N', scale=alt.Scale(domain=['本站观测','邻站参考'],range=PALETTE[:2]), title=None),
            tooltip=[alt.Tooltip('时间 UTC:N'), '来源:N', alt.Tooltip('气温:Q',format='.1f')])
        marker = alt.Chart(pd.DataFrame({'time':[chosen.time], 'temp_c':[chosen.temp_c]})).mark_circle(size=110,color='#c4544b').encode(x='time:T',y='temp_c:Q')
        plot((line+marker).interactive(bind_y=False), 290)
    with right, st.container(border=True, key='panel_qc_workspace_2'):
        st.markdown('**这条记录的证据**')
        residual = f'{chosen.neighbor_residual:+.2f} °C' if pd.notna(chosen.neighbor_residual) else '暂无邻站参考'
        facts = [('观测气温',f'{chosen.temp_c:.1f} °C'), ('相对邻站温差',residual), ('连续相同读数',f'{chosen.run_hours:.1f} 小时'), ('空间支持指数',f'{chosen.support_index:.1%}')]
        for name,value in facts:
            st.markdown(f'<div class="evidence-line">{name}<br><strong>{value}</strong></div>',unsafe_allow_html=True)
    with st.expander('查看规则与检测分数'):
        a,b,c=st.columns(3)
        a.metric('模型分数',f'{chosen.model_probability:.3f}')
        b.metric('卡死证据',f'{chosen.stuck_score:.3f}')
        c.metric('漂移证据',f'{chosen.drift_score:.3f}')
        st.json({'规则':chosen.rule_evidence if isinstance(chosen.rule_evidence,list) else str(chosen.rule_evidence), '邻站':chosen.neighbor_evidence_v2 if isinstance(chosen.neighbor_evidence_v2,list) else str(chosen.neighbor_evidence_v2)})
    with st.container(border=True, key='panel_qc_workspace_3'):
        st.markdown('### 保存复核判断')
        with st.form(f'review_form_{namespace}_{chosen.row_id}'):
            a,b=st.columns([1,2])
            with a: reviewer=st.text_input('复核人',max_chars=100)
            with b: decision=st.selectbox('复核结论',DECISIONS)
            note=st.text_area('判断依据',placeholder='例如：邻站同步升温，保留本次观测。',max_chars=2000,height=90)
            submit=st.form_submit_button('保存复核记录',type='primary')
        if submit:
            try:
                versions={x:manifest[x] for x in ['model_sha256','rules_sha256','config_sha256']}
                versions['data_sha256']=st.session_state.qc_data_sha
                item=receipt(chosen,reviewer=reviewer,decision=decision,note=note,versions=versions,test_only=True)
                if report:
                    item['ai_assessment'] = {
                        'report_sha256': sha256(json.dumps(report, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
                        'created_at_utc': report['created_at_utc'],
                        'model': report['provider_model'],
                        'conclusion': report['result']['conclusion'],
                        'priority': report['result']['priority'],
                    }
                saved=append_receipt(item)
                st.session_state['last_review_receipt']=(str(chosen.row_id),saved)
                st.success('复核记录已保存。')
            except (ValueError,OSError,KeyError) as exc:
                st.error(str(exc))
        saved=st.session_state.get('last_review_receipt')
        if saved and saved[0]==str(chosen.row_id):
            st.download_button('下载复核记录 JSON',json.dumps(saved[1],ensure_ascii=False,indent=2), '气检_复核记录.json','application/json',key=f'review_download_{namespace}')


def selected_record_ids(selection, name):
    value=selection.get(name,[])
    if isinstance(value,list):
        return [str(item['row_id']) for item in value if isinstance(item,dict) and 'row_id' in item]
    if isinstance(value,dict):
        ids=value.get('row_id',[])
        return [str(item) for item in ids] if isinstance(ids,list) else [str(ids)]
    return []


def selected_window(data, selection):
    """Translate Vega's UTC millisecond interval into the exact table/export scope."""
    bounds=selection.get('time_window',{}).get('time',[])
    if not isinstance(bounds,(list,tuple)) or len(bounds)!=2:
        return data
    try:
        values=pd.to_datetime(bounds,unit='ms',utc=True) if all(isinstance(v,(float,int)) for v in bounds) else pd.to_datetime(bounds,utc=True,format="ISO8601")
        return data[data.time.between(values.min(),values.max())]
    except (TypeError,ValueError,OverflowError):
        return data


def interactive_observations(data,namespace,station,period):
    if data.empty:
        st.info('当前时段没有观测，请更换筛选条件。')
        return data,None
    epoch_key=f'chart_epoch_{namespace}'
    if st.button('重置图表选择',key=f'reset_curve_{namespace}',type='tertiary'):
        st.session_state[epoch_key]=st.session_state.get(epoch_key,0)+1
    # Only send chart fields to the browser; evidence stays in the local table.
    curve=data[['row_id','station_id','time','temp_c','lane']].copy()
    curve['站点']=curve.station_id.astype(str).map(lambda x:STATIONS.get(x,x))
    curve['状态']=curve.lane.map(LANES)
    curve['时间 UTC']=curve.time.dt.strftime('%Y-%m-%d %H:%M')
    if len(curve)>4000:
        curve=pd.concat([curve[curve.lane=='retain'].iloc[::max(1,len(curve)//2000)],curve[curve.lane!='retain']]).sort_values('time')
    key=f'curve_{namespace}_{station}_{period}_{st.session_state.get(epoch_key,0)}'
    detail_slot=st.empty()
    window=alt.selection_interval(name='time_window',encodings=['x'])
    overview=alt.Chart(curve).mark_line(strokeWidth=1,color='#5887bb',opacity=.8).encode(x=alt.X('time:T',title=None,scale=alt.Scale(type='utc'),axis=alt.Axis(format='%m-%d',tickCount=7,grid=False)),y=alt.Y('temp_c:Q',title=None,axis=None,scale=alt.Scale(zero=False)),detail='站点:N').properties(height=110,background='#101c2c').add_params(window).configure_view(stroke=None)
    event=st.altair_chart(overview,width='stretch',theme=None,key=key+'_overview',on_select='rerun')
    filtered=selected_window(data,event.selection if event else {})
    visible=curve[curve.row_id.isin(filtered.row_id)]
    focus=alt.selection_point(name='focus_record',fields=['row_id'],on='click',nearest=True,empty=False,clear='dblclick')
    x=alt.X('time:T',title=None,scale=alt.Scale(type='utc'),axis=alt.Axis(format='%m-%d %H:%M',tickCount=5,labelAngle=0))
    base=alt.Chart(visible).mark_line(strokeWidth=2).encode(x=x,y=alt.Y('temp_c:Q',title='气温 °C',scale=alt.Scale(zero=False)),color=alt.Color('站点:N',title=None,scale=alt.Scale(range=PALETTE),legend=alt.Legend(orient='top',columns=3)),tooltip=['时间 UTC:N','站点:N',alt.Tooltip('temp_c:Q',title='气温 °C',format='.1f'),'状态:N'])
    points=alt.Chart(visible[visible.lane!='retain']).mark_circle(stroke='#101c2c',strokeWidth=1).encode(x=x,y=alt.Y('temp_c:Q',scale=alt.Scale(zero=False)),size=alt.condition(focus,alt.value(170),alt.value(65)),color=alt.Color('状态:N',title=None,scale=alt.Scale(domain=list(LANES.values())[:3],range=list(COLORS.values())[:3]),legend=alt.Legend(orient='bottom',columns=3)),tooltip=['时间 UTC:N','站点:N',alt.Tooltip('temp_c:Q',title='气温 °C',format='.1f'),'状态:N']).add_params(focus)
    detail=(base+points).resolve_scale(color='independent').properties(height=400,background='#101c2c').configure_view(stroke=None)
    scope=sha256((str(filtered.time.min())+str(filtered.time.max())).encode()).hexdigest()[:8]
    with detail_slot.container():
        focus_event=st.altair_chart(detail,width='stretch',theme=None,key=key+'_detail_'+scope,on_select='rerun')
    focus_ids=selected_record_ids(focus_event.selection,'focus_record') if focus_event else []
    preferred=str(focus_ids[0]) if focus_ids and str(focus_ids[0]) in filtered.row_id.astype(str).values else None
    st.caption(f'当前范围 {len(filtered):,} 条观测 · 悬停查看数值；点击异常点定位记录；下方导航条拖选时间。')
    return filtered,preferred


def render_quality_control(root:Path, manifest:dict, review_only=False):
    page_heading('异常复核' if review_only else '智能质检', '核对事件证据，保存处理结论；原始观测始终保留。' if review_only else '整理连续异常，调查事件原因，定位需要处理的观测。')
    if not review_only:
        ready=source_is_ready(st.session_state)
        with st.expander('数据来源与导入', expanded=not ready):
            available = list(MODES) if (root/'reports/continuous_four_station_20261029/real_background_predictions.csv').exists() else ['NOAA真实观测 · 冻结结果','上传CSV · 运行模型']
            if st.session_state.get('qc_mode') not in available:
                st.session_state.qc_mode=available[0]
            mode=st.radio('数据来源',available,format_func=lambda x:MODES.get(x,'历史观测示例'),horizontal=True,key='qc_mode')
            file_bytes=None
            if mode=='上传CSV · 运行模型':
                upload=st.file_uploader('选择观测 CSV',type=['csv'],key='qc_upload')
                file_bytes=upload.getvalue() if upload else None
                st.caption('包含站点编号 station_id、带时区的时间 time 和气象观测列。')
                st.download_button('下载 CSV 格式示例',sample_csv(),'气检_上传格式示例_模拟数据.csv','text/csv',key='qc_sample_csv')
            action,note=st.columns([1,3])
            with action:
                run=st.button('开始质检' if mode.startswith('上传') else '加载示例结果',type='primary',width='stretch',key='qc_run',disabled=mode.startswith('上传') and not file_bytes)
            with note: st.caption(SOURCE_LABELS[mode]+' · 时间 UTC')
        autorun=st.session_state.pop('qc_autorun',False)
        if run or autorun:
            try:
                with st.spinner('正在检测观测…' if mode.startswith('上传') else '正在载入观测…'):
                    _load_source(root,mode,file_bytes)
                st.rerun()
            except (ValueError,OSError,KeyError,TypeError) as exc:
                st.error(f'无法完成质检：{exc}')
                return
        if st.session_state.get('qc_mode_loaded')!=mode:
            st.info('选择好数据后，点击上方按钮开始。')
            return
        if mode.startswith('上传') and (not file_bytes or sha256(file_bytes).hexdigest()!=st.session_state.qc_data_sha):
            st.info('文件已更换，请点击「开始质检」生成本次结果。')
            return
    if 'qc_data' not in st.session_state:
        with st.container(border=True, key='panel_qc_workspace_5'):
            st.markdown('### 先准备一份观测数据')
            st.write('完成质检后，待复核记录会显示在这里。')
            sample_mode=FULL_MODE if (root/'reports/continuous_four_station_20261029/real_background_predictions.csv').exists() else 'NOAA真实观测 · 冻结结果'
            st.button('用示例开始',type='primary',on_click=navigate,args=('智能质检',sample_mode,True))
        return
    data=st.session_state.qc_data
    if data.empty:
        st.info('这份数据没有可检测记录。')
        return
    namespace=sha256((st.session_state.qc_data_sha+st.session_state.qc_mode_loaded).encode()).hexdigest()[:10]
    st.caption(f'{SOURCE_LABELS[st.session_state.qc_mode_loaded]} · {data.time.min():%Y-%m-%d} 至 {data.time.max():%Y-%m-%d} · UTC')
    mode_view=st.radio('查看方式',['事件研判','逐条观测'],horizontal=True,key='qc_view_mode',label_visibility='collapsed')
    if mode_view=='事件研判':
        from event_workspace import render_events
        render_events(review_only=review_only)
        return
    if review_only:
        from ai_workbench import order_for_review
        choices=order_for_review(data[data.lane!='retain'])
        scope=st.session_state.get('qc_review_scope')
        if scope and scope.get('digest')==st.session_state.qc_data_sha:
            choices=choices[choices.row_id.astype(str).isin(scope['ids'])]
            st.caption('与智能质检页当前站点、时段及图表选择同步。')
            if st.button('查看本次数据的全部待复核记录',key='review_show_all'):
                st.session_state.pop('qc_review_scope',None)
                st.rerun()
        if choices.empty:
            st.info('当前筛选范围没有待复核记录。')
            return
        records={row.row_id:row for _,row in choices.iterrows()}
        ids=list(records)
        labels={rid:f'{STATIONS.get(str(row.station_id),row.station_id)} · {row.time:%m-%d %H:%M} UTC · {LANES[row.lane]}' for rid,row in records.items()}
        key=f'review_choice_{namespace}'
        requested=st.session_state.pop('review_row_id',None)
        if requested is not None:
            st.session_state[key]=requested if requested in records else None
        elif key not in st.session_state:
            st.session_state[key]=ids[0]
        elif st.session_state[key] is not None and st.session_state[key] not in records:
            st.session_state[key]=ids[0]
        selected=st.selectbox('待复核记录',ids,index=None,key=key,
                              placeholder='选择一条待复核记录',format_func=lambda rid:labels.get(rid,'记录已更新'))
        chosen=records.get(selected)
        if chosen is None:
            st.info('请选择一条待复核记录。')
        else:
            _review_detail(data,chosen,manifest,namespace)
        st.button('返回检测结果',on_click=navigate,args=('智能质检',st.session_state.qc_mode_loaded))
        return
    a,b,c,d=st.columns(4)
    for box,label,value,note in [(a,'观测总数',f'{len(data):,}','本次数据'), (b,'待复核记录',f'{int((data.lane!="retain").sum()):,}','含极端天气候选'), (c,'硬约束异常',f'{int((data.lane=="hard").sum()):,}','优先关注'), (d,'观测站点',data.station_id.nunique(),'可按站点筛选')]:
        with box: stat(label,value,note)
    with st.container(border=True, key='panel_qc_workspace_6'):
        st.markdown('### 观测曲线')
        f1,f2=st.columns(2)
        ids=sorted(data.station_id.astype(str).unique())
        with f1: station=st.selectbox('查看站点',['全部站点']+ids,format_func=lambda x:STATIONS.get(x,x),key=f'filter_station_{namespace}')
        with f2: period=st.selectbox('查看时段',['最近 7 天','最近 30 天','全部时段'],key=f'filter_period_{namespace}')
        subset=data if station=='全部站点' else data[data.station_id.astype(str)==station]
        if period!='全部时段':
            subset=subset[subset.time>=data.time.max()-pd.Timedelta(days=7 if period=='最近 7 天' else 30)]
        filtered,preferred=interactive_observations(subset,namespace,station,period)
        st.session_state.qc_review_scope={'digest':st.session_state.qc_data_sha,
                                          'ids':filtered.loc[filtered.lane!='retain','row_id'].astype(str).tolist()}
    with st.container(border=True,key='panel_qc_distribution'):
        a,b=st.columns([1.5,1])
        with a:
            st.markdown('### 异常发生在哪些天')
            daily=filtered.assign(日期=filtered.time.dt.strftime('%m-%d'),状态=filtered.lane.map(LANES))
            daily=daily[daily.lane!='retain'].groupby(['日期','状态'],as_index=False).size().rename(columns={'size':'记录数'})
            if daily.empty:st.caption('当前范围没有待复核记录。')
            else:
                bars=alt.Chart(daily).mark_bar(cornerRadiusTopLeft=3,cornerRadiusTopRight=3).encode(x=alt.X('日期:N',title=None,axis=alt.Axis(labelAngle=0,tickCount=8)),y=alt.Y('记录数:Q',title='待复核记录',axis=alt.Axis(tickMinStep=1)),color=alt.Color('状态:N',title=None,scale=alt.Scale(domain=list(LANES.values()),range=list(COLORS.values()))),tooltip=['日期:N','状态:N','记录数:Q'])
                plot(bars,250)
        with b:
            st.markdown('### 当前时段的质检分布')
            counts=filtered.lane.value_counts().reindex(list(LANES),fill_value=0).rename_axis('lane').reset_index(name='数量')
            counts['状态']=counts.lane.map(LANES)
            chart=alt.Chart(counts).mark_bar(cornerRadiusEnd=3,size=16).encode(y=alt.Y('状态:N',title=None,sort=list(LANES.values())),x=alt.X('数量:Q',title='记录数',axis=alt.Axis(tickMinStep=1)),color=alt.Color('状态:N',scale=alt.Scale(domain=list(LANES.values()),range=list(COLORS.values())),legend=None),tooltip=['状态:N','数量:Q'])
            plot(chart,250)
    with st.container(border=True, key='panel_qc_workspace_7'):
        st.markdown('### 待复核记录')
        st.caption('按复核优先级排序；点击一行，再打开对应证据。列表与时间拖选同步；点击曲线上的异常点可单独定位。')
        chosen=_record_table(filtered,f'{namespace}_{station}_{period}_{sha256((str(filtered.time.min())+str(filtered.time.max())+str(preferred)).encode()).hexdigest()[:8]}',preferred)
        a,b,c=st.columns([1.1,1.1,1.3])
        with a:
            if chosen is not None:
                st.button('复核选中记录',type='primary',width='stretch',on_click=_open_review,args=(str(chosen.row_id),),key='qc_review_selected')
        with b: st.download_button('导出当前筛选 CSV',lambda:_export(filtered),'气检_筛选结果.csv','text/csv',width='stretch',on_click='ignore')
        with c:
            if len(data)>20_000 and st.session_state.qc_mode_loaded in FROZEN_SNAPSHOTS:
                export_panel=st.expander('导出全部质检结果',key=f'full_export_{namespace}',on_change='rerun')
                if export_panel.open:
                    with export_panel:
                        source_file=FROZEN_SNAPSHOTS[st.session_state.qc_mode_loaded][0]
                        st.download_button('下载完整 CSV',(root/source_file).read_bytes,
                                           '气检_全部质检结果.csv','text/csv',width='stretch',on_click='ignore')
            else:
                st.download_button('导出全部质检结果',lambda:_export(data),
                                   '气检_全部质检结果.csv','text/csv',width='stretch',on_click='ignore')
    st.button('查看统计分析',icon=':material/bar_chart:',on_click=navigate,args=('多维分析',))
