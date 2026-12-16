# thesis-copilot-skills 架构说明与接口契约（v1.2.1）

> **项目定位**：面向中国高校本科与硕士开题报告及学位论文的模块化 AI Agent Skill 套件。通过“确定性 Python 脚本计算（低自由度）+ 结构化 JSON/Markdown 契约 + 隔离上下文多视角评审（高自由度）”，解决论文写作中模板冲突、AI 腔校准失真、文献闭环核验与审稿视角单一四大痛点。

## 1. 仓库真实目录结构（v1.2.1）

采用“1 个轻量总控路由 + 3 个独立子 Skill + 可插拔高校与学科配置 + 自动化单元测试”的 monorepo 结构。每个子 Skill 均可单独安装使用，也可通过 `thesis-orchestrator` 按阶段串联。

```text
thesis-copilot-skills/
├── README.md                              # 中文详细说明、一键安装、实证消融与上手指南
├── ARCHITECTURE.md                        # 本文件：实际目录结构、脚本与 LLM 职责边界、数据契约
├── CHANGELOG.md                           # 版本演进记录（v1.0.0 -> v1.2.1）
├── LICENSE                                # MIT License
├── THIRD_PARTY_NOTICES.md                 # 第三方灵感致谢与数据脱敏声明
├── pyproject.toml                         # 统一依赖声明（python-docx, lxml, pypdfium2, pytest）
├── docs/
│   └── template_comparison_analysis.md    # 兰大本硕 Word/LaTeX/PDF 四源冲突实测分析
├── tests/
│   └── test_suite.py                      # 17 项自动化单元测试（覆盖全部 7 个脚本与 13 份 profiles）
├── examples/
│   └── 01_quick_demo/                     # 脱敏端到端演示样例（改前/改后稿 + 跨平台运行指引）
│
├── profiles/                              # 可插拔脱敏配置（安装 Skill 时须一并保留）
│   ├── discipline_life_sci_agronomy_48.md # 生命科学/农学/生态/生信通用 48 条盲审规范清单
│   ├── lzu_master_thesis.style_spec.json  # 兰大硕士论文官方规范规格
│   ├── lzu_undergrad_proposal.style_spec.json
│   ├── lzu_undergrad_thesis_word.style_spec.json
│   ├── lzu_undergrad_thesis_latex.style_spec.json
│   └── exemplars/                         # 9 份兰大 13 篇跨学科真实硕论脱敏统计基线 JSON
│
└── skills/                                # 4 个标准 Agent Skill（均符合 SKILL.md 渐进式披露规范）
    ├── thesis-orchestrator/
    │   └── SKILL.md                       # 轻量总控路由：按开题/校准/盲审阶段调度子 Skill
    │
    ├── thesis-template-kit/               # 模块 1：模板逆向提取、冲突裁决与 Word 自动体检
    │   ├── SKILL.md
    │   ├── scripts/
    │   │   ├── extract_template.py        # 解析 .docx 长文档/开题表与 .cls/.tex -> style_spec.json
    │   │   └── audit_docx.py              # 对照 style_spec 扫描页边距/假标题/行距/三线表/题注连续性
    │   └── references/
    │       ├── conflict_resolution_policy.md  # 四级冲突裁决：学校规范 > 学院细则 > 模板本身 > GB/T 1.1-2020
    │       └── universal_norm_checklist.md    # 模板盲区通用细节与 GB/T 1.1-2020 兜底规则
    │
    ├── academic-style-calibrator/         # 模块 2：范例风格提取与 L1-L6/D1-D3/G1-G6 语体校准
    │   ├── SKILL.md
    │   ├── scripts/
    │   │   ├── preprocess_typography.py   # L1 清除盘古空格（保护 SI 单位/标题/图表号）与括号统计
    │   │   ├── profile_exemplars.py       # 提取 .pdf/.docx/.md 范文脱敏统计基线（支持加密知网 PDF）
    │   │   └── detect_academic_ai.py      # L1-L6 / R1 / A1-A13 / B1-B7 / D1-D3 / G1-G5 + L3 占位门禁检测
    │   └── references/
    │       ├── l1_l6_engineering_playbook.md
    │       ├── direct_generation_protocol.md
    │       ├── academic_rewrite_guardrails.md
    │       └── semantic_criteria.md
    │
    └── thesis-multi-review/               # 模块 3：双层文献核验、4 视角隔离盲审与答辩包
        ├── SKILL.md
        ├── scripts/
        │   ├── precheck_integrity.py      # 客观预检：字数下限、顺序引用跳号、可选学科禁用词
        │   └── verify_references.py       # 离线核验：正文↔文末双向闭环、查重与 GB/T 7714-2015 标记
        └── rubrics/
            ├── advisor_persona_builder.md # 自助导师画像（默认存至 ~/.thesis-copilot/local_my_advisor.md）
            ├── defense_committee.md       # 答辩评委视角
            ├── spot_check_undergrad.md    # 本科抽检视角
            ├── spot_check_master.md       # 硕士盲审视角
            ├── revision_response_template.md
            └── defense_ppt_blueprint.md
```

