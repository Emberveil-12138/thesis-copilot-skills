#!/usr/bin/env python3
"""Bidirectional citation & GB/T 7714-2015 reference integrity checker (.docx, .md, .txt).

Checks:
1. Splits main body vs. Bibliography (参考文献 / References).
2. Extracts in-text numeric citations ([1], [1-3], [1, 2]) and bibliography entries ([1] ...).
3. Verifies bidirectional closure:
   - cited_but_missing_in_bib: cited in text but absent from bibliography
   - listed_but_uncited_in_body: listed in bibliography but never cited in text
4. Checks duplicate bibliography entries & GB/T 7714-2015 structural signals
   ([J]/[M]/[D]/[C]/[EB/OL]/[R]/[S], 4-digit publication year, suspiciously short/incomplete entries).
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

BIB_HEADING_RE = re.compile(r"^\s*(?:#{1,4}\s*)?(?:参\s*考\s*文\s*献|References|REFERENCES)\s*$")
STOP_HEADING_RE = re.compile(r"^\s*(?:#{1,4}\s*)?(?:致\s*谢|附\s*录|攻读学位期间|个人简历|Appendix|Acknowledgements)\b")
BIB_ENTRY_RE = re.compile(r"^\s*[\[【](\d{1,3})[\]】]\s*(.+)$")
GBT_TYPE_RE = re.compile(r"\[(?:J|M|D|C|R|S|P|N|G|EB/OL|J/OL|M/OL|DB/OL)\]")
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def load_lines(path: Path) -> list[str]:
    if path.suffix.lower() == ".docx":
        if Document is None:
            raise SystemExit("python-docx required for .docx files.")
        doc = Document(str(path))
        lines_out = [p.text for p in doc.paragraphs]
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
                        lines_out.append(t)
        return lines_out
    return path.read_text(encoding="utf-8", errors="ignore").splitlines()


def parse_numeric_citations(text: str) -> set[int]:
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
    return nums


def verify_references(path: Path) -> dict[str, Any]:
    lines = load_lines(path)
    bib_start = None
    bib_end = len(lines)

    for i, line in enumerate(lines):
        if bib_start is None and BIB_HEADING_RE.match(line):
            bib_start = i + 1
            continue
        if bib_start is not None and STOP_HEADING_RE.match(line):
            bib_end = i
            break

    if bib_start is None:
        body_text = "\n".join(lines)
        bib_lines: list[str] = []
    else:
        body_text = "\n".join(lines[: bib_start - 1])
        bib_lines = lines[bib_start:bib_end]

    in_text_nums = parse_numeric_citations(body_text)

    bib_entries: dict[int, str] = {}
    duplicate_indices: list[int] = []
    missing_type_code: list[int] = []
    missing_year: list[int] = []
    suspicious_short: list[dict[str, Any]] = []
    normalized_seen: dict[str, int] = {}
    duplicate_texts: list[dict[str, Any]] = []

    for raw in bib_lines:
        s = raw.strip()
        if not s:
            continue
        m = BIB_ENTRY_RE.match(s)
        if not m:
            continue
        idx = int(m.group(1))
        content = m.group(2).strip()
        if idx in bib_entries:
            duplicate_indices.append(idx)
        bib_entries[idx] = content

        norm = re.sub(r"\W+", "", content.lower())
        if norm in normalized_seen:
            duplicate_texts.append({"first_index": normalized_seen[norm], "duplicate_index": idx, "preview": content[:60]})
        else:
            normalized_seen[norm] = idx

        if not GBT_TYPE_RE.search(content):
            missing_type_code.append(idx)
        if not YEAR_RE.search(content):
            missing_year.append(idx)
        if len(content) < 20:
            suspicious_short.append({"index": idx, "content": content})

    unnumbered_bib_lines = [raw.strip() for raw in bib_lines if raw.strip() and not BIB_ENTRY_RE.match(raw.strip())]
    author_year_hits = len(re.findall(r"[（(][^()（）]{2,40}?(?:19|20)\d{2}[a-z]?[)）]", body_text))
    bib_nums = set(bib_entries.keys())
    cited_missing = sorted(in_text_nums - bib_nums)
    listed_uncited = sorted(bib_nums - in_text_nums)

    issues: list[dict[str, Any]] = []
    if bib_start is None:
        issues.append({"id": "REF-SEC-00", "severity": "major", "detail": "未定位到独立的“参考文献 / References”章节标题。"})
    if cited_missing:
        issues.append({"id": "REF-CLOSE-01", "severity": "blocking", "detail": f"正文已引用但文末参考文献缺失：{cited_missing[:20]}。"})
    if listed_uncited:
        issues.append({"id": "REF-CLOSE-02", "severity": "major", "detail": f"文末已列出但正文未引用：{listed_uncited[:20]}。"})
    if duplicate_indices or duplicate_texts:
        issues.append({"id": "REF-DUP-01", "severity": "major", "detail": f"检测到重复参考文献编号或内容（编号重复={duplicate_indices}，内容重复={len(duplicate_texts)} 组）。"})
    if missing_type_code:
        issues.append({"id": "REF-GBT-TYPE", "severity": "minor", "detail": f"以下条目缺少 GB/T 7714 文献类型标识（如 [J]/[M]/[D]）：{missing_type_code[:20]}。"})
    if missing_year:
        issues.append({"id": "REF-GBT-YEAR", "severity": "major", "detail": f"以下条目缺少 4 位出版年份（疑似残缺或幻觉文献，需人工/DOI 复核）：{missing_year[:20]}。"})
    if suspicious_short:
        issues.append({"id": "REF-SUSP-SHORT", "severity": "major", "detail": f"检测到 {len(suspicious_short)} 条异常短参考文献（<20 字符），需核验真实性。"})

    non_numeric_detected = (
        len(in_text_nums) == 0
        and len(bib_entries) == 0
        and (len(unnumbered_bib_lines) > 0 or author_year_hits > 0)
    )
    if non_numeric_detected:
        issues.append(
            {
                "id": "REF-STYLE-NON-NUMERIC",
                "severity": "minor",
                "detail": (
                    f"未检测到顺序编码 [1] 格式（检测到 {len(unnumbered_bib_lines)} 条未编号文末条目、"
                    f"{author_year_hits} 处疑似著者-出版年引文）；请改用 AI 核验或人工核对引文闭环。"
                ),
            }
        )
    status = (
        "MANUAL_CHECK_NEEDED"
        if non_numeric_detected
        else ("PASS" if not any(i["severity"] in ("blocking", "major") for i in issues) else "NEEDS_FIX")
    )
    return {
        "schema_version": "1.2.1",
        "meta": {
            "file": path.name,
            "bibliography_found": bib_start is not None,
            "in_text_unique_citations": len(in_text_nums),
            "bibliography_entries": len(bib_entries),
        },
        "bidirectional_closure": {
            "cited_but_missing_in_bib": cited_missing,
            "listed_but_uncited_in_body": listed_uncited,
        },
        "gbt7714_audit": {
            "missing_type_code_indices": missing_type_code,
            "missing_year_indices": missing_year,
            "duplicate_indices": duplicate_indices,
            "duplicate_texts": duplicate_texts,
            "suspicious_short_entries": suspicious_short,
        },
        "issues": issues,
        "status": status,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Verify bidirectional citations and GB/T 7714-2015 reference format.")
    parser.add_argument("input_file", type=Path, help="Thesis draft (.docx, .md, or .txt)")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output JSON report path")
    args = parser.parse_args()

    report = verify_references(args.input_file)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Verified references in {args.input_file.name}: "
        f"cited={report['meta']['in_text_unique_citations']}, "
        f"bib={report['meta']['bibliography_entries']}, "
        f"status={report['status']} -> {args.output}"
    )


if __name__ == "__main__":
    main()
