# S1/S2 Closed-Label Diagnostic Criteria

For every targeted segment, record closed-label diagnostics before rewriting:

- **`c01e01_decision`**:
  - `NO_EDIT_KEEP`: Segment is already concrete, clear, and free of AI fluff; or rewriting would introduce semantic/boundary drift. Preserve verbatim and state rationale.
  - `LIGHT_SURGICAL`: Remove hollow openers, redundant framing, or inflated adjectives while keeping sentence architecture intact.
  - `RESTRUCTURE`: Split overloaded compound sentences, reorder buried propositions, or compress trend re-reporting while preserving every factual slot.
- **`repetition_type`**:
  - `necessary_term_anchor`: Deliberate domain-term or variable repetition required for precision (KEEP).
  - `redundant_restatement`: Repeating the same trend/claim in two adjacent clauses without new information (COMPRESS).
  - `template_skeleton`: Mechanical 3-part parallelism or repetitive "[action], thereby [benefit]" cadence (RESTRUCTURE).
- **`evidence_risk`**:
  - `[]` (empty array when no evidence risk exists; never emit `"NONE"` strings) | `STATUS_DRIFT_RISK` | `CAUSAL_UPGRADE_RISK` | `ATTRIBUTION_SHIFT_RISK` | `MISSING_EVIDENCE`
