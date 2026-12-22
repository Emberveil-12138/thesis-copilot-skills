# Academic Fidelity Rewrite (`academic-fidelity-rewrite`)

Bilingual (Chinese / English) fidelity-preserving academic rewriting Skill for targeted `.docx` manuscripts (`E01`–`E08` / yellow highlights). Built with **zero third-party dependencies** (Python 3.9+ standard library) for **Bohrium Challenge `ai-e194e609`**.

## What It Does
- Parses `.docx` manuscripts directly from OOXML (`word/document.xml`, `styles.xml`, `comments.xml`), extracting numbered `E0X` targets, yellow highlights (`w:highlight` / `w:shd`), tables (including nested tables and 3-column `ID | Original | Instruction` layouts), textboxes (`w:txbxContent`), accepted tracked changes (`w:ins` kept, `w:del` excluded), editor comments, and SHA-256 read-only paragraph hashes.
- Enforces **5 deterministic bilingual fidelity locks** (`BLOCK` / `WARN` / `INFO`) covering numbers/units/stats (`R²`, `p < 0.05`, Chinese numerals, alphanumeric model codes), numeric & EN/ZH Author-Year citations, study-status modality tiers, comparison directions & exceptions, read-only hash integrity, and bilingual language isolation.
- Outputs paste-ready replacement prose (`replacement_draft.md`), a 10-column fidelity checklist with Original vs. Rewrite mapping and a dedicated `Items Requiring Review (待复核项)` section (`fidelity_checklist.md`), and an atomically validated `result.json`.

## Quick Start (Standalone Reuse)
Always pass `-B` to `python3` to prevent `__pycache__` / `.pyc` generation.

1. **Parse a manuscript** (standalone `.docx` or official `input.json`):
   ```bash
   python3 -B scripts/parse_docx.py --docx path/to/manuscript.docx --case-id MY_CASE --out work/extracted_case.json
   # Or with official case input.json:
   python3 -B scripts/parse_docx.py --input-json path/to/input.json --out work/extracted_case.json --emit-error-result output/result.json
   ```
2. **Draft targeted rewrites** following `SKILL.md` (Phase 1) into `work/rewritten_draft.json`, honoring all `comments[]`, `table_notes[]`, and `NO_EDIT_KEEP` rules.
3. **Run deterministic fidelity gate** (exit `0` on `PASS`/`WARN`, exit `2` on `BLOCK`):
   ```bash
   python3 -B scripts/fidelity_guard.py --extracted work/extracted_case.json --draft work/rewritten_draft.json --config config/default_config.json --out work/guard_report.json
   ```
4. **Package final deliverables atomically**:
   ```bash
   python3 -B scripts/write_result.py --extracted work/extracted_case.json --final-draft work/rewritten_draft.json --guard-report work/guard_report.json --out-json output/result.json --out-dir work/deliverables
   ```

## Local Verification
```bash
python3 -B tests/smoke_test.py
python3 -B tests/adversarial_test.py
```

## Directory Layout
- `SKILL.md`: Agent execution protocol, redlines, and S4 runtime/reproducibility spec.
- `SUBMISSION.md`: Challenge submission brief, out-of-scope boundaries, reuse guide, and known limitations.
- `scripts/`: `parse_docx.py`, `lock_extractor.py`, `fidelity_guard.py`, `write_result.py`.
- `references/`: `rewrite_playbook.md`, `c03_english_and_c01e01_rules.md`, `academic_rewrite_guardrails.md`, `semantic_criteria.md`, `output_contract.md`.
- `config/`: `default_config.json`, `rewrite_config.schema.json`.
- `tests/`: `smoke_test.py` (7 end-to-end tests incl. DSH runtime pruner & manifest gate) & `adversarial_test.py` (54 regression & edge-case tests).
- `m02_p01/`: Honest local verification manifest and clearly labeled synthetic demo run (`synthetic_demo/`).

## License
MIT License — see `LICENSE` and `THIRD_PARTY_NOTICES.md`.
