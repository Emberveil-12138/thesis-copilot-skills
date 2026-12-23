# 科研写作｜保真改写：AI 特征如何改得更好（`ai-e194e609`）提交说明

## 一、好任务（问题定义、边界与迁移价值）
科研稿件进入编辑圈定修改阶段后，真正困扰作者和编辑的并非“识别哪句像 AI”，而是**如何在清理空泛套话、趋势重报与机械句式的同时，做到零事实失真、零研究状态偷换、零引文错位、零未编号段落误改**。通用大模型裸改极易在两类场景翻车：一是对本已清晰的表述“为了改而强改”（如工程可行性报告中的 `C01E01` 陷阱）；二是在压缩多性状生态学结果或英文语码转换论文时，顺手删掉例外项、零模型基线、自述与互动序列的界限，或把拟验证方案拔高为已完成实证。

本作品由作者开源项目 `thesis-copilot-skills`（MIT 协议）中的 `academic-style-calibrator` 专项重构升级而来：彻底剥离了原仓库对单一中文硕论语体和第三方检测器阈值的耦合，补齐了纯标准库 `.docx` 正文/表格（含嵌套与 3 列表格）/文本框/域代码/批注/黄色高亮（含 `w:highlight` 与 `w:shd` 扩展色域）与只读哈希解析、官方 `input.json` 相对路径与 SHA-256 自动校验、中英双语五重确定性保真门禁（含模态等价类计数差与高亮硬门禁）、`NO_EDIT_KEEP` 克制不改门、Molecular Facts 事实/语篇解耦、高亮跨度确定性核验与锚定原文的成对复核闭环。

- **明确不处理的情况（Out of Scope）**：
  1. 不执行整篇未圈定稿件的自由润色、大幅增删论点或跨章节结构重写；
  2. 不编造缺失实验数据、统计值、样本量或参考文献（缺证据处仅标注待作者补充并置 `PARTIAL`）；
  3. 不处理扫描版图片/PDF OCR 或直接修改二进制 `.docx` 原文件样式排版（仅输出可直接贴回的纯文本/Markdown 改稿与核对表）；
  4. 不以“绕过第三方商业 AI 检测器阈值”为目标而牺牲正式学术语域（严禁口语化）。

## 二、好作品（架构设计、复用方法与 S1–S4 双轨证据索引）
整体工作流采用「**确定性高亮解析 → Molecular Facts 事实/语篇解耦与高亮优先结构改写 → 五重硬锁门禁（含模态等价类与 `UNRESOLVED_HIGHLIGHT` 跨度核验） → Phase 2.5 锚定原文成对抽检与单轮局部修复 → 原子契约落盘**」五阶段闭环，将每案例模型请求控制在 **5–12 轮**（与 `config.model_settings.max_turn_budget = 12` 一致，远低于 64 轮上限），在突破单轮改写保守天花板（R3/V1）的同时严控配对运行方差（V4）。

| S 项维度 | 设计证据（50%） | 行为证据（50%） |
| :--- | :--- | :--- |
| **S1 诊断与保真改写（30 分）** | `SKILL.md`（Molecular Facts 解耦、3 级门与 Phase 2.5 锚定原文成对抽检）、`references/rewrite_playbook.md`、`references/semantic_criteria.md`（含学术 X 级永不改清单）、`references/c03_english_and_c01e01_rules.md` | `tests/smoke_test.py`、`tests/adversarial_test.py`（隐藏 B 运行日志由评测平台生成） |
| **S2 证据与边界保护（30 分）** | `references/academic_rewrite_guardrails.md`、`scripts/lock_extractor.py`、`scripts/fidelity_guard.py`（五重硬锁 + 模态等价类计数差 + `NO_EDIT_KEEP` 高亮硬门禁 + `UNRESOLVED_HIGHLIGHT` 跨度核验 + `map_cites` 全文召回） | 确定性五重硬锁审计报告 `guard_report.json` 与 72 项阻断/放行及 8 段端到端 `COMPLETED` 断言 |
| **S3 输入与复用（20 分）** | `scripts/parse_docx.py`（支持 `input.json` 相对路径与单文件 `--docx` 两种入口，输出高亮优先 `extracted_brief.md` 防 8K 裁剪，扩展 `FFC000`/`FFFFE0` 黄底纹识别）、`config/rewrite_config.schema.json`、`config/default_config.json`、`README.md` | 合成 `C01` 目录结构与 3 列表格/文本框/只读批注端到端解析回执 |
| **S4 复现与记录（20 分）** | `SKILL.md` 加载/依赖/模型与随机设置（`temperature <= 0.2`, `top_p <= 0.9`）、`.docx` SHA-256/guard/result 证据链与状态枚举、`references/output_contract.md`、`scripts/write_result.py` | `m02_p01/00_self_check_manifest.json` + `m02_p01/synthetic_demo/` 完整五要素合成演练记录 |

