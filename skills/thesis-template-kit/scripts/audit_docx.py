#!/usr/bin/env python3
"""Deterministic Word (.docx) thesis formatting auditor against a style_spec.json.

Checks:
1. Page setup (top/bottom/left/right margins in cm against style_spec.json)
2. Header & footer presence across sections
3. Heading style binding (flags chapter/section headings left on Normal/body styles) & sub-1.0 line spacing
4. Three-line table compliance (flags unwanted vertical insideV/left/right borders)
5. Figure & table caption numbering inventory and sequence continuity (detects gaps/duplicates)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml.ns import qn


def _cm(val: Any) -> float | None:
    return round(val.cm, 2) if val is not None else None


def _get_spec_margins(spec: dict[str, Any]) -> dict[str, float]:
    def _extract_nested(obj: dict[str, Any]) -> dict[str, float]:
        out: dict[str, float] = {}
        nested = obj.get("margins_cm")
        if isinstance(nested, dict):
            for side in ("top", "bottom", "left", "right"):
                if nested.get(side) is not None:
                    out[f"{side}_margin_cm"] = float(nested[side])
        for k in ("top_margin_cm", "bottom_margin_cm", "left_margin_cm", "right_margin_cm"):
            if k not in out and obj.get(k) is not None:
                out[k] = float(obj[k])
        return out

    sections = spec.get("page_setup_by_section") or []
    if sections and isinstance(sections[0], dict):
        out = _extract_nested(sections[0])
        if out:
            return out
    if isinstance(spec.get("page_setup"), dict):
        out = _extract_nested(spec["page_setup"])
        if out:
            return out
    return {"top_margin_cm": 2.5, "bottom_margin_cm": 2.5, "left_margin_cm": 2.5, "right_margin_cm": 2.5}


def _check_three_line_table(tbl: Any) -> list[str]:
    """Inspect w:tblBorders for unwanted vertical borders (left/right/insideV)."""
    warnings = []
    tblPr = tbl._tbl.tblPr
    if tblPr is None:
        return warnings
    borders = tblPr.find(qn("w:tblBorders"))
    if borders is None:
        return warnings
    for side in ("left", "right", "insideV"):
        el = borders.find(qn(f"w:{side}"))
        if el is not None:
            val = el.get(qn("w:val"), "")
            if val and val not in ("none", "nil"):
                warnings.append(f"vertical_border:{side}={val}")
    return warnings


def _check_caption_continuity(captions: list[str], prefix: str) -> list[dict[str, Any]]:
    """Detect skipped or duplicated figure/table caption numbers (flat or chapter-indexed)."""
    grouped: dict[str, list[int]] = {}
    for cap in captions:
        m = re.match(rf"^{prefix}\s*(\d+)(?:[\.\-](\d+))?", cap)
        if not m:
            continue
        if m.group(2) is not None:
            grp, num = m.group(1), int(m.group(2))
        else:
            grp, num = "global", int(m.group(1))
        grouped.setdefault(grp, []).append(num)

    anomalies: list[dict[str, Any]] = []
    for grp, nums in grouped.items():
        seen: set[int] = set()
        dups: list[int] = []
        for n in nums:
            if n in seen and n not in dups:
                dups.append(n)
            seen.add(n)
        uniq_sorted = sorted(seen)
        missing = [x for x in range(1, max(uniq_sorted) + 1) if x not in seen] if uniq_sorted else []
        if dups or missing:
            label = f"第{grp}章" if grp != "global" else "全文顺序"
            anomalies.append(
                {
                    "group": label,
                    "observed": nums,
                    "missing": missing,
                    "duplicates": dups,
                }
            )
    return anomalies


def audit_docx(docx_path: Path, spec_path: Path | None = None, margin_tol_cm: float = 0.2) -> dict[str, Any]:
    doc = Document(str(docx_path))
    spec = json.loads(spec_path.read_text(encoding="utf-8")) if (spec_path and spec_path.is_file()) else {}
    target_margins = _get_spec_margins(spec)

    issues: list[dict[str, Any]] = []

    # 1. Section page setup & headers
    section_summaries = []
    for idx, sec in enumerate(doc.sections, 1):
        actual = {
            "top_margin_cm": _cm(sec.top_margin),
            "bottom_margin_cm": _cm(sec.bottom_margin),
            "left_margin_cm": _cm(sec.left_margin),
            "right_margin_cm": _cm(sec.right_margin),
        }
        has_header = bool(sec.header and any(p.text.strip() for p in sec.header.paragraphs))
        has_footer = bool(sec.footer and any(p.text.strip() for p in sec.footer.paragraphs))
        section_summaries.append({"section": idx, **actual, "has_header": has_header, "has_footer": has_footer})

        for k, target_val in target_margins.items():
            act_val = actual.get(k)
            if act_val is not None and abs(act_val - target_val) > margin_tol_cm:
                issues.append(
                    {
                        "id": f"FMT-MARGIN-S{idx}-{k}",
                        "severity": "major",
                        "location": f"Section {idx}",
                        "expected": f"{target_val} cm (±{margin_tol_cm} cm)",
                        "actual": f"{act_val} cm",
                        "auto_fixable": False,
                        "detail": f"{k} 实测 {act_val} cm，偏离规范要求 {target_val} cm（容差 ±{margin_tol_cm} cm）。",
                    }
                )

    # 2. Paragraphs: heading styles, line spacing, captions, and fake headings
    heading_count = 0
    fake_heading_candidates = []
    fig_captions: list[str] = []
    tbl_captions: list[str] = []
    body_para_count = 0
    zero_spacing_warnings = 0

    for idx, p in enumerate(doc.paragraphs, 1):
        txt = p.text.strip()
        if not txt:
            continue
        sname = p.style.name if p.style else "Normal"
        if sname.startswith("Heading") or "标题" in sname:
            heading_count += 1
        elif re.match(r"^(?:第\s*[一二三四五六七八九十\d]+\s*章|\d+\.\d+(?:\.\d+)?\s+[一-鿿])", txt) and len(txt) <= 35:
            fake_heading_candidates.append({"paragraph_index": idx, "style": sname, "text": txt})
        else:
            body_para_count += 1

        is_caption_like = len(txt) <= 60 and not re.search(r"[。！？.]$", txt)
        if is_caption_like and re.match(r"^图\s*\d+(?:[\.\-]\d+)?(?:\s+|[^显示表明给出展示可见])", txt) and not re.match(r"^图\s*\d+(?:[\.\-]\d+)?\s*(?:显示|表明|给出|展示|可见|中|为)", txt):
            fig_captions.append(txt[:40])
        elif is_caption_like and re.match(r"^表\s*\d+(?:[\.\-]\d+)?(?:\s+|[^显示表明给出展示可见])", txt) and not re.match(r"^表\s*\d+(?:[\.\-]\d+)?\s*(?:显示|表明|给出|展示|可见|中|为)", txt):
            tbl_captions.append(txt[:40])

        pf = p.paragraph_format
        if pf.line_spacing is not None and isinstance(pf.line_spacing, (int, float)) and pf.line_spacing < 1.0:
            zero_spacing_warnings += 1

    if fake_heading_candidates:
        issues.append(
            {
                "id": "FMT-HEADING-STYLE",
                "severity": "major",
                "location": f"{len(fake_heading_candidates)} 个疑似手动假标题段落",
                "expected": "绑定 Heading / 标题 样式",
                "actual": f"{len(fake_heading_candidates)} 处绑定于正文样式",
                "auto_fixable": False,
                "detail": "检测到章节编号段落仍绑定在正文样式上（未绑定 Heading 样式），可能导致自动目录生成失败。",
                "samples": fake_heading_candidates[:5],
            }
        )

    if zero_spacing_warnings > 0:
        issues.append(
            {
                "id": "FMT-SPACING-01",
                "severity": "minor",
                "location": f"{zero_spacing_warnings} 个段落",
                "expected": "行距 >= 1.0 倍或规范固定值",
                "actual": f"{zero_spacing_warnings} 处小于 1.0 倍行距",
                "auto_fixable": False,
                "detail": "检测到小于 1.0 倍行距的段落，请核对是否出现文字裁切。",
            }
        )

    fig_seq_anomalies = _check_caption_continuity(fig_captions, "图")
    if fig_seq_anomalies:
        issues.append(
            {
                "id": "FMT-CAPTION-SEQ-FIG",
                "severity": "major",
                "location": f"{len(fig_seq_anomalies)} 组图题编号",
                "expected": "图题编号从 1 开始连续且无重号",
                "actual": "; ".join(
                    f"{a['group']}(缺{a['missing']}/重{a['duplicates']})" for a in fig_seq_anomalies
                ),
                "auto_fixable": False,
                "detail": "检测到图题编号存在跳号或重复，请核对图表交叉引用与题注序列。",
                "samples": fig_seq_anomalies[:5],
            }
        )

    tbl_seq_anomalies = _check_caption_continuity(tbl_captions, "表")
    if tbl_seq_anomalies:
        issues.append(
            {
                "id": "FMT-CAPTION-SEQ-TBL",
                "severity": "major",
                "location": f"{len(tbl_seq_anomalies)} 组表题编号",
                "expected": "表题编号从 1 开始连续且无重号",
                "actual": "; ".join(
                    f"{a['group']}(缺{a['missing']}/重{a['duplicates']})" for a in tbl_seq_anomalies
                ),
                "auto_fixable": False,
                "detail": "检测到表题编号存在跳号或重复，请核对表格交叉引用与题注序列。",
                "samples": tbl_seq_anomalies[:5],
            }
        )

    # 3. Tables: three-line table check
    table_border_violations = []
    for t_idx, tbl in enumerate(doc.tables, 1):
        warns = _check_three_line_table(tbl)
        if warns:
            table_border_violations.append({"table_index": t_idx, "rows": len(tbl.rows), "cols": len(tbl.columns), "violations": warns})

    if table_border_violations:
        issues.append(
            {
                "id": "FMT-TABLE-3LINE",
                "severity": "major",
                "location": f"{len(table_border_violations)}/{len(doc.tables)} 个表格",
                "expected": "标准学术三线表（无 left/right/insideV 竖线）",
                "actual": f"{len(table_border_violations)} 个表格含竖线边框",
                "auto_fixable": False,
                "detail": "检测到表格包含竖线边框（left/right/insideV），不符合学术三线表规范。",
                "samples": table_border_violations[:5],
            }
        )

    return {
        "schema_version": "1.2.1",
        "meta": {
            "docx_file": docx_path.name,
            "spec_file": spec_path.name if spec_path else None,
            "sections": len(doc.sections),
            "paragraphs_non_empty": heading_count + body_para_count + len(fake_heading_candidates),
            "headings_styled": heading_count,
            "tables_total": len(doc.tables),
            "figure_captions": len(fig_captions),
            "table_captions": len(tbl_captions),
        },
        "target_margins_cm": target_margins,
        "sections": section_summaries,
        "caption_inventory": {"figures": fig_captions[:20], "tables": tbl_captions[:20]},
        "issues": issues,
        "status": "PASS" if not any(i["severity"] == "major" for i in issues) else "NEEDS_FIX",
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Audit a Word (.docx) thesis draft against a style_spec.json.")
    parser.add_argument("docx_file", type=Path, help="Thesis draft .docx file")
    parser.add_argument("--spec", type=Path, default=None, help="Optional *.style_spec.json generated by extract_template.py")
    parser.add_argument("--margin-tol", type=float, default=0.2, help="Margin tolerance in cm (default: 0.2)")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output JSON report path")
    args = parser.parse_args()

    report = audit_docx(args.docx_file, args.spec, args.margin_tol)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Audited {args.docx_file.name} -> status={report['status']}, issues={len(report['issues'])} ({args.output})")


if __name__ == "__main__":
    main()
