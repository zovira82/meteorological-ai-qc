from pathlib import Path
from docx import Document
from docx.shared import Cm,Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image
import json
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'提交材料';AS=ROOT/'docs/paper_assets/interface_guide';AS.mkdir(parents=True,exist_ok=True)
doc=Document(OUT/'气象智核-技术方案.docx')
for el in list(doc._element.body):
 if el.tag!=qn('w:sectPr'):doc._element.body.remove(el)
def text(t,size=12,bold=False):
 p=doc.add_paragraph();p.paragraph_format.line_spacing=1.5;p.paragraph_format.space_after=Pt(8)
 r=p.add_run(t);r.font.name='Times New Roman';r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体');r.font.size=Pt(size);r.bold=bold;return p
entries=[
('首页与观测网络','首页保留地球与京津冀四站网络。点击站点可切换历史气温快照；体验示例、导入数据和三个功能入口负责进入具体任务。历史资料概况与当前载入批次分别呈现。','visual-home-final.png',None),
('智能质检工作区','从左侧事件队列选择待查事件，在中间查看本站及邻站曲线，在右侧阅读AI研判。阴影标识事件范围，后续操作围绕同一事件展开。','weatherqc-work.png',None),
('自然语言事件查询','输入站点、时段、跨度或温差条件，模型转换为筛选条件，本机计算匹配记录。先核对条件，再点击查看证据进入事件。','current-natural-query.png',(210,320,1580,780)),
('可选图片资料取证','有维护、校准或巡检记录时，可上传图片，对照原图修改转录并确认关联；确认后供AI取证。下图使用明确标注的模拟巡检记录进行功能验收，不是实际维护资料。','current-document-evidence.png',None),
('原始观测查询','切换“原始观测”，核对UTC时刻、站点与气温。该视图保留观测值，AI分析与人工复核不会覆盖原始记录。','current-raw.png',None),
('整段分析与算法证据','切换“整段分析”，查看残差、连续读数、时间趋势与补充算法响应，并向下核对邻站原始观测。','current-algorithms.png',None),
('AI完整分析','AI报告说明判断、优先级与判断边界，并保留工具调用和数值校验信息。下图为已保存报告的真实界面。','current-ai.png',None),
('反证与后续核查','“反证与核查”视图保留不支持当前解释的线索、信息缺口及核查建议，供复核人员比较不同原因。','current-ai-checks.png',None),
('人工复核表单','选择已核对的证据，填写处理意见、复核人和判断依据。需要后续核查时可填写负责人及日期；与AI判断不一致时记录分歧。','weatherqc-review-panel.png',None),
('保存回执与修订','保存后生成回执并保留修订版本。此图沿用开发测试中的真实保存记录，展示回执下载及版本留存，不作为设备故障的业务结论。','@系统_保存回执.png',None),
('异常复核与待办','异常复核页按全部、待跟进和已关闭组织已保存记录。当前截图尚未保存本批次复核，空状态提供返回智能质检的入口。','current-reviews.png',(210,70,1580,560)),
('统计分析时空图谱','统一筛选站点、状态和UTC日期后，查看多站气温、日期分布、小时温度、时次覆盖及分位数。可由日期和记录联动定位事件。','current-stats-space.png',(210,70,1580,1620)),
('统计分析特征诊断','特征诊断集中呈现相关性、字段完整率、散点与分数分布。缺测保持为空，相关性基于有效成对样本计算。','current-stats-features.png',(210,70,1580,1430)),
('统计分析异常分布','从站点、模型分数和日期三个角度检查候选记录的分布，可结合其他视图进一步核查候选集中的原因。','current-stats-outcomes.png',(210,70,1580,1170)),
('站点位置与多站气温','站点对比展示空间位置、站点关系和多站气温叠加曲线。站点切换用于聚焦本站与邻站的同步变化。','current-stations.png',(210,70,1580,1328)),
('本站与邻站逐站对照','各站小图保留本站气温与邻站参考曲线，使区域同步变化和局部偏离能够按同一时段比较。','current-stations.png',(210,1340,1580,2010)),
('方法流程与验证结果','方法与验证页面集中说明处理流程、当前评估、各算法结果和资料入口。合成对照实验与真实历史观测分别标明。','current-methods.png',(210,70,1580,1750)),
('数据说明与方法资料','页面下半部提供资料下载和方法卡片，可展开摘要、查看来源，为规则及AI研判提供背景依据。','current-methods.png',(210,1760,1580,2390)),
('模型连接设置','在模型连接中设置接口密钥与模型名称。启用“记住本机连接”后使用Windows本机加密保存，后续启动可复用；已保存密钥不回显。','current-connection.png',None),
]
for i,(title,desc,name,rect) in enumerate(entries,1):
 if i>1:doc.add_page_break()
 text(f'{i}  {title}',16,True);text(desc)
 src=ROOT/'docs/paper_assets'/name[1:] if name.startswith('@') else ROOT/'output/playwright'/name
 im=Image.open(src)
 if rect:im=im.crop(rect)
 dst=AS/f'interface-{i:02}.png';im.save(dst)
 w,h=im.size;width=min(14.5,18*w/h)
 p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(4);p.add_run().add_picture(str(dst),width=Cm(width))
 p=text(f'图{i}  {title}'+('（界面局部）' if rect else ''),10.5,True);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
for sec in doc.sections:
 for hdr in [sec.header,sec.even_page_header]:
  for p in hdr.paragraphs:
   if p.text:p.text='气象智核    系统界面与操作图文说明'
doc.save(OUT/'气象智核-系统界面与操作说明.docx')
(AS/'index.json').write_text(json.dumps([dict(title=e[0],source=e[2],crop=e[3]) for e in entries],ensure_ascii=False,indent=2),encoding='utf8')
print('Guide:',len(entries),'screens')

