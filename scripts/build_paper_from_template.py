"""Revise a copy of the original Word paper, retaining its typography and images."""
from pathlib import Path
from copy import deepcopy
from zipfile import ZipFile,ZIP_DEFLATED
import json,re,hashlib,shutil
from docx import Document
from docx.shared import Pt,Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image
from paper_math import convert_paragraphs, markdown_math
ROOT=Path(__file__).resolve().parents[1]
SRC=Path('C:/Users/35880/Desktop/相对重要的文件/大三上作业/AIC/提交材料/2026AIC-算法主题赛-作品方案模板示例.docx')
OUT=ROOT/'提交材料/气象智核-技术方案.docx'
ASSET=ROOT/'docs/paper_assets'
orig=Document(SRC);sourcep=list(orig.paragraphs)
shutil.copy2(SRC,OUT);doc=Document(OUT)
body=doc._element.body
for el in list(body):
    if el.tag!=qn('w:sectPr'):body.remove(el)
section=doc.sections[0]
section.page_width=Cm(21);section.page_height=Cm(29.7)
section.left_margin=section.right_margin=Cm(3)
section.top_margin=section.bottom_margin=Cm(2.5)
section.header_distance=Cm(1.5);section.footer_distance=Cm(1.5)
section.different_first_page_header_footer=True
for el in section._sectPr.findall(qn('w:pgNumType')):section._sectPr.remove(el)
for el in section._sectPr.findall(qn('w:docGrid')):section._sectPr.remove(el)
headings=[];figures=[];bodytext=[];figno=0
current=json.loads((ROOT/'提交材料/气象智核-技术方案编辑源.json').read_text(encoding='utf8'))['pages']
def font(run,size=12,bold=False):
    run.font.name='Times New Roman';run.font.size=Pt(size);run.font.bold=bold
    pr=run._r.get_or_add_rPr();fonts=pr.find(qn('w:rFonts'))
    if fonts is None:fonts=OxmlElement('w:rFonts');pr.insert(0,fonts)
    fonts.set(qn('w:eastAsia'),'宋体');fonts.set(qn('w:ascii'),'Times New Roman');fonts.set(qn('w:hAnsi'),'Times New Roman')
    color=pr.find(qn('w:color'))
    if color is None:color=OxmlElement('w:color');pr.append(color)
    color.set(qn('w:val'),'000000')
def no_number(p):
    pp=p._p.get_or_add_pPr();old=pp.find(qn('w:numPr'))
    if old is not None:pp.remove(old)
    num=OxmlElement('w:numPr');nid=OxmlElement('w:numId');nid.set(qn('w:val'),'0');num.append(nid);pp.append(num)
    for n in ('firstLineChars','leftChars','rightChars'):
        ind=pp.find(qn('w:ind'))
        if ind is not None:ind.attrib.pop(qn('w:'+n),None)
    snap=OxmlElement('w:snapToGrid');snap.set(qn('w:val'),'0');pp.append(snap)
def para(text='',style='Normal',size=12,bold=False):
    p=doc.add_paragraph(style=style);no_number(p)
    pf=p.paragraph_format;pf.first_line_indent=Pt(24);pf.space_before=Pt(0);pf.space_after=Pt(0);pf.line_spacing=1.5
    pf.widow_control=True;pf.keep_together=False;p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    # Citation numbers are superscript, matching the retained paper.
    for bit in re.split(r'(\[\d+\])',text):
        r=p.add_run(bit);font(r,size,bold)
        if re.fullmatch(r'\[\d+\]',bit):r.font.superscript=True;r.font.size=Pt(9)
    bodytext.append(text)
    return p
def clone(i):
    el=deepcopy(sourcep[i]._p)
    # Use cached citation values instead of retaining stale cross-document fields.
    for node in list(el.xpath('.//w:instrText | .//w:fldChar | .//w:bookmarkStart | .//w:bookmarkEnd')):node.getparent().remove(node)
    body.insert(len(body)-1,el)
    p=doc.paragraphs[-1];no_number(p)
    if i in (125,130,276,278):
        p.text=re.sub(r'图\s*\d+',f'图{figno+1}',p.text)
    p.paragraph_format.line_spacing=1.5;p.paragraph_format.first_line_indent=Pt(24);p.paragraph_format.space_after=Pt(0);p.paragraph_format.space_before=Pt(0)
    p.paragraph_format.keep_with_next=False;p.paragraph_format.keep_together=False
    for r in p.runs:font(r,12,False)
    if el.xpath('.//m:oMath'):p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0)
    bodytext.append(p.text)
    return p
def heading(text,level=1):
    p=para(text,'Heading '+str(level),16 if level==1 else 14 if level==2 else 12,True)
    p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_before=Pt(9 if level<3 else 5);p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=1.15;p.paragraph_format.keep_with_next=True
    p.paragraph_format.left_indent=Pt(0)
    p._p.get_or_add_pPr().find(qn('w:ind')).set(qn('w:firstLineChars'),'0')
    if level<3:headings.append((text,level,p))
    return p
