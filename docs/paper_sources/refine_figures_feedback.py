from pathlib import Path
import math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch, FancyArrowPatch, Polygon
from matplotlib import font_manager
B=Path(__file__).parent
O=B/'算法配图_模板修订_20261029'
for n in ['Regular','SemiBold']:font_manager.fontManager.addfont(str(B/'图形字体'/f'NotoSansSC-{n}.ttf'))
plt.rcParams.update({'font.family':'Noto Sans SC','font.size':16,'mathtext.fontset':'stix','svg.fonttype':'path'})
INK='#283C4B';EDGE='#607788';BLUE='#6E9AB9';TEAL='#318D8B';GOLD='#C89550';PURPLE='#9B83AD'
def canvas(w,h):
 f,a=plt.subplots(figsize=(w,h));a.set(xlim=(0,w),ylim=(0,h));a.axis('off');return f,a
def txt(a,x,y,t,s=17,c=INK,**kw):a.text(x,y,t,fontsize=s,color=c,ha=kw.pop('ha','center'),va='center',**kw)
def arrow(a,p,q,c=EDGE,lw=1.3):a.add_patch(FancyArrowPatch(p,q,arrowstyle='-|>',mutation_scale=12,lw=lw,color=c,zorder=1))
def line(a,p,q,c=EDGE,lw=1.2,**kw):a.plot([p[0],q[0]],[p[1],q[1]],color=c,lw=lw,**kw)
def box(a,x,y,w,h,t,fc='#F4F7F9',fs=16,ec='#B3C2CB'):
 a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=.10',fc=fc,ec=ec,lw=.9));txt(a,x+w/2,y+h/2,t,fs)
def save(f,n,folder=O):
 p=folder/(n+'.png');f.savefig(p,dpi=280,bbox_inches='tight',pad_inches=.1);f.savefig(folder/(n+'.svg'),bbox_inches='tight',pad_inches=.1);plt.close(f);return p

def station_figure(folder):
 import csv
 rows={}
 with (B.parent/'data/v94_2026_four_station/observations.csv').open(encoding='utf-8-sig') as fh:
  for r in csv.DictReader(fh):
   rows.setdefault(r['station_id'],r)
   if len(rows)==4:break
 f,a=plt.subplots(figsize=(11,4.5))
 ids=['METAR_ZBAA','CHI0000ZBAD','CHI0000ZBTJ','CHI0000ZBSJ'];names=['北京首都','北京大兴','天津滨海','石家庄正定']
 p={s:(float(rows[s]['longitude']),float(rows[s]['latitude'])) for s in ids}
 for i,s in enumerate(ids[:3]):
  for t in ids[i+1:3]:line(a,p[s],p[t],c='#83B9BA',lw=1.7)
 for s,n,c,off in zip(ids,names,[BLUE,TEAL,PURPLE,GOLD],[(8,14),(-12,-25),(10,-3),(-5,15)]):
  a.scatter(*p[s],s=95,c=c,edgecolors='white',linewidth=1.2,zorder=4)
  a.annotate(n,p[s],xytext=off,textcoords='offset points',ha='right' if s==ids[1] else 'left',fontsize=17,color=INK)
 a.set(xlim=(114.3,118.2),ylim=(37.9,40.7),xticks=[115,116,117,118],yticks=[38,39,40])
 a.set_xticklabels(['115°E','116°E','117°E','118°E']);a.set_yticklabels(['38°N','39°N','40°N'])
 a.tick_params(labelsize=12,length=3,colors='#71818D')
 for spine in ['top','right']:a.spines[spine].set_visible(False)
 for spine in ['bottom','left']:a.spines[spine].set_color('#C7D1D8')
 return save(f,'图2_四站空间关系',folder)

