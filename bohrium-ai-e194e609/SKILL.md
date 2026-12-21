---
name: academic-fidelity-rewrite
description: "Bilingual (Chinese/English) fidelity-preserving academic rewriting Skill for targeted .docx manuscript edits (E01-E08 / yellow highlights). Removes AI writing tells while deterministically locking facts, numbers, citations, study status, comparison directions, exceptions, and read-only paragraphs."
---

# Academic Fidelity Rewrite (科研写作保真改写 Skill)

This Skill performs targeted, fidelity-preserving academic rewriting on `.docx` manuscripts where specific numbered segments (`E01`–`E08`, `E1`–`E9`, or `P01` dev set) and yellow highlights mark the exact editing scope. It is designed for **zero fatal fidelity errors** and **low run-to-run variance** across engineering feasibility reports (Chinese), ecology/STEM research papers (Chinese), and English-medium academic manuscripts.

## Loading, Runtime & Reproducibility (S4)
- **Mount / Entry**: Loaded at `/skills/weekly-skill/SKILL.md` (or local `./SKILL.md`); invoke scripts with `python3 -B` to guarantee zero `.pyc` / `__pycache__` generation.
- **Dependencies**: Zero third-party packages; pure **Python 3.9+ standard library** (`zipfile`, `xml.etree.ElementTree`, `re`, `hashlib`, `json`, `unicodedata`, `collections`, `argparse`, `pathlib`).
- **Model & Randomness Settings**: Uses the evaluation harness's provided model (`config/default_config.json` -> `model_settings.model: "harness-provided"`). For low paired-run variance (`V4`), keep sampling conservative (`temperature <= 0.2`, `top_p <= 0.9`, fixed `seed` when supported by the runtime) and never re-edit items that already pass Phase 2.
- **Frozen Traceability**: Every run links input `.docx` SHA-256 (`extracted_case.json`), deterministic lock audit (`guard_report.json`), and final contract (`result.json`) under explicit status enums (`COMPLETED` / `PARTIAL` / `INDETERMINATE` / `ERROR`).

## Non-Negotiable Redlines (Fatal Error Prevention)
Any violation below causes catastrophic scoring failure (`R1 = 0`, `R <= 40`, and `V4 = 0`):
1. **Never alter unnumbered / read-only paragraphs** or content outside the designated `E0X` scope.
2. **Never alter study status**: do NOT turn conceptual designs, planned validations, pending/to-be-frozen acceptance thresholds, or constructed/illustrative examples (`拟/计划/待验证/待冻结/概念方案/proposed/planned/illustrative/hypothetical`) into completed empirical findings (`已完成/已验证/实证表明/verified/observed/demonstrated`).
3. **Never alter numbers, units, statistical thresholds, Chinese numerals, model codes, or comparison baselines** (`p < 0.05`, `R²`, `3D`/`T3`, `三个样地`, `null model / 零模型`, ranges, sample sizes).
4. **Never flip comparison directions, drop one side of a mixed INC+DEC trend, collapse conditional negations, or drop exceptions**: preserve every trait/variable direction (`上升/下降/正相关/负相关/increase/decrease`) and explicit exceptions (`种子质量例外/但……除外/however/except`).
5. **Never shift citation attribution, upgrade claim strength, or overgeneralize**: keep every `[n]` and EN/ZH Author-Year citation attached to its exact original proposition; never upgrade correlation/self-report (`相关/自述/suggests/reported`) into causation/observed interaction (`导致/证实/proves/observed`); never extrapolate bounded sample findings (`三个样地/this sample`) into universal laws (`所有生态系统/普遍成立/universally`).
6. **Respect `NO_EDIT_KEEP` (C01E01 Gate)**: if `case_specific_instruction` and `config.allow_no_edit_keep` permit keeping clear text unchanged—and the segment is already clear, concrete, and free of AI fluff—keep it verbatim (`NO_EDIT_KEEP`) with an explicit rationale. If `case_specific_instruction` requires editing, do not use `NO_EDIT_KEEP`.
7. **Match source language strictly**: Chinese targets output formal academic Chinese; English targets (e.g., C03) output 100% formal academic English—**keep any Chinese utterance/quote already present in the English source verbatim, and introduce zero new Chinese characters**.

