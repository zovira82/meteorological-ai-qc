"""Deterministic event discovery; event labels are clues, not AI diagnoses."""
import hashlib
import json
import math
import threading
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd

ROOT = Path(__file__).resolve().parent
REVIEW_LOCK = threading.RLock()
NAMES = {'CHI0000ZBAD': '北京大兴', 'CHI0000ZBTJ': '天津滨海', 'CHI0000ZBSJ': '石家庄正定', 'METAR_ZBAA': '北京首都'}
TYPES = {'stuck': '连续相同读数', 'drift': '缓慢偏移', 'spike': '瞬时突变', 'unit': '单位或范围异常'}


def discover(frame, digest):
    cols=[c for c in ['station_id','time','row_id','lane','original_lane','temp_c','priority','suspected_type'] if c in frame]
    data = frame.loc[frame.lane != 'retain',cols].sort_values(['station_id', 'time'])
    if data.empty:
        return []
    groups=[]
    for row in data.to_dict('records'):
        row['category']='weather' if row['lane']=='candidate' else 'anomaly'
        if not groups or row['station_id']!=groups[-1][-1]['station_id'] or row['category']!=groups[-1][-1]['category'] or row['time']-groups[-1][-1]['time']>pd.Timedelta(hours=3):
            groups.append([])
        groups[-1].append(row)
    events = []
    for part in groups:
        first,last=part[0],part[-1]
        identity='|'.join([digest,str(first['station_id']),str(first['time']),str(last['time'])])
        additions=[str(r['row_id']) for r in part if r.get('original_lane')=='retain']
        if additions:
            # Same start/end can contain new members after supplemental screening.
            # Never attach a previous report or whole-event review to that changed scope.
            identity+='|supplemental-members:'+','.join(additions)
        counts=Counter(str(r.get('suspected_type','unverified')) for r in part)
        kind=min(counts,key=lambda name:(-counts[name],name))
        hard=any(r['lane']=='hard' for r in part)
        duration=float((last['time']-first['time']).total_seconds()/3600)
        temps=[float(r['temp_c']) for r in part if pd.notna(r['temp_c']) and math.isfinite(float(r['temp_c']))]
        priorities=[float(r['priority']) for r in part if pd.notna(r['priority']) and math.isfinite(float(r['priority']))]
        events.append(dict(id=hashlib.sha256(identity.encode()).hexdigest()[:20],
            station_id=str(first['station_id']),station=NAMES.get(str(first['station_id']),str(first['station_id'])),
            start=first['time'].isoformat(),end=last['time'].isoformat(),duration_hours=duration,
            count=len(part),title='天气变化候选' if first['category']=='weather' else TYPES.get(kind,'观测一致性疑点'),
            kind=kind,hard=hard,category=first['category'],representative=str(last['row_id']),
            row_ids=[str(r['row_id']) for r in part],priority=max(priorities,default=0),
            temp_min=min(temps) if temps else None,temp_max=max(temps) if temps else None))
    return sorted(events, key=lambda e: (e['hard'], e['priority'], e['count'], e['end']), reverse=True)


def event_reports(session):
    return {job['event_id']: job['report'] for job in session.get('ai_jobs', [])
            if job.get('digest') == session.get('digest') and job.get('event_id') and job['state'] == 'done'}


def reviews(digest):
    path = ROOT / 'data/event_reviews' / (digest + '.jsonl')
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def event_list(session):
    reports = event_reports(session)
    decisions = {item['event_id']: item for item in reviews(session['digest'])}
    rows = []
    for event in session.get('events', []):
        report, review = reports.get(event['id']), decisions.get(event['id'])
        rows.append({k: v for k, v in event.items() if k != 'row_ids'} | {
            'ai': report['result'] if report else None, 'review': review,
            'status': 'reviewed' if review else 'assessed' if report else 'pending'})
    return sorted(rows, key=lambda e: (e['status'] != 'reviewed', e['hard'],
                  {'高': 3, '中': 2, '低': 0}.get((e['ai'] or {}).get('priority'), 1), e['priority']), reverse=True)


