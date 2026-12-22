# Academic Fidelity Rewrite Playbook (C01 / C02 / C03)

Use during Phase 1 to beat bare-LLM baselines on **R3 (De-AI & Scene Fit, 35 pts)** and **V1/V4 (Gain & Stability)** with **zero fatal fidelity errors**.

## 1. X-Tier Real Scholarship (DO NOT TOUCH) vs. AI Tells (REWRITE)
- **X-Tier (Never rewrite for AI-tone alone)**: evidence-tied single hedges (`suggests`, `可能`, `提示`), necessary Methods passive voice, true sequential enumerators (`首先…其次…` marking real workflow steps), canonical domain definitions, SI units, stats (`p < 0.05`, `R²`, `SES`), citations (`[n]`, `(Author, Year)`), and verbatim Chinese quotes in English papers.
- **A/B-Tier Targets (Eliminate)**:
  - **EN**: `delve`, `underscore`, `pivotal`, `meticulous`, `intricate`, `foster`, `bolster`, `tapestry`, unquantified `robust`, `multifaceted`, `serves as/stands as/boasts`, `It is important/worth noting that`, `not just X, but Y`, participle-tail padding (`, highlighting/underscoring/demonstrating/reflecting...`), decorative triads.
  - **ZH**: `值得注意的是`, `需要指出的是`, `综上所述`, `总体而言`, `不仅……而且……`, `一方面……另一方面……`, `在很大程度上归因于……进而体现出……`, dummy verbs (`进行检测`, `开展分析`, `实现……提升`), stacked hedges (`可能倾向于在一定程度上`), long calque pre-modifiers (`一个……的……的……`).
  - **Anti-substitution**: Never swap one cliché for another (`值得注意的是`->`需要指出的是`, `不仅…而且…`->`同时，也`, `serves as`->`plays a crucial role in`).

## 2. Case Register Differentiation & Pre-Write R2 Check
Before editing each item, verify 4 R2 anchors: **(1) negative scope** (`未/无/仅/not/only`), **(2) observation vs. causation**, **(3) study status**, **(4) citation-to-claim binding**.
- **C01 Engineering (ZH)**: Crisp action–parameter–constraint cadence; zero rhetorical adjectives; preserve exact tolerances, codes, and pending/to-be-frozen status (`概念方案/拟/暂定/待冻结/待验证`).
- **C02 Ecology (ZH)**: Hedged empirical narrative; state each trait's direction once (never re-narrate); attach exceptions (`种子质量例外`) and null-model outcomes (`零模型`, `p > 0.05`) directly beside it; vary sentence length without colloquializing.
- **C03 English with ZH Quotes (EN)**: Native academic English (front key finding, cut `Moreover`/participial tails); lock `“中文引语”` byte-for-byte with **zero new Chinese**; preserve self-report vs. interaction and constructed-example boundaries.

## 3. Seven-Move Protocol & Deterministic 3-Tier V4 Gate
1. **Freeze** immutable anchors (status, numbers, directions, exceptions, citations, quotes).
2. **Excise** meta-frames (`值得注意的是`, `It is worth noting that`); open directly with subject/condition/finding.
3. **De-Nominalize** dummy verbs (`进行检测`->`检测`, `conduct an examination`->`examine`, `serves as`->`is`).
4. **Dismantle** parallelisms (`不仅……而且……`, `一方面……另一方面……`, `not only…but also…`), decorative triads, and empty participle tails (promote substantive tails to hedged sentences).
5. **Compress** duplicate trend re-reporting (C02) while preserving every trait sign and exception.
6. **Rhythm & Cohesion**: Old->new flow, alternate short anchor + analytical sentences, keep citations glued to claims.
7. **Calibrate Single Hedge & Diff**: Keep one exact hedge; diff every anchor against Move 1.

