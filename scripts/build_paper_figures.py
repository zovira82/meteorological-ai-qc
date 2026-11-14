"""Add current AI figures using the user's recovered scientific-figure vocabulary."""
from pathlib import Path
import json,shutil,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/paper_assets';OUT.mkdir(parents=True,exist_ok=True)
OLD=Path('C:/Users/35880/Documents/ChatGPT/其他项目/气检_V9.4_审查/05_气检/参赛材料')
plt.rcParams.update({'font.family':['Times New Roman','SimSun'],'font.size':12,'text.color':'black','axes.labelcolor':'black','xtick.color':'black','ytick.color':'black','axes.unicode_minus':False,'svg.fonttype':'path','mathtext.fontset':'stix'})
BLUE,TEAL,GOLD,PURPLE='#6E9AB9','#318D8B','#C89550','#9B83AD'
def save(f,name):
    f.savefig(OUT/(name+'.png'),dpi=320,bbox_inches='tight',pad_inches=.08,facecolor='white')
    f.savefig(OUT/(name+'.svg'),bbox_inches='tight',pad_inches=.08,facecolor='white');plt.close(f)
def canvas(w,h):
    f,a=plt.subplots(figsize=(w,h));a.set(xlim=(0,w),ylim=(0,h));a.axis('off');return f,a
def box(a,x,y,w,h,text,fill='#F4F7F9',fs=13,dash=False):
    a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=.08',fc=fill,ec='#8EA3B0',lw=.85,ls='--' if dash else '-'))
    a.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=fs,color='black')
def arrow(a,p,q):a.add_patch(FancyArrowPatch(p,q,arrowstyle='-|>',mutation_scale=11,lw=1.1,color='#607788',zorder=2))
# Layered architecture, following the recovered template's five horizontal bands.
f,a=canvas(12,7.2)
bands=[(5.9,'数据接入','#DFEAF4',['用户CSV','历史观测片段','冻结模型与规则']),
       (4.55,'质量计算','#F7EDC6',['物理 / 时空约束','随机森林筛查','残差 / Hampel / CUSUM']),
       (3.2,'AI调查','#E3EDDB',['事件与邻站工具','方法检索及E编号','字段 / 数值 / 单位校验']),
       (1.85,'交互复核','#F5E3D5',['本站与邻站曲线','完整研判与反证','人工结论与后续核查']),
       (.5,'结果保存','#E8E1F0',['逐条结果与报告','证据快照与回执','版本关联与追加修订'])]
for y,name,color,items in bands:
    box(a,.1,y,1.45,1,name,color,14);box(a,1.75,y,10.1,1,'',color)
    for j,item in enumerate(items):box(a,1.95+j*3.28,y+.22,3.05,.56,item,'white',11)
for y in (5.9,4.55,3.2,1.85):
    for x in (3.5,6.8,10.1):arrow(a,(x,y),(x,y-.35))
save(f,'新版系统层级架构')
# Tool-driven loop: artifacts and real tool outputs, not a row of slogan cards.
f,a=canvas(12,4.5)
box(a,.15,1.5,2.1,1.2,'事件范围\n原始观测', '#DFEAF4')
box(a,3.2,1.5,2.15,1.2,'DeepSeek\n选择取证工具','#E3EDDB')
box(a,6.35,2.6,2.45,.85,'本站 / 邻站 / 趋势','#F4F7F9',12)
box(a,6.35,1.35,2.45,.85,'方法检索与来源','#F4F7F9',12)
box(a,9.6,1.5,2.2,1.2,'证据E编号\n结构化判断','#F5E3D5')
arrow(a,(2.25,2.1),(3.2,2.1));arrow(a,(5.35,2.3),(6.35,3));arrow(a,(5.35,1.9),(6.35,1.8))
arrow(a,(8.8,3),(9.6,2.3));arrow(a,(8.8,1.8),(9.6,1.9))
box(a,4.65,.1,4.55,.7,'校验失败 → 返回合法字段 → 再取证','#F7EDC6',11)
arrow(a,(10.7,1.5),(9.2,.45));arrow(a,(4.65,.45),(4.25,1.5))
a.text(6,4.0,'工具返回实际数据，模型引用证据；人工负责最终结论',ha='center',fontsize=12)
save(f,'AI工具调查与校验回路')
# Schematic signals: no fabricated measurement claims. Model inputs illustrated.
fig,axes=plt.subplots(1,3,figsize=(12,3.0))
x=np.arange(64);base=.15*np.sin(x/3)
signals=[base+np.where(x>30,(x-30)*.08,0),base+np.where(x==37,3,0),base+np.where(x>30,.5,0)]
for ax,signal,title in zip(axes,signals,['持续性：同向偏离','Hampel：局部突变','CUSUM：累积偏差']):
    ax.plot(x,signal,color=TEAL,lw=1.6);ax.axvspan(30,63,alpha=.09,color=GOLD);ax.axhline(0,color='#a9b7c0',lw=.8)
    ax.set(xlabel='相对时间',ylabel='残差示意',title=title);ax.set_xticks([]);ax.set_yticks([])
    for key in ('top','right'):ax.spines[key].set_visible(False)
