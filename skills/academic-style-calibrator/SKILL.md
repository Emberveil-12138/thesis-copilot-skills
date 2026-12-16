---
name: academic-style-calibrator
description: Calibrate Chinese undergraduate and master's thesis prose via the L1-L6 engineering workflow: typography preprocessing (Pangu space cleanup & non-citation parenthesis reduction), exemplar style profiling, tiered AI-tone detection, green-zone freeze, 3-way subagent cross-verification, and stop-loss gating. Use when the user asks to learn writing style from exemplar theses, reduce AI tone (降AI率 / 去AI味 / 学术润色), or run before-and-after style audits.
metadata:
  acknowledgments: "Architecture synthesizes empirical L1-L6 engineering gates with lieflat-less-ai-tone (MIT License), Humanizer-zh (MIT License), and Voice Card exemplar profiling."
---
# Academic Style Calibrator (L1–L6 Workflow, v1.2.1)

Align thesis drafts with target-discipline scholarship while removing formulaic AI signals without altering facts, statistical qualifiers, or terminology. Read `references/l1_l6_engineering_playbook.md` and `references/academic_rewrite_guardrails.md` before rewriting.

## Workflow (Strict Layered Pipeline)

1. **L1 Typography Preprocessing (Highest Leverage First)**:
   - Run `python scripts/preprocess_typography.py <draft.md|draft.docx> -o ./out/<cleaned.md|cleaned.docx> --report ./out/l1_report.json` (match output extension to input) (use `python3` on macOS/Linux if needed).
   - Strip manual CJK-Latin/Number Pangu spaces while preserving `number + SI unit` (`4 °C`, `19 d`, `700 μmol·m⁻²·s⁻¹`), English word spaces, and figure/table labels (`图 1`, `表 1`); enable Word native `autoSpaceDE`/`autoSpaceDN` + `w:hint="eastAsia"`.
   - Reduce non-citation explanatory parentheses by `>= 80%` (keep only first-mention Latin taxa, statutory abbreviations, and citations).
2. **Exemplar Profiling + L2–L4 Tiered Detection**:
   - Optionally run `python scripts/profile_exemplars.py <exemplars...> --discipline "<name>" -o profiles/<discipline>.style_profile.json`.
   - Run `python scripts/detect_academic_ai.py ./out/cleaned.md [--baseline <style_profile.json>] [--scores <aigc_scores.json>] --out ./out/before.json --candidates-out ./out/candidates.json`.
   - Optional `--scores <aigc_scores.json>` schema (pass real per-segment scores from an external AIGC detector for L5/L6 gating):
     ```json
     {
       "overall_suspect_pct": 18.5,
       "ai_feature_pct": 0.0,
       "segments": [
         {"id": "sec2_p1", "score": 0.28, "is_core_body": true},
         {"id": "sec2_p2", "score": 0.62, "is_core_body": true}
       ]
     }
     ```
   - Assess extracted semantic candidates independently using closed labels in `references/semantic_criteria.md`.
3. **Pre-Edit Diagnostic Gate (Wait for User Confirmation)**:
   - Deliver a readable report covering L1 metrics, L2 semicolon/skeleton hits, L3 repetitive-template & `l3_placeholder_gate` (`[待作者补充]` residual check), L4 structural flags, D1–D3 discourse flags, G1–G5 Green-Zone corpus metrics, and untouched X-tier items (section heading ordinals, exact data, normal sentence-length CV). **Do not rewrite until confirmed.**
4. **L2–L5 Surgical Rewrite, Green-Zone Freeze & 3-Way Subagent Escalation**:
   - Enforce **Green-Zone Freeze**: never modify segments with AIGC `< 0.45`; only surgically edit segments `>= 0.50`.
   - Replace textbook platitudes with **empirical details + rejected-alternative reasoning (L3)**; compress standalone meta-commentary to `200–260` chars and frame long parallel lists with a `20–30` char intro sentence (L4). **No-Source Placeholder Gate**: if the source draft or user notes lack concrete parameters/rejected alternatives, NEVER invent them—insert `[待作者补充：请据实填写具体参数/实验依据]` for the author to fill (verified before submission via `l3_placeholder_gate`).
   - If 2 single-model iterations stall or rebound, launch **3 parallel subagents** (Forensics Agent comparing deep-green `<0.35` exemplars vs stubborn blocks -> Independent Rewrite Agent -> Lead Verifier cross-checking constraints and running script validation).
5. **L6 Auto-Stop & Final Human-AI Division**:
   - Trigger **Auto-Stop** once `AI feature = 0%`, core body/review `< 0.35`, and overall suspect `<= 20%`.
   - If a university strictly requires `< 10%`, stop AI-rewriting-AI; instruct the author to hand-type the remaining 1–2 orange blocks from their data table/outline (5–10 min), then use this skill strictly for italic/number/layout verification.

## Mode B: Direct Generation Protocol (`Draft-DeAI-Calibrate`, v1.2.1)
When the user asks to directly draft an academic abstract or thesis section from an outline/data table:
1. Follow `references/direct_generation_protocol.md` (derived from 13 LZU master's theses + 6 controlled Zhuque experiments):
   - **Formal Register & L1/L2 Compliance**: Enforce `R1 == 0` (never use colloquialisms to chase lower scores); on short abstracts (`< 900` chars), strictly maintain `0` non-citation semicolons, `0` same-sentence `：`+`；` nesting, and minimal parentheses (never project full-body punctuation densities onto abstracts).
   - **D1–D3 Discourse Anti-Patterns**: Ban stacked coined module acronyms (D1), break `[did X, preserved/improved/reduced Y]` trailing benefit symmetry (D2), and eliminate 3-sentence parallel benchmark-scorecard endings (D3).
   - **G1–G6 LZU Green-Zone Formal Features**: Maintain core-term persistence instead of synonym-cycling (G1), mix concise 15–28 char analytical anchors with full 75–110 char mechanism sentences (G2), use asymmetric paragraph lengths (G3), cap `在…上/中/部分` locative-shell openers to `<= 10%` (G4), restore unpacked Chinese syntax (`和` > `与`, `X与Y <= 4‰`, natural `的`/`而/但/则`, G5), and include real empirical friction, hardware trade-offs, or residual failure boundaries (G6).
2. Enforce the **No-Source Placeholder Gate** (`[待作者补充：...]`) whenever concrete experimental parameters or rejected alternatives are absent.
3. Silently run `preprocess_typography.py` and `detect_academic_ai.py` before delivery; confirm `r1_academic_register_gate == PASS`, `l2_semicolon_gate == PASS`, `d_tier_discourse_gate == PASS`, `b6_rhythm_and_clause_variance == PASS`, and A/B/G-tier metrics within target ranges (max 2 surgical revision loops), and report any `[待作者补充]` flags from `l3_placeholder_gate` for the author to fill.
4. **Honest Ceiling (L6 Handoff)**: Mode B clears Red-zone discourse skeletons and shifts formal prose toward Yellow/Green without violating R1, but never guarantees 0% on neural detectors. Stop automated rewriting after 2 loops; if stubborn Yellow/Orange spans remain or `< 10%` is required, hand off to the author for a 3–5 minute manual pass on paragraph openers, 1–2 causal merges/splits, and 3–5 personal verb habits.
