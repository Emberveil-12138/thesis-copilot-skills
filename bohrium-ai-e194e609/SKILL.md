---
name: academic-fidelity-rewrite
description: "Bilingual (ZH/EN) fidelity-preserving academic rewriting Skill for targeted .docx edits (E01-E08 / yellow highlights; 科研写作保真改写/去AI味/降AI率). Restructures AI prose while locking facts, numbers, citations, study status, directions, exceptions, and read-only blocks."
---

# Academic Fidelity Rewrite (科研写作保真改写 Skill)

Targeted `.docx` academic rewriting (`E01`–`E08`/`P01`/yellow highlights) beating bare-LLM baselines on **R3 (35 pts)** & **V1/V4** with **zero R1/R2 fatal errors**.

## Runtime & Context Safety (S4)
- **Root**: `/skills/weekly-skill` (or `.`); run with `python3 -B` (Python 3.9+ stdlib only, zero `.pyc`).
- **DSH 8,192-char Pruner**: **NEVER `Read` `/app/work/extracted_case.json`** (guard-only). Read `/app/work/extracted_brief.md` (+ `brief_parts` if chunked; `task_rules.md` if referenced).
- **Traceability**: Log model/settings when exposed (advisory `temperature <= 0.2`, `top_p <= 0.9`). Link `.docx` SHA-256, guard report, and `result.json` (`COMPLETED | PARTIAL | INDETERMINATE | ERROR`).

## Fidelity Redlines (Fatal = R1=0, R<=40, V4=0)
1. **Scope**: Edit ONLY `E0X` segments; smooth cohesion within the same paragraph around yellow highlights; never alter read-only blocks.
2. **Status & Stage Order**: Never upgrade plans, pending values, or constructed examples (`拟/待验证/待冻结/概念方案/构造示例/proposed/planned/illustrative/constructed`) into completed findings (`已完成/已验证/verified/observed/proves`); keep stage order (`第一阶段→第二阶段`, `先…再…`).
3. **Data & Symbols**: Keep numbers, units, stats (`p < 0.05`, `R²`, `χ²`, `F`), codes (`3D`/`T3`/`5G`), and null-model comparisons (`零模型`/`null model`).
4. **Directions & Exceptions**: Never flip directions (`上升/下降`), drop one side of mixed INC+DEC trends, or erase exceptions (`种子质量例外/除外/except`).
5. **Citations & Claims**: Keep `[n]` and `(Author, Year)` bound to their claims; never turn self-report (`自述/reported`) into observed interaction (`互动序列/observed`), correlation into causation, or bounded samples into universal claims (`普遍成立/universally`).
6. **`NO_EDIT_KEEP` (C01E01)**: ONLY when `case_specific_instruction` & config allow verbatim keep AND 0 prose highlights AND passes 6 checks; return verbatim with `keep_rationale`.
7. **Language**: ZH -> formal academic Chinese; EN (C03) -> 100% formal academic English, keeping quoted Chinese verbatim with **zero new Chinese**.

## Highlight-First 7-Move Rewrite & R2 Check
Inspect `highlighted_targets`, `editor_notes`, and `locked_anchors`, checking 4 R2 anchors: **(a) negative scope** (`未/无/仅/not/only`), **(b) self-report/observation vs. interaction/causation**, **(c) status & stage order**, **(d) citation-claim binding**. No cliché swaps (`值得注意的是`->`需要指出的是`):
1. **Freeze** `locked_anchors`.
2. **Resolve Yellow Highlights**: Handle every `E0X_Hi` span explicitly and smooth local cohesion.
3. **Excise** meta-frames (`值得注意的是`, `It is important to note`).
4. **De-nominalize** dummy verbs (`进行检测`->`检测`, `serves as`->`is`).
5. **Dismantle** parallelisms (`不仅…而且…`, `not only…but also…`), triads, and participle tails.
6. **Compress** duplicate trends (C02) and abstract inflation keeping trait signs, exceptions, and null-model outcomes.
7. **Rhythm & Hedge**: Old->new flow, short-long cadence, one exact hedge; leave real scholarship intact.

