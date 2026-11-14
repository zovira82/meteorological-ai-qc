"""Scientific mechanism drawings using recovered template grouping and black labels."""
from build_paper_figures import *
from matplotlib.patches import Circle

def clean(ax):
    ax.spines[['top','right']].set_visible(False)
    ax.tick_params(labelsize=10);ax.grid(axis='y',alpha=.16)
    ax.set_xlabel('相对观测序号');ax.set_ylabel('示意残差 / ℃')

# Each algorithm gets an actual mechanism, not a generic box substituted for a model.
f,axs=plt.subplots(1,2,figsize=(11,3.5),gridspec_kw={'width_ratios':[1.6,1]})
x=np.arange(78);y=.35*np.sin(x/3);y[60:]+=np.linspace(0,5,18)
a=axs[0];a.plot(x,y,color=BLUE,lw=1.6);a.axvspan(0,47,color=BLUE,alpha=.13);a.axvspan(48,71,color=GOLD,alpha=.13);a.axvline(72,color='#777',ls=':');a.axhline(2.5,color=GOLD,ls='--');a.text(22,5,'背景窗口：48条',ha='center');a.text(59,5,'隔离：24条',ha='center');clean(a)
a=axs[1];a.axis('off');a.text(.03,.88,'① 中位数与MAD建立稳健基线',fontsize=12);a.text(.03,.65,'② 阈值 max(2.5℃, 4×稳健尺度)',fontsize=12)
for i,v in enumerate([0,1,1,0,1,1]):a.add_patch(Rectangle((.08+i*.14,.34),.10,.12,fc=TEAL if v else '#e0e7eb'))
a.text(.03,.20,'③ 最近6条中至少4条同向越界',fontsize=12);a.text(.03,.02,'且当前残差越界 → 持续偏移候选',fontsize=12)
f.tight_layout();save(f,'残差持续性原理')
f,axs=plt.subplots(1,2,figsize=(11,3.5),gridspec_kw={'width_ratios':[1.6,1]})
x=np.arange(25);y=.35*np.sin(x);y[-1]=5
a=axs[0];a.axvspan(0,23,color=BLUE,alpha=.12);a.fill_between(x,-3.5,3.5,color=TEAL,alpha=.10);a.plot(x,y,color=BLUE,marker='o',ms=3);a.scatter([24],[5],c=GOLD,s=40,zorder=4);a.axhline(0,color=TEAL);a.axhline(3.5,color=GOLD,ls='--');a.text(10,4.5,'此前24条，不含当前点',ha='center');clean(a)
a=axs[1];a.axis('off');a.text(.02,.85,'局部中心：历史窗口中位数',fontsize=12);a.text(.02,.63,'局部尺度：1.4826 × MAD',fontsize=12);a.text(.02,.41,'偏离阈值：max(3.5℃, 5×尺度)',fontsize=12);a.text(.02,.19,'当前偏差超过阈值 → 突变候选',fontsize=12);a.text(.02,.02,'至少12条有效值；不填补缺测',fontsize=11)
f.tight_layout();save(f,'Hampel稳健筛查原理')
f,axs=plt.subplots(1,2,figsize=(11,3.7))
x=np.arange(32);z=np.r_[.2*np.sin(x[:12]),np.ones(20)*1.1];pos=[];p=0
for v in z:p=max(0,min(64,p+v-.5));pos.append(p)
a=axs[0];a.plot(x,z,color=BLUE,label='标准化残差 z');a.axhline(.5,color=GOLD,ls='--',label='参考量 0.5');a.set(xlabel='相对观测序号',ylabel='标准化偏差');a.legend(frameon=False);a.spines[['top','right']].set_visible(False)
a=axs[1];a.plot(x,pos,color=TEAL,label='正向累积量');a.axhline(8,color=GOLD,ls='--',label='累积阈值 8');a.set(xlabel='相对观测序号',ylabel='累积偏差');a.legend(frameon=False);a.spines[['top','right']].set_visible(False)
f.text(.5,.02,'正负两路累计 → 偏移至少1.5℃ → 持续性分数≥0.75才参与补充入队',ha='center',fontsize=12)
f.tight_layout(rect=(0,.1,1,1));save(f,'双向CUSUM原理')

# Template-inspired dashed evidence groups and a central investigator, not a row of cards.
f,a=canvas(12,5.5)
for x,y,w,h,c in [(.1,2.8,3.1,2.45,'#e5eef5'),(.1,.2,3.1,2.35,'#e7efdf'),(8.8,.2,3.1,5.05,'#f7eadb')]:
    box(a,x,y,w,h,'',c,dash=True)
