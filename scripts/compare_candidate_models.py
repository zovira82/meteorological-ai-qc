"""Chronological, real-background injected benchmark. Never modifies AIC or frozen RF.

2023-24 fit; 2025 H1 blend/stack fit; 2025 H2 threshold & selection;
2026 fixed temporal evaluation (previously inspected period, NOT untouched blind data).
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','4')
from pathlib import Path
import sys,json,time,hashlib,warnings
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'scripts')]
import numpy as np
import joblib
from sklearn.ensemble import RandomForestClassifier,ExtraTreesClassifier,HistGradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score
from sklearn.utils.class_weight import compute_sample_weight
from qijian.continuous_archive import load_full_archive
from run_continuous_four_station_qc import inject
from fusion_model import features,VERSION

OUT=ROOT/'reports/web_fusion_20261115'


def stats(y,p,t,frame):
    flags=p>=t;tp=int((flags&y).sum());fp=int((flags&~y).sum());fn=int((~flags&y).sum())
    ev=[]
    for event,g in frame[frame.injection_event.ne('')].groupby('injection_event'):
        hit=g[flags[g.index]]
        ev.append(dict(id=event,kind=str(g.fault_label.iloc[0]),detected=bool(len(hit)),delay_hours=float((hit.time.min()-g.time.min()).total_seconds()/3600) if len(hit) else None))
    selected=np.argsort(-p,kind='stable')[:max(1,int(len(p)*.03))]
    return dict(rows=len(y),changed_points=int(y.sum()),changed_detected=tp,uninjected_flags=fp,
      uninjected_flag_rate=fp/max(1,int((~y).sum())),proxy_precision=tp/max(1,tp+fp),recall=tp/max(1,tp+fn),
      proxy_f1=2*tp/max(1,2*tp+fp+fn),average_precision=float(average_precision_score(y,p)),
      events=len(ev),events_detected=sum(e['detected'] for e in ev),events_detail=ev,
      recall_at_3pct_budget=float(y[selected].sum()/max(1,y.sum())),threshold=float(t))


def threshold(y,p):
    choices=[]
    for t in np.linspace(.01,.99,99):
        f=p>=t;tp=(f&y).sum();fp=(f&~y).sum();fn=(~f&y).sum();rate=fp/max(1,(~y).sum())
        choices.append((rate<=.02,2*tp/max(1,2*tp+fp+fn),-rate,float(t)))
    return max(choices)[3]


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'results.json').exists():raise RuntimeError('已有实验结果；请保留原记录，另开实验目录')
    started=time.perf_counter();source=load_full_archive(ROOT);parts={}
    protocol=dict(version=VERSION,seed=20261115,fit='2023-2024',blend_fit='2025 H1',selection='2025 H2',evaluation='2026 Jan-Sep',
      candidates=['rf','extra_trees','hist_gb','mlp','weighted','stacked'],selection_rule='max validation proxy F1 subject to uninjected flag rate <= 2%; no test tuning',
      limitation='真实历史背景加人工注入；未注入不等于正常真值；2026曾被查看，不是盲测。RF此处按同一新特征重新训练，不冒充冻结旧系统。',
      data_sha256=hashlib.sha256((ROOT/'data/continuous_four_station_2023_2026/observations_hourly.csv').read_bytes()).hexdigest())
    (OUT/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf8')
    for i,(name,years) in enumerate([('train',[2023,2024]),('validation',[2025]),('test',[2026])]):
        f,ledger=inject(source[source.time.dt.year.isin(years)].reset_index(drop=True),20261115+i,'test' if name=='test' else name)
        matrix=features(f)
        parts[name]=(f,matrix,f.fault_label.ne('normal').to_numpy())
        (OUT/(name+'_injections.json')).write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding='utf8')
        print(name,len(f),'features ready',round(time.perf_counter()-started,1),flush=True)
    f,X,y=parts['train'];vf,V,vy=parts['validation'];tf,T,ty=parts['test']
    early=(vf.time.dt.month<=6).to_numpy();late=~early
    models={
      'rf':make_pipeline(SimpleImputer(add_indicator=True,keep_empty_features=True),RandomForestClassifier(n_estimators=160,max_depth=16,min_samples_leaf=3,class_weight='balanced_subsample',n_jobs=4,random_state=20261115)),
      'extra_trees':make_pipeline(SimpleImputer(add_indicator=True,keep_empty_features=True),ExtraTreesClassifier(n_estimators=200,max_depth=20,min_samples_leaf=2,class_weight='balanced',n_jobs=4,random_state=20261115)),
      'hist_gb':make_pipeline(SimpleImputer(add_indicator=True,keep_empty_features=True),HistGradientBoostingClassifier(max_iter=160,max_leaf_nodes=15,learning_rate=.06,l2_regularization=3,early_stopping=False,random_state=20261115)),
      'mlp':make_pipeline(SimpleImputer(add_indicator=True,keep_empty_features=True),StandardScaler(),MLPClassifier(hidden_layer_sizes=(128,64,32),max_iter=100,alpha=.01,early_stopping=False,batch_size=256,random_state=20261115))}
    fit_seconds={};vp={};timing={}
    for name,model in models.items():
        tick=time.perf_counter()
        if name=='hist_gb':model.fit(X,y,histgradientboostingclassifier__sample_weight=compute_sample_weight('balanced',y))
        elif name=='mlp':
            # Training-only resampling; preserve all injected points; no validation leakage.
            rng=np.random.default_rng(20261115);pos=np.flatnonzero(y);neg=np.flatnonzero(~y)
            idx=np.r_[rng.choice(pos,12000,replace=True),rng.choice(neg,min(36000,len(neg)),replace=False)];rng.shuffle(idx)
            model.fit(X.iloc[idx],y[idx])
        else:model.fit(X,y)
        fit_seconds[name]=round(time.perf_counter()-tick,3)
        tick=time.perf_counter();vp[name]=model.predict_proba(V)[:,1];timing[name]=round(time.perf_counter()-tick,3)
        print(name,'trained',fit_seconds[name],flush=True)
    names=list(models);val=np.column_stack([vp[n] for n in names]);best=None
    for a in range(5):
        for b in range(5-a):
            w=np.array([a,b,4-a-b])/4
            quality=average_precision_score(vy[early],(val[:,:3]@w)[early])
            if best is None or quality>best[0]:best=(quality,w)
    weights=best[1];vp['weighted']=val[:,:3]@weights
    stacker=LogisticRegression(C=.3,max_iter=1000,class_weight='balanced').fit(val[early],vy[early])
    vp['stacked']=stacker.predict_proba(val)[:,1]
    results={};thresholds={}
    for name,p in vp.items():
        t=threshold(vy[late],p[late]);thresholds[name]=t
        results[name]={'validation':stats(vy[late],p[late],t,vf[late].reset_index(drop=True))}
    eligible=[n for n in results if results[n]['validation']['uninjected_flag_rate']<=.02]
    chosen=max(eligible or list(results),key=lambda n:results[n]['validation']['proxy_f1'])
    # Persist selection before computing ANY candidate evaluation predictions.
    freeze=dict(selected=chosen,weights=weights.tolist(),thresholds=thresholds,selected_at=datetime.now(timezone.utc).isoformat())
    (OUT/'selection.json').write_text(json.dumps(freeze,indent=2),encoding='utf8')
    tp={};test_matrix=[]
    for name,model in models.items():
        tick=time.perf_counter();tp[name]=model.predict_proba(T)[:,1];timing[name]=round(time.perf_counter()-tick,3)
        test_matrix.append(tp[name])
    test_matrix=np.column_stack(test_matrix);tp['weighted']=test_matrix[:,:3]@weights;tp['stacked']=stacker.predict_proba(test_matrix)[:,1]
    for name,p in tp.items():results[name]['evaluation']=stats(ty,p,thresholds[name],tf)
    bundle=dict(models=models,names=names,stacker=stacker,weights=weights.tolist(),selected=chosen,threshold=thresholds[chosen],columns=list(X.columns),version=VERSION)
    dest=ROOT/'models/web_fusion';dest.mkdir(parents=True,exist_ok=True);modelpath=dest/'candidate.joblib';joblib.dump(bundle,modelpath,compress=3)
    meta={**freeze,'sha256':hashlib.sha256(modelpath.read_bytes()).hexdigest(),'version':VERSION,'status':'experimental','scope':protocol['limitation']}
    modelpath.with_suffix('.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
    report=dict(protocol=protocol,selection=freeze,models=results,fit_seconds=fit_seconds,evaluation_predict_seconds=timing,elapsed_seconds=round(time.perf_counter()-started,2),
      feature_columns=list(X.columns),stack_coefficients=stacker.coef_[0].tolist())
    (OUT/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    (ROOT/'docs/model_comparison_20261115.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({n:r['evaluation']['proxy_f1'] for n,r in results.items()}), 'selected',chosen,flush=True)


if __name__=='__main__':main()
