"""Create a portable, self-contained PDF of a saved event snapshot."""
import io, threading
from pathlib import Path
from datetime import datetime
from xml.sax.saxutils import escape
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Flowable, Image, KeepTogether
from pypdf import PdfReader,PdfWriter
from PIL import Image as Photo, ImageOps

_LOCK=threading.Lock()
INK='#153453'
AQUA='#067578'
DIM='#49647b'

def fmt(t):
    return str(t)[:16].replace('T',' ')

class Plot(Flowable):
    def __init__(self,rows,event):
        super().__init__()
        self.rows=rows
        self.event=event
        self.height=171
        self.width=490
    def draw(self):
        c=self.canv
        rows=self.rows
        dates=[datetime.fromisoformat(r['time'].replace('Z','+00:00')).timestamp() for r in rows]
        values=[r[k] for r in rows for k in ('temp_c','neighbor_temp_v2') if r.get(k)!=None]
        if not dates or not values:return
        lo,hi=min(values)-1,max(values)+1
        x=lambda t:45+(t-dates[0])/max(1,dates[-1]-dates[0])*429
        y=lambda v:33+98*(v-lo)/(hi-lo)
        c.setFont('Weather',9)
        c.setFillColor(HexColor('#f1f7fa'));c.roundRect(0,4,490,164,10,fill=1,stroke=0)
        start=max(45,min(473,x(datetime.fromisoformat(self.event['start']).timestamp())))
        c.setFillColor(HexColor('#ffecd7'));c.rect(start,30,max(2,474-start),105,fill=1,stroke=0)
        c.setFillColor(HexColor(DIM))
        for i in range(4):
            v=lo+(hi-lo)*i/3
            c.drawRightString(39,y(v)-3,f'{v:.1f}°')
            c.setStrokeColor(HexColor('#d7e4ea'));c.line(45,y(v),474,y(v))
        for j,(key,color,name) in enumerate([('temp_c',AQUA,'本站气温'),('neighbor_temp_v2','#6955aa','邻站参照')]):
            c.setFillColor(HexColor(color));c.setStrokeColor(HexColor(color))
            c.setLineWidth(1.6);c.setDash([4,2] if j else [])
            c.line(17+j*94,151,38+j*94,151)
            c.drawString(43+j*94,148,name)
            for i,r in enumerate(rows):
                if r.get(key)==None:continue
                p=(x(dates[i]),y(r[key]))
                if i and rows[i-1].get(key)!=None and dates[i]-dates[i-1]<=5400:
                    c.line(x(dates[i-1]),y(rows[i-1][key]),*p)
                c.circle(*p,1.3,stroke=0,fill=1)
        c.setFillColor(HexColor(DIM));c.drawRightString(474,148,'浅橙色为事件时段     /    °C')
        c.drawString(45,14,fmt(rows[0]['time']));c.drawRightString(474,14,fmt(rows[-1]['time']))

def make_pdf(detail,attachments):
    with _LOCK:
        if 'Weather' not in pdfmetrics.getRegisteredFontNames():
            font=next((p for p in [Path('C:/Windows/Fonts/msyh.ttc'),Path('C:/Windows/Fonts/simsun.ttc'),
                Path('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')] if p.is_file()),None)
            if not font:raise ValueError('缺少可嵌入的中文字体，请安装微软雅黑、宋体或文泉驿正黑。')
            pdfmetrics.registerFont(TTFont('Weather',str(font)))
        return _build(detail,attachments)

