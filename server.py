"""Local Web API. Uses the copied frozen QC engine; never edits observations."""
import sys, json, uuid, threading, traceback, argparse, webbrowser
import hashlib
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from qijian.paths import setup_runtime
setup_runtime()
import pandas as pd
from qijian.v6_console_engine import qc_from_source, sample_csv, FROZEN_SNAPSHOTS, read_saved_snapshot
from qijian.v2_pipeline import load_bundle
load_bundle=lru_cache(maxsize=1)(load_bundle)
from qijian.v2_review_policy import receipt, append_receipt, read_receipts, DECISIONS
from agent import config, run_agent
from connection_store import save_connection, load_connection, forget_connection
from event_engine import discover, event_list, event_detail, save_review, reviews as event_reviews
POOL=ThreadPoolExecutor(max_workers=1)
AI_POOL=ThreadPoolExecutor(max_workers=1)
VISION_POOL=ThreadPoolExecutor(max_workers=1)
SESSIONS={}
LAB_LOCK=threading.Lock()
LOCK=threading.RLock()
DEMO=None
NAMES={'CHI0000ZBAD':'北京大兴','CHI0000ZBTJ':'天津滨海','CHI0000ZBSJ':'石家庄正定','METAR_ZBAA':'北京首都'}
FIELDS=['row_id','station_id','time','temp_c','neighbor_temp_v2','neighbor_residual','run_hours','model_probability','stuck_score','drift_score','support_index','lane','suspected_type','priority']
def records(df):
    return json.loads(df.to_json(orient='records',date_format='iso'))

