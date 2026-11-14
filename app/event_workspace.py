"""Event investigation inside the existing QC and review pages; no embedded apps."""
import json
import threading
import uuid
from html import escape
import pandas as pd
import streamlit as st
from ai_workbench import current_jobs, workers
from agent import config, run_agent, ROOT
from connection_store import load_connection, save_connection, forget_connection
from event_engine import discover, event_list, event_detail, save_review, reviews
from ui_shell import navigate
from event_visuals import history_frame, evidence_chart, evidence_times, workflow_html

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


def focus_evidence(eid):
    identity=st.session_state.qc_data_sha+':'+st.session_state.event_selected
    st.session_state.setdefault('event_evidence_focus',{})[identity]=eid


def select_chart_time(chart_key,time_key,options):
    selection=st.session_state.get(chart_key,{}).get('selection',{}).get('observed_time',[])
    if selection and selection[0].get('time_key') in options:
        st.session_state[time_key]=selection[0]['time_key']


def render_evidence_canvas(source,detail):
    event,report=detail['event'],detail['report']
    data=history_frame(detail['history'])
    if data.empty:
        st.info('当前事件没有可绘制的观测，请查看原始记录。')
        return
    identity=source['digest']+':'+event['id']
    focused=st.session_state.get('event_evidence_focus',{}).get(identity)
    times=[]
    if focused and report and focused in report['evidence']:
        item=report['evidence'][focused]
        times=evidence_times(item,data.time.min(),data.time.max())
        st.markdown('<div class="evidence-focus"><b>'+escape(focused+' / '+TOOL_NAMES.get(item['tool'],'原始证据'))+'</b><span>'+('蓝色竖线标记该引用实际返回的观测时刻' if times else '此引用没有当前时间范围内的可定位观测')+'</span></div>',unsafe_allow_html=True)
        if st.button('清除证据定位',key='clear_focus_'+event['id'],type='tertiary'):
            st.session_state['event_evidence_focus'].pop(identity,None)
            st.rerun(scope='fragment')
    st.markdown('<div class="evidence-chart-title"><strong>观测证据</strong><span>点击曲线上的气温点，核对该时刻的原始读数</span></div>',unsafe_allow_html=True)
    options=data.time_key.tolist()
    time_key='observation_time_'+identity
    if st.session_state.get(time_key) not in options:st.session_state[time_key]=options[-1]
    chosen=st.session_state[time_key]
    chart_key='evidence_chart_'+identity
    temperature,residual=evidence_chart(data,event,chosen,times)
    st.altair_chart(temperature,width='stretch',theme=None,
        key=chart_key,on_select=lambda:select_chart_time(chart_key,time_key,options),selection_mode=['observed_time'],
        alt='本站气温与邻站参考，以及本站减邻站温差。上下共用 UTC 时间轴；阴影为事件时段，点击气温点查看读数。')
    st.altair_chart(residual,width='stretch',theme=None,key='residual_'+identity,
        alt='本站气温减邻站参考的温差，与上图使用相同的 UTC 时间范围。缺测不按零处理。')
    st.caption('阴影：事件时段　温差 = 本站 − 邻站参考　缺测与超过 90 分钟的间隔断开显示')
    with st.container(key='observation_inspector'):
        st.selectbox('定位观测时刻（UTC）',options,key=time_key,format_func=lambda value:pd.Timestamp(value).strftime('%Y-%m-%d %H:%M'))
        chosen=st.session_state[time_key]
        row=data[data.time_key==chosen].iloc[0]
        values=[('本站气温',row.temp_c,'°C'),('邻站参考',row.neighbor_temp_v2,'°C'),('相对温差',row.residual,'°C')]
        st.markdown('<div class="observation-readout">'+''.join('<div><span>'+label+'</span><strong>'+('缺测' if pd.isna(value) else f'{value:.1f}')+'<small>'+unit+'</small></strong></div>' for label,value,unit in values)+'</div>',unsafe_allow_html=True)
        with st.expander('该时刻的原始字段与规则'):
            record={k:row[k] for k in ['row_id','time_key','temp_c','neighbor_temp_v2','dewpoint_c','wind_ms','run_hours','lane','rule_evidence'] if k in row}
            st.dataframe(pd.DataFrame([record]),hide_index=True,width='stretch')
            st.caption('邻站参考与规则属于计算结果；未对原始观测作修正。')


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


