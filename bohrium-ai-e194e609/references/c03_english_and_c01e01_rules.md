# Bilingual (ZH/EN C03) Rewriting & C01E01 Keep-Gate Rules

## 1. C01E01 Keep-Gate (`NO_EDIT_KEEP`)
Before modifying any targeted segment, test:
1. Does the segment directly state its proposition, workflow stage, or unexecuted/pending status without hollow AI scaffolding?
2. Would replacing words merely swap synonyms without improving clarity or conciseness?
If **YES** (and `case_specific_instruction` / `config.allow_no_edit_keep` allows keeping clear text unchanged), choose `NO_EDIT_KEEP`, keep the segment verbatim, and explain clearly in `keep_rationale` why preserving the original wording protects technical precision.

## 2. Genre-Specific Checklists (C01 / C02 / C03)
- **Engineering Feasibility Reports (ZH, e.g., C01)**: Keep stage ordering, conceptual-scheme framing, planned validation items, and pending/to-be-frozen acceptance thresholds explicit. Strip empty macro-significance fluff.
- **Ecology & Life-Science Papers (ZH, e.g., C02)**: Compress repetitive trend summaries into a compact 3-slot structure: **[Main Trait Directions] + [Null-Model / Baseline Comparison] + [Explicit Exceptions, e.g., seed mass]**. Never compress away an exception or turn a candidate mechanism into proven causation.
- **English STEM / Applied Linguistics Papers (EN, e.g., C03)**:
  - Output **100% formal academic English** in all surrounding prose: keep any Chinese utterance/quote already present in the English source verbatim, and introduce **zero new Chinese characters or comments** in `rewritten_text`.
  - Strip typical English LLM tells: `delve into`, `pivotal`, `paramount`, `tapestry`, `underscores the crucial role`, `it is worth noting that`, repetitive `Moreover/Furthermore/Additionally` chains, and trailing `, thereby enhancing/ensuring...` symmetry.
  - Strictly preserve hedging (`may`, `suggests`, `appears to`), `proposed / constructed / illustrative` status, `participant self-report` vs. `classroom interaction sequence`, exact `(Author, Year)` attribution, and sample-scope boundaries.

## Concrete Genre Anchors (Low-Variance Before/After Examples)

### Anchor 1 — Chinese Engineering Report (`NO_EDIT_KEEP` / Light Surgical)
- **Original (`E01`)**: 本阶段拟采用两步验证路线，先完成接口联调，再开展稳定性测试；具体验收阈值待下一阶段冻结。
- **Good (`NO_EDIT_KEEP`)**: 保持原文不变。理由：直接交代路线、顺序及未冻结状态，无套话或结构冗余，强改易引入状态漂移。

### Anchor 2 — Chinese Ecology 3-Slot Compression (Keep Exceptions & Null Model)
- **Original (`E02`)**: 值得注意的是，综上所述，随海拔上升，叶面积下降（p < 0.05），但种子质量例外。此外，观测格局显著偏离零模型（p < 0.01）。
- **Good (`RESTRUCTURE`)**: 随海拔上升，叶面积显著下降（p < 0.05），但种子质量例外；观测格局亦显著偏离零模型（p < 0.01）。

### Anchor 3 — English Code-Switching Paper (Keep `proposed`, `self-report`, Citations & Original ZH Quote)
- **Original (`E03`)**: It is worth noting that the proposed framework delves into learners' self-reported shifts (Smith, 2023), whereas no significant gain was observed under the control baseline.
- **Good (`LIGHT_SURGICAL`)**: The proposed framework examines learners' self-reported shifts (Smith, 2023), whereas the control baseline showed no significant gain.

## Structural De-AI Techniques (High-Delta Rewrite Playbook for R3 & V1)
1. **Split & Reorder**: Break sentences >80 ZH chars / >40 EN words (3+ comma clauses) into 2 crisp sentences ordered `[Scope/Condition] -> [Finding + Metric/Citation]`, then `[Null Model / Exception / Next Step]`. Lead with the concrete subject/verb, never a framing opener.
2. **Concrete Verbs (De-Nominalize)**:
   - ZH: `通过X实现Y` -> `X使Y...` / `用X[动作]Y`; `对X进行(分析/验证/评估)` -> `[分析/验证/评估]X`; `构建…闭环/体系` -> name the actual components; `起到关键作用` -> name the exact relationship.
   - EN: `by V-ing X, achieves Y` -> `X yields/estimates/reduces Y`; `delve into` -> `examine/analyze`; `plays a crucial/key role in` -> direct verb; `in order to` -> `to`; strip `It is/should be noted that`, `Notably,`, `Crucially,`, `Significantly,` (when rhetorical).
3. **Break Mechanical Parallelism & Empty Tails**:
   - Flatten `不仅…而且…`, `既…又…`, `首先…其次…最后…`, `not only...but also` into plain coordinated statements (keep `但/然而/however/whereas` contrasts).
   - Delete empty trailing benefit clauses (`从而有效提升…`, `, thereby enhancing…`). If a tail carries a unique fact/condition/citation, promote it to a standalone clause—never delete facts.
4. **C03 Code-Switching Exception**: Keep verbatim any Chinese utterance/quote already present in the English source; keep all surrounding prose 100% formal academic English.

### High-Delta `RESTRUCTURE` Anchors
- **ZH Engineering (Before)**: `本方案旨在通过引入多维度监测模块，不仅能够实现对叶片缺陷的全面评估，而且可以进行后续稳定性验证，从而为验收提供有力支撑。`
- **ZH Engineering (After)**: `本方案拟引入监测模块以评估叶片缺陷，并计划在后续阶段开展稳定性验证，为待冻结验收指标提供依据。` *(removes `旨在/通过…实现/多维度/不仅…而且/进行/有力支撑`; keeps `拟/计划/待冻结`)*
- **ZH Ecology (Before)**: `总体来看，随海拔上升，叶面积显著下降（p < 0.05），换言之呈现出明显的负相关趋势；与此同时，种子质量例外，且上述格局在某种程度上显著偏离零模型（p < 0.01）。`
- **ZH Ecology (After)**: `随海拔上升，叶面积显著下降（p < 0.05），种子质量例外。该格局显著偏离零模型（p < 0.01）。` *(compresses trend restatement, splits clause, deletes `总体来看/换言之/与此同时/在某种程度上`; keeps stat/exception/null model)*
- **EN STEM (Before)**: `It is worth noting that, by analyzing participant self-reports, this proposed framework not only delves into code-switching patterns (Smith, 2023), but also underscores the crucial role of bilingual scaffolding, thereby enhancing classroom clarity.`
- **EN STEM (After)**: `This proposed framework analyzes participant self-reports to examine code-switching patterns (Smith, 2023) and the function of bilingual scaffolding in classroom clarity.` *(drops hollow opener, `by…`, `not only…but also`, `delves into`, `crucial role`, `, thereby enhancing`; preserves `proposed`, `self-reports`, citation)*
