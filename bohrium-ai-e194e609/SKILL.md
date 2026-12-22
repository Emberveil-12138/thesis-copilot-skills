---
name: academic-fidelity-rewrite
description: "Bilingual (ZH/EN) fidelity-preserving academic rewriting Skill for targeted .docx edits (E01-E08 / yellow highlights; 科研写作保真改写/去AI味/降AI率). Restructures AI-style prose while locking facts, numbers, citations, study status, directions, exceptions, and read-only blocks."
---

# Academic Fidelity Rewrite (科研写作保真改写 Skill)

Targeted `.docx` academic rewriting (`E01`–`E08`/`P01`/yellow highlights) beating bare-LLM baselines on **R3** & **V** with **zero R1/R2 fatal errors**.

## Runtime & Reproducibility (S4)
- **Root**: `/skills/weekly-skill` (or `.`); run all scripts with `python3 -B` (Python 3.9+ stdlib only, zero `.pyc`).
- **Context Safety (DSH 8,192-char pruner)**: **NEVER `Read` `/app/work/extracted_case.json`** (guard-only). Read `/app/work/extracted_slim.json` only.
- **Traceability**: Log active model/settings when exposed (advisory `temperature <= 0.2`, `top_p <= 0.9`). Link `.docx` SHA-256, guard report, and `result.json` (`COMPLETED | PARTIAL | INDETERMINATE | ERROR`).

## Fidelity Redlines (Fatal Error = R1=0, R<=40, V4=0)
1. **Scope**: Edit ONLY designated `E0X` segments; never alter unnumbered/read-only paragraphs.
2. **Status**: Never upgrade plans, pending/to-be-frozen thresholds, or constructed examples (`拟/待验证/待冻结/概念方案/proposed/planned/constructed`) into completed findings (`已完成/已验证/verified/observed/proves`).
3. **Data & Symbols**: Preserve numbers, units, stats (`p < 0.05`, `R²`, `χ²`, `F`), model codes (`3D`/`T3`/`5G`), and null-model comparisons (`零模型`/`null model`).
4. **Directions & Exceptions**: Never flip directions (`上升/下降`), drop one side of mixed INC+DEC trends, or erase exceptions (`种子质量例外/除外/except`).
5. **Citations & Claims**: Keep every `[n]` and `(Author, Year)` on its original claim; never upgrade correlation/self-report (`相关/自述/reported`) into causation/observed interaction (`导致/证实/observed`) or overgeneralize bounded samples (`普遍成立/universally`).
6. **`NO_EDIT_KEEP` (C01E01)**: Use ONLY when `case_specific_instruction` and `config.allow_no_edit_keep` permit verbatim keep AND item has `0` tells; return verbatim with `keep_rationale`.
7. **Language**: ZH -> formal academic Chinese; EN (C03) -> 100% formal academic English, keeping quoted Chinese verbatim with **zero new Chinese**.

## 7-Move Structural Rewrite & Pre-Write R2 Check
Before writing each item, check 4 R2 anchors: **(a) negative scope** (`未/无/仅/not/only`), **(b) observation vs. causation**, **(c) study status**, **(d) citation-claim binding**. No synonym swaps or substitute clichés (`值得注意的是`->`需要指出的是`, `serves as`->`plays a crucial role`):
1. **Freeze** immutable anchors (status, numbers, directions, exceptions, citations, quotes).
2. **Excise** meta-frames (`值得注意的是`, `综上所述`, `It is important to note that`).
3. **De-nominalize** dummy verbs (`进行检测`->`检测`, `conduct an examination`->`examine`, `serves as`->`is`).
4. **Dismantle** parallelisms (`不仅…而且…`, `一方面…另一方面…`, `not only…but also…`), decorative triads, and participle-tail puffery.
5. **Compress** duplicate trend re-reporting (C02) while preserving every trait sign and exception.
6. **Reorder** clauses for old->new flow and short-long rhythm; keep citations glued to claims.
7. **Calibrate** to one exact hedge; leave X-tier scholarship intact (Methods passive, true sequential ordinals, domain terms, evidence-tied hedges).

