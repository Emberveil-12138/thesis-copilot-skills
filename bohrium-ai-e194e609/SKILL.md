---
name: academic-fidelity-rewrite
description: "Bilingual (ZH/EN) fidelity-preserving academic rewriting Skill for targeted .docx edits (E01-E08 / yellow highlights; 科研写作保真改写/去AI味/降AI率). Decouples verifiable facts from prose to deliver highlight-first structural de-AI rewrites with zero fidelity drift."
---

# Academic Fidelity Rewrite v9.3

Targeted `.docx` editing (`E01`–`E08`/`P01`/yellow highlights) aligned to `T = 0.4R + 0.2V + 0.4S`. Deliver **paste-ready structural rewrites** (no synonym swaps) beating bare-LLM baselines on **R3 (35)** & **V1/V4** with **zero R1/R2 fatal errors**.

## Runtime & Reproducibility (S4)
- **Root**: `/skills/weekly-skill` (or `.`); run with `python3 -B` (Python 3.9+ stdlib, zero `.pyc`).
- **DSH 8,192-char Pruner**: **NEVER `Read` `/app/work/extracted_case.json`**. Read `/app/work/extracted_brief.md` (+ `brief_parts`/`task_rules.md` if referenced).
- **Traceability**: Log model/settings when exposed (advisory `temperature <= 0.2`, `top_p <= 0.9`); link `.docx` SHA-256, `guard_report.json`, and `result.json` (`COMPLETED | PARTIAL | INDETERMINATE | ERROR`).

## Fidelity Redlines (Fatal = R1=0, R<=40, V4=0)
1. **Scope**: Edit ONLY `E0X`; smooth cohesion within the same paragraph around yellow highlights; never touch read-only blocks.
2. **Status & Stage Order (C01/C03)**: Never upgrade plans, pending values, or constructed examples (`拟/待验证/待冻结/概念方案/构造示例/proposed/planned/illustrative/constructed`) to completed facts (`已完成/已验证/verified/observed/proves`); preserve both **planned-intent** (`拟/计划`) and **pending-status** (`待冻结/待验证`) groups and stage order (`第一阶段→第二阶段`, `先…再…`).
3. **Data & Exceptions (C02)**: Keep numbers, units, stats (`p < 0.05`, `R²`, `χ²`, `F`), codes (`3D`/`T3`/`5G`), all trait directions (both sides of INC+DEC), exceptions (`种子质量例外/except`), and null models (`零模型`/`null model`).
4. **Citations & Scope (C03)**: Keep `[n]` and `(Author, Year)` bound to claims; separate self-report (`自述/reported`) from observed interaction (`互动序列/observed`), correlation from causation, and bounded samples from universal claims (`普遍成立/universally`).
5. **Language**: ZH -> formal academic Chinese; EN (C03) -> 100% formal academic English keeping quoted Chinese verbatim (**zero new Chinese**).
6. **`NO_EDIT_KEEP` (C01E01)**: Permitted by instructions/config AND already crisp (blocked when prose yellow highlights AND AI tells coexist); return verbatim with `keep_rationale`.

## 5-Phase Workflow (5–12 Turns, Config Target 12, Cap <= 45)

