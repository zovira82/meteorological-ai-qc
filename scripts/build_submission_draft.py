"""Generate a factual current-version technical PDF; no invented evaluation results."""
from pathlib import Path
import json
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'提交材料';OUT.mkdir(exist_ok=True)
pdfmetrics.registerFont(TTFont('MicrosoftYaHei','C:/Windows/Fonts/msyh.ttc',subfontIndex=0))
pdfmetrics.registerFont(TTFont('MicrosoftYaHeiBold','C:/Windows/Fonts/msyhbd.ttc',subfontIndex=0))
body=ParagraphStyle('body',fontName='MicrosoftYaHei',fontSize=11,leading=21,textColor=HexColor('#34465b'),wordWrap='CJK')
pages=[
('项目概述与当前状态',[
'观测有据：AI协同气象异常复核工作台。目标赛道为传智杯 AI WEB 网页开发挑战赛。本文件是 2026 年 11 月 14 日的技术说明草稿，与当前实际实现对应，不是已经通过组委会审核的最终材料。',
'系统面向气象观测复核人员。连续异常读数被整理成事件，用户查看本站、邻站和规则证据，AI 调用工具提出解释与后续检查建议，再由人工保存处理结论。原始观测始终保留。',
'沿用气检的检测引擎、历史观测和深色完整页面。按用户要求，正式入口维持 http://127.0.0.1:18538/。本轮白色 React 原型未采用，不宣称主系统已完成 React 重写。',
'本轮交付新增：471 条快速示例、证据弹窗、完整事件观测、计算摘要、复核草稿、幂等提交、修订关联与版本冲突检查。多案例真实模型评估及最终讲解视频尚未完成。']),
('需求、场景与操作流程',[
'核心问题：异常值不一定是设备故障。区域天气变化、观测精度、缺测、时空差异都可能产生疑点。只看固定阈值或模型分数无法解释全部情况，复核人员需要查看多个来源。',
'用户路径：从首页体验示例或导入 CSV，在智能质检选择事件，检查本站与邻站曲线；发起 AI 调查后核对支持依据、反证和信息缺口；进入异常复核，填写处理结论、复核人和依据；保存后下载回执。',
'事件分组规则：同站非保留记录按不超过三小时的间隔归组，天气候选与其他异常分开。分组是减少重复查看的组织方式，不是已经确认的设备故障。',
'系统保留首页、智能质检、异常复核、站点对比、使用指南、统计分析和五个实验资料页面。新增能力直接接入原界面，不使用 iframe 或跳转另一套工作台。']),
('资料来源与演示边界',[
'基础资料继承原气检四站历史归档，覆盖 2023 年 1 月至 2026 年 9 月。快速示例截取 2023 年 12 月 18 日至 22 日，共 471 条记录、四个站点。',
'原始片段与预测片段分别保存为 observations.csv、predictions.csv；manifest.json 记录来源路径、来源文件 SHA256、片段 SHA256、行数和时间范围。提取脚本可在完整归档存在时重建片段。',
'快速示例读取已有冻结检测结果，不伪装为现场重新计算。预测特征可能使用片段之前的上下文，因此仅上传片段重新检测不保证得到完全相同的结果。原始归档 time_utc 与导入规范 time 的字段差异已在脚本中明确处理。',
'历史疑点没有已确认设备故障标签。模拟注入实验与真实观测分开解释，不把模拟指标当真实故障检出率。缺测保持空值，图表不将缺测填成零。']),
('系统架构与继承关系',[
'当前结构：Streamlit 深色主页面负责导航与交互；event_engine.py 管理事件、范围和回执；agent.py 执行 DeepSeek 工具调查；src/qijian 提供原检测算法与字段校验；connection_store.py 管理本机 Windows 加密配置。',
'事件工作区使用局部刷新，导出按需生成；首页快速示例减少首次读取全历史数据的负担。完整历史资料与统计、对比页面继续保留。',
'本轮从气检_传智杯_AI_WEB_20261106 独立复制，继承 8 次真实 Git 提交及工作区来源记录。AIC 原工程与原提交材料不修改。复制的已保存 AI 报告保留生成时间，不计作新版重新评估。',
'工程仍需补齐远程评审仓库及发布清单。主系统沿用 Streamlit，对 WEB 赛道现代前端工程能力的展示存在限制，不能通过材料措辞掩盖。']),
('AI 调查、证据与可控性',[
'DeepSeek 可调用 inspect_event、inspect_observation、inspect_time_window、inspect_neighbors、search_methods，最终通过 submit_assessment 提交结构化结果。事件模式必须完成五类取证，结论须引用已存在的 E 编号。',
'工具按事件结束时刻限定取证，不使用未来观测。时间窗口、工具数量和请求轮数有上限。模型错误或证据校验失败时显示失败，不生成虚假成功结论。',
'inspect_event 返回程序计算的计数、时间跨度、温度及邻站残差极值。界面同时提供完整事件成员观测。点击 AI 依据编号可打开当次工具结果和参数；方法检索可显示返回的方法卡内容。',
'判断包含结论、复核优先级、支持依据、反证、不确定性及下一步。当前引用校验不能证明每句自然语言都被证据支持；逐句数值与语义自动核验尚未完成。方法库为六张项目说明卡的 TF-IDF 检索，不是权威规范库。']),
('人工复核、草稿与修订',[
'草稿以数据指纹与事件 ID 隔离，切换事件或页面时保留已提交到界面状态的输入。草稿位于浏览器会话对应的服务端状态，不承诺在服务重启后恢复未保存内容。',
'回执包含事件范围、复核人、判断依据、人工结论、AI 结论及一致性评价、数据 SHA256 与 AI 报告 SHA256。保存结论不回写原始观测。',
'同一请求标识重复提交返回原回执，避免重试产生重复记录。复用标识但更换内容会被拒绝。旧草稿若对应事件已有新复核，系统要求核对最新版本后再保存。',
'修订以追加记录保存，revision 标记版本，supersedes 指向被修订的回执，previous_sha256 关联写入顺序。哈希用于核验和关联，不宣传为无法篡改的安全保证。']),
('测试结果与未验证项',[
'本轮 18 项核心测试通过，涵盖事件归组、因果边界、引用校验、模拟传输调度、无密钥失败、缺测保持、复核幂等、修订冲突、数据隔离及原界面保存流程。测试中的脚本化模型响应不代表真实 DeepSeek 效果。',
'AppTest 已依次运行首页、智能质检、异常复核、站点对比、使用指南、统计分析、项目总览、历史案例、技术机制、实验评估及数据溯源，未出现页面异常。快速示例载入为 471 条。运行耗时以导航验收 JSON 为准，该值不是浏览器点击延迟指标。',
'继承版有一份 live_model=true 的保存报告。本轮没有新增付费模型调用，不据此宣称准确率提升。后续应冻结案例、模型版本和提示词，对比原规则模型、固定证据解释和工具调查，记录事实错误、引用、耗时、token 与人工修改。',
'尚未完成：新机器完整安装计时、三条完整核心 Prompt 原始对话导出、真实业务试用、最终 5–8 分钟讲解视频和公网部署。']),
('AI 协同开发与真实记录',[
'本轮遵循实际时间提交，不补造旧提交或对话。原始来源为 Codex 聊天“排查气检项目修改问题 (3)”。过程索引列出真实用户反馈、对应代码及验证状态，索引本身不冒充原始对话导出。',
'29f74ff 记录独立基线和演示提取；提取中发现原始字段为 time_utc，随后修正。9bd10c6 增加复核幂等、修订和数值摘要。1b38216 将新增能力集成回用户指定的深色完整系统。',
'曾制作白色 React 原型，用户明确否定后停止作为正式入口。保留这段调整记录，说明需求理解与产品取舍，不把未采用原型描述为正式交付。',
'此前真实反馈还包括长报告布局、API 记忆和左侧导航无响应。相关修复提交保留在继承历史中。最终视频应展示真实原话、diff 和测试输出，并由参赛者解释代码。']),
('复现、提交与后续计划',[
'本机打开：双击 打开观测有据.bat，访问 127.0.0.1:18538。启动脚本核验进程所属工程，不停止其他项目。准备环境：Python 3.12，执行 setup_observatory.ps1 安装锁定依赖。正式主入口不要求 Node 构建。',
'连接设置支持本机 Windows 账户加密保存，配置位于用户目录，密钥不进入 Git、PDF、录屏或报告。新工程路径隔离；如没有可迁移的已保存配置，需要在界面重新填写。',
'正式材料应包含可供评审访问的 Git 仓库、README 与环境配置、5–8 分钟 1080p 普通话视频，以及不超过 30 页 PDF。视频分镜已同步准备。跨赛事复用许可仍待组委会明确，不以改名或另建目录代替许可。',
'官方参考：传智杯 WEB https://www.boxuegu.com/matchTrack/detail/?id=10037；AIC 智慧气象 https://www.aicomp.cn/tracks/tracks-5/4914.html。优先完成真实模型小样本验证、浏览器验收和提交材料一致性核对，再考虑可选功能。'])]


