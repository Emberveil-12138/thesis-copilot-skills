#!/usr/bin/env python3
"""Objective structural & consistency precheck for thesis drafts (.md, .txt, .docx).

Cross-discipline neutral by default:
- Supports numeric ([1], [1-3], [1,2]), author-year, and footnote citation styles.
- Extracts both paragraphs and tables from .docx drafts.
- Discipline-specific forbidden terms are opt-in via --forbidden-terms (never hardcoded globally).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from docx import Document
except ImportError:
    Document = None


def load_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        if Document is None:
            raise SystemExit("python-docx required for .docx files.")
        doc = Document(str(path))
        chunks = [p.text for p in doc.paragraphs if p.text.strip()]
        seen_tcs: set[int] = set()
        for tbl in doc.tables:
            for row in tbl.rows:
                for cell in row.cells:
                    tc_id = id(cell._tc)
                    if tc_id in seen_tcs:
                        continue
                    seen_tcs.add(tc_id)
                    t = cell.text.strip()
                    if t:
                        chunks.append(t)
        return "\n".join(chunks)
    return path.read_text(encoding="utf-8", errors="ignore")


def parse_numeric_citations(text: str) -> list[int]:
    """Parse [1], [1,2], [1-3], [1–3, 5] into sorted unique integer indices."""
    nums: set[int] = set()
    for grp in re.findall(r"\[([0-9,，\s\-–—]+)\]", text):
        for part in re.split(r"[,，\s]+", grp.strip()):
            if not part:
                continue
            m = re.match(r"^(\d{1,3})[-–—](\d{1,3})$", part)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                if a >= 1 and a <= b and (b - a) <= 50:
                    nums.update(range(a, b + 1))
            elif re.match(r"^\d{1,3}$", part):
                val = int(part)
                if val >= 1:
                    nums.add(val)
    return sorted(nums)


def run_precheck(
    path: Path,
    degree: str,
    citation_style: str = "numeric",
    forbidden_terms: list[str] | None = None,
) -> dict[str, Any]:
    text = load_text(path)
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    min_words = 6000 if degree == "undergrad" else 25000

    fig_refs = sorted(set(re.findall(r"图\s*\d+(?:[\.\-]\d+)?", text)))
    tbl_refs = sorted(set(re.findall(r"表\s*\d+(?:[\.\-]\d+)?", text)))

    cite_nums: list[int] = []
    missing_cites: list[int] = []
    author_year_hits = 0
    footnote_hits = 0

    if citation_style == "numeric":
        cite_nums = parse_numeric_citations(text)
        if cite_nums:
            max_c = max(cite_nums)
            missing_cites = [i for i in range(1, max_c + 1) if i not in cite_nums][:15]
    elif citation_style == "author-year":
        author_year_hits = len(re.findall(r"[（(][^（）()]{2,40}?(?:19|20)\d{2}[a-z]?[）)]", text))
    elif citation_style == "footnote":
        footnote_hits = len(re.findall(r"[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]", text))

    issues = []
    if cjk_chars < min_words:
        issues.append(
            {
                "id": "PRE-LEN-01",
                "severity": "warning",
                "detail": f"当前中文字符数 {cjk_chars}，低于 {degree} 常见参考线（约 {min_words} 字；若为单章草稿或数理/代码密集型论文可忽略）。",
            }
        )
    if citation_style == "numeric" and missing_cites:
        issues.append(
            {
                "id": "PRE-REF-01",
                "severity": "major",
                "detail": f"顺序编号引用存在跳号：{missing_cites}。",
            }
        )

    for term in (forbidden_terms or []):
        t = term.strip()
        if not t:
            continue
        cnt = text.count(t)
        if cnt > 0:
            issues.append(
                {
                    "id": f"PRE-TERM-{t}",
                    "severity": "minor",
                    "detail": f"检测到学科自定义核查词“{t}”出现 {cnt} 次，请按本学科规范核对。",
                }
            )

    return {
        "schema_version": "1.1.0",
        "meta": {
            "file": path.name,
            "degree_level": degree,
            "citation_style": citation_style,
            "cjk_chars": cjk_chars,
        },
        "inventory": {
            "figure_mentions": fig_refs,
            "table_mentions": tbl_refs,
            "citation_count_unique": len(cite_nums) if citation_style == "numeric" else (author_year_hits or footnote_hits),
            "citation_max_index": max(cite_nums) if cite_nums else 0,
        },
        "issues": issues,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run cross-discipline objective structural precheck on a thesis draft.")
    parser.add_argument("input_file", type=Path)
    parser.add_argument("--degree", choices=["undergrad", "master"], default="undergrad")
    parser.add_argument("--citation-style", choices=["numeric", "author-year", "footnote"], default="numeric")
    parser.add_argument("--forbidden-terms", type=str, default="", help="Optional comma-separated discipline-specific terms to flag (e.g. '表征,转录本')")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()

    terms = [x.strip() for x in args.forbidden_terms.split(",") if x.strip()]
    report = run_precheck(args.input_file, args.degree, args.citation_style, terms)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prechecked {args.input_file.name} ({report['meta']['cjk_chars']} CJK chars, issues={len(report['issues'])}) -> {args.output}")


if __name__ == "__main__":
    main()