def context_figure(folder):
 f,a=canvas(13,3.2)
 for x,t in [(2.1,'时间历史'),(6.5,'空间参照'),(10.9,'报告台阶')]:txt(a,x,2.85,t,21)
 xx=np.linspace(.5,3.7,8);yy=np.array([.65,.9,.82,1.22,1.55,1.72,1.8,2.02])
 a.plot(xx,yy,'o-',c=BLUE,lw=2,ms=5)
 line(a,(.5,.4),(3.7,.4),c='#D3DEE4')
 pts=[(5.2,.9),(6.5,2),(7.8,.9)]
 for i in range(3):line(a,pts[i],pts[(i+1)%3],c='#9AC3C2',lw=2)
 for i,(x,y) in enumerate(pts):a.add_patch(Circle((x,y),.14,fc=TEAL if i==0 else '#8BB7BA',ec='white',lw=1.3,zorder=4))
 for (x,y),t in zip(pts,['本站','邻站 A','邻站 B']):txt(a,x,y-.34,t,14)
 a.step(np.linspace(9.3,12.5,7),[.65,.65,.65,1.22,1.22,1.92,1.92],where='post',c=GOLD,lw=2.2)
 a.scatter(np.linspace(9.3,12.5,7),[.65,.65,.65,1.22,1.22,1.92,1.92],c=GOLD,s=18)
 return save(f,'图3_证据上下文',folder)

def tree(a,cx,root=4.75,variant=0):
 pts=[(cx,root),(cx-.92,root-.92),(cx+.92,root-.92),(cx-1.6,root-1.9),(cx-.3,root-1.9),(cx+.4,root-1.9),(cx+1.6,root-1.9)]
 if variant==1:pts[3]=(cx-1.6,root-2.15);pts[4]=(cx-.3,root-2.15)
 r=.18
 for i,j in [(0,1),(0,2),(1,3),(1,4),(2,5),(2,6)]:
  p=np.array(pts[i]);q=np.array(pts[j]);v=(q-p)/np.linalg.norm(q-p);line(a,p+r*v,q-r*v,lw=1.5)
 for i,p in enumerate(pts):a.add_patch(Circle(p,r,fc='#E0ECF3' if i<3 else ['#95B6CC','#90B9AC','#B7ADC8'][variant],ec=EDGE,lw=1,zorder=4))

def boosting():
 f,a=canvas(14,7.4)
 for cx,m,k in [(2.4,'1',0),(7,'2',1),(11.6,'M',2)]:
  txt(a,cx,6.95,'第 '+m+' 轮',19)
  txt(a,cx,5.98,rf'$-\nabla_F\,\mathcal{{L}}(y,F_{{{int(m)-1 if m.isdigit() else "M-1"}}}(x))$',20)
  arrow(a,(cx,5.55),(cx,5.05));tree(a,cx,variant=k)
  txt(a,cx,2.05,rf'$h_{{{m}}}(x)$',22)
 for x,X in [(3.75,5.65),(8.35,10.25)]:arrow(a,(x,6.95),(X,6.95))
 txt(a,9.3,4.7,r'$\cdots$',24)
 txt(a,7,.72,r'$F_M(x)=F_0(x)+\eta\sum_{m=1}^{M}h_m(x)$',26)
 save(f,'梯度提升树')