a.text(1.65,4.92,'观测工具',ha='center',fontsize=13)
xx=np.linspace(.4,2.9,28);a.plot(xx,3.9+.2*np.sin(xx*5),color=BLUE);a.plot(xx,3.65+.35*np.sin(xx*4),color=TEAL)
a.text(1.65,3.13,'本站 · 邻站 · 事件趋势',ha='center',fontsize=11)
a.text(1.65,2.21,'方法检索',ha='center',fontsize=13)
for k in range(3):
    a.add_patch(Rectangle((.55+k*.7,.65),.55,1.05,fc='white',ec='#91a5b1',lw=.7))
    for j in range(4):a.plot([.63+k*.7,.99+k*.7],[1.45-j*.17]*2,color='#91a5b1',lw=.7)
a.text(1.65,.35,'来源 · 版本 · 适用条件',ha='center',fontsize=11)
a.add_patch(Circle((5.9,3.1),1.05,fc='#ece6f2',ec='#9c8caf',lw=1.2));a.text(5.9,3.25,'DeepSeek',ha='center',fontsize=17);a.text(5.9,2.78,'选择工具 / 综合证据',ha='center',fontsize=11)
arrow(a,(3.25,4.1),(4.9,3.55));arrow(a,(3.25,1.5),(4.9,2.65));arrow(a,(7,3.1),(8.7,3.1))
a.text(10.35,4.92,'证据与校验',ha='center',fontsize=13)
for y,t in [(4.1,'E编号 → 原始工具结果'),(3.45,'字段 · 数值 · 单位'),(2.8,'支持依据 / 反证'),(2.15,'结构化研判报告')]:a.text(10.35,y,t,ha='center',fontsize=11)
a.plot([9.15,11.55],[1.75,1.75],color='#a9a197',lw=.8);a.text(10.35,1.12,'人工核对并保存结论',ha='center',fontsize=12)
a.annotate('',xy=(5.9,2.05),xytext=(9,1.45),arrowprops=dict(arrowstyle='->',color=GOLD,connectionstyle='angle,angleA=180,angleB=-90,rad=0'))
a.text(5.9,.62,'校验失败：返回合法字段后重新取证',ha='center',fontsize=11)
save(f,'AI工具调查与校验回路')

# Three differentiated functional groups linked to a shared record spine (reference slides5/11).
f,a=canvas(12,5.8)
groups=[(.15,'观测与算法','#DFEAF4',['规范观测 / 冻结模型','物理规则 / 邻站残差','持续性 · Hampel · CUSUM']),
        (4.2,'AI证据调查','#E3EDDB',['事件 / 原值 / 趋势工具','方法卡检索 / 证据E编号','结构化输出 / 引用校验']),
        (8.25,'人工复核与交付','#F5E3D5',['事件队列 / 曲线对照','证据选择 / 分歧与待办','保存回执 / 追加修订 / 导出'])]
for x,title,c,items in groups:
    box(a,x,1.6,3.6,3.9,'',c,dash=True);a.text(x+1.8,5.05,title,ha='center',fontsize=14)
    for j,t in enumerate(items):
        box(a,x+.25,4-j*.85,3.1,.55,t,'white',11)
        if j<2:arrow(a,(x+1.8,4-j*.85),(x+1.8,3.72-j*.85))
    arrow(a,(x+1.8,1.6),(x+1.8,1.12))
arrow(a,(3.8,3.35),(4.15,3.35));arrow(a,(7.85,3.35),(8.2,3.35))
box(a,.15,.35,11.7,.75,'共享记录：row_id / event_id / 数据指纹 / AI报告摘要 / 人工revision','#ece6f2',12)
save(f,'新版系统层级架构')

# Crop existing browser captures without changing any displayed data.
from PIL import Image
from pathlib import Path
root=Path(__file__).resolve().parents[1]
for source,name,bounds in [
    ('weatherqc-algorithms.png','系统_算法证据.png',(441,298,1094,860)),
    ('weatherqc-review.png','系统_保存回执.png',(440,998,1578,1619)),
    ('visual-stats-space.png','系统_时空分析.png',(211,359,1578,1200)),
    ('visual-stats-features.png','系统_特征分析.png',(211,359,1578,1384)),
    ('visual-stations.png','系统_站点对比.png',(211,360,1578,1320)),
]:
    Image.open(root/'output/playwright'/source).crop(bounds).save(root/'docs/paper_assets'/name)