@st.dialog('核对原始证据',width='large')
def evidence_dialog(report,eid):
    item=report['evidence'][eid]
    st.subheader(eid+' · '+TOOL_NAMES.get(item['tool'],item['tool']))
    st.caption('本次报告实际保存的工具输出。引用存在不等于判断正确，请核对观测与解释是否一致。')
    value=item['result']
    observations=value.get('observations',[])
    if observations:
        st.dataframe(pd.DataFrame(observations),hide_index=True,width='stretch',height=260)
    for method in value.get('items',[]):
        st.markdown('**'+method.get('title','方法')+'**')
        st.write(method.get('text',''))
        st.caption('来源：'+value.get('source','项目方法说明，非外部标准'))
    if value.get('computed_metrics'):
        st.markdown('**程序计算的事件数值**')
        st.json(value['computed_metrics'],expanded=True)
    with st.expander('完整工具输出与参数'):
        st.json(item,expanded=False)
    st.download_button('下载这条证据',json.dumps(item,ensure_ascii=False,indent=2),'观测有据_'+eid+'.json','application/json')


def evidence_buttons(report,claim,prefix):
    ids=[eid for eid in claim['evidence_ids'] if eid in report['evidence']]
    columns=st.columns(max(1,len(ids)))
    for col,eid in zip(columns,ids):
        with col:
            item=report['evidence'][eid]
            if item['result'].get('observations') or item['result'].get('time'):
                st.button('定位 '+eid,key=prefix+'_locate_'+eid,width='stretch',on_click=focus_evidence,args=(eid,),help='在观测曲线上标记这条引用实际包含的时间点')
            if st.button('原始 '+eid,key=prefix+'_'+eid,width='stretch',help=TOOL_NAMES.get(item['tool'],'证据')):
                evidence_dialog(report,eid)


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
    with st.container(key='event_toolbar'):
        a,b,c,d=st.columns([1.25,1.25,1,1],vertical_alignment='bottom')
        with a:station=st.selectbox('站点',['全部站点']+sorted({e['station'] for e in items}),key='event_station',label_visibility='collapsed')
        with b:state=st.selectbox('处理状态',['全部事件','待调查','待处理','已处理'],key='event_status',label_visibility='collapsed')
        with c:
            if st.button('模型连接设置',icon=':material/settings:',width='stretch'):connection()
        statuses={'待调查':'pending','待处理':'assessed','已处理':'reviewed'}
        visible=[e for e in items if (station=='全部站点' or e['station']==station) and (state=='全部事件' or e['status']==statuses[state])]
        with d,st.popover('批量与导出',width='stretch'):
            budget=st.selectbox('每批调查上限',[3,5,10,20],index=1,key='event_budget')
            targets=[e['id'] for e in visible if not e['ai'] and not e['review']][:budget]
            if st.button(f'优先调查 {len(targets)} 个事件',type='primary',disabled=not targets or running,width='stretch'):
                investigate(source,targets)
            st.caption('AI 调查向 DeepSeek 发送相关观测证据，按接口用量计费。')
            st.download_button('导出处理清单',lambda:export_events(items),'气检_事件处理清单.csv','text/csv',width='stretch',on_click='ignore')
            if running and st.button('取消未开始任务',width='stretch'):
                with JOB_LOCK:
                    for job in current_jobs():
                        if job['state']=='queued':job['state']='cancelled'
                st.rerun()
    if not visible:
        st.info('没有符合筛选条件的事件。')
        return
    if st.session_state.get('event_selected') not in {e['id'] for e in visible}:
        st.session_state.event_selected=visible[0]['id']
    selected=st.session_state.event_selected
    detail=event_detail(source,selected);event=detail['event'];report=detail['report']
    jobs=[j for j in current_jobs() if j.get('event_id')==selected];job=jobs[-1] if jobs else None
    st.markdown(workflow_html(report,detail['reviews'],bool(job and job['state'] in ('queued','running'))),unsafe_allow_html=True)
    with st.container(key='event_canvas'):
        queue,evidence,verdict=st.columns([.68,1.62,1.18],gap='small')
        with queue,st.container(key='event_queue'):
            st.markdown(f'### 事件 <small>{len(visible)} 个</small>',unsafe_allow_html=True)
            page_size=8
            page=min(st.session_state.get('event_page',0),(len(visible)-1)//page_size)
            for item in visible[page*page_size:(page+1)*page_size]:
                tag='已复核' if item['review'] else '已调查' if item['ai'] else '待调查'
                label=f'{item["station"]} · {item["count"]} 条\n{item["start"][5:16].replace("T"," ")} · {tag}'
                st.button(label,key='event_pick_'+item['id'],type='primary' if item['id']==selected else 'secondary',
                          width='stretch',on_click=select_event,args=(item['id'],),help=item['title'])
            p1,p2,p3=st.columns([1,1.3,1])
            p1.button('‹',disabled=page==0,key='event_prev',on_click=change_event_page,args=(-1,))
            p2.caption(f'{page+1} / {(len(visible)-1)//page_size+1}')
            p3.button('›',disabled=(page+1)*page_size>=len(visible),key='event_next',on_click=change_event_page,args=(1,))
        with evidence,st.container(key='event_evidence'):
            st.markdown('<div class="event-eyebrow">事件证据 / '+escape(selected[:8].upper())+'</div>',unsafe_allow_html=True)
            st.subheader(event['station']+' · '+event['title'])
            st.caption(event['start'][:16].replace('T',' ')+' — '+event['end'][:16].replace('T',' ')+' UTC')
            low='—' if event['temp_min'] is None else f'{event["temp_min"]:.1f}'
            high='—' if event['temp_max'] is None else f'{event["temp_max"]:.1f}'
            st.markdown(f'<div class="event-facts"><div><small>影响观测</small><b>{event["count"]} <em>条</em></b></div><div><small>事件跨度</small><b>{event["duration_hours"]:g} <em>小时</em></b></div><div><small>温度范围</small><b>{low}—{high} <em>°C</em></b></div></div>',unsafe_allow_html=True)
            render_evidence_canvas(source,detail)
            @st.fragment(run_every='1s' if running else None)
            def progress():
                latest=[j for j in current_jobs() if j.get('event_id')==selected]
                current=latest[-1] if latest else None
                used={t['tool'] for t in current.get('trace',[])} if current else set()
                if report:used.update(e['tool'] for e in report['evidence'].values())
                st.markdown('<div class="event-tool-strip" aria-label="AI 取证进度">'+''.join(f'<span class="{"done" if name in used else "pending"}" title="{"已取证" if name in used else "待调查"}"><i>{"✓" if name in used else "○"}</i>{label}</span>' for name,label in TOOL_NAMES.items())+'</div>',unsafe_allow_html=True)
                if running and not any(j['state'] in ('running','queued') for j in current_jobs()):st.rerun()
            progress()
            with st.expander('查看事件观测明细'):
                st.dataframe(pd.DataFrame(detail['observations']),hide_index=True,width='stretch',height=240)
                st.caption('这里展示事件成员的完整观测；曲线可能抽样。空值是缺测，不代表零。')
            with st.expander('核对事件数值'):
                measured=detail['metrics']
                st.write(f'事件成员 {measured["observation_count"]} 条，缺失气温 {measured["missing_temperature_count"]} 条。')
                st.write(f'时间跨度 {measured["span_hours"]} 小时；相对邻站温差范围 {measured["residual_min_c"]} 至 {measured["residual_max_c"]} °C。')
                st.caption(measured['definition'])
            with st.expander('事件分组依据'):
                st.write('同一站点的待查证读数，间隔不超过 3 小时，合并为一个事件；天气候选和其他异常分别归组。分组是待调查线索，不代表已确认故障。')
        with verdict,st.container(key='event_verdict'):
            st.markdown('### AI 研判')
            if report:
                result=report['result']
                st.markdown('<div class="event-verdict-card"><span>DeepSeek <b>'+escape(result['priority'])+'优先级</b></span><h3>'+escape(result['conclusion'])+'</h3><small>AI 研判供复核参考，最终结论由复核人确认</small></div>',unsafe_allow_html=True)
                analysis,claims,checks=st.tabs(['完整分析',f'依据 {len(result["claims"])}','反证与核查'])
                with analysis,st.container(height=500,key='verdict_reading'):
                    st.write(result['summary'])
                    st.markdown('**判断边界**')
                    st.write(result['uncertainty'])
                with claims,st.container(height=500,key='verdict_claims'):
                    for index,claim in enumerate(result['claims']):
                        st.markdown('<div class="event-claim">'+escape(claim['statement'])+'</div>',unsafe_allow_html=True)
                        evidence_buttons(report,claim,'claim_main_'+selected+'_'+str(index))
                with checks,st.container(height=500,key='verdict_checks'):
                    st.markdown('**反证与不确定性**')
                    for text in result['counter_evidence']:st.write('• '+text)
                    st.write(result['uncertainty'])
                    st.markdown('**建议核查动作**')
                    for index,check in enumerate(result['next_checks'],1):st.write(f'{index}. {check}')
                st.download_button('导出研判报告',lambda:json.dumps(report,ensure_ascii=False,indent=2),'气检_事件调查.json','application/json',on_click='ignore',width='stretch')
            elif job and job['state'] in ('queued','running'):
                st.info('已加入队列，等待调查。' if job['state']=='queued' else 'AI 正在调用工具核查这段事件。切换页面不会中断任务。')
            else:
                st.markdown('<div class="event-empty"><span>事件 → 证据 → 判断</span><h3>查清这段异常的原因</h3><p>核查持续性、邻站变化与反证，比较天气和设备两种解释。</p></div>',unsafe_allow_html=True)
                if job and job['state']=='error':st.error(job['error'])
                if st.button('调查当前事件',type='primary',disabled=running,width='stretch'):
                    investigate(source,[selected])
                st.caption('未调用模型时，不展示 AI 判断。')
            if not review_only:
                st.divider()
                st.caption('核对证据后，填写人工结论并保存回执。')
                if st.button('处理当前事件',icon=':material/fact_check:',type='primary',width='stretch'):
                    open_event_review()
                if detail['reviews']:st.success('最近处理：'+detail['reviews'][-1]['decision'])
            else:
                st.info('查看观测与依据后，在下方填写人工复核结论。')
    if review_only:
        with st.container(key='event_review_desk'):
            render_review(source,detail)
    if review_only:
        records=reviews(source['digest'])
        with st.expander(f'本次事件处理记录 · {len(records)} 条'):
            if records:
                st.dataframe(pd.DataFrame([{'结论':r['decision'],'复核人':r['reviewer'],'依据':r['note'],'AI 判断':r['ai_conclusion'],'与 AI 一致':r['agrees_with_ai'],'时间 UTC':r['created_at_utc']} for r in records]),hide_index=True,width='stretch')
                st.download_button('导出事件回执',json.dumps(records,ensure_ascii=False,indent=2),'气检_事件复核回执.json','application/json')
            else:st.caption('完成处理后，回执会显示在这里。')


def render_review(source,detail):
    event,report=detail['event'],detail['report']
    st.markdown('### 人工复核')
    identity=source['digest']+':'+event['id']
    drafts=st.session_state.setdefault('review_drafts_v2',{})
    latest=detail['reviews'][-1] if detail['reviews'] else None
    draft=drafts.setdefault(identity,dict(reviewer='',note='',decision='证据不足，继续观察',opinion='暂不评价',request_id=uuid.uuid4().hex,expected_previous=latest['sha256'] if latest else None,saved=False))
    def edited(field,widget):
        draft[field]=st.session_state[widget]
        draft['request_id']=uuid.uuid4().hex
        draft['expected_previous']=draft.get('last_sha',draft['expected_previous'])
        draft['saved']=False
    def widget_key(field):
        key='review_v2_'+identity+'_'+field
        if key not in st.session_state:st.session_state[key]=draft[field]
        return key
    st.caption(f'本次处理 {event["station"]}，{event["count"]} 条观测。切换事件时保留已输入的草稿。')
    left,right=st.columns([1,2],gap='large')
    with left:
        key=widget_key('decision')
        st.selectbox('处理结论',['保留观测','标记待维护核查','证据不足，继续观察'],key=key,on_change=edited,args=('decision',key))
        key=widget_key('reviewer')
        st.text_input('复核人',max_chars=100,key=key,on_change=edited,args=('reviewer',key))
    with right:
        key=widget_key('note')
        st.text_area('判断依据',max_chars=2000,placeholder='结合观测曲线、设备资料或 AI 证据填写',height=110,key=key,on_change=edited,args=('note',key))
        if report:
            key=widget_key('opinion')
            st.selectbox('与 AI 判断是否一致',['暂不评价','一致，采纳判断','存在分歧'],key=key,on_change=edited,args=('opinion',key))
    submit=st.button('确认并保存',type='primary',width='stretch',key='save_'+identity,disabled=draft['saved'])
    if submit:
        try:
            with REVIEW_LOCK:
                saved=save_review(source,dict(event_id=event['id'],reviewer=draft['reviewer'],note=draft['note'],decision=draft['decision'],agrees_with_ai=None if draft['opinion']=='暂不评价' else draft['opinion']=='一致，采纳判断',data_sha256=source['digest'],request_id=draft['request_id'],expected_previous=draft['expected_previous']))
            st.session_state.event_last_saved=saved
            draft['saved']=True;draft['last_sha']=saved['sha256']
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
            if '新复核' in str(exc):draft['conflict']=True
    if draft.get('conflict'):
        st.warning('该事件出现了其他修订。请核对下方最新结论，再重新提交；草稿未丢失。')
        if st.button('已核对最新结论，允许保存修订',key='resolve_'+identity):
            current=reviews(source['digest']);last=next((r for r in reversed(current) if r['event_id']==event['id']),None)
            draft['expected_previous']=last['sha256'] if last else None;draft['request_id']=uuid.uuid4().hex;draft.pop('conflict',None);st.rerun()
    saved=st.session_state.get('event_last_saved')
    if saved and saved['event_id']==event['id'] and saved['data_sha256']==source['digest']:
        st.success(f'第 {saved.get("revision",1)} 版处理结论已保存，原始观测未修改。')
        st.download_button('下载本次回执',json.dumps(saved,ensure_ascii=False,indent=2),'气检_事件回执.json','application/json')
    if latest:
        with st.expander('最近保存的结论与修订'):
            st.write(latest['decision']);st.write(latest['note'])
            st.caption(f'复核人：{latest["reviewer"]} · 第 {latest.get("revision",1)} 版 · {latest["created_at_utc"]}')
