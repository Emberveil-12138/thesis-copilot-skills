---
name: thesis-multi-review
description: Run mutually blind multi-perspective thesis and proposal reviews (Advisor, Defense Committee, Undergrad/Master Spot-Check) plus a self-service Advisor Persona Builder and two-layer reference verification (offline script closure + AI web-search authenticity check). Use when the user asks to review a thesis or proposal from advisor/committee/spot-check angles, simulate defense Q&A, verify citation closure, or build a custom advisor review profile (多视角盲审 / 导师视角审稿 / 本硕抽检 / 答辩模拟 / 参考文献核验).
metadata:
  acknowledgments: "Mutually blind isolated review and freeze-before-synthesis protocol adapted from nature-reviewer."
---
# Thesis Multi-Review

Evaluate undergraduate and master's proposals or theses through strictly isolated reviewer lenses, freezing each report before cross-review synthesis.

## Supported Modes

### Mode A: Self-Service Advisor Persona Builder (`rubrics/advisor_persona_builder.md`)
When the user wants a custom advisor reviewer:
1. Guide them to gather public papers/theses supervised by their advisor, public talks/bios, and anonymized revision feedback.
2. Synthesize a reusable advisor profile saved **outside any git repository** by default at `~/.thesis-copilot/local_my_advisor.md` (if saved inside a workspace repo instead, verify `local_*.md` is present in `.gitignore` first) grounded strictly in supplied/verified material.

### Mode B: Multi-Perspective Blind Review
1. **Objective Precheck First**: Run `python scripts/precheck_integrity.py <draft> --degree <undergrad|master> -o ./out/precheck.json` (use `python3` on macOS/Linux if needed).
2. **Build Immutable Review Packet**: Package the draft + `precheck.json` + degree/stage scope without injecting suspected conclusions. For life sciences, agronomy, ecology, or bioinformatics theses, also attach `profiles/discipline_life_sci_agronomy_48.md` as the discipline-specific red-line reference.
3. **Isolated Review Passes (Freeze Before Synthesis)**:
   - Run each selected lens independently using its dedicated rubric (`~/.thesis-copilot/local_my_advisor.md`, `rubrics/defense_committee.md`, `rubrics/spot_check_undergrad.md` or `rubrics/spot_check_master.md`).
   - Do not let one role read or react to another role's output before all individual reports are frozen. If running in a single shared context without subagent isolation, explicitly disclose that limitation.
   - Every substantive item must carry a stable `Concern ID`, `Severity (Major/Minor)`, `Blocking (Yes/No)`, `Claim pointer`, `Evidence pointer`, and `Resolution test`. Never invent concerns to fill a quota.
4. **Post-Review Synthesis (`./out/consolidated_revision_plan.md`)**: Merge frozen reports into a prioritized checklist (`Blocking Red Lines > Major Logic/Evidence Gaps > Minor Polish`), explicitly flagging genuine disagreements between perspectives rather than erasing them.

## Reference Integrity & Defense Deliverables

- Run `python scripts/verify_references.py <draft.docx|md> -o ./out/ref_audit.json` to deterministically verify bidirectional citation closure (`cited_but_missing_in_bib`, `listed_but_uncited_in_body`), duplicates, and GB/T 7714-2015 formatting markers.
  - **Two-Layer Verification (Script + AI Web Search)**: Layer 1 (`verify_references.py`) runs 100% locally without network calls to catch missing/uncited/malformed/duplicate entries. Layer 2 uses the host AI agent's web-search capability (when enabled) to cross-check bibliographic truthfulness (DOI, title, authors, journal, year via Crossref/CNKI/Google Scholar public records) and flag well-formatted fabricated citations; if running in an offline host without web access, explicitly remind the author to verify existence via DOI/CNKI.
- After generating `consolidated_revision_plan.md`, optionally produce:
  - A point-by-point revision response table using `rubrics/revision_response_template.md`.
  - A 10-minute defense slide blueprint & Q&A cards using `rubrics/defense_ppt_blueprint.md`.
