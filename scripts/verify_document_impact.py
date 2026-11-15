"""Real API acceptance using previously extracted simulated material; isolated report storage."""
import json,sys,tempfile,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import agent,server

def main():
    cfg=agent.config()
    if not cfg['DEEPSEEK_API_KEY']:raise RuntimeError('No locally configured model')
    s={};server.analyze(s)
    event=s['events'][0]
    extraction=json.loads((ROOT/'docs/multimodal_live_check.json').read_text(encoding='utf-8'))['extraction']
    document=dict(document_id='synthetic-inspection-acceptance',filename='模拟巡检记录.png',fields=extraction,
                  relation_note='模拟资料仅作条件推演；非真实巡检，测试新增证据作用是否具体',temporal_scope='retrospective_review')
    sandbox=Path(tempfile.mkdtemp(prefix='document-impact-',dir=ROOT/'tmp'))
    agent.ROOT=sandbox
    s.update(event=event,documents=[document],api_key=cfg['DEEPSEEK_API_KEY'],ai_model=cfg['DEEPSEEK_MODEL'],investigation_mode='fixed_evidence')
    job={'id':'document-impact-'+str(int(time.time())),'state':'running','trace':[]}
    agent.run_agent(s,event['representative'],job)
    out={'executed_at_utc':datetime.now(timezone.utc).isoformat(),
         'scope':'One real API run on real observation background and a synthetic inspection transcript; not accuracy evaluation.',
         'state':job['state'],'error':job.get('error'),'validation_errors':job.get('validation_errors',[]),'report':job.get('report')}
    target=ROOT/'docs/document_impact_live_20261115.json'
    if target.exists():
        archive=ROOT/'docs/document_impact_attempts_20261115.json'
        attempts=json.loads(archive.read_text(encoding='utf-8')) if archive.exists() else []
        attempts.append(json.loads(target.read_text(encoding='utf-8')))
        archive.write_text(json.dumps(attempts,ensure_ascii=False,indent=2),encoding='utf-8')
    target.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'state':out['state'],'error':out['error'],'seconds':(out['report'] or {}).get('seconds'),'impacts':(out['report'] or {}).get('result',{}).get('document_impacts')},ensure_ascii=False))
    if out['state']!='done':raise RuntimeError('Live acceptance did not complete')

if __name__=='__main__':main()
