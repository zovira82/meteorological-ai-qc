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
    if metric in ('neighbor_temp_v2','neighbor_residual'):return '°C'
    return '°C/h' if metric.endswith('_c_per_hour') else '°C' if metric.endswith('_c') else 'h' if metric.endswith('_hours') or metric=='hours' else 'score' if metric.endswith('_score') or metric in ('model_probability','support_index') else 'count'


def numeric_sources(value, prefix=''):
    if isinstance(value,dict):
        for key,item in value.items():
            path=f'{prefix}.{key}' if prefix else key
            if isinstance(item,(int,float)) and not isinstance(item,bool) and math.isfinite(item):
                yield {'path':path,'value':item,'unit':metric_unit(key)}
            elif isinstance(item,(dict,list)):
                yield from numeric_sources(item,path)
    elif isinstance(value,list):
        for i,item in enumerate(value):yield from numeric_sources(item,f'{prefix}.{i}')


def validate_measurements(result, evidence, strict=False):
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
    warnings=[];literal_checks=[];issues=[]
    for i,claim in enumerate(result.get('claims',[]),1):
        if re.search(r'\d+(?:\.\d+)?\s*(?:°C|℃|小时|条|%)',claim.get('statement','')) and not claim.get('measurements'):
            if strict:raise ValueError(f'第 {i} 条定量判断缺少 measurements；请引用可核验字段，或改为不含未经核验数字的描述')
            warnings.append(f'第 {i} 条包含数值但未提供可自动核验的结构化测量，需人工核对。')
        if strict:
            for raw,unit in re.findall(r'(?<![\dA-Za-z])([-−+]?\d+(?:\.\d+)?)\s*(°C/h|°C|℃|小时|h\b|条)',claim.get('statement','')):
                normalized={'℃':'°C','小时':'h','条':'count'}.get(unit,unit)
                value=float(raw.replace('−','-'))
                if not any(m.get('unit')==normalized and abs(m['value']-value)<=.051 for m in claim.get('measurements',[])):
                    matches=[{'evidence_id':eid,**m} for eid in claim.get('evidence_ids',[]) for m in numeric_sources(evidence.get(eid,{}).get('result',{})) if m['unit']==normalized and abs(m['value']-value)<=.051]
                    if not matches:issues.append(f'第 {i} 条 {raw}{unit} 在引用证据中无对应数值')
                    else:literal_checks.append({'claim':i,'value':value,'unit':normalized,'matching_sources':matches[:4]})
    if issues:raise ValueError('；'.join(issues)+'。请一次修正这些值，或删除无来源的数字；保留完整定性分析。')
    return {'checked_measurements':checked,'checked_text_values':literal_checks,'warnings':warnings,'semantic_support':'requires_human_review',
            'scope':'核验显式字段、单位及文字数值在引用证据中的出现情况；数值相同不证明语义对应、故障原因或全部表述正确。'}