fig.tight_layout(w_pad=2);save(fig,'残差算法信号示意')
# Paired quantitative result: real recorded synthetic evaluation, matching old black labels.
data=json.loads((ROOT/'docs/evaluation_current.json').read_text(encoding='utf8'))
cases=[r for r in data['cases'] if r['case'] in ('drift_up','drift_down','spike','stuck')]
names={'drift_up':'向上漂移','drift_down':'向下漂移','spike':'突刺','stuck':'卡死'}
fig,ax=plt.subplots(figsize=(10.8,3.5))
xx=np.arange(len(cases))
for delta,key,color,label in [(-.18,'frozen_model',BLUE,'冻结模型'),(.18,'model_plus_residual',TEAL,'补充算法组合')]:
    vals=[r['methods'][key]['changed_detected']/r['methods'][key]['changed_points'] for r in cases]
    bars=ax.bar(xx+delta,vals,width=.32,color=color,label=label)
    for b,r in zip(bars,cases):
        q=r['methods'][key];ax.text(b.get_x()+b.get_width()/2,b.get_height()+.035,f"{q['changed_detected']}/{q['changed_points']}",ha='center',fontsize=11)
ax.set_xticks(xx,[names[r['case']] for r in cases]);ax.set_ylim(0,1.2);ax.set_yticks([0,.25,.5,.75,1],['0','25%','50%','75%','100%']);ax.set_ylabel('合成改变点检出率');ax.legend(frameon=False,ncol=2,loc='upper left',bbox_to_anchor=(0,1.16));ax.spines[['top','right']].set_visible(False);fig.tight_layout();save(fig,'本版合成对照')

# Preserve source code and reference provenance without executing historical writer scripts.
dest=ROOT/'docs/paper_sources';dest.mkdir(exist_ok=True)
manifest=[]
for name in ['draw_forest_visual.py','refine_figures_feedback.py','redraw_template_figures.py','revise_fonts_connectors.py','revise_black_figure_text.py','redraw_workflow_clean.py']:
    src=OLD/name;shutil.copy2(src,dest/name);manifest.append({'name':name,'source':str(src),'sha256':hashlib.sha256(src.read_bytes()).hexdigest()})
for filename in ['随机森林','梯度提升树','极端随机树','时空支持','精度感知分型','证据门控']:
    for ext in ['png','svg']:
        src=OLD/'配图_黑字修订_20261029/模型图'/f'{filename}.{ext}'
        if src.exists():shutil.copy2(src,OUT/src.name)
for f in (ROOT/'tmp/paper_template/original_figures').glob('*'):shutil.copy2(f,OUT/f.name)
(dest/'历史来源索引.json').write_text(json.dumps({'chat':'气检材料修改','thread_id':'01a18252-329c-7353-9165-9622b7706ef6','reference':'C:/Users/35880/Downloads/模板合集202606277655964928900415000(1).pptx','scripts':manifest,'note':'历史脚本只作溯源参考，包含旧目录写入逻辑，不直接执行。新图使用独立脚本与输出目录。'},ensure_ascii=False,indent=2),encoding='utf8')
print('Paper figures and historical source copies saved.')


reference_copy=dest/'原科研绘图参考模板.pptx'
if reference_copy.exists():
    index_path=dest/'历史来源索引.json'
    source_index=json.loads(index_path.read_text(encoding='utf8'))
    source_index['reference_copy']=str(reference_copy.relative_to(ROOT)).replace('\\','/')
    source_index['reference_sha256']=hashlib.sha256(reference_copy.read_bytes()).hexdigest()
    index_path.write_text(json.dumps(source_index,ensure_ascii=False,indent=2),encoding='utf8')
