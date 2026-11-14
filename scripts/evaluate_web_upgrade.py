"""Reproducible synthetic behavior benchmark, not an independent real-world test."""
import sys,json,time,hashlib
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
import numpy as np
import pandas as pd
from qijian.paths import setup_runtime
setup_runtime()
from qijian.schema import normalize
from qijian.v2_pipeline import load_bundle,predict
from temporal_analysis import residual_features,VERSION
from knowledge_base import search
from agent import METHODS


def make_case(kind,seed):
    rng=np.random.default_rng(seed)
    hours=np.arange(168); common=12+4*np.sin(hours/24*2*np.pi)+.6*np.sin(hours/100)
    if kind=='regional_warming':common+=np.clip((hours-72)*.16,0,9)
    rows=[];truth=[]
    for station in range(4):
        temperature=np.round(common+station*.3+rng.normal(0,.25,len(hours)))
        # Labels never enter the model or supplemental detector.
        changed=np.zeros(len(hours),dtype=bool)
        if station==0:
            if kind in ('drift_up','drift_down'):
                delta=np.arange(48)*(.14 if kind=='drift_up' else -.14)
                temperature[80:128]+=delta;changed[80:128]=delta!=0
            elif kind=='spike':temperature[100]+=14;changed[100]=True
            elif kind=='stuck':temperature[80:128]=temperature[79];changed[80:128]=True
        for hour in hours:
            stamp=pd.Timestamp('2026-11-01T00:00Z')+pd.Timedelta(hours=int(hour))
            rows.append(dict(station_id=f'SIM_{station}',time=stamp.isoformat(),temp_c=temperature[hour],dewpoint_c=2.,wind_ms=2.,
                             latitude=39.8+station*.15,longitude=116.2+station*.15,elevation_m=30.))
            truth.append(changed[hour])
    source=pd.DataFrame(rows);labels={(r['station_id'],r['time']):bool(t) for r,t in zip(rows,truth)}
    frame=normalize(source)
    target=np.array([labels[(r.station_id,r.time.isoformat())] for r in frame.itertuples()])
    return frame,target


def measure(flags,truth,frame):
    hits=flags & truth
    moments=frame.time[truth]
    return dict(changed_points=int(truth.sum()),changed_detected=int(hits.sum()),
        changed_recall=round(float(hits.sum()/truth.sum()),4) if truth.any() else None,
        synthetic_unchanged_flags=int((flags & ~truth).sum()),flagged_total=int(flags.sum()),
        event_detected=bool(hits.any()) if truth.any() else None,
        first_detection_hours=round(float((frame.time[hits].min()-moments.min()).total_seconds()/3600),2) if hits.any() else None)


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--seed-base',type=int,default=202611140);parser.add_argument('--out',default='docs/evaluation_current.json');args=parser.parse_args()
    started=time.monotonic();bundle,manifest=load_bundle();cases=[]
    for i,kind in enumerate(['normal','regional_warming','drift_up','drift_down','spike','stuck']):
        frame,truth=make_case(kind,args.seed_base+i)
        predictions,variants=predict(frame,bundle,include_ablations=True)
        enhanced=residual_features(predictions)
        original=(predictions.lane!='retain').to_numpy()
        masks={'rules':variants['rules'],'frozen_model':original,
               'residual_persistence':enhanced.trend_candidate.to_numpy(),'hampel':enhanced.hampel_candidate.to_numpy(),
               'cusum':enhanced.cusum_candidate.to_numpy(),
               'model_plus_residual':original|enhanced.supplemental_candidate.to_numpy()}
        budget=max(1,int(len(frame)*.03))
        score=np.maximum(predictions.priority.to_numpy(),enhanced.supplemental_score.to_numpy()/8)
        budget_results={}
        for name,scores in [('frozen_model',predictions.priority.to_numpy()),('model_plus_residual',score)]:
            selected=np.zeros(len(frame),bool);selected[np.argsort(-scores,kind='stable')[:budget]]=True
            budget_results[name]=measure(selected,truth,frame)
        cases.append({'case':kind,'seed':args.seed_base+i,'rows':len(frame),'methods':{k:measure(np.asarray(v,bool),truth,frame) for k,v in masks.items()},
                      'equal_review_budget':budget,'at_equal_budget':budget_results})
        print(kind+' complete',flush=True)
    retrieval=[]
    for query,expected in [('附近观测 天气形势 站点环境','MO-COMPARE'),('缺测 有效观测数量 质量检查','NCEI-CRN'),('ISD 气温 露点 来源','NCEI-ISD')]:
        hits=search(query,METHODS)['items'];retrieval.append({'query':query,'expected':expected,'returned':[h['id'] for h in hits],
            'hit_at_4':any(h['id']==expected for h in hits)})
    result={'created_at_utc':datetime.now(timezone.utc).isoformat(),'status':'synthetic_behavior_benchmark',
        'scope':'6 个完全合成场景，非真实天气背景、非独立盲测、非真实设备故障准确率。相同复核预算为每场景 3% 的观测点。指标不用于宣称业务收益。',
        'algorithm_version':VERSION,'model_sha256':manifest['model_sha256'],
        'algorithm_sha256':hashlib.sha256((ROOT/'temporal_analysis.py').read_bytes()).hexdigest(),
        'cases':cases,'retrieval_smoke':retrieval,'ai_effectiveness':'需独立人工标注案例评估；本地程序测试不代替真实 AI 效果',
        'elapsed_seconds':round(time.monotonic()-started,2)}
    (ROOT/args.out).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Saved '+args.out,flush=True)


if __name__=='__main__':main()
