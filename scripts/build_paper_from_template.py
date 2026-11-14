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
for text,size,bold,before,after in [('传智杯',24,True,70,12),('AI WEB 网页开发挑战赛',22,True,0,30),('技术报告',22,True,0,52),('气象智核',22,True,0,10),('AI驱动的气象观测质控与复核系统',16,False,0,70),('2026年11月14日',14,False,0,0)]:
    p=para(text,size=size,bold=bold);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_before=Pt(before);p.paragraph_format.space_after=Pt(after)
doc.add_page_break()
p=para('目  录',size=16,bold=True);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Pt(0);p.paragraph_format.space_after=Pt(8)
toc_anchor=p
# TOC entries are inserted after content assembly, and resolved from rendered headings.
doc.add_page_break()
heading('作品简介')
para('气象智核是一套面向地面逐小时气象观测的智能质控与复核系统。系统继承四站历史资料、物理与时空规则及冻结随机森林，增加残差持续性、Hampel和双向CUSUM线索，并通过DeepSeek调用事件、趋势、邻站和方法检索工具组织证据。使用者可以由可疑事件查看原始观测与判定依据，核对AI分析后保存人工结论及后续核查事项。观测原值、机器判断与人工回执分别保留。')
para('历史资料覆盖2023年1月至2026年9月，包含130359条有来源报告、130358条有效气温记录。网页采用React、TypeScript与Python API，本机可完成导入、筛查、AI调查、复核与导出。历史注入实验、本版合成对照及实际API调用分别陈述，不将它们混同为真实设备故障准确率。')
heading('一、作品概述')
heading('1.1 背景与意义',2)
clone(74);clone(75)
heading('1.2 作品定位和目标',2)
para('系统面向历史资料整理、小规模人工质检及教学演示。输入是包含站点、UTC观测时刻和气象要素的规范数据；输出为逐条标记、事件证据、AI研判与人工回执。固定阈值可发现明显越界，但对合理范围内持续不变或缓慢偏移的读数，需要结合时间、空间及报告精度判断。')
para('本作品的改进重点是将筛查结果转为可核验的操作过程：以同一观测标识连接曲线、算法依据、AI工具引用和人工意见。AI承担证据调取与综合解释，最终结论由复核人员确认，不自动更正原始气温。')
heading('二、需求分析')
heading('2.1 质检记录的信息需求',2);clone(81)
para('每条记录还需保留来源、单位、时刻、原值和处理版本。导入时检查字段与重复键，缺测保持为空；分析只使用决策时刻可获得的观测；筛选和图表围绕同一资料；复核结论与原值分开保存。')
fig('image2.png','从观测接入到人工复核的处理链路',maxheight=3.1)
heading('2.2 需求与应用场景',2);clone(86)
para('典型任务是从一批记录中找出值得复核的事件，再对照本站与邻站曲线，查看AI采用了什么依据。若人工不同意AI，可记录分歧和待核查事项；取得新资料后追加修订，保留先前判断。缺少密钥或网络时，仍可运行本地筛查、图表和人工复核。')
heading('三、气象数据与人工智能技术')
heading('3.1 使用的数据链',2);clone(89);clone(90)
para('观测按UTC整理，气温保留摄氏整数；核查站点标识、时段、站点—时间键唯一性和SHA256。缺失的气压与降水保留为空，不用零替代。本版快速示例为四站冬季471条片段及已保存预测，完整历史归档为可选资料。')
fig('image3.png','四站位置与原项目合格邻站关系',maxheight=4.3)
fig('image15.png','2023—2026年四站逐月气温与原始报告覆盖率',maxheight=4.2)
heading('3.2 邻站参照与时间约束',2);clone(95)
para('上述条件属于原项目历史引擎设置。网页坐标图仅表示位置，逐条采用的参考值和可用性在证据详情中核对。历史回放将available_at与观测时刻相同，只能检验代码不读取未来行，不能替代真实到达日志。新增补充筛查排除迟到记录，缺少参考或间隔超过90分钟时重置窗口。')
fig('image4.png','时间历史、空间参照与报告台阶三类证据',maxheight=3.4)
heading('3.3 规则、模型与复核如何配合',2);clone(100);clone(101)
heading('3.3.1 随机森林分类与风险评分',3);clone(107);clone(108)
fig('随机森林.png','随机森林的采样、树集成与概率汇总过程',maxheight=8)
clone(111)
para('网页通过configs/web_model.json固定模型文件及摘要，上传与发行包使用同一预处理及模型。模型分数用于筛查排序，不是经校准的设备故障概率。示例读取已保存结果，CSV导入才现场运行冻结模型，演示时明确区分。')
heading('3.3.2 梯度提升与极端随机树候选',3)
para('原项目曾研究整度漂移候选的直方图梯度提升及四站排序ExtraTrees。二者的原理与图示保留为方法研究，不作为本版网页已经部署的模型。梯度提升逐轮拟合损失负梯度并修正累积预测[8]；极端随机树随机生成候选切分点再按质量选择，各树输出平均[9]。')
# Historical candidate schematic is retained in assets, not emphasized in this Web report.
clone(117)
para('原梯度提升候选配置为120轮、深度3、学习率0.05、最少30样本叶节点与L2系数1；改变点赋8倍权重，在背景标记预算内选择阈值。ExtraTrees为220棵树、最少12样本叶节点，每次75%特征，不启用自助采样。')
# Current deployed algorithms receive the figure space.
para('原排序特征包括气温露点差、历史偏移、6—24小时变化、邻站残差与可用性、小时周期编码。保留这些专项方法用于解释研究过程，不能仅因历史代码存在就将其写为当前上线能力。')
heading('3.3.3 时间划分与评价指标',3);clone(125)
fig('image8.png','四类人工注入事件的持续时间',maxheight=3.3)
clone(128);clone(130)
fig('image9.png','事件级与逐点评价：同一事件与其实际改变点',maxheight=3)
clone(133)
heading('3.3.4 时空支持与分层门控',3);clone(135);clone(136);clone(137);clone(138)
fig('时空支持.png','邻站一致性、时效、覆盖与历史持续性的组合',maxheight=4)
clone(141)
fig('证据门控.png','规则约束、模型评分与时空证据的合成关系',maxheight=5.1)
heading('3.3.5 报告精度感知的卡死与漂移',3);clone(145);clone(146);clone(147);clone(148)
fig('精度感知分型.png','卡死与缓慢漂移的典型曲线示意',maxheight=4.2)
clone(151)
heading('3.3.6 残差持续性筛查',3)
para('新增方法在本站与邻站代表值之差上工作，以降低共同天气变化的影响。实现见temporal_analysis.py。残差持续性针对偏移延续的现象：用隔离近期24条后的48条背景估计中位数与MAD，至少18条有效值；阈值为max(2.5℃,4×1.4826×MAD)。最近6条中至少4条同方向越界，且当前点越界，才产生持续偏移候选。')
fig('残差持续性原理.png','残差持续性：隔离基线、稳健阈值与同向计数（原理示意）')
para('隔离窗口用于避免缓慢变化被新基线吸收。分数由当前偏移相对阈值的大小乘以持续比例得到；阈值是本项目原型参数，不是气象业务统一标准。邻站共同偏差仍会影响结果，因此该方法只增加核查线索。')
heading('3.3.7 Hampel局部稳健筛查',3)
para('Hampel检查当前残差是否明显偏离此前24条观测的局部中心，至少需要12条有效值。中位数对单个极端点较稳健；尺度使用1.4826×MAD，阈值下限为3.5℃，或5倍稳健尺度。当前绝对偏差除以阈值大于1时产生候选，分数上限为8。')
fig('Hampel稳健筛查原理.png','Hampel：历史窗口、局部中心与突变点（原理示意）')
para('该方法适合提供局部突变线索。整数气温可能使MAD为零，尺度下限避免除零和无限放大；计算窗口不包含当前点，也不使用未来读数。突变可能来自天气，仍需结合邻站与事件上下文复核。')
heading('3.3.8 双向CUSUM与补充算法组合',3)
para('双向CUSUM分别累积标准化残差的正向和负向偏差。每步扣除0.5参考量，负值归零，累积上限64，再除以8形成分数。累积达到8且当前残差相对背景至少偏移1.5℃时形成单项候选。')
fig('双向CUSUM原理.png','双向CUSUM：小偏差累积与持续性约束（正向示例，负向对称）')
para('CUSUM在恢复段可能因累积记忆继续触发，因此本版不允许其独立入队：还要求持续性分数至少0.75。最终补充候选取持续性、Hampel或获持续性支持的CUSUM的并集，单项分数分别留存。缺少邻站参考、迟到记录或超过90分钟的间隔会限制或重置计算。三个方法是已实现的补充算法，和未部署的GBDT、ExtraTrees候选区别列明。')
heading('3.4 AI工具调查与检索校验',2)
for text in current[11]['paragraphs'][:5]:para(text)
fig('AI工具调查与校验回路.png','AI取证工具、实际证据与结构化校验回路',maxheight=5.2)
para('检索库由6张项目方法卡和3张带外部来源的摘要组成，采用字符TF-IDF，相关度不足0.08或没有匹配时返回空。每张卡保留来源、版本和文本摘要；方法材料解释适用条件，不能替代本次原始观测。引用存在、数值一致也不能证明设备因果判断正确。')
para('实际工具包含inspect_event、inspect_event_trend、inspect_observation、inspect_time_window、inspect_neighbors和search_methods，最终通过submit_assessment提交。模型可据错误反馈修正字段；自由文字未结构化声明的数值仍需人工核对。未接入真实图像理解，网页曲线不能当作多模态AI能力。')
heading('3.5 系统总体架构与复核对象',2)
para('本版采用React、TypeScript与Python API。观测接入、质量计算、AI调查、交互复核和结果保存分层组织。逐条记录row_id、事件event_id、数据指纹、AI报告摘要及人工revision贯穿各层，保证统计点、工具证据和回执可以回到同一记录。')
fig('新版系统层级架构.png','面向Web与AI调查的分层系统架构',maxheight=9)
para('原始读数、模型输出和人工判断分开保存。事件将同站相近疑点归组，间隔不超过3小时，天气候选与其他异常分开；时间跨度不等于连续故障时长。工具调查截取至事件结束时刻，不能把事后资料当成当时证据。')
heading('3.6 证据化人工复核',2)
for text in current[14]['paragraphs'][:3]:para(text)
para('草稿按数据指纹和事件隔离，刷新可恢复。正式提交时核对报告摘要、预期上一版本和request_id，避免旧证据绑定新报告、覆盖其他修订或重复保存。回执保存所选证据、判断依据、AI分歧和后续事项；关闭必须填写核查结果。姓名目前为本机填写，未实现账户认证，回执不自动作为训练标签。')
heading('四、系统功能与操作流程')
heading('4.1 首页与资料接入',2)
para('首页提供质检入口和观测示例下载，保持简洁。体验示例加载四站471条历史片段及已保存预测；CSV导入检查站点、UTC时刻、字段和重复键后运行冻结模型。两条路径在页面上区分，避免将历史预测当作现场重算。')
fig(ROOT/'output/playwright/visual-home-final.png','系统首页：任务入口与演示资料')
heading('4.2 事件定位与原始曲线',2)
para('用户从事件队列选择站点疑点，切换曲线对照、原始观测或整段分析。本站气温、邻站参考及残差分别呈现；阴影标明事件范围。事件跨度与连续故障时长分开解释，原值可回查，AI报告支持查看完整结论、证据和反证。')
fig(ROOT/'output/playwright/weatherqc-work.png','智能质检：事件定位、曲线对照与AI研判')
heading('4.3 新增算法证据与AI调查',2)
para('点击多算法补充筛查后运行本版残差算法，整段分析显示事前基线、事件残差、邻站数量，以及三种算法的触发条数和最高分。使用者先核对算法证据，再发起AI调查；算法分数是线索，不直接解释为故障概率。')
fig('系统_算法证据.png','整段分析：残差持续性、Hampel和CUSUM的实际输出（界面局部）')
para('AI按需选择观测、时间窗、邻站和方法工具，判断必须引用证据编号。界面同时展示判断边界及下一步核查，支持导出完整报告。缺少密钥或调用失败时保留明确状态，不显示虚构成功结果。')
heading('4.4 证据选择与人工复核',2)
para('人工勾选实际核对过的证据，填写结论、姓名与依据；与AI有分歧时记录原因，需要后续核查时填写负责人和日期。草稿按事件隔离，切换后可恢复。正式保存校验报告版本，原始温度不修改。')
fig(ROOT/'output/playwright/weatherqc-review-panel.png','人工复核：选择证据、记录分歧与后续核查')
para('保存成功后显示回执下载入口，并保留历史版本。后续核查可以追加修订，关闭时需要填写核查结果。下图是隔离验收环境的实际保存测试，仅证明保存与版本流程，不作为真实气象业务判断。')
fig('系统_保存回执.png','隔离测试中的已保存状态、回执下载与历史修订（界面局部）')
heading('4.5 统计筛选与记录回查',2)
para('统计分析提供时空、特征、异常三个视角，共用站点、状态与UTC日期筛选。时空页支持日历点选、曲线缩放及图例切换；用户可以从集中出现的异常时段返回观测检查。')
fig('系统_时空分析.png','统计分析的时空视角：日期分布与观测变化（界面局部）')
para('特征页展示气象要素完整率、相关性与模型分数分布。缺测保留为空；相关性不当作因果。散点通过row_id定位真实事件，多个重叠记录由选择器区分。统计采用筛选后全量记录，图表抽样与统计口径分开。')
fig('系统_特征分析.png','特征诊断：完整率、相关性与风险线索（界面局部）')
heading('4.6 站点对照、方法说明与导出',2)
para('站点页面将位置关系、四站轨迹与本站/邻站变化并列展示，支持同步悬停和选择站点。坐标关系与合格邻站条件分别说明，避免把空间接近直接当作可替代的观测。')
fig('系统_站点对比.png','站点对比：空间位置与多站气温（界面局部）')
para('方法与验证页解释当前资料、算法和使用流程，提供观测示例与CSV模板。软件支持导出逐条检测、事件、AI报告和人工修订；方法页面中的合成试验单独标明，不当作真实设备准确率。')
fig(ROOT/'output/playwright/visual-methods.png','方法与验证：资料入口、流程说明与合成对照')
heading('4.7 部署与十分钟复现',2)
para('Windows本机先运行setup_observatory.ps1安装依赖，再双击“打开气象智核.bat”访问127.0.0.1:18538。发行包含前端dist，源码构建需Node/npm。体验示例→事件曲线→算法证据→AI调查→人工保存→统计回查→导出构成演示路线。首次依赖安装不计入十分钟操作，AI耗时受网络影响。密钥支持Windows本机加密记住，不写入源码或报告。')
heading('五、应用成效与验证')
heading('5.1 历史跨时段注入实验',2);clone(275);clone(276)
fig('图39_跨期检出与标记率_紧凑黑字版.png','原项目两期事件检出与未注入记录标记率',maxheight=3.6)
clone(278);clone(281)
fig('图40_四类事件检出数_宋体黑字版.png','四类注入事件在2025年与2026年的检出数',maxheight=4.3)
para('慢漂移是原项目明确的薄弱项。下图保留2026年测试的一段人工漂移示例：原始观测与注入副本分开展示，阴影是注入范围。不能将人工改变的气温写为真实设备故障记录。')
fig('image35.png','原始观测与2026年人工慢漂移副本',maxheight=3.8)
heading('5.2 新增残差算法的合成对照',2)
para('本版构造正常变化、同步升温、双向漂移、突刺与卡死6个完全合成场景，每场景672条，标签只用于评分。首次持续性未改善，随后隔离基线；CUSUM恢复段误标增加后，加入持续性约束。v1、v2、v3与最终结果全部保留。')
fig('本版合成对照.png','新增组合对合成改变点的检出（分子/分母为实际计数）',maxheight=4.5)
table([['场景','改变点','原模型检出','组合检出','未改变点标记 原/组合'],['正常 / 同步升温','0 / 0','0 / 0','0 / 0','2 / 2（各场景）'],['向上漂移','47','0','31','7 / 12'],['向下漂移','47','14','20','5 / 5'],['突刺','1','1','1','9 / 9'],['卡死','48','43','45','2 / 2']],'表1  合成检出与未改变点标记量')
para('组合提高检出也可能增加核查量，向上漂移的未改变点标记从7增加到12。完整结果另含相同3%复核预算、单项算法和发现延迟。这些是开发对照，不是独立真实天气盲测，不能据此声称业务准确率或零误报。')
heading('5.3 真实模型调用与软件验收',2)
para('两个历史事件分别运行固定证据和工具调查，加上失败修复重试，共保留6次真实DeepSeek运行。曾因字段引用不存在被校验器拒绝；补充合法字段目录后重试完成。报告保存实际工具、模型、用量和警告。没有独立人工标签，不能证明工具模式比固定证据更准确。')
para('37项Python核心测试通过，覆盖上传、因果边界、补充算法、统计缺测、引用数值单位、空检索、复核幂等修订和取消。TypeScript与生产构建通过；浏览器检查草稿恢复、保存修订、图表筛选、事件定位、下载以及900px/390px布局。测试回执在隔离目录生成，不混入真实业务记录。')
para('130358条历史记录的图表聚合本机实测约3.5秒，输出1200个曲线点和1500个散点；该时间不含首次读取、网络或浏览器绘制。已修复未变化轮询引发重复渲染的问题；仍未完成多人并发、独立新机安装与生产环境评估。')
heading('六、总结与展望')
para('气象智核保留原方案的数据、规则和模型基础，将Web交互、AI取证、来源检索、引用校验和人工修订连接到同一记录。主要贡献体现在面向整度观测的证据组织及可操作复核流程，不将成熟算法包装为原创模型。系统适合研究性资料整理和教学演示，尚无实际部署或工时节省的独立证明。')
para('后续优先取得真实故障、正常天气及到达日志，在封存资料上按站点、季节、精度和邻站可用性评估召回、核查量与延迟；用统一模型和预算开展独立人工AI报告评分。多模态、账户权限、备份与多用户能力需在明确需求后验证。')
heading('七、参考文献')
for j,i in enumerate(range(300,310),1):
    p=para(f'[{j}] '+sourcep[i].text,size=10.5);p.paragraph_format.first_line_indent=Pt(-18);p.paragraph_format.left_indent=Pt(18);p.paragraph_format.line_spacing=1.2;p.paragraph_format.space_after=Pt(4)
    for r in p.runs:r.font.superscript=False
