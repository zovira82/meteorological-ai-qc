"""Four bounded real API investigations. No automatic correctness claims."""
import sys,json,uuid
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from qijian.paths import setup_runtime
setup_runtime()
from qijian.v6_console_engine import read_saved_snapshot
from agent import run_agent,config
from event_engine import discover


def main():
    if not config()['DEEPSEEK_API_KEY']:
        print('No configured API; no model requests made.');return
    manifest=json.loads((ROOT/'data/web_demo/manifest.json').read_text(encoding='utf-8'))
    frame=read_saved_snapshot(ROOT/'data/web_demo/predictions.csv')
    digest=manifest['observations_sha256'];events=discover(frame,digest)
    chosen=[events[0],next((e for e in events if e['category']!=events[0]['category']),events[-1])]
    records=[]
    path=ROOT/'docs/live_ai_evaluation.json'
    for event in chosen:
        for mode in ('fixed_evidence','tool_agent'):
            job={'id':'evaluation-'+uuid.uuid4().hex,'trace':[]}
            run_agent({'frame':frame,'digest':digest,'event':event,'investigation_mode':mode},event['representative'],job)
            report=job.get('report',{})
            record={'event_id':event['id'],'case':event['title'],'mode':mode,'state':job.get('state'),
                    'error':job.get('error'),'model':report.get('provider_model'),'seconds':report.get('seconds'),
                    'tokens':report.get('usage_tokens'),'evidence_count':len(report.get('evidence',{})),
                    'numeric_checks':len(report.get('validation',{}).get('checked_measurements',[])),
                    'warnings':report.get('validation',{}).get('warnings',[]),
                    'report_file':f"data/ai_investigations/{job['id']}.json" if report else None,
                    'human_label':None,'semantic_support_evaluated':False}
            records.append(record)
            path.write_text(json.dumps({'created_at_utc':datetime.now(timezone.utc).isoformat(),
                'scope':'两个历史事件、每个固定证据与工具调查各一次真实 API 运行。无故障真值与独立人工评分，不代表准确率或 Agent 优越性。',
                'runs':records},ensure_ascii=False,indent=2),encoding='utf-8')
            print(mode,record['state'],record['seconds'],flush=True)


if __name__=='__main__':main()
