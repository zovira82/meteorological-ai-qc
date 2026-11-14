"""Fork the delivered DOCX and replace figure media only; retain the previous revision."""
from pathlib import Path
import hashlib, shutil, io, re, json
from zipfile import ZipFile,ZIP_DEFLATED
from PIL import Image, ImageFont
from lxml import etree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import FancyArrowPatch,Polygon

B=Path(__file__).parent
ROOT=B/'配图_宋体新罗马_20261029'
MODEL=ROOT/'模型图';PROJECT=ROOT/'项目图';ATLAS=ROOT/'数据图'
for p in [MODEL,PROJECT,ATLAS]:p.mkdir(parents=True,exist_ok=True)
source=B/'气检_作品方案_配图与目录修订_20261029.docx'
dest=B/'气检_作品方案_字体与连线修订_20261029.docx'
before=hashlib.sha256(source.read_bytes()).hexdigest()
shutil.copy2(source,dest)

FAMILY="['Times New Roman','SimSun']"
MATH="'mathtext.fontset':'custom','mathtext.rm':'Times New Roman','mathtext.it':'Times New Roman:italic','mathtext.bf':'Times New Roman:bold','mathtext.fallback':'stix'"
def fonts(s):
 s=s.replace("'font.family':'Noto Sans SC'","'font.family':"+FAMILY).replace('"font.family": "Noto Sans SC"','"font.family": '+FAMILY)
 s=s.replace("'mathtext.fontset':'stix'",MATH)
 return s.replace('dpi=280','dpi=400').replace('dpi=220','dpi=400')

# Redraw the eight recently revised figures in a separate directory.
p=B/'refine_figures_feedback.py';s=fonts(p.read_text(encoding='utf-8'))
s=s.replace("O=B/'算法配图_模板修订_20261029'","O=Path("+repr(str(MODEL))+")")
s=s.replace('fontsize=17,color=INK','fontsize=14,color=INK')
s=s.replace('txt(a,x,2.85,t,21)','txt(a,x,2.85,t,16)')
s=s.replace("' 轮',19)","' 轮',16)")
s=s.replace('set_title(t,fontsize=18','set_title(t,fontsize=15')
s=s.replace("set_title('卡死',fontsize=21)","set_title('卡死',fontsize=16)").replace("set_title('缓慢漂移',fontsize=21)","set_title('缓慢漂移',fontsize=16)")
s=s.replace("'两路当日排序',20)","'两路当日排序',16)").replace("'联合优先级',20)","'联合优先级',16)").replace("'每日复核队列',20)","'每日复核队列',16)")
scope={'__file__':str(p),'__name__':'figure_library'};exec(compile(s,str(p),'exec'),scope)

def gate():
 f,a=scope['canvas'](13,5.6);box=scope['box'];txt=scope['txt'];line=scope['line']
 edge=scope['EDGE']
 def path_arrow(points):
  path=MPath(points,[MPath.MOVETO]+[MPath.LINETO]*(len(points)-1))
  a.add_patch(FancyArrowPatch(path=path,arrowstyle='-|>',mutation_scale=11,lw=1.25,color=edge,joinstyle='miter',capstyle='butt',zorder=4))
 box(a,.15,2.4,2.1,.8,'当前观测',fs=16)
 a.add_patch(Polygon([[3.8,3.65],[5,2.8],[3.8,1.95],[2.6,2.8]],fc='#EFF4F7',ec='#A2B6C2',lw=1))
 txt(a,3.8,2.8,'硬约束触发',15)
 path_arrow([(2.25,2.8),(2.6,2.8)])
 box(a,5.3,4.4,2.8,.8,'硬约束异常',fc='#FAEDEE',fs=16)
 # One continuous polyline, with a single arrowhead at the destination box.
 path_arrow([(3.8,3.65),(3.8,4.8),(5.3,4.8)])
 txt(a,4.03,4.17,'是',13)
 box(a,6.05,2.2,3.1,1.2,'模型风险 + 分层阈值\n卡死 / 漂移证据',fs=15)
 path_arrow([(5,2.8),(6.05,2.8)]);txt(a,5.48,3.09,'否',13)
 center_y=2.8
 box_height=.75
 branch_pitch=1.225
 centers=[center_y+branch_pitch,center_y,center_y-branch_pitch]
 for cy,t,c in zip(centers,['疑似需复核','极端候选待核验','常规保留'],['#FAF0DF','#F0EBF5','#EAF3F1']):
  box(a,10.15,cy-box_height/2,2.7,box_height,t,c,fs=15)
 # The branch trunk is continuous; only the three terminal branches have heads.
 junction=9.72
 line(a,(9.15,center_y),(junction,center_y),c=edge,lw=1.25,solid_capstyle='butt')
 line(a,(junction,min(centers)),(junction,max(centers)),c=edge,lw=1.25,solid_capstyle='butt')
 for yy in centers:path_arrow([(junction,yy),(10.15,yy)])
 scope['save'](f,'证据门控')

