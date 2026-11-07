"""Evidence-driven AI stage integrated with the complete observation workspace."""
import json
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent import config, run_agent
from ui_shell import navigate, page_heading, stat

TOOL_NAMES = {'inspect_observation': '观测与规则', 'inspect_time_window': '历史变化',
              'inspect_neighbors': '邻站对照', 'search_methods': '方法检索'}


@st.cache_resource
def workers():
    return ThreadPoolExecutor(max_workers=2, thread_name_prefix='qijian-investigation')


def current_jobs():
    digest = st.session_state.get('qc_data_sha')
    jobs = st.session_state.setdefault('investigation_jobs', [])
    if digest and st.session_state.get('investigation_loaded_digest') != digest:
        known = {job['id'] for job in jobs}
        for path in (ROOT / 'data/ai_investigations').glob('*.json'):
            if path.stem in known:
                continue
            try:
                report = json.loads(path.read_text(encoding='utf-8'))
                if report.get('data_sha256') == digest and report.get('live_model') is True:
                    jobs.append(dict(id=path.stem, digest=digest, row_id=report['row_id'], event_id=report.get('event',{}).get('id'),
                                     state='done', report=report,
                                     trace=list(report['evidence'].values())))
            except (OSError, ValueError, KeyError):
                continue
        st.session_state.investigation_loaded_digest = digest
    return [job for job in jobs if job.get('digest') == digest]


def assessments():
    return {job['row_id']: job['report'] for job in current_jobs() if job['state'] == 'done'}


def open_ai_review(row_id):
    st.session_state.pop('qc_review_scope', None)
    st.session_state.review_row_id = row_id
    navigate('案例复核')


def order_for_review(frame):
    """Hard physical failures stay first; AI prioritizes within that boundary."""
    reports = assessments()
    ranked = frame.copy()
    ranked['_hard'] = ranked.lane.eq('hard')
    ranked['_ai_rank'] = ranked.row_id.map(lambda rid: {'高': 3, '中': 2, '低': 0}.get(
        reports.get(rid, {}).get('result', {}).get('priority'), 1))
    return ranked.sort_values(['_hard', '_ai_rank', 'priority', 'time'], ascending=False)


def render_assessment(report, *, compact=False):
    result = report['result']
    st.markdown(f"### {result['conclusion']}")
    st.caption(f"AI 复核优先级：{result['priority']} · {report['provider_model']} · {report['created_at_utc']}")
    st.write(result['summary'])
    for claim in result['claims']:
        st.write(claim['statement'] + '  [' + ' / '.join(claim['evidence_ids']) + ']')
    if not compact:
        a, b = st.columns(2)
        with a:
            st.markdown('**反证与不确定性**')
            for item in result['counter_evidence']:
                st.write('• ' + item)
            st.write(result['uncertainty'])
        with b:
            st.markdown('**下一步核查**')
            for item in result['next_checks']:
                st.write('• ' + item)
        with st.expander('逐项核对引用证据'):
            for eid, item in report['evidence'].items():
                st.markdown(f"**{eid} · {TOOL_NAMES.get(item['tool'], item['tool'])}**")
                st.json(item['result'], expanded=False)
        st.download_button('导出 AI 研判报告', json.dumps(report, ensure_ascii=False, indent=2),
                           '气检_AI研判.json', 'application/json', key='ai_report_download')


