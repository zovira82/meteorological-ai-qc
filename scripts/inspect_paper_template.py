from pathlib import Path
from docx import Document
from zipfile import ZipFile
import json,hashlib
from PIL import Image,ImageDraw
import pypdfium2 as pdfium
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tmp/paper_template';OUT.mkdir(parents=True,exist_ok=True)
SOURCE=Path('C:/Users/35880/Desktop/相对重要的文件/大三上作业/AIC/提交材料/2026AIC-算法主题赛-作品方案模板示例.docx')
doc=Document(SOURCE)
inventory=[]
for i,p in enumerate(doc.paragraphs):
    pics=p._p.xpath('.//a:blip')
    inventory.append({'index':i,'style':p.style.name,'text':p.text,'images':[b.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed') for b in pics], 'xml':p._p.xml if i in (0,10,20,70,80,85,90,105) else ''})
(OUT/'paragraphs.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding='utf8')
(OUT/'paragraphs.txt').write_text('\n'.join(f"{p['index']:03d} [{p['style']}] {p['text']} {'[IMAGE '+','.join(p['images'])+']' if p['images'] else ''}" for p in inventory),encoding='utf8')
styles={s.name:s.element.xml for s in doc.styles if s.name in ('Normal','Heading 1','Heading 2','Heading 3','Title','Caption')}
audit={'source':str(SOURCE),'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'sections':[s._sectPr.xml for s in doc.sections],'styles':styles,'tables':len(doc.tables),'inline_shapes':len(doc.inline_shapes)}
(OUT/'style_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf8')
imgs=[]
for rid,rel in doc.part.rels.items():
    if 'image' not in rel.reltype:continue
    part=rel.target_part;name=Path(str(part.partname)).name
    target=OUT/'original_figures'/name;target.parent.mkdir(exist_ok=True);target.write_bytes(part.blob)
    try:
        im=Image.open(target).convert('RGB');im.thumbnail((310,200));imgs.append((rid,name,im.copy()))
    except Exception:pass
for start in range(0,len(imgs),12):
    sheet=Image.new('RGB',(1320,735),'#dddddd');draw=ImageDraw.Draw(sheet)
    for j,(rid,name,im) in enumerate(imgs[start:start+12]):
        x=(j%4)*330+10;y=(j//4)*245+30;sheet.paste(im,(x,y));draw.text((x,y-20),rid+' '+name,fill='black')
    sheet.save(OUT/f'figures-{start//12+1}.png')
pdfpath=next((SOURCE.parent/'最终').glob('*22451112*作品方案.pdf'))
pdf=pdfium.PdfDocument(pdfpath)
for n in [0,1,4,6,8,9,10,11,12,13,14,15,18,25,27,33,34,36,37]:
    im=pdf[n].render(scale=1.3).to_pil();im.save(OUT/f'original-page-{n+1:02d}.png')
print(json.dumps({'paragraphs':len(inventory),'images':len(imgs),'sections':len(doc.sections),'tables':len(doc.tables),'pdf_pages':len(pdf)}))
