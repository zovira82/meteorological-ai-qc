# 气检 · 传智杯 AI WEB 版

独立开发副本，建立于 2026-11-06。由原气检主工程复制 app/src/configs/models/data/reports/docs/tests/scripts，再添加独立 React Web 前端与 DeepSeek 调查智能体。原 AIC 项目和提交材料没有被替换。

## 打开

**当前主入口：双击 `打开气检网页版.bat`，访问 http://127.0.0.1:18538 。**
直接修改原系统副本的智能质检与异常复核页，保留首页、站点对比、使用指南、统计分析及全部实验资料。不使用嵌套网页或另一套系统承载主流程。

操作：体验示例或导入 CSV → 智能质检内查看自动归组的事件 → 配置 DeepSeek → 调查当前事件或优先调查一批事件（3/5/10/20 个）→ 核对证据 → 原异常复核页保存事件处理结论。可随时切换“逐条观测”使用原有曲线和记录流程。

同站连续疑点按不超过 3 小时的间隔归组，天气候选与其他异常分开；分组不是故障真值。AI 必须完成事件、观测、时间、邻站和方法五类取证。报告按数据哈希隔离恢复；硬约束始终优先。可取消未开始任务，调查中可切换页面。回执关联事件范围和 AI 报告哈希，人工与 AI 的分歧单独记录。尚未配置密钥进行真实接口验证。

这是原 Streamlit 系统的浏览器运行入口，尚不是全部页面重写完成的 React 版，也未发布到公网。服务记录 `tmp/original-web.json`，日志 `tmp/original-web.stderr.log`。与原 AIC 工程的 8505 端口及数据目录独立。

两个“打开气检…”批处理均打开同一主入口 18538。之前的 React 原型源码保留供开发参考，不作为交付入口。

### 记住模型连接

在“智能质检 → 模型连接设置”输入密钥，勾选“记住本机连接”后保存。再次打开浏览器或重启服务会自动读取。已配置时输入框保持为空即可保留原密钥；可以更新模型或清除本机保存的连接。保存设置不会发送模型请求。

密钥通过 Windows DPAPI 加密，配置存于当前用户的 `%LOCALAPPDATA%/QijianAIWeb/`，按工程路径隔离，不进入工程压缩包、Git 或报告。更换 Windows 账户、电脑或工程路径后需要重新配置。仍兼容本机 `.env` 与环境变量；本机保存的连接优先。

研判页右栏显示结论、摘要、判断边界和优先核查项。完整文本、全部依据与原始引用位于下方通栏“完整研判报告”，展开时加载；下载报告保留全部内容。

## AI 是如何参与核心流程的

冻结随机森林与物理/时空规则作为候选发现层；DeepSeek 负责规划事件调查、选择检查工具和窗口、查阅项目方法资料、综合反证形成质检判断并重新确定人工复核优先级。工具读取截止事件结束时刻可获得的证据。五类工具检查完成且每条判断引用有效证据编号，系统才接收结构化结论。

工具：`inspect_event`、`inspect_observation`、`inspect_time_window`、`inspect_neighbors`、`search_methods`、`submit_assessment`。方法检索使用中文字符 TF-IDF 相似度，知识库是项目方法卡片，未冒充权威规范库。工具结果与模型输出分开保存。界面展示取证动作及输出，不展示模型内部思维过程。

上限：每条最多 8 轮请求、20 次工具调用；逐请求超时、总流程时间检查与结构化结果验证。外部模型失败时显示失败，不补写假结论。模型仅建议复核，不能覆盖原始读数。

## 真实性与验证状态

本次已完成前后端代码与离线流程测试；未配置实际 DeepSeek 密钥，尚无真实 API 调用效果或相对于旧模型的性能增益结论。测试中的脚本化模型响应仅验证工具调度与校验逻辑，不代表 DeepSeek 输出。

引用检查保证证据编号存在，不自动证明每句自然语言被证据蕴含，仍需人工审核。原模型的历史实验、注入故障与已查看过的数据范围沿用原报告说明，不包装为新的盲测结果。

## 开发与复现

Python 3.12。换电脑执行 `setup_web.ps1` 安装项目内依赖。主入口 `app/streamlit_app.py`，原页面逻辑在 `app/qc_workspace.py`，事件工作流在 `app/event_workspace.py`，分组在 `event_engine.py`，AI 工具调度在 `agent.py`，原引擎在 `src/qijian/`。主系统无需另行构建 Node 前端。

```
.venv\Scripts\python.exe -m pytest tests/test_web_agent.py tests/test_events.py tests/test_ai_review_order.py tests/test_native_events.py -q
.venv\Scripts\python.exe launch_original.py
```

当前未实现公网多用户账号、访问配额和部署认证；不要直接把本机 HTTP 服务绑定公网。若进入公开部署，需要单独完成该环节。比赛所需 5–8 分钟视频、≤30 页 PDF 和真实 API 效果评估仍需基于最终测试版本制作。

规则：https://www.boxuegu.com/matchTrack/detail/?id=10037
DeepSeek Tool Calls：https://api-docs.deepseek.com/guides/tool_calls/
DeepSeek API：https://api-docs.deepseek.com/
