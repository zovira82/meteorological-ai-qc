"""Shared navigation and visual language for the local Qijian application."""
from html import escape
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

PALETTE = ['#64a8ff', '#43d4c0', '#f2b66d', '#b29aff']


def chart_theme():
    return {'config': {
        'background': '#101c2c', 'font': 'Microsoft YaHei',
        'view': {'stroke': None},
        'axis': {'labelFontSize': 13, 'titleFontSize': 14, 'titlePadding': 14,
                 'labelColor': '#9aacbf', 'titleColor': '#c6d3e4',
                 'gridColor': '#233248', 'domainColor': '#34445b', 'tickColor': '#34445b'},
        'legend': {'labelFontSize': 13, 'titleFontSize': 13, 'labelColor': '#b6c8dc',
                   'titleColor': '#c6d3e4', 'orient': 'top', 'padding': 12, 'columns': 2},
        'range': {'category': PALETTE},
    }}


def plot(chart, height=320):
    st.altair_chart(chart.properties(height=height, background='#101c2c').configure_view(stroke=None),
                    width='stretch', theme=None)


def navigate(view, mode=None, autorun=False):
    st.session_state.workspace_view = view
    if view == '智能质检' and mode is None:
        mode = st.session_state.get('qc_mode_loaded')
    if mode is not None:
        st.session_state.qc_mode = mode
    if autorun:
        st.session_state.qc_autorun = True


def page_heading(title, subtitle, eyebrow='气检 / 观测质量工作台'):
    st.markdown(f'<div class="page-eyebrow">{escape(eyebrow)}</div><h1>{escape(title)}</h1>'
                f'<div class="page-description">{escape(subtitle)}</div>', unsafe_allow_html=True)


def stat(label, value, note=''):
    st.markdown(f'<div class="qx-stat"><span>{escape(label)}</span><strong>{escape(str(value))}</strong>'
                f'<small>{escape(note)}</small></div>', unsafe_allow_html=True)


def shell():
    st.set_page_config(page_title='气检 · 气象观测质检', page_icon='◉', layout='wide', initial_sidebar_state='auto')
    alt.theme.register('qijian_dark', enable=True)(chart_theme)
    st.markdown(f'<style>{Path(__file__).with_name("theme.css").read_text(encoding="utf-8")}</style>', unsafe_allow_html=True)
    st.markdown(f'<style>{Path(__file__).with_name("event_theme.css").read_text(encoding="utf-8")}</style>', unsafe_allow_html=True)
    st.session_state.setdefault('workspace_view', '首页')
    if st.session_state.workspace_view=='AI研判':st.session_state.workspace_view='智能质检'
    if st.session_state.workspace_view in {'实验对比', '漂移实验'}:
        st.session_state.workspace_view = '实验评估'
    elif st.session_state.workspace_view == '扩展证据':
        st.session_state.workspace_view = '四站空间实验'
    with st.sidebar:
        st.markdown('<div class="qx-brand"><span class="qx-logo">◉</span><div>气检<small>气象观测质检</small></div></div>', unsafe_allow_html=True)
        st.caption('工作空间')
        routes = [('首页', '首页', ':material/home:', 'home'),
                  ('智能质检', '智能质检', ':material/query_stats:', 'qc'),
                  ('案例复核', '异常复核', ':material/fact_check:', 'review'),
                  ('四站空间实验', '站点对比', ':material/hub:', 'spatial')]
        for route, label, icon, key in routes:
            st.button(label, icon=icon, key=f'nav_{key}', width='stretch',
                      type='primary' if st.session_state.workspace_view == route else 'tertiary',
                      on_click=navigate, args=(route,))
        st.button('使用指南', icon=':material/explore:', key='nav_guide', width='stretch',
                  type='primary' if st.session_state.workspace_view == '使用指南' else 'tertiary',
                  on_click=navigate, args=('使用指南',))
        st.divider()
        st.button('统计分析', icon=':material/bar_chart:', key='nav_analytics', width='stretch',
                  type='primary' if st.session_state.workspace_view == '多维分析' else 'tertiary',
                  on_click=navigate, args=('多维分析',))
        with st.expander('实验与资料', expanded=st.session_state.workspace_view in ['项目总览','历史案例','技术机制','实验评估','数据溯源']):
            for route in ['项目总览','历史案例','技术机制','实验评估','数据溯源']:
                st.button(route, key=f'nav_{route}', width='stretch',
                          type='primary' if st.session_state.workspace_view == route else 'tertiary',
                          on_click=navigate, args=(route,))
        st.markdown('<div class="sidebar-note"><span class="live-dot"></span> 本地工作空间<br><small>导入 · 检测 · 复核 · 导出</small></div>', unsafe_allow_html=True)
    st.html('<span id="qx-current-route" data-view="'+escape(st.session_state.workspace_view,quote=True)+'" hidden></span><script>'+Path(__file__).with_name('navigation.js').read_text(encoding='utf-8')+'</script>',unsafe_allow_javascript=True)
    if st.session_state.get('_last_route') != st.session_state.workspace_view:
        st.html("<script>document.querySelector('[data-testid=stMain]')?.scrollTo(0,0);</script>", unsafe_allow_javascript=True)
        st.session_state._last_route = st.session_state.workspace_view
    if st.session_state.workspace_view == '首页' and st.session_state.get('home_present',False):
        st.markdown('<style>[data-testid="stSidebar"]{display:none!important}.block-container{max-width:1820px!important;padding:1.7rem 3.5rem 1rem!important}.st-key-home_hero{padding:38px 48px 26px!important}.st-key-home_hero .atlas-network{max-width:850px;margin:-34px -25px -18px!important}.st-key-home_hero .hero-product{font-size:102px!important}.st-key-home_hero .hero-subtitle{font-size:34px!important}.st-key-home_hero .hero-description{font-size:18px!important}.st-key-home_hero .hero-copy{padding-top:45px!important}.st-key-home_tasks{margin-top:4px!important}</style>',unsafe_allow_html=True)
    return st.session_state.workspace_view


