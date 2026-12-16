#!/usr/bin/env python3
r"""
thesis-template-kit: Multi-Archetype Template Extractor (v1.2.1)

Supports:
  1. Word manuscript templates (.docx) -> separates TOC styles from body anchors, resolves
     direct run formatting & inherited style chains, flags template defects.
  2. Word form-table templates (.docx) -> extracts merged-cell slots, checkboxes & exact-row-height risks.
  3. LaTeX class/source templates (.cls / .tex) -> extracts LoadClass, geometry (both \geometry and
     \RequirePackage[...]{geometry}), CJK/Latin fonts, fancyhdr headers/footers, captionsetup & bib style.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml.ns import qn

PT_TO_CN_SIZE = {
    42.0: "初号",
    36.0: "小初",
    26.0: "一号",
    24.0: "小一",
    22.0: "二号",
    18.0: "小二",
    16.0: "三号",
    15.0: "小三",
    14.0: "四号",
    12.0: "小四",
    10.5: "五号",
    9.0: "小五",
    7.5: "六号",
}

ALIGNMENT_MAP = {0: "left", 1: "center", 2: "right", 3: "justify", 4: "distribute"}


def pt_label(pt: float | None) -> str | None:
    if pt is None:
        return None
    rounded = round(pt, 1)
    cn = PT_TO_CN_SIZE.get(rounded)
    return f"{rounded}pt ({cn})" if cn else f"{rounded}pt"


def _extract_rfonts_from_rpr(rpr) -> tuple[str | None, str | None]:
    if rpr is None:
        return None, None
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        return None, None
    return rfonts.get(qn("w:eastAsia")), rfonts.get(qn("w:ascii"))


def _resolve_style_chain_font(style) -> dict[str, Any]:
    ea = asc = size_pt = bold = None
    cur = style
    visited = set()
    while cur is not None and id(cur) not in visited:
        visited.add(id(cur))
        rpr = cur.element.find(qn("w:rPr"))
        s_ea, s_asc = _extract_rfonts_from_rpr(rpr)
        if ea is None and s_ea:
            ea = s_ea
        if asc is None and (s_asc or cur.font.name):
            asc = s_asc or cur.font.name
        if size_pt is None and cur.font.size is not None:
            size_pt = round(cur.font.size.pt, 1)
        if bold is None and cur.font.bold is not None:
            bold = cur.font.bold
        cur = getattr(cur, "base_style", None)
    return {"font_east_asia": ea, "font_ascii": asc, "size_pt": size_pt, "bold": bold}


def _get_paragraph_metrics(p) -> dict[str, Any]:
    pf = p.paragraph_format
    ls_val = pf.line_spacing
    ls_rule = str(pf.line_spacing_rule).split()[0] if pf.line_spacing_rule else None
    if ls_val is not None and ls_rule in {"EXACTLY", "AT_LEAST"}:
        try:
            ls_val = round(ls_val.pt, 1)
        except AttributeError:
            ls_val = round(float(ls_val) / 12700.0, 1)
    elif ls_val is not None:
        ls_val = round(float(ls_val), 2)

    space_before = round(pf.space_before.pt, 1) if pf.space_before else None
    space_after = round(pf.space_after.pt, 1) if pf.space_after else None
    first_indent = round(pf.first_line_indent.pt, 1) if pf.first_line_indent else None

    inherited = _resolve_style_chain_font(p.style) if p.style else {}
    first_run = next((r for r in p.runs if r.text.strip()), None)

    run_ea = run_asc = run_size = run_bold = None
    if first_run is not None:
        rpr = first_run._r.find(qn("w:rPr"))
        run_ea, run_asc_xml = _extract_rfonts_from_rpr(rpr)
        run_asc = first_run.font.name or run_asc_xml
        run_size = round(first_run.font.size.pt, 1) if first_run.font.size else None
        run_bold = first_run.bold

    final_ea = run_ea or run_asc or inherited.get("font_east_asia") or inherited.get("font_ascii")
    final_asc = run_asc or inherited.get("font_ascii")
    final_size = run_size if run_size is not None else inherited.get("size_pt")
    final_bold = run_bold if run_bold is not None else inherited.get("bold")

    return {
        "style_name": p.style.name if p.style else None,
        "alignment": ALIGNMENT_MAP.get(int(p.alignment)) if p.alignment is not None else None,
        "line_spacing_rule": ls_rule,
        "line_spacing_value": ls_val,
        "space_before_pt": space_before,
        "space_after_pt": space_after,
        "first_line_indent_pt": first_indent,
        "font_east_asia": final_ea,
        "font_ascii": final_asc,
        "size_pt": final_size,
        "size_label": pt_label(final_size),
        "bold": final_bold,
    }


def _is_toc_paragraph(p) -> bool:
    style_name = (p.style.name if p.style else "").lower()
    if style_name.startswith("toc"):
        return True
    if "\t" in p.text and re.search(r"\t\d+\s*$", p.text.strip()):
        return True
    return False


def _classify_anchor(text: str) -> str | None:
    compact = re.sub(r"\s+", "", text)
    if not compact:
        return None
    if re.match(r"^第[一二三四五六七八九十0-9]+章", compact):
        return "heading_1"
    if re.match(r"^\d+\.\d+(?!\.\d)", compact):
        return "heading_2"
    if re.match(r"^\d+\.\d+\.\d+", compact):
        return "heading_3"
    if compact in {"中文摘要", "摘要"}:
        return "abstract_cn_title"
    if compact.lower() == "abstract":
        return "abstract_en_title"
    if compact.startswith("关键词") or compact.lower().startswith("keywords"):
        return "keywords"
    if compact == "目录":
        return "toc_title"
    if compact in {"图/表目录", "图表目录"}:
        return "list_of_figures_title"
    if compact in {"引言", "绪论"}:
        return "introduction_title"
    if compact == "参考文献":
        return "references_title"
    if compact == "致谢":
        return "acknowledgments_title"
    if compact == "诚信责任书":
        return "integrity_statement_title"
    if "使用授权" in compact:
        return "authorization_title"
    if re.match(r"^[x×X]{10,}$", compact):
        return "body_placeholder"
    return None


def _extract_docx_sections(doc: Document) -> list[dict[str, Any]]:
    sections_out = []
    for idx, sec in enumerate(doc.sections):
        hdr_texts = [p.text.strip() for p in sec.header.paragraphs if p.text.strip()]
        ftr_texts = [p.text.strip() for p in sec.footer.paragraphs if p.text.strip()]
        sections_out.append(
            {
                "section_index": idx,
                "paper_size_cm": {
                    "width": round(sec.page_width.cm, 2) if sec.page_width is not None else None,
                    "height": round(sec.page_height.cm, 2) if sec.page_height is not None else None,
                },
                "margins_cm": {
                    "top": round(sec.top_margin.cm, 2) if sec.top_margin is not None else None,
                    "bottom": round(sec.bottom_margin.cm, 2) if sec.bottom_margin is not None else None,
                    "left": round(sec.left_margin.cm, 2) if sec.left_margin is not None else None,
                    "right": round(sec.right_margin.cm, 2) if sec.right_margin is not None else None,
                },
                "header_distance_cm": round(sec.header_distance.cm, 2) if sec.header_distance is not None else None,
                "footer_distance_cm": round(sec.footer_distance.cm, 2) if sec.footer_distance is not None else None,
                "different_first_page": bool(sec.different_first_page_header_footer),
                "header_text": " | ".join(hdr_texts) if hdr_texts else None,
                "footer_text": " | ".join(ftr_texts) if ftr_texts else None,
            }
        )
    return sections_out


def _extract_form_tables(doc: Document) -> tuple[list[dict[str, Any]], list[str]]:
    tables_out, warnings = [], []
    for ti, tbl in enumerate(doc.tables):
        rows_out, checkboxes_found = [], []
        for ri, row in enumerate(tbl.rows):
            seen_tc, unique_cells = set(), []
            trPr = row._tr.find(qn("w:trPr"))
            trHeight_el = trPr.find(qn("w:trHeight")) if trPr is not None else None
            height_rule = trHeight_el.get(qn("w:hRule")) if trHeight_el is not None else None
            height_val = trHeight_el.get(qn("w:val")) if trHeight_el is not None else None
            height_pt = round(int(height_val) / 20.0, 1) if height_val else None

            for ci, cell in enumerate(row.cells):
                tc_id = id(cell._tc)
                if tc_id in seen_tc:
                    continue
                seen_tc.add(tc_id)
                txt = re.sub(r"\s+", " ", cell.text.strip())
                if "□" in txt:
                    opts = [o.strip() for o in re.findall(r"□\s*([^\s□]+)", txt)]
                    checkboxes_found.append({"row": ri, "options": opts})
                unique_cells.append(
                    {
                        "col_start": ci,
                        "text": txt,
                        "is_fillable_blank": txt == "" or "签名" in txt or "年 月 日" in txt,
                    }
                )
            if height_rule == "exact" and height_pt is not None and height_pt < 24:
                warnings.append(
                    f"Table {ti} Row {ri}: exact row height ({height_pt}pt) may clip multi-line CJK text."
                )
            rows_out.append({"row_index": ri, "height_pt": height_pt, "height_rule": height_rule, "cells": unique_cells})
        tables_out.append(
            {"table_index": ti, "num_rows": len(tbl.rows), "num_cols": len(tbl.columns), "checkbox_groups": checkboxes_found, "rows": rows_out}
        )
    return tables_out, warnings


def extract_docx_template(path: Path, doc_type: str | None = None, keep_source_filename: bool = False) -> dict[str, Any]:
    doc = Document(str(path))
    nonempty_paras = [p for p in doc.paragraphs if p.text.strip()]
    archetype = "docx_form_table" if len(doc.tables) >= 1 and len(nonempty_paras) <= 10 else "docx_manuscript"
    sections = _extract_docx_sections(doc)
    warnings: list[str] = []
    anchors: dict[str, Any] = {}
    toc_styles: dict[str, Any] = {}

    if archetype == "docx_manuscript":
        for idx, p in enumerate(doc.paragraphs):
            txt = p.text.strip()
            if not txt:
                continue
            if _is_toc_paragraph(p):
                style_key = (p.style.name if p.style else "toc_unknown").lower().replace(" ", "_")
                if style_key not in toc_styles:
                    toc_styles[style_key] = {"paragraph_index": idx, "sample_text": txt[:50], **_get_paragraph_metrics(p)}
                continue
            role = _classify_anchor(txt)
            if role and role not in anchors:
                anchors[role] = {"paragraph_index": idx, "sample_text": txt[:60], **_get_paragraph_metrics(p)}
                if role.startswith("heading_") and (not p.style or p.style.name == "Normal"):
                    warnings.append(
                        f"Anchor '{role}' (P[{idx}] '{txt[:20]}') uses 'Normal' + direct formatting instead of a named Heading style."
                    )
        if len({(s["header_distance_cm"], s["footer_distance_cm"]) for s in sections}) > 1:
            warnings.append("Header/footer distances differ across sections; verify front-matter vs body layout.")

    tables_data, table_warnings = _extract_form_tables(doc)
    warnings.extend(table_warnings)
    return {
        "schema_version": "1.0.0",
        "meta": {
            "source_file": path.name if keep_source_filename else f"<redacted>{path.suffix.lower()}",
            "template_archetype": archetype,
            "doc_type": doc_type or ("proposal_form" if archetype == "docx_form_table" else "thesis_manuscript"),
            "extracted_at": date.today().isoformat(),
            "stats": {"sections": len(doc.sections), "paragraphs": len(doc.paragraphs), "nonempty_paragraphs": len(nonempty_paras), "tables": len(doc.tables)},
        },
        "page_setup_by_section": sections,
        "detected_style_anchors": anchors,
        "toc_styles": toc_styles,
        "tables": tables_data,
        "template_quality_warnings": warnings,
        "unstructured_rules": [],
    }


def _parse_kv_options(raw: str | None) -> dict[str, str]:
    if not raw:
        return {}
    out: dict[str, str] = {}
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        if "=" in item:
            k, v = item.split("=", 1)
            out[k.strip()] = v.strip()
        else:
            out[item] = "true"
    return out


def _find_cmd_braced(text: str, cmd_regex: str) -> list[tuple[str | None, str]]:
    """Extract (optional_bracket_arg, balanced_brace_content) for LaTeX commands."""
    results: list[tuple[str | None, str]] = []
    for m in re.finditer(cmd_regex + r"(?:\[([^\]]*)\])?\s*\{", text):
        opt = m.group(1)
        i = m.end()
        depth = 1
        start = i
        while i < len(text) and depth > 0:
            if text[i] == "{" and (i == 0 or text[i - 1] != "\\"):
                depth += 1
            elif text[i] == "}" and (i == 0 or text[i - 1] != "\\"):
                depth -= 1
            i += 1
        if depth == 0:
            results.append((opt, text[start : i - 1].strip()))
    return results


def extract_latex_template(path: Path, doc_type: str | None = None, keep_source_filename: bool = False) -> dict[str, Any]:
    raw_text = path.read_text(encoding="utf-8", errors="ignore")
    text = "\n".join(line for line in raw_text.splitlines() if not line.lstrip().startswith("%"))

    docclass = re.search(r"\\(?:LoadClass|documentclass)(?:\[([^\]]*)\])?\{([^}]+)\}", text)
    geom_req = re.search(r"\\(?:RequirePackage|usepackage)\[([^\]]+)\]\{geometry\}", text)
    geom_cmd = re.search(r"\\geometry\{([^}]+)\}", text)
    geom_raw = (geom_req.group(1) if geom_req else None) or (geom_cmd.group(1) if geom_cmd else None)

    cjk_fonts = re.findall(r"\\setCJK(?:main|sans|mono)font(?:\[[^\]]*\])?\{([^}]+)\}", text)
    lhead = [b for _, b in _find_cmd_braced(text, r"\\lhead")]
    rhead = [b for _, b in _find_cmd_braced(text, r"\\rhead")]
    cfoot = [b for _, b in _find_cmd_braced(text, r"\\cfoot")]
    captions = _find_cmd_braced(text, r"\\captionsetup")
    linespreads = sorted(set(re.findall(r"\\linespread\{([^}]+)\}", text)))
    baselineskips = sorted(set(re.findall(r"\\setlength\{\\baselineskip\}\{([^}]+)\}", text)))
    bibstyle = re.search(r"\\bibliographystyle\{([^}]+)\}", text)

    warnings: list[str] = []
    for target, cfg in captions:
        if "raggedright" in cfg:
            warnings.append(
                f"Caption setup for [{target or 'global'}] uses 'justification=raggedright' (left-aligned); verify against university spec (often centered)."
            )

    return {
        "schema_version": "1.0.0",
        "meta": {
            "source_file": path.name if keep_source_filename else f"<redacted>{path.suffix.lower()}",
            "template_archetype": "latex_cls",
            "doc_type": doc_type or "thesis_latex",
            "extracted_at": date.today().isoformat(),
            "stats": {"lines": len(raw_text.splitlines())},
        },
        "latex_directives": {
            "base_class": docclass.group(2) if docclass else None,
            "class_options": _parse_kv_options(docclass.group(1) if docclass else None),
            "geometry_parsed": _parse_kv_options(geom_raw),
            "cjk_fonts_declared": sorted(set(cjk_fonts)),
            "headers_footers": {"lhead": lhead, "rhead": rhead, "cfoot": cfoot},
            "linespread_values": linespreads,
            "baselineskip_values": baselineskips,
            "captionsetup": [{"target": t or "global", "raw": c} for t, c in captions],
            "bibliography_style": bibstyle.group(1) if bibstyle else None,
            "has_ctexset": "\\ctexset" in text,
        },
        "template_quality_warnings": warnings,
        "unstructured_rules": [],
    }

def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Extract standardized style_spec.json from .docx or .cls/.tex thesis templates.")
    parser.add_argument("input_file", type=Path, help="Path to template (.docx, .cls, .tex)")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output JSON path")
    parser.add_argument("--doc-type", type=str, default=None, help="Optional doc_type override")
    parser.add_argument("--keep-source-filename", action="store_true", help="Record original filename in meta.source_file (default redacted for privacy)")
    args = parser.parse_args()

    suffix = args.input_file.suffix.lower()
    if suffix == ".docx":
        spec = extract_docx_template(args.input_file, args.doc_type, args.keep_source_filename)
    elif suffix in {".cls", ".tex", ".sty"}:
        spec = extract_latex_template(args.input_file, args.doc_type, args.keep_source_filename)
    else:
        raise SystemExit(f"Unsupported template format: {suffix}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Extracted [{spec['meta']['template_archetype']}] -> {args.output} (warnings={len(spec.get('template_quality_warnings', []))})")


if __name__ == "__main__":
    main()