def cap(text):
    p=para(text,'Caption',10.5,True);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.line_spacing=1.15;p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(7)
    return p
def fig(path,caption,width=14.5,maxheight=8):
    global figno
    figno+=1;path=Path(path)
    if not path.is_absolute():path=ASSET/path
    im=Image.open(path);w,h=im.size;wc=min(width,max(maxheight,10)*w/h)
    p=doc.add_paragraph(style='无间隔1');no_number(p);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.line_spacing=1;p.paragraph_format.keep_with_next=True;p.paragraph_format.space_before=Pt(4)
    p.add_run().add_picture(str(path),width=Cm(wc))
    p.paragraph_format.left_indent=Pt(0);p.paragraph_format.right_indent=Pt(0)
    p._p.get_or_add_pPr().find(qn('w:ind')).set(qn('w:firstLineChars'),'0')
    cap(f'图{figno}  {caption}');figures.append({'number':figno,'caption':caption,'source':str(path.relative_to(ROOT)),'width_cm':wc})
def duo(first,second,caption,maxheight=5):
    titles={'image26.png':'2026年9月历史复核候选比例日历','image27.png':'四站全时段UTC小时平均气温','image29.png':'检测特征的Spearman相关矩阵','image30.png':'气象要素完整率与真实空值','image31.png':'模型分数与邻站残差散点','image32.png':'各状态内部的风险分数分布','image33.png':'历史逐站质检结构与候选数量','image34.png':'2026年9月末四站逐小时气温'}
    for name in [first,second]:fig(name,titles[name])
def table(rows,title):
    cap(title).paragraph_format.keep_with_next=True
    t=doc.add_table(rows=0,cols=len(rows[0]));t.autofit=False
    widths=[15/len(rows[0])]*len(rows[0])
    for i,row in enumerate(rows):
        cells=t.add_row().cells
        for j,value in enumerate(row):
            cells[j].width=Cm(widths[j]);p=cells[j].paragraphs[0];no_number(p);p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.line_spacing=1.1;p.paragraph_format.space_after=Pt(4);p.paragraph_format.space_before=Pt(4)
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            font(p.add_run(str(value)),10.5,i==0)
        trPr=t.rows[-1]._tr.get_or_add_trPr();cant=OxmlElement('w:cantSplit');trPr.append(cant)
        if i==0:
            repeat=OxmlElement('w:tblHeader');trPr.append(repeat)
    borders=OxmlElement('w:tblBorders')
    for name in ['top','bottom','insideH']:
        el=OxmlElement('w:'+name);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'6' if name!='insideH' else '3');el.set(qn('w:color'),'777777');borders.append(el)
    t._tbl.tblPr.append(borders)
    for row in t.rows[:-1]:
        for cell in row.cells:
            for p in cell.paragraphs:p.paragraph_format.keep_with_next=True
    return t

# Cover clones the original vertical title arrangement, without the old event identity.
for text,size,bold,before,after in [('传智杯',24,True,70,12),('AI WEB 网页开发挑战赛',22,True,0,30),('技术报告',22,True,0,52),('气象智核',22,True,0,10),('AI驱动的气象观测质控与复核系统',16,False,0,70),('2026年11月15日',14,False,0,0)]:
    p=para(text,size=size,bold=bold);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_before=Pt(before);p.paragraph_format.space_after=Pt(after)
