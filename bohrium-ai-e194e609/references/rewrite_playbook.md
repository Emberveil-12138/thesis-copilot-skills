# Academic Fidelity Rewrite Playbook v9.3 (C01 / C02 / C03)

Designed to beat bare-LLM baselines on **R3 (35 pts)**, **V1/V2/V4**, and **S1/S2 behavior** with **zero R1/R2 fatal errors**.

## 1. Molecular Facts Decoupling (Why Bold Rewrites Stay 100% Faithful)
Before editing each `E0X`, inspect `highlighted_targets`, `editor_notes`, and `locked_anchors`, and separate **what must not change** from **what should be rewritten**:
- **`[VERIFIABLE]` (Lock 6 slots)**: `entity | predicate/relation | numbers/units/stats | scope/negation (未/无/仅/not/only) | status/hedge/stage-order | citation binding`. Keep every slot bi-directionally entailed (**Forward**: zero omissions; **Backward**: zero unsupported additions or upgrades).
- **`[DISCOURSE]` (Rewrite freely)**: meta-frames, dummy verbs, symmetrical conjunctions, participle tails, duplicate trend re-statements, and inflated closing commentary.
- **Real scholarship (DO NOT TOUCH)**: evidence-tied single hedges (`suggests/可能/提示`), necessary Methods passive voice, true sequential steps (`第一阶段…第二阶段…`), domain terms, SI units, stats (`p < 0.05`, `R²`, `SES`), citations (`[n]`, `(Author, Year)`), and verbatim Chinese quotes inside English papers.

## 2. Four Structural Operators (Beyond Synonym Swaps)
Never substitute one cliché for another (`值得注意的是`->`需要指出的是`, `不仅…而且…`->`同时，也`, `serves as`->`plays a crucial role`). Attack the 4 deep dimensions reviewers actually score (**Density, Repetition, Templatedness, Coherence**):
1. **Excise Meta-Frames & Boilerplate**: Delete `值得注意的是/需要指出的是/综上所述/总体而言/不难发现/基于以上分析/It is important to note that`; open directly with the variable, condition, or finding.
2. **Compress Duplicate Trend Re-Reporting (C02 Core)**: Never narrate the same trait/direction twice (first with data, then with adjectives). State each trait's direction **once**; attach exceptions (`种子质量例外`) and null-model outcomes (`零模型`, `p > 0.05`) directly beside it.
3. **De-Nominalize & Deflate Abstraction**: Replace dummy verbs (`进行检测`->`检测`, `开展分析`->`分析`, `实现…提升`->`提高…`, `conduct an examination`->`examine`, `serves as`/`stands as`->`is`). Strip unsupported puffery (`有力支撑/具有重要意义/奠定坚实基础/pivotal/groundbreaking/meticulous/bolster/boasts/robust [unquantified]`).
4. **Dismantle Templates & Tune Rhythm**: Break `不仅…而且…`/`一方面…另一方面…`/`not only…but also…`, decorative triads, and English participle tails (`, highlighting/underscoring/demonstrating...`). Place conditions/old info first, findings at end-focus; preserve natural sentence-length variation without artificial choppiness.

## 3. Case Register Alignment (Official Fixed Cases)
- **C01 Engineering Feasibility (ZH)**: Action–parameter–constraint cadence; zero rhetorical adjectives; preserve tolerances, codes, stage order (`先…再…`), and both planned-intent (`概念方案/拟/计划`) and pending-status (`暂定/待冻结/待验证`) markers. `C01E01`: verbatim `NO_EDIT_KEEP` only when allowed, already crisp, and not combining prose yellow highlights with AI tells.
- **C02 Ecology Paper (ZH)**: Hedged empirical narrative; state each trait sign once; bind `种子质量例外` and `零模型 (p > 0.05)` to the exact trait; calibrate stacked hedges to one exact hedge (`提示/表明/可能`).
- **C03 English STEM Code-Switching (EN)**: Native academic English; lock `“中文引语”` byte-for-byte with **zero new Chinese**; preserve **research-plan vs. constructed-example** status, **participant self-report vs. observed interaction sequence**, exact **citation binding**, and **bounded extrapolation scope**.