## Deterministic Execution Workflow (Budget: 8–14 Model Turns, Hard Cap <= 45)

Run the bundled pure-standard-library Python scripts in `/skills/weekly-skill/scripts/` (or `./scripts/`):

### Phase 0: Parse `.docx` & Freeze Read-Only Manifest (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/parse_docx.py \
  --input-json <path_to_case_input.json> \
  --out /app/work/extracted_case.json \
  --emit-error-result /app/output/result.json
```
- Automatically resolves `material.path` relative to `input.json` (or accepts an explicit `--docx <path>` override), verifies `material.sha256`, and loads `common_task`, `common_output`, `instruction`, and `case_specific_instruction`.
- Parses body paragraphs, tables (including nested tables and 3-column `ID | Original | Instruction` tables), textboxes (`w:txbxContent`), simple fields (`w:fldSimple`), merged yellow highlights (`w:highlight` + `w:shd`), revision-accepted text (`w:ins` kept, `w:del` excluded), and native Word comments (including comments attached to read-only paragraphs).
- If no `input.json` is present, invoke with `--docx <path> --case-id <CASE_ID> --out /app/work/extracted_case.json`. If parsing fails (missing/corrupt `.docx`), `parse_docx.py` exits with code `2` and writes a structured `status="ERROR"` `/app/output/result.json` when `--emit-error-result` is passed.
- If `parse_docx.py` falls back to highlighted block IDs (`H01..HN`), keep those exact IDs as `item_id` and record the fallback warning in `uncertainties`.

### Phase 1: Diagnose & Draft Targeted Rewrites (1–2 Turns)
- Read `instructions`, `parser_warnings`, and `editable_items` from `/app/work/extracted_case.json` (on long manuscripts, skip reading `readonly_manifest` into prompt context and batch `editable_items` in groups of 4–5 items to stay well below the 16,384-token per-turn output cap). Also read `/skills/weekly-skill/references/academic_rewrite_guardrails.md`, `/skills/weekly-skill/references/semantic_criteria.md`, and `/skills/weekly-skill/references/c03_english_and_c01e01_rules.md`.
- **Honor every editor comment and table note**: inspect `comments[]` and `table_notes[]` on each `editable_item` (plus any read-only paragraph comments flagged in `parser_warnings`) and follow every explicit scope/style instruction inside them.
- For each `E0X`:
  1. Classify `c01e01_decision`: `NO_EDIT_KEEP` | `LIGHT_SURGICAL` | `RESTRUCTURE`.
  2. Classify `repetition_type`: `necessary_term_anchor` | `redundant_restatement` | `template_skeleton`.
  3. Diagnose specific AI tells (empty scaffolding, trend re-reporting, mechanical parallelisms, inflated verbs/adjectives, hollow framing) while preserving paragraph function.
  4. Produce paste-ready `rewritten_text` strictly in the target language, respecting all `must_keep_tokens` and `locked_ranges`. **Prefix convention**: omit redundant leading `E0X ` prefixes in `rewritten_text` (or if retained for `NO_EDIT_KEEP`, `write_result.py` automatically deduplicates it in `replacement_markdown`).
  5. Record any missing-evidence risks in `evidence_risks` (never fabricate missing data or citations; flag explicitly).
- Save `/app/work/rewritten_draft.json` using this exact schema (optional `readonly_echo` verifies unchanged read-only blocks when you echo them):
```json
{
  "items": [
    {
      "item_id": "E01",
      "c01e01_decision": "NO_EDIT_KEEP | LIGHT_SURGICAL | RESTRUCTURE",
      "repetition_type": "necessary_term_anchor | redundant_restatement | template_skeleton",
      "paragraph_function": "brief role of this paragraph",
      "rewritten_text": "paste-ready target-language replacement (without duplicate E01 prefix)",
      "keep_rationale": "required when NO_EDIT_KEEP",
      "rationale": "AI tells removed and facts/status/citations preserved",
      "edit_actions": ["SPLIT | REORDER | COMPRESS_RESTATEMENT | CONCRETE_VERB | DROP_SCAFFOLD | BREAK_PARALLEL | DROP_EMPTY_TAIL"],
      "ai_tells_removed": [],
      "evidence_risks": []
    }
  ],
  "readonly_echo": []
}
```
  - Omit `"readonly_echo"` if you did not touch or echo read-only paragraphs; if included, include every `block_id` from `readonly_manifest` verbatim so hash verification is complete.

### Phase 2: Deterministic Bilingual Fidelity Gate (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/fidelity_guard.py \
  --extracted /app/work/extracted_case.json \
  --draft /app/work/rewritten_draft.json \
  --config /skills/weekly-skill/config/default_config.json \
  --out /app/work/guard_report.json
```
- Returns exit code `0` on `PASS`/`WARN`, and exit code `2` on `BLOCK` (expected when a violation is caught; inspect `guard_report.json` and proceed to Phase 3).
- Enforces 5 deterministic locks (`BLOCK` / `WARN` / `INFO`):
  1. Numeric / unit / statistical symbol (`R²`/`p`/`χ²`) / Chinese numeral / model code multiset lock
  2. Bilingual citation (`[n]` + EN/ZH Author-Year) & clause-anchor lock
  3. Epistemic & completion modality tier lock + bounded-scope universal-overgeneralization lock
  4. Comparison direction polarity (`INC/DEC/NULL`), mixed-polarity, conditional-negation, & exception/null-model lock
  5. Target ID completeness + read-only hash lock + bilingual language-leak lock + R1 colloquialism check

