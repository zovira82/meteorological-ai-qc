"""Fixed-model seed sensitivity check; never refits models or thresholds."""
from pathlib import Path
import sys,json,time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'scripts')]
import numpy as np
from fusion_model import features,load,model_scores
from qijian.continuous_archive import load_full_archive
from run_continuous_four_station_qc import inject
from compare_candidate_models import stats

def main():
    target=ROOT/'docs/model_stability_20261115.json'
    if target.exists():raise RuntimeError('保留已有稳定性检查；新实验请另存')
    bundle,meta=load(ROOT);src=load_full_archive(ROOT);src=src[src.time.dt.year==2026].reset_index(drop=True)
    runs=[]
    for seed in [20261118,20261119,20261120]:
        frame,ledger=inject(src,seed,'test');x=features(frame);y=frame.fault_label.ne('normal').to_numpy();scores=model_scores(bundle,x)
        predictions={n:scores[:,i] for i,n in enumerate(bundle['names'])}
        predictions['weighted']=scores[:,:3]@np.array(bundle['weights'])
        predictions['stacked']=bundle['stacker'].predict_proba(scores)[:,1]
        result={n:stats(y,p,meta['thresholds'][n],frame) for n,p in predictions.items()}
        runs.append(dict(seed=seed,models=result));print(seed,{n:r['events_detected'] for n,r in result.items()},flush=True)
    target.write_text(json.dumps(dict(scope='2026已查看背景上的三组独立注入；固定模型、阈值和权重；不用于再次选优，非跨站盲测。',selected=meta['selected'],runs=runs),ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':main()