## 4. Phase 2.5 Anchored Pairwise Spot-Check (`Original vs. Rewrite`)
Compare each flagged item side-by-side against **frozen `original_text`** (max 1 targeted repair pass; freeze all clean items):
- **Q1 — Pairwise Epistemic Fidelity (`R1/R2`)**: On `RESTRUCTURE`/`COMPRESS` items with modality markers, verify zero upward certainty inflation (`拟→采用`, `may→demonstrates`), dropped condition/negation/exception/null-model, reversed stage order, or shifted citation -> `PASS` or `FAIL: [exact slot & span]`.
- **Q2 — 4 Objective Triggers (`R3/V1/V4`)**: Mark `FAIL` **only** if at least one concrete defect remains: **(a)** Phase 2 `UNRESOLVED_HIGHLIGHT` (skip when highlighted span is pure data/parameters/codes/citations with `ai_tells_before == 0`) or unaddressed `editor_notes`, **(b)** `RESIDUAL_AI_TELL`, **(c)** verbatim meta-frame, duplicate trend, mechanical parallelism, or puffery, or **(d)** awkward cohesion with `prev_tail`/`next_head`. Never force edits on clean data sentences (`CLEAN`).

## 5. High-Contrast Exemplars (With `【H1:...】` Targets)

### C01 — Engineering Feasibility (Chinese)
- **Before**: `本概念方案拟通过融合红外热成像与无人机自主巡检技术，【H1:不仅能够显著提升叶片表面缺陷的识别效率，而且有望为后续运维决策提供有力支撑】，但相关检测指标仍待进一步冻结与验证。`
- **Bad Shallow Edit (Group A)**: `本方案整合了红外热成像和无人机巡检技术，大幅提高了缺陷识别效率，为运维决策提供了重要支撑，相关指标将于后续确认。` *(Fatal: drops `概念方案/拟/待冻结/待验证`.)*
- **High-Score Rewrite**: `本概念方案拟结合红外热成像与无人机自主巡检，以提高叶片表面缺陷的识别效率，并有望辅助后续运维决策；相关检测指标尚待冻结，实际效果亦待后续验证。` *(Resolves H1, cuts `不仅…而且…`/`有力支撑`, locks every pending status.)*
- **C01E01 (`NO_EDIT_KEEP`)**: `表2列出的裂纹检出率指标（≥90%）为本阶段暂定目标值，拟在后续风场试飞中验证；若实测风速超过12 m/s，该阈值需结合信噪比重新评估并冻结。` -> Verbatim (`NO_EDIT_KEEP`; 0 prose highlights, crisp).

### C02 — Ecology Research Paper (Chinese)
- **Before**: `【H1:一方面，木质密度与最大树高随降水增加均表现出明显的上升趋势；另一方面】，种子质量并未遵循相同规律，其在零模型检验中未显著偏离随机期望（p > 0.05），【H2:这在很大程度上说明环境过滤对不同性状的作用强度存在显著差异】。`
- **High-Score Rewrite**: `随降水增加，木质密度与最大树高均呈上升趋势；种子质量则未遵循上述上升趋势，且在零模型检验中与随机期望无显著差异（p > 0.05）。这提示环境过滤对不同性状的作用强度存在明显差异。` *(Breaks template, single hedge `提示`, keeps trait signs, exception, and `p > 0.05`.)*

### C03 — English STEM Seminar Code-Switching Paper
- **Before**: `【H1:Furthermore, it is important to note that】 the instructor's strategic deployment of "对，然后呢" facilitates the maintenance of interactional flow, 【H2:highlighting the pivotal role of translanguaging in scaffolding student reasoning】 (Li, 2018; Lin, 2015).`
- **High-Score Rewrite**: `The instructor uses "对，然后呢" to maintain interactional flow, consistent with translanguaging accounts of scaffolding student reasoning (Li, 2018; Lin, 2015).` *(Cuts meta-frame & participle tail, keeps verbatim quote, zero new Chinese, binds both citations.)*
- **Before**: `【H1:Not only do participants report feeling more confident switching to Mandarin, but this constructed example also demonstrates how bilingual resources universally transform STEM seminars】, reflecting an overarching shift toward inclusive pedagogy.`
- **High-Score Rewrite**: `While participants report greater confidence when switching to Mandarin, this constructed example illustrates only one plausible bilingual sequence in this seminar context—consistent with inclusive pedagogy locally, rather than a universal effect across STEM classrooms.` *(Locks self-report `report`, constructed example, and bounded scope.)*
