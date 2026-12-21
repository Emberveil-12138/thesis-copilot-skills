# Harbor Output Contract Reference (Aligned with `common/output-requirements.md`)

`/app/output/result.json` MUST be valid UTF-8 JSON containing the unified top-level keys required by `common/output-requirements.md`:
- `case_id` (string): Matches input fixed case ID (`C01`, `C02`, `C03`, or `P01`).
- `result` (object): MUST retain the segment-by-segment replacement draft (`edited_items` + `replacement_markdown`) and fidelity checklist (`fidelity_checklist_markdown`), traceable 1-to-1 to input IDs (`E01`–`E08`, or `E09` in `P01`). Outer fields must NEVER replace these deliverables.
- `evidence` (object): Contains `doc_filename`, `doc_sha256`, `readonly_blocks_count`, `readonly_context_unchanged` (bool), and per-item deterministic guard results.
- `status` (enum): `COMPLETED` | `PARTIAL` | `INDETERMINATE` | `ERROR`.
- `uncertainties` (array of strings): Parser warnings, missing materials/impacts (never fabricated), unresolved `WARN`/`BLOCK` flags, and author-verification boundaries.
