"""Read-only navigation verification in the dark native workspace."""
import json
import sys
import time
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'app'))
app=AppTest.from_file(str(ROOT/'app/streamlit_app.py'),default_timeout=60).run()
assert not app.exception,[e.message for e in app.exception]
started=time.perf_counter()
app.button(key='home_sample').click().run()
assert not app.exception,[e.message for e in app.exception]
assert len(app.session_state['qc_data'])==471
results={'quick_demo_rows':471,'quick_demo_seconds':round(time.perf_counter()-started,3),'routes':[]}
labels=['首页','智能质检','异常复核','站点对比','使用指南','统计分析','项目总览','历史案例','技术机制','实验评估','数据溯源']
for label in labels:
    button=next(b for b in app.button if b.label==label)
    button.click().run()
    assert not app.exception,(label,[e.message for e in app.exception])
    results['routes'].append(label)
    print(label,flush=True)
(ROOT/'docs/深色版导航验收_20261114.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=False))
