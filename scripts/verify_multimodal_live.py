"""Opt-in live checks on a clearly synthetic document, using isolated storage."""
import base64
import json
import sys
import tempfile
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import server,agent,multimodal as mm
from event_query import ask
from model_transport import compact


def main():
    cfg=agent.config()
    if not cfg['DEEPSEEK_API_KEY']:raise RuntimeError('Configure a local key first')
    temp=Path(tempfile.mkdtemp(prefix='multimodal-live-',dir=ROOT/'tmp'))
    mm.ROOT=temp;agent.ROOT=temp
    s={'state':'empty','api_key':cfg['DEEPSEEK_API_KEY'],'ai_model':cfg['DEEPSEEK_MODEL'] or 'deepseek-flash'}
    server.analyze(s)
    event=s['events'][0]
    image=Image.new('RGB',(1400,850),'white');draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',34)
    lines=['模拟巡检记录 · 仅用于软件功能测试','非真实维护资料，不代表设备实际故障',
           '站点：北京大兴 CHI0000ZBAD','时间：2023-12-21 18:00 UTC','设备：温度传感器',
           '记录：核对接线，未发现明显松动。','维护：本次未更换传感器，建议复测。','备注：不要依据本表确认设备故障。']
    for i,line in enumerate(lines):draw.text((65,50+i*92),line,font=font,fill='#183249')
    fixture=ROOT/'output/playwright/synthetic-maintenance-test.png';image.save(fixture)
    record=mm.prepare_upload(base64.b64encode(fixture.read_bytes()).decode(),s['digest'],event['id'],fixture.name)
    start=time.monotonic()
    previous_path=ROOT/'docs/multimodal_live_check.json'
    previous=json.loads(previous_path.read_text(encoding='utf8')) if previous_path.exists() else None
    if '--retry-agent' in sys.argv and previous:
        record.update(state='draft',extraction=previous['extraction'],original_extraction=previous['extraction'],model=previous['vision_model'],usage_tokens=previous['vision_tokens'])
        mm.save(record)
    else:mm.extract(record,s['api_key'],s['ai_model'])
    if record['state']!='draft':raise RuntimeError(record.get('error','Extraction failed'))
    if '模拟' not in json.dumps(record['extraction'],ensure_ascii=False):raise RuntimeError('Synthetic marker was lost')
    events=[dict(e,row_ids=next(x['row_ids'] for x in s['events'] if x['id']==e['id'])) for e in server.event_list(s)]
    query=previous['query'] if '--retry-agent' in sys.argv and previous else ask('北京大兴跨度超过6小时、平均低于邻站3摄氏度的事件',events,s['frame'],s['api_key'],s['ai_model'])
    # Baseline investigation uses real observation data, not the unconfirmed test document.
    job={'id':'live-stream-'+str(int(time.time())),'trace':[],'state':'running'}
    s['event']=event
    if '--with-document' in sys.argv:
        mm.confirm(record,record['extraction'],'软件验收（模拟资料）','明确标注的模拟巡检表，只验证上传、确认和引用链路，不代表真实设备维护',event)
        s['documents']=mm.confirmed_evidence(s['digest'],event['id'])
    agent.run_agent(s,event['representative'],job)
    report=job.get('report')
    compaction=None
    if report:
        original=json.dumps(report['evidence'],ensure_ascii=False)
        packed=json.dumps(compact(report['evidence']),ensure_ascii=False,separators=(',',':'))
        compaction={'original_chars':len(original),'compact_chars':len(packed),'reduction_percent':round((1-len(packed)/len(original))*100,1)}
        (temp/'stream_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    result={'executed_at':mm.now(),'image_test':'clearly marked synthetic fixture; not a true maintenance record',
            'extraction':record['extraction'],'vision_model':record['model'],'vision_tokens':record.get('usage_tokens'),
            'query':query,'stream_state':job['state'],'stream_error':job.get('error'),
            'validation_errors':job.get('validation_errors',[]),'report_seconds':report.get('seconds') if report else None,
            'report_tokens':report.get('usage_tokens') if report else None,'lossless_compaction':compaction,
            'elapsed_seconds':round(time.monotonic()-start,2),'isolated_artifacts':str(temp)}
    history_path=ROOT/'docs/multimodal_live_attempts.json'
    history=json.loads(history_path.read_text(encoding='utf8')) if history_path.exists() else []
    if previous and not any(x['executed_at']==previous['executed_at'] for x in history):history.append(previous)
    history.append(result)
    history_path.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf8')
    previous_path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({k:result[k] for k in ['stream_state','stream_error','report_seconds','report_tokens','lossless_compaction','elapsed_seconds']},ensure_ascii=False))


if __name__=='__main__':main()