heading('八、AI工具使用说明与开发记录')
para('原项目已披露ChatGPT用于示意图脚本、部分调试和文字调整。本版Codex协助Web实现、算法试验、自动化验收及材料修订；DeepSeek是产品运行时调查模型。用户提出需求、纠正内容与选择方案，采用的改动以真实代码、运行和测试核查。')
heading('8.1 补充算法的试验与调整',3)
para('针对慢漂移检出不足，先增加残差持续性分析。首次对照没有改善，检查后将近期观测与背景基线隔离，避免漂移本身进入参照。加入CUSUM后，恢复段因累积记忆出现额外标记，随后增加持续性约束。正常变化和同步升温场景一并参与检查，保留v1、v2、v3及最终结果，不删除失败试验。合成对照图与表1报告最终改变点检出及新增核查量。')
heading('8.2 真实AI调用与引用修复',3)
para('在两个历史事件上分别运行固定证据和工具调查。实际调用曾返回不存在的字段引用，校验器拒绝提交；根据错误补充合法字段目录后重试。共保存6次真实运行，包括失败及修复重试，报告记录实际工具、模型、用量和警告。开发验证的是调用及引用约束能否工作，没有用程序校验通过替代人工判断准确性。')
heading('8.3 图表恢复与交互修复',3)
para('根据用户反馈恢复时空、特征、异常三组统计图，撤回首页的信息堆叠。排查点击卡顿时，发现未变化的后台轮询仍更新图表状态，修正后复测筛选与页面操作。散点通过观测row_id关联真实事件，并验证日期筛选、记录选择与跳转，避免只展示静态截图而缺少实际操作。')
para('上述链路由现存代码、试验文件、实际运行报告和测试记录支持，完整原始Prompt导出仍在整理。AI生成的代码与文字需通过实际运行和数据核对后采用；保留真实开发记录，不补造过去的提交或对话。')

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
(ROOT/'提交材料/气象智核-论文版正文.md').write_text('\n\n'.join(bodytext),encoding='utf8')
print(json.dumps({'figures':figno,'body_characters':sum(map(len,bodytext)),'headings':len(headings),'preserved_parts':len(preserved)}))