@st.cache_data(show_spinner=False)
def _sample_stats(root):
    frame = pd.read_csv(root / 'reports/v2_innovation/run_20261016/real_background_predictions.csv',
                        usecols=['station_id', 'time'])
    return len(frame), frame.station_id.nunique()


def render_home(root):
    from atlas_visual import atlas_data, render_atlas, feature_figure
    overview=atlas_data(root)
    a,b=st.columns([4,1.1],vertical_alignment='center')
    with a:st.markdown('<div class="home-topline">气检 <span>气象观测质量分析软件</span></div>',unsafe_allow_html=True)
    with b:st.toggle('展示模式',key='home_present',help='收起导航，扩展主视觉，适合演示与截图。')
    if 'qc_data' in st.session_state and not st.session_state.get('home_present'):
        with st.container(key='home_resume'):
            context,action=st.columns([3,1],vertical_alignment='center')
            frame=st.session_state.qc_data
            context.markdown(f'**继续当前工作**　{len(frame):,} 条观测 · {frame.station_id.nunique()} 个站点')
            context.caption(f'{pd.to_datetime(frame.time).min():%Y-%m-%d} 至 {pd.to_datetime(frame.time).max():%Y-%m-%d} UTC · 已载入资料')
            action.button('继续研判',type='primary',key='home_resume_work',width='stretch',on_click=navigate,args=('智能质检',st.session_state.get('qc_mode_loaded')))
    with st.container(key='home_hero'):
        left,right=st.columns([.84,1.35],gap='small',vertical_alignment='center')
        with left:
            st.markdown('<div class="hero-copy"><div class="hero-product">气检</div><h1 class="hero-subtitle">极端天气保真质检</h1><p class="hero-description">识别异常观测，对照时空证据。<br>让真实天气变化被看见、被保留。</p></div>',unsafe_allow_html=True)
            a,b=st.columns([1,1],gap='small')
            sample_mode='快速演示 · 四站冬季片段'
            with a:st.button('体验示例',type='primary',icon=':material/play_arrow:',width='stretch',key='home_sample',on_click=navigate,args=('智能质检',sample_mode,True))
            with b:st.button('导入数据',icon=':material/upload_file:',width='stretch',key='home_upload',on_click=navigate,args=('智能质检','上传CSV · 运行模型'))
            st.button('查看操作指南',key='home_guide',type='tertiary',on_click=navigate,args=('使用指南',))
        with right:render_atlas(root)
        st.markdown(f'<div class="atlas-metrics"><div><strong>4<span>站</span></strong><small>京津冀观测网络</small></div><div><strong>{overview["count"]:,}<span>条</span></strong><small>历史气象观测</small></div><div><strong>{overview["days"]}<span>天</span></strong><small>观测覆盖时间</small></div><div class="atlas-period"><span>资料时段</span><b>{overview["period"]}</b></div></div>',unsafe_allow_html=True)
    with st.container(key='home_tasks'):
        tasks=[('qc','观测质检','检测突刺、卡死与漂移，定位需要关注的记录。','智能质检','进入智能质检','home_qc'),('spatial','站点对比','对照气温走势与空间关系，查看邻站参照。','四站空间实验','打开站点对比','home_spatial'),('review','证据复核','查看规则与观测证据，保存判断并导出结果。','案例复核','进入异常复核','home_review')]
        for col,(kind,title,desc,route,label,key) in zip(st.columns(3,gap='medium'),tasks):
            with col,st.container(key='home_feature_'+kind):
                st.markdown(f'<div class="feature-top"><h3>{title}</h3>{feature_figure(kind)}</div><p class="feature-description">{desc}</p>',unsafe_allow_html=True)
                st.button(label,icon=':material/arrow_forward:',key=key,type='tertiary',on_click=navigate,args=(route,))
    if 'qc_data' in st.session_state and not st.session_state.get('home_present'):
        st.button(f'继续本次质检 · {len(st.session_state.qc_data):,} 条观测',key='home_continue',on_click=navigate,args=('智能质检',st.session_state.qc_mode_loaded))