doc.add_page_break()
p=para('目  录',size=16,bold=True);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_after=Pt(8)
toc_anchor=p
# TOC entries are inserted after content assembly, and resolved from rendered headings.
doc.add_page_break()
heading('摘要')
para('针对地面逐小时气象观测中异常读数来源复杂、弱漂移识别困难及复核依据分散的问题，我们设计并实现了气象智核系统。系统融合物理规则、时空特征与随机森林评分，在站际气温残差上引入持续性检测、Hampel局部异常检测和双向CUSUM变化检测，并通过DeepSeek按需调用观测、邻站、趋势与方法检索工具，形成带证据引用的研判报告。系统以异常事件为复核单元，将原始观测、算法输出、AI分析和人工结论关联起来，实现从异常发现到结论保存的完整工作流程。')
para('研究资料覆盖2023年1月至2026年9月，共130359条有来源报告，其中有效气温记录130358条。系统采用React、TypeScript与Python API构建，支持数据导入、异常筛查、证据分析、人工复核和结果导出。实验采用跨时段异常注入、六类合成场景对照及实际模型调用，分别评价异常检出表现、背景标记量和研判流程的运行情况。')
heading('一、研究背景与系统定位')
heading('1.1 背景与意义',2)
clone(74)
para('任芝花等通过台站元数据、邻站资料和不同观测项目间的一致性分析，核实了统计上异常但实际可信的极端月平均气温[3]。这一研究强调了多源证据在异常核查中的作用。我们将其应用于逐小时资料复核，以时间连续性、空间一致性和报告精度组织判别依据，并保存观测原值与人工结论。')
heading('1.2 系统定位与设计目标',2)
para('本系统面向地面气象观测资料整理与人工质检场景，接收包含站点标识、UTC观测时刻和气象要素的规范数据，输出记录级质检标记、事件级证据集合和复核结论。针对固定阈值难以覆盖的持续同值与缓慢偏移，系统联合利用时间演变、邻站参照和报告精度特征，提高异常定位与核查的针对性。')
para('我们以观测记录和异常事件作为信息关联主线，将曲线、算法评分、AI证据引用与人工意见组织到同一工作界面。AI负责按需调取资料与综合分析，复核人员据此形成处理结论；原始观测与复核结果分层保存，便于后续追溯与再分析。')
heading('二、需求分析')
heading('2.1 观测质控与数据追溯需求',2);clone(81)
para('数据管理需同时保存来源、单位、观测时刻、原始值与处理版本。系统在导入阶段检查字段及重复键，以空值表示缺测；分析阶段按决策时刻截取可用记录；展示阶段保持筛选条件与图表统计一致；保存阶段分别记录原始观测、计算结果和复核意见。')
fig('image2.png','从观测接入到人工复核的处理链路',maxheight=3.1)
heading('2.2 业务流程与应用场景',2);clone(86)
para('典型业务流程包括批量记录筛查、异常事件定位、本站与邻站曲线对照、AI证据分析以及人工复核。复核人员可记录与AI结论的分歧、安排后续核查，并在取得新资料后追加修订。系统将本地分析与模型服务解耦，本地筛查、图表和复核功能可独立运行。')
heading('三、数据基础与关键方法')
heading('3.1 数据来源与预处理',2);clone(89);clone(90)
para('观测数据统一采用UTC，气温保留原始整度报告精度。预处理核查站点标识、观测时段、站点—时间键唯一性及文件SHA256，气压与降水缺失值按空值保存。系统提供四站冬季471条观测片段作为快速体验资料，并关联已计算的历史质检结果；完整历史资料用于数据覆盖分析和实验评价。')
fig('image3.png','研究站点空间分布与邻站关系',maxheight=4.3)
fig('image15.png','2023—2026年四站逐月气温与原始报告覆盖率',maxheight=4.2)
heading('3.2 邻站参照与时序约束',2);clone(95)
para('邻站条件用于确定参考序列的有效范围，网页同时展示站点空间位置、逐条参考值及其可用状态。历史回放采用available_at与观测时刻一致的设定，时序分析在该设定下截断未来记录。残差筛查过滤迟到数据，并在邻站参考缺失或相邻记录间隔超过90分钟时重置计算窗口，使检测状态与连续有效观测对应。')
fig('image4.png','时间历史、空间参照与报告台阶三类证据',maxheight=3.4)
heading('3.3 多源证据融合与异常检测方法',2);clone(100);clone(101)
heading('3.3.1 随机森林分类与风险评分',3);clone(107);clone(108)
fig('随机森林.png','随机森林的采样、树集成与概率汇总过程',maxheight=8)
clone(111)
para('模型部署配置通过configs/web_model.json锁定模型文件及摘要，保证CSV导入与发行版本采用一致的预处理和分类模型。随机森林输出作为记录级风险排序依据，随后与物理规则、时空支持及专项检测结果联合判别。历史示例读取预先计算的结果，导入数据则执行现场推理。')
heading('3.3.2 多模型学习与分阶段融合',3)
para('我们在相同因果时空特征下训练随机森林、极端随机树、直方图梯度提升和多层神经网络，并比较加权与二层融合。梯度提升通过逐轮更新累积预测学习非线性关系[8]；极端随机树通过随机候选切分构造差异化树集成[9]。现有主流程保留冻结随机森林，新增融合分支用于独立复查，不改写原始观测和旧报告。')
# Historical candidate schematic is retained in assets, not emphasized in this Web report.
clone(117)
para('新分支的随机森林为160棵树、深度上限16；极端随机树为200棵树、深度上限20；梯度提升为160轮、15叶节点、学习率0.06及L2系数3。神经网络包含128、64、32单元的三层结构。基础模型用2023—2024年资料训练，融合在2025年上半年学习，阈值与方案在后半年选择。')
# Current deployed algorithms receive the figure space.
para('候选特征包含气温露点差、历史偏移、邻站残差、重复读数和时间周期。加权方案的随机森林、极端随机树与梯度提升权重由验证数据选为0.50、0.25、0.25；二层融合另用逻辑回归学习四模型输出。验证集选择二层融合后固定参数，再评估2026年；分数不解释为实际故障概率。')
heading('3.3.3 时间划分与评价指标',3);clone(125)
fig('image8.png','四类人工注入事件的持续时间',maxheight=3.3)
para('2025年验证集设置64段事件，2026年测试集设置48段事件，均覆盖四站和四类故障。两期慢漂移注入斜率分别为0.20℃/h和0.12℃/h。实验以已知注入位置统计事件级检出与改变点检出，并以背景记录标记率衡量候选规模；背景标记率的统计对象为未注入的历史记录。')
clone(130)
fig('image9.png','事件级与逐点评价：同一事件与其实际改变点',maxheight=3)
para('我们同时记录未注入背景中的候选条数及其占比，用于估计人工复核负担。评价按故障类型分别统计，以比较连续同值、突刺、慢漂移和单位错误的检出差异，并分析各方法对弱信号的响应。')
heading('3.3.4 时空支持与分层门控',3);clone(135);clone(136);clone(137);clone(138)
fig('时空支持.png','邻站一致性、时效、覆盖与历史持续性的组合',maxheight=4)
clone(141)
fig('证据门控.png','规则约束、模型评分与时空证据的合成关系',maxheight=5.1)
heading('3.3.5 精度感知的卡死与漂移检测',3);clone(145);clone(146);clone(147);clone(148)
fig('精度感知分型.png','卡死与缓慢漂移的典型曲线示意',maxheight=4.2)
clone(151)
heading('3.3.6 基于稳健基线的残差持续性检测',3)
para('残差持续性检测以本站气温与邻站代表值之差为输入，通过削弱区域共同天气变化，突出本站相对偏移。记残差为rₜ，采用向前偏移24条记录后的48条背景窗口计算中位数bₜ与中位绝对偏差MADₜ，窗口至少包含18条有效观测。稳健尺度为1.4826×MADₜ，判别阈值取max(2.5℃,4×1.4826×MADₜ)。当最近6条记录中至少4条同向越界，且当前残差偏移仍超过阈值时，识别为持续偏移候选。')
fig('残差持续性原理.png','残差持续性检测的稳健基线与时序判别机制')
para('背景窗口与近期观测之间的隔离设计减轻了漂移过程对参考基线的吸收。检测分数由当前偏移与阈值之比乘以同向越界比例得到，用于描述偏移强度及其持续程度。本系统将该分数、触发记录和背景统计一并保存，并结合邻站可用性与事件曲线进行复核。')
heading('3.3.7 基于Hampel准则的局部异常检测',3)
para('Hampel检测利用滑动窗口的中位数和中位绝对偏差刻画局部稳健分布。对当前残差rₜ，取此前24条观测组成历史窗口，至少保留12条有效值；以窗口中位数为局部中心，以1.4826倍MAD为稳健尺度。阈值取3.5℃与5倍稳健尺度中的较大值；当前残差与局部中心的绝对距离除以阈值，得到局部偏离分数。分数大于1时识别为异常候选，上限截断为8。')
fig('Hampel稳健筛查原理.png','Hampel局部异常检测的滑动窗口与稳健阈值机制')
para('Hampel采用中位数降低极端值对局部中心的影响，适合定位短时突刺和局部跃变。3.5℃的阈值下限可稳定整度气温序列中MAD接近零时的计算。历史窗口位于当前观测之前，检测结果与邻站曲线及事件上下文共同展示，便于分析突变的时空特征。')
heading('3.3.8 双向CUSUM变化检测与联合判别',3)
para('双向CUSUM对标准化残差分别建立正、负两路累积统计量。残差先减去稳健背景中位数，再除以max(0.75℃,1.4826×MAD)得到zₜ。正向统计量更新为Cₜ⁺=max(0,Cₜ₋₁⁺+zₜ−0.5)，负向统计量更新为Cₜ⁻=max(0,Cₜ₋₁⁻−zₜ−0.5)，两路上限均设为64。取max(Cₜ⁺,Cₜ⁻)/8形成分数；当累积量达到8且当前残差相对背景至少偏移1.5℃时，识别为变化候选。')
fig('双向CUSUM原理.png','双向CUSUM的偏差累积与联合判别机制')
para('为抑制恢复阶段的累积记忆影响，我们在CUSUM候选上叠加持续性分数不低于0.75的约束。联合判别取残差持续性候选、Hampel候选及满足持续性约束的CUSUM候选的并集，并保留各方法的独立分数和触发信息。该设计分别对应持续偏移、局部突变与小偏差累积三类时序特征，在统一事件界面中形成互补证据。')
heading('3.4 工具增强的AI研判与证据校验',2)
para('AI研判采用工具调用方式，将事件范围、原始观测、邻站参照、时序特征和方法资料组织为可检索证据。模型根据当前问题选择工具，服务端返回带编号的结果，模型再综合事件变化过程生成结构化分析。该过程将数据读取与文本生成分离，使报告中的判断能够关联到具体观测。')
para('结构化报告包含事件结论、复核优先级、支持依据、反证和建议核查事项。数值校验针对measurements中的证据编号、字段、数值与单位逐项核对；字段缺失或数值不一致时返回修正反馈。报告将程序校验状态与人工复核意见分别记录，由复核人员进一步评价解释的合理性。')
fig('AI工具调查与校验回路.png','工具增强的AI研判与证据反馈机制',maxheight=5.2)
para('方法检索库包含6张项目方法卡和3张外部资料摘要，采用缓存的字符TF-IDF索引与气象领域同义词扩展，匹配阈值为0.08。条目保存来源、版本和内容摘要，查询同时记录扩展词与相关性。方法资料提供判断背景，观测工具提供事件数值依据，无匹配时返回空结果。')
para('取证工具覆盖事件、趋势、观测、时间窗口、邻站和方法检索；有经人工核对的图片资料时，增加资料取证工具。记录采用无损列式格式传输，完整证据仍保留原结构。定量判断需提交字段、数值和单位，校验反馈返回合法字段目录。模型响应以流式接收，结论通过检查后完整展示；截断响应不会保存为正式报告。')
heading('3.5 系统架构与数据关联机制',2)
para('系统采用React与TypeScript实现前端交互，以Python API组织数据接入、质量计算、AI研判及复核保存。架构由交互层、分析服务层和数据记录层构成：交互层面向事件定位与人工操作，分析服务层完成多方法筛查和证据编排，数据记录层保存观测、算法结果、AI报告与人工修订。')
fig('新版系统层级架构.png','系统功能分层与数据交互架构',maxheight=9)
para('观测记录row_id、异常事件event_id、数据指纹和复核版本revision建立跨层关联，使图表中的记录、AI调用的证据和最终回执具有一致的来源。事件生成将同站间隔不超过3小时的相近疑点归组，并按天气候选与其他异常类别分别组织。调查工具以事件结束时刻截取观测，事件跨度作为复核时间范围展示。')
heading('3.6 人工复核与版本管理机制',2)
para('人工复核以异常事件为对象，保存所选证据快照、AI报告摘要、处理范围、复核意见和后续核查安排。每次保存形成新的revision，并通过supersedes关联上一版本；AI报告摘要用于绑定本次复核采用的分析结果。')
para('后续核查按待处理、核查中和已关闭等状态组织，关联负责人、日期及核查结果。复核界面将已采用证据、人机分歧和历史意见集中呈现，使结论形成与修改过程能够连续追踪。')
para('复核草稿按数据指纹和事件标识保存，支持切换事件与刷新页面后恢复。正式提交包含AI报告摘要、预期上一版本和请求标识，系统据此执行报告一致性检查、版本冲突检查及重复请求识别。回执关联所选证据、判断依据、处理结论和后续事项，形成可查询的复核记录。')
heading('四、系统实现与交互流程')
heading('4.1 工作入口与观测数据接入',2)
para('首页以地球与京津冀四站网络呈现历史观测背景，点击站点可切换气温快照，左侧提供示例体验和CSV导入。体验示例加载四站471条历史片段及对应预测；CSV导入依次完成站点、UTC时刻、字段和重复键校验，随后运行分类模型。页面展示资料范围及当前处理状态，使数据准备与分析任务衔接。')
fig(ROOT/'output/playwright/visual-home-final.png','系统首页：任务入口与演示资料')
heading('4.2 异常事件定位与观测对照',2)
para('智能质检页面以事件队列组织待查记录。选择事件后，工作区同步显示本站气温、邻站参考和残差曲线，阴影标识事件时段；原始观测与整段分析可在相邻标签页中切换。右侧研判区展示AI结论及其引用依据，支持从报告回查证据。')
fig(ROOT/'output/playwright/weatherqc-work.png','智能质检：事件定位、曲线对照与AI研判')
para('自然语言查询将站点、时段、事件跨度和邻站温差等描述转换为受限筛选条件，再由本机程序计算匹配事件。界面展示实际条件、结果数量和统计口径，支持跳转至对应曲线与原始观测；查询不执行模型生成的代码，也不据此判断故障。')
fig('系统_自然语言查询.png','自然语言事件查询与可核对的筛选条件',maxheight=2.6)
heading('4.3 算法证据展示与AI研判',2)
para('多算法筛查完成后，整段分析区展示背景基线、事件残差、邻站数量及三种时序方法的触发条数和最高分。复核人员可比较不同方法的响应，结合曲线确定需要重点检查的时段，再发起AI研判。算法结果与观测证据在同一事件中关联展示。')
fig('系统_算法证据.png','整段分析：残差持续性、Hampel和CUSUM的实际输出（界面局部）',width=9.5)
para('AI按分析需要调用取证工具，为判断附加证据编号。界面显示响应进度，支持停止调查、查看完整分析、支持依据及反证。现场照片与检测单作为可选入口，分别提取可见状态和文档记载，区分事实、可能影响与核查动作；人工对照原图修改并确认后，才纳入事后复核证据。资料修订或移出后提示旧报告失效，需要重新调查。')
heading('4.4 人工复核与结果留存',2)
para('人工复核区支持勾选已核对的证据，填写处理结论、复核人及判断依据。与AI结论存在分歧时，可补充原因；需要后续处理的事件可设置负责人和核查日期。复核保存与观测原值分别管理，操作过程中的草稿按事件自动恢复。')
fig(ROOT/'output/playwright/weatherqc-review-panel.png','人工复核：选择证据、记录分歧与后续核查')
para('复核结果保存后生成下载回执，并在事件下方展示历史修订。后续核查以追加版本的方式记录，关闭事件时填写核查结果，形成从初次判断到处理完成的连续记录。图中展示功能测试环境中的保存回执及版本记录。')
fig('系统_保存回执.png','复核结果保存、回执下载与历史修订（测试示例）')
fig('系统_复核待办.png','异常复核页：待办分类、处理状态及记录入口（当前无已保存记录）')
heading('4.5 统计分析与观测联动',2)
para('统计分析包含时空图谱、特征诊断和异常分布三个视角，共用站点、状态与UTC日期筛选条件。时空图谱通过气温轨迹、日期分布及小时温度图呈现观测变化，支持日历点选、时间缩放和图例切换。复核人员可由异常集中时段进一步定位观测记录。')
fig('系统_时空分析.png','统计分析的时空视角：日期分布与观测变化（界面局部）')
para('特征诊断以完整率、特征相关性、散点分布和模型分数分布描述数据结构。相关性采用有效成对观测计算，缺测保持为空；散点通过row_id关联观测记录，重叠位置可进一步选择具体记录。统计值基于筛选后的全量数据，曲线与散点采用适量抽样提升交互响应。')
fig('系统_特征分析.png','特征诊断：完整率、相关性与风险线索（界面局部）')
fig('系统_异常分布.png','异常分布：站点质检结构、评分分布与逐日候选量')
heading('4.6 站点分析与成果导出',2)
para('站点分析将空间位置、多站气温轨迹与本站—邻站曲线结合展示，支持站点选择和同步悬停。空间分布用于观察站点关系，逐条参考值依据邻站筛选规则确定。多站同步变化与局地偏离可在同一时间轴上进行比较。')
fig('系统_站点对比.png','站点对比：空间位置与多站气温（界面局部）')
para('方法与验证页面集中展示数据说明、算法流程和合成实验结果，同时提供观测示例与CSV模板。导出功能覆盖记录级检测结果、事件清单、AI报告和人工复核记录，为离线核查、演示汇报及后续分析提供资料。')
fig(ROOT/'output/playwright/visual-methods.png','方法与验证：资料入口、流程说明与合成对照')
heading('4.7 运行环境与部署流程',2)
para('系统以Windows本机环境运行，通过setup_observatory.ps1安装依赖，使用“打开气象智核.bat”启动并访问127.0.0.1:18538。发行包包含前端构建产物dist，开发环境可使用Node与npm重新构建。依赖安装完成后，可按示例加载、事件定位、算法分析、AI研判、人工复核及结果导出的顺序体验主要功能。模型密钥使用Windows本机加密存储。')
heading('五、实验设计与系统验证')
heading('5.1 跨时段异常注入实验',2);clone(275)
para(f'2025年验证集检出46/64段注入事件，2026年测试集检出32/48段；未注入记录分别有435条和342条被标记，占比为1.28%和1.34%。事件检出率描述注入异常的识别情况，背景标记率用于衡量正常背景中的候选规模。图{figno+1}分别呈现两项指标。')
fig('图39_跨期检出与标记率_紧凑黑字版.png','跨时段实验的事件检出率与背景标记率',maxheight=3.6)
para(f'两期注入协议均覆盖四站和四类故障，慢漂移斜率按各期实验设置分别配置。2026年5—8月资料已有案例分析记录，因此本研究将2026年结果作为后续时段的回放评价。图{figno+1}按故障类型对比两期检出数量。')
clone(281)
fig('图40_四类事件检出数_宋体黑字版.png','四类注入事件在2025年与2026年的检出数',maxheight=4.3)
para('跨时段实验中，慢漂移事件的检出率低于连续同值和单位错误事件。为观察弱信号随时间的发展，下图选取2026年测试中的一段人工漂移注入样例，将原始观测与注入后的副本叠加，阴影区域表示注入时段。该结果为设计残差持续性及累积变化检测提供了依据。')
fig('image35.png','原始观测与2026年人工慢漂移副本',maxheight=3.8)
heading('5.2 时序统计检测方法的合成对照实验',2)
para('我们构造正常变化、同步升温、向上漂移、向下漂移、突刺与卡死6类合成场景，每类包含672条记录，标签用于统计改变点检出与背景标记。实验比较原模型与联合检测方案，并记录各单项方法的响应。在迭代过程中，先通过基线隔离减弱近期漂移对背景的影响，再为CUSUM增加持续性约束以控制恢复段标记。')
fig('本版合成对照.png','联合检测方法在合成异常场景中的改变点检出结果',maxheight=4.5)
table([['场景','改变点','原模型检出','组合检出','未改变点标记 原/组合'],['正常 / 同步升温','0 / 0','0 / 0','0 / 0','2 / 2（各场景）'],['向上漂移','47','0','31','7 / 12'],['向下漂移','47','14','20','5 / 5'],['突刺','1','1','1','9 / 9'],['卡死','48','43','45','2 / 2']],'表1  合成检出与未改变点标记量')
para('在合成向上漂移场景中，联合方案检出31个改变点，背景标记量由7条增加到12条；向下漂移检出数由14增至20，卡死由43增至45，突刺检出保持为1。结果表明，时序统计检测能够补充原模型对持续偏移的响应，同时需要结合背景标记量评价增加的复核成本。评价文件另记录相同3%复核预算下的结果、单项方法表现及发现延迟。本组结果反映设定合成场景下的检测特性。')
heading('5.3 AI研判流程与软件功能验证',2)
para('AI流程验证选取两个历史事件，分别运行固定证据模式和工具调用模式，连同修复重试共记录6次DeepSeek调用。测试过程中出现过字段引用无效的情况；校验器返回合法字段目录后，模型重新组织引用并完成提交。运行报告保存工具调用、模型信息、用量及校验反馈，用于检查证据获取、引用检查和报告生成的执行过程。')
para('候选模型固定时间外评估中，二层融合检出38/48个注入事件，同特征重新训练的随机森林为34/48。另三组固定参数注入检查分别为116/144和101/144，未注入标记率为0.704%和0.494%。这些记录共享真实天气背景，未注入不等于正常真值，2026背景曾被查看；结果说明候选检出与复核量的权衡，尚不代表旧系统整体提升。')
para('软件验证中，49项Python核心测试通过，覆盖数据上传、时序约束、联合检测、统计缺测、字段与单位校验、空检索、复核幂等和修订冲突等场景。TypeScript检查与生产构建通过，浏览器测试覆盖草稿恢复、复核保存、图表筛选、事件定位、导出及900px和390px布局。复核测试使用独立记录目录。')
para('性能测试使用130358条历史记录，图表聚合耗时约3.5秒，输出1200个曲线点和1500个散点。新增实时调用验证中，一次含模拟资料的调查耗时34.19秒，7类取证工具全部执行，19项结构化数值匹配；证据文本无损压缩减少41.5%的字符。现场图另经真实接口识别出模拟罩体右侧塑料膜和草茎，站点时间留空。上述为单次链路验证，不代表故障识别准确率或稳定延迟。')
heading('六、总结与展望')
para('本研究围绕气象异常观测的发现、分析与复核，构建了融合规则、随机森林和时序统计检测的Web系统。系统通过事件标识组织多源证据，利用工具增强的AI研判完成资料调取与结构化分析，并以人工复核、回执和版本管理记录处理过程。算法、证据和交互流程的联合设计，使记录级异常标记能够进一步转化为具有观测依据的事件复核任务。')
para('后续研究将扩充经过人工核验的设备异常与正常天气样本，结合观测到达日志，在跨站点、跨季节条件下评价召回率、复核工作量和发现延迟；同时组织专家对AI报告的证据充分性和结论一致性进行评估。在工程层面，将进一步完善账户权限、数据备份和多用户协作机制，拓展实际业务应用。')
heading('七、参考文献')
for j,i in enumerate(range(300,310),1):
    p=para(f'[{j}] '+sourcep[i].text,size=10.5);p.paragraph_format.first_line_indent=Pt(-18);p.paragraph_format.left_indent=Pt(18);p.paragraph_format.line_spacing=1.2;p.paragraph_format.space_after=Pt(4)
    for r in p.runs:r.font.superscript=False