**Highlight-Driven 3-Tier Gate (NEVER gate on regex `tells == 0`, NO `<=8%` cap)**:
- **`NO_EDIT_KEEP`**: Permitted (e.g. `C01E01`), 0 prose highlights, passes 6 checks (no meta-frames, parallelism/triads, duplicate trends, abstract inflation, dummy-verb bloat, flat rhythm).
- **`LIGHT_SURGICAL`**: 1 localized highlight/note/tell with clean macro-syntax. Clean span + local cohesion.
- **`RESTRUCTURE`**: `>=2` highlights (or `>=25%` highlighted), OR duplicate trends/abstract inflation/parallelism/calque, OR condensation note. Apply Moves 2–7.

## Workflow (6–12 Turns, Cap <= 45)

### Phase 0: Parse `.docx` (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/parse_docx.py --input-json <case_input.json> --out /app/work/extracted_case.json --brief-out /app/work/extracted_brief.md --emit-error-result /app/output/result.json
```
No `input.json`? Use `--docx <path> --case-id <ID>`. Writes full JSON, `extracted_brief.md` (chunked >7,200 chars), and `task_rules.md`; stdout `<=3,000` chars.

### Phase 1: Diagnose & Draft (1–2 Turns)
- Read `/app/work/extracted_brief.md` (+ `brief_parts`; `task_rules.md` if referenced). **NEVER read `extracted_case.json`.**
- Load `references/rewrite_playbook.md` and `references/c03_english_and_c01e01_rules.md` (C03/C01E01).
- Honor `highlighted_targets` & `editor_notes`; log real gaps in `evidence_risks` (`[]` when clean, never `["NONE"]`).
- Write `/app/work/rewritten_draft.json` (`{"items": [...]}`; omit `readonly_echo` unless echoing all `block_id`s). Keys: `item_id`, `c01e01_decision`, `repetition_type`, `paragraph_function`, `rewritten_text` (no `E0X` prefix), `keep_rationale`, `rationale`, `edit_actions`, `highlight_actions`, `ai_tells_removed`, `evidence_risks`.

### Phase 2: Fidelity Gate (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/fidelity_guard.py --extracted /app/work/extracted_case.json --draft /app/work/rewritten_draft.json --config /skills/weekly-skill/config/default_config.json --out /app/work/guard_report.json
```
- **Hard `BLOCK` (exit 2)**: scope/readonly tamper, numeric/unit/stat/model drift, citation drop/add, status/constructed-example/self-report/causation violation, direction flip/drop, null-model/exception drop, EN->ZH leak, R1 colloquialism.
- **Soft `WARN` (exit 0)**: `CITATION_ATTRIBUTION_SHIFT`, `STAGE_ORDER_REVERSED`, `RESIDUAL_AI_TELL`, `MODALITY_DROPPED_HEDGED_CORRELATIONAL`, length delta.

### Phase 3: Surgical Repair (0–2 Turns, Max 2 Cycles)
Repair **only** `BLOCK` items (max 2 cycles; if still blocked, log in `evidence_risks` -> Phase 4). Run 1 pass on `CITATION_ATTRIBUTION_SHIFT`, `STAGE_ORDER_REVERSED`, or `RESIDUAL_AI_TELL` keeping `BLOCK == 0`. **Never re-edit clean items.**

### Phase 4: Contract Packaging (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/write_result.py --extracted /app/work/extracted_case.json --final-draft /app/work/rewritten_draft.json --guard-report /app/work/guard_report.json --out-json /app/output/result.json --out-dir /app/work/deliverables
```
Status: empty -> `INDETERMINATE`; `BLOCK` -> `ERROR`; real `evidence_risks`/placeholder/attribution-or-stage warn/parser error -> `PARTIAL`; clean 8/8 (`BLOCK == 0`) -> `COMPLETED`. Copy `/app/output/result.json` if harness names another path.

## References (All <= 6,800 chars)
`rewrite_playbook.md` | `c03_english_and_c01e01_rules.md` | `academic_rewrite_guardrails.md` | `semantic_criteria.md` | `output_contract.md` (under `references/`).
