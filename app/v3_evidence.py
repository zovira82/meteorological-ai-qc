from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from qijian.paths import setup_runtime,project_path
setup_runtime()
import streamlit as st
import pandas as pd
import json
st.set_page_config(page_title='气检 · 真实过程与慢漂移证据',layout='wide')
st.title('气检 · 保护极端候选，也保留可追溯的复核依据')
st.caption('真实NOAA天气背景 · 人工故障独立标识 · 不自动改写原始观测')
def read(name):return json.loads(project_path('reports/v3_evidence/'+name).read_text(encoding='utf-8'))
a,b,c=st.tabs(['真实高温过程佐证','独立慢漂移挑战','版本与证据边界'])
with a:
 evidence=read('heatwave_evidence.json');st.subheader('2023-06-22 北京区域高温过程')
 st.write('公开政府/气象报道佐证区域高温；未认证每个NOAA站点读数。')
 for r in evidence['evidence']:st.markdown(f"[公开来源]({r['url']}) · {r['status']}")
 st.metric('≥35℃历史候选记录',evidence['selected_candidate_rows']);st.dataframe(pd.read_csv(project_path('reports/v3_evidence/heatwave_candidates.csv'),dtype={'station_id':str}),hide_index=True,use_container_width=True)
 st.warning('25条候选未被标记不能称真实极端保留率；精确站址、仪器和逐点独立真值仍待核验。')
with b:
 drift=read('drift.json');st.dataframe(pd.DataFrame(drift['budgets']),hide_index=True,use_container_width=True)
 st.write('阈值只由2024验证选取；12个新慢漂移事件为人工注入。')
 st.info('累计偏移候选未在既定误标记预算下获得自动启用资格；证据功能保留，现有策略不被强制替换。')
 st.json(drift['events'])
with c:
 st.json(read('heatwave_evidence.json'));st.caption('软件回执不等于实际气象员核验；没有部署、真实故障检出率或收益证明。')
