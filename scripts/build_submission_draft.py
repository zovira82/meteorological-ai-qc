"""Build the current technical submission from actual implementation and results."""
from pathlib import Path
import json
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'提交材料';OUT.mkdir(exist_ok=True)
pdfmetrics.registerFont(TTFont('CN','C:/Windows/Fonts/msyh.ttc',subfontIndex=0))
pdfmetrics.registerFont(TTFont('CNBold','C:/Windows/Fonts/msyhbd.ttc',subfontIndex=0))
style=ParagraphStyle('body',fontName='CN',fontSize=10.5,leading=18.5,textColor=HexColor('#273e51'),wordWrap='CJK')
small=ParagraphStyle('small',parent=style,fontSize=8.5,leading=15)
pages=[
('气象智核',[
'AI驱动的气象观测质控与复核系统。目标赛道：传智杯 AI WEB 网页开发挑战赛。本文对应 2026 年 11 月 14 日的独立 WEB 副本。',
'系统解决的问题：地面气象观测中的疑点可能来自天气过程，也可能来自设备或数据传输。只输出异常分数无法解释原因，人工需要在多种证据之间完成核对。',
'工作路径：发现异常事件，查看原始观测和计算依据，AI 调取整段趋势、邻站与方法资料，人工选择依据并保存结论，随后跟进核查和追加修订。原始读数始终保留。',
'当前交付采用 React + TypeScript 的深色网页和 Python API，正式入口为本机 18538。原 AIC 工程未修改；旧 Streamlit 保留为历史实现，主流程不使用 iframe。',
'本材料区分已实现、实测结果与待验证项。团队姓名、学校和本赛道报名编号应由参赛者按实际报名信息补充，不沿用原 AIC 编号。']),
('需求分析与原项目继承',[
'本次整理只读参考原 AIC 最终作品方案、答辩 PPT 和 AI 工具使用说明，没有修改原提交目录。沿用的是观测质量问题、四站数据来源、冻结随机森林、物理与时空规则；本赛道新增现代 Web 界面、工具驱动调查、可溯源检索、显式数值校验及证据化复核闭环。',
'目标使用者为整理逐小时气象资料的研究人员、数据核查人员及教学演示者。任务不是自动替代设备检修，而是缩短从疑点到可复查结论的操作路径。当前原型尚无生产单位实地部署或真实设备维修回访证明。',
'需求一：异常分数无法独立区分天气过程与设备问题，需要本站时序、邻站参照和方法来源共同核验。需求二：复核结果容易丢失上下文，需要留存观测范围、依据、模型报告版本和人工修订。需求三：大批观测不适合逐行阅读，需要共享筛选条件的可交互图表。',
'原 AIC 数据说明区分了 130,359 条原始报告与 130,358 条有效气温记录：有一条原报告缺少气温。当前完整历史计算对应后者；发行包内置的是 471 条冬季片段，不将两个数量混写为同一数据集。原始报告覆盖 2023 年 1 月至 2026 年 9 月，来源包括 NOAA GHCNh 与 Ogimet 历史 METAR。',
'原 AIC 材料中的模型训练/验证/测试分期、旧注入实验和旧版 672 条演示结果属于旧版本证据。传智杯材料只引用本版 evaluation_current.json 与真实调用报告的结果，不将旧性能指标直接套在新增 AI 功能上。']),
('用户任务与交互设计',[
'气象观测复核人员从一批资料进入工作台。紧凑事件队列减少重复查看；中间显示本站、邻站与残差曲线，右侧按标签保留 AI 完整分析、全部依据、反证及核查步骤。',
'事件由同站疑点在不超过三小时的间隔内归组，天气候选与其他异常分开。分组不等于故障确认。气温与残差共享 UTC 范围，缺测和超过 90 分钟的间隔断线。',
'人工复核位于证据区域下方，包含采用证据、判断依据、复核人、与 AI 的分歧、负责人及复核日期。关闭事项必须记录核查结果；处理状态与原始读数分开。',
'图表中的待查散点按原始记录标识关联事件，可直接进入对应复核。导航在后台调查期间仍可切换。模型实际工具状态由轻量轮询提供，不反复传输完整报告。用户可以停止调查；正在发送的 API 请求返回后停止，不生成新的成功结论。',
'浏览器本地保存未提交草稿，按数据指纹与事件隔离。接口或保存失败直接说明原因，已有报告与历史回执保留。']),
('统计分析与交互实现',[
'首页保持简洁入口，不叠放大型统计看板。分析信息集中在统计分析和站点对比：多站温度轨迹、异常密度日历、小时温度热力图、逐月时次覆盖、气温四分位分布、Spearman 相关性、要素完整率、交叉特征散点、分数分布、质检结构及日期/小时分布。',
'站点、质检状态和 UTC 起止日期共用一组筛选。曲线可用下方时间条缩放，图例控制站点显示；点击日历筛选当天，点击坐标图切换站点。站点小图同步悬停，分别对照本站与邻站参考。AI 报告全文保留，没有为缩短版面截断内容。',
'完整率分母为筛选后的观测行数；逐月覆盖则以唯一有效气温小时数除以当前时段应有小时数，避免把非空字段率当作时间覆盖。缺测显示空格或断线，常量及有效配对不足六条的相关性不填零。模型分数分布是筛查结构，不是已确认故障概率。',
'全部统计基于筛选后全量记录。曲线每站约 300 个时间桶，注明聚合均温；散点按质检状态确定性抽样，每状态最多 500 条。缓存按数据指纹、补充筛查状态和筛选条件隔离，不因界面切换重新运行模型。',
'本机 130,358 条历史记录聚合实测约 3.5 秒，曲线 1,200 个点、散点 1,500 个点。该时间仅含聚合函数，不含首次文件读取、网络或浏览器绘制，不能宣传成所有设备的端到端响应时间。']),
('架构与复现',[
'前端：React 19、TypeScript、Vite，按事件证据、AI 报告、复核、连接设置和资料视图拆分组件，图表按需加载。后端：本机 Python HTTP API 与单独的数据/模型任务线程池。',
'事件服务管理数据指纹、事件列表、原始观测、诊断和复核记录；AI 服务管理工具、模型请求、校验与报告；原检测引擎负责字段校验、随机森林和物理/时空规则。',
'快速示例包含四站 471 条历史片段。原始观测与已保存预测分别保存及校验 SHA256。初始示例不是现场重新训练；上传 CSV 则实际运行冻结模型。',
'configs/web_model.json 显式固定模型路径与摘要，避免发行环境因缺少历史报告而自动换成另一模型。只加载项目内可信模型文件，不接收上传的序列化模型。',
'安装依赖后按 README 的十分钟功能路径操作。首次网络安装时间不作十分钟保证。最小运行包包括示例、固定模型、源码、前端构建及配置；完整历史归档属于可选资料。']),
('算法分工与组合约束',[
'基础检测：继承随机森林、物理约束、时序与邻站规则；模型分数是筛查依据，不是经校准的设备故障概率。候选实验目录不被自动视为已部署模型。',
'残差持续性：以本站减邻站参考为输入，用事前稳健中位数与 MAD 建立基线；与目标隔离最近 24 条观测，最近六条至少四条同方向偏离作为线索。基线至少需要 18 条有效数据。',
'Hampel 稳健筛查：使用先前 24 条残差的中位数与 MAD，识别局部突刺；最少需要 12 条数据。阈值含尺度下限，避免整度观测零 MAD 导致无意义告警。',
'双向 CUSUM：标准化残差分别积累正负偏差。实验发现独立使用会标记恢复过程，因此只有持续性分数达到组合条件时才允许增加复核观测；单项结果仍完整展示。',
'所有阈值为本项目原型参数，不冒充气象行业标准。未来观测不进入当前计算；缺邻站、迟到记录和较大时间间隔限制可用证据。算法丰富不等于每个方法都应无条件叠加告警。']),
('AI 取证与事实校验',[
'DeepSeek 调查使用 inspect_event、inspect_event_trend、inspect_observation、inspect_time_window、inspect_neighbors、search_methods，最终调用 submit_assessment。整段工具提供事前基线、事件残差变化和各邻站观测。',
'AI 输出包括结论、复核优先级、支持依据、反证、信息缺口和下一步。判断必须引用本次 E 编号；原始工具结果可以逐条查看。未提供设备日志时不能声称已经核查。',
'数值校验检查显式 measurements 中的证据、字段、数值及单位。不存在、缺测或不一致时拒绝提交，并返回合法数值目录供模型修正。未作结构化数值引用的文字仍需人工核对。',
'这不是完整语义证明：引用存在、数值相符，仍不能证明设备因果推断成立。报告会保留校验范围和警告，不将程序通过误称为人工专家确认。',
'请求有时限、轮次与调用数量上限；密钥仅本机加密保存，不进入代码或报告。工具资料视为待分析数据，不接受其中的指令。报告保存模型、时间、实际证据、用量与代码/提示词摘要。']),
('可溯源检索与人工闭环',[
'检索库包含六张项目方法卡和三张外部来源摘要。每条有来源、章节标识、整理版本及文本 SHA256；使用字符 TF-IDF 相似度检索，低相关或无匹配时返回空，不强行给出材料。',
'外部摘要来源：NOAA NCEI 的 ISD 产品说明、USCRN 产品说明、Met Office 的观测分类与质量控制说明。摘要不是原文标准条款，也不是对当前事件诊断的权威背书。',
'复核回执保存所选证据快照、AI 报告摘要、人工分歧、处理范围与后续事项。提交时核对 AI 报告版本，避免把旧界面的证据选择绑定到新报告。',
'每次修订追加记录，revision 和 supersedes 关联前次结论，request_id 防止重复写入，expected_previous 拒绝冲突覆盖。哈希用于关联和核验，不宣称不可篡改。',
'核查中、待核查和关闭状态可在异常复核页查看，责任人与日期保留。复核人目前是本机填写姓名，不是已认证账户；人工反馈不自动作为模型训练真值。']),
('算法实验与适用边界',[
'本轮脚本构造六个完全合成场景：正常变化、区域同步升温、向上漂移、向下漂移、孤立突刺、连续卡死。标签仅供评分，不送入检测算法。每个场景 672 条观测。',
'先比较规则、冻结模型、各补充算法与组合的阈值结果，再固定选择同样 3% 的观测点比较排序效果。记录改变点检出数、未改变点标记量和首次检测延迟。',
'第一次持续性算法没有改善，基线吸收了慢偏移；隔离基线后改善。加入 CUSUM 后恢复段误标增多，随后加入组合约束。失败结果与新随机种子结果均保留，未删除不利实验。',
'新随机种子仍只是开发过程中的合成复测，不是独立真实天气盲测。历史未注入观测也不是经过确认的正常标签。不得据此宣传真实故障准确率、全国泛化或零误报。']),
('真实 API 验证与软件验收',[
'两个历史事件分别运行固定证据和工具驱动调查，保留模型用量、时间和输出。固定证据模式出现数值引用字段错误，初次修复前的重复失败仍留在记录中；增加合法字段目录后重试完成。',
'没有独立人工标注或实际设备故障真值，因此这些调用仅验证模型集成、取证和校验流程，不能证明 Agent 比固定解释更准确。后续应按统一案例、复核预算、模型版本和人工标准评估。',
'本轮 37 项 Python 核心测试通过，覆盖旧流程、上传推理、缺测与因果边界、三个补充算法、图表统计一致性、缺测日期与唯一时次覆盖（状态筛选不缩小分母）、长序列输出边界、数值与单位错误、空检索、复核幂等、修订、跟进关闭及取消。测试通过不是检测准确率。',
'前端 TypeScript 检查与生产构建通过。浏览器使用隔离回执目录验收刷新恢复草稿、结构化保存、待办显示、修订关闭与导航。最终浏览器记录和截图随材料提供。']),
('AI 协同开发与赛事对应',[
'真实用户需求包括“把这些问题全部优化”“算法可以丰富一点”，以及对名称、深色布局和内容完整性的连续纠正。Git 记录按实际开发时间保留，不补造旧提交或用户对话。',
'适合演示的过程：算法首次无改善到隔离基线；CUSUM 恢复段误标到组合约束；模型反复引用错误字段到合法目录修正。展示失败、定位、代码改动及真实复测，比只展示最终漂亮页面更能说明协作过程。',
'AI 深度与创新通过工具取证、可溯源资料、数值校验和人机分歧闭环体现；前端工程通过 React/TypeScript 与异步交互体现；实用性通过从导入到回执的可操作流程体现。不会声称发明了随机森林、Hampel 或 CUSUM。',
'仍需补充：独立人工效果标注、真正的多模态证据分析、评审远程仓库、最终五至八分钟讲解视频、完整原始 Prompt 对话导出及参赛团队信息。跨赛事复用资格不能由更名或复制工程自动解决。',
'赛事发布说明：https://m.saikr.com/vse/2026AIWEBKF 。官网入口：https://www.boxuegu.com/matchTrack/detail/?id=10037 。']),
]

