"""Check explicit quantitative references, not unrestricted semantic truth."""
import math
import re


def measurement_catalog(evidence):
    rows=[]
    for eid,entry in evidence.items():
        result=entry.get('result',{})
        values={**{k:v for k,v in result.items() if isinstance(v,(int,float)) and not isinstance(v,bool)},**result.get('computed_metrics',{})}
        for metric,value in values.items():
            if isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value):
                rows.append({'evidence_id':eid,'metric':metric,'value':value,'unit':metric_unit(metric)})
    return rows


def metric_unit(metric):
    return '°C/h' if metric.endswith('_c_per_hour') else '°C' if metric.endswith('_c') else 'h' if metric.endswith('_hours') else 'score' if metric.endswith('_score') or metric in ('model_probability','support_index') else 'count'


def validate_measurements(result, evidence):
    checked=[]
    for claim in result.get('claims',[]):
        for item in claim.get('measurements',[]):
            eid=item.get('evidence_id')
            if eid not in claim.get('evidence_ids',[]):raise ValueError('数值必须引用同一判断中列出的证据')
            source=evidence.get(eid,{}).get('result',{})
            actual=source.get('computed_metrics',{}).get(item.get('metric'),source.get(item.get('metric')))
            supplied=item.get('value')
            if isinstance(actual,bool) or not isinstance(actual,(int,float)) or not isinstance(supplied,(int,float)) or isinstance(supplied,bool):
                raise ValueError(f'数值引用 {eid}.{item.get("metric")} 不存在或为空；请从 valid_measurements 中选取，缺测不得补造')
            if not math.isfinite(supplied) or abs(actual-supplied)>0.051:
                raise ValueError(f'数值与 {eid} 的 {item.get("metric")} 不一致，请按工具原值修正')
            metric=item['metric']
            unit=metric_unit(metric)
            if item.get('unit')!=unit:raise ValueError('数值引用单位不一致；应为 '+unit)
            checked.append(dict(item,matched=True))
    warnings=[]
    for i,claim in enumerate(result.get('claims',[]),1):
        if re.search(r'\d+(?:\.\d+)?\s*(?:°C|℃|小时|条|%)',claim.get('statement','')) and not claim.get('measurements'):
            warnings.append(f'第 {i} 条包含数值但未提供可自动核验的结构化测量，需人工核对。')
    return {'checked_measurements':checked,'warnings':warnings,'semantic_support':'requires_human_review',
            'scope':'仅核验显式数值字段和单位；不证明自然语言推断、故障原因或全部数值正确。'}
