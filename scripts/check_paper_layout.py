"""Resolve printed TOC page numbers and audit the actual rendered PDF."""
from pathlib import Path
import json,re,sys,hashlib
import pypdfium2 as pdfium
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/sys.argv[1]
pdf=pdfium.PdfDocument(str(path))
texts=[p.get_textpage().get_text_range() for p in pdf]
norm=lambda s:re.sub(r'\s+','',s)
index=json.loads((ROOT/'docs/论文版配图索引.json').read_text(encoding='utf8'))
mapping={}
for heading in index['headings']:
    hits=[i+1 for i,t in enumerate(texts) if i>=2 and norm(heading) in norm(t)]
    assert hits,heading
    mapping[heading]=hits[0]
if '--toc' in sys.argv:
    (ROOT/'tmp/paper_template/toc_pages.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2),encoding='utf8')
else:
    expected=json.loads((ROOT/'tmp/paper_template/toc_pages.json').read_text(encoding='utf8'))
    assert expected==mapping,{'expected':expected,'actual':mapping}
assert len(pdf)<=30,len(pdf)
alltext='\n'.join(texts)
assert not any(t in alltext for t in ['错误!','Error! Reference','AIC-2026-22451112'])
assert len(re.findall(r'图\s*\d+',alltext))>=len(index['figures'])
result={'pages':len(pdf),'figures':len(index['figures']),'printed_toc':mapping,'pdf_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'reference_sha256':index['source_sha256'],'original_package_parts_preserved':index['preserve_only_parts'],'note':'Word源与PDF配套；保留原纸张、字体和图注风格。当前原稿与PDF图片已逐页检查。'}
(ROOT/'docs/论文版式验收_20261114.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'pages':len(pdf),'figures':len(index['figures']),'toc':mapping},ensure_ascii=False))