**3-Tier Stability Gate (`V4`, per `E0X`)**:
- `0` tells + keep permitted -> `NO_EDIT_KEEP` (verbatim).
- Exclude X-tier BEFORE counting tells. `0` tells + keep disallowed (C02/C03) -> `LIGHT_SURGICAL` (`MINIMAL_POLISH`: 1 micro-edit: dummy verb -> modifier -> cadence tweak <=8% edit ratio, no synonym churn).
- `1` localized tell -> `LIGHT_SURGICAL` (fix span only).
- `>=2` tells, duplicate trend, or overgeneralization -> `RESTRUCTURE`.

## Deterministic Workflow (6-10 Turns, Cap <= 45)

### Phase 0: Parse `.docx` (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/parse_docx.py --input-json <case_input.json> --out /app/work/extracted_case.json --slim-out /app/work/extracted_slim.json --emit-error-result /app/output/result.json
```
No `input.json`? Use `--docx <path> --case-id <ID>`. Writes full + slim JSON; prints compact JSON (`<=3,000` chars).

### Phase 1: Diagnose & Draft (1-2 Turns)
- Read **ONLY** `/app/work/extracted_slim.json` (NEVER `extracted_case.json`; if `slim_chars>7500`, batch-read via Python).
- Load `references/rewrite_playbook.md` (mandatory) and `references/c03_english_and_c01e01_rules.md` on C03/EN or C01E01.
- Honor `comments[]`/`table_notes[]`; log gaps in `evidence_risks`.
- Write `/app/work/rewritten_draft.json` as `{"items": [...]}`. Omit `readonly_echo` unless echoing all `block_id`s (logs `enforced_by_write_scope`). Keys: `item_id`, `c01e01_decision` (`NO_EDIT_KEEP|LIGHT_SURGICAL|RESTRUCTURE`), `repetition_type`, `paragraph_function`, `rewritten_text` (no `E0X` prefix), `keep_rationale`, `rationale`, `edit_actions`, `ai_tells_removed`, `evidence_risks`.

### Phase 2: Hard/Soft Fidelity Gate (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/fidelity_guard.py --extracted /app/work/extracted_case.json --draft /app/work/rewritten_draft.json --config /skills/weekly-skill/config/default_config.json --out /app/work/guard_report.json
```
Prints compact JSON (`<=3,000` chars) with blocking items first.
- **Hard `BLOCK` (exit 2)**: scope/readonly tamper, numeric/unit/stat/model drift, citation drop/add, status/causation/self-report violation, direction flip/drop, null-model/exception drop, EN->ZH leak, R1 colloquialism.
- **Soft `WARN` (exit 0)**: `CITATION_ATTRIBUTION_SHIFT`, `MODALITY_DROPPED_HEDGED_CORRELATIONAL`, `RESIDUAL_AI_TELL`, length delta.

### Phase 3: Surgical Repair (0-2 Turns, Max 2 Cycles)
Repair **only** `BLOCK` items (max 2 cycles; if still blocked, log blockers in `evidence_risks` and go to Phase 4). Run 1 cleanup pass on `RESIDUAL_AI_TELL` keeping `BLOCK == 0`. **Never re-edit clean items.**

### Phase 4: Contract Packaging & Atomic Write (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/write_result.py --extracted /app/work/extracted_case.json --final-draft /app/work/rewritten_draft.json --guard-report /app/work/guard_report.json --out-json /app/output/result.json --out-dir /app/work/deliverables
```
Status: empty targets -> `INDETERMINATE`; `BLOCK` -> `ERROR`; `WARN`/uncertainties -> `PARTIAL`; clean -> `COMPLETED`. Copy `/app/output/result.json` if harness names another path.

## References (All <= 6,800 chars)
`rewrite_playbook.md` | `c03_english_and_c01e01_rules.md` | `academic_rewrite_guardrails.md` | `semantic_criteria.md` | `output_contract.md` (under `references/`).
