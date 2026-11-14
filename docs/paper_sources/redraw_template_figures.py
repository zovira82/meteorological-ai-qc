from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon, FancyBboxPatch
import numpy as np
B=Path(__file__).parent
O=B/'算法配图_模板修订_20261029';O.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'Noto Sans SC','font.size':12,'svg.fonttype':'path','mathtext.fontset':'stix'})
C=['#DFEAF4','#F5E3D5','#F7EDC6','#E3EDDB','#E8E1F0'];INK='#30383F';EDGE='#62717C'
def canvas(w=14,h=8):
 f,a=plt.subplots(figsize=(w,h));a.set(xlim=(0,w),ylim=(0,h));a.axis('off');return f,a
def rect(a,x,y,w,h,t='',c='white',fs=12,lw=.9):
 a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=0.09',facecolor=c,edgecolor='#8796A0',lw=min(lw,.95)));
 if t:a.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=fs,color=INK,linespacing=1.6)
def group(a,x,y,w,h,t,c):
 a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=0.12',facecolor=c,edgecolor='#80909C',lw=.95,linestyle=(0,(5,3))));a.text(x+.18,y+h-.27,t,va='center',fontsize=13,color=INK,fontweight='bold')
def arr(a,x,y,X,Y,dash=False):a.annotate('',xy=(X,Y),xytext=(x,y),arrowprops=dict(arrowstyle='-|>',color=EDGE,lw=1.1,linestyle='--' if dash else '-',mutation_scale=10))
def save(f,n):
 f.savefig(O/(n+'.png'),dpi=280,bbox_inches='tight',pad_inches=.08)
 f.savefig(O/(n+'.svg'),bbox_inches='tight',pad_inches=.08);plt.close(f)
def tree(a,x,y,s=1,variant=0):
 nodes=[(0,0),(-.55,-.55),(.55,-.55),(-.85,-1.12),(-.25,-1.12),(.3,-1.12),(.9,-1.12)]
 if variant: nodes[3]=(-.95,-1.3);nodes[4]=(-.25,-1.3)
 for i,j in [(0,1),(0,2),(1,3),(1,4),(2,5),(2,6)]:a.plot([x+nodes[i][0]*s,x+nodes[j][0]*s],[y+nodes[i][1]*s,y+nodes[j][1]*s],c=EDGE,lw=1)
 for i,(xx,yy) in enumerate(nodes):
  if i<3:rect(a,x+xx*s-.14,y+yy*s-.11,.28,.22,c=C[0 if variant==0 else 3])
  else:a.add_patch(Circle((x+xx*s,y+yy*s),.095,color='#8CACC2' if variant==0 else '#91AB88'))
def matrix(a,x,y,rows=6,cols=5,seed=3):
 rng=np.random.default_rng(seed)
 for i in range(rows):
  for j in range(cols):rect(a,x+j*.22,y-i*.22,.21,.21,c=C[int(rng.integers(0,4))],lw=.35)

# Five horizontal layers patterned after reference slide 6; computation is expanded.
f,a=canvas(14,11.8)
rows=[(9.8,1.55,'数据接入',C[0]),(7.85,1.55,'数据处理',C[1]),(3.95,3.5,'质量计算',C[2]),(2.05,1.5,'交互复核',C[3]),(.2,1.45,'结果保存',C[4])]
for y,h,t,c in rows:
 rect(a,.15,y,1.4,h,t,c,14,1.2);rect(a,1.8,y,12,h,c=c,lw=1.2)
for x,t in [(2.1,'用户上传\n规范 CSV'),(6.05,'历史示例\n质检结果快照'),(10,'四站资料\n观测与事件账本')]:rect(a,x,10.15,3.45,.85,t,fs=13)
for x,t in [(2.1,'字段与数值检查'),(5,'UTC 时间统一'),(7.9,'单位与缺测规范'),(10.8,'记录 ID 关联')]:rect(a,x,8.3,2.55,.65,t,fs=11)
for x in [3.8,7.8,11.8]:arr(a,x,9.75,x,9.42)
for x,t in [(2.1,'主质检推理'),(6.05,'时空证据与分型'),(10,'四站候选排序')]:group(a,x,4.25,3.45,2.85,t,'#FFFCF1')
for x,t1,t2,t3 in [(2.35,'时序 / 邻站 / 要素特征','缺测处理 + 随机森林','风险分数与疑似类型'),(6.3,'邻站一致性与资料时效','报告精度与残差趋势','QX-01 门控 + QX-02 分型'),(10.25,'历史窗口与邻站特征','梯度提升 / ExtraTrees','候选分数与联合排序')]:
 for y,t in [(6.05,t1),(5.3,t2),(4.55,t3)]:rect(a,x,y,2.95,.48,t,fs=10)
 for y in [6,5.25]:arr(a,x+1.47,y,x+1.47,y-.2)
