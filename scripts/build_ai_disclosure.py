"""Render the author-written AI disclosure with the paper's academic typography."""
from pathlib import Path
from html import escape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY,TA_CENTER
from reportlab.lib.units import cm
ROOT=Path(__file__).resolve().parents[1]
pdfmetrics.registerFont(TTFont('Song','C:/Windows/Fonts/simsun.ttc',subfontIndex=0))
body=ParagraphStyle('body',fontName='Song',fontSize=12,leading=21,firstLineIndent=24,alignment=TA_JUSTIFY,spaceAfter=6)
head=ParagraphStyle('head',parent=body,fontSize=14,leading=22,firstLineIndent=0,spaceBefore=12,spaceAfter=5,keepWithNext=True)
title=ParagraphStyle('title',parent=head,fontSize=18,alignment=TA_CENTER,spaceAfter=20)
items=[]
for line in (ROOT/'docs/AI工具使用说明_传智杯WEB.md').read_text(encoding='utf-8-sig').splitlines():
 if not line.strip():continue
 style=title if line.startswith('# ') else head if line.startswith('## ') else body
 items.append(Paragraph(escape(line.lstrip('# ')),style))
def footer(c,d):
 c.setTitle('气象智核 AI工具使用说明');c.setAuthor('气象智核项目组')
 c.setFont('Song',9);c.drawRightString(18*cm,28*cm,'气象智核    传智杯AI WEB网页开发挑战赛')
 c.setLineWidth(.4);c.line(3*cm,27.7*cm,18*cm,27.7*cm)
 c.setFont('Song',10);c.drawCentredString(10.5*cm,1.5*cm,str(d.page))
SimpleDocTemplate(str(ROOT/'提交材料/气象智核-AI工具使用说明.pdf'),pagesize=(21*cm,29.7*cm),leftMargin=3*cm,rightMargin=3*cm,topMargin=2.5*cm,bottomMargin=2.5*cm).build(items,onFirstPage=footer,onLaterPages=footer)
print('AI disclosure updated.')
