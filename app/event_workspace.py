"""Event investigation inside the existing QC and review pages; no embedded apps."""
import json
import threading
import uuid
from html import escape
import altair as alt
import pandas as pd
import streamlit as st
from ai_workbench import current_jobs, workers
from agent import config, run_agent, ROOT
from connection_store import load_connection, save_connection, forget_connection
from event_engine import discover, event_list, event_detail, save_review, reviews
from ui_shell import navigate, plot

REVIEW_LOCK = threading.Lock()
JOB_LOCK = threading.Lock()
TOOL_NAMES = {'inspect_event':'事件范围', 'inspect_observation':'观测与规则',
              'inspect_time_window':'时间变化', 'inspect_neighbors':'邻站对照', 'search_methods':'方法检索'}


def session():
    digest = st.session_state.qc_data_sha
    if st.session_state.get('events_digest') != digest:
        st.session_state.events_cache = discover(st.session_state.qc_data, digest)
        st.session_state.events_digest = digest
        st.session_state.pop('event_selected', None)
        st.session_state.event_page = 0
    return dict(frame=st.session_state.qc_data, digest=digest, events=st.session_state.events_cache,
                ai_jobs=current_jobs(), api_key=st.session_state.get('ai_api_key',''),
                ai_model=st.session_state.get('ai_model_name',''))


@st.dialog('DeepSeek 连接设置')
def connection():
    saved=load_connection(ROOT)
    configured=config()
    current_key=st.session_state.get('ai_api_key') or configured['DEEPSEEK_API_KEY']
    if saved:
        st.success('已记住本机连接，重开系统会自动读取。')
    elif current_key:
        st.info('已有可用密钥。保留输入框为空即可沿用。')
    st.caption('记住后，密钥由 Windows 当前账户加密保存在本机用户目录，不写入工程或导出报告。保存不会调用模型。')
    with st.form('event_connection'):
        key=st.text_input('API 密钥',type='password',placeholder='已配置，留空保留原密钥' if current_key else '输入 DeepSeek API 密钥')
        model=st.text_input('模型名称',value=st.session_state.get('ai_model_name') or configured['DEEPSEEK_MODEL'] or 'deepseek-flash')
        remember=st.checkbox('记住本机连接',value=True,help='仅此 Windows 账户和此项目可自动读取；取消勾选则仅保留当前会话。')
        if st.form_submit_button('保存连接设置',type='primary'):
            effective=key.strip() or current_key
            try:
                if not effective:raise ValueError('请先输入 API 密钥。')
                if not model.strip():raise ValueError('请填写模型名称。')
                if remember:save_connection(ROOT,effective,model)
                else:forget_connection(ROOT)
                st.session_state.ai_api_key=effective
                st.session_state.ai_model_name=model.strip()
                st.session_state.event_connection_notice='已记住本机连接，下次打开自动读取。' if remember else '连接仅保留在当前会话。'
                st.rerun()
            except (OSError,ValueError) as exc:
                st.error(str(exc) if isinstance(exc,ValueError) else '保存失败，请检查本机用户目录是否可写。')
    if saved and st.button('清除本机已保存连接',type='tertiary'):
        forget_connection(ROOT)
        st.session_state.pop('ai_api_key',None)
        st.session_state.pop('ai_model_name',None)
        st.session_state.event_connection_notice='已清除本机保存的连接；如 .env 或环境变量另有配置，仍可从那里读取。'
        st.rerun()


def investigate(source, ids):
    if not (source['api_key'] or config()['DEEPSEEK_API_KEY']):
        connection()
        return
    if any(j['state'] in ('running','queued') for j in current_jobs()):
        st.warning('请等待当前调查完成，或取消还未开始的任务。')
        return
    lookup={e['id']:e for e in source['events']}
    for eid in ids[:20]:
        event=lookup[eid]
        job=dict(id=uuid.uuid4().hex,event_id=eid,row_id=event['representative'],digest=source['digest'],state='queued',trace=[])
        st.session_state.investigation_jobs.append(job)
        snapshot={**source,'event':event}
        def work(j=job,s=snapshot):
            with JOB_LOCK:
                if j['state']=='cancelled':return
                j['state']='running'
            run_agent(s,j['row_id'],j)
        workers().submit(work)
    st.rerun()


def select_event(eid):
    st.session_state.event_selected=eid


