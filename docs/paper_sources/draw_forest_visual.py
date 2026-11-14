from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Circle
import numpy as np
import sys
extra='--extra' in sys.argv
B=Path(__file__).parent/'算法配图_模板修订_20261029'
from matplotlib import font_manager
font_manager.fontManager.addfont(str(Path(__file__).parent/'图形字体'/'NotoSansSC-Regular.ttf'))
plt.rcParams.update({'font.family':'Noto Sans SC','font.size':12,'svg.fonttype':'path','mathtext.fontset':'stix'})
edge='#506578';blue='#6E9AB9';green='#83ADA2';gold='#DBB77E'
f,a=plt.subplots(figsize=(14,10.5));a.set(xlim=(-.2,14.3),ylim=(-.5,10));a.axis('off')
def arrow(x,y,X,Y):a.annotate('',xy=(X,Y),xytext=(x,y),arrowprops={'arrowstyle':'-|>','lw':1.15,'color':edge,'mutation_scale':11})
def mat(x,y,ids,cell=.22):
 for i,row in enumerate(ids):
  for j in range(6):
   c=['#D7E5EE','#A8C7D9','#709EBC','#E7EFD9','#B9CDA2'][(row*3+j)%5]
   a.add_patch(Rectangle((x+j*cell,y-i*cell),cell-.015,cell-.015,fc=c,ec='white',lw=.25))
mat(6.3,9.65,list(range(6)))
a.text(7,9.98,'训练样本',ha='center',color=edge,fontsize=12)
for x,ids,label in [(2.3,[1,4,4,2,0,1],'1'),(7,[0,3,5,3,1,5],'2'),(11.7,[5,1,1,4,0,4],'B')]:
 arrow(7,8.34,x,7.91);mat(x-.66,7.65,list(range(6)) if extra else ids)
 if extra:
  for j in ([0,2] if label=='1' else [1,4] if label=='2' else [3,5]):
   a.add_patch(Rectangle((x-.66+j*.22,6.53),.215,1.34,fc='none',ec='#C28E4D',lw=1.5))
 a.text(x,6.32,f'节点候选特征 {label}' if extra else f'子样本 {label}',ha='center',color=edge,fontsize=11)
 arrow(x,6.08,x,5.72)
def tree(cx,variant):
 # Explicit different topologies rather than repeating a tree icon.
 pts=[(0,5.42),(-1.12,4.65),(1.12,4.65),(-1.8,3.85),(-.55,3.85),(.62,3.85),(1.8,3.85),(-.97,3.12),(-.13,3.12),(1.4,3.12),(2.2,3.12)]
 if variant==1:pts[1]=(-1,4.55);pts[3]=(-1.65,3.65);pts[4]=(-.4,3.65)
 links=[(0,1),(0,2),(1,3),(1,4),(2,5),(2,6),(4,7),(4,8)]
 internals={0,1,2,4}
 if variant==2:links += [(6,9),(6,10)];internals.add(6)
 for i,j in links:
  p,q=pts[i],pts[j];a.plot([cx+p[0],cx+q[0]],[p[1],q[1]],c=edge,lw=1.2,zorder=1)
 active=set(i for e in links for i in e)
 for i in active:
  xx,yy=pts[i];xx+=cx
  if i in internals:
   a.add_patch(Circle((xx,yy),.15,fc='#D7E5EE',ec=edge,lw=1,zorder=3))
  else:
   probs=np.random.default_rng(variant*50+i).dirichlet([3,1,1,.6,.6]);left=xx-.25
   for p,c in zip(probs,[blue,green,gold,'#BBAACA','#D99FA1']):
    a.add_patch(Rectangle((left,yy-.12),p*.5,.24,fc=c,ec='white',lw=.3,zorder=3));left+=p*.5
 a.text(cx+.24,5.45,r'$x_j\leq\theta_{\mathrm{rand}}$' if extra else r'$x_j\leq\theta$',va='center',fontsize=11,color=edge)
 a.text(cx-.56,4.99,'≤',fontsize=9,color=edge);a.text(cx+.58,4.99,'>',fontsize=9,color=edge)
for i,cx in enumerate([2.3,7,11.7]):tree(cx,i)
a.text(9.45,4.25,r'$\cdots$',fontsize=25,color=edge,ha='center')
for cx,k in [(2.3,'1'),(7,'2'),(11.7,'B')]:
 arrow(cx,2.85,cx,2.45)
 vals=[.62,.12,.16,.06,.04] if k=='1' else ([.48,.18,.12,.14,.08] if k=='2' else [.58,.1,.2,.08,.04])
 for j,v in enumerate(vals):a.add_patch(Rectangle((cx-.65+j*.27,1.9),.2,v*.65,fc=[blue,green,gold,'#BBAACA','#D99FA1'][j],ec='none'))
 a.text(cx,1.67,rf'$p_{{{k}}}(c\mid x)$',ha='center',fontsize=12,color=edge)
 arrow(cx,1.42,7,1.02)
a.text(7,.2,r'$\overline{p}(c\mid \mathbf{x})\;=\;\frac{1}{B}\,\sum_{b=1}^{B}\,p_b(c\mid \mathbf{x})$',ha='center',va='center',fontsize=21,color='#283C4B')
name='极端随机树' if extra else '随机森林'
f.savefig(B/(name+'.png'),dpi=280,bbox_inches='tight',pad_inches=.1)
f.savefig(B/(name+'.svg'),bbox_inches='tight',pad_inches=.1)
print('forest visual updated')
