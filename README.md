# 气检 · 传智杯 AI WEB 版

独立开发副本，建立于 2026-11-06。由原气检主工程复制 app/src/configs/models/data/reports/docs/tests/scripts，再添加独立 React Web 前端与 DeepSeek 调查智能体。原 AIC 项目和提交材料没有被替换。

## 打开

**当前主入口：双击 `打开气检网页版.bat`，访问 http://127.0.0.1:18538 。**
这里保留首页、智能质检、异常复核、站点对比、使用指南、统计分析，以及项目总览、历史案例、技术机制、实验评估和数据溯源。在这套完整流程中新增 AI 研判页，直接使用当前载入的观测数据。

操作：体验示例或导入 CSV → 进入 AI 研判 → 配置 DeepSeek → 选择最多 5 条观测 → 开始研判 → 查看引用证据 → 进入原异常复核页保存结论。真实模型报告按数据哈希保存、恢复；AI 优先级参与待复核表排序，硬约束异常始终排在前面。任务在后台执行，切换页面不会中断。尚未配置密钥进行真实接口验证。

这是原 Streamlit 系统的浏览器运行入口，尚不是全部页面重写完成的 React 版，也未发布到公网。服务记录 `tmp/original-web.json`，日志 `tmp/original-web.stderr.log`。与原 AIC 工程的 8505 端口及数据目录独立。

## React / AI 试验版

以下是先前开发的独立试验入口，目前没有覆盖完整原系统，不作为当前主入口。

本机双击 `打开气检AI网页版.bat`，浏览器访问 http://127.0.0.1:18537 。新版本使用独立 `.venv`。后台服务 PID 在 `tmp/web.pid`，日志在 `tmp/web.stderr.log`。目前为本机版，不是已经公开部署的在线服务。

1. 点击“体验历史资料”，读取已保存的四站质检结果；或导入 CSV，实际运行冻结模型。
2. 在 AI 质检调查页填入 DeepSeek 密钥。密钥仅保存在本机进程内存，重启需重新填写。也可复制 `.env.example` 为 `.env` 后填写；该文件不得提交仓库。
3. 选择 1–5 条观测并启动 AI 调查。会向 DeepSeek 发送相关观测、邻站和方法片段，产生 API 费用。不会上传整个资料文件。
4. 查看工具调查证据、带引用的判断、反证、不确定性和核查建议；按 AI 优先级进入人工复核。
5. 下载调查报告、检测 CSV 与复核回执。重启后重新载入同一资料，可查看已落盘的调查与人工回执。

## AI 是如何参与核心流程的

冻结随机森林与物理/时空规则作为候选发现层；DeepSeek 负责规划调查、选择检查工具和窗口、查阅项目方法资料、综合反证形成质检判断并重新确定人工复核优先级。工具读取截止观测时刻可获得的证据。四类工具检查完成且每条判断引用有效证据编号，系统才接收结构化结论。

工具：`inspect_observation`、`inspect_time_window`、`inspect_neighbors`、`search_methods`、`submit_assessment`。方法检索使用中文字符 TF-IDF 相似度，知识库是项目方法卡片，未冒充权威规范库。工具结果与模型输出分开保存。界面展示取证动作及输出，不展示模型内部思维过程。

上限：每条最多 8 轮请求、20 次工具调用；逐请求超时、总流程时间检查与结构化结果验证。外部模型失败时显示失败，不补写假结论。模型仅建议复核，不能覆盖原始读数。

## 真实性与验证状态

本次已完成前后端代码与离线流程测试；未配置实际 DeepSeek 密钥，尚无真实 API 调用效果或相对于旧模型的性能增益结论。测试中的脚本化模型响应仅验证工具调度与校验逻辑，不代表 DeepSeek 输出。

引用检查保证证据编号存在，不自动证明每句自然语言被证据蕴含，仍需人工审核。原模型的历史实验、注入故障与已查看过的数据范围沿用原报告说明，不包装为新的盲测结果。

## 开发与复现

Python 3.12，Node.js 20.19+。换电脑执行 `setup_web.ps1` 安装项目内依赖并构建前端。源码入口 `server.py`、`agent.py`、`web/`；原引擎在 `src/qijian/`。

```
.venv\Scripts\python.exe -m pytest tests/test_web_agent.py -q
npm run build
.venv\Scripts\python.exe server.py --open
```

当前未实现公网多用户账号、访问配额和部署认证；不要直接把本机 HTTP 服务绑定公网。若进入公开部署，需要单独完成该环节。比赛所需 5–8 分钟视频、≤30 页 PDF 和真实 API 效果评估仍需基于最终测试版本制作。

规则：https://www.boxuegu.com/matchTrack/detail/?id=10037
DeepSeek Tool Calls：https://api-docs.deepseek.com/guides/tool_calls/
DeepSeek API：https://api-docs.deepseek.com/
