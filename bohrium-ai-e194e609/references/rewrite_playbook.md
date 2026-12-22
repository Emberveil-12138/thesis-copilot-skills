# Academic Fidelity Rewrite Playbook (C01 / C02 / C03)

Use in Phase 1 to beat bare-LLM baselines on **R3 (35 pts)** and **V1/V4** with **zero fatal fidelity errors**.

## 1. Real Scholarship (KEEP) vs. AI Tells (REWRITE)
- **Leave alone**: evidence-tied single hedges (`suggests`, `可能`, `提示`), necessary Methods passive voice, true sequential steps (`第一阶段…第二阶段…`), domain terms, SI units, stats (`p < 0.05`, `R²`, `SES`), citations (`[n]`, `(Author, Year)`), and verbatim Chinese quotes in English papers.
- **Explicit AI tells (Eliminate)**:
  - **EN**: `delve`, `underscore`, `pivotal`, `meticulous`, `intricate`, `foster`, `bolster`, `tapestry`, unquantified `robust`, `multifaceted`, `serves as/stands as/boasts`, `It is important/worth noting that`, `not just X, but Y`, participle-tail padding (`, highlighting/underscoring/demonstrating/reflecting...`), decorative triads.
  - **ZH**: `值得注意的是`, `需要指出的是`, `综上所述`, `总体而言`, `不仅……而且……`, `一方面……另一方面……`, `在很大程度上归因于……进而体现出……`, dummy verbs (`进行检测`, `开展分析`, `实现……提升`), stacked hedges (`可能倾向于在一定程度上`), long calque pre-modifiers (`一个……的……的……`).
- **Implicit AI issues (regex misses these — MUST still rewrite)**: duplicate trend re-reporting (C02), abstract inflation/empty closing claims, flat monotonous cadence, buried subjects.
- **Anti-substitution**: Never swap one cliché for another (`值得注意的是`->`需要指出的是`, `不仅…而且…`->`同时，也`, `serves as`->`plays a crucial role in`).

## 2. Case Register & Pre-Write R2 Check
Verify 4 R2 anchors before editing: **(1) negative scope** (`未/无/仅/not/only`), **(2) self-report/observation vs. interaction/causation**, **(3) study/example status & stage order**, **(4) citation-claim binding**.
- **C01 Engineering (ZH)**: Crisp action–parameter–constraint cadence; zero rhetorical adjectives; keep tolerances, codes, stage order (`先…再…`), and pending/to-be-frozen status (`概念方案/拟/暂定/待冻结/待验证`).
- **C02 Ecology (ZH)**: Hedged empirical narrative; state each trait's direction once (compress duplicate trend re-reporting); attach exceptions (`种子质量例外`) and null-model outcomes (`零模型`, `p > 0.05`) directly beside it.
- **C03 English + ZH Quotes (EN)**: Native academic English (front key finding, cut `Moreover`/participial tails); lock `“中文引语”` byte-for-byte with **zero new Chinese**; separate self-report from observed interaction and constructed examples.

## 3. Highlight-First 3-Step Protocol & 3-Tier V4 Gate
1. **Locate every `E0X_Hi` yellow highlight** in `extracted_brief.md` + `editor_notes`; record each action in `highlight_actions`.
2. **Apply 7-Move Rewrite**: Freeze `locked_anchors` -> resolve highlights -> excise meta-frames -> de-nominalize dummy verbs -> dismantle parallelisms/triads/participle tails -> compress duplicate trends -> tune old->new rhythm & single hedge, adjusting paragraph-internal cohesion.
3. **Diff every anchor** (numbers, stats, citations, status, stage order, directions, exceptions, verbatim quotes) before saving.

**Highlight-Driven 3-Tier Gate (Per `E0X` — NEVER gate on regex `tells == 0`, NO `<=8%` cap)**:
- **`NO_EDIT_KEEP`**: Permitted by `case_specific_instruction` & config (e.g. `C01E01`), AND 0 prose-targeting highlights, AND passes all 6 checks (no meta-frames, parallelism/triads, duplicate trends, abstract inflation, dummy-verb bloat, or flat rhythm). Return verbatim with `keep_rationale`.
- **`LIGHT_SURGICAL`**: 1 localized highlight, note, or tell with crisp macro-syntax. Clean target span + local cohesion thoroughly; no synonym churn.
- **`RESTRUCTURE`**: `>=2` highlights (or highlight `>=25%` of segment), OR duplicate trend re-reporting, OR abstract inflation/overgeneralization, OR mechanical parallelism/calque. Apply `>=1` structural move.