heading('八、AI协同开发过程')
para('开发过程中，我们使用ChatGPT辅助示意图脚本、调试和文字整理，使用Codex辅助Web实现、算法试验、自动化检查及技术文档编制；DeepSeek用于系统运行阶段的气象事件分析。我们负责需求定义、方案选择与结果核查，通过代码运行、实验对照和界面验证决定是否采用AI生成的内容。以下选取算法、证据校验和交互三个核心功能，说明AI协同开发的迭代过程。')
heading('8.1 时序检测算法的迭代优化',3)
para('针对慢漂移检出不足，我们提出“利用本站与邻站残差增强持续偏移识别”的开发需求，并借助AI形成持续性检测实现。首次对照未获得预期改善，检查发现背景窗口吸收了近期漂移，随后引入隔离窗口。加入CUSUM后，恢复段出现累积记忆引起的额外标记，进一步增加持续性约束。各轮使用正常变化和同步升温场景共同检验，并保存v1、v2、v3及最终结果，形成参数调整与结果对照的记录。')
heading('8.2 证据引用校验的开发与修正',3)
para('围绕AI报告中的数值引用，我们要求开发可检查证据编号、字段、数值和单位的提交校验机制。两起历史事件的实际调用暴露了字段名称不匹配问题，校验器据此阻止无效引用进入报告。我们随后补充合法字段目录，让模型根据具体反馈修正引用并重新提交。6次调用记录覆盖初次运行与修复重试，保留工具输入输出和报告状态。')
heading('8.3 可视分析与交互性能优化',3)
para('在交互设计中，我们围绕“由统计图定位观测并返回事件复核”的任务完善时空、特征和异常三组图表。通过AI辅助排查，定位到后台轮询在数据未变化时仍更新图表状态的问题，并调整刷新条件。随后将散点与观测row_id建立关联，复测日期筛选、重叠记录选择及事件跳转；首页则集中保留工作入口和资料接入，降低信息密度。')

