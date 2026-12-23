# S1/S2 Closed-Label Diagnostic Criteria & X-Tier Never-Edit List

For every targeted segment, record closed-label diagnostics before rewriting:

- **`c01e01_decision`**:
  - `NO_EDIT_KEEP`: Segment is already concrete, clear, and free of AI fluff (blocked when prose yellow highlights AND AI tells coexist); or rewriting would introduce semantic/boundary drift. Preserve verbatim and state rationale.
  - `LIGHT_SURGICAL`: Remove hollow openers, redundant framing, or inflated adjectives while keeping sentence architecture intact.
  - `RESTRUCTURE`: Split overloaded compound sentences, reorder buried propositions, or compress trend re-reporting while preserving every factual slot.
- **`repetition_type`**:
  - `necessary_term_anchor`: Deliberate domain-term or variable repetition required for precision (KEEP).
  - `redundant_restatement`: Repeating the same trend/claim in two adjacent clauses without new information (COMPRESS).
  - `template_skeleton`: Mechanical 3-part parallelism or repetitive "[action], thereby [benefit]" cadence (RESTRUCTURE).
- **`evidence_risk`**:
  - `[]` (empty array when no evidence risk exists; never emit `"NONE"` strings) | `STATUS_DRIFT_RISK` | `CAUSAL_UPGRADE_RISK` | `ATTRIBUTION_SHIFT_RISK` | `MISSING_EVIDENCE`

## Academic X-Tier Never-Edit List (Do NOT Alter as "AI Tells")
These elements are standard scholarly precision, not AI slop—preserve them intact even when editing surrounding prose:
- Citation markers (`[n]`, `(Author, Year)`) and their claim bindings.
- Numbers, SI units, tolerances, equations, model/version codes (`3D`, `T3`, `5G`), and statistical notation (`p < 0.05`, `R²`, `χ²`, `F`, `SES`).
- First definitions of technical terms and verbatim quoted utterances (including Chinese quotes inside English C03 prose).
- Explicit stage/workflow ordering (`第一阶段→第二阶段`, `先…再…`) and planned/pending status markers (`拟`, `待冻结`, `待验证`, `proposed`, `constructed example`).
- Necessary domain or statistical repetition across clauses (e.g., repeating a trait name or `p > 0.05` for unambiguous attribution).
