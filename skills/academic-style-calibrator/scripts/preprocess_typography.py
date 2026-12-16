#!/usr/bin/env python3
"""L1 Typography Preprocessor: remove manual Pangu spaces (preserving SI units, Latin words & figure/table labels),
audit non-citation explanatory parentheses, and enable native Word autoSpaceDE/autoSpaceDN + eastAsia hint.

Usage:
    python3 preprocess_typography.py input.md -o cleaned.md --report l1_report.json
    python3 preprocess_typography.py input.docx -o cleaned.docx --report l1_report.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# SI / scientific unit tokens that must keep a single space after numbers (e.g., 4 °C, 19 d, 700 μmol·m⁻²·s⁻¹)
SI_UNIT_PATTERN = (
    r"(?:°C|℃|μmol(?:[·\.\-\^0-9⁻²⁻¹a-zA-Z]+)?|μL|μM|μg|μm|mL|mg|kg|ng|pg|mm|cm|km|nm|bp|kb|Mb|Gb|kDa|"
    r"mol|mmol|mM|M|Pa|kPa|MPa|Hz|kHz|MHz|rpm|lx|lux|h|min|s|d|a|g|L|m|V|W|J|K)"
)

# Protect figure/table numbering labels like "图 1", "图 3-1", "表 2.1", "式 (1)"
LABEL_PROTECT_RE = re.compile(r"(图|表|式|附表|附图) (\d+(?:[\.\-]\d+)*|\(\d+\))")

# Manual Pangu spaces between CJK and Latin/Number
CJK_BEFORE_ALNUM_RE = re.compile(r"([\u4e00-\u9fff])[ \t]+([A-Za-z0-9\uE000])")
ALNUM_BEFORE_CJK_RE = re.compile(r"([A-Za-z0-9%°℃\uE001])[ \t]+([\u4e00-\u9fff])")

# Explanatory parentheses scanner (fullwidth or halfwidth)
PAREN_RE = re.compile(r"[（(]([^（）()]{2,80})[）)]")
CITATION_OR_STAT_RE = re.compile(
    r"(?:^[\d,\-–—\s]+$|et\s+al\.|\b(?:19|20)\d{2}\b|^[PpRrFf]\s*[<=>≤≥]|^n\s*=|^[A-Z][a-z]+\s+[a-z]+|"
    r"^[A-Z]{2,8}$|^[A-Za-z0-9\-]+/[A-Za-z0-9\-]+$)"
)


def clean_pangu_spaces(text: str) -> tuple[str, int]:
    """Remove manual CJK-Latin/Number Pangu spaces while preserving SI units, Latin phrases & Figure/Table labels."""
    removed = 0
    placeholders: dict[str, str] = {}

    def _stash(match: re.Match[str]) -> str:
        key = f"\uE000P{len(placeholders)}\uE001"
        placeholders[key] = match.group(0)
        return key

    # 1. Protect figure/table labels (e.g., "图 1", "表 2-1")
    work = LABEL_PROTECT_RE.sub(_stash, text)

    # 2. Protect "number + space + SI unit" (e.g., "4 °C", "19 d", "700 μmol·m⁻²·s⁻¹")
    si_re = re.compile(rf"(\d+(?:\.\d+)?)\s+({SI_UNIT_PATTERN})(?![A-Za-z])")
    work = si_re.sub(_stash, work)

    # 3. Strip manual Pangu spaces between CJK and ASCII alnum
    while True:
        work2, n1 = CJK_BEFORE_ALNUM_RE.subn(r"\1\2", work)
        work3, n2 = ALNUM_BEFORE_CJK_RE.subn(r"\1\2", work2)
        removed += n1 + n2
        work = work3
        if n1 + n2 == 0:
            break

    # 4. Restore protected tokens
    for key, val in placeholders.items():
        work = work.replace(key, val)

    return work, removed


def audit_parentheses(text: str) -> dict[str, Any]:
    total = 0
    kept_whitelist = 0
    explanatory_samples: list[str] = []
    for m in PAREN_RE.finditer(text):
        total += 1
        inner = m.group(1).strip()
        if CITATION_OR_STAT_RE.search(inner):
            kept_whitelist += 1
        else:
            if len(explanatory_samples) < 12:
                explanatory_samples.append(m.group(0))
    explanatory_count = total - kept_whitelist
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    per_1k = round(explanatory_count * 1000.0 / cjk_chars, 2) if cjk_chars > 0 else 0.0
    return {
        "total_parentheses": total,
        "whitelist_citation_or_taxon_or_abbr": kept_whitelist,
        "non_citation_explanatory_count": explanatory_count,
        "non_citation_per_1k_chars": per_1k,
        "target_note": "L1 目标：将正文非引用解释性括号削减 80% 以上，拆融进正文句子",
        "samples": explanatory_samples,
    }


def enable_word_native_spacing(doc: Document) -> int:
    """Enable native Word <w:autoSpaceDE/> and <w:autoSpaceDN/> on paragraphs and set w:hint='eastAsia' on runs."""
    updated_paras = 0

    def _patch_paragraph(p) -> None:
        nonlocal updated_paras
        pPr = p._p.get_or_add_pPr()
        for tag in ("w:autoSpaceDE", "w:autoSpaceDN"):
            el = pPr.find(qn(tag))
            if el is None:
                el = OxmlElement(tag)
                pPr.append(el)
            el.set(qn("w:val"), "1")
        for r in p.runs:
            rPr = r._r.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = OxmlElement("w:rFonts")
                rPr.insert(0, rFonts)
            rFonts.set(qn("w:hint"), "eastAsia")
        updated_paras += 1

    for p in doc.paragraphs:
        _patch_paragraph(p)
    seen_tcs: set[int] = set()
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                tc_id = id(cell._tc)
                if tc_id in seen_tcs:
                    continue
                seen_tcs.add(tc_id)
                for p in cell.paragraphs:
                    _patch_paragraph(p)
    return updated_paras


def process_markdown(inp: Path, out: Path) -> dict[str, Any]:
    raw = inp.read_text(encoding="utf-8", errors="ignore")
    cleaned_lines = []
    in_code = False
    total_removed = 0
    for line in raw.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            cleaned_lines.append(line)
            continue
        if in_code or line.lstrip().startswith("#"):
            cleaned_lines.append(line)
            continue
        new_line, n = clean_pangu_spaces(line)
        total_removed += n
        cleaned_lines.append(new_line)
    cleaned = "\n".join(cleaned_lines) + ("\n" if raw.endswith("\n") else "")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(cleaned, encoding="utf-8")
    return {
        "mode": "markdown",
        "input": inp.name,
        "output": out.name,
        "pangu_spaces_removed": total_removed,
        "parentheses_audit": audit_parentheses(cleaned),
    }


def process_docx(inp: Path, out: Path) -> dict[str, Any]:
    doc = Document(str(inp))
    total_removed = 0
    all_texts: list[str] = []

    def _clean_para_runs(p) -> None:
        nonlocal total_removed
        for r in p.runs:
            if r.text:
                new_t, n = clean_pangu_spaces(r.text)
                if n > 0:
                    r.text = new_t
                    total_removed += n
        if p.text.strip():
            all_texts.append(p.text)

    for p in doc.paragraphs:
        _clean_para_runs(p)
    seen_tcs: set[int] = set()
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                tc_id = id(cell._tc)
                if tc_id in seen_tcs:
                    continue
                seen_tcs.add(tc_id)
                for p in cell.paragraphs:
                    _clean_para_runs(p)

    native_patched = enable_word_native_spacing(doc)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    return {
        "mode": "docx",
        "input": inp.name,
        "output": out.name,
        "pangu_spaces_removed": total_removed,
        "word_native_autospace_paragraphs_patched": native_patched,
        "parentheses_audit": audit_parentheses("\n".join(all_texts)),
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="L1 typography preprocessor for .md/.txt/.docx thesis drafts.")
    parser.add_argument("input_file", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args()

    suf = args.input_file.suffix.lower()
    if suf in {".md", ".txt"}:
        rep = process_markdown(args.input_file, args.output)
    elif suf == ".docx":
        rep = process_docx(args.input_file, args.output)
    else:
        raise SystemExit(f"Unsupported format: {suf}")

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"L1 Preprocessed [{rep['mode']}] {args.input_file.name} -> {args.output.name} "
        f"(pangu_removed={rep['pangu_spaces_removed']}, "
        f"non_cite_parens={rep['parentheses_audit']['non_citation_explanatory_count']})"
    )


if __name__ == "__main__":
    main()