# Put a compact genuine heading index into the source's TOC slot.
after=toc_anchor._p
page_map_path=ROOT/'tmp/paper_template/toc_pages.json'
page_map=json.loads(page_map_path.read_text(encoding='utf8')) if page_map_path.exists() else {}
for title,level,_ in headings:
    p=doc.add_paragraph(style='toc 1' if level==1 else 'toc 2');no_number(p)
    p.paragraph_format.line_spacing=1.05;p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(1);p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.left_indent=Pt(14 if level==2 else 0)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(14.8),WD_ALIGN_PARAGRAPH.RIGHT,1)
    font(p.add_run(title+'\t'+str(page_map.get(title,''))),10.5,level==1)
    after.addnext(p._p);after=p._p

# Header/footer: retain thin academic rule; remove only old event marks and logo.
for sec in doc.sections:
    for h in [sec.header,sec.even_page_header,sec.first_page_header]:
        for el in list(h._element):h._element.remove(el)
    for h in [sec.header,sec.even_page_header]:
        p=h.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.RIGHT;p.paragraph_format.first_line_indent=Pt(0)
        font(p.add_run('气象智核    传智杯 AI WEB 网页开发挑战赛'),9)
        borders=OxmlElement('w:pBdr');b=OxmlElement('w:bottom');b.set(qn('w:val'),'single');b.set(qn('w:sz'),'4');borders.append(b);p._p.get_or_add_pPr().append(borders)
    for f in [sec.footer,sec.even_page_footer,sec.first_page_footer]:
        for el in list(f._element):f._element.remove(el)
    for f in [sec.footer,sec.even_page_footer]:
        p=f.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0)
        fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');r=OxmlElement('w:r');t=OxmlElement('w:t');t.text='1';r.append(t);fld.append(r);p._p.append(fld)