> **Roadmap（尚未内置、按需演进）**：自动回写 Word 样式的 `apply_template.py`（当前一期故意限定为只读审计，避免破坏 Word 域代码与交叉引用）、独立 JSON Schema 文件、以及开源可复现的 `evals/` 自动化评测集。

## 2. 模块间标准数据流

套件通过 `./out/` 下的标准化 JSON + Markdown 产物实现模块解耦，不强耦合于单一对话上下文：

| 阶段 | 执行模块 | 核心输入 | 实际产出（`./out/`） |
| :--- | :--- | :--- | :--- |
| **Step 1** | `thesis-template-kit` | 学校模板（`.docx`/`.cls`）+ 官方规范 | `school.style_spec.json`、`format_audit.json` |
| **Step 2** | `academic-style-calibrator` | 2–3 篇学科范文（可选）+ 论文草稿 | `style_profile.json`、`l1_report.json`、`before.json`、`calibrated_draft.md` |
| **Step 3** | `thesis-multi-review` | 论文草稿（`.docx`/`.md`）+ 学位层级 | `precheck.json`、`ref_audit.json`、`consolidated_revision_plan.md` |

## 3. 脚本层 vs LLM 层职责边界

- **`thesis-template-kit`**
  - **脚本层**：`extract_template.py` 提取 OOXML/TeX 精确参数与模板质量告警（默认脱敏文件名）；`audit_docx.py` 只读扫描页边距、假标题绑定、行距、三线表竖线及图表题注连续性，并输出 `expected` / `actual` / `auto_fixable` 字段。
  - **LLM 层**：读取非结构化学校/学院文字规范，按 **学校规范 > 学院细则 > 模板本身 > GB/T 1.1-2020** 列出冲突并由用户拍板。
- **`academic-style-calibrator`**
  - **脚本层**：`preprocess_typography.py` 执行确定性 L1 清洗；`profile_exemplars.py` 统计范文语体指标；`detect_academic_ai.py` 输出 L1–L6、R1 语域红线、A/B/D/G 规则、L3 `[待作者补充]` 残留检查及外部 `--scores` 绿区锁定/止损门禁。
  - **LLM 层**：基于诊断报告与闭集语义标准，在零篡改事实、零口语化和无源占位约束下执行最小手术改写。
- **`thesis-multi-review`**
  - **脚本层**：`precheck_integrity.py` 执行字数、编号连贯性与显式传入禁用词预检；`verify_references.py` 纯离线核验正文引用与文末参考文献的双向闭环、查重与 GB/T 7714-2015 格式标记（第一层离线结构闭环）；第二层由具备联网能力的宿主 AI 检索 DOI/Crossref/知网公开记录核验文献真实存在性，拦截格式工整但虚构的条目（无联网宿主则显式提示人工复核）。
  - **LLM 层**：在支持子代理隔离的宿主上分别以独立上下文执行导师/盲审/抽检/答辩四视角评审，全部冻结后再汇总；单上下文宿主下显式披露降级限制。
