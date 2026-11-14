from pathlib import Path
import json,hashlib
import pypdfium2 as pdfium
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
target=ROOT/'提交材料/气象智核-技术说明.pdf'
out=ROOT/'tmp/pdfs/original_revision';out.mkdir(parents=True,exist_ok=True)
pdf=pdfium.PdfDocument(target)
assert len(pdf)==29
for start in range(0,len(pdf),10):
    sheet=Image.new('RGB',(1500,900),'#d8e1e5')
    for n in range(start,min(start+10,len(pdf))):
        im=pdf[n].render(scale=1.4).to_pil().convert('RGB')
        im.save(out/f'page-{n+1:02d}.png')
        im.thumbnail((286,411))
        x=(n-start)%5*300+7;y=(n-start)//5*450+25
        sheet.paste(im,(x,y));ImageDraw.Draw(sheet).text((x,y-19),str(n+1),fill='black')
    sheet.save(out/f'contact-{start//10+1}.png')
text='\n'.join(pdf[n].get_textpage().get_text_range() for n in range(len(pdf)))
assert 'AIC-2026-22451112' not in text
assert '\ufffd' not in text
sources=json.loads((ROOT/'docs/aic_source_audit/source_manifest.json').read_text(encoding='utf-8'))
checks=[{'file':Path(s['source']).name,'unchanged':hashlib.sha256(Path(s['source']).read_bytes()).hexdigest()==s['sha256']} for s in sources]
assert all(c['unchanged'] for c in checks)
audit_path=ROOT/'docs/原方案修订验收_20261114.json'
audit=json.loads(audit_path.read_text(encoding='utf-8'));audit.update(original_files=checks,text_encoding_check=True)
audit_path.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pages':len(pdf),'characters':len(text),'original_files_unchanged':len(checks)}))
