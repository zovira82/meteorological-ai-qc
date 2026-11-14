"""Compact scientific schematics and actual UI crops for the technical paper."""
from build_paper_figures import *
from matplotlib.patches import Circle,Ellipse,Polygon
from PIL import Image
import re

# All diagrams share black typography and the reference paper's muted palette.
INK='#172C37';LINE='#708994';PALEBLUE='#E8F0F6';PALETEAL='#E6F1EC';PALEPURPLE='#EDE7F2';PALEGOLD='#F7EEDC'
def label(a,x,y,text,size=14,ha='center',weight='normal',va='center'):
    return a.text(x,y,text,ha=ha,va=va,fontsize=size,fontweight=weight,color='black',linespacing=1.25,fontfamily='SimSun' if re.search(r'[\u4e00-\u9fff]',text) else 'Times New Roman')
def panel(a,x,y,w,h,title,color):
    box(a,x,y,w,h,'',color)
    label(a,x+.22,y+h-.30,title,14,ha='left',weight='bold')
def plot_in(f,a,rect):
    ax=a.inset_axes(rect,transform=a.transData)
    for edge in ['top','right']:ax.spines[edge].set_visible(False)
    for edge in ['left','bottom']:ax.spines[edge].set_color('#92A4AC');ax.spines[edge].set_linewidth(.7)
    ax.tick_params(labelsize=10,length=2);ax.grid(axis='y',color='#DDE5E9',lw=.6)
    return ax


# Inspect rendered text extents, including equation boxes, before saving each image.
_layout_checks=[]
_base_save=save
def save(f,name):
    f.canvas.draw()
    renderer=f.canvas.get_renderer()
    from matplotlib.patches import FancyBboxPatch
    issues=[]
    for ax in f.axes:
        for t in ax.texts:
            if not t.get_text():continue
            tb=t.get_window_extent(renderer)
            anchor=t.get_transform().transform(t.get_position())
            containers=[]
            for patch in ax.patches:
                if not isinstance(patch,FancyBboxPatch):continue
                pb=patch.get_window_extent(renderer)
                if pb.contains(*anchor):containers.append(pb)
            if containers:
                pb=min(containers,key=lambda b:b.width*b.height)
                pad=min(tb.x0-pb.x0,pb.x1-tb.x1,tb.y0-pb.y0,pb.y1-tb.y1)*72/f.dpi
                if pad<3:issues.append({'text':t.get_text(),'padding_pt':round(pad,2)})
    _layout_checks.append({'figure':name,'near_border_labels':issues})
    _base_save(f,name)
    (OUT/'figure_text_layout_audit.json').write_text(json.dumps(_layout_checks,ensure_ascii=False,indent=2),encoding='utf8')

# 11: a full-width causal time axis, feeding a compact temporal vote and decision.
f,a=canvas(10,5.1)
ax=plot_in(f,a,(.65,2.75,8.95,1.85))
x=np.arange(-71,1);y=.18*np.sin(x/3);y[-14:]+=np.linspace(0,4.8,14);y[-6:]=[2.1,3.4,3.9,2.3,4.1,4.8]
ax.axvspan(-71,-24,color=BLUE,alpha=.14)
ax.axvspan(-23,-1,color=GOLD,alpha=.15)
ax.plot(x,y,color=BLUE,lw=1.8)
ax.axhline(2.5,color=GOLD,ls=(0,(4,3)),lw=1.2)
ax.scatter(x[-6:],y[-6:],c=[TEAL if v>2.5 else '#B9C5CD' for v in y[-6:]],s=19,zorder=4)
ax.scatter(0,y[-1],color=GOLD,s=45,zorder=5)
ax.set(xlim=(-72,2),ylim=(-.55,6.5),xticks=[-71,-24,-6,0],xticklabels=[r'$t-71$',r'$t-24$',r'$t-6$',r'$t$'],yticks=[0,2.5,5])
ax.set_ylabel(r'站际残差 / $^\circ\mathrm{C}$',fontsize=12,fontfamily='SimSun')
ax.text(-48,5.55,'背景窗口 48条',fontsize=13,ha='center')
ax.text(-14.8,5.55,'近期隔离',fontsize=13,ha='center')
ax.text(-53,2.85,r'偏移阈值 $\theta_t$',fontsize=12,fontfamily='SimSun')
ax.annotate('当前观测',xy=(0,y[-1]),xytext=(-12,4.55),fontsize=11.5,ha='right',arrowprops=dict(arrowstyle='-',lw=.8,color=LINE))
# Thin brackets align the sample windows with their time positions.
a.plot([.7,.7,6.43,6.43],[2.35,2.5,2.5,2.35],color=LINE,lw=.9)
label(a,3.56,2.13,r'中位数 $b_t$ 与稳健尺度 $1.4826\,\mathrm{MAD}_t$',13)
arrow(a,(3.56,1.92),(3.56,1.67))
label(a,.25,1.25,'持续性判别',14,ha='left',weight='bold')
# Six measurements are a sequence, not another boxed stage.
for i,v in enumerate([0,1,1,0,1,1]):
    cx=2.55+i*.52
    a.add_patch(Circle((cx,1.25),.16,fc=TEAL if v else '#DAE1E5',ec='white',lw=.8))
    label(a,cx,.84,str(i+1),10)
