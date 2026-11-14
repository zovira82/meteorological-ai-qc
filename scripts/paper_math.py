"""Render mathematical notation as native Word OMML via MathML, not text glyphs."""
from pathlib import Path
import re,sys
from copy import deepcopy
from functools import lru_cache
from lxml import etree
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tmp/paper_deps'))
from latex2mathml.converter import convert
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
XSL=Path('C:/Program Files/Microsoft Office/root/Office16/MML2OMML.XSL')
TRANSFORM=etree.XSLT(etree.parse(str(XSL)))
# Long expressions are matched first, so each is a single editable equation.
NOTATION={
 'max(2.5℃,4×1.4826×MADₜ)':r'\max\left(2.5^{\circ}\mathrm{C},4\times1.4826\,\mathrm{MAD}_t\right)',
 'max(0.75℃,1.4826×MAD)':r'\max\left(0.75^{\circ}\mathrm{C},1.4826\,\mathrm{MAD}\right)',
 'Cₜ⁺=max(0,Cₜ₋₁⁺+zₜ−0.5)':r'C_t^+=\max\left(0,C_{t-1}^++z_t-0.5\right)',
 'Cₜ⁻=max(0,Cₜ₋₁⁻−zₜ−0.5)':r'C_t^-=\max\left(0,C_{t-1}^--z_t-0.5\right)',
 'max(Cₜ⁺,Cₜ⁻)/8':r'\frac{\max(C_t^+,C_t^-)}{8}',
 'max(1.5,3q)':r'\max(1.5,3q)', 'max(2,4q)':r'\max(2,4q)',
 'min(1,首尾变化量绝对值/2℃)':r'\min\left(1,\frac{\text{首尾变化量绝对值}}{2^{\circ}\mathrm{C}}\right)',
 'min(1,历史偏移绝对值/2℃)':r'\min\left(1,\frac{\text{历史偏移绝对值}}{2^{\circ}\mathrm{C}}\right)',
 '1.4826×MADₜ':r'1.4826\,\mathrm{MAD}_t','0.51q':r'0.51q',
 'MADₜ':r'\mathrm{MAD}_t','MAD':r'\mathrm{MAD}',
 'rₜ':r'r_t','bₜ':r'b_t','mₜ':r'm_t','hₜ':r'h_t','zₜ':r'z_t','sₜ':r's_t',
 'L2':r'L_2','clip':r'\operatorname{clip}',
}
PATTERN=re.compile('|'.join(re.escape(x) for x in sorted(NOTATION,key=len,reverse=True))+r'|(?<=[\u4e00-\u9fff、，])[AFCHLMq](?=[\u4e00-\u9fff、，；。])')
@lru_cache(maxsize=None)
def equation(latex):
    mm=etree.fromstring(convert(latex).encode('utf8'))
    result=TRANSFORM(mm).getroot()
    for run in result.findall('.//'+qn('m:r')):
        pr=run.find(qn('w:rPr'))
        if pr is None:pr=OxmlElement('w:rPr');run.insert(0,pr)
        fonts=OxmlElement('w:rFonts');fonts.set(qn('w:ascii'),'Cambria Math');fonts.set(qn('w:hAnsi'),'Cambria Math');pr.append(fonts)
        color=OxmlElement('w:color');color.set(qn('w:val'),'000000');pr.append(color)
    return result

def latex_for(text):return NOTATION.get(text,text)
def convert_paragraphs(doc,font):
    count=0
    for p in doc.paragraphs:
        # Preserve the existing native display equations and reference typography.
        if p._p.xpath('.//m:oMath') or p.text.startswith('['):continue
        text=p.text;matches=list(PATTERN.finditer(text))
        if not matches:continue
        oldrun=p.runs[0] if p.runs else None
        size=oldrun.font.size.pt if oldrun and oldrun.font.size else 12
        bold=bool(oldrun.font.bold) if oldrun else False
        p.clear();pos=0
        def prose(t):
            for part in re.split(r'(\[\d+\])',t):
                if not part:continue
                run=p.add_run(part);font(run,size,bold)
                if re.fullmatch(r'\[\d+\]',part):run.font.superscript=True;run.font.size=__import__('docx').shared.Pt(9)
        for match in matches:
            prose(text[pos:match.start()]);p._p.append(deepcopy(equation(latex_for(match.group()))));pos=match.end();count+=1
        prose(text[pos:])
    return count

def markdown_math(text):
    if text.startswith('['):return text
    return PATTERN.sub(lambda m:'$'+latex_for(m.group())+'$',text)