def extra():
 # Show the random cut mechanism, avoiding a second copy of the forest overview.
 f,a=plt.subplots(1,4,figsize=(13,3.7),gridspec_kw={'width_ratios':[1,1,1,1.15]})
 rng=np.random.default_rng(27);x=rng.uniform(.05,.95,36);y=rng.uniform(.05,.95,36);lab=(x+.45*y>.74).astype(int)
 cuts=[.30,.57,.78];quality=[]
 for j,cut in enumerate(cuts):
  ax=a[j]
  xx=x if j==0 else (np.clip(.20+.6*lab+rng.normal(0,.14,len(x)),.04,.96) if j==1 else y)
  ax.axvspan(0,cut,color='#EFF5F8');ax.axvspan(cut,1,color='#F5F1E9')
  for cl,c in [(0,BLUE),(1,GOLD)]:ax.scatter(xx[lab==cl],y[lab==cl],s=28,c=c,ec='white',lw=.4)
  ax.axvline(cut,c=TEAL,lw=1.6,ls=(0,(4,3)))
  ax.set(xlim=(0,1),ylim=(0,1),xticks=[],yticks=[])
  ax.set_title(rf'$\theta_{j+1}$',fontsize=22,pad=13)
  ax.set_xlabel(rf'$x_{{j_{j+1}}}$',fontsize=20)
  for sp in ax.spines.values():sp.set_color('#CFD9DF')
  g=0
  for mask in [xx<=cut,xx>cut]:
   p=lab[mask].mean();g+=mask.sum()/len(x)*2*p*(1-p)
  quality.append(.5-g)
 a[3].barh([2,1,0],quality,color=[BLUE,TEAL,BLUE],height=.5)
 a[3].set_yticks([2,1,0],[r'$\theta_1$',r'$\theta_2$',r'$\theta_3$'],fontsize=19)
 a[3].set_xticks([]);a[3].set_xlabel('划分增益',fontsize=17)
 a[3].text(quality[1]+.008,1,'选取',va='center',fontsize=15,color=TEAL)
 a[3].set_xlim(0,max(quality)*1.5)
 for sp in a[3].spines.values():sp.set_visible(False)
 f.subplots_adjust(wspace=.3,bottom=.20,top=.85)
 save(f,'极端随机树')

def support():
 f,axes=plt.subplots(1,4,figsize=(12,3.6))
 titles=['邻站一致性','资料时效','邻站覆盖','历史持续性']
 x=np.linspace(0,1,50)
 for ax,t in zip(axes,titles):
  ax.set_title(t,fontsize=18,pad=12);ax.spines[['top','right']].set_visible(False);ax.spines[['bottom','left']].set_color('#BAC9D2');ax.tick_params(labelsize=11)
 axes[0].plot(x*8,1-x,color=BLUE,lw=2);axes[0].set(xlabel='温差 / ℃',xticks=[0,4,8],yticks=[0,1])
 axes[1].plot(x*180,np.exp(-x*2),color=TEAL,lw=2);axes[1].set(xlabel='时龄与延迟 / min',xticks=[0,90,180],yticks=[0,1])
 axes[2].plot([0,1,2,3],[0,.5,1,1],'o-',color=GOLD,lw=2);axes[2].set(xlabel='有效邻站数',xticks=[0,1,2,3],yticks=[0,.5,1])
 axes[3].plot([0,3,6],[.6,1,1],color=PURPLE,lw=2);axes[3].set(xlabel='连续时长 / h',xticks=[0,3,6],yticks=[.6,1])
 for ax in axes:ax.xaxis.label.set_fontsize(14)
 f.subplots_adjust(wspace=.55,bottom=.32,top=.8)
 save(f,'时空支持')

def faults():
 f,axes=plt.subplots(1,2,figsize=(12,4.2));x=np.arange(13)
 ax=axes[0];ref=24+2.4*np.sin(x/3);obs=ref.copy();obs[3:11]=ref[3]
 ax.axvspan(3,10,color='#EAF1F5');ax.plot(x,ref,c=BLUE,lw=2,label='邻站变化');ax.plot(x,obs,c=GOLD,lw=2,label='本站读数')
 ax.set(xlabel='时间',ylabel='气温',xticks=[],yticks=[]);ax.set_title('卡死',fontsize=21);ax.legend(frameon=False,fontsize=14,loc='lower left')
 ax=axes[1];r=.28*x+np.array([.1,-.1,.1,.15,-.08,.02,-.1,.1,.1,-.1,.06,-.05,.08]);ax.plot(x,r,'o',c=BLUE,ms=5,label='邻站残差');ax.plot(x,np.polyval(np.polyfit(x,r,1),x),c=GOLD,lw=2,label='变化趋势')
 ax.set(xlabel='时间',ylabel='温度残差',xticks=[],yticks=[]);ax.set_title('缓慢漂移',fontsize=21);ax.legend(frameon=False,fontsize=14,loc='upper left')
 for ax in axes:ax.spines[['top','right']].set_visible(False);ax.spines[['bottom','left']].set_color('#BAC9D2');ax.xaxis.label.set_fontsize(16);ax.yaxis.label.set_fontsize(16)
 f.subplots_adjust(wspace=.3,bottom=.2,top=.83);save(f,'精度感知分型')