a.plot([2.38,5.32],[.58,.58],color=LINE,lw=.8)
label(a,3.85,.32,'最近6条中至少4条同向越界',12)
arrow(a,(5.43,1.25),(6.04,1.25))
a.add_patch(Polygon([(6.06,1.25),(6.99,1.94),(7.92,1.25),(6.99,.56)],closed=True,fc=PALEGOLD,ec=LINE,lw=.9))
label(a,6.99,1.25,'当前点\n仍越界',13)
arrow(a,(7.94,1.25),(8.4,1.25))
label(a,9.08,1.49,'持续偏移',15,weight='bold')
label(a,9.08,.98,'候选与分数',12)
save(f,'残差持续性原理')

# 12: a robust distribution view. Median and MAD build a reference interval;
# the current observation is placed beyond it, visibly separate from history.
f,a=canvas(10,5.1)
label(a,.25,4.76,'历史残差窗口',15,ha='left',weight='bold')
label(a,9.72,4.76,'当前观测',15,ha='right',weight='bold')
# 24 past samples, two rows. The point under test is outside this group.
vals=np.array([-.9,.35,-.4,.1,.7,-.15,.6,-.55,.05,.45,-.3,.2,
               -.7,.5,-.05,.8,-.2,.3,-.6,.15,.95,-.35,.4,-.1])