def render_ai_workspace(root):
    from qc_workspace import FULL_MODE, STATIONS, _load_source
    page_heading('AI 研判', '让模型主动查证，区分天气变化与设备异常，再安排复核。', '气检 / 观测研判工作台')
    with st.expander('DeepSeek 连接设置', expanded=False):
        with st.form('ai_connection'):
            key = st.text_input('API 密钥', type='password', help='仅保存在当前会话内存，也可通过本机 .env 配置。')
            model = st.text_input('模型名称', value=st.session_state.get('ai_model_name') or config()['DEEPSEEK_MODEL'] or 'deepseek-flash')
            if st.form_submit_button('保存连接设置'):
                if key.strip():
                    st.session_state.ai_api_key = key.strip()
                st.session_state.ai_model_name = model.strip()
                st.success('连接设置已保存；尚未发送请求。')
    if 'qc_data' not in st.session_state:
        st.info('先载入观测，AI 会围绕检测出的疑点逐项取证。')
        a, b = st.columns(2)
        if a.button('载入四站历史观测', type='primary'):
            with st.spinner('载入已保存的观测与检测结果…'):
                _load_source(root, FULL_MODE)
            st.rerun()
        b.button('导入自己的 CSV', on_click=navigate, args=('智能质检', '上传CSV · 运行模型'))
        return
    frame = st.session_state.qc_data
    jobs = current_jobs()
    completed = assessments()
    pending = frame[frame.lane != 'retain']
    a, b, c = st.columns(3)
    with a: stat('待查证观测', f'{len(pending):,}', '规则与模型发现的疑点')
    with b: stat('已完成 AI 研判', len(completed), '仅计入真实模型的有效报告')
    with c: stat('高优先级', sum(x['result']['priority'] == '高' for x in completed.values()), '进入人工核查队列')
    st.caption(st.session_state.qc_source + ' · 时间 UTC')
    if pending.empty:
        st.info('本次没有待查证记录。可回到智能质检查看完整观测。')
        return
    left, right = st.columns([1, 1.35], gap='large')
    with left:
        st.subheader('选择调查对象')
        station = st.selectbox('观测站', ['全部站点'] + sorted(pending.station_id.unique().tolist()),
                               format_func=lambda x: STATIONS.get(x, x))
        candidates = order_for_review(pending if station == '全部站点' else pending[pending.station_id == station]).head(200)
        indexed = candidates.set_index('row_id')
        def label(rid):
            row = indexed.loc[rid]
            return f"{STATIONS.get(row.station_id, row.station_id)} · {row.time:%m-%d %H:%M} · {row.temp_c:.1f} °C"
        selected = st.multiselect('本轮观测（最多 5 条）', candidates.row_id.tolist(),
                                  format_func=label, max_selections=5, key='ai_selected_rows', placeholder='选择需要查证的观测')
        st.caption('展示当前站点优先级最高的 200 条；硬约束异常优先。每条调查会读取历史、邻站及项目方法资料。')
        connected = bool(st.session_state.get('ai_api_key') or config()['DEEPSEEK_API_KEY'])
        running = any(job['state'] == 'running' for job in jobs)
        if not connected:
            st.info('展开上方连接设置填写 DeepSeek 密钥后可启动。')
        st.caption('开始后会向 DeepSeek 发送所选观测及相关证据，按接口用量计费。')
        if st.button('开始 AI 研判', type='primary', disabled=not selected or not connected or running):
            session = dict(frame=frame, digest=st.session_state.qc_data_sha,
                           api_key=st.session_state.get('ai_api_key', ''),
                           ai_model=st.session_state.get('ai_model_name', ''))
            for rid in selected:
                job = dict(id=uuid.uuid4().hex, row_id=rid, digest=session['digest'], state='running', trace=[])
                st.session_state.investigation_jobs.append(job)
                workers().submit(run_agent, session, rid, job)
            st.rerun()
        if selected:
            row = indexed.loc[selected[0]]
            st.markdown('**首条观测概况**')
            st.write(f"气温 {row.temp_c:.1f} °C · 连续相同读数 {row.run_hours:.1f} 小时")
            st.button('查看观测与邻站曲线', on_click=open_ai_review, args=(selected[0],))
    with right:
        st.subheader('调查过程与结论')
        @st.fragment(run_every='1s' if running else None)
        def progress():
            active = current_jobs()
            for job in active:
                if job['state'] == 'running':
                    with st.status(f"正在查证 · {job['row_id']}", expanded=True):
                        for item in list(job['trace']):
                            st.write('已完成 · ' + TOOL_NAMES.get(item['tool'], item['tool']))
                        st.caption('模型正在选择工具或综合证据；可切换页面，任务会继续。')
                elif job['state'] == 'error':
                    st.error(job['error'])
            if running and not any(job['state'] == 'running' for job in active):
                st.rerun()
        progress()
        if not completed:
            st.markdown('<div class="ai-empty"><span>01 → 02 → 03</span><h3>从疑点到证据，再到判断</h3><p>模型自主选择调查工具和历史窗口，对照邻站变化、检索方法，形成带引用的判断与复核优先级。</p></div>', unsafe_allow_html=True)
        else:
            def report_label(rid):
                report = completed[rid]
                return f"{STATIONS.get(report['station_id'], report['station_id'])} · {report['observation_time']} · {report['result']['priority']}优先级"
            rid = st.selectbox('已完成的研判', list(completed), format_func=report_label)
            render_assessment(completed[rid])
            st.button('核对证据并保存复核结论', type='primary', on_click=open_ai_review, args=(rid,))