def gate():
 f,a=canvas(13,5.6)
 box(a,.15,2.4,2.1,.8,'当前观测',fs=18)
 # Explicit two paths: hard constraints first, then evidence-aware screening.
 pts=np.array([[3.8,3.65],[5,2.8],[3.8,1.95],[2.6,2.8]])
 a.add_patch(Polygon(pts,fc='#EFF4F7',ec='#A2B6C2',lw=1));txt(a,3.8,2.8,'硬约束触发',17)
 arrow(a,(2.28,2.8),(2.57,2.8))
 arrow(a,(3.8,3.68),(3.8,4.8));txt(a,4.04,4.17,'是',14);box(a,5.3,4.4,2.8,.8,'硬约束异常',fc='#FAEDEE',fs=18)
 line(a,(3.8,4.8),(5.15,4.8));arrow(a,(5.1,4.8),(5.27,4.8))
 arrow(a,(5.03,2.8),(6,2.8));txt(a,5.48,3.1,'否',14)
 box(a,6.05,2.2,3.1,1.2,'模型风险 + 分层阈值\n卡死 / 漂移证据',fs=17)
 arrow(a,(9.2,2.8),(10,2.8))
 for yy,t,c in [(3.65,'疑似需复核','#FAF0DF'),(2.4,'极端候选待核验','#F0EBF5'),(1.15,'常规保留','#EAF3F1')]:
  box(a,10.15,yy,2.7,.75,t,c,fs=16)
 line(a,(10,1.52),(10,4.02),c='#A8B7C0')
 for y in [4.02,2.77,1.52]:arrow(a,(10,y),(10.12,y))
 save(f,'证据门控')

def queue():
 f,a=canvas(13,4.9)
 txt(a,2.1,4.55,'两路当日排序',20);txt(a,6.6,4.55,'联合优先级',20);txt(a,11.2,4.55,'每日复核队列',20)
 colors=[BLUE,TEAL,PURPLE,GOLD];order=[0,2,1,3]
 for j,x in enumerate([.6,2.5]):
  for i in range(4):
   box(a,x,3.45-i*.7,1.45,.48,chr(65+(i if j==0 else order[i])),fc=['#E7F0F6','#E7F2EE','#F0EAF4','#F6EEDD'][i if j==0 else order[i]],fs=16)
 txt(a,1.32,.65,'时序风险',14);txt(a,3.22,.65,'ExtraTrees',14)
 arrow(a,(4.15,2.65),(5.05,2.65))
 txt(a,6.6,3.6,r'$\max(r_1,r_2)$',24)
 for i,n in enumerate(['A','B','C','D']):
  a.barh(2.85-i*.52,[1,.75,.75,.25][i],left=5.6,color=[BLUE,TEAL,PURPLE,GOLD][i],height=.3);txt(a,5.36,2.85-i*.52,n,16);txt(a,7.15,2.85-i*.52,str(i+1),14)
 arrow(a,(7.9,2.65),(9.3,2.65))
 for i,n in enumerate(['A','B','C']):box(a,9.7,3.2-i*.8,2.7,.58,n,fc=['#E7F0F6','#E7F2EE','#F0EAF4'][i],fs=18)
 txt(a,11.05,.65,'每日 ≤ 3 条 · 每站 ≤ 1 条',14)
 save(f,'复核排序')

if __name__=='__main__':
 for fun in [boosting,extra,support,faults,gate,queue]:fun()
 print('Six differentiated model figures saved')