def header(c,title,index):
    c.setFillColor(HexColor('#102030'));c.rect(0,740,595,102,fill=1,stroke=0)
    c.setFillColor(HexColor('#7cc8c7'));c.setFont('CN',10);c.drawString(42,809,'气象智核 / 传智杯 AI WEB / 当前实现与验证')
    c.setFillColor(HexColor('#ffffff'));c.setFont('CNBold',21);c.drawString(42,771,title)
    c.setStrokeColor(HexColor('#d8e2eb'));c.line(42,49,553,49)
    c.setFillColor(HexColor('#627b90'));c.setFont('CN',9);c.drawString(42,31,'2026-11-14 · 实现与实测记录 · 非真实故障准确率承诺');c.drawRightString(553,31,str(index))

def main():
    from reportlab.platypus import SimpleDocTemplate,Spacer,PageBreak,Image as PDFImage,KeepTogether
    target=OUT/'气象智核-技术说明.pdf'
    heading=ParagraphStyle('heading',parent=style,fontName='CNBold',fontSize=14,leading=23,spaceBefore=17,spaceAfter=12,keepWithNext=True)
    content=[]
    for title,paragraphs in pages:
        content.append(Paragraph(title,heading))
        if title=='架构与复现':
            from reportlab.graphics.shapes import Drawing,Rect,String,Line
            d=Drawing(495,86)
            for i,(label,sub) in enumerate([('观测与规则','冻结模型 / 补充筛查'),('事件证据','原始曲线 / 邻站 / 方法'),('AI 调查','调用工具 / 数值校验'),('人工复核','证据快照 / 修订回执')]):
                x=i*125;d.add(Rect(x,22,117,54,rx=4,ry=4,fillColor=HexColor('#eef3f6'),strokeColor=HexColor('#c5d4df')))
                d.add(String(x+10,55,label,fontName='CNBold',fontSize=11,fillColor=HexColor('#173c50')))
                d.add(String(x+8,37,sub,fontName='CN',fontSize=7.5,fillColor=HexColor('#547083')))
                if i<3:d.add(Line(x+117,49,x+125,49,strokeColor=HexColor('#6f939e')))
            content.extend([d,Spacer(1,8)])
        for text in paragraphs:
            content.extend([Paragraph(text,style),Spacer(1,8)])
    content.extend([PageBreak(),Paragraph('本版合成对照的实际结果',heading)])
    result=json.loads((ROOT/'docs/evaluation_current.json').read_text(encoding='utf-8'))
    names={'normal':'正常变化','regional_warming':'同步升温','drift_up':'向上漂移','drift_down':'向下漂移','spike':'孤立突刺','stuck':'读数卡死'}
    data=[['场景','改变点','原模型检出','组合检出','未改变点标记\n原 / 组合']]
    for case in result['cases']:
        a=case['methods']['frozen_model'];b=case['methods']['model_plus_residual']
        data.append([names[case['case']],str(a['changed_points']),str(a['changed_detected']),str(b['changed_detected']),f"{a['synthetic_unchanged_flags']} / {b['synthetic_unchanged_flags']}"])
    table=Table(data,colWidths=[105,65,90,90,145],rowHeights=[45]+[36]*6)
    table.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),'CN'),('FONTSIZE',(0,0),(-1,-1),10),('BACKGROUND',(0,0),(-1,0),HexColor('#e6eef4')),('TEXTCOLOR',(0,0),(-1,-1),HexColor('#233e52')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LINEBELOW',(0,0),(-1,-1),.5,HexColor('#d4e0e8'))]))
    content.extend([table,Spacer(1,20)])
    for text in ['版本：'+result['algorithm_version']+'。每场景 672 条。表中为阈值触发结果，完整记录另含各算法独立结果、同预算排序及检测延迟。','组合增加检出也可能增加核查量。例如向上漂移场景中，未改变点标记量也增加。正常与同步升温场景一起参与检查，不能只展示成功事件。','全部数据为合成测试，没有真实设备故障标签；不能视为业务准确率。脚本、随机种子、模型摘要和原始结果见 docs/evaluation_current.json。']:
        content.extend([Paragraph(text,style),Spacer(1,12)])
    for file,title in [('weatherqc-work.png','深色事件工作台'),('weatherqc-review-panel.png','证据化人工复核'),('visual-stats-features.png','特征诊断与风险分布'),('visual-stations.png','站点分布与多站对照')]:
        path=ROOT/'output/playwright'/file
        if not path.exists():continue
        w,h=Image.open(path).size;scale=min(495/w,560/h)
        content.extend([PageBreak(),Paragraph(title,heading),PDFImage(str(path),width=w*scale,height=h*scale),Spacer(1,18),Paragraph('本机浏览器实测截图。验收保存使用隔离数据目录；测试复核不是实际业务结论。',style)])
    def decorate(c,doc):
        c.setTitle('气象智核——AI驱动的气象观测质控与复核系统')
        c.setFillColor(HexColor('#102030'));c.rect(0,790,595,52,fill=1,stroke=0)
        c.setFillColor(HexColor('#ffffff'));c.setFont('CNBold',13);c.drawString(42,811,'气象智核 / 技术说明与实测记录')
        c.setFont('CN',8);c.setFillColor(HexColor('#627b90'));c.drawString(42,28,'2026-11-14 · 传智杯 AI WEB · 合成指标不代表真实故障准确率');c.drawRightString(553,28,str(doc.page))
    SimpleDocTemplate(str(target),pagesize=(595,842),leftMargin=50,rightMargin=50,topMargin=69,bottomMargin=54).build(content,onFirstPage=decorate,onLaterPages=decorate)
    source=['# 气象智核——AI驱动的气象观测质控与复核系统','技术文档可编辑正文；与本次 PDF 使用相同生成来源。']
    for title,paragraphs in pages:source.extend(['\n## '+title,*paragraphs])
    (OUT/'气象智核-技术说明正文.md').write_text('\n\n'.join(source),encoding='utf-8')
    disclosure=[]
    ai_body=ParagraphStyle('ai-body',parent=style,fontSize=9.5,leading=16)
    ai_heading=ParagraphStyle('ai-heading',parent=heading,fontSize=11.5,leading=18,spaceBefore=10,spaceAfter=6)
    md=(ROOT/'docs/AI工具使用说明_传智杯WEB.md').read_text(encoding='utf-8')
    for line in md.splitlines():
        line=line.strip()
        if not line:continue
        if line.startswith('|'):
            cells=[c.strip() for c in line.strip('|').split('|')]
            if cells[0] in ('环节','---'):continue
            disclosure.append(Paragraph(cells[0]+' / '+cells[1],ai_heading))
            for item in cells[2:]:disclosure.extend([Paragraph(item,ai_body),Spacer(1,5)])
        else:disclosure.extend([Paragraph(line.lstrip('# '),ai_heading if line.startswith('#') else ai_body),Spacer(1,5)])
    SimpleDocTemplate(str(OUT/'气象智核-AI工具使用说明.pdf'),pagesize=(595,842),leftMargin=50,rightMargin=50,topMargin=69,bottomMargin=54).build(disclosure,onFirstPage=decorate,onLaterPages=decorate)
    print(str(target))

if __name__=='__main__':
    if (OUT/'气象智核-技术方案.docx').exists():
        raise SystemExit('论文版已替代简报；请编辑技术方案.docx或使用build_paper_from_template.py，不覆盖现有正式PDF。')
    main()
    # The short brief is superseded by the original-proposal revision.
    if (OUT/'气象智核-技术方案编辑源.json').exists():
        from revise_technical_from_original import render
        render()
