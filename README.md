# 气象智核：AI驱动的气象观测质控与人机协同复核Web应用

气象智核是一个面向逐小时地面气象观测的端到端Web应用，内置全国10个区域、36个站点共1,177,887条历史气温观测档案（2023-01-01至2026-09-30），并将数据导入、双引擎异常筛查、时空证据对照、DeepSeek工具增强研判、多模态现场资料核对与版本化人工复核整合到同一工作流程。系统全程只读保留原始观测值，模型评分与AI结论仅用于辅助排序与证据组织，最终处理结论由人工结合多源证据确认留痕。

**参赛团队：**风气云禾队（云南大学，A组）

## 快速体验

[GitHub 仓库](https://github.com/zovira82/meteorological-ai-qc) · [运行依赖](requirements-web.txt) · [环境变量模板](.env.example) · [前端依赖锁](package-lock.json)

**从 GitHub 下载的评委请按方式三运行。** 方式一和方式二适用于另行提供的 Windows 便携包。三种方式任选一种。

启动后点首页「京津冀示例」，载入 2023 年 12 月 18 日至 22 日的历史质检结果。示例有 471 条观测，105 条待核查记录归为 21 个事件。打开「智能质检」，选北京大兴 12 月 21 日 14 时起的事件，点「最大偏差」。16 时 UTC 本站 −19.0 ℃，邻站参考 −8.5 ℃，温差 −10.5 ℃。可从「原始记录」核对，随后进入「人工复核」。该事件没有真实设备故障标签。

## 运行方式

### 方式一：完整作品文件夹一键启动（推荐）
保持外层 `启动网页.bat`、`launch.ps1` 与 `气象智核-网页源码.zip` 处于同一可写目录，直接双击外层 `启动网页.bat` 即可自动解压并在浏览器打开默认地址 `http://127.0.0.1:18538/`（若端口被占用，自动在 18538–18560 区间分配可用端口）。

### 方式二：单独解压源码压缩包启动
完整解压 `气象智核-网页源码.zip`（保持内层 `project` 与 `runtime` 同级目录关系），双击其中的 `启动网页.bat` 启动本地服务。

### 方式三：从源码仓库运行
已验证环境为 Windows、Python 3.12、Node.js 24 和 npm 11。首次安装需联网获取依赖。使用 PowerShell，若已下载源码，请直接从含 package.json 的目录执行最后两行。

~~~powershell
git clone https://github.com/zovira82/meteorological-ai-qc.git
cd meteorological-ai-qc
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_observatory.ps1
.\.venv\Scripts\python.exe .\launch_observatory.py
~~~

脚本使用 py -3.12 创建虚拟环境，安装 requirements-web.txt。缺少 dist/index.html 时自动执行 npm.cmd ci 和 npm.cmd run build。更新已有源码后请重新执行这两条前端命令。以后也可双击「打开气象智核.bat」。启动失败可查看 tmp/observatory.log。

### 环境变量与联网范围

- **无密钥可用的本地功能**：未配置模型密钥时，首页10区域36站档案浏览、CSV导入、本地异常筛查、17张交互统计图、站点对比与人工复核均可正常运行。
- **DeepSeek 模型配置**：点击右上角“模型连接”填写 DeepSeek API 密钥与模型名称（勾选记住后密钥经 Windows 本机加密保存，请勿将密钥写入代码或仓库），联网后即可启用 AI 事件调查、自然语言受限查询与图片识别（图片识别需所选模型支持视觉输入）。

也可在启动前设置环境变量，或将 [.env.example](.env.example) 复制为根目录下的 .env 后仅在本机填写。没有密钥时可跳过这一步。

| 变量 | 是否必填 | 用途 |
| --- | --- | --- |
| DEEPSEEK_API_KEY | 仅在线调用需要 | DeepSeek API 密钥，请自行配置，禁止提交 |
| DEEPSEEK_MODEL | 可选 | 默认 deepseek-flash，请选用账号可访问且支持目标功能的模型 |

本机记住的连接设置优先于环境变量，环境变量优先于 .env。切换密钥来源时，可在界面清除已保存连接并重启。保存连接本身不会请求模型。发起在线分析时，相应查询、证据或待识别图片会发送至 DeepSeek，请先移除敏感内容。内置巡检单仅供演示，人工核对转录不能证明设备故障。

## 核心功能模块

1. **首页全国档案与任务入口**：以交互式地球与底栏档案播放器浏览全国 10 区域、36 站、1,177,887 条历史气温，支持按观测截止日期回看 24 小时、3 天、7 天或 30 天并切换区域；一键载入京津冀四站 471 条冬季示例或导入自定义 CSV。
2. **智能质检与自然语言受限查询**：按异常事件组织可疑观测（同站、同大类、间隔 ≤3 小时自动归组），支持最大偏差定位、本站/邻站曲线对照、原始记录回查与整段残差趋势分析；自然语言查询将描述转为受限筛选条件并由本机确定性计算，不执行生成代码。
3. **工具增强AI研判与硬校验**：DeepSeek 通过 Function Calling 按需调用最多 7 类本地取证工具（资料取证需先人工确认），采用列式无损压缩将送入模型的证据文本字符缩短约 41.5%（实测由 20,472 字符降至 11,968 字符）；服务端确定性校验守卫逐项核对结构化引用的证据编号、字段、数值与单位，校验不通过时返回合法字段目录允许修正重试，且不覆盖已有正式报告。
4. **多模态现场资料核对**：上传现场照片或纸质巡检单先识别为草稿，有定位信息时可点选字段高亮原图对应区域，经人工核对确认并重新调查后纳入证据；内置“巡检单研判回放”为独立隔离的历史模拟案例。
5. **人工复核、统计分析与成果导出**：支持草稿自动恢复、人机分歧记录、revision 版本修订链、17 张联动统计图表、单事件规范 PDF 报告以及质检结果、事件清单和当前筛选图表数据导出。

## 技术架构

- **前端**：React + TypeScript + Vite（响应式多视图工作台，负责图表交互与采样结果展示）。
- **后端**：Python API（`server.py`、`event_engine.py`、`temporal_analysis.py`、`fusion_model.py`、`agent.py`、`assessment_guard.py`、`multimodal.py`、`case_pdf.py`）。
- **检测引擎**：主流程采用物理规则 + 时空支持门控 + 冻结随机森林主评分 + 精度感知卡死/漂移，可选叠加三类残差时序检测（隔离基线持续性、Hampel、带约束双向 CUSUM），另设独立四模型跨时段二层融合复查分支。

**数据流**　浏览器提交 CSV 或选取示例 → Python API 运行冻结模型或读取已有结果 → 按事件组织观测和邻站证据 → 可选的模型调查与引用检查 → 人工复核、修订与导出。项目沿用团队前期气象质控引擎，本仓库的 Web 入口为 launch_observatory.py。

[聚合性能记录](docs/analytics_performance.json) 中，后端本机聚合 130,358 条观测耗时 3.534 秒，返回 1,200 个曲线点和 1,500 个散点。计时未包含读取文件、网络传输和浏览器绘制。

## 验证与测试

开发测试环境可先安装 `pytest` 后运行核心测试（`npm.cmd run build` 已包含 TypeScript 类型检查）：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m pytest tests/test_case_pdf.py tests/test_multimodal_upgrade.py tests/test_image_alignment.py tests/test_example_vision.py tests/test_v6_console_engine.py -q -p no:cacheprovider
```

以上为 Web 核心回归测试。历史 Streamlit 测试另需安装 requirements-lock.txt 中的依赖。以下为已保存的实验记录，人工注入检出率不代表真实故障识别率，未注入的历史记录也可能存在异常。

- 跨时段与六模型对照记录见 `docs/model_comparison_20261115.json`（二层融合检出 38/48 段注入事件、未注入标记率 0.78%，同特征随机森林检出 34/48 段、未注入标记率 0.51%）。
- 合成场景对照记录见 `docs/evaluation_current.json`（向上漂移改变点检出由 0/47 升至 31/47、背景标记 7→12，正常与同步升温场景各保持 2→2）。
- 真实模型调用、列式压缩（−41.5%）与模拟巡检单链路验证见 `docs/multimodal_live_check.json`、`docs/multimodal_live_attempts.json` 与 `docs/document_impact_live_20261115.json`。

旧版截图和文档保留在历史目录中。当前 Web 功能及安装方式以本页和本届提交的技术报告为准。

## 目录结构（相对源码根目录）

| 路径 | 说明 |
| --- | --- |
| `web/`、`dist/`、`public/assets/domestic/` | 前端源码、生产构建产物与全国 10 区域 36 站历史档案 |
| `server.py`、`agent.py`、`assessment_guard.py`、`multimodal.py` | API 服务、7 工具 AI 研判、数值硬校验与多模态识别 |
| `event_engine.py`、`temporal_analysis.py`、`fusion_model.py`、`src/` | 事件归组、三类残差时序检测、多模型融合与主引擎 |
| `models/`、`configs/`、`data/web_demo/` | 冻结模型、配置摘要与京津冀四站 471 条演示数据 |
| `tests/`、`docs/` | 自动化测试脚本与实验验证记录 |
