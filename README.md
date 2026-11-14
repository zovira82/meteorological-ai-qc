# 气象智核——AI驱动的气象观测质控与复核系统

传智杯 AI WEB 独立版本，2026-11-14 更新。继承原气检检测引擎及真实 Git 历史；原 AIC 工程和提交材料未修改。

## 打开系统

双击 `打开气象智核.bat`，或执行 `.venv\Scripts\python.exe launch_observatory.py`。
正式地址仍为 **http://127.0.0.1:18538/**。当前主流程为 React + TypeScript 深色网页，直接调用 Python API，不嵌入 Streamlit。原 Streamlit 页面作为历史实现保留，可通过 `launch_legacy.py` 单独在 18540 查看，不作为本赛道主入口。

## 10 分钟功能复现路径

前提：Python 3.12；首次依赖安装需网络，下载耗时不计入且不保证 10 分钟完成。源码构建需要 Node/npm；发行包包含 dist 时只运行 Python 即可。

1. 执行 `powershell -ExecutionPolicy Bypass -File setup_observatory.ps1`；源码版本会安装前端依赖并构建。
2. 双击 `打开气象智核.bat`，进入首页点击“体验示例”。载入四站冬季 471 条历史观测及已保存结果。
3. 智能质检选择事件；切换“原始观测 / 整段分析”，查看本站和邻站曲线、残差及三个补充算法的证据。
4. 可点击“多算法补充筛查”，执行残差持续性、Hampel 和双向 CUSUM。新增的是待复核线索，不是故障标签。
5. 模型连接中配置 DeepSeek，可勾选 Windows 本机加密记住。密钥不进入 Git、报告或浏览器存储；保存设置本身不调用模型。
6. 点击 AI 调查；查看完整分析、全部依据、反证与核查。引用按钮展开实际工具结果。停止操作在当前 API 请求返回后生效。
7. 人工复核选择至少一项实际核对证据，填写结论、复核人和依据；有分歧时填写原因。待跟进事项需负责人及日期，关闭需核查结果。
8. 保存后到“异常复核”查看待办，回到事件追加修订；导出回执、检测结果与事件清单。原始观测不改写。

未配置 API 仍可复现导入、筛查、曲线、人工复核和导出，不伪造 AI 报告。姓名为本机填写，未实现账户认证。

## 统计分析与站点对比

统计分析恢复时空图谱、特征诊断、异常分布三个分组，共用站点、状态、UTC 日期筛选。支持时间条缩放、图例显隐、日历点击、热力格悬停和图表数据下载。站点页包含经纬度示意、多站轨迹以及同步悬停的本站/邻站小图。首页保持简洁入口。

图表聚合与原始记录分开：统计使用全量筛选记录，曲线每站约 300 个时间桶，散点按状态最多 500 条，页面注明口径。缺测不补零；月度覆盖按唯一有效小时计算。性能实测见 `docs/analytics_performance.json`。

## 算法和 AI

- 冻结随机森林与时空/物理规则。`configs/web_model.json` 显式固定模型路径与摘要，避免发行包缺少历史报告而悄然切换模型。
- 残差持续性：最近 6 条的同方向偏离，与隔离最近 24 小时的事前稳健基线比较。
- Hampel：使用先前 24 条残差的中位数与 MAD 筛查局部突变。
- 双向 CUSUM：累积正负偏差。实验发现恢复段误标，故不独立加入队列，必须得到持续性证据支持。
- 缺测、迟到观测及超过 90 分钟的间隔不会被当作完整连续证据；分数不是故障概率。
- DeepSeek 调用事件、整段趋势、原始观测、时间窗口、邻站及资料检索工具。数值校验检查指定字段、值和单位；不宣称验证全部自然语言语义。
- 检索含 6 张项目方法卡与 3 张带官方来源链接的摘要，有内容哈希和版本，无匹配时返回空。尚非大规模行业知识库。

## 验证与复现命令

```powershell
npm.cmd run build
.\.venv\Scripts\python.exe -m pytest tests/test_analytics.py tests/test_upgrade.py tests/test_event_visuals.py tests/test_native_events.py tests/test_observatory.py tests/test_events.py tests/test_web_agent.py tests/test_v6_console_engine.py -q -p no:cacheprovider
.\.venv\Scripts\python.exe scripts/evaluate_web_upgrade.py --seed-base 202611440
```

`docs/evaluation_current.json` 是 6 个完全合成场景的实际结果，包含各算法独立结果、组合结果、相同 3% 复核预算和检测延迟。既往失败/迭代结果保留在 `docs/evaluation_*v*.json`。这些不是独立真实天气盲测或真实设备故障准确率。

`docs/live_ai_evaluation.json` 记录真实 DeepSeek 固定证据/工具调查及失败重试；没有独立人工标签，不能据此证明 Agent 更准确。再次执行 `scripts/evaluate_live_ai.py` 会调用付费 API 并生成新记录。

浏览器验收使用隔离端口 18541、临时回执目录，不污染实际复核记录。草稿保存在当前浏览器本地；正式回执、修订和证据快照写入 `data/event_reviews`。

## 数据、发布与材料

最小运行包需 `data/web_demo`、显式固定模型、configs、src、Python 后端、dist 和依赖清单。完整历史归档为可选本机资料，不能声称仅克隆仓库即可运行全部旧实验。模型为本项目可信文件，不接收用户上传的 pickle/joblib。

`提交材料/气象智核-技术方案.docx` 与同名 PDF 为按原 Word 论文风格修订的27页版本，含31幅图；`气象智核-技术说明.pdf` 同步为同一PDF。可直接编辑Word，正文见 `气象智核-论文版正文.md`。旧编辑JSON仅作为此前整理稿及部分段落输入，不能单独重建当前版式。绘图代码、历史来源与模板依据见 `docs/绘图来源与排版依据.md`；自动重排脚本需要该索引记载的原Word只读模板。团队姓名、学校、报名编号以本赛道实际报名信息填写；不沿用 AIC 编号。

仍待完成：独立人工标注的真实效果评估、最终 5–8 分钟讲解视频、评审可访问的远程仓库、真实多模态证据分析。原始 Prompt 对话导出尚未齐全，开发索引不冒充原始对话。跨赛事复用资格须按赛事答复确认。

