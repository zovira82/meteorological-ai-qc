from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import matplotlib
matplotlib.use('Agg')
from matplotlib.figure import Figure
from matplotlib.text import Text
from matplotlib.colors import to_rgba

B=Path(__file__).parent
original_save=Figure.savefig
audits=[]
def save_black(self,*args,**kwargs):
    for text in self.findobj(match=Text):
        # White annotations on dark heatmap cells retain their contrast.
        if to_rgba(text.get_color())[:3] != (1.,1.,1.):text.set_color('#000000')
    audits.append(str(args[0]))
    return original_save(self,*args,**kwargs)
Figure.savefig=save_black
p=B/'revise_fonts_connectors.py'
s=p.read_text(encoding='utf-8')
s=s.replace("ROOT=B/'配图_宋体新罗马_20261029'","ROOT=B/'配图_黑字修订_20261029'")
s=s.replace("dest=B/'气检_作品方案_字体与连线修订_20261029.docx'","dest=B/'气检_作品方案_配图黑字修订_20261029.docx'")
s=s.replace("if xy[1]<150:return","if xy[1]<150:return\n color='white' if color.lower() in ('white','#ffffff') else '#000000'")
exec(compile(s,str(p),'exec'),{'__file__':str(p),'__name__':'black_text_revision'})
# Retain the recently approved pictorial workflow, also using black labels.
p=B/'redraw_workflow_clean.py'
s=p.read_text(encoding='utf-8').split("src=B/")[0]
s=s.replace("out=B/'配图_处理流程修订_20261029'","out=B/'配图_黑字修订_20261029'/'项目图'")
exec(compile(s,str(p),'exec'),{'__file__':str(p),'__name__':'black_workflow'})
dest=B/'气检_作品方案_配图黑字修订_20261029.docx'
with ZipFile(dest) as z:entries=[(i,z.read(i.filename)) for i in z.infolist()]
with ZipFile(dest,'w',ZIP_DEFLATED) as z:
    for i,data in entries:
        if i.filename=='word/media/image1.png':data=(B/'配图_黑字修订_20261029/项目图/图1_处理流程.png').read_bytes()
        z.writestr(i,data)
previous=B/'气检_作品方案_处理流程图修订_20261029.docx'
with ZipFile(previous) as a,ZipFile(dest) as z:
    changed=[n for n in a.namelist() if a.read(n)!=z.read(n)]
    assert all(n.startswith('word/media/') for n in changed),changed
    assert a.read('word/document.xml')==z.read('word/document.xml')
(B/'配图_黑字修订_20261029/audit.json').write_text(json.dumps({'changed_media':changed,'rendered_files':audits},ensure_ascii=False,indent=2),encoding='utf-8')
print('Verified: only figure media changed:',len(changed))