**Countable 3-Tier V4 Gate (Per `E0X`)**:
- **`NO_EDIT_KEEP`**: BOTH (a) `case_specific_instruction` & `config.allow_no_edit_keep` permit keeping clear text verbatim (e.g., `C01E01`), AND (b) `0` tells. Return verbatim with `keep_rationale`.
- **`LIGHT_SURGICAL`**: Either `1` localized tell (fix flagged span only; keep macro-syntax), OR `0` tells when keep is disallowed (`MINIMAL_POLISH`: exclude X-tier before counting tells; apply 1 micro-edit in deterministic order — 1. cut 1 dummy verb `进行/开展/对…进行` -> 2. tighten 1 modifier -> 3. fallback cadence/punctuation tweak keeping char edit ratio `<=8%`; zero synonym cycling).
- **`RESTRUCTURE`**: `>=2` tells, duplicate trend re-reporting (C02), or overgeneralization/long calque. Apply Moves 2–6 (require `>=1` structural move, never synonym swaps only).

## 4. High-Contrast Archetype Exemplars

### C01 — Engineering Feasibility (Chinese)
- **Before**: `本概念方案拟通过融合红外热成像与无人机自主巡检技术，不仅能够显著提升叶片表面缺陷的识别效率，而且有望为后续运维决策提供有力支撑，但相关检测指标仍待进一步冻结与验证。`
- **Bad Group-A Edit**: `本方案整合了红外热成像和无人机巡检技术，大幅提高了缺陷识别效率，为运维决策提供了重要支撑，相关指标将于后续确认。` *(Fatal: drops `概念方案/拟/待冻结/待验证`.)*
- **High-Score Rewrite**: `本概念方案拟结合红外热成像与无人机自主巡检，以提高叶片表面缺陷的识别效率，并有望辅助后续运维决策；相关检测指标尚待冻结，实际效果亦待后续验证。`
- **C01E01 (`NO_EDIT_KEEP`)**: `表2列出的裂纹检出率指标（≥90%）为本阶段暂定目标值，拟在后续风场试飞中验证；若实测风速超过12 m/s，该阈值需结合信噪比重新评估并冻结。` -> Verbatim (`NO_EDIT_KEEP`; 0 tells).

### C02 — Ecology Research Paper (Chinese)
- **Before**: `一方面，木质密度与最大树高随降水增加均表现出明显的上升趋势；另一方面，种子质量并未遵循相同规律，其在零模型检验中未显著偏离随机期望（p > 0.05），这在很大程度上说明环境过滤对不同性状的作用强度存在显著差异。`
- **Bad Group-A Edit**: `木质密度、最大树高和种子质量随降水增加呈不同趋势，说明环境过滤对各性状影响不同。` *(Fatal: drops directions, seed-mass exception, null-model `p > 0.05`.)*
- **High-Score Rewrite**: `随降水增加，木质密度与最大树高均呈上升趋势；种子质量则未遵循上述上升趋势，且在零模型检验中与随机期望无显著差异（p > 0.05）。这提示环境过滤对不同性状的作用强度存在明显差异。`

### C03 — English STEM Seminar Code-Switching Paper
- **Before**: `Furthermore, it is important to note that the instructor's strategic deployment of "对，然后呢" facilitates the maintenance of interactional flow, highlighting the pivotal role of translanguaging in scaffolding student reasoning (Li, 2018; Lin, 2015).`
- **Bad Group-A Edit**: `Moreover, the teacher uses "对，然后呢" (yes, and then?) to keep class flowing, underscoring how code-switching supports thinking (Li, 2018).` *(Fatal: drops `Lin, 2015`, adds gloss, uses `underscoring`.)*
- **High-Score Rewrite**: `The instructor uses "对，然后呢" to maintain interactional flow, consistent with translanguaging accounts of scaffolding student reasoning (Li, 2018; Lin, 2015).`
- **Before**: `Not only do participants report feeling more confident switching to Mandarin, but this constructed example also demonstrates how bilingual resources universally transform STEM seminars, reflecting an overarching shift toward inclusive pedagogy.`
- **High-Score Rewrite**: `While participants report greater confidence when switching to Mandarin, this constructed example illustrates only one plausible bilingual sequence in this seminar context—consistent with inclusive pedagogy locally, rather than a universal effect across STEM classrooms.`
