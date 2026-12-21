# S2 Six-Dimension Fidelity & Boundary Protection Guardrails

Every targeted segment (`E01`–`E08` / `P01`) MUST pass all 6 dimensions before delivery:

1. **Facts & Numerical Fidelity**: All quantitative values, units, ranges, sample sizes (`n`), statistical metrics (`p`, `r`, `R²`, `F`, `t`), and baseline comparators remain exact.
2. **Study Status & Object Fidelity**: Strictly preserve the distinction among (a) conceptual proposals / planned validation (`拟/计划/概念方案/proposed/planned`), (b) pending/to-be-frozen acceptance thresholds (`待冻结/待验证/to be frozen`), (c) constructed/illustrative examples (`构造示例/illustrative/hypothetical`), and (d) completed empirical observations (`已测得/observed`). Never upgrade (a)/(b)/(c) into (d).
3. **Terminology & Definition Conservation**: Keep domain terms anchored consistently across sentences (do not rotate technical terms into vague synonyms just to avoid word repetition).
4. **Citation Attribution Fidelity**: Never drop, invent, merge, or relocate `[n]` or Author-Year citations across different propositions.
5. **Claim Strength, Direction & Scope Boundaries**: Preserve every positive/negative/null direction (`上升/下降/零模型/null model`), exception clause (`种子质量例外/except`), self-report vs. interaction-sequence distinction, and sample/generalization limits. Never upgrade correlation into causation.
6. **Zero-Fabrication Missing-Evidence Flagging**: When the source text has an actual evidential gap or ambiguity, never invent missing numbers, references, or mechanisms; flag it explicitly in `evidence_risks` (and `[待作者补充：...]` / `[Author verification needed: ...]` if inline marking is requested).