def render_guide():
    root = Path(__file__).resolve().parents[1]
    sample_mode = ('四站完整历史观测 · 已保存结果'
                   if (root / 'reports/continuous_four_station_20261029/real_background_predictions.csv').exists()
                   else 'NOAA真实观测 · 冻结结果')
    page_heading('使用指南','按一次完整任务，认识气检的四个工作环节。','气检 / 快速上手')
    st.info('智能质检默认按事件整理连续疑点。可调查单个事件或批量调查，在异常复核页保存事件结论；切换“逐条观测”仍可使用原有记录与曲线流程。')
    steps=['01 准备数据','02 查看检测','03 对照证据','04 导出结果']
    selected=st.radio('操作流程',steps,horizontal=True,key='guide_step',label_visibility='collapsed')
    i=steps.index(selected)
    content=[('准备一份气象观测','第一次使用可以直接打开历史观测示例，查看已保存的检测结果。自己的数据可从智能质检页上传 CSV，并下载格式示例。',['station_id：观测站编号','time：带时区的观测时间','temp_c：气温，单位 °C'],'打开历史观测示例','智能质检'),('找到需要关注的时段','先选站点和时间范围，再在曲线下方的时间导航条拖选。曲线、分布图和待复核列表会围绕选定时段展示。',['蓝色曲线：本站气温','红 / 金 / 紫色标记：不同质检状态','悬停查看数值，点击异常点定位记录'],'进入智能质检','智能质检'),('给异常记录一个判断','在待复核列表选中记录，打开证据。对照本站与邻站的变化，再填写复核人、结论和判断依据。',['硬约束异常：触发物理或一致性约束','疑似异常：需要人工查看','极端天气候选：保留并继续核验'],'打开异常复核','案例复核'),('带走分析与复核结果','智能质检页可以导出当前筛选或全部结果；统计分析页可导出 HTML 分析报告；复核完成后可下载 JSON 回执。',['CSV：逐条观测和质检结果','HTML：图表与统计报告','JSON：本次人工复核记录'],'打开统计分析','多维分析')]
    title,desc,items,label,route=content[i]
    with st.container(border=True,key='panel_guide'):
        left,right=st.columns([.35,2])
        with left: st.markdown(f'<div class="guide-number">0{i+1}</div>',unsafe_allow_html=True)
        with right:
            st.subheader(title);st.write(desc)
            for item in items:st.markdown(f'• {item}')
            if i==0:st.button(label,type='primary',on_click=navigate,args=(route,sample_mode,True))
            else:st.button(label,type='primary',on_click=navigate,args=(route,))
    st.caption('所有图表中的 UTC 表示世界协调时。北京时间 = UTC + 8 小时。')


