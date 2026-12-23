#!/usr/bin/env python3
"""Contract validator and atomic writer for /app/output/result.json and human-readable deliverables."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

_LEAD_ITEM_PREFIX_RE = re.compile(r"^\s*(?:[\[\(【](E\d{1,3})[\]\)】]\s*|(E\d{1,3})(?:[\s:：.\-、\t]+|$))")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _snippet(text: str, limit: int = 240) -> str:
    flat = re.sub(r"\s+", " ", text).strip().replace("|", "/")
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _strip_redundant_eid(eid: str, text: str) -> str:
    """Strip leading E0X prefix in paste-ready replacement_markdown to avoid '## E01\\n\\nE01 ...' duplication."""
    m = _LEAD_ITEM_PREFIX_RE.match(text)
    matched_id = (m.group(1) or m.group(2)) if m else None
    if m and matched_id == eid:
        stripped = _LEAD_ITEM_PREFIX_RE.sub("", text, count=1).strip()
        return stripped or text.strip()
    return text.strip()


def build_result_payload(
    extracted: dict[str, Any],
    final_draft: dict[str, Any],
    guard_report: dict[str, Any],
) -> tuple[dict[str, Any], str, str]:
    draft_map: dict[str, dict[str, Any]] = {}
    dup_ids: list[str] = []
    for it in final_draft.get("items", []):
        iid = it["item_id"]
        if iid in draft_map:
            dup_ids.append(iid)
        draft_map[iid] = it

    guard_map = {r["item_id"]: r for r in guard_report.get("item_reports", [])}

    edited_items: list[dict[str, Any]] = []
    evidence_records: list[dict[str, Any]] = []
    uncertainties: list[str] = list(extracted.get("parser_warnings", []))
    if dup_ids:
        uncertainties.append(f"[DRAFT] Duplicate item_id(s) overwritten: {dup_ids}")

    repl_md_lines = [f"# Paste-Ready Replacement Segments ({extracted['case_id']})\n"]
    check_md_lines = [
        f"# Fidelity Verification Checklist ({extracted['case_id']})\n",
        "| ID | Loc | Decision | Gate | Numbers | Citations | Modality/Dir | AI-Tells (Before->After) | Status | Notes / Risks |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    mapping_lines = ["\n## Original vs. Rewrite Mapping (原稿与改稿对照)\n"]
    review_items: list[str] = []

    for orig in extracted["editable_items"]:
        eid = orig["item_id"]
        d = draft_map.get(eid, {})
        g = guard_map.get(eid, {"gate_status": "BLOCK", "blocks": [{"code": "MISSING", "detail": "Not found"}], "warns": [], "metrics": {}})
        rew = d.get("rewritten_text", "")
        dec = d.get("c01e01_decision", "LIGHT_SURGICAL")
        rationale = d.get("rationale") or d.get("keep_rationale") or ""
        risks = [
            str(rk).strip()
            for rk in (d.get("evidence_risks") or [])
            if str(rk).strip() and str(rk).strip().lower() not in ("none", "n/a", "na", "null", "无", "无风险", "暂无")
        ]

        edited_items.append({
            "item_id": eid,
            "source_loc": orig["source_loc"],
            "decision": dec,
            "original_text": orig["original_text"],
            "rewritten_text": rew,
            "paragraph_function": d.get("paragraph_function", ""),
            "repetition_type": d.get("repetition_type", ""),
            "rationale": rationale,
            "evidence_risks": risks,
        })

        evidence_records.append({
            "item_id": eid,
            "source_loc": orig["source_loc"],
            "highlight_span_ids": [h["span_id"] for h in orig.get("highlights", [])],
            "highlight_actions": d.get("highlight_actions") or [],
            "original_sha256": orig["original_sha256"],
            "guard_status": g["gate_status"],
            "guard_metrics": g.get("metrics", {}),
            "blocks": g.get("blocks", []),
            "warns": g.get("warns", []),
        })

        for w in g.get("warns", []):
            msg = f"[{eid}] WARN {w['code']}: {w['detail']}"
            uncertainties.append(msg)
            review_items.append(f"- {msg}")
        for b in g.get("blocks", []):
            msg = f"[{eid}] BLOCK {b['code']}: {b['detail']}"
            uncertainties.append(msg)
            review_items.append(f"- {msg}")
        risks = [
            str(rk).strip()
            for rk in (risks or [])
            if str(rk).strip() and str(rk).strip().lower() not in ("none", "n/a", "na", "null", "无", "无风险", "暂无")
        ]
        for rk in risks:
            msg = f"[{eid}] EVIDENCE_RISK: {rk}"
            uncertainties.append(msg)
            review_items.append(f"- {msg}")

        paste_ready = _strip_redundant_eid(eid, rew)
        repl_md_lines.append(f"## {eid}\n\n{paste_ready}\n")

        m = g.get("metrics", {})
        ai_delta = f"{m.get('ai_tells_before', '?')} -> {m.get('ai_tells_after', '?')}"
        note = "; ".join(filter(None, [rationale] + [str(r) for r in risks])) or "Clean"
        note = re.sub(r"[\r\n]+", " ", note.replace("|", "/"))
        mod_ok = "PASS" if m and m.get("modality_preserved", False) and m.get("directions_preserved", False) else "CHECK"
        item_st = "OK" if g["gate_status"] == "PASS" else ("REVIEW" if g["gate_status"] == "WARN" else "FIX_REQUIRED")
        check_md_lines.append(
            f"| {eid} | {orig.get('source_loc', '-')} | {dec} | {g['gate_status']} | "
            f"{'PASS' if m.get('numbers_preserved') else 'FAIL'} | "
            f"{'PASS' if m.get('citations_preserved') else 'FAIL'} | "
            f"{mod_ok} | {ai_delta} | {item_st} | {note} |"
        )
        hl_ids = [h.get("span_id", "") for h in (orig.get("highlights") or []) if isinstance(h, dict) and h.get("span_id")]
        hl_acts = d.get("highlight_actions") or []
        hl_line = ""
        if hl_ids or hl_acts:
            hl_summary = "; ".join(str(x) for x in hl_acts[:6]) if hl_acts else ", ".join(hl_ids)
            hl_line = f"\n  - Highlights ({len(hl_ids)}): {_snippet(hl_summary, 200)}"
        mapping_lines.append(
            f"- **{eid}** (`{dec}`, `{item_st}`)\n"
            f"  - Original: {_snippet(orig['original_text'])}\n"
            f"  - Rewrite: {_snippet(paste_ready)}"
            f"{hl_line}"
        )

    for gb in guard_report.get("global_blocks", []):
        msg = f"[GLOBAL] BLOCK {gb['code']}: {gb['detail']}"
        uncertainties.append(msg)
        review_items.append(f"- {msg}")
    for gw in guard_report.get("global_warns", []):
        msg = f"[GLOBAL] WARN {gw['code']}: {gw['detail']}"
        uncertainties.append(msg)
        review_items.append(f"- {msg}")

    check_md_lines.extend(mapping_lines)
    check_md_lines.append("\n## Items Requiring Review (待复核项)\n")
    if review_items:
        check_md_lines.extend(review_items)
    else:
        check_md_lines.append("- None — all items passed deterministic fidelity checks with zero warnings.")

    _BENIGN_STYLE_WARN_CODES = (
        "WARN RESIDUAL_AI_TELL:",
        "WARN SURFACE_EDIT_SUSPECTED:",
        "WARN UNRESOLVED_HIGHLIGHT:",
        "WARN SOFT_HEDGE_REMOVED:",
        "WARN LENGTH_DELTA_EXCEEDED:",
        "WARN CONTRAST_MARKER_REPHRASED:",
        "WARN CITATION_CONTEXT_COMPRESSED:",
        "WARN MODALITY_DROPPED_HEDGED_CORRELATIONAL:",
        "WARN EXCEPTION_CONTRAST_WEAKENED:",
    )

    def _is_non_degrading_note(msg: str) -> bool:
        if "tracked revision(s); accepted view used." in msg:
            return True
        return any(code in msg for code in _BENIGN_STYLE_WARN_CODES)

    degrading_uncertainties = [u for u in uncertainties if not _is_non_degrading_note(u)]
    overall = guard_report.get("overall_status", "BLOCK")
    if not extracted.get("editable_items") or overall == "INDETERMINATE":
        status = "INDETERMINATE"
    elif overall == "BLOCK":
        status = "ERROR"
    elif degrading_uncertainties:
        status = "PARTIAL"
    else:
        status = "COMPLETED"

    payload = {
        "case_id": extracted["case_id"],
        "result": {
            "edited_items": edited_items,
            "replacement_markdown": "\n".join(repl_md_lines),
            "fidelity_checklist_markdown": "\n".join(check_md_lines) + "\n",
        },
        "evidence": {
            "doc_filename": extracted.get("doc_filename", ""),
            "doc_sha256": extracted.get("doc_sha256", ""),
            "readonly_blocks_count": extracted["stats"]["readonly_blocks"],
            "readonly_context_unchanged": guard_report.get("readonly_context_unchanged", True),
            "readonly_verification_mode": guard_report.get("readonly_verification_mode", "enforced_by_write_scope"),
            "item_evidence": evidence_records,
        },
        "status": status,
        "uncertainties": uncertainties,
    }

    # Contract self-validation
    for req_key in ("case_id", "result", "evidence", "status", "uncertainties"):
        if req_key not in payload:
            raise ValueError(f"Missing required contract key: {req_key}")
    if not isinstance(payload["case_id"], str) or not payload["case_id"]:
        raise ValueError("case_id must be a non-empty string")
    if payload["status"] not in {"COMPLETED", "PARTIAL", "INDETERMINATE", "ERROR"}:
        raise ValueError(f"Invalid status enum: {payload['status']}")

    return payload, "\n".join(repl_md_lines), "\n".join(check_md_lines) + "\n"


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    encoded = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp.write_text(encoded, encoding="utf-8")
    # Round-trip verify before atomic replace
    json.loads(tmp.read_text(encoding="utf-8"))
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate and atomically write /app/output/result.json")
    ap.add_argument("--extracted", required=True)
    ap.add_argument("--final-draft", required=True)
    ap.add_argument("--guard-report", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-dir", default="")
    args = ap.parse_args()

    extracted = json.loads(Path(args.extracted).read_text(encoding="utf-8"))
    final_draft = json.loads(Path(args.final_draft).read_text(encoding="utf-8"))
    guard_report = json.loads(Path(args.guard_report).read_text(encoding="utf-8"))

    payload, repl_md, check_md = build_result_payload(extracted, final_draft, guard_report)
    out_json = Path(args.out_json)
    atomic_write_json(out_json, payload)

    if args.out_dir:
        od = Path(args.out_dir)
        od.mkdir(parents=True, exist_ok=True)
        (od / "replacement_draft.md").write_text(repl_md, encoding="utf-8")
        (od / "fidelity_checklist.md").write_text(check_md, encoding="utf-8")

    out_summary = {
        "status": payload["status"],
        "case_id": payload["case_id"],
        "item_count": len(payload["result"]["edited_items"]),
        "uncertainties_count": len(payload["uncertainties"]),
        "readonly_verification_mode": payload["evidence"]["readonly_verification_mode"],
        "out_json": str(out_json),
        "sha256_12": sha256_file(out_json)[:12],
    }
    print(json.dumps(out_summary, ensure_ascii=False))
    return 0 if payload["status"] != "ERROR" else 2


if __name__ == "__main__":
    sys.exit(main())
