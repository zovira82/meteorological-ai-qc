# 观测有据：AI协同气象异常复核工作台

2026-11-14 独立副本；继承气检检测引擎及 8 次真实 Git 历史。原 AIC 与上一传智杯工程不修改。

## 正式入口

双击 `打开观测有据.bat`，打开 http://127.0.0.1:18538/ 。主界面继续使用原完整深色系统，原有 11 个页面保留。白色 React 原型未采用，不作为正式交付入口，18539 服务已停止。当前不能宣称主系统已完成 React 重写。

如果另一项目已经占用 18538，启动器会拒绝抢占；不要任意结束系统进程。当前电脑已由本副本接管这一地址，旧工程文件保持原样。

## 环境与复现

Python 3.12。新环境执行 `powershell -ExecutionPolicy Bypass -File setup_observatory.ps1`。安装依赖需要网络，耗时受网络影响，未承诺新机器 10 分钟内完成依赖下载。正式主系统不需要 Node。

安装后运行 `.venv\Scripts\python.exe launch_original.py`。首页“体验示例”读取四站冬季 471 条历史检测结果；在智能质检选择事件，查看曲线、完整事件观测和数值摘要。完整历史资料仍可从数据来源选择。

在“模型连接设置”配置 DeepSeek。保存连接本身不调用模型。Windows 可勾选记住本机连接；密钥加密保存在用户目录，不进入工程/Git/材料。若未配置，界面不会伪造 AI 结论。

调查完成后点击证据编号核对实际工具结果；进入异常复核填写结论、复核人和依据。已输入草稿按数据和事件隔离。保存生成回执，重复请求不重复写入；修订追加版本，不覆盖原始观测。

## 验证

`.venv\Scripts\python.exe -m pytest tests/test_event_visuals.py tests/test_native_events.py tests/test_observatory.py tests/test_events.py tests/test_web_agent.py -q -p no:cacheprovider`

`.venv\Scripts\python.exe scripts/check_native_release.py`

本轮上述核心测试 18 项通过；11 个页面 AppTest 导航通过。浏览器验收记录与截图在 docs 和 output/playwright。核心测试使用隔离临时目录，模拟模型输出不作为真实模型效果。

## 数据与版本

`data/web_demo/` 含 471 条历史原始观测、预测片段与 SHA256 清单。它继承历史特征上下文，不是现场重算；设备异常未确证，缺测不填零。完整历史目录为继承的本机资料，目前并非全部纳入 Git，不能只克隆仓库就声称完整 11 页面可复现。正式发布前仍需制作完整依赖资料清单和数据获取包。

`event_engine.py`：事件、幂等回执、修订关联。`evidence_metrics.py`：程序数值计算。`app/event_workspace.py`：深色原页面的证据弹窗和复核草稿。`agent.py`：DeepSeek 工具调查。`connection_store.py`：本机加密连接。

## 材料与真实状态

`提交材料/观测有据-技术说明-同步草稿.pdf`：根据当前实现生成。`docs/演示视频分镜与讲稿.md`：约 7 分钟录制计划，尚非最终视频。`docs/提交材料进度.md`：已完成与缺失项。`docs/真实开发记录索引.md`：原话与提交关联，不冒充原始聊天导出。

尚未完成：真实 AI 多案例评估、逐句语义/数值核验、三条完整原始 Prompt 链导出、最终讲解视频、远程评审仓库与干净新机器完整复现。跨赛事复用资格待组委会确认。

赛道：https://www.boxuegu.com/matchTrack/detail/?id=10037
## 当前界面与证据交互

事件采用紧凑列表；右侧“完整分析 / 依据 / 反证与核查”保留模型保存的全部原文，不按字数截断。点击气温点可查看该时刻读数，气温与本站减邻站温差共用 UTC 时间范围。点击“定位 E…”标记结构化证据中的实际时刻，“原始 E…”打开保存的工具输出。定位只是引用范围，不等同于核验 AI 解释正确。

界面视觉规范在 `app/event_theme.css`，图表与时间定位在 `app/event_visuals.py`；人工复核表单置于主面板下方。测试包含长文本末尾、全部依据、缺测断线、时间范围与原页面复核保存。