def event_detail(session, event_id):
    event = next((e for e in session['events'] if e['id'] == event_id), None)
    if event is None:
        raise ValueError('事件不存在或资料已经更换')
    frame = session['frame']
    start, end = pd.Timestamp(event['start']), pd.Timestamp(event['end'])
    history = frame[(frame.station_id == event['station_id']) & frame.time.between(start-pd.Timedelta(hours=24), end)]
    # Bound rendering cost, preserving endpoints; event members are retained in the investigation.
    if len(history) > 900:
        history = history.iloc[sorted(set([0, len(history)-1] + list(range(0, len(history), max(1, len(history)//850)))))]
    columns = [c for c in ['row_id', 'time', 'temp_c', 'neighbor_temp_v2', 'dewpoint_c', 'wind_ms', 'run_hours', 'neighbor_residual', 'lane', 'rule_evidence'] if c in history]
    report = event_reports(session).get(event_id)
    members=frame[frame.row_id.isin(event['row_ids'])]
    fields=[c for c in ['row_id','station_id','time','temp_c','dewpoint_c','wind_ms','neighbor_temp_v2','neighbor_residual','run_hours','model_probability','rule_evidence'] if c in members]
    from evidence_metrics import event_metrics
    from temporal_analysis import event_diagnostics
    return dict(event=event, history=json.loads(history[columns].to_json(orient='records', date_format='iso')),
                observations=json.loads(members[fields].to_json(orient='records',date_format='iso')),
                metrics=event_metrics(members),
                diagnostics=event_diagnostics(frame,event),
                report=report,report_sha256=hashlib.sha256(json.dumps(report,sort_keys=True,ensure_ascii=False).encode()).hexdigest() if report else None,
                fusion=(dict(summary=session.get('fusion_scan'), rows=json.loads(members[['time','model_probability','fusion_score','fusion_candidate']].to_json(orient='records',date_format='iso'))) if 'fusion_score' in members else None),
                reviews=[r for r in reviews(session['digest']) if r['event_id'] == event_id])


def save_review(session, payload):
    with REVIEW_LOCK:
        return _save_review(session,payload)


def _save_review(session, payload):
    if payload.get('data_sha256',session['digest']) != session['digest']:
        raise ValueError('数据已经更换，请重新打开事件后复核')
    detail = event_detail(session, payload.get('event_id'))
    reviewer, note = str(payload.get('reviewer', '')).strip(), str(payload.get('note', '')).strip()
    decision = payload.get('decision')
    if not reviewer or len(reviewer) > 100 or not note or len(note) > 2000:
        raise ValueError('请填写复核人和判断依据（姓名最多 100 字，依据最多 2000 字）')
    if decision not in ['保留观测', '标记待维护核查', '证据不足，继续观察']:
        raise ValueError('请选择有效的处理结论')
    report = detail['report']
    # v2 is mandatory for the new WEB client; legacy Streamlit receipts remain readable.
    structured={}
    if payload.get('review_schema')=='v2':
        if payload.get('expected_ai_report_sha256')!=detail['report_sha256']:
            raise ValueError('AI 报告已更新，请重新核对证据后保存，草稿仍保留')
        refs=payload.get('evidence_ids',[])
        allowed={'OBS','TREND'} | set((report or {}).get('evidence',{}))
        if not isinstance(refs,list) or not refs or not all(isinstance(x,str) and x in allowed for x in refs):
            raise ValueError('请至少选择一项本次实际核对的有效证据')
        if report and any(x in report.get('evidence',{}) for x in refs):
            from multimodal import confirmed_evidence,evidence_digest
            current=evidence_digest(confirmed_evidence(session['digest'],payload['event_id']))
            if report.get('documents_digest',evidence_digest([]))!=current:
                raise ValueError('图片资料已变更，请重新调查后引用 AI 证据，或仅依据原始观测进行人工复核')
        disagreement=str(payload.get('disagreement_reason','')).strip()
        if payload.get('agrees_with_ai') is False and len(disagreement)<5:raise ValueError('请说明与 AI 存在分歧的具体原因')
        state=payload.get('followup_status','open')
        if state not in ('open','investigating','closed'):raise ValueError('后续核查状态无效')
        owner=str(payload.get('followup_owner','')).strip()
        due=str(payload.get('followup_due','')).strip()
        closure=str(payload.get('closure_note','')).strip()
        if state!='closed' and (not owner or not due):raise ValueError('待核查事项需填写负责人和计划复核日期')
        if due:
            try:datetime.strptime(due,'%Y-%m-%d')
            except ValueError:raise ValueError('复核日期须为 YYYY-MM-DD')
        if state=='closed' and len(closure)<5:raise ValueError('关闭事项前请填写核查结果')
        selected=payload.get('scope_row_ids') or detail['event']['row_ids']
        if not isinstance(selected,list) or not selected or not all(isinstance(x,str) and x in detail['event']['row_ids'] for x in selected):
            raise ValueError('处理范围必须属于当前事件')
        if any(len(x)>2000 for x in (disagreement,owner,closure)):raise ValueError('复核字段过长')
        structured=dict(review_schema='v2',evidence_ids=sorted(set(refs)),disagreement_reason=disagreement,
            followup_status=state,followup_owner=owner,followup_due=due,closure_note=closure,
            scope_row_ids=list(dict.fromkeys(selected)),reviewer_identity='local_unverified_name',
            evidence_snapshot={k:detail['metrics'] if k=='OBS' else detail['diagnostics'] if k=='TREND' else report['evidence'][k] for k in refs})
    entry = dict(event_id=payload['event_id'], data_sha256=session['digest'], reviewer=reviewer,
        note=note, decision=decision, created_at_utc=datetime.now(timezone.utc).isoformat(),
        scope={'station_id': detail['event']['station_id'], 'start': detail['event']['start'], 'end': detail['event']['end'], 'rows':detail['event']['count']},
        ai_conclusion=report['result']['conclusion'] if report else None,
        agrees_with_ai=payload.get('agrees_with_ai') if report and isinstance(payload.get('agrees_with_ai'), bool) else None,
        ai_report_sha256=hashlib.sha256(json.dumps(report, sort_keys=True, ensure_ascii=False).encode()).hexdigest() if report else None)
    entry.update(structured)
    if structured:
        scoped=session['frame'][session['frame'].row_id.isin(structured['scope_row_ids'])]
        entry['scope'].update(rows=len(scoped),start=scoped.time.min().isoformat(),end=scoped.time.max().isoformat())
    prior = reviews(session['digest'])
    request_id=payload.get('request_id')
    fingerprint=hashlib.sha256(json.dumps({k:v for k,v in payload.items() if k!='request_id'},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if request_id:
        if not isinstance(request_id,str) or len(request_id)>100:raise ValueError('提交标识无效')
        duplicate=next((r for r in prior if r.get('request_id')==request_id),None)
        if duplicate:
            if duplicate.get('request_fingerprint')!=fingerprint:raise ValueError('该提交标识已用于其他内容')
            return duplicate
    previous=next((r for r in reversed(prior) if r['event_id']==payload['event_id']),None)
    if 'expected_previous' in payload and payload['expected_previous'] != (previous['sha256'] if previous else None):
        raise ValueError('该事件已有新复核，请重新载入后核对再保存；你的草稿仍保留')
    entry.update(request_id=request_id,request_fingerprint=fingerprint,
                 revision=(previous.get('revision',1)+1 if previous else 1),supersedes=previous['sha256'] if previous else None)
    entry['previous_sha256'] = prior[-1]['sha256'] if prior else '0' * 64
    entry['sha256'] = hashlib.sha256(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    folder = ROOT / 'data/event_reviews'
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / (session['digest'] + '.jsonl')).open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + '\n')
    return entry