def _build(d,attachments):
    buf=io.BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=46,rightMargin=46,topMargin=62,bottomMargin=54)
    story=[]
    def para(s,size=11,color=INK,heading=False):
        safe=escape(''.join(ch for ch in str(s) if ch>=' ' or ch=='\n')).replace('\n','<br/>')
        return Paragraph(safe,ParagraphStyle('P',fontName='Weather',fontSize=size,textColor=HexColor(color),
                    leading=size*1.62,wordWrap='CJK',spaceAfter=5,spaceBefore=8 if heading else 0,keepWithNext=heading))
    def title(s):story.append(para(s,14,AQUA,True))
    def page(c,doc):
        c.setFont('Weather',9);c.setFillColor(HexColor(DIM));c.drawString(52,802,'气象智核    /    观测复核报告')
        c.drawRightString(542,802,'事件编号    '+e['id'])
        c.setStrokeColor(HexColor('#a6c8cf'));c.line(52,791,542,791);c.line(52,49,542,49)
        c.drawString(52,31,'时间统一采用 UTC，附件转录保留原时区。')
        c.drawRightString(542,31,str(doc.page))
    e=d['event']
    r=d['reviews'][-1] if d['reviews'] else None
    report=d.get('report')
    story.extend([para(e['station']+'   '+e['title'],20),para(fmt(e['start'])+' 至 '+fmt(e['end'])+'  ·  '+str(e['count'])+' 条观测  ·  '+('已复核' if r else '待复核'),11,DIM),Spacer(1,6),Plot(d['history'],e)])
    title('人工复核')
    if r:
        story.extend([para(r['decision']+'    /    '+r['reviewer']+'    /    '+fmt(r['created_at_utc'])+'    第 '+str(r['revision'])+' 版'),para(r['note'])])
        for key,name in [('disagreement_reason','分歧原因'),('followup_owner','跟进人'),('followup_due','复查日期'),('closure_note','处理记录')]:
            if r.get(key):story.append(para(name+'　'+r[key]))
        if r.get('ai_report_sha256')!=d.get('report_sha256'):story.append(para('复核时使用的研判版本与当前不同。',11,'#984516'))
    else:story.append(para('尚无人工复核结论。'))
    title('AI 研判')
    if not report:story.append(para('本事件尚未生成研判。'))
    else:
        a=report['result']
        if d.get('documents_changed'):story.append(para('资料已变更。下列研判沿用当时的图片证据，未包含最新修改。',11,'#984516'))
        story.extend([para(a['conclusion']+'    /    '+fmt(report.get('created_at_utc',''))),para(a['summary'])])
        for name,items in [('观测依据',[cl['statement'] for cl in a.get('claims',[])]),('反证',a.get('counter_evidence',[])),('建议核查',a.get('next_checks',[]))]:
            if items:
                title(name)
                for item in items:
                    if str(item).strip(' ·。'):story.append(para('·  '+str(item)))
        for impact in a.get('document_impacts') or []:
            title('图片对研判的影响 · '+str(impact.get('effect') or '待核对'))
            for key,label in [('scope','适用范围'),('finding','记录内容'),('reasoning','判断理由'),('next_check','建议核查')]:
                if impact.get(key):story.append(para(label+'　'+str(impact[key]),10))
        if a.get('uncertainty'):story.append(para(a['uncertainty'],10,DIM))
    if not attachments:title('已确认图片资料')
    if not attachments:story.append(para('本事件没有已确认的图片资料。'))
    for n,(record,path) in enumerate(attachments,1):
        f=record['confirmed_fields']
        with Photo.open(path) as im:
            img=ImageOps.exif_transpose(im).convert('RGB');img.thumbnail((1100,850));b=io.BytesIO();img.save(b,'JPEG',quality=88);b.seek(0)
        scale=min(460/img.width,196/img.height)
        group=[para('已确认图片资料',14,AQUA,True)] if n==1 else []
        group.extend([para(str(n)+'   '+record['filename'],12),Image(b,img.width*scale,img.height*scale)])
        if any(mark in str((record.get('filename'),record.get('original_extraction'),record.get('relation_note'),f)) for mark in ('模拟','AI生成','非真实')):
            group.append(para('模拟资料 · 仅作条件分析，不能证明真实维修或故障。',10,'#984516'))
        for line in [f.get('document_type'),f.get('station'),f.get('record_time'),f.get('visible_findings'),f.get('observed_text'),f.get('maintenance'),record.get('relation_note')]:
            if line:group.append(para(line,10))
        if record.get('alignment',{}).get('context_only'):group.append(para('站点或时段需核对，仅作背景。',10,DIM))
        story.append(KeepTogether(group))
    doc.build(story,onFirstPage=page,onLaterPages=page)
    writer=PdfWriter()
    for p in PdfReader(buf).pages:writer.add_page(p)
    writer.metadata=None
    target=io.BytesIO();writer.write(target)
    check=PdfReader(target)
    if not len(check.pages) or check.metadata or check.xmp_metadata:raise ValueError('报告完整性校验失败')
    return target.getvalue()