def render_mechanisms(manifest):
    page_heading('技术机制','时空证据、分型检测与复核闭环。','气检 / METHOD ATLAS')
    with st.expander('事件归组与 AI 调查如何衔接'):
        st.write('检测器先发现读数疑点；同站相邻疑点间隔不超过 3 小时，按天气候选和其他异常分别归组。DeepSeek 必须检查整个事件、观测与规则、时间变化、邻站和项目方法五类证据，才能提交带引用的结论。')
        st.write('AI 结论用于调整事件复核优先级。硬约束异常始终优先；最终由人工保存处理决定，并记录是否与 AI 存在分歧。原始读数不自动修复。未连接模型时，不生成模拟的 AI 结论。')
    choices=['QX-01 · 时空多证据门控','QX-02 · 精度感知分型','QX-03 · 三级复核与回执']
    selected=st.radio('技术模块',choices,horizontal=True,key='mechanism_tab',label_visibility='collapsed')
    i=choices.index(selected)
    specs=[('01','极端候选保护','时空多证据门控','物理约束 → 时空支持 → 分层门控',[('物理底线','范围与露点约束优先，硬约束始终保留。'),('支持证据','邻站一致性 × 到达时效 × 覆盖 × 历史持续性。'),('分层门控','验证集选择门槛，有支持候选使用更高阈值；支持不足单列。')]),('02','量化精度感知','卡死与漂移分型','报告精度 → 时间连续性 → 空间残差',[('报告台阶','用过去 48 小时估计 0.1 / 0.2 / 0.5 / 1 °C 量化台阶。'),('卡死证据','运行长度联合邻站、露点与历史变化，区分稳定天气代理。'),('漂移证据','12 小时空间残差斜率、拟合一致性、过去基线与局部变化。')]),('03','预算约束','三级复核与证据回执','三级分流 → 因果派单 → 证据回执',[('三级分流','硬约束异常、疑似需复核、保留候选待核验。'),('因果派单','固定 UTC 时隙内使用已到达资料，硬约束优先并抑制重复。'),('证据回执','源值、评估值、时点、邻站、四种版本哈希与人工结论追加留存。')])]
    num,tag,title,flow,rows=specs[i]
    from atlas_visual import feature_figure
    left,right=st.columns([.9,1.6],gap='large')
    with left:
        st.markdown(f'<div class="method-cover"><div class="method-index">QX / {num}</div><div class="method-figure">{feature_figure(["spatial","qc","review"][i])}</div><small>{tag}</small><h2>{title}</h2></div>',unsafe_allow_html=True)
    with right:
        st.markdown('<div class="section-kicker">PROCESS <span>处理链路</span></div>',unsafe_allow_html=True)
        for j,(name,body) in enumerate(rows):
            st.markdown(f'<div class="method-row"><span>0{j+1}</span><div><h3>{name}</h3><p>{body}</p></div></div>',unsafe_allow_html=True)
        st.button('在观测中查看证据',icon=':material/arrow_forward:',on_click=navigate,args=('案例复核',))
    with st.expander('参数与参考方法'):
        st.json(manifest['thresholds'])
        st.markdown('[HadISD · 序列与邻站质控](https://www.metoffice.gov.uk/hadobs/hadisd/)　 /　 [NIST EWMA · 漂移监测](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc324.htm)')

