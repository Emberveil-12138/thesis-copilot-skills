# Academic Fidelity Rewrite Playbook (C01 / C02 / C03)

Use this playbook during Phase 1 to outperform bare-LLM rewrites on **R3 (De-AI & Scene Fit, 35 pts)** and **V1/V4 (Incremental Gain & Stability)** with **zero fatal fidelity errors**.

## 1. Real Scholarship (DO NOT TOUCH) vs. AI Tells (REWRITE)
- **Leave alone**: evidence-tied single hedges (`suggests`, `可能`, `提示`), necessary Methods passive voice, exact domain terms, SI units, statistical symbols (`p < 0.05`, `R²`, `SES`), citations (`[n]`, `(Author, Year)`), and verbatim Chinese quotes inside English papers.
- **Target & eliminate**:
  - **EN excess tells**: `delve`, `underscore`, `pivotal`, `meticulous`, `intricate`, `foster`, `bolster`, `tapestry`, `robust` (unquantified), `multifaceted`, `serves as / stands as / boasts`, `It is important/worth noting that`, `not just X, but Y`, participle-tail padding (`, highlighting / underscoring / demonstrating / ensuring / reflecting...`), formulaic rule-of-three triads.
  - **ZH excess tells**: `值得注意的是`, `需要指出的是`, `综上所述`, `总体而言`, `不仅……而且……`, `一方面……另一方面……`, `在很大程度上归因于……进而体现出……`, dummy verbs (`进行检测`, `开展分析`, `实现……提升`), stacked hedges (`可能倾向于在一定程度上`), English-calque long pre-modifiers (`一个……的……的……`).
  - **Anti-substitution rule**: Never replace a deleted AI tell with another cliché (e.g., `值得注意的是` -> `需要指出的是`, `不仅…而且…` -> `同时，也`, `serves as` -> `plays a crucial role in`).

## 2. Seven-Move Structural Rewrite Protocol
1. **Pre-Edit Freeze**: Tag immutable anchors first — C01 status (`拟/待验证/待冻结/概念方案/暂定/有望`), numbers/units; C02 per-trait signs, seed-mass exception, null-model comparison (`零模型`), hedge tier; C03 research-plan vs. constructed-example status, self-report vs. interaction, exact citation attachment, verbatim Chinese quotes (zero new Chinese), bounded scope.
2. **Excise Meta-Frames**: Delete throat-clearing openers (`值得注意的是`, `It is worth noting that`); start directly with subject, condition, or finding.
3. **De-Nominalize**: Replace dummy verb + noun chains with direct verbs (`进行检测` -> `检测`; `实现……提升` -> `提高……`; `conduct an examination of` -> `examine`; `serves as an indicator of` -> `indicates`).
4. **Dismantle Formulaic Syntax**: Break `不仅……而且……` / `一方面……另一方面……` / `not only…but also…` by causal/temporal order or asymmetric split. Delete empty participle tails (`, highlighting the pivotal role of…`); if a tail carries a substantive claim, promote it to its own hedged sentence. Break decorative triads unless all 3 items are required variables.
5. **Compress Redundancy (C02 Core)**: Never re-narrate the same trend twice in one paragraph. State each trait's direction once; attach exceptions (`而种子质量例外`, `whereas…`) and null-model outcomes directly beside it.
6. **Discipline-Native Rhythm**: Place conditions/old info first and new findings at end-focus; alternate short anchor sentences with longer analytical sentences; keep every citation glued to its exact proposition.
7. **Calibrate Single Hedge & Diff**: Replace stacked hedges with **one** exact hedge matching original certainty; diff every anchor against Move 1 before saving.

## 3. Countable 3-Tier Decision Matrix (Per `E0X` Item — Locks V4 Stability)
- **`NO_EDIT_KEEP`**: Requires **BOTH** (a) `case_specific_instruction` and `config.allow_no_edit_keep` permit keeping clear text verbatim (e.g., `C01E01`), **AND** (b) **0** structural or lexical AI tells from Section 1. Return verbatim with explicit `keep_rationale`.
- **`LIGHT_SURGICAL`**: Exactly **1** localized tell in the `E0X` item (single dummy verb, meta-opener, banned lexical tell, stacked hedge, or copula avoidance) — OR `0` tells when keeping verbatim is disallowed. Fix **only** the flagged span; keep macro-syntax and sentence count identical.
- **`RESTRUCTURE`**: **≥2** tells anywhere in the `E0X` item, **OR** redundant trend re-reporting (C02), **OR** an overgeneralization / long calque requiring clause restructuring. Apply Moves 2–6 while locking Move 1 anchors.