def export_events(items):
    rows=[{'站点':e['station'],'开始 UTC':e['start'],'结束 UTC':e['end'],'影响记录':e['count'],
           '待核查线索':e['title'],'AI 判断':(e['ai'] or {}).get('conclusion','未调查'),
           'AI 优先级':(e['ai'] or {}).get('priority',''),
           '人工处理':(e['review'] or {}).get('decision','未处理'),
           '复核人':(e['review'] or {}).get('reviewer','')} for e in items]
    out=pd.DataFrame(rows)
    for col in out.select_dtypes(include=['object','string']).columns:
        out[col]=out[col].map(lambda x:"'"+x if isinstance(x,str) and x.startswith(('=','+','-','@')) else x)
    return out.to_csv(index=False).encode('utf-8-sig')


def change_event_page(delta):
    st.session_state.event_page=max(0,st.session_state.get('event_page',0)+delta)


def open_event_review():
    navigate('案例复核')
    st.rerun(scope='app')


def report_preview(text, limit=190):
    text=str(text).strip()
    if len(text)<=limit:return text
    cut=text.rfind('。',0,limit)
    return text[:cut+1]+'…' if cut>=limit//2 else text[:limit]+'…'


def render_full_report(report,event_id):
    result=report['result']
    panel=st.expander(f'完整研判报告 · {len(result["claims"])} 条依据',key='event_report_'+event_id,on_change='rerun')
    if not panel.open:return
    with panel:
        summary,limits,refs=st.tabs(['研判依据','反证与核查','引用原始证据'],key='event_report_tabs_'+event_id,on_change='rerun')
        if summary.open:
            with summary:
                st.write(result['summary'])
                columns=st.columns(2,gap='large')
                for index,claim in enumerate(result['claims']):
                    with columns[index%2]:
                        st.markdown('<div class="event-claim">'+escape(claim['statement'])+'<small>'+escape(' / '.join(claim['evidence_ids']))+'</small></div>',unsafe_allow_html=True)
        if limits.open:
            with limits:
                left,right=st.columns(2,gap='large')
                with left:
                    st.markdown('**反证与不确定性**')
                    for text in result['counter_evidence']:st.write('• '+text)
                    st.write(result['uncertainty'])
                with right:
                    st.markdown('**建议核查动作**')
                    for index,text in enumerate(result['next_checks'],1):st.write(f'{index}. {text}')
        if refs.open:
            with refs:
                for eid,item in report['evidence'].items():
                    with st.expander(eid+' · '+TOOL_NAMES.get(item['tool'],item['tool'])):
                        st.json(item['result'],expanded=False)