- **零第三方依赖**：全部脚本基于 Python 3.9+ 标准库实现（`zipfile`、`xml.etree.ElementTree`、`re`、`hashlib`、`json`、`unicodedata`、`difflib`）。
- **如何复用到新案例（3 步）**：
  1. 准备目标 `.docx`（带 `E01`–`E0N` 编号或黄色高亮）及可选自定义 `config.json`（可配置 `preserve_terminology`、`locked_ranges.custom_regex`、`allow_no_edit_keep` 等）；
  2. 运行 `python3 -B scripts/parse_docx.py --docx <your_paper.docx> --case-id <ID> --out work/extracted.json --brief-out work/extracted_brief.md`（若为比赛格式则用 `--input-json <case/input.json>`）；
  3. 按 `SKILL.md` Phase 1–4 完成高亮优先改写、确定性门禁与 Phase 2.5 成对复核后，运行 `python3 -B scripts/write_result.py` 产出 `result.json`、`replacement_draft.md` 与 `fidelity_checklist.md`。
- **一键本地全量验证（加 `-B` 防止生成 `.pyc`）**：
  - `python3 -B tests/smoke_test.py`
  - `python3 -B tests/adversarial_test.py`

## 三、好效果（实际完成的验证与已知失败模式）
- **实际执行并通过的本地验证**：
  - `python3 -B tests/smoke_test.py`（7/7 通过，含 DSH 8,192 字符裁剪模拟与全脚本 stdout ≤3,000 字符门禁）：覆盖中英双语 `.docx` 解析、`NO_EDIT_KEEP` 与五重硬锁拦截、原子 `result.json` 契约、Harbor 纯文本零 `.pyc` 门禁以及官方 `input.json` 相对路径与 SHA-256 闭环。
  - `python3 -B tests/adversarial_test.py`（72/72 通过）：覆盖 72 条对抗与误报回归用例，包含 `NO_EDIT_KEEP` 高亮硬门禁、模态等价类部分丢失拦截（删 `拟` 留 `待冻结` 触发 `BLOCK` 且放行 `拟`→`计划`）、纯数据句零 `SURFACE_EDIT_SUSPECTED` 误报与 `UNRESOLVED_HIGHLIGHT` 精准捕获、合并平行趋势引文不误报（保持 `COMPLETED`）、`FFC000`/`FFFFE0` 黄底纹识别以及 8 段中英混合端到端 `COMPLETED` 全链路回归。
- **公开材料边界说明**：本次通过 `playground task download --challenge-id ai-e194e609` 下载的公开数据包（`paper2arm-task-ai-e194e609-34be03f4` v1）仅包含 `C01/C02/C03` 的 `input.json` 与 `common/` 公共说明，未随包提供 `P01_公开开发案例.docx`；本包严格遵循真实性约定，仅在 `m02_p01/synthetic_demo/` 提供明确标注为**合成演练样本（非官方赛题输出）**的 M02 复现样例，不编造未运行的 P01 输出或基准分数。
- **已知失败模式与局限**：
  1. **隐含语义漂移**：若改写未触发显式数值/引文/模态词变化，但通过隐喻或主宾语互换改变了深层因果归因，正则层可能漏检，需依赖 `SKILL.md` 的 Phase 2.5 成对 Q1 核对与人工对 `fidelity_checklist.md` 原改对照表的复核；
  2. **跨段落长程逻辑**：单段独立门禁无法校验跨 `E0X` 段落间的术语全局一致性（需借助 `config.author_requirements.preserve_terminology` 显式锁定）；
  3. **复杂 Word 对象**：嵌入图片中的文字（需 OCR）、OMML 复杂公式树（`m:oMath`）及宏字段无法由纯标准库 XML 完整还原为纯文本，遇到时应在 `uncertainties` 中标注人工复核。