for j,v in enumerate(vals):
    cx=.42+(j%12)*.35;cy=4.24-(j//12)*.32
    a.add_patch(Circle((cx,cy),.092,fc=BLUE,alpha=.5+.45*abs(v),ec='none'))
label(a,2.35,3.55,r'此前24条 · 中位数与 $\mathrm{MAD}$',12)
arrow(a,(4.6,4.08),(5.03,4.08))
label(a,6.57,4.26,r'$m_t=\mathrm{median}(r)$',15)
label(a,6.57,3.78,r'$s_t=1.4826\,\mathrm{MAD}$',15)
a.add_patch(Circle((9.2,4.05),.16,fc=GOLD,ec='none'))
label(a,9.2,3.58,r'$r_t$',15)
# A wide number line is the main graphic: no repeated process cards.
base,unit=4.65,.66
lo,hi=base-3.5*unit,base+3.5*unit
box(a,lo,1.58,hi-lo,1.16,'',PALETEAL)
a.plot([.38,9.65],[1.78,1.78],color=LINE,lw=1)
arrow(a,(9.5,1.78),(9.76,1.78))
a.plot([base,base],[1.58,2.88],color=TEAL,lw=1.4)
for endpoint in [lo,hi]:a.plot([endpoint,endpoint],[1.57,2.76],color=TEAL,lw=.9,ls='--')
# Distribution of historical residuals, vertically stacked to keep all 24 marks visible.
for j,v in enumerate(sorted(vals)):
    a.add_patch(Circle((base+v*unit,1.99+(j%4)*.16),.045,fc=BLUE,ec='none'))
label(a,base,3.04,r'局部中位数 $m_t$',13)
label(a,base,1.18,'局部参考区间',14)
label(a,lo,1.36,r'$m_t-h_t$',12)
label(a,hi,1.36,r'$m_t+h_t$',12)
# Current observation and its distance from the center.
current=8.73
a.add_patch(Circle((current,2.2),.13,fc=GOLD,ec='none'))
a.plot([current,current],[1.8,2.2],color=GOLD,lw=1.1)
a.annotate('',xy=(current,2.66),xytext=(base,2.66),arrowprops=dict(arrowstyle='<->',color=GOLD,lw=1.1))
label(a,7.05,2.96,r'$|r_t-m_t|>h_t$',16)
label(a,current,1.36,'局部异常',13)
# Single lower equation strip, deliberately different from the time-vote diagram.
a.plot([.25,9.75],[.85,.85],color='#CBD7D9',lw=.8)
label(a,.3,.4,'稳健阈值',13,ha='left')
label(a,3.4,.4,r'$h_t=\max(3.5^\circ\mathrm{C},\,5s_t)$',15)
label(a,7.92,.4,r'偏离分数 $\frac{|r_t-m_t|}{h_t}$',14)
save(f,'Hampel稳健筛查原理')

# 13: two truly visible accumulation branches, joined by a persistence criterion.
f,a=canvas(10,5.0)
panel(a,.05,1.05,2.5,3.86,'残差标准化',PALEBLUE)
label(a,1.3,3.92,r'本站 $-$ 邻站',15);label(a,1.3,3.31,r'$z_t=\frac{r_t-b_t}{s_t}$',15);label(a,1.3,2.77,r'$s_t=\max(0.75,1.4826\,\mathrm{MAD})$',9.8)
label(a,1.3,2.28,'正偏差 / 负偏差',12)
ax=plot_in(f,a,(.43,1.45,1.75,.65));zz=np.r_[np.zeros(5),np.ones(18)*1.1,-np.ones(18)*1.1];xx=np.arange(len(zz));ax.plot(xx,zz,color=BLUE,lw=1.4);ax.axhline(0,color=LINE,lw=.6);ax.set(xticks=[],yticks=[])
box(a,2.92,2.96,3.25,1.77,'',PALETEAL);label(a,4.54,4.35,r'正向累积 $C^+$',15,weight='bold');label(a,4.54,3.67,r'$\max(0, C^+_{t-1}+z_t-0.5)$',15)
box(a,2.92,1.05,3.25,1.67,'',PALEGOLD);label(a,4.54,2.35,r'负向累积 $C^-$',15,weight='bold');label(a,4.54,1.68,r'$\max(0, C^-_{t-1}-z_t-0.5)$',15)
arrow(a,(2.56,3.4),(2.9,3.83));arrow(a,(2.56,2.15),(2.9,1.89))
panel(a,6.53,1.05,3.42,3.86,'累积变化与联合判别',PALEPURPLE)
ax=plot_in(f,a,(6.95,2.86,2.62,1.12));pos=[];neg=[];cp=cn=0
for z in zz:
    cp=max(0,min(64,cp+z-.5));cn=max(0,min(64,cn-z-.5));pos.append(cp);neg.append(cn)
ax.plot(xx,pos,color=TEAL,lw=1.6,label='正向');ax.plot(xx,neg,color=GOLD,lw=1.6,label='负向');ax.axhline(8,color=LINE,lw=.9,ls='--');ax.set(xticks=[],yticks=[0,8])
a.plot([6.98,7.23],[4.18]*2,color=TEAL,lw=1.6);label(a,7.58,4.18,'正向',11)
a.plot([8.26,8.51],[4.18]*2,color=GOLD,lw=1.6);label(a,8.86,4.18,'负向',11)
label(a,8.24,2.42,r'累积量 $\geq 8$；$|\Delta_t|\geq 1.5^\circ\mathrm{C}$',12.5)
label(a,8.24,1.84,r'持续性分数 $\geq 0.75$',14)
label(a,8.24,1.35,'联合变化候选',15,weight='bold')
arrow(a,(6.19,3.85),(6.51,3.85));arrow(a,(6.19,1.86),(6.51,1.86))
box(a,.05,.08,9.9,.66,'输出：正负向累积分数与持续性支持的变化候选',PALEBLUE,15)
arrow(a,(8.24,1.03),(8.24,.76));save(f,'双向CUSUM原理')

# 14: compact sequence with local illustrations and a short, labelled feedback loop.
f,a=canvas(10,4.75)
panel(a,.05,1.2,3.0,3.45,'取证工具',PALEBLUE)
ax=plot_in(f,a,(.35,2.85,2.4,.95));xx=np.linspace(0,5,30);ax.plot(xx,np.sin(xx)*.25,color=BLUE,lw=1.5);ax.plot(xx,np.sin(xx)*.25-np.maximum(xx-2,0)*.2,color=TEAL,lw=1.5);ax.set(xticks=[],yticks=[])
label(a,1.55,2.57,'本站 · 邻站 · 事件趋势',13)
a.plot([.3,2.8],[2.28]*2,color='#B4C4CD',lw=.8)
for k in range(3):
    a.add_patch(Rectangle((.35+k*.32,1.54),.25,.47,fc='white',ec=LINE,lw=.7))
    a.plot([.4+k*.32,.55+k*.32],[1.82]*2,color=LINE,lw=.7)
label(a,1.5,1.85,'方法检索',13,ha='left');label(a,1.5,1.5,'来源与适用条件',11.8,ha='left')
panel(a,3.36,1.2,2.96,3.45,'DeepSeek研判',PALEPURPLE)
for y,num,title,sub in [(3.65,'1','选择工具','按事件问题获取资料'),(2.75,'2','综合证据','关联变化与邻站特征'),(1.85,'3','形成结论','支持依据与反证')]:
    a.add_patch(Circle((3.72,y),.17,fc='white',ec=PURPLE,lw=.9));label(a,3.72,y,num,11)
    label(a,4.02,y+.11,title,14,ha='left');label(a,4.02,y-.22,sub,11.7,ha='left')
panel(a,6.63,1.2,3.32,3.45,'证据校验',PALETEAL)
for y,key,t in [(3.65,'E','编号与原始工具结果'),(2.95,'#','字段、数值与单位'),(2.25,'R','结构化研判报告')]:
    box(a,6.88,y-.18,.35,.36,key,'white',11);label(a,7.4,y,t,12.2,ha='left')
label(a,8.29,1.53,'校验状态随报告保存',12)
arrow(a,(3.07,3.1),(3.34,3.1));arrow(a,(6.34,3.1),(6.61,3.1))
# Feedback stays in a narrow dedicated row, not across an empty central canvas.
a.plot([8.29,8.29,4.84],[1.18,.87,.87],color=GOLD,lw=1.1);arrow(a,(4.84,.87),(4.84,1.18))
label(a,6.58,.65,'字段反馈与引用修正',12)
box(a,.05,.04,3.0,.69,'事件与原值保持关联',PALEBLUE,13)
box(a,3.36,.04,6.59,.43,'校验完成 → 人工复核 → 保存结论',PALEGOLD,13)
save(f,'AI工具调查与校验回路')

# 15: a mini browser, different analytical motifs and storage cylinders express roles.
f,a=canvas(10,6.2)
# Browser interface strip.
box(a,.05,4.45,9.9,1.65,'','#F4F7FA')
a.add_patch(Rectangle((.05,5.6),9.9,.5,fc=PALEBLUE,ec=LINE,lw=.7))
for j in range(3):a.add_patch(Circle((.25+j*.17,5.85),.04,fc=LINE,ec='none'))
label(a,5,5.85,'交互层  React / TypeScript',14,weight='bold')
box(a,.24,4.65,2.0,.87,'事件队列\n筛选与定位',PALEBLUE,13)
ax=plot_in(f,a,(2.58,4.75,2.0,.64));x=np.linspace(0,6,25);ax.plot(x,np.sin(x),color=BLUE,lw=1.4);ax.plot(x,np.sin(x)-np.maximum(x-3,0),color=TEAL,lw=1.4);ax.set(xticks=[],yticks=[])
label(a,5.73,5.3,'观测对照 · AI报告',13);label(a,5.73,4.84,'原值回查与证据联动',12)
box(a,7.36,4.65,2.35,.87,'人工复核\n结论与后续核查',PALEGOLD,13)
arrow(a,(5,4.43),(5,4.14))
box(a,.05,3.62,9.9,.51,'服务接口  Python API   ·   事件编排 / 工具调度 / 版本校验',PALEPURPLE,14)
# Model service: several inputs merging into a single event, rather than three equal cards.
box(a,.05,1.52,4.8,1.77,'',PALEBLUE);label(a,.23,3.0,'质量分析服务',14,ha='left',weight='bold')
for y,t,c in [(2.63,'物理与时空规则',PALETEAL),(2.21,'随机森林评分',PALEPURPLE),(1.79,'持续性 / Hampel / CUSUM',PALEGOLD)]:
    box(a,.23,y-.19,2.62,.38,t,c,11.4);arrow(a,(2.88,y),(3.34,2.1))
a.add_patch(Polygon([(3.38,2.1),(3.99,2.65),(4.6,2.1),(3.99,1.57)],closed=True,fc='white',ec=LINE,lw=.9));label(a,3.99,2.1,'事件\n候选',12)
# AI service: tool spokes around a central reasoning node.
box(a,5.16,1.52,4.79,1.77,'',PALETEAL);label(a,5.34,3.0,'AI研判服务',14,ha='left',weight='bold')
box(a,5.34,2.3,1.12,.36,'观测工具','white',11);box(a,5.34,1.71,1.12,.36,'方法检索','white',11)
a.add_patch(Ellipse((7.6,2.18),1.65,.89,fc=PALEPURPLE,ec=PURPLE,lw=.9));label(a,7.6,2.18,'DeepSeek',13)
arrow(a,(6.49,2.48),(6.75,2.32));arrow(a,(6.49,1.89),(6.75,2.03));arrow(a,(8.45,2.18),(8.71,2.18))
box(a,8.74,1.72,1.02,.93,'引用\n校验','white',12)
for x in [2.45,7.55]:arrow(a,(x,3.6),(x,3.32));arrow(a,(x,1.5),(x,1.23))
# One provenance spine and heterogeneous persisted artifacts.
label(a,5,1.06,'数据关联  row_id / event_id / 数据指纹 / revision',12)
def cylinder(x,w,t,c):
    a.add_patch(Rectangle((x,.17),w,.48,fc=c,ec=LINE,lw=.8))
    a.add_patch(Ellipse((x+w/2,.17),w,.18,fc=c,ec=LINE,lw=.8))
    a.add_patch(Ellipse((x+w/2,.65),w,.18,fc=c,ec=LINE,lw=.8));label(a,x+w/2,.39,t,12)
for x,w,t,c in [(.2,2.1,'原始观测',PALEBLUE),(2.7,2.1,'算法与事件',PALETEAL),(5.2,2.1,'AI报告与证据',PALEPURPLE),(7.7,2.1,'复核与修订',PALEGOLD)]:cylinder(x,w,t,c)
save(f,'新版系统层级架构')

# Actual UI crops; no data labels are altered.
for source,name,bounds in [
    ('weatherqc-algorithms.png','系统_算法证据.png',(441,298,1094,860)),
    ('weatherqc-review.png','系统_保存回执.png',(440,998,1578,1619)),
    ('visual-stats-space.png','系统_时空分析.png',(211,359,1578,1200)),
    ('visual-stats-features.png','系统_特征分析.png',(211,359,1578,1384)),
    ('visual-stations.png','系统_站点对比.png',(211,360,1578,1320)),
]:Image.open(ROOT/'output/playwright'/source).crop(bounds).save(OUT/name)