@st.fragment
def render_events(review_only=False):
    notice=st.session_state.pop('event_connection_notice',None)
    if notice:st.success(notice)
    source=session();items=event_list(source);reports=[e for e in items if e['ai']]
    processed=[e for e in items if e['review']]
    running=any(j['state'] in ('running','queued') for j in source['ai_jobs'])
    metrics=[('观测记录',f'{len(source["frame"]):,}','当前载入资料'),
             ('待查证记录 → 事件',f'{sum(e["count"] for e in items):,} → {len(items):,}','连续疑点归组'),
             ('AI 已调查',str(len(reports)),'真实模型有效报告'),
             ('人工已处理',str(len(processed)),'保存处理范围与依据')]
    st.markdown('<div class="event-metrics">'+''.join(f'<div><span>{a}</span><strong>{b}</strong><small>{c}</small></div>' for a,b,c in metrics)+'</div>',unsafe_allow_html=True)
    if not items:
        st.success('本次资料没有待查证事件，可切换逐条观测查看完整结果。')
        return
    a,b,c,d=st.columns([1.1,1.1,1.1,1.2])
    with a: station=st.selectbox('站点',['全部站点']+sorted({e['station'] for e in items}),key='event_station')
    with b: state=st.selectbox('处理状态',['全部事件','待调查','待处理','已处理'],key='event_status')
    with c: budget=st.selectbox('每批调查上限',[3,5,10,20],index=1,key='event_budget')
    with d:
        st.write('')
        if st.button('模型连接设置',icon=':material/settings:',width='stretch'):connection()
    statuses={'待调查':'pending','待处理':'assessed','已处理':'reviewed'}
    visible=[e for e in items if (station=='全部站点' or e['station']==station) and (state=='全部事件' or e['status']==statuses[state])]
    targets=[e['id'] for e in visible if not e['ai'] and not e['review']][:budget]
    actions=st.columns([1.2,1,1,2])
    if actions[0].button(f'优先调查 {len(targets)} 个事件',type='primary',disabled=not targets or running,width='stretch'):
        investigate(source,targets)
    actions[1].download_button('导出处理清单',lambda:export_events(items),'气检_事件处理清单.csv','text/csv',width='stretch',on_click='ignore')
    if running and actions[2].button('取消未开始任务',width='stretch'):
        with JOB_LOCK:
            for job in current_jobs():
                if job['state']=='queued':job['state']='cancelled'
        st.rerun()
    with actions[3]:st.caption('AI 调查会向 DeepSeek 发送事件相关证据，按接口用量计费。')
    if not visible:
        st.info('没有符合筛选条件的事件。')
        return
    if st.session_state.get('event_selected') not in {e['id'] for e in visible}:
        st.session_state.event_selected=visible[0]['id']
    selected=st.session_state.event_selected
    detail=event_detail(source,selected);event=detail['event'];report=detail['report']
    jobs=[j for j in current_jobs() if j.get('event_id')==selected];job=jobs[-1] if jobs else None
    with st.container(key='event_canvas'):
        queue,evidence,verdict=st.columns([.86,1.65,1.08],gap='medium')
        with queue,st.container(key='event_queue'):
            st.markdown(f'### 事件队列 <small>{len(visible)} 个</small>',unsafe_allow_html=True)
            page=min(st.session_state.get('event_page',0),(len(visible)-1)//7)
            for item in visible[page*7:(page+1)*7]:
                tag='已处理' if item['review'] else 'AI 已调查' if item['ai'] else '硬约束' if item['hard'] else '待查证'
                label=f'{item["station"]} · {item["count"]} 条\n{item["title"]}\n{item["start"][:16].replace("T"," ")} · {tag}'
                st.button(label,key='event_pick_'+item['id'],type='primary' if item['id']==selected else 'secondary',
                          width='stretch',on_click=select_event,args=(item['id'],))
            p1,p2,p3=st.columns([1,1.5,1])
            p1.button('‹',disabled=page==0,key='event_prev',on_click=change_event_page,args=(-1,))
            p2.caption(f'{page+1} / {(len(visible)-1)//7+1}')
            p3.button('›',disabled=(page+1)*7>=len(visible),key='event_next',on_click=change_event_page,args=(1,))
        with evidence,st.container(key='event_evidence'):
            st.markdown('<div class="event-eyebrow">事件证据 / '+escape(selected[:8].upper())+'</div>',unsafe_allow_html=True)
            st.subheader(event['station']+' · '+event['title'])
            st.caption(event['start'][:16].replace('T',' ')+' — '+event['end'][:16].replace('T',' ')+' UTC')
            low='—' if event['temp_min'] is None else f'{event["temp_min"]:.1f}'
            high='—' if event['temp_max'] is None else f'{event["temp_max"]:.1f}'
            st.markdown(f'<div class="event-facts"><div><small>影响观测</small><b>{event["count"]} <em>条</em></b></div><div><small>事件跨度</small><b>{event["duration_hours"]:g} <em>小时</em></b></div><div><small>温度范围</small><b>{low}—{high} <em>°C</em></b></div></div>',unsafe_allow_html=True)
            history=pd.DataFrame(detail['history']);history['time']=pd.to_datetime(history.time,utc=True)
            st.markdown('**本站与邻站变化**')
            value_cols=[c for c in ['temp_c','neighbor_temp_v2'] if c in history]
            long=history.melt(id_vars='time',value_vars=value_cols,var_name='来源',value_name='气温')
            long['来源']=long['来源'].replace({'temp_c':'本站气温','neighbor_temp_v2':'邻站参考'})
            curve=alt.Chart(long).mark_line(strokeWidth=2).encode(x=alt.X('time:T',title=None,scale=alt.Scale(type='utc'),axis=alt.Axis(format='%m-%d %H:%M',tickCount=4,labelAngle=0)),y=alt.Y('气温:Q',scale=alt.Scale(zero=False),title='°C'),color=alt.Color('来源:N',scale=alt.Scale(domain=['本站气温','邻站参考'],range=['#6bc5bf','#92a9c5']),title=None),tooltip=[alt.Tooltip('time:T',title='时间 UTC',format='%Y-%m-%d %H:%M'),'来源:N',alt.Tooltip('气温:Q',format='.1f')])
            window=pd.DataFrame({'start':[pd.Timestamp(event['start'])],'end':[pd.Timestamp(event['end'])]})
            shade=alt.Chart(window).mark_rect(color='#e0b16e',opacity=.12).encode(x='start:T',x2='end:T')
            plot(shade+curve,270)
            st.caption('阴影为事件时段 · 取证截止事件结束时刻 · 缺测保留为空')
            st.markdown('**AI 取证进度**')
            @st.fragment(run_every='1s' if running else None)
            def progress():
                latest=[j for j in current_jobs() if j.get('event_id')==selected]
                current=latest[-1] if latest else None
                used={t['tool'] for t in current.get('trace',[])} if current else set()
                st.markdown('<div class="event-tools">'+''.join(f'<div><i>{"✓" if name in used else f"0{i+1}"}</i><span>{label}</span><small>{"已取证" if name in used else "待调查"}</small></div>' for i,(name,label) in enumerate(TOOL_NAMES.items()))+'</div>',unsafe_allow_html=True)
                if running and not any(j['state'] in ('running','queued') for j in current_jobs()):st.rerun()
            progress()
            with st.expander('查看事件观测明细'):
                st.dataframe(history[history.time>=pd.Timestamp(event['start'])],hide_index=True,width='stretch',height=240)
                st.caption('长事件图表可能抽样；完整资料可在逐条观测视图导出。')
            with st.expander('事件分组依据'):
                st.write('同一站点的待查证读数，间隔不超过 3 小时，合并为一个事件；天气候选和其他异常分别归组。分组是待调查线索，不代表已确认故障。')
        with verdict,st.container(key='event_verdict'):
            st.markdown('### AI 研判与处理')
            if report:
                result=report['result']
                st.caption('DeepSeek · '+result['priority']+'复核优先级')
                st.subheader(result['conclusion'])
                st.write(report_preview(result['summary']))
                st.markdown('**判断边界**')
                st.write(report_preview(result['uncertainty'],120))
                if result['next_checks']:
                    st.markdown('**优先核查**')
                    st.write(report_preview(result['next_checks'][0],120))
                st.caption(f'以上为摘要；{len(result["claims"])} 条完整依据、反证与引用见下方「完整研判报告」。')
                st.download_button('下载完整报告',lambda:json.dumps(report,ensure_ascii=False,indent=2),'气检_事件调查.json','application/json',on_click='ignore')
            elif job and job['state'] in ('queued','running'):
                st.info('已加入队列，等待调查。' if job['state']=='queued' else 'AI 正在调用工具核查这段事件。切换页面不会中断任务。')
            else:
                st.markdown('<div class="event-empty"><span>事件 → 证据 → 判断</span><h3>查清这段异常的原因</h3><p>核查持续性、邻站变化与反证，比较天气和设备两种解释。</p></div>',unsafe_allow_html=True)
                if job and job['state']=='error':st.error(job['error'])
                if st.button('调查当前事件',type='primary',disabled=running,width='stretch'):
                    investigate(source,[selected])
                st.caption('未调用模型时，不展示 AI 判断。')
            if review_only:
                render_review(source,detail)
            else:
                st.divider()
                st.markdown('**核对完成后，保存你的判断**')
                st.caption('进入原异常复核页，处理当前事件并保存证据回执。')
                if st.button('处理当前事件',icon=':material/fact_check:',width='stretch'):
                    open_event_review()
                if detail['reviews']:st.success('最近处理：'+detail['reviews'][-1]['decision'])
    if report:
        with st.container(key='event_report_panel'):
            render_full_report(report,selected)
    if review_only:
        records=reviews(source['digest'])
        with st.expander(f'本次事件处理记录 · {len(records)} 条'):
            if records:
                st.dataframe(pd.DataFrame([{'结论':r['decision'],'复核人':r['reviewer'],'依据':r['note'],'AI 判断':r['ai_conclusion'],'与 AI 一致':r['agrees_with_ai'],'时间 UTC':r['created_at_utc']} for r in records]),hide_index=True,width='stretch')
                st.download_button('导出事件回执',json.dumps(records,ensure_ascii=False,indent=2),'气检_事件复核回执.json','application/json')
            else:st.caption('完成处理后，回执会显示在这里。')


def render_review(source,detail):
    event,report=detail['event'],detail['report']
    st.divider();st.markdown('**保存事件处理结论**')
    with st.form('event_review_'+event['id']):
        decision=st.selectbox('处理结论',['保留观测','标记待维护核查','证据不足，继续观察'])
        reviewer=st.text_input('复核人',max_chars=100)
        note=st.text_area('判断依据',max_chars=2000,placeholder='结合观测曲线、设备资料或 AI 证据填写',height=100)
        opinion=st.selectbox('与 AI 判断是否一致',['暂不评价','一致，采纳判断','存在分歧']) if report else '暂不评价'
        submit=st.form_submit_button('确认并保存',type='primary',width='stretch')
    if submit:
        try:
            with REVIEW_LOCK:
                saved=save_review(source,dict(event_id=event['id'],reviewer=reviewer,note=note,decision=decision,agrees_with_ai=None if opinion=='暂不评价' else opinion=='一致，采纳判断'))
            st.session_state.event_last_saved=saved
            st.rerun()
        except ValueError as exc:st.error(str(exc))
    saved=st.session_state.get('event_last_saved')
    if saved and saved['event_id']==event['id'] and saved['data_sha256']==source['digest']:
        st.success('处理结论已保存，原始观测未修改。')
        st.download_button('下载本次回执',json.dumps(saved,ensure_ascii=False,indent=2),'气检_事件回执.json','application/json')