## 4. High-Contrast Archetype Exemplars (With `【H1:...】` Targets)

### C01 — Engineering Feasibility (Chinese)
- **Before**: `本概念方案拟通过融合红外热成像与无人机自主巡检技术，【H1:不仅能够显著提升叶片表面缺陷的识别效率，而且有望为后续运维决策提供有力支撑】，但相关检测指标仍待进一步冻结与验证。`
- **Bad Group-A Edit**: `本方案整合了红外热成像和无人机巡检技术，大幅提高了缺陷识别效率，为运维决策提供了重要支撑，相关指标将于后续确认。` *(Fatal: drops `概念方案/拟/待冻结/待验证`, turns plan into fact.)*
- **High-Score Rewrite**: `本概念方案拟结合红外热成像与无人机自主巡检，以提高叶片表面缺陷的识别效率，并有望辅助后续运维决策；相关检测指标尚待冻结，实际效果亦待后续验证。` *(Resolves H1 by cutting `不仅……而且……` and `有力支撑`, keeping `概念方案/拟/识别效率/有望/待冻结/待验证`.)*
- **C01E01 (`NO_EDIT_KEEP`)**: `表2列出的裂纹检出率指标（≥90%）为本阶段暂定目标值，拟在后续风场试飞中验证；若实测风速超过12 m/s，该阈值需结合信噪比重新评估并冻结。` -> Verbatim (`NO_EDIT_KEEP`; 0 prose highlights, exact numbers & pending status already crisp).

### C02 — Ecology Research Paper (Chinese)
- **Before**: `【H1:一方面，木质密度与最大树高随降水增加均表现出明显的上升趋势；另一方面】，种子质量并未遵循相同规律，其在零模型检验中未显著偏离随机期望（p > 0.05），【H2:这在很大程度上说明环境过滤对不同性状的作用强度存在显著差异】。`
- **Bad Group-A Edit**: `木质密度、最大树高和种子质量随降水增加呈不同趋势，说明环境过滤对各性状影响不同。` *(Fatal: erases trait signs, seed-mass exception, and null-model `p > 0.05`.)*
- **High-Score Rewrite**: `随降水增加，木质密度与最大树高均呈上升趋势；种子质量则未遵循上述上升趋势，且在零模型检验中与随机期望无显著差异（p > 0.05）。这提示环境过滤对不同性状的作用强度存在明显差异。` *(Resolves H1/H2 with single hedge `提示`, preserving trait signs, seed-mass exception, and null-model `p > 0.05`.)*

### C03 — English STEM Seminar Code-Switching Paper
- **Before**: `【H1:Furthermore, it is important to note that】 the instructor's strategic deployment of "对，然后呢" facilitates the maintenance of interactional flow, 【H2:highlighting the pivotal role of translanguaging in scaffolding student reasoning】 (Li, 2018; Lin, 2015).`
- **Bad Group-A Edit**: `Moreover, the teacher uses "对，然后呢" (yes, and then?) to keep class flowing, underscoring how code-switching supports thinking (Li, 2018).` *(Fatal: drops `Lin, 2015`, adds gloss, uses `underscoring`.)*
- **High-Score Rewrite**: `The instructor uses "对，然后呢" to maintain interactional flow, consistent with translanguaging accounts of scaffolding student reasoning (Li, 2018; Lin, 2015).` *(Resolves H1/H2, keeps verbatim quote, zero new Chinese, and binds both citations to their claim.)*
- **Before**: `【H1:Not only do participants report feeling more confident switching to Mandarin, but this constructed example also demonstrates how bilingual resources universally transform STEM seminars】, reflecting an overarching shift toward inclusive pedagogy.`
- **High-Score Rewrite**: `While participants report greater confidence when switching to Mandarin, this constructed example illustrates only one plausible bilingual sequence in this seminar context—consistent with inclusive pedagogy locally, rather than a universal effect across STEM classrooms.` *(Preserves present-tense self-report `report`, constructed-example status, and bounded scope.)*
