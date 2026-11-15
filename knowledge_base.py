"""Small, attributable retrieval corpus; summaries are not verbatim standards."""
import hashlib
from functools import lru_cache
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SOURCES = [
 dict(id='NCEI-ISD', title='ISD 数据来源与质量控制',
      text='ISD 汇集多个来源的逐小时和天气观测，包含气温、露点、风等要素。数据经过质量控制；来源、质量标记和具体产品版本仍须结合数据说明核查。',
      url='https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database',
      publisher='NOAA NCEI',section='Overview / Quality Control'),
 dict(id='MO-COMPARE', title='邻站比较与天气背景',
      text='观测质量核查应对照附近观测及天气形势；发现可疑读数后需要进一步检查。站点环境、暴露条件和观测方法影响可比性。单站偏离邻站不能独立证明设备故障。',
      url='https://weather.metoffice.gov.uk/learn-about/how-forecasts-are-made/observations/in-depth-classifying-land-based-observations',
      publisher='Met Office',section='Quality control and station comparability'),
 dict(id='NCEI-CRN', title='缺测与有效观测数量',
      text='USCRN 产品的计算依赖足够数量通过质量检查的源观测；不足时保留缺测。此原则支持显式展示数据完整性，不将缺测自动当作零值。具体规则只适用于对应产品，不能直接冒充本站阈值。',
      url='https://www.ncei.noaa.gov/access/crn/products.html',
      publisher='NOAA NCEI',section='Product descriptions / quality control'),
]


def corpus(methods):
    rows = [dict(id=m[0],title=m[1],text=m[2],publisher='本项目',section='方法卡 v1',url=None,kind='project') for m in methods]
    rows += [dict(s,kind='external_summary') for s in SOURCES]
    for row in rows:
        row['version']='2026-11-14'
        row['text_sha256']=hashlib.sha256(row['text'].encode()).hexdigest()
        row['source_note']='经人工整理的来源摘要，非原文条款或已验证故障标签'
    return rows


@lru_cache(maxsize=8)
def index(methods):
    rows=corpus(methods)
    vector=TfidfVectorizer(analyzer='char',ngram_range=(1,3))
    matrix=vector.fit_transform([r['title']+r['text'] for r in rows])
    return rows,vector,matrix


def search(query, methods, limit=4):
    rows,vector,matrix=index(tuple(tuple(m) for m in methods))
    original=str(query)[:500].strip()
    expansions=[]
    for aliases,terms in [
        (('stuck','卡住','不变'),'卡死 连续重复 观测精度'),
        (('drift','漂移'),'缓慢漂移 残差 时间趋势'),
        (('neighbor','邻站'),'附近观测 天气形势 站点环境'),
        (('missing','缺测'),'缺测 有效观测数量 完整性'),
        (('probability','概率'),'随机森林分数 校准 设备故障概率'),
        (('maintenance','维护','校准'),'人工复核 设备维护日志 原值保留')]:
        if any(x in original.lower() for x in aliases):expansions.append(terms)
    expanded=' '.join([original]+expansions)
    scores=cosine_similarity(vector.transform([expanded]),matrix)[0]
    selected=[dict(rows[i],relevance=round(float(scores[i]),4)) for i in scores.argsort()[::-1] if scores[i]>=0.08][:limit]
    return {'source':'可溯源资料摘要与项目方法卡 v3','items':selected,'matched':bool(selected),
            'query':original,'expanded_query':expanded,'retrieval':'cached character TF-IDF with domain synonym expansion',
            'limitation':'仅为小规模资料检索；无匹配时不强行返回文档，未验证语义蕴含。'}