for name in ['boosting','extra','support','faults','queue']:scope[name]()
gate()
scope['station_figure'](PROJECT);scope['context_figure'](PROJECT)

# Retain architecture geometry and the RF model drawing; change typography only.
for filename,architecture in [('draw_forest_visual.py',False),('redraw_template_figures.py',True)]:
 p=B/filename;s=fonts(p.read_text(encoding='utf-8'))
 if architecture:
  s=s.split('# Parallel ensemble')[0].replace("O=B/'算法配图_模板修订_20261029'","O=Path("+repr(str(MODEL))+")")
 else:s=s.replace("B=Path(__file__).parent/'算法配图_模板修订_20261029'","B=Path("+repr(str(MODEL))+")")
 exec(compile(s,str(p),'exec'),{'__file__':str(p),'__name__':'font_only'})

# Saved-data plots: identical data and plotting logic, with the requested fonts.
p=B/'build_atlas_clean_20261029.py';s=fonts(p.read_text(encoding='utf-8'))
s=s.replace('OUT = ROOT / "参赛材料" / "可视化图谱_无标题_20261029"','OUT = Path('+repr(str(ATLAS))+')')
exec(compile(s,str(p),'exec'),{'__file__':str(p),'__name__':'font_only'})

# Older PIL figures use a mixed-script text renderer so Latin text is Times New Roman.
p=B/'build_scheme_diagrams_20261029.py';s=p.read_text(encoding='utf-8').split('FIGURES=')[0]
s=s.replace('FIG = OUT / "配图_无标题_20261029"','FIG = Path('+repr(str(PROJECT))+')')
ps={'__file__':str(p),'__name__':'font_only'};exec(compile(s,str(p),'exec'),ps)
def mixed_text(dr,xy,text,size=32,color='#152735',bold=False,anchor=None):
 if xy[1]<150:return
 pieces=re.findall(r'[\x00-\x7f]+|[^\x00-\x7f]+',text)
 runs=[]
 for t in pieces:
  fn='C:/Windows/Fonts/'+(('timesbd.ttf' if bold else 'times.ttf') if all(ord(c)<128 for c in t) else 'simsun.ttc')
  font=ImageFont.truetype(fn,size);runs.append((t,font,dr.textlength(t,font=font)))
 width=sum(r[2] for r in runs);x,y=xy
 anchor=anchor or 'la'
 if anchor[0]=='m':x-=width/2
 elif anchor[0]=='r':x-=width
 for t,font,w in runs:
  dr.text((x,y),t,fill=color,font=font,anchor='l'+anchor[1]);x+=w
ps['tx']=mixed_text
for name in ['figure1','figure4','figure5','figure6','figure7']:ps[name]()

# Match the previous embedded images by content hash; leave text, TOC, layout and screenshots intact.
mapping={}
for oldfolder,newfolder in [('算法配图_模板修订_20261029',MODEL),('配图_无标题_20261029',PROJECT),('可视化图谱_无标题_20261029',ATLAS)]:
 for p in newfolder.glob('*.png'):
  old=B/oldfolder/p.name
  if old.exists():mapping[hashlib.sha256(old.read_bytes()).hexdigest()]=p
with ZipFile(dest) as z:entries=[(i,z.read(i.filename)) for i in z.infolist()]
replaced=[]
with ZipFile(dest,'w',ZIP_DEFLATED) as z:
 for item,data in entries:
  if item.filename.startswith('word/media/'):
   p=mapping.get(hashlib.sha256(data).hexdigest())
   if p:
    # Pad to the original aspect ratio; no stretching or resampling of the new original.
    old=Image.open(io.BytesIO(data));im=Image.open(p).convert('RGB');ratio=old.width/old.height
    w=max(im.width,round(im.height*ratio));h=max(im.height,round(im.width/ratio))
    page=Image.new('RGB',(w,h),'white');page.paste(im,((w-im.width)//2,(h-im.height)//2))
    buff=io.BytesIO();page.save(buff,format='PNG',dpi=(400,400),optimize=True);data=buff.getvalue()
    replaced.append({'file':p.name,'width':w,'height':h})
  elif item.filename=='word/settings.xml':
   root=etree.fromstring(data);ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
   if root.find('{'+ns+'}doNotAutoCompressPictures') is None:etree.SubElement(root,'{'+ns+'}doNotAutoCompressPictures')
   data=etree.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
  z.writestr(item,data)
assert hashlib.sha256(source.read_bytes()).hexdigest()==before,'Previous version changed'
(ROOT/'replacement_audit.json').write_text(json.dumps(replaced,ensure_ascii=False,indent=2),encoding='utf-8')
print('Previous version unchanged; replaced figure originals:',len(replaced))
print(dest)
