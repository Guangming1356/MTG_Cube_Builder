# MTG_Cube_Builder · 万智牌 Cube 助手

[English](README.en.md) · 中文

用中文或英文界面构筑 Cube，检查费用曲线、互动、终结与指挥官支持，再用自动轮抓、组牌和 Forge AI 实战提出改进。

0.2.27 增加英文界面、可配置轮抽规则、官方 Vintage Cube 参考牌表和第三方去除评估。当时的版本尚未接入 Vintage 实战学习。

0.2.28 扩展中英文切换与报告下载，AI 顾问按所选语言回答；部分词条由离线机器翻译辅助，用户文字和原始牌面规则保留原文。

0.2.29 新安装默认英文并保留已有语言选择；Vintage 轮抽改按施放颜色组牌，并参考有来源的选牌数据。详见 [项目持续目标](cube_ai/docs/PROJECT_GOALS.md) 与 [Vintage 轮抽说明](cube_ai/docs/VINTAGE_DRAFT.md)。

0.2.30 增加传统轮抽牌组的 Forge 两人对局；不支持的牌组只跳过相关配对，保留原牌。传统对局不会混入三人 Commander 模型。

0.2.31 为 Vintage 等传统轮抽增加独立的实战学习。每批新对局结束后自动检查，报告中可选择“更新传统轮抽模型”重新核验。只有通过独立验证的模型才能参与构筑。单独轮抽会评估牌组，不产生实战样本。

0.2.32 在允许组合技的 Vintage 轮抽中增加 Painter’s Servant 和 Grindstone 的配合判断。轮抽报告分别统计同时抓到、同时入组和单独入组的次数。[查看固定种子对照与局限](cube_ai/docs/VINTAGE_DRAFT.md)。

## 普通玩家从这里开始

