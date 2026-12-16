#!/usr/bin/env python3
"""Extract quantitative style baselines from exemplar theses/papers (.pdf, .docx, .md, .txt).

Supports CNKI AES-encrypted PDFs via pypdfium2 (primary) -> pdftotext -> pypdf fallback.
Automatically slices Chinese main body (skipping cover, abstract, TOC, references, appendices),
reconstructs soft-wrapped PDF paragraphs, and computes L1-L4 aligned academic style metrics.

Privacy & Copyright: Only aggregate statistical metrics and lexical/structural frequencies are
exported; zero raw copyrighted prose is written to the output JSON.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

try:
    import pypdfium2 as pdfium
except ImportError:
    pdfium = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from docx import Document
except ImportError:
    Document = None

ACADEMIC_VERBS = [
    "表明", "揭示", "呈现", "显著高于", "显著低于", "富集于", "调控", "诱导",
    "抑制", "促进", "证实", "构建", "验证", "分析", "测定", "筛选", "鉴定",
    "比较", "探讨", "评估", "预测", "拟合", "解释", "影响", "反映", "提出",
    "阐释", "界定", "归责", "建构", "归纳", "剖析", "考察", "回应", "强调",
]

TRANSITION_MARKERS = [
    "然而", "因此", "此外", "同时", "综上所述", "值得注意的是", "进一步",
    "相比之下", "另一方面", "具体而言", "由此可见", "尽管如此", "基于此",
    "换言之", "相反", "进而", "总之", "可见",
]

# L1-L2 patterns aligned with detect_academic_ai.py
PANGU_SPACE_RE = re.compile(r"(?:[\u4e00-\u9fff][ \t]+[A-Za-z0-9]|[A-Za-z0-9][ \t]+[\u4e00-\u9fff])")
SI_ALLOW_RE = re.compile(
    r"\d+(?:\.\d+)?\s+(?:°C|℃|μmol|μL|μM|μg|μm|mL|mg|kg|mm|cm|nm|bp|kb|kDa|h|min|s|d)\b"
)
LABEL_ALLOW_RE = re.compile(r"(?:图|表|式|第)\s+\d+")
PAREN_RE = re.compile(r"[（(]([^（）()]{2,80})[）)]")
CITE_PAREN_RE = re.compile(
    r"(?:^[\d,\-–—\s]+$|et\s+al\.|\b(?:19|20)\d{2}\b|^[PpRrFf]\s*[<=>≤≥]|^[A-Z][a-z]+\s+[a-z]+|^[A-Z]{2,8}$)"
)
AI_SKELETON_PATTERNS = {
    "起手式与空壳开头": re.compile(
        r"(?:综上[，,]|总而言之[，,]|值得注意的是[，,]?|需要指出的是[，,]?|有必要指出的是[，,]?|毫无疑问[，,]?)"
    ),
    "前置话题壳": re.compile(r"(?:就[^，。]{1,14}而言|在[^，。]{1,14}方面|对于[^，。]{1,14}来说)"),
    "结论提示冒号": re.compile(
        r"(?:依据如下|原因如下|结论如下|一句话(?:总结|说|概括)|本质(?:是|上)?|换句话说|也就是说)[：:]"
    ),
    "正文序数骨架复刻": re.compile(
        r"(?:首先[^。]{4,60}其次[^。]{4,60}(?:最后|再次)|第一[，、][^。]{4,60}第二[，、][^。]{4,60}第三[，、]|其一[，、][^。]{4,60}其二[，、][^。]{4,60}其三[，、])"
    ),
    "意义拔高套话": re.compile(
        r"(?:标志着[^，。]{1,15}新时代|充分彰显了|提供了坚实的理论支撑|具有里程碑式的意义|为[^，。]{1,15}赋能)"
    ),
}

BODY_START_RE = re.compile(
    r"^(?:第\s*[一1]\s*章|1\s+绪\s*论|绪\s*论|引\s*言|1\s+引\s*言)(?:\s|$)"
)
BODY_END_RE = re.compile(
    r"^(?:参\s*考\s*文\s*献|致\s*谢|附\s*录|攻读.{0,8}学位期间|在学期间)"
)
TOC_LEADER_RE = re.compile(r"(?:\.{4,}|…{2,}|·{4,})")
HEADER_NOISE_RE = re.compile(
    r"(?:[\u4e00-\u9fff]{2,15}(?:大学|学院)(?:硕士|博士|本科)?学位论文|^\d{1,3}$|^[IVXLCDM]{1,6}$)"
)
HEADING_LINE_RE = re.compile(
    r"^(?:第\s*[一二三四五六七八九十\d]+\s*[章节]|\d+\.\d+(?:\.\d+)?\s+|[一二三四五六七八九十]+、|（[一二三四五六七八九十\d]+）|图\s*\d|表\s*\d)"
)
FOOTNOTE_LINE_RE = re.compile(r"^(?:[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]|\d{1,2}\s+[\u4e00-\u9fffA-Za-z《\[])")


def extract_pdf_pages(path: Path) -> list[str]:
    """Extract per-page text from PDF, handling CNKI AES encryption via pypdfium2/pdftotext."""
    if pdfium is not None:
        doc = pdfium.PdfDocument(str(path))
        pages = []
        try:
            for i in range(len(doc)):
                tp = doc[i].get_textpage()
                pages.append(tp.get_text_bounded() or "")
        finally:
            doc.close()
        return pages

    if shutil.which("pdftotext"):
        res = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", str(path), "-"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return res.stdout.split("\f")

    if PdfReader is not None:
        reader = PdfReader(str(path))
        return [(p.extract_text() or "") for p in reader.pages]

    raise SystemExit("PDF support requires pypdfium2, pdftotext, or pypdf.")


def slice_pdf_body_pages(pages: list[str]) -> tuple[list[str], int, int]:
    """Locate main body page range [start_idx, end_idx) skipping front/back matter."""
    n = len(pages)
    if n <= 6:
        return pages, 1, n

    start_idx: int | None = None
    for i, txt in enumerate(pages):
        # Skip pages that look like TOC (many dot leaders)
        if len(TOC_LEADER_RE.findall(txt)) >= 3:
            continue
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        # Check first 8 non-empty lines for Chapter 1 / 绪论 / 引言
        for line in lines[:8]:
            if BODY_START_RE.match(line):
                start_idx = i
                break
        if start_idx is not None:
            break

    # Fallback: skip first ~12% if no chapter heading found
    if start_idx is None:
        start_idx = min(max(3, int(n * 0.10)), n - 1)

    end_idx = n
    min_end = max(start_idx + 3, int(n * 0.55))
    for i in range(min_end, n):
        lines = [l.strip() for l in pages[i].splitlines() if l.strip()]
        for line in lines[:5]:
            if BODY_END_RE.match(line):
                end_idx = i
                break
        if end_idx < n:
            break

    return pages[start_idx:end_idx], start_idx + 1, end_idx


def reconstruct_pdf_paragraphs(pages: list[str]) -> tuple[list[str], dict[str, int]]:
    """Strip running headers/page numbers/footnotes and merge wrapped PDF lines into paragraphs."""
    # Detect repeated top-line running headers
    top_lines = Counter()
    for txt in pages:
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        if lines:
            top_lines[lines[0]] += 1
    repeated_headers = {line for line, cnt in top_lines.items() if cnt >= max(3, int(len(pages) * 0.25))}

    footnote_lines = 0
    raw_lines: list[str] = []
    for txt in pages:
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        for idx, line in enumerate(lines):
            if idx <= 1 and (line in repeated_headers or HEADER_NOISE_RE.search(line)):
                continue
            if re.fullmatch(r"\d{1,3}", line):
                continue
            if FOOTNOTE_LINE_RE.match(line) and idx >= max(2, int(len(lines) * 0.65)):
                footnote_lines += 1
                continue
            raw_lines.append(line)

    paras: list[str] = []
    buf = ""
    for line in raw_lines:
        if HEADING_LINE_RE.match(line) and len(line) <= 45:
            if len(buf) >= 20:
                paras.append(buf)
            buf = ""
            continue
        if not buf:
            buf = line
            continue
        # Join wrapped lines unless previous line ended with terminal punctuation and next looks like new paragraph
        if buf[-1] in "。！？!?：:”’" and len(buf) >= 40:
            paras.append(buf)
            buf = line
        else:
            # Avoid injecting extra space between CJK characters
            if re.search(r"[\u4e00-\u9fff]$", buf) and re.match(r"^[\u4e00-\u9fff]", line):
                buf += line
            else:
                buf += " " + line
    if len(buf) >= 20:
        paras.append(buf)

    # Filter out mostly non-Chinese table/code/equation noise
    clean_paras = []
    for p in paras:
        cjk = len(re.findall(r"[\u4e00-\u9fff]", p))
        if cjk >= 15 and (cjk / max(len(p), 1)) >= 0.35:
            clean_paras.append(p)

    return clean_paras, {"footnote_lines_detected": footnote_lines}


def read_exemplar(path: Path) -> tuple[list[str], dict[str, Any]]:
    suf = path.suffix.lower()
    if suf == ".pdf":
        pages = extract_pdf_pages(path)
        body_pages, p_start, p_end = slice_pdf_body_pages(pages)
        paras, extra = reconstruct_pdf_paragraphs(body_pages)
        return paras, {
            "format": "pdf",
            "total_pages": len(pages),
            "body_page_range": f"{p_start}-{p_end}",
            "body_pages_used": len(body_pages),
            **extra,
        }
    if suf in {".md", ".txt"}:
        txt = path.read_text(encoding="utf-8", errors="ignore")
        paras = clean_paragraphs(txt)
        return paras, {"format": suf.lstrip(".")}
    if suf == ".docx":
        if Document is None:
            raise SystemExit("python-docx is required to read .docx exemplars.")
        doc = Document(str(path))
        txt = "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
        paras = clean_paragraphs(txt)
        return paras, {"format": "docx"}
    raise SystemExit(f"Unsupported exemplar format: {suf}")


def clean_paragraphs(text: str) -> list[str]:
    paras = []
    for line in text.splitlines():
        s = line.strip()
        if len(s) < 15 or s.startswith(("#", "|", "```", ">", "- ", "* ", "![")):
            continue
        paras.append(s)
    return paras


def split_sentences(paras: list[str]) -> list[str]:
    sents = []
    for p in paras:
        for s in re.split(r"[。！？!?]", p):
            s = s.strip()
            if len(s) >= 6:
                sents.append(s)
    return sents


def mean_std_cv(vals: list[int | float]) -> tuple[float, float, float]:
    if not vals:
        return 0.0, 0.0, 0.0
    m = sum(vals) / len(vals)
    var = sum((v - m) ** 2 for v in vals) / len(vals)
    sd = math.sqrt(var)
    cv = (sd / m) if m > 0 else 0.0
    return round(m, 2), round(sd, 2), round(cv, 3)


def percentile(vals: list[int | float], q: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = int(round((len(s) - 1) * q))
    return float(s[idx])


def detect_citation_system(body_text: str, footnote_lines: int) -> dict[str, Any]:
    seq_bracket = len(re.findall(r"\[\d+(?:[\-,，]\d+)*\]", body_text))
    author_year = len(re.findall(r"[（(][^（）()]{1,30}(?:19|20)\d{2}[a-z]?[）)]", body_text))
    circled_fn = len(re.findall(r"[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]", body_text))
    counts = {
        "sequential_bracket": seq_bracket,
        "author_year": author_year,
        "footnote_circled": circled_fn,
        "footnote_lines": footnote_lines,
    }
    if circled_fn >= 15:
        primary = "footnote_circled"
    elif footnote_lines >= 20 and seq_bracket < 20 and author_year < 20:
        primary = "footnote_numeric"
    elif author_year > seq_bracket * 1.5 and author_year >= 15:
        primary = "author_year"
    elif seq_bracket >= 15:
        primary = "sequential_bracket"
    else:
        primary = "mixed_or_footnote"
    return {"primary": primary, "signal_counts": counts}


def compute_metrics(paras: list[str], footnote_lines: int = 0) -> dict[str, Any]:
    joined = "\n".join(paras)
    total_cjk = len(re.findall(r"[\u4e00-\u9fff]", joined))
    sents = split_sentences(paras)
    sent_lens = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s)) for s in sents]
    para_lens = [len(re.findall(r"[\u4e00-\u9fff]", p)) for p in paras]
    s_mean, s_sd, s_cv = mean_std_cv(sent_lens)
    p_mean, _, p_cv = mean_std_cv(para_lens)
    per_1k = (1000.0 / total_cjk) if total_cjk > 0 else 0.0

    masked = LABEL_ALLOW_RE.sub("", SI_ALLOW_RE.sub("", joined))
    pangu_count = len(PANGU_SPACE_RE.findall(masked))
    non_cite_parens = sum(
        1 for m in PAREN_RE.finditer(joined) if not CITE_PAREN_RE.search(m.group(1).strip())
    )
    ai_hits = {name: len(rx.findall(joined)) for name, rx in AI_SKELETON_PATTERNS.items()}
    ai_total = sum(ai_hits.values())

    verb_counts = Counter({v: joined.count(v) for v in ACADEMIC_VERBS if joined.count(v) > 0})
    trans_counts = Counter({t: joined.count(t) for t in TRANSITION_MARKERS if joined.count(t) > 0})

    return {
        "total_cjk_chars": total_cjk,
        "total_paragraphs": len(paras),
        "total_sentences": len(sents),
        "quantitative_baseline": {
            "sentence_len_mean": s_mean,
            "sentence_len_std": s_sd,
            "sentence_len_cv": s_cv,
            "sentence_len_p25": percentile(sent_lens, 0.25),
            "sentence_len_p50": percentile(sent_lens, 0.50),
            "sentence_len_p75": percentile(sent_lens, 0.75),
            "paragraph_len_mean": p_mean,
            "paragraph_len_cv": p_cv,
            "dash_per_1k_chars": round(joined.count("——") * per_1k, 3),
            "semicolon_per_1k_chars": round(joined.count("；") * per_1k, 3),
            "colon_per_1k_chars": round((joined.count("：") + joined.count(":")) * per_1k, 3),
            "non_citation_parens_per_1k": round(non_cite_parens * per_1k, 3),
            "pangu_space_per_1k": round(pangu_count * per_1k, 3),
            "ai_skeleton_per_1k": round(ai_total * per_1k, 3),
            "transition_total_per_1k_chars": round(sum(trans_counts.values()) * per_1k, 3),
        },
        "ai_skeleton_breakdown_per_1k": {
            k: round(v * per_1k, 3) for k, v in ai_hits.items()
        },
        "citation_system": detect_citation_system(joined, footnote_lines),
        "top_academic_verbs": verb_counts.most_common(12),
        "top_transition_markers": trans_counts.most_common(10),
    }


def profile_files(paths: list[Path], discipline: str) -> dict[str, Any]:
    all_paras: list[str] = []
    total_fn = 0
    per_doc: list[dict[str, Any]] = []

    for idx, p in enumerate(paths, 1):
        paras, doc_meta = read_exemplar(p)
        fn = doc_meta.get("footnote_lines_detected", 0)
        m = compute_metrics(paras, fn)
        all_paras.extend(paras)
        total_fn += fn
        per_doc.append({
            "exemplar_id": f"exemplar_{idx:02d}",
            **doc_meta,
            "body_cjk_chars": m["total_cjk_chars"],
            "sentence_len_mean": m["quantitative_baseline"]["sentence_len_mean"],
            "sentence_len_cv": m["quantitative_baseline"]["sentence_len_cv"],
            "semicolon_per_1k": m["quantitative_baseline"]["semicolon_per_1k_chars"],
            "non_citation_parens_per_1k": m["quantitative_baseline"]["non_citation_parens_per_1k"],
            "ai_skeleton_per_1k": m["quantitative_baseline"]["ai_skeleton_per_1k"],
            "citation_primary": m["citation_system"]["primary"],
        })

    agg = compute_metrics(all_paras, total_fn)

    return {
        "schema_version": "2.0.0",
        "meta": {
            "discipline": discipline,
            "exemplar_count": len(paths),
            "total_cjk_chars": agg["total_cjk_chars"],
            "total_paragraphs": agg["total_paragraphs"],
            "total_sentences": agg["total_sentences"],
            "extracted_at": date.today().isoformat(),
            "copyright_note": "Contains aggregate statistical metrics only; no raw copyrighted exemplar prose or private metadata retained.",
        },
        "quantitative_baseline": agg["quantitative_baseline"],
        "ai_skeleton_breakdown_per_1k": agg["ai_skeleton_breakdown_per_1k"],
        "citation_system": agg["citation_system"],
        "top_academic_verbs": agg["top_academic_verbs"],
        "top_transition_markers": agg["top_transition_markers"],
        "per_exemplar_summary": per_doc,
        "qualitative_patterns": {
            "paragraph_rhythm": "[可结合本学科范例补充结果段与讨论段的典型论证顺序]",
            "avoid_patterns": [
                "综上所述，本文系统性地...",
                "不仅如此，更标志着...",
                "值得注意的是（无实质转折时）",
            ],
        },
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Extract statistical style_profile.json from exemplar theses/papers (.pdf, .docx, .md, .txt)."
    )
    parser.add_argument("inputs", nargs="+", type=Path, help="Exemplar files (.pdf, .docx, .md, .txt)")
    parser.add_argument("--discipline", type=str, default="通用学术", help="Discipline label")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output JSON path")
    args = parser.parse_args()

    profile = profile_files(args.inputs, args.discipline)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Profiled {len(args.inputs)} exemplar(s) [{args.discipline}] -> {args.output}")


if __name__ == "__main__":
    main()