settings=doc.settings.element
up=settings.find(qn('w:updateFields'))
if up is None:up=OxmlElement('w:updateFields');settings.append(up)
up.set(qn('w:val'),'true')
math_count=convert_paragraphs(doc,font)
doc.save(OUT)
# Preserve untouched source package parts byte-for-byte, retaining all original media.
with ZipFile(SRC) as z:old={i.filename:z.read(i.filename) for i in z.infolist()}
with ZipFile(OUT) as z:new={i.filename:z.read(i.filename) for i in z.infolist()}
editable={'word/document.xml','word/_rels/document.xml.rels','word/settings.xml','[Content_Types].xml'}
editable|={n for n in new if re.match(r'word/(header|footer)\d+\.xml$',n)}
merged=dict(old)
for name,raw in new.items():
    if name not in old or name in editable:merged[name]=raw
with ZipFile(OUT,'w',ZIP_DEFLATED) as z:
    for name,raw in merged.items():z.writestr(name,raw)
preserved=[n for n in old if n not in editable]
assert all(merged[n]==old[n] for n in preserved)
(ROOT/'docs/论文版配图索引.json').write_text(json.dumps({'figures':figures,'original_media_preserved':len([n for n in old if n.startswith('word/media/')]),'preserve_only_parts':len(preserved),'source_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),'headings':[h[0] for h in headings]},ensure_ascii=False,indent=2),encoding='utf8')
(ROOT/'提交材料/气象智核-论文版正文.md').write_text('\n\n'.join(markdown_math(t) for t in bodytext),encoding='utf8')
print(json.dumps({'figures':figno,'body_characters':sum(map(len,bodytext)),'headings':len(headings),'preserved_parts':len(preserved),'new_native_equations':math_count}))