def analyze(session, raw=None, full=False):
    global DEMO
    try:
        if raw is None and not full:
            folder=ROOT/'data/web_demo'
            metadata=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
            for filename,key in [('predictions.csv','predictions_sha256'),('observations.csv','observations_sha256')]:
                if hashlib.sha256((folder/filename).read_bytes()).hexdigest()!=metadata[key]:raise ValueError('演示数据校验失败')
            result=(read_saved_snapshot(folder/'predictions.csv',decode_evidence=False),metadata['label'],metadata['observations_sha256'])
        elif raw is None:
            if not (ROOT/'reports/continuous_four_station_20261029/real_background_predictions.csv').exists():
                raise ValueError('此运行包未附完整历史归档，请使用内置示例或导入 CSV。')
            if DEMO is None: DEMO=qc_from_source(ROOT,'四站完整历史观测 · 已保存结果',decode_evidence=False)
            result=DEMO
        else: result=qc_from_source(ROOT,'上传CSV · 运行模型',raw,decode_evidence=False)
        frame,label,digest=result
        events=discover(frame,digest)
        with LOCK: session.update(frame=frame,label=label,digest=digest,events=events,state='ready',error=None,trend_scan=None,fusion_scan=None)
        existing={j['id'] for j in session.get('ai_jobs',[])}
        for path in (ROOT/'data'/'ai_investigations').glob('*.json'):
            if path.stem in existing:continue
            report=json.loads(path.read_text(encoding='utf-8'))
            if report.get('data_sha256')==digest:
                session.setdefault('ai_jobs',[]).append({'id':path.stem,'event_id':report.get('event',{}).get('id'),'row_id':report['row_id'],'digest':digest,'state':'done','report':report,'trace':list(report['evidence'].values())})
    except Exception as e:
        with LOCK: session.update(state='error',error=str(e) if isinstance(e,ValueError) else '分析未完成，请查看本机日志并检查输入资料。')
        traceback.print_exc()
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT/'dist'),**kwargs)
    def end_headers(self):
        if urlparse(self.path).path in ('/', '/index.html'):
            self.send_header('Cache-Control', 'no-store')
        super().end_headers()
    def session(self):
        cookies=SimpleCookie(self.headers.get('Cookie',''))
        self.cookie_name='observatory_'+str(self.server.server_port)
        sid=cookies[self.cookie_name].value if self.cookie_name in cookies else ''
        with LOCK:
            if sid not in SESSIONS:
                sid=uuid.uuid4().hex; SESSIONS[sid]={'state':'empty'}
            self.sid=sid
            return SESSIONS[sid]
    def send(self,data,status=200,mime='application/json; charset=utf-8',filename=None):
        body=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Set-Cookie',f'{self.cookie_name}={self.sid}; HttpOnly; SameSite=Strict; Path=/')
        if filename:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        url=urlparse(self.path)
        if url.path=='/favicon.ico':
            self.send_response(204);self.end_headers();return
        if not url.path.startswith('/api/'):
            if url.path not in ('/','/index.html') and not url.path.startswith('/assets/'):
                self.send_error(404);return
            return super().do_GET()
        s=self.session();q={k:v[0] for k,v in parse_qs(url.query).items()}
        try:
            if url.path=='/api/health':return self.send({'application':'observatory-web','instance':str(ROOT),'version':'0.3.0'})
            if url.path=='/api/status':return self.send({**{k:s.get(k) for k in ['state','error','digest']},'example_vision':True,'ai_configured':bool(s.get('api_key') or config()['DEEPSEEK_API_KEY']),'remembered':bool(load_connection(ROOT)),'ai_model':s.get('ai_model') or config()['DEEPSEEK_MODEL'] or 'deepseek-flash'})
            if url.path=='/api/methods':
                from agent import METHODS
                from knowledge_base import corpus
                return self.send({'methods':[dict(m,source=m['publisher']) for m in corpus(METHODS)], 'demo':json.loads((ROOT/'data/web_demo/manifest.json').read_text(encoding='utf-8'))})
            if url.path=='/api/model-comparison':
                path=ROOT/'docs/model_comparison_20261115.json'
                return self.send(json.loads(path.read_text(encoding='utf8')) if path.exists() else {'status':'not_run'})
            if url.path=='/api/evaluation':
                path=ROOT/'docs'/'evaluation_current.json'
                result=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'status':'not_run','message':'本版评估尚未完成'}
                live=ROOT/'docs/live_ai_evaluation.json'
                if live.exists():result['live_ai']=json.loads(live.read_text(encoding='utf-8'))
                return self.send(result)
            if url.path=='/api/demo-observations':return self.send((ROOT/'data/web_demo/observations.csv').read_bytes(),mime='text/csv; charset=utf-8',filename='historical_observations.csv')
            if url.path=='/api/agent-jobs':return self.send([
                {**{k:j.get(k) for k in ('id','event_id','state','error','stage','round','cancel_requested','received_chars')},
                 'trace':[{'tool':t['tool'],'arguments':{},'result':{}} for t in j.get('trace',[])]}
                for j in s.get('ai_jobs',[]) if j.get('digest')==s.get('digest')])
            if url.path=='/api/template':return self.send(sample_csv(),mime='text/csv; charset=utf-8',filename='synthetic_format_example.csv')
            if url.path=='/api/reviews':return self.send([r for r in read_receipts() if r['versions']['data_sha256']==s.get('digest')])
            if s.get('state')!='ready':return self.send({'error':'请先载入数据。'},409)
            df=s['frame'];view=df
            if url.path in ('/api/documents','/api/document-image'):
                import multimodal
                eid=q.get('event_id','')
                if not any(e['id']==eid for e in s['events']):raise ValueError('事件不存在')
                if url.path=='/api/documents':
                    return self.send(multimodal.records(s['digest'],eid))
                record=multimodal.get(s['digest'],eid,q.get('id',''))
                return self.send(multimodal.image_path(record).read_bytes(),mime=record['mime'])
            if url.path=='/api/analytics':
                from analytics import visual_summary
                key=(s.get('digest'),str(s.get('trend_scan')),tuple(sorted(q.items())))
                cache=s.setdefault('visual_cache',{})
                if key not in cache:
                    result=visual_summary(df,NAMES,q)
                    membership={rid:e['id'] for e in s.get('events',[]) for rid in e['row_ids']}
                    for point in result.get('points',[]):point['event_id']=membership.get(str(point['row_id']))
                    if len(cache)>=8:cache.clear()
                    cache[key]=result
                return self.send(cache[key])
            if url.path=='/api/statistics':
                pending=df[df.lane!='retain']
                daily=pending.assign(day=pending.time.dt.strftime('%Y-%m-%d')).groupby('day').size()
                stations=[]
                for station,part in df.groupby('station_id'):
                    stations.append({'station':NAMES.get(station,station),'rows':len(part),'flagged':int((part.lane!='retain').sum()),
                        'temperature_complete':round(float(part.temp_c.notna().mean()*100),2),
                        'min_c':float(part.temp_c.min()) if part.temp_c.notna().any() else None,
                        'max_c':float(part.temp_c.max()) if part.temp_c.notna().any() else None})
                return self.send({'stations':stations,'daily':[{'day':k,'count':int(v)} for k,v in daily.items()],
                    'lanes':{str(k):int(v) for k,v in df.lane.value_counts().items()},'rows':len(df)})
            if url.path=='/api/events':
                items=event_list(s);feedback=event_reviews(s['digest'])
                opinions=[r for r in feedback if r.get('agrees_with_ai') is not None]
                return self.send({'events':items,'rows':len(df),'pending_rows':sum(e['count'] for e in items),'digest':s['digest'],
                    'label':s['label'],'trend_scan':s.get('trend_scan'),'fusion_scan':s.get('fusion_scan'),'start':df.time.min().isoformat(),'end':df.time.max().isoformat(),
                    'stations':[{'id':x,'name':NAMES.get(x,x)} for x in df.station_id.unique()],
                    'feedback':{'reviews':len(feedback),'compared':len(opinions),'disagreements':sum(not r['agrees_with_ai'] for r in opinions)}})
            if url.path in ('/api/event','/api/event-pdf'):
                import multimodal
                detail=event_detail(s,q.get('id'))
                docs=multimodal.confirmed_evidence(s['digest'],q.get('id'))
                detail['documents_digest']=multimodal.evidence_digest(docs)
                detail['confirmed_documents']=len(docs)
                detail['pending_documents']=sum(r['state'] in ('draft','queued','running') for r in multimodal.records(s['digest'],q.get('id')))
                detail['documents_changed']=bool(detail['report'] and detail['report'].get('documents_digest',multimodal.evidence_digest([]))!=detail['documents_digest'])
                reports=[j['report'] for j in s.get('ai_jobs',[]) if j.get('digest')==s['digest'] and j.get('event_id')==q.get('id') and j.get('state')=='done' and j.get('report')]
                detail['decisions']=[dict(time=r.get('created_at_utc',''),conclusion=r['result'].get('conclusion',''),priority=r['result'].get('priority',''),documents=len(r['result'].get('document_impacts') or []),digest=r.get('documents_digest','')) for r in reports]
                if url.path=='/api/event-pdf':
                    if q.get('digest')!=s['digest']:raise ValueError('批次已更换，请重新选择事件')
                    from case_pdf import make_pdf
                    with multimodal.LOCK:
                        attachments=[(r,multimodal.image_path(r)) for r in multimodal.records(s['digest'],q['id']) if r['state']=='confirmed']
                        if multimodal.evidence_digest(multimodal.confirmed_evidence(s['digest'],q['id']))!=detail['documents_digest']:
                            raise ValueError('资料已更换，请重新导出')
                    return self.send(make_pdf(detail,attachments),mime='application/pdf',filename='review-'+q['id']+'.pdf')
                return self.send(detail)
            if url.path=='/api/event-export':
                items=event_list(s)
                export=[{'event_id':e['id'],'station':e['station'],'start_utc':e['start'],'end_utc':e['end'],
                    'affected_rows':e['count'],'clue':e['title'],'ai_conclusion':(e['ai'] or {}).get('conclusion'),
                    'ai_priority':(e['ai'] or {}).get('priority'),'human_decision':(e['review'] or {}).get('decision'),
                    'reviewer':(e['review'] or {}).get('reviewer'),'note':(e['review'] or {}).get('note')} for e in items]
                out=pd.DataFrame(export)
                for col in out.select_dtypes(include=['object','string']).columns:
                    out[col]=out[col].map(lambda x:"'"+x if isinstance(x,str) and x.startswith(('=','+','-','@')) else x)
                return self.send(out.to_csv(index=False).encode('utf-8-sig'),mime='text/csv; charset=utf-8',filename='weatherqc_event_actions.csv')
            if url.path=='/api/event-reviews':return self.send(event_reviews(s['digest']))
            if q.get('pending')=='1':view=view[view.lane!='retain']
            if q.get('station'):view=view[view.station_id==q['station']]
            if q.get('lane'):view=view[view.lane==q['lane']]
            if q.get('start'):view=view[view.time>=pd.Timestamp(q['start'],tz='UTC')]
            if q.get('end'):view=view[view.time<pd.Timestamp(q['end'],tz='UTC')+pd.Timedelta(days=1)]
            if url.path=='/api/summary':
                _,manifest=load_bundle()
                return self.send({'rows':len(view),'pending':int((view.lane!='retain').sum()),'stations':[{'id':x,'name':NAMES.get(x,x)} for x in df.station_id.unique()], 'counts':{str(k):int(v) for k,v in view.lane.value_counts().items()},'start':df.time.min().isoformat(),'end':df.time.max().isoformat(),'label':s['label'],'digest':s['digest'],'model':manifest,'decisions':DECISIONS})
            if url.path=='/api/rows':
                page=max(0,int(q.get('page',0)));rows=view.sort_values('priority',ascending=False,kind='stable')
                return self.send({'total':len(rows),'rows':records(rows.iloc[page*30:(page+1)*30][[c for c in FIELDS if c in rows]])})
            if url.path=='/api/series':
                rows=view.sort_values('time');station=q.get('station') or str(df.station_id.iloc[0]);rows=rows[rows.station_id==station]
                if len(rows)>720:rows=rows.tail(720)
                return self.send(records(rows[[c for c in FIELDS if c in rows]]))
            if url.path=='/api/detail':
                found=df[df.row_id==q.get('id')]
                if found.empty:return self.send({'error':'记录不存在'},404)
                row=found.iloc[0];hist=df[(df.station_id==row.station_id)&df.time.between(row.time-pd.Timedelta(hours=48),row.time)]
                return self.send({'record':records(found)[0],'history':records(hist[[c for c in FIELDS if c in hist]])})
            if url.path=='/api/export':
                out=view.copy()
                for col in out.select_dtypes(include=['object','string']).columns:
                    out[col]=out[col].map(lambda v: "'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v)
                return self.send(out.to_csv(index=False).encode('utf-8-sig'),mime='text/csv; charset=utf-8',filename='weatherqc_results.csv')
            self.send({'error':'接口不存在'},404)
        except ValueError as e:self.send({'error':str(e)},400)
        except Exception:
            traceback.print_exc();self.send({'error':'请求失败，请检查筛选条件或本机日志。'},400)
    def do_POST(self):
        s=self.session()
        if self.headers.get('Origin') and self.headers['Origin']!=f'http://{self.headers.get("Host")}':return self.send({'error':'请求来源不符'},403)
        length=int(self.headers.get('Content-Length','0'))
        if length>20*1024*1024:return self.send({'error':'文件不得超过20MB'},413)
        body=self.rfile.read(length)
        try:
            if self.path=='/api/experiment':
                from regional_lab import simulate
                if not LAB_LOCK.acquire(blocking=False):return self.send({'error':'另一次试验还在计算，请稍后重试'},409)
                try:return self.send(simulate(json.loads(body),load_bundle()[0]))
                finally:LAB_LOCK.release()
            if self.path=='/api/event-query':
                if s.get('state')!='ready':raise ValueError('请先载入观测')
                data=json.loads(body)
                if data.get('digest')!=s['digest']:raise ValueError('资料已变更，请重新查询')
                cfg=config();key=s.get('api_key') or cfg['DEEPSEEK_API_KEY']
                if not key:raise ValueError('请先在模型连接中配置 DeepSeek')
                with LOCK:
                    if s.get('query_running'):raise ValueError('上一条查询正在解析，请稍候')
                    s['query_running']=True
                    source=s['frame'];digest=s['digest']
                    row_ids={e['id']:e['row_ids'] for e in s['events']}
                    events=[dict(e,row_ids=row_ids[e['id']]) for e in event_list(s)]
                try:
                    from event_query import ask
                    answer=ask(data.get('query'),events,source,key,s.get('ai_model') or cfg['DEEPSEEK_MODEL'] or 'deepseek-flash')
                    answer['digest']=digest
                    return self.send(answer)
                finally:s['query_running']=False
            if self.path in ('/api/example-vision','/api/document-match','/api/document-upload','/api/document-confirm','/api/document-revoke','/api/document-retry'):
                import multimodal
                if s.get('state')!='ready':raise ValueError('请先载入观测')
                data=json.loads(body)
                if data.get('digest')!=s['digest']:raise ValueError('数据已更换，请重新打开事件')
                event=next((e for e in s['events'] if e['id']==data.get('event_id')),None)
                if not event:raise ValueError('事件不存在')
                cfg=config();key=s.get('api_key') or cfg['DEEPSEEK_API_KEY'];model=s.get('ai_model') or cfg['DEEPSEEK_MODEL'] or 'deepseek-flash'
                if self.path=='/api/example-vision':
                    if not key:raise ValueError('请先配置支持图片的模型')
                    with LOCK:
                        if s.get('reading_sample'):raise ValueError('上一张示例仍在识别中')
                        s['reading_sample']=True
                    try:
                        result=VISION_POOL.submit(multimodal.read_example,data.get('example'),key,model).result()
                        result['alignment']=multimodal.alignment(result['extraction'],event)
                        return self.send(result)
                    finally:
                        with LOCK:s['reading_sample']=False
                if self.path=='/api/document-match':
                    fields=data.get('fields',{})
                    if not isinstance(fields,dict) or not all(isinstance(fields.get(k,''),str) and len(fields.get(k,''))<=2500 for k in ('station','record_time')):raise ValueError('站点或时间格式错误')
                    return self.send(multimodal.alignment(fields,event))
                if self.path in ('/api/document-upload','/api/document-retry'):
                    if not key:raise ValueError('请先连接支持图片输入的 DeepSeek 模型')
                    with LOCK:
                        if any(r['state'] in ('queued','running') for r in multimodal.records(s['digest'],event['id'])):raise ValueError('当前事件已有图片正在识别')
                        if self.path=='/api/document-upload':
                            record=multimodal.prepare_upload(data.get('image_base64'),s['digest'],event['id'],data.get('filename','图片'))
                        else:
                            record=multimodal.get(s['digest'],event['id'],data.get('id'))
                            if record['state']!='error':raise ValueError('仅失败的识别可重试')
                            record.update(state='queued',error=None);multimodal.save(record)
                        VISION_POOL.submit(multimodal.extract,record,key,model)
                    return self.send(record,202)
                with LOCK:
                    if any(j['state'] in ('running','queued') for j in s.get('ai_jobs',[])):raise ValueError('请等待或停止当前 AI 调查，再修改资料证据')
                    record=multimodal.get(s['digest'],event['id'],data.get('id'))
                    if data.get('revision')!=record['revision']:raise ValueError('资料已更新，请刷新后核对')
                    if self.path=='/api/document-confirm':
                        record=multimodal.confirm(record,data.get('fields'),data.get('reviewer'),data.get('relation_note'),event)
                    else:
                        if record['state']!='confirmed':raise ValueError('此资料尚未纳入证据')
                        record.update(state='revoked',revision=record['revision']+1,revoked_at=multimodal.now());multimodal.save(record)
                return self.send(record)
            if self.path=='/api/fusion-scan':
                if s.get('state')!='ready':raise ValueError('请先载入观测')
                if any(j['state'] in ('running','queued') for j in s.get('ai_jobs',[])):raise ValueError('请等待或停止当前调查')
                if s.get('fusion_scan'):return self.send(s['fusion_scan'])
                def compare():
                    try:
                        from fusion_model import compare_frame
                        frame,result=compare_frame(s['frame'],ROOT)
                        with LOCK:s.update(frame=frame,fusion_scan=result,state='ready')
                    except Exception:
                        traceback.print_exc()
                        with LOCK:s.update(state='ready',error='模型对照失败，原检测结果仍可用')
                with LOCK:s['state']='running';POOL.submit(compare)
                return self.send({'state':'running'},202)
            if self.path=='/api/trend-scan':
                if s.get('state')!='ready':raise ValueError('请先载入观测')
                if any(j['state'] in ('running','queued') for j in s.get('ai_jobs',[])):raise ValueError('请等待或取消调查后再执行补充筛查')
                if s.get('trend_scan'):return self.send(s['trend_scan'])
                def scan():
                    try:
                        from temporal_analysis import residual_features, VERSION
                        frame=residual_features(s['frame'])
                        frame['original_lane']=frame.lane
                        extra=frame.supplemental_candidate & (frame.lane=='retain')
                        frame.loc[extra,'lane']='review'
                        frame.loc[extra,'suspected_type']='drift'
                        frame.loc[extra & frame.hampel_candidate & ~frame.cusum_corroborated,'suspected_type']='spike'
                        frame.loc[extra,'priority']=frame.loc[extra,'supplemental_score'].clip(upper=8)/8
                        result={'version':VERSION,'added_rows':int(extra.sum()),'candidate_rows':int(frame.supplemental_candidate.sum()),
                            'methods':{name:int(frame[name+'_candidate'].sum()) for name in ('trend','hampel','cusum')},
                            'note':'持续性、稳健残差与双向累积偏差的补充线索；不是已确认故障。原始气温和冻结模型分数不变。'}
                        with LOCK:s.update(frame=frame,events=discover(frame,s['digest']),trend_scan=result,state='ready')
                    except Exception:
                        traceback.print_exc()
                        with LOCK:s.update(state='ready',error='补充筛查失败，原有观测仍可使用')
                with LOCK:s['state']='running';POOL.submit(scan)
                return self.send({'state':'running'},202)
            if self.path=='/api/event-review':
                if s.get('state')!='ready':raise ValueError('请先载入观测')
                data=json.loads(body)
                if not data.get('request_id') or 'expected_previous' not in data or data.get('data_sha256')!=s.get('digest'):raise ValueError('资料已更换或提交信息不完整，请重新打开事件')
                with LOCK: saved=save_review(s,data)
                return self.send(saved,201)
            if self.path=='/api/event-investigate':
                if s.get('state')!='ready':raise ValueError('请先载入观测')
                if not(s.get('api_key') or config()['DEEPSEEK_API_KEY']):raise ValueError('请先在连接设置中配置 DeepSeek')
                data=json.loads(body);ids=data.get('event_ids',[])
                if not isinstance(ids,list) or not 1<=len(ids)<=20 or any(not isinstance(x,str) for x in ids):raise ValueError('每批调查 1 至 20 个事件')
                lookup={e['id']:e for e in s['events']}
                if not set(ids)<=lookup.keys():raise ValueError('事件已失效，请刷新列表')
                with LOCK:
                    jobs=s.setdefault('ai_jobs',[])
                    if any(j['state'] in ('running','queued') for j in jobs):raise ValueError('当前调查尚未结束；可取消未开始的任务')
                    for eid in dict.fromkeys(ids):
                        event=lookup[eid]
                        job=dict(id=uuid.uuid4().hex,event_id=eid,row_id=event['representative'],digest=s['digest'],state='queued',trace=[])
                        jobs.append(job)
                        snapshot={k:s.get(k) for k in ('frame','digest','api_key','ai_model')};snapshot['event']=event
                        from multimodal import confirmed_evidence
                        snapshot['documents']=confirmed_evidence(s['digest'],eid)
                        def work(j=job,source=snapshot):
                            with LOCK:
                                if j['state']=='cancelled':return
                                j['state']='running'
                            run_agent(source,j['row_id'],j)
                        AI_POOL.submit(work)
                return self.send({'scheduled':len(set(ids))},202)
            if self.path=='/api/cancel-queued':
                with LOCK:
                    for job in s.get('ai_jobs',[]):
                        if job['state']=='queued':job['state']='cancelled'
                return self.send({'cancelled':True})
            if self.path=='/api/cancel-investigation':
                data=json.loads(body)
                with LOCK:
                    for job in s.get('ai_jobs',[]):
                        if job['id']==data.get('id') and job['state'] in ('queued','running'):
                            job['cancel_requested']=True
                            if job['state']=='queued':job['state']='cancelled'
                return self.send({'cancel_requested':True,'note':'正在发送的模型请求返回后停止，不保存新的结论'})
            if self.path=='/api/ai-config':
                data=json.loads(body);key=str(data.get('api_key','')).strip();model=str(data.get('model','deepseek-flash')).strip()
                key=key or s.get('api_key') or config()['DEEPSEEK_API_KEY']
                if not key or len(key)>500 or not model or len(model)>100:raise ValueError('请填写有效的密钥与模型名称')
                if data.get('remember'):save_connection(ROOT,key,model)
                else:forget_connection(ROOT)
                s.update(api_key=key,ai_model=model)
                return self.send({'configured':True})
            if self.path=='/api/forget-connection':
                forget_connection(ROOT);s.pop('api_key',None);s.pop('ai_model',None)
                return self.send({'cleared':True})
            if self.path=='/api/investigate':
                if s.get('state')!='ready':raise ValueError('请先载入数据')
                if not(s.get('api_key') or config()['DEEPSEEK_API_KEY']):raise ValueError('请先配置 DeepSeek API 密钥')
                data=json.loads(body);ids=data.get('row_ids',[])
                if not isinstance(ids,list) or not 1<=len(ids)<=5 or any(not isinstance(x,str) for x in ids):raise ValueError('每批选择1至5条观测')
                if not set(ids)<=set(s['frame'].row_id):raise ValueError('选中观测不存在')
                with LOCK:
                    jobs=s.setdefault('ai_jobs',[])
                    if any(j['state'] in ('running','queued') for j in jobs):raise ValueError('请等待本批 AI 调查完成')
                    snapshot={k:s.get(k) for k in ('frame','digest','api_key','ai_model')}
                    for rid in dict.fromkeys(ids):
                        job={'id':uuid.uuid4().hex,'row_id':rid,'digest':s['digest'],'state':'queued','trace':[]};jobs.append(job)
                        def work(j=job):
                            j['state']='running';run_agent(snapshot,j['row_id'],j)
                        AI_POOL.submit(work)
                return self.send({'scheduled':len(ids)},202)
            if self.path in ('/api/demo','/api/analyze','/api/history'):
                with LOCK:
                    if s.get('state')=='running':return self.send({'error':'当前分析尚未完成'},409)
                    if any(j['state'] in ('running','queued') for j in s.get('ai_jobs',[])):raise ValueError('请等待当前调查结束后更换资料')
                    s.update(state='running',error=None)
                    POOL.submit(analyze,s,body if self.path=='/api/analyze' else None,self.path=='/api/history')
                return self.send({'state':'running'},202)
            if self.path=='/api/review':
                if s.get('state')!='ready':return self.send({'error':'请先载入数据'},409)
                data=json.loads(body);found=s['frame'][s['frame'].row_id==data.get('row_id')]
                if found.empty:return self.send({'error':'记录不存在'},404)
                row=found.iloc[0].copy()
                for key in ('neighbor_evidence_v2','rule_evidence'):
                    if isinstance(row.get(key),str):row[key]=json.loads(row[key])
                _,manifest=load_bundle();versions={k:manifest[k] for k in ('model_sha256','rules_sha256','config_sha256')};versions['data_sha256']=s['digest']
                entry=receipt(row,reviewer=data.get('reviewer',''),decision=data.get('decision',''),note=data.get('note',''),versions=versions,test_only=False)
                with LOCK:saved=append_receipt(entry)
                return self.send(saved,201)
            self.send({'error':'接口不存在'},404)
        except (ValueError,KeyError,TypeError) as e:self.send({'error':str(e)},400)
if __name__=='__main__':
    from multimodal import recover_interrupted
    recover_interrupted()
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=18539);parser.add_argument('--open',action='store_true');args=parser.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    (ROOT/'tmp'/'web.pid').write_text(str(__import__('os').getpid()))
    if args.open:webbrowser.open(f'http://127.0.0.1:{args.port}')
    print(f'气检 Web http://127.0.0.1:{args.port}',flush=True);server.serve_forever()
