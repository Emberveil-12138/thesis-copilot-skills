# thesis-copilot-skills

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-green.svg)](pyproject.toml)
[![Version: v1.2.1](https://img.shields.io/badge/version-v1.2.1-blue.svg)](CHANGELOG.md)
[![Tests: 17/17 Passing](https://img.shields.io/badge/tests-17%2F17%20passing-brightgreen.svg)](tests/test_suite.py)

面向中国高校本科/硕士毕业论文与开题报告的**全流程模块化 AI Agent Skill 套件**。

本项目**已基于兰州大学本硕官方 Word/LaTeX 模板（4 类原型）与 13 篇跨学科真实硕士论文（502,337 正文汉字）完成实证特化训练**，兰州大学本硕同学可开箱即用；其他高校与学科用户也能通过内置脚本，几分钟内提取本校模板与学科范文基线完成迁移。

> **学术诚信与合规免责声明**：本套件仅限用于使用者本人原创初稿的格式自动化体检、学术语体校准、参考文献闭环核验与多视角模拟预审。严禁用于 AI 代写、编造实验数据或伪造参考文献；L3 细节补全强制执行无源占位门禁（`[待作者补充]`）。使用者须严格遵守所在高校的学术规范与 AIGC 使用披露要求，并独立承担全部学术责任。

## 为什么做这个项目？四大真实痛点与工程解法

写毕业论文时，大家最常踩的坑不是“不会写字”，而是**格式反复返工、降 AI 越改越糟、文献对不上号、送审前没人帮你从多个角度排雷**。本套件采用**确定性 Python 脚本计算（低自由度）+ 隔离上下文多视角 LLM 审查（高自由度）**，逐个解决这四大痛点：

| 毕业论文真实痛点 | 传统做法为何失效 | 本套件的工程解法与实际作用 |
| :--- | :--- | :--- |
| **1. 高校模板烂、学院细则与国标打架**（假标题、固定行高裁图、三线表竖线） | 靠肉眼翻格式手册或让 AI 凭印象检查，漏项多、标准不统一 | **`thesis-template-kit`**：用 `extract_template.py` 自动逆向提取学校 `.docx`/`.cls`/`.tex` 模板规格，用 `audit_docx.py` 逐项代码扫描成稿（含图表题注连续性）；内置**四级冲突裁决策略**（学校规范 > 学院细则 > 模板本身 > GB/T 1.1-2020）与**生命科学/农学/生态/生信通用 48 条盲审清单** |
| **2. 降 AI 率陷入“越改越红”或“改成口语大白话”两难** | 换同义词/删标点对新一代神经检测器无效；硬写口语又会被导师直接打回 | **`academic-style-calibrator`（v1.2.1）**：基于**兰大 13 篇真实硕论**提炼出 **L1–L6 + D1–D3（脱红）+ G1–G6（进绿）** 规则与 3 个自动脚本，死守 **R1 零口语红线**，实测在 **100% 正式学术语体**下将同主题工科摘要从 **100% 红** 优化至 **0% 红 / 25.59% 橙 / 74.41% 绿（人工创作特征显著）** |
| **3. AI 乱编数据/缺参数，正文引文与文末参考文献对不上** | 纯聊天模型容易幻觉补数，人工逐条核对几十篇文献极易看花眼 | **L3 无源占位门禁 + `verify_references.py`**：原文缺参数/否决方案时强制输出 `[待作者补充]` 严禁编造，并由 `detect_academic_ai.py` 终稿清零检测；**两层文献核验**：本地脚本自动核验正文引文 ↔ 文末文献双向闭环、查重与 GB/T 7714-2015 标记，再由宿主 AI 借助联网检索核查文献真实存在性（DOI/Crossref/知网公开记录），离线环境下则提示人工复核 |
| **4. 送审前缺多角度把关，答辩现场被评委问懵** | 单个对话让 AI“帮我审一下”，往往一边夸一边给泛泛建议，抓不住真硬伤 | **`thesis-multi-review`**：启动**四视角隔离盲审**（自助建模的**导师视角**、**硕士盲审**、**本科抽检**、**答辩评委**；依赖宿主子代理实现隔离，单上下文宿主自动降级并显式提示），先跑 `precheck_integrity.py` 结构预检，再输出《盲审意见逐条修改对照表》与《10 分钟答辩 PPT 叙事骨架》 |

## 和同类工具 / 普通 Prompt 的核心差异

| 对比维度 | 普通 ChatGPT / DeepSeek 直接对话 | 市面纯降 AI Prompt / 改写工具 | 商业论文排版/降重平台 | **本套件（thesis-copilot-skills）** |
| :--- | :--- | :--- | :--- | :--- |
| **格式与文献检查** | 靠模型肉眼猜，极易漏查 | 无此能力 | 收费、黑盒且难适配学院细则 | **7 个确定性 Python 脚本本地精确扫描**，支持任意高校模板提取 |
| **降 AI 逻辑与语体** | 越润色 AI 味越重 | 多靠换词/口语化，易破坏学术规范 | 机器乱改导致语句不通、丢术语 | **13 篇兰大真实硕论基线 + D1–D3/G1–G6 规则**，100% 正式语体进绿区 |
| **多视角评审** | 单一上下文、容易客套敷衍 | 无此能力 | 无此能力 | **导师/硕士盲审/本科抽检/答辩评委四视角隔离校验** + 修改对照表 |
| **隐私与学术合规** | 易产生数据/文献幻觉 | 易篡改原始数据与统计结论 | 需上传全文到第三方商业服务器 | **7 个体检脚本全本地离线运行**（不上传第三方商业平台；AI 润色与评审仅与你自选的模型交互），MIT 开源 + `[待作者补充]` 防造假门禁 |

## 已完成兰州大学模板与语料特化（支持其他高校一键迁移）

- **兰州大学开箱即用**：内置 **4 份兰大官方模板规格 JSON**（本科 Word、本科 LaTeX、本科开题报告、硕士论文）与 **9 份兰大跨学科脱敏风格基线**（涵盖经管、大气地理、数理信息、生物草学生态、人文社科、刑法、公管、社会学）。
- **其他高校 1 分钟迁移**：非兰大模板可直接选用最接近的学科基线启动，建议把本校官方模板与 **2–3 篇与研究方向相关的优秀范文**喂给 AI（**建议所有使用本套件的人都选择 2–3 篇与自己研究方向相关的优秀范文，让 AI 学习其结构和方法**），让它调用 `extract_template.py` 和 `profile_exemplars.py` 自动优化和适配，生成本校/本方向专属规格与风格基线，也可按需修改 Skill 本体代码。

## 一句话让 AI 一键安装（零配置推荐）

把下面这段话直接发给你的 AI 编程/办公助手（支持主流 Agent：**WorkBuddy、DeepSeek Harness、Claude Code、Cursor 等**），让它自动拉取仓库、安装依赖、配置 Skill 与 `profiles/` 目录并跑通自检：

```text
请帮我安装 GitHub 仓库 https://github.com/Emberveil-12138/thesis-copilot-skills 中的全部 4 个毕业论文 Skill：
1. 克隆仓库并安装 Python 依赖（pip install -e ".[dev]"）；
2. 将 skills/ 下的 4 个目录与仓库根部的 profiles/ 目录一并配置到我当前平台对应路径（WorkBuddy 桌面端为 ~/.workbuddy/skills/，CodeBuddy CLI 为 ~/.codebuddy/skills/，Claude Code 为 ~/.claude/skills/，Cursor 为 .cursor/skills/，或当前工作区根目录）；
3. 运行 pytest -q（或 python tests/test_suite.py）验证全部 17 项单元测试通过后告诉我怎么开始使用。
```

### 装完后直接复制这 4 句就能用

- **全流程总控**：“用 `thesis-orchestrator` 帮我按规范体检这份毕业论文草稿，并给出分阶段修改计划。”
- **高校模板与格式体检**：“用 `thesis-template-kit` 提取我上传的学院模板，并扫描我的 `.docx` 草稿找出页边距、标题样式、三线表和图表题注连续性问题。”
- **正式语体降 AI 味（不写口语）**：“用 `academic-style-calibrator` 对这段论文/摘要先出改前诊断报告（含 L1–L6、D1–D3 与 G1–G5 绿区指标），我确认后再改写。”
- **多角度隔离盲审与预答辩**：“用 `thesis-multi-review` 先核验正文引用与参考文献双向闭环，再分别从**导师视角、硕士盲审视角、答辩评委视角**做隔离预审，输出逐条修改对照表。”

## 实证消融结果：100% 正式学术语体下的“红 → 橙 → 绿”跃迁

针对同主题信息学科正式摘要（基于外部第三方检测器腾讯朱雀 `2026-11-26` 的 4 阶段实测记录；注：外部检测器模型会随版本更新波动，具体效果因学科与底稿而异），`academic-style-calibrator` 通过控制变量消融实验验证了**不靠口语化硬降、严格守住正式学术语体（R1 == 0）**的规律：

| 对照阶段（同主题 100% 正式工科摘要） | AI 特征（红） | 疑似 AI（橙） | 人工特征（绿） | 核心变量与工程发现 |
| :--- | :---: | :---: | :---: | :--- |
| Round 4（v1.1.0 过拟合对照） | 100% | 0% | 0% | 将长正文标点均值硬套到短摘要导致反效果 |
| 样本 C（仅清标点与套话词） | 100% | 0% | 0% | 证伪“纯靠删标点/换词降 AI”的表层方案 |
| 样本 D（引入 **D1–D3 语篇规则**） | 21.19% | 78.81% | 0% | 破除自造缩写堆叠与句尾收益对称（**脱红杠杆**） |
| **样本 E（v1.2+：D1–D3 + 兰大语料 G1–G6）** | **0%** | **25.59%** | **74.41%** | 核心词锚定 + 句长爆发度 + 非对称段长 + 舒展汉语 + 阻力/边界写实（**进绿杠杆，人工创作特征显著**） |

## 系统架构

```mermaid
flowchart LR
    U[用户论文/模板输入] --> O[thesis-orchestrator<br/>轻量总控路由]
    O --> T[thesis-template-kit<br/>模板逆向提取 + Word格式体检]
    O --> S[academic-style-calibrator<br/>L1-L6 / D1-D3 / G1-G6 绿区校准]
    O --> R[thesis-multi-review<br/>文献核验 + 4视角隔离盲审 + 答辩包]
    T --> J1[(style_spec.json<br/>format_audit.json)]
    S --> J2[(style_profile.json<br/>ai_audit.json)]
    R --> J3[(ref_audit.json<br/>revision_plan.md)]
```

## 核心模块（4 个独立可安装 Skill + 7 个确定性脚本）

1. **`skills/thesis-template-kit`**（模板逆向提取、冲突裁决与 Word 自动体检）
   - `extract_template.py`：支持长文档 `.docx`、表单型开题表 `.docx`、LaTeX `.cls` 三类原型，自动捕获“假标题”“固定行高裁切”等烂模板陷阱（默认脱敏 `source_file` 文件名防隐私外泄）。
   - `audit_docx.py`：对照 `*.style_spec.json` 确定性只读扫描论文 `.docx` 的页边距、标题样式绑定、小于 1.0 倍行距、三线表竖线违规与图表题注编号连续性，并输出 `expected`/`actual`/`auto_fixable` 字段。
   - 内置 **4 级冲突裁决策略**（学校规范 > 学院细则 > 模板本身 > GB/T 1.1-2020）与**生命科学/农学/生态/生信通用 48 条盲审规范清单**（`profiles/discipline_life_sci_agronomy_48.md`）。
2. **`skills/academic-style-calibrator`**（L1–L6 + D1–D3 + G1–G6 正式学术语体校准）
   - `preprocess_typography.py`：L1 确定性清除中英/中数手工盘古空格（自动保护 SI 单位、图表编号与 Markdown 标题）、开启 Word 原生 `autoSpaceDE`/`autoSpaceDN` 并统计非引用括号。
   - `profile_exemplars.py`：原生支持本地知网加密 `.pdf`（`pypdfium2` → `pdftotext` → `pypdf` 自动降级）与 `.docx`/`.md`，提取脱敏纯统计基线（零原文、零 PII）。
   - `detect_academic_ai.py`（v1.2.1）：支持 `.docx`/`.md`/`.txt`，内置 L1–L6 门禁、R1 零口语语域红线、A1–A13 / B1–B7 检测、D1–D3 语篇防套路门禁、G1–G5 绿区语料指标，以及 `l3_placeholder_gate`（终稿 `[待作者补充]` 残留清零检测，配合协议层 L3 无源占位约束使用）。
3. **`skills/thesis-multi-review`**（双层参考文献核验、4 视角隔离盲审、自助导师画像与答辩包）
   - **4 大不同角度隔离校验**（支持子代理隔离的宿主上严格分上下文执行，单上下文宿主自动降级并显式提示）：
     - **导师视角**：通过 `rubrics/advisor_persona_builder.md` 自助构建你专属的导师画像（默认保存在项目外 `~/.thesis-copilot/local_my_advisor.md`，防止误提交至个人论文 Git 仓）；
     - **硕士盲审专家视角**（`rubrics/spot_check_master.md`）：按双盲评审标准核查创新点、工作量、方法闭合度与结论边界（生科/农学/生态/生信方向可联动 `profiles/discipline_life_sci_agronomy_48.md`）；
     - **本科抽检专家视角**（`rubrics/spot_check_undergrad.md`）：按教育部本科论文抽检指标严查选题、结构、规范与逻辑硬伤；
     - **答辩委员会评委视角**（`rubrics/defense_committee.md`）：模拟现场追问，提前输出高频刁钻问题与应答要点。
   - **2 个确定性本地脚本**：`precheck_integrity.py`（字数下限、顺序引用跳号、可选学科禁用词预检）与 `verify_references.py`（第一层纯离线脚本：核验正文引用 ↔ 文末参考文献双向闭环、查重与 GB/T 7714-2015 格式标记）+ **第二层 AI 联网真伪核查**（当宿主 Agent 开启联网能力时，由 AI 联网检索 DOI/Crossref/知网公开记录交叉核对题名、作者、年份与真实存在性，拦截“格式工整但编造”的文献；无联网环境则自动提示人工复核）。
   - **答辩与修改配套模板**：《盲审意见逐条修改对照表》（`revision_response_template.md`）与《10 分钟本硕答辩 PPT 叙事骨架》（`defense_ppt_blueprint.md`）。
4. **`skills/thesis-orchestrator`**（轻量端到端总控路由）
   - 按“模板提取与体检 → L1–L6/G1–G6 语体校准 → 参考文献核验与 4 视角隔离预审 → 答辩修改包”串联工作流。

## 实证数据：13 篇兰大硕士论文跨学科基线（502,337 正文汉字）

仓库 `profiles/exemplars/` 内置 9 份完全脱敏的统计基线 JSON（仅含匿名统计量，原文 PDF 已由 `.gitignore` 严格屏蔽），实证揭示了不同学科在标点与括号密度上的显著差异：

| 学科基线文件（`profiles/exemplars/`） | 篇数 | 正文字数 | 平均句长 | 分号 / 千字 | 非引用括号 / 千字 | AI 骨架 / 千字 | 主引文体制 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `lzu_econ_mgmt_empirical`（经管与社科实证） | 3 | 118,954 | 70.09 | 2.892 | 2.051 | 1.084 | 顺序编码 `[1]` |
| `lzu_atmos_geo_sciences`（大气与地理科学） | 2 | 72,721 | 67.09 | 2.654 | 5.418 | 0.385 | 顺序编码 `[1]` |
| `lzu_math_cs_engineering`（数理与信息工程） | 2 | 40,756 | 60.00 | 1.399 | 9.127 | 0.270 | 顺序编码 `[1]` |
| `lzu_bio_grassland_ecology`（生物、草学与生态） | 3 | 86,374 | 70.35 | 2.929 | 11.554 | 0.220 | 顺序编码 `[1]` |
| `lzu_humanities_social_science_combined`（人文社科综合，含 3 篇单篇） | 3 | 183,532 | 66.77 | 0.861 | 1.122 | 0.425 | 页下脚注 / 顺序编码 |
| `lzu_all_disciplines_combined`（全学科 13 篇综合） | 13 | 502,337 | 67.59 | 2.001 | 4.407 | 0.528 | 混合 |

## 开发者手动安装与命令行示例

以下命令在 Windows / macOS / Linux 均可直接运行（macOS / Linux 若无 `python` 别名，可改用 `python3`；输出统一写入 `./out/`）：

```bash
# 1. 安装依赖并运行 17 项自动化单元测试
pip install -e ".[dev]"
pytest -q
# 或无 pytest 时直接运行：python tests/test_suite.py

# 2. 手动安装到对应平台（注意同时保留仓库根目录的 profiles/，推荐直接用顶部“一键安装”）
# - WorkBuddy 桌面端：复制 skills/* 到 ~/.workbuddy/skills/（也可直接上传整包 plugin zip）
# - CodeBuddy CLI：复制 skills/* 到 ~/.codebuddy/skills/ 或项目内 .codebuddy/skills/
# - DeepSeek Harness：在工作区内放入 skills/ 与 profiles/
# - Claude Code：复制 skills/* 到 ~/.claude/skills/ 或项目内 .claude/skills/
# - Cursor：复制 skills/* 到 .cursor/skills/

# 3. 用内置 Demo 跑通全部脚本
python skills/academic-style-calibrator/scripts/preprocess_typography.py examples/01_quick_demo/sample_draft.md -o ./out/cleaned.md --report ./out/l1_report.json
python skills/academic-style-calibrator/scripts/detect_academic_ai.py ./out/cleaned.md --baseline profiles/exemplars/lzu_all_disciplines_combined.style_profile.json -o ./out/audit.json
python skills/thesis-multi-review/scripts/verify_references.py examples/01_quick_demo/sample_draft.md -o ./out/ref_audit.json
python skills/thesis-multi-review/scripts/precheck_integrity.py examples/01_quick_demo/sample_draft.md --degree master -o ./out/precheck.json
python skills/thesis-template-kit/scripts/extract_template.py path/to/template.docx -o ./out/school.style_spec.json
python skills/thesis-template-kit/scripts/audit_docx.py path/to/draft.docx --spec profiles/lzu_master_thesis.style_spec.json -o ./out/format_audit.json
```

## 开源协议与致谢

本项目采用 [MIT License](LICENSE) 开源（净室实现，不复制第三方源码或正文），设计过程中借鉴并致谢以下优秀开源项目与社区规范（完整归属见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）：

- **lieflat-less-ai-tone**（MIT License）：启发了 `academic-style-calibrator` 的 A/B/C/X/F 分级规则体系、先出诊断报告再改写的两阶段流程以及语义层闭集判读设计；
- **Humanizer-zh**（MIT License）：启发了中文 AI 腔模式清单与可读性校准思路；
- **[Anthropic Agent Skills](https://github.com/anthropics/skills)**：遵循开放的 `SKILL.md` + `references/` + `scripts/` 渐进式披露目录规范；
- **兰州大学公开论文规范与社区 LaTeX 模板（`LZUThesis_xb.cls`）**：为模板逆向提取器提供公开格式基准（本项目仅含脱敏参数规格，不分发原模板与原论文，亦不代表学校官方）。
