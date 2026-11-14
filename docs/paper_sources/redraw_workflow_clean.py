from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon

B=Path(__file__).parent
out=B/'配图_处理流程修订_20261029'
out.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':['Times New Roman','SimSun'],'svg.fonttype':'path'})
fig,ax=plt.subplots(figsize=(14,14*261/1775))
fig.subplots_adjust(0,0,1,1)
ax.set(xlim=(0,14),ylim=(0,2.06));ax.axis('off')
ink='#324C5B'; blue='#6C98B4';teal='#398E91';gray='#B5C3CB';gold='#C99B62'
def line(xs,ys,c=ink,lw=1.1):ax.plot(xs,ys,color=c,lw=lw,solid_capstyle='round')
centers=[1.25,4.1,6.95,9.8,12.65]
labels=['观测接入','证据计算','风险分层','人工复核','结果导出']
for c,label in zip(centers,labels):ax.text(c,.25,label,ha='center',va='center',fontsize=14,color=ink)
for a,b in zip(centers[:-1],centers[1:]):
    ax.annotate('',xy=(b-.98,1.15),xytext=(a+1.0,1.15),arrowprops={'arrowstyle':'->','color':gray,'lw':1.0,'shrinkA':0,'shrinkB':0})
# A compact observation table.
c=centers[0];x=c-.68;y=.68;w=1.36;h=1.12
ax.add_patch(Rectangle((x,y),w,h,fc='white',ec=blue,lw=1.1))
ax.add_patch(Rectangle((x,y+h-.22),w,.22,fc='#E7EFF4',ec='none'))
for k in range(1,5):line([x,x+w],[y+k*h/5]*2,gray,.65)
for k in [1,2]:line([x+w*k/3]*2,[y,y+h],gray,.65)
for r in range(4):
    for j in range(3):
        q=x+.12+j*w/3;yy=y+.11+r*h/5
        line([q,q+.21],[yy,yy],blue,.85)
# Historical variation and neighboring-station evidence.
c=centers[1]
xx=[c-.73,c-.51,c-.29,c-.07,c+.15,c+.37,c+.59,c+.74]
line([c-.77,c-.77,c+.78],[1.83,.7,.7],gray,.7)
line(xx,[.97,1.18,1.08,1.42,1.58,1.36,1.63,1.48],blue,1.5)
line(xx,[.90,1.09,1.03,1.26,1.45,1.28,1.48,1.39],teal,1.2)
ax.scatter([xx[4]],[1.58],s=18,fc='white',ec=blue,zorder=5)
# Scores grouped by risk; no redundant legend.
c=centers[2]
for y,w,col in [(1.65,1.35,gold),(1.28,.95,blue),(.91,.53,teal)]:
    ax.add_patch(Rectangle((c-.65,y-.10),1.35,.20,fc='#EFF3F5',ec='none'))
    ax.add_patch(Rectangle((c-.65,y-.10),w,.20,fc=col,ec='none'))
# A selected point with human confirmation.
c=centers[3]
line([c-.76,c-.76,c+.72],[1.79,.71,.71],gray,.7)
xx=[c-.66,c-.43,c-.2,c+.03,c+.26,c+.5,c+.65]
yy=[1.05,1.19,1.08,1.65,1.13,1.27,1.19]
line(xx,yy,blue,1.3)
ax.scatter([c+.03],[1.65],s=65,fc='white',ec=gold,lw=1.1,zorder=4)
line([c+.26,c+.39,c+.66],[.95,.83,1.08],teal,1.6)
# Exported record sheet.
c=centers[4];x=c-.49;y=.68
ax.add_patch(Polygon([(x,y),(x+.99,y),(x+.99,y+.88),(x+.74,y+1.15),(x,y+1.15)],closed=True,fc='white',ec=blue,lw=1.1))
line([x+.74,x+.74,x+.99],[y+1.15,y+.88,y+.88],blue,1.0)
for yy in [1.43,1.23,1.03]:line([x+.17,x+.67],[yy,yy],gray,.9)
line([x+.60,x+.73,x+.99],[.88,.76,1.01],teal,1.5)
png=out/'图1_处理流程.png'
fig.savefig(png,dpi=400,facecolor='white')
fig.savefig(out/'图1_处理流程.svg',facecolor='white')
plt.close(fig)
src=B/'气检_作品方案_字体与连线修订_20261029.docx'
dst=B/'气检_作品方案_处理流程图修订_20261029.docx'
old=B/'配图_宋体新罗马_20261029/项目图/图1_处理链路.png'
target=hashlib.sha256(old.read_bytes()).digest()
changed=[]
with ZipFile(src) as zi,ZipFile(dst,'w',ZIP_DEFLATED) as zo:
    for item in zi.infolist():
        data=zi.read(item.filename)
        if item.filename=='word/media/image1.png':
            data=png.read_bytes();changed.append(item.filename)
        zo.writestr(item,data)
assert len(changed)==1,changed
print(dst)
print(changed)
