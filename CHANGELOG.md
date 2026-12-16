# Changelog

All notable changes to `thesis-copilot-skills` are documented in this file.

## [1.2.1] - 2026-12-14
### Fixed
- **Packaging & Testing**: Added `[tool.setuptools] packages = []` to `pyproject.toml` (keeping `license = {text = "MIT"}` for `packaging<24.2` compatibility) so `pip install -e ".[dev]"` succeeds cleanly; added `.pytest_cache/` to `.gitignore`, a standalone `__main__` runner, and 6 new regression tests (17/17 passing, including basic schema integrity checks across all 13 `profiles/**/*.json` files).
- **Cross-Platform & Install Paths**: Separated WorkBuddy (`~/.workbuddy/skills/`) from CodeBuddy (`~/.codebuddy/skills/`), instructed installing `profiles/` alongside `skills/`, and replaced `/tmp/...` & `python3` examples with Windows/macOS/Linux-safe `./out/...` & `python`.
- **Conflict Priority Alignment**: Unified all remaining files (`thesis-template-kit/SKILL.md`, `universal_norm_checklist.md`, `docs/template_comparison_analysis.md`, `thesis-orchestrator/SKILL.md`) to **学校规范 > 学院细则 > 模板本身 > GB/T 1.1-2020**.
- **Privacy & Script Hardening**: Moved default advisor persona path outside git repos (`~/.thesis-copilot/local_my_advisor.md`); redacted `meta.source_file` by default in `extract_template.py` (with `--keep-source-filename` opt-in) and fixed raw docstring `r"""` escape warnings.
- **Deterministic Gates & Contracts**: Added `l3_placeholder_gate` (`[待作者补充]` residual check) and `.docx` `--help` fix in `detect_academic_ai.py`; added figure/table caption sequence continuity checks (`FMT-CAPTION-SEQ-FIG`/`TBL`) and `expected`/`actual`/`auto_fixable` fields in `audit_docx.py`.
- **Docs & Discoverability**: Added Chinese trigger keywords to all 4 `SKILL.md` descriptions, documented `--scores` JSON schema, linked `profiles/discipline_life_sci_agronomy_48.md` in `thesis-multi-review`, aligned `ARCHITECTURE.md` with actual repo files, clarified script vs `profiles/` relative paths, included `tests/` & `examples/` in the plugin bundle, and upgraded reference verification to a two-layer protocol (offline script closure + AI host web-search authenticity check).

## [1.2.0] - 2026-12-13
### Added
- Rolled back v1.1.0 Goodhart overfitting and introduced **D1–D3 discourse gates** + **G1–G6 LZU-13 Green-Zone corpus rules** in `academic-style-calibrator`, validated via 4-stage Tencent Zhuque ablation (100% Red -> 0% Red / 25.59% Orange / 74.41% Green under 100% formal academic register `R1=PASS`).
- Broadened `profiles/discipline_life_sci_agronomy_48.md` to life sciences, agronomy, ecology, and bioinformatics.
- Upgraded `README.md` to detailed Chinese documentation with 1-click AI install and LZU template/corpus specialization.

## [1.0.0] - 2026-12-12
### Added
- Initial release with 4 modular skills (`thesis-orchestrator`, `thesis-template-kit`, `academic-style-calibrator`, `thesis-multi-review`), 7 deterministic Python scripts, 4 LZU template specs, and 9 anonymized LZU interdisciplinary exemplar baselines (13 theses, 502,337 CJK chars).