for x in [3.8,7.8,11.8]:arr(a,x,7.8,x,7.48)
for x,t in [(2.1,'质检与多维分析\n筛选 / 曲线 / 统计图'),(6.05,'异常复核\n原值 / 邻站证据 / 人工结论'),(10,'四站空间工作台\n站点对比 / 每日复核队列')]:rect(a,x,2.37,3.45,.85,t,fs=11)
for x in [3.8,7.8,11.8]:arr(a,x,3.9,x,3.58)
for x,t in [(2.1,'逐条结果 CSV'),(5,'HTML 分析报告'),(7.9,'JSON / SQLite 回执'),(10.8,'数据与模型版本')]:rect(a,x,.64,2.55,.6,t,fs=10)
for x in [3.8,7.8,11.8]:arr(a,x,2,x,1.68)
save(f,'系统层级架构')

# Parallel ensemble diagrams: dataset matrices, distinct trees, class vectors.
for extra,name in [(False,'随机森林'),(True,'极端随机树')]:
 f,a=canvas(14,7.6)
 group(a,.15,.4,2.2,6.8,'训练输入',C[0]);matrix(a,.7,5.65,8,5)
 a.text(1.25,3.5,'样本 × 特征',ha='center',fontsize=11)
 rect(a,.45,1.8,1.6,.9,'正常 / 故障\n训练标签',fs=11)
 group(a,2.8,.4,3.05,6.8,'随机化过程',C[1])
 group(a,6.3,.4,3.1,6.8,'决策树集成',C[3])
 group(a,9.85,.4,3.95,6.8,'概率汇总',C[4])
 for i,y in enumerate([5.5,3.65,1.8]):
  arr(a,2.4,y,2.76,y)
  rect(a,3.05,y-.43,2.55,.85,('随机特征子集\n随机候选切分点' if extra else f'有放回采样 {i+1 if i<2 else "B"}\n节点随机选取特征'),fs=10)
  arr(a,5.9,y,6.26,y);tree(a,7.85,y+.5,.78,i%2)
  arr(a,9.43,y,9.8,y)
  for j in range(5):rect(a,10.13+j*.47,y-.17,.36,.34,c=C[(i+j)%5],lw=.5)
  a.text(12.7,y,f'$p_{i+1 if i<2 else "B"}(c|x)$',fontsize=12,va='center')
 a.plot([13.45,13.6,13.6,13.45],[5.7,5.7,1.6,1.6],c=EDGE,lw=1)
 a.text(11.8,.9,'各树类别概率取平均',ha='center',fontsize=11)
 save(f,name)

f,a=canvas(14,5.3)
for x,t,c in [(0.2,'初始化',C[0]),(3.15,'第 1 轮更新',C[1]),(6.85,'第 2 轮更新',C[2]),(10.55,'第 M 轮更新',C[3])]:group(a,x,.45,2.7 if x<1 else 3.25,4.4,t,c)
rect(a,.5,2.1,2.1,.8,'初始预测 $F_0(x)$',fs=12)
for x,m in [(3.15,'1'),(6.85,'2'),(10.55,'M')]:
 rect(a,x+.25,3.45,2.75,.6,'损失梯度 / 分箱特征',fs=10)
 tree(a,x+1.6,3.1,.65)
 rect(a,x+.5,1,2.25,.55,f'累积预测 $F_{m}(x)$',fs=11)
 arr(a,x+1.6,2.15,x+1.6,1.62)