1. 打开 [最新版本下载](https://github.com/Guangming1356/MTG_Cube_Builder/releases/latest)。
2. 在 **Assets** 中下载 `MTG_Cube_Builder-Windows-x64-*.zip`。
3. 完整解压后，双击 **启动Cube助手.exe**。
4. 选择玩法、Bracket 强度和偏好，生成或载入牌表。

**请下载 Windows 便携包。GitHub 自动提供的 Source code 压缩包是开发源码，不含运行环境和完整卡牌数据。**

便携包支持 Windows 10/11 64 位，内置 Python、Java、Forge 与卡牌快照，无需自行安装运行环境。离线可生成、审计、轮抓及实战；AI 服务按各用户自己的账户配置。

请通过上方“最新版本下载”获取已完成便携验收的版本。主分支可能包含后续开发代码；源码对应的依赖包校验值见 `distribution/archive.json`。

## 功能

- Commander / EDH 与传统 Cube 构筑，Bracket 1–5 和同档强度微调。
- 检查指挥官、颜色身份、角色密度、费用曲线、修色与终结手段。
- 三人 EDH：每组 15 张，每人依次取 2 张，三人取过后弃 9 张；每人抓 60 张。自选抓到的牌并自由补基本地，实战导出 60 张含指挥官。
- Forge 原生 AI 对局，保留真实引擎日志，按训练、候选选择与独立验证推进。
- 较新版本提供并行、常驻引擎、缓存、阶段计时、暂停/继续/强制结束，以及按剩余内存动态安排对局。具体功能以对应版本为准。
- 0.2 便携版提供可关闭的 Forge 模式说明兼容修复，按引擎版本隔离缓存、测速和学习；构建源码、许可证及验证范围见兼容说明。
- 0.2.1 增加经过原生解析检查的同名替代牌支持、较小内存测速配置，以及保留终结牌的实验组牌对照；详情见 [本轮优化记录](cube_ai/docs/OPTIMIZATION_20261022.md)。
- 0.2.2 改善工作区恢复、部族依赖显示和并行内存说明；个人偏好模型按特征版本与目标牌库检查后使用。角色识别研究尚未切换默认生成器，详见 [优化与实验记录](cube_ai/docs/OPTIMIZATION_20261023.md)。
- 0.2.3 修正无正文 Java 异常的胜负判定，比赛缓存和实战学习核验原始日志，历史报告同时检查牌库；旧数据保留。
- 0.2.4 将高度相近的牌池与重复牌组隔离，按来源验证实战模型，并逐轮核对测速内存预算；详情见 [来源分组说明](cube_ai/docs/CUBE_FAMILY_VALIDATION.md)。
- 0.2.5 延后加载求解库，减少主服务内存；地牌预算统计避免重复扫描。本机固定条件首次构筑约快 19.8%，完整选牌保持一致；测量范围见优化记录。
- 0.2.6 修复测速参考自身不稳定时仍可能采用配置的问题；页面显示提前停止原因，区分阻挡声明显示顺序与真实事件变化。详见 [实测与修复记录](cube_ai/docs/OPTIMIZATION_20261027.md)。
- 0.2.7 默认排除需要支付 {C} 的牌，保留普通通用费用神器和无色法术力生产者，不单设无色指挥官色组；补地时检查指挥官缺少的五色来源。详见 [偏好与实测](cube_ai/docs/OPTIMIZATION_20261027_COLOR_POLICY.md)。
- 0.2.26 短暂断连后自动恢复等待已提交任务，不重复提交。详见 [任务重连验证](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.25 增加本地任务服务断开提示，连接恢复后自动刷新并恢复控制。详见 [连接恢复验证](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.24 修复断网时本地任务进度与暂停、结束按钮无法更新的问题。详见 [离线任务检查](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.23 按轮抓桌汇总实战反馈，避免同桌换座对局重复放大色组压力。详见 [统计口径说明](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.22 统一换牌反馈的色组口径，保留实际指挥官颜色统计。详见 [色组归属验证](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.21 修复 Forge 日志中牌名识别遗漏，改善对局反馈数据。详见 [真实日志对照](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.20 减少起手准备度重复计算；本机三种 200 桌轮抓场景中位耗时减少约 2%—8%，完整报告一致。详见 [性能测量](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.19 改善部分额外施放费用的曲线和起手估算，保留牌面法术力值。详见 [特殊费用估算与验证](cube_ai/docs/OPTIMIZATION_20261116.md)。
- 0.2.18 复用组牌时的同桌规则检查。本机 Bracket 3 的 200 桌流程中位耗时减少约 20.3%，完整报告与牌组一致，747 项回归通过。详见 [规则检查复用与四组对照](cube_ai/docs/OPTIMIZATION_20261115.md)。
- 0.2.17 准备度抽样不再改变后续轮抓；受控 200 桌流程约快 9.5%，500 桌汇总阶段 Python 分配峰值从 9.81 降至 0.32 MiB，724 项回归通过。详见 [随机流与批量统计](cube_ai/docs/OPTIMIZATION_20261115.md)。
- 0.2.16 修正费用准备度误判；本机 200 桌完整轮抓对照中位耗时减少约 8.8%，牌组内容保持一致，710 项回归通过。详见 [费用模型与计时](cube_ai/docs/OPTIMIZATION_20261115.md)。
- 0.2.15 修正指挥官资格和组牌选择，默认避开需要专门施放配合的指挥官；665 项回归、99 局原生对局检查通过。详见 [选择修正与实测](cube_ai/docs/OPTIMIZATION_20261115.md)。
- 0.2.14 修正严重进场代价牌的独立使用评分与 blink 标签，审计和单卡说明展示原因；31,061 张其它牌保持原结果，629 项回归通过。详见 [评分修正与36局对照](cube_ai/docs/OPTIMIZATION_20261115.md)。
- 0.2.13 刷新后保留构筑草稿、组牌方式、对局规模和并行数；即时与历史轮抓报告一致，未抽样的色组显示“尚无样本”。597 项回归通过。详见 [本轮操作体验优化](cube_ai/docs/OPTIMIZATION_20261114.md)。
- 0.2.12 在首页和实战页选择均衡费用 / 质量优先，普通轮抓、Forge 与导出使用同一设置；旧方案保持原行为，595 项回归通过。详见 [组牌集成与实测](cube_ai/docs/OPTIMIZATION_20261114.md)。
- 0.2.11 精简组牌对照界面，修复自定义费用偏好漏检和首次对局记录目录问题；完成 351 局策略对照。详见 [本轮改进](cube_ai/docs/OPTIMIZATION_20261114.md)。
- 0.2.10 使用紧凑牌库缓存；本机固定测试中读取约快 40%、累计加载与首次构筑约快 13.9%，减少读取峰值内存，牌张与构筑结果保持一致。详见 [验证报告](cube_ai/docs/OPTIMIZATION_20261027.md)。
- 0.2.9 减少生成时的重复筛选和评分计算；本机固定设置首次生成耗时降幅中位数约 16.8%，选牌与审计结果保持一致。详见 [验证报告](cube_ai/docs/OPTIMIZATION_20261027.md)。
- 0.2.8 修复未来再版印张导致旧牌被误排的问题；使用固定、离线的纸质发行依据，保留其他构筑限制。详见 [日期修复与验证](cube_ai/docs/OPTIMIZATION_20261027.md)。
- 可选多厂商 AI 接入；不要求配置 GPT 才能使用本地构筑功能。

## 历史版本

| 版本 | 主要变化 |
|---|---|
| [20261011](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.11) | 首个 Windows 便携版本 |
| [20261015](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.15) | 多服务 AI 接入版本 |
| [20261015-r2](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.15-r2) | AI 接入与构筑规划修复 |
| [20261015-r3](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.15-r3) | 并行实战与评估规模设置 |
| [20261015-r4](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.15-r4) | 常驻 Forge、结果缓存、批量评分与实战学习 |
| [20261015-r5](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.15-r5) | 候选并行比较、轮抓复用、阶段计时与机器测速 |
| [20261015-r6](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.15-r6) | 暂停、继续、强制结束与任务记录 |
| [20261015-r7](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.15-r7) | 按剩余内存动态安排对局、资源统计与并行上限修复 |
| [20261021 / 0.2](https://github.com/Guangming1356/MTG_Cube_Builder/releases/tag/v2026.10.21) | 完整牌库与候选内存优化、牌表分页和撤销、任务中断恢复、精确版本 Forge 兼容修复、实测资源配置与 GPU 清理 |

每个 Release 提供完整 Windows 便携包、`SHA256SUMS.txt` 和 `release-info.json`。每个标签的应用模块从对应原始便携包提取，并记录来源校验；版本历史为本次整理导入，不冒充原开发时期的 Git 提交。

## 开发者

仓库保存应用源码、知识库、文档和最新版本的测试/构建辅助工具。大型运行环境、完整卡牌快照和个人使用数据不进入 Git。

使用 Python 3.13 或 3.14：

```powershell
python -m pip install -r requirements-dev.txt
python tools/setup_dev.py --zip <下载的对应版本便携包.zip>
python -X utf8 -m cube_ai serve
python -m pytest cube_ai/tests -q
```

`setup_dev.py` 校验对应版本的压缩包，并只提取牌库及 Forge/Java 运行环境。不会导入 AI 账户、密钥、偏好、牌表或旧对局。历史标签未补写不存在的早期测试，最新标签包含当前测试集。

## 使用与评估边界

卡牌快照和 Forge 实现不保证覆盖所有新牌。Forge AI 对多人政治、组合技及控制有驾驶偏差；少量机器人胜率不等于娱乐性或人类实战强度。Bracket 是构筑体验目标；项目不认证 cEDH。

## 来源与隐私

分享包和 Git 源码不含个人 AI 配置、登录状态、密钥、原有牌表或对局历史。使用后的副本会产生本机数据；分享时使用 Releases 原始压缩包。

第三方来源、许可及完整对应源码在便携包内保留，仓库摘要见 [第三方说明](THIRD_PARTY_NOTICES.md)。本仓库的默认访问权限为私人；是否公开由仓库所有者决定。

## 维护整理

历史版本的便携包继续保留在 Releases。主分支已移除完成任务的一次性迁移工作流、迁移脚本、硬编码旧任务的排错脚本；应用模块与历史标签不受影响。开发辅助工具及重新构建所需依赖见 [工具说明](cube_ai/tools/README.md)。

## 0.2 发布与后续实测

本轮包括刷新恢复、任务结果恢复、牌表分页与撤销、空闲退出，以及轮抓、缓存和任务进程的速度/内存改进。方法、数据与边界见 [持续优化记录](cube_ai/docs/OPTIMIZATION_20261016.md)。另有均衡候选分配、长日志分析和任务状态内存优化；组牌策略已完成两组冻结对照，但未达采用门槛，默认组牌保留。可用[组牌方式对照](cube_ai/docs/DECK_POLICY_STUDY.md)和[异常复现](cube_ai/docs/NATIVE_DIAGNOSTICS.md)自行检查，重复诊断不会当作新学习样本。性能变化不等于证明新 Cube 更强。

0.2 源码回归 321 项通过，独立 Windows 便携包完成启动、离线轮抓、暂停/继续和重启恢复验收；报告见 [便携验收](docs/PORTABLE_VERIFICATION.json)。新引擎获得 698 局正常比赛，候选活动模型仍未超过原采用门槛，保留固定评分；最新方法、原生测速及发布核对见 [10 月 21 日续报](cube_ai/docs/OPTIMIZATION_20261021.md)。后续实验保持默认组牌与原有 Cube 不变。
