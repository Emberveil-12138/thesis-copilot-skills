---
name: thesis-orchestrator
description: End-to-end coordinator for undergraduate and master's proposals and theses (开题报告 / 毕业论文全流程总控 / 格式体检 / 降AI率 / 盲审答辩模拟), routing across template extraction & auditing (thesis-template-kit), exemplar style calibration (academic-style-calibrator), and multi-perspective blind review (thesis-multi-review).
---
# Thesis Orchestrator

Route each stage of a student's proposal or thesis workflow to the right specialized skill without bloating context.

## Pre-Flight Check

1. **Path Resolution**: Each sub-skill's `scripts/*.py` is relative to that skill's own directory (`skills/<skill_name>/scripts/`), while shared `profiles/*` files live at the repository/plugin root (`<skill_dir>/../..`) or inside `<skill_dir>/profiles/` when installed from a standalone skill zip. Verify whether `profiles/` is available alongside `skills/` (contains 4 Lanzhou University `*.style_spec.json`, 9 interdisciplinary `exemplars/*.style_profile.json`, and `discipline_life_sci_agronomy_48.md`). If missing, ask the user for their university template or 2–3 discipline exemplars to generate local profiles on the fly.
2. Save all generated reports under `./out/` (relative path, cross-platform Windows/macOS/Linux safe).

## Stage Routing Table

| Student Stage | Primary Skill | Standard Handoff Artifacts |
| :--- | :--- | :--- |
| **开题 / 模板解析 / Word 格式体检** | `thesis-template-kit` | `./out/school.style_spec.json`, `./out/format_audit.json` |
| **范文学风提取 / 降 AI 味 / 学术语体校准** | `academic-style-calibrator` | `./out/l1_report.json`, `./out/before.json`, `./out/calibrated_draft.md` |
| **文献核验 / 四视角隔离盲审 / 预答辩** | `thesis-multi-review` | `./out/precheck.json`, `./out/ref_audit.json`, `./out/consolidated_revision_plan.md` |

## Coordination Rules

1. **Template & Norm Setup (`thesis-template-kit`)**: Extract `.docx`/`.cls` into `style_spec.json`, detect conflicts against written rules, and let the user resolve every conflict with the default priority: **学校规范 > 学院细则 > 模板本身 > GB/T 1.1-2020**.
2. **Style Alignment & AI-Tone Calibration (`academic-style-calibrator`)**: Optional exemplar profiling (2–3 domain exemplars recommended) -> L1 typography cleanup -> pre-edit diagnostic report -> user confirmation -> minimal fidelity-preserving rewrite & recheck (strictly preserving `R1 == 0` formal register and `[待作者补充]` no-source gate).
3. **Multi-Perspective Review & Defense Prep (`thesis-multi-review`)**: Optional self-service advisor persona builder (`~/.thesis-copilot/local_my_advisor.md`) -> deterministic precheck + two-layer reference verification (offline script closure + AI web-search authenticity check) -> mutually blind isolated reviews -> prioritized revision plan & 10-minute defense blueprint.
4. **Graceful Degradation**: If a user installed only one sub-skill instead of the full suite, handle that stage directly and inform them which companion skill covers the remaining steps.