for x in [2.95,6.45,10.15]:arr(a,x,2.5,x+.65,2.5)
save(f,'梯度提升树')

# Evidence as grouped factors, with compact formula strip (reference slides 5,11).
f,a=canvas(14,6.2)
items=[('邻站一致性','本站与邻站温差','时效加权平均',C[0]),('资料时效','观测时龄与到达延迟','指数衰减权重',C[1]),('邻站覆盖','有效邻站数量','单站覆盖系数 0.5',C[2]),('历史持续性','过去 48 小时观测','连续时长修正',C[3])]
for i,(t,s,u,c) in enumerate(items):
 x=.2+i*3.5;group(a,x,2.4,3.2,3.1,t,c)
 rect(a,x+.25,3.95,2.7,.65,s,fs=11);rect(a,x+.25,2.85,2.7,.65,u,fs=11);arr(a,x+1.6,3.88,x+1.6,3.57)
 arr(a,x+1.6,2.35,x+1.6,1.85)
rect(a,.2,.65,13.7,1.15,r'$S=A\,F\,C\left[0.6+0.4\min\left(1,\frac{H}{3}\right)\right]$',C[4],18)
save(f,'时空支持')

f,a=canvas(14,6.3)
for y,t,c in [(3.45,'卡死检测',C[0]),(.35,'漂移检测',C[1])]:
 group(a,.2,y,13.6,2.7,t,c)
 vals=['历史精度估计','连续同值时长','邻站与露点变化','卡死评分'] if y>2 else ['构建邻站残差','12 小时趋势拟合','一致性与历史偏移','漂移评分']
 for i,v in enumerate(vals):
  x=.55+i*3.35;rect(a,x,y+.7,2.65,.85,v,fs=12)
  if i<3:arr(a,x+2.7,y+1.12,x+3.3,y+1.12)
save(f,'精度感知分型')

f,a=canvas(14,6.1)
group(a,.2,.4,3.1,5.3,'输入证据',C[0])
for y,t in [(4.45,'物理与要素约束'),(3.25,'模型风险分数'),(2.05,'时空支持指数'),(.85,'卡死 / 漂移评分')]:rect(a,.45,y,2.6,.65,t,fs=11)
group(a,3.9,.4,5.6,5.3,'判别与合成',C[1]);rect(a,4.3,4.45,4.8,.65,'硬约束优先判别',fs=12)
rect(a,4.3,3.1,2.1,.7,'普通阈值',fs=11);rect(a,6.9,3.1,2.2,.7,'候选保护阈值',fs=11)
rect(a,4.3,1.05,4.8,.8,'门控结果 ∪ 独立分型标记',fs=12)
for x in [5.35,8]:arr(a,x,3.02,x,1.95)
group(a,10.1,.4,3.7,5.3,'逐条状态',C[3])
for y,t in [(4.45,'硬约束异常'),(3.25,'疑似需复核'),(2.05,'极端候选待核验'),(.85,'常规保留')]:rect(a,10.4,y,3.1,.65,t,fs=11)
arr(a,3.35,3,3.85,3);arr(a,9.55,3,10.05,3)
save(f,'证据门控')

f,a=canvas(14,5.1)
group(a,.2,.45,3.3,4.1,'双路评分',C[0]);rect(a,.5,2.9,2.7,.8,'时序融合风险',fs=12);rect(a,.5,1.25,2.7,.8,'ExtraTrees 分数',fs=12)
group(a,4,.45,4.7,4.1,'同一 UTC 日内排序',C[1]);rect(a,4.3,2.9,4.1,.8,'分别转换为当日百分位',fs=12);rect(a,4.3,1.25,4.1,.8,'联合优先级 = 两者较大值',fs=11);arr(a,6.35,2.85,6.35,2.1)
group(a,9.2,.45,4.6,4.1,'复核任务生成',C[3]);
for y,t in [(3.2,'按联合优先级降序'),(2.2,'每日最多 3 条'),(1.2,'每站每日最多 1 条')]:rect(a,9.55,y,3.9,.65,t,fs=11)
arr(a,3.55,2.5,3.95,2.5);arr(a,8.75,2.5,9.15,2.5)
save(f,'复核排序')
print('8 redesigned figures saved',O)