pages.insert(5,('观测证据与完整原文阅读',[
'根据用户明确选择的专业紧凑方向，事件采用列表行；筛选、连接设置、批量调查与导出集中在工具栏。右侧以完整分析、全部依据、反证与核查三个标签保留报告原文，不再按字符数截断。人工复核位于下方完整宽度区域。',
'气温与本站减邻站参考的温差使用一致 UTC 时间范围。点击气温点可同步查看该时刻的本站读数、邻站参考和温差，也可用时间选择器定位。悬停时间采用 UTC 文本，避免浏览器按本地时区偏移。缺测不填零，超过 90 分钟的观测间隔断开显示。',
'引用定位只采用工具结构化输出中的时间，限制在当前可见历史范围内。方法说明等没有观测时间的引用不制造定位。蓝色标记表示实际引用范围，不声称自动验证自然语言判断成立；原始证据弹窗提供工具返回、观测表与计算数值。',
'新增测试检查完整分析的末尾、完整边界和所有依据都保留；检查缺测、间隔、UTC 对齐及证据定位范围。浏览器实测曲线点选、引用定位和原始证据弹窗；900 像素宽窗口采用纵向布局。未新增付费模型调用，不把交互改进表述为模型准确率提升。']))

def main():
    target=OUT/'观测有据-技术说明-同步草稿.pdf'
    c=canvas.Canvas(str(target),pagesize=(595,842))
    c.setTitle('观测有据：AI协同气象异常复核工作台 / 技术说明草稿')
    for index,(title,paragraphs) in enumerate(pages,1):
        c.setFillColor(HexColor('#0e1d30'));c.rect(0,740,595,102,fill=1,stroke=0)
        c.setFillColor(HexColor('#6bc5bf'));c.setFont('MicrosoftYaHei',10);c.drawString(42,809,'观测有据 / 传智杯 WEB / 当前实现说明')
        c.setFillColor(HexColor('#ffffff'));c.setFont('MicrosoftYaHeiBold',21);c.drawString(42,771,title)
        y=707
        for text in paragraphs:
            paragraph=Paragraph(text,body);_,height=paragraph.wrap(511,680)
            if y-height<65:raise RuntimeError('Page overflow: '+title)
            paragraph.drawOn(c,42,y-height);y-=height+23
        c.setStrokeColor(HexColor('#dbe3eb'));c.line(42,49,553,49)
        c.setFillColor(HexColor('#7a8da2'));c.setFont('MicrosoftYaHei',9);c.drawString(42,31,'2026-11-14 · 同步草稿 · 未完成真实 AI 多案例评估');c.drawRightString(553,31,str(index))
        c.showPage()
    for filename,title in [('dark-home.png','原深色首页'),('dark-events.png','原页面中的事件复核')]:
        image=ROOT/'output/playwright'/filename
        if not image.exists():continue
        c.setFillColor(HexColor('#19354d'));c.setFont('MicrosoftYaHeiBold',20);c.drawString(42,790,title)
        from PIL import Image
        w,h=Image.open(image).size;scale=min(511/w,660/h)
        c.drawImage(str(image),42,100,width=w*scale,height=h*scale)
        c.setFont('MicrosoftYaHei',9);c.drawString(42,65,'本机浏览器实测截图；沿用用户指定的完整深色界面。');c.showPage()
    c.save()
    print(target)

if __name__=='__main__':main()