## 4. High-Contrast Archetype Exemplars (Illustrative Patterns)

### C01 — Engineering Feasibility (Chinese)
- **Before**: `本概念方案拟通过融合红外热成像与无人机自主巡检技术，不仅能够显著提升叶片表面缺陷的识别效率，而且有望为后续运维决策提供有力支撑，但相关检测指标仍待进一步冻结与验证。`
- **Bad Surface Edit (Group A)**: `本方案整合了红外热成像和无人机巡检技术，大幅提高了缺陷识别效率，为运维决策提供了重要支撑，相关指标将于后续确认。` *(Fatal: drops `概念方案/拟/待冻结/待验证`, turns plan into fact.)*
- **High-Score Rewrite**: `本概念方案拟结合红外热成像与无人机自主巡检，以提高叶片表面缺陷的识别效率，并有望辅助后续运维决策；相关检测指标尚待冻结，实际效果亦待后续验证。` *(Keeps `概念方案/拟/识别效率/有望/后续/待冻结/待验证`; removes `不仅……而且……` and `有力支撑`.)*

- **C01E01 Clean Spec (`NO_EDIT_KEEP`)**: `表2列出的裂纹检出率指标（≥90%）为本阶段暂定目标值，拟在后续风场试飞中验证；若实测风速超过12 m/s，该阈值需结合信噪比重新评估并冻结。` -> Return **verbatim** (`NO_EDIT_KEEP`); 0 AI tells, exact numbers and pending status already crisp.

### C02 — Ecology Research Paper (Chinese)
- **Before**: `一方面，木质密度与最大树高随降水增加均表现出明显的上升趋势；另一方面，种子质量并未遵循相同规律，其在零模型检验中未显著偏离随机期望（p > 0.05），这在很大程度上说明环境过滤对不同性状的作用强度存在显著差异。`
- **Bad Surface Edit**: `木质密度、最大树高和种子质量随降水增加呈不同趋势，说明环境过滤对各性状影响不同。` *(Fatal: erases trait directions, seed-mass exception, and null-model `p > 0.05`.)*
- **High-Score Rewrite**: `随降水增加，木质密度与最大树高均呈上升趋势；种子质量则未遵循上述上升趋势，且在零模型检验中与随机期望无显著差异（p > 0.05）。这提示环境过滤对不同性状的作用强度存在明显差异。` *(Preserves exact exception scope, null-model `p > 0.05`, and uses one single hedge `提示`.)*

### C03 — English STEM Seminar Code-Switching Paper
- **Before**: `Furthermore, it is important to note that the instructor's strategic deployment of "对，然后呢" facilitates the maintenance of interactional flow, highlighting the pivotal role of translanguaging in scaffolding student reasoning (Li, 2018; Lin, 2015).`
- **Bad Surface Edit**: `Moreover, the teacher uses "对，然后呢" (yes, and then?) to keep class flowing, underscoring how code-switching supports thinking (Li, 2018).` *(Fatal: drops `Lin, 2015`, adds gloss, uses `underscoring` AI tell.)*
- **High-Score Rewrite**: `The instructor uses "对，然后呢" to maintain interactional flow, consistent with translanguaging accounts of scaffolding student reasoning (Li, 2018; Lin, 2015).` *(Zero fabricated provenance/actions; keeps verbatim quote, `student reasoning`, and both citations intact.)*

- **Before**: `Not only do participants report feeling more confident switching to Mandarin, but this constructed example also demonstrates how bilingual resources universally transform STEM seminars, reflecting an overarching shift toward inclusive pedagogy.`
- **High-Score Rewrite**: `While participants report greater confidence when switching to Mandarin, this constructed example illustrates only one plausible bilingual sequence in this seminar context—consistent with inclusive pedagogy locally, rather than a universal effect across STEM classrooms.` *(Preserves present tense `report`, hedged `inclusive pedagogy`, constructed-example status, and bounded scope.)*