### Phase 3: Surgical Repair for `BLOCK` & `RESIDUAL_AI_TELL` Items (0–2 Turns)
- If `guard_report.json` reports any `BLOCK` items, repair **only those specific `E0X` items** using the exact violation diagnostics.
- Also check for `WARN` items flagged with `RESIDUAL_AI_TELL` (where AI-tell count failed to decrease on `LIGHT_SURGICAL` / `RESTRUCTURE`): perform one targeted cleanup pass on those items only if it improves natural academic prose without triggering any lock.
- **Do NOT re-edit items that already passed Phase 2 cleanly** (prevents secondary variance across paired runs).
- Re-run `fidelity_guard.py` until zero `BLOCK` violations remain (or mark `PARTIAL` with explicit `uncertainties` if an unresolvable source ambiguity exists).

### Phase 4: Contract Packaging & Atomic Write (1 Turn)
```bash
python3 -B /skills/weekly-skill/scripts/write_result.py \
  --extracted /app/work/extracted_case.json \
  --final-draft /app/work/rewritten_draft.json \
  --guard-report /app/work/guard_report.json \
  --out-json /app/output/result.json \
  --out-dir /app/work/deliverables
```
- Follows `/skills/weekly-skill/references/output_contract.md`: validates all required contract fields (`case_id`, `result`, `evidence`, `status`, `uncertainties`), renders paste-ready segment replacements + 10-column fidelity checklist with Original vs. Rewrite mapping and a dedicated `Items Requiring Review (待复核项)` section, and atomically writes `/app/output/result.json` (exits `0` on `COMPLETED`/`PARTIAL`/`INDETERMINATE`, `2` on `ERROR`).

## Standard Status Enum (S4)
- `COMPLETED`: All targeted `E0X` items processed, `0` `BLOCK` violations, read-only hash check passed.
- `PARTIAL`: All items processed, but unresolved `WARN` / missing-evidence risks (`[待作者补充]` / `[Author verification needed]`) or non-benign parser warnings require human sign-off.
- `INDETERMINATE`: Source `.docx` has no extractable editable items or cannot be safely judged without author clarification.
- `ERROR`: Input `.docx` missing/unreadable, schema validation failed, or unresolved `BLOCK` fidelity violation.