### Phase 0: Parse `.docx` (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/parse_docx.py --input-json <case_input.json> --out /app/work/extracted_case.json --brief-out /app/work/extracted_brief.md --emit-error-result /app/output/result.json
```
No `input.json`? Use `--docx <path> --case-id <ID>`. Writes full JSON, highlight-first `extracted_brief.md`, and `task_rules.md`; stdout `<=3,000` chars.

### Phase 1: Molecular Lock & Highlight-First Draft (1–2 Turns)
- Read `extracted_brief.md` (+ `brief_parts`/`task_rules.md`) and `references/rewrite_playbook.md` (+ `references/c03_english_and_c01e01_rules.md` on C03/C01E01; honor X-tier Never-Edit list in `references/semantic_criteria.md`).
- Inspect `highlighted_targets`, `editor_notes`, and `locked_anchors`; **resolve every `E0X_Hi` yellow highlight** and smooth cohesion with `prev_tail`/`next_head`.
- Separate **`[VERIFIABLE]`** slots (`entity | relation | numbers | scope/negation | status/hedge | citation`) from **`[DISCOURSE]`** shells. With facts locked, **restructure boldly**: cut meta-frames, dummy verbs, parallelisms, duplicate trends (C02), and puffery — no synonym churn.
- **3-Tier Gate** (no edit-ratio cap, never gate on regex `tells == 0`): `NO_EDIT_KEEP` (permitted + crisp; no highlight+AI tell) | `LIGHT_SURGICAL` (1 localized span) | `RESTRUCTURE` (`>=2` highlights, `>=25%` highlighted, duplicate trends, inflation, or template syntax).
- Write `/app/work/rewritten_draft.json` (`{"items": [...]}`; omit `readonly_echo` unless echoing all `block_id`s). Keys: `item_id`, `c01e01_decision`, `repetition_type`, `paragraph_function`, `rewritten_text` (no `E0X` prefix), `keep_rationale`, `rationale`, `edit_actions`, `highlight_actions`, `ai_tells_removed`, `evidence_risks` (`[]` when clean).

### Phase 2: Fidelity Gate & Span Telemetry (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/fidelity_guard.py --extracted /app/work/extracted_case.json --draft /app/work/rewritten_draft.json --config /skills/weekly-skill/config/default_config.json --out /app/work/guard_report.json
```
- **Hard `BLOCK` (exit 2)**: scope/readonly tamper, `NO_EDIT_KEEP` on highlighted prose with AI tells, number/stat/model/citation drift, planned-intent/pending-status/constructed-example/self-report/causation violation, direction flip/drop, null-model/exception drop, EN->ZH leak, R1 colloquialism.
- **Advisory `WARN` (exit 0)**: `UNRESOLVED_HIGHLIGHT`, `RESIDUAL_AI_TELL`, `CITATION_ATTRIBUTION_SHIFT`, `STAGE_ORDER_REVERSED`, `SURFACE_EDIT_SUSPECTED` (log only).

### Phase 2.5: Anchored Pairwise Spot-Check (`Original vs. Rewrite`, 1 Turn)
Compare flagged items **side-by-side against frozen `original_text`** (freeze clean items):
- **Q1 (Pairwise Epistemic, R1/R2)**: On `RESTRUCTURE`/`COMPRESS` items with modality/scope markers, verify zero certainty inflation, dropped negation/exception/null-model, or shifted citation.
- **Q2 (4 Objective Triggers, R3/V1/V4)**: Mark `FAIL` **only** if: **(a)** `UNRESOLVED_HIGHLIGHT` (skip if span is pure data/params/codes/cites with `ai_tells_before==0`) or unaddressed `editor_notes`, **(b)** `RESIDUAL_AI_TELL`, **(c)** meta-frame/duplicate-trend/parallelism/puffery, or **(d)** awkward cohesion. Ignore `SURFACE_EDIT_SUSPECTED` on clean data; else `CLEAN`.

### Phase 3: Single Anchored Repair (0–2 Turns, Max 2 Cycles)
Fix **only** `BLOCK` and Phase 2.5 `FAIL` items **directly against frozen `original_text`**. Re-run `fidelity_guard.py` (`BLOCK == 0`). **Never re-edit `CLEAN` items.**

### Phase 4: Contract Packaging (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/write_result.py --extracted /app/work/extracted_case.json --final-draft /app/work/rewritten_draft.json --guard-report /app/work/guard_report.json --out-json /app/output/result.json --out-dir /app/work/deliverables
```
Status: empty -> `INDETERMINATE`; `BLOCK` -> `ERROR`; real `evidence_risks`/placeholder/attribution-or-stage warn/parser error -> `PARTIAL`; clean 8/8 (`BLOCK == 0`) -> `COMPLETED`. Copy `/app/output/result.json` if harness names another path.

## References (All <= 6,800 chars)
`rewrite_playbook.md` | `c03_english_and_c01e01_rules.md` | `academic_rewrite_guardrails.md` | `semantic_criteria.md` | `output_contract.md` (under `references/`).
