---
name: thesis-template-kit
description: Extract, normalize, cross-check, and audit formatting specifications from undergraduate and master's thesis or proposal templates (.docx manuscripts, .docx form tables, and LaTeX .cls/.tex files). Use when the user uploads a university thesis/proposal template, asks to parse formatting rules, compare Word/LaTeX templates against official PDF guidelines, or audit a draft thesis (论文模板提取 / 格式体检 / 三线表检查 / 学院规范冲突裁决).
---
# Thesis Template Kit

Parse arbitrary university thesis or proposal templates into a standardized `style_spec.json`, cross-check template files against written guidelines, and deterministically audit `.docx` drafts.

## When to Use

- The user uploads a `.docx` thesis template, `.docx` proposal registration form, or LaTeX `.cls`/`.tex` template.
- The user wants to compare differences between undergraduate and master's formatting specs or between Word and LaTeX templates.
- The user wants to audit a thesis `.docx` draft against an extracted `style_spec.json` (margins, fake headings, line spacing, three-line tables, and figure/table caption sequence continuity).

## Steps

1. **Run deterministic extraction first**: Execute `python scripts/extract_template.py <template_file> -o ./out/school.style_spec.json` (use `python3` on macOS/Linux if needed). Never eyeball margins, font sizes, or table row heights manually when the script can read OOXML or TeX directives directly.
2. **Inspect quality warnings**: Review `template_quality_warnings` in the output JSON (e.g., `Normal` direct formatting on headings, exact row height clipping in proposal forms, or left-aligned captions in LaTeX `.cls`).
3. **Cross-check against official written PDF specs (if provided)**: Compare margins, header text, heading bold/spacing, caption alignment, keyword delimiters, and required sections. Record all conflicts explicitly and ask the user which source takes precedence (default: **学校规范 > 学院细则 > 模板本身 > GB/T 1.1-2020**).
4. **Save reusable profile**: Store verified, anonymized profiles under `profiles/` for downstream auditing.

## Gotchas

- Official university `.docx` templates frequently conflict with their own PDF guidelines and often apply direct formatting on `Normal` instead of named `Heading` styles.
- Proposal templates are usually `docx_form_table` layouts with merged cells and checkboxes (`□`), not heading-based manuscripts.
- LaTeX `.cls` files often declare geometry inside `\RequirePackage[...]{geometry}` rather than `\geometry{...}`.

## Norm Precedence & Interactive Conflict Resolution

Load `references/universal_norm_checklist.md` (template blind-spot rules + GB/T 1.1-2020 fallback) and any matching discipline profile under `profiles/` (such as `profiles/discipline_life_sci_agronomy_48.md`).

Follow `references/conflict_resolution_policy.md` strictly:
- Default precedence: **University Written Spec (Tier 1 / 学校规范) > College/Advisor Checklist (Tier 2 / 学院细则) > Word/LaTeX Template (Tier 3 / 模板本身) > GB/T 1.1-2020 (Tier 4)**.
- Whenever two tiers conflict (for example, `80-95%` vs `80%～95%`, three-line table `0.75pt` vs `0.5pt`, or template header text mismatch), **never silently override** — present both rules clearly with Tier 1 recommended by default, and let the user choose before making changes.

## Automated Draft Audit

- Run `python scripts/audit_docx.py <draft.docx> --spec <school.style_spec.json> -o ./out/format_audit.json` to deterministically verify page margins, heading style bindings, sub-1.0 line spacing, three-line table borders, and figure/table caption numbering continuity.
- Note: `audit_docx.py` is a deterministic **auditor** (read-only) to avoid corrupting complex Word field codes, section breaks, or cross-references; apply confirmed fixes carefully in Word or via user-approved edits.
