---
name: academic-fidelity-rewrite
description: "Bilingual (ZH/EN) fidelity-preserving academic rewriting Skill for targeted .docx edits (E01-E08 / yellow highlights). Restructures AI-style prose cleanly while deterministically locking facts, numbers, citations, study status, directions, exceptions, and read-only paragraphs."
---

# Academic Fidelity Rewrite (科研写作保真改写 Skill)

Targeted academic rewriting for `.docx` manuscripts (`E01`–`E08`, `E1`–`E9`, `P01`) where numbered segments and yellow highlights mark scope. Beats bare-LLM baselines on **R3 (De-AI & Scene Fit)** and **V (Gain & V4 Stability)** with **zero fatal fidelity errors (R1/R2)**.

## Runtime & Reproducibility (S4)
- **Root**: `/skills/weekly-skill` (or `.`); run all scripts with `python3 -B` (Python 3.9+ stdlib only, zero `.pyc`).
- **Traceability**: Record active model/settings when exposed (target `temperature <= 0.2`, `top_p <= 0.9`). Link `.docx` SHA-256 (`extracted_case.json`), guard (`guard_report.json`), and contract (`result.json`) under `COMPLETED | PARTIAL | INDETERMINATE | ERROR`.

## Fidelity Redlines (Fatal Error = R1=0, R<=40, V4=0)
1. **Scope**: Edit ONLY designated `E0X` segments; never alter unnumbered/read-only paragraphs.
2. **Status**: Never upgrade plans, pending/to-be-frozen thresholds, or constructed examples (`拟/计划/待验证/待冻结/概念方案/proposed/planned/illustrative/constructed`) into completed findings (`已完成/已验证/实证表明/verified/observed/proves`).
3. **Data & Symbols**: Preserve all numbers, units, stats (`p < 0.05`, `R²`, `χ²`, `F(df1, df2)`), model codes (`3D`/`T3`/`5G`), and null-model comparisons (`零模型`/`null model`).
4. **Directions & Exceptions**: Never flip directions (`上升/下降/increase/decrease`), drop one side of mixed INC+DEC trends, or erase exceptions (`种子质量例外/除外/however/except`).
5. **Citations & Claims**: Keep every `[n]` and `(Author, Year)` on its original claim; never upgrade correlation/self-report (`相关/自述/reported`) into causation/observed interaction (`导致/证实/observed`) or overgeneralize bounded samples (`普遍成立/universally`).
6. **`NO_EDIT_KEEP` (C01E01)**: Use ONLY when `case_specific_instruction` and `config.allow_no_edit_keep` permit keeping clear text verbatim AND the item has `0` tells; return verbatim with `keep_rationale`.
7. **Language**: ZH -> formal academic Chinese; EN (C03) -> 100% formal academic English, keeping existing quoted Chinese verbatim with **zero new Chinese characters**.

## 7-Move Structural Rewrite (Beat Bare-LLM Baselines)
Never settle for synonym swaps or substitute clichés (`值得注意的是`->`需要指出的是`, `不仅…而且…`->`同时，也`, `serves as`->`plays a crucial role in`):
1. **Freeze** immutable anchors (status, numbers, directions, exceptions, citations, quotes).
2. **Excise** meta-frames (`值得注意的是`, `综上所述`, `It is important to note that`).
3. **De-nominalize** dummy verbs (`进行检测`->`检测`, `conduct an examination`->`examine`, `serves as`->`is`).
4. **Dismantle** parallelisms (`不仅……而且……`, `一方面……另一方面……`, `not only…but also…`), decorative triads, and participle-tail puffery (`, highlighting/underscoring...`).
5. **Compress** duplicate trend re-reporting (C02) while preserving every trait direction and exception.
6. **Reorder** clauses for old->new flow and short-long rhythm; keep citations glued to their claims.
7. **Calibrate** to one exact hedge; leave real scholarship intact (Methods passive, domain terms, evidence-tied hedges).

**3-Tier Stability Gate (`V4`, per `E0X`)**: `0` tells + keep permitted -> `NO_EDIT_KEEP`; `1` localized tell (or `0` when edit mandatory) -> `LIGHT_SURGICAL` (fix span only); `>=2` tells, duplicate trend, or overgeneralization -> `RESTRUCTURE`.

## Deterministic Workflow (6-10 Turns, Cap <= 45)

### Phase 0: Parse `.docx` (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/parse_docx.py --input-json <case_input.json> --out /app/work/extracted_case.json --emit-error-result /app/output/result.json
```
No `input.json`? Use `--docx <path> --case-id <ID>`.

### Phase 1: Diagnose & Draft (1-2 Turns)
Read ONLY `instructions`, `parser_warnings`, `editable_items` (skip `readonly_manifest`):
```bash
python3 -B -c "import json; d=json.load(open('/app/work/extracted_case.json')); print(json.dumps({k:d[k] for k in ('case_id','instructions','parser_warnings','editable_items') if k in d}, ensure_ascii=False, indent=2))"
```
- Load `references/rewrite_playbook.md` (mandatory) and `references/c03_english_and_c01e01_rules.md` on C03/EN or C01E01.
- Honor all `comments[]`/`table_notes[]`; flag missing-evidence gaps in `evidence_risks`.
- Write `/app/work/rewritten_draft.json` as `{"items": [...]}` (omit `readonly_echo` unless echoing all `block_id`s). Per item: `item_id`, `c01e01_decision` (ALL cases: `NO_EDIT_KEEP|LIGHT_SURGICAL|RESTRUCTURE`), `repetition_type`, `paragraph_function`, `rewritten_text` (no duplicate `E0X` prefix), `keep_rationale`, `rationale`, `edit_actions` (list[str]), `ai_tells_removed` (list[str]), `evidence_risks` (list[str]).

### Phase 2: Hard/Soft Fidelity Gate (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/fidelity_guard.py --extracted /app/work/extracted_case.json --draft /app/work/rewritten_draft.json --config /skills/weekly-skill/config/default_config.json --out /app/work/guard_report.json
```
- **Hard `BLOCK` (exit 2)**: fatal redlines (scope/read-only tamper, numeric/unit/stat/model drift, citation drift, status/causation/self-report violation, direction flip/drop, null-model/exception drop, EN->ZH leak, R1 colloquialism).
- **Soft `WARN` (exit 0)**: advisories (`CITATION_ATTRIBUTION_SHIFT`, `MODALITY_DROPPED_HEDGED_CORRELATIONAL`, `RESIDUAL_AI_TELL`, length delta).

### Phase 3: Surgical Repair (0-2 Turns, Max 2 Cycles)
Repair **only** `BLOCK` items (max 2 cycles; if still blocked, emit `PARTIAL` with blocker in `evidence_risks` and go to Phase 4). Run 1 cleanup pass on `RESIDUAL_AI_TELL` items keeping `BLOCK == 0`. **Never re-edit clean items.**

### Phase 4: Contract Packaging & Atomic Write (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/write_result.py --extracted /app/work/extracted_case.json --final-draft /app/work/rewritten_draft.json --guard-report /app/work/guard_report.json --out-json /app/output/result.json --out-dir /app/work/deliverables
```
Writes `result.json` + 10-column fidelity checklist. If harness names another output path, copy `/app/output/result.json` there too.

## References (All <= 6,800 chars)
- `references/rewrite_playbook.md` | `references/c03_english_and_c01e01_rules.md` | `references/academic_rewrite_guardrails.md` | `references/semantic_criteria.md` | `references/output_contract.md`
