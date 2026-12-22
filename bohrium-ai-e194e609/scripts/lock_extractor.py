#!/usr/bin/env python3
"""Bilingual (ZH/EN) deterministic token & fidelity-anchor extractor.
Pure Python standard library; zero third-party dependencies.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any

# Preserve math superscripts BEFORE NFKC (NFKC turns R² into R2, breaking STAT_EXPR_RE)
SUPERSCRIPT_PRE_MAP = str.maketrans({
    "²": "^2",
    "³": "^3",
})

# Full-width to half-width normalization for digits and math/stat operators
FW_MAP = str.maketrans({
    "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
    "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
    "％": "%", "－": "-", "—": "-", "–": "-", "−": "-",
    "≤": "<=", "≥": ">=", "＜": "<", "＞": ">", "＝": "=",
    "（": "(", "）": ")", "［": "[", "］": "]",
})

# Statistical expression pattern (evaluated after SUPERSCRIPT_PRE_MAP + NFKC + FW_MAP)
STAT_EXPR_RE = re.compile(
    r"(?<!\w)(?:(?:[fFtT]|χ\^2)\s*\(\s*\d+(?:\s*,\s*\d+)*\s*\)|[pPrRtTfFzZ]|R\^2|η\^2|χ\^2|beta|β)\s*(?:<=|>=|!=|≈|±|<|>|=)\s*-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?",
    re.IGNORECASE,
)

# Bilingual citations: numeric [1], [1-3], [1, 2], EN Author-Year, ZH Author-Year (narrative + parenthetical)
CITE_NUMERIC_RE = re.compile(r"\[\s*\d+(?:\s*[-–—,，;；]\s*\d+)*\s*\]")
CITE_EN_PAREN_RE = re.compile(
    r"\(\s*[A-Z][A-Za-z'\-]+(?:\s+(?:et\s+al\.|(?:&|and)\s+[A-Z][A-Za-z'\-]+))?,?\s*(?:19|20)\d{2}[a-z]?"
    r"(?:\s*;\s*[A-Z][A-Za-z'\-]+(?:\s+(?:et\s+al\.|(?:&|and)\s+[A-Z][A-Za-z'\-]+))?,?\s*(?:19|20)\d{2}[a-z]?)*\s*\)"
)
CITE_EN_NARR_RE = re.compile(
    r"\b[A-Z][A-Za-z'\-]+(?:\s+(?:et\s+al\.|(?:and|&)\s+[A-Z][A-Za-z'\-]+))?\s*\(\s*(?:19|20)\d{2}[a-z]?\s*\)"
)
CITE_ZH_NARR_RE = re.compile(
    r"[\u4e00-\u9fa5]{2,4}(?:等|(?:与|和)[\u4e00-\u9fa5]{2,4})?\s*\(\s*(?:19|20)\d{2}[a-z]?\s*\)"
)
CITE_ZH_PAREN_RE = re.compile(
    r"\(\s*[\u4e00-\u9fa5]{2,4}(?:等|(?:与|和)[\u4e00-\u9fa5]{2,4})?\s*[,，]\s*(?:19|20)\d{2}[a-z]?"
    r"(?:\s*[;；]\s*[\u4e00-\u9fa5]{2,4}(?:等|(?:与|和)[\u4e00-\u9fa5]{2,4})?\s*[,，]\s*(?:19|20)\d{2}[a-z]?)*\s*\)"
)

NUM_UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"-?\d+(?:,\d{3})*(?:\.\d+)?"
    r"(?:\s*(?:%|‰|°C|℃|mg/L|mmol|μmol|µmol|mmHg|ppm|ppb|mol|mL|ml|kg|mg|μg|µg|ug|μM|µM|nM|mM|g|L|kg/ha|g/cm3|m/s|cm|mm|km|ms|min|Hz|kHz|MHz|GHz|kW|MW|Wh|MPa|Pa|dB|m|h|s))?"
    r"(?![A-Za-z0-9_])"
)

# Chinese numerals paired with quantitative classifiers/nouns (catches 三个->五个, 两次->三次)
ZH_NUMERAL_RE = re.compile(
    r"(?<!进)(?<!第)[二三四五六七八九十两百千万亿]+(?!个方面)"
    r"(?=(?:个|种|项|类|组|次|例|名|篇|条|年|月|日|天|周|倍|层|级|阶段|样地|站点|物种|样本|模型|指标|维度|条件|套|台|批))"
)

# Alphanumeric model / version / grade codes (catches 3D->4D, T3->T5, 5G->6G, L2->L3)
ALNUM_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:[A-Za-z]{1,4}\d{1,3}[A-Za-z]?|\d{1,2}[A-Za-z]{1,2})(?![A-Za-z0-9_])"
)
_ALNUM_IGNORE_RE = re.compile(
    r"^(?:E\d{1,3}|L[12]|p\d+|n\d+|\d+(?:ms|min|Hz|kHz|MHz|GHz|kW|MW|Wh|Pa|dB|mm|cm|km|mg|kg|mL|ml|ug|nM|mM|m|h|s|g|L))$"
)

# Epistemic / completion modality tiers (ZH patterns are regexes to avoid substring collisions like 模拟 matching 拟)
MODALITY_PATTERNS: dict[str, dict[str, list[str]]] = {
    "planned_pending": {
        "zh": [
            r"(?<!模)拟(?!合|似)", r"计划", r"预计", r"拟议", r"待冻结", r"待验证", r"尚待", r"尚未", r"暂未",
            r"预期", r"概念方案", r"初步构想", r"未开展", r"拟开展", r"后续(?:工作)?将", r"将在后续", r"下一步将", r"未来将",
        ],
        "en": [
            r"\bproposed\b", r"\bplanned\b", r"\bexpected\b", r"\bprojected\b",
            r"\bto be frozen\b", r"\bpending\b", r"\bnot yet\b", r"\bupcoming\b",
            r"\btentative\b", r"\bconceptual\b", r"\bwill be tested\b", r"\bdesigned to\b",
            r"\bfuture work will\b",
        ],
        "forbidden_upgrade_zh": [
            r"已完成", r"已验证", r"已通过.{0,8}验证", r"通过实验验证", r"得到.{0,4}验证",
            r"已获验证", r"已实证", r"已确认", r"实验已?证明", r"已冻结", r"已实现", r"证实了", r"实证表明",
        ],
        "forbidden_upgrade_en": [
            r"\bcompleted\b", r"\bverified\b", r"\bfrozen\b", r"\bachieved\b",
            r"\bconfirmed\b", r"\bdemonstrated\b", r"\bproven\b", r"\bproves\b",
        ],
    },
    "hypothetical_illustrative": {
        "zh": [
            r"假设", r"示意", r"示例", r"构造示例", r"仅供参考", r"理想条件下", r"模拟情境",
        ],
        "en": [
            r"\billustrative\b", r"\bhypothetical\b", r"\bconstructed example\b",
            r"\bassumed\b", r"\bsynthetic\b", r"\bfor illustration\b",
        ],
        "forbidden_upgrade_zh": [
            r"实证表明", r"实际测得", r"观测发现", r"实测结果",
        ],
        "forbidden_upgrade_en": [
            r"\bempirical finding\b", r"\bobserved in practice\b", r"\bmeasured empirically\b",
            r"\bactual classroom data\b",
        ],
    },
    "hedged_correlational": {
        "zh": [
            r"可能", r"或许", r"倾向于", r"初步", r"有望", r"提示", r"相关", r"关联", r"伴随", r"自述",
        ],
        "en": [
            r"\bmay\b", r"\bmight\b", r"\bcould\b", r"\bsuggests?\b", r"\bpreliminary\b",
            r"\blikely\b", r"\bappears? to\b", r"\bpotentially\b", r"\bself[- ]report(?:ed|s|ing)?\b",
            r"\bcorrelat(?:ed|ion)\b", r"\bassociated with\b",
        ],
        "forbidden_upgrade_zh": [
            r"必然", r"决定性地", r"彻底证明", r"(?<!不)(?<!未)(?<!没有)(?<!并未)(?<!并不)(?<!不会)(?<!未必)(?<!难以)(?<!无法)导致", r"普遍适用于", r"普遍成立",
        ],
        "forbidden_upgrade_en": [
            r"\bproves?\b", r"\bestablishes? definitively\b", r"\bcertainly\b",
            r"\bdefinitely\b", r"\buniversally\b", r"\bcauses? directly\b",
        ],
    },
}

# Soft rhetorical hedges (removing AI fluff like 理论上 / in principle is WARN-only, not BLOCK)
SOFT_HEDGE_PATTERNS: dict[str, list[str]] = {
    "zh": [r"理论上"],
    "en": [r"\bin principle\b"],
}

# Bounded scope vs. universal overgeneralization patterns
BOUNDED_SCOPE_PATTERNS: dict[str, list[str]] = {
    "zh": [r"本研究", r"该样本", r"本样本", r"样地", r"站点", r"试点", r"局部", r"特定", r"仅限", r"上述.{0,4}区"],
    "en": [r"\bthis study\b", r"\bour sample\b", r"\bthis sample\b", r"\bsites?\b", r"\blocal\b", r"\bwithin this\b"],
}
UNIVERSAL_OVERGEN_PATTERNS: dict[str, list[str]] = {
    "zh": [r"所有生态系统", r"所有样本", r"普遍成立", r"普遍适用", r"无一例外", r"一切.{0,6}均", r"放之四海"],
    "en": [r"\ball ecosystems?\b", r"\buniversally\b", r"\bwithout exception\b", r"\bin all cases\b", r"\balways\b"],
}

# Direction polarity buckets
DIRECTION_PATTERNS: dict[str, dict[str, list[str]]] = {
    "INC": {
        "zh": ["上升", "升高", "增加", "增大", "提高", "增长", "高于", "大于", "优于", "提升", "正相关", "增强", "扩大"],
        "en": [
            r"\bincreas(?:e|ed|es|ing)\b", r"\bris(?:e|es|ing|en)\b", r"\bhigher\b",
            r"\bgreater\b", r"\bexceed(?:s|ed)?\b", r"\bpositive(?:ly)?\b", r"\boutperform(?:s|ed)?\b",
        ],
    },
    "DEC": {
        "zh": ["下降", "减少", "减小", "降低", "低于", "小于", "差于", "劣于", "负相关", "减弱", "缩小", "衰减"],
        "en": [
            r"\bdecreas(?:e|ed|es|ing)\b", r"\bdeclin(?:e|ed|es|ing)\b", r"\blower\b",
            r"\bless\b", r"\breduc(?:e|ed|es|ing)\b", r"\bnegative(?:ly)?\b", r"\bunderperform(?:s|ed)?\b",
        ],
    },
    "NULL": {
        "zh": [
            "不显著", "无显著差异", "未达显著水平", "未达到显著水平", "未呈现显著",
            "无显著变化", "未发现差异", "零模型", "无明显变化", "未见明显", "持平",
        ],
        "en": [
            r"\bnon-significant\b", r"\bnot significant\b", r"\bno significant difference\b",
            r"\bfailed to reach significance\b", r"\bnull model\b", r"\bunchanged\b", r"\bno clear trend\b",
        ],
    },
}

# Exception / boundary / contrast markers
EXCEPTION_PATTERNS: dict[str, list[str]] = {
    "zh": [
        "例外", "除外", "种子质量", "零模型", "然而", "但是", "但", "尽管", "虽然",
        "仅限", "除非", "局限", "外推", "自述", "互动序列",
    ],
    "en": [
        r"\bhowever\b", r"\bexcept\b", r"\bbut not\b", r"\brather than\b", r"\bexception\b", r"\bunless\b", r"\balthough\b",
        r"\bthough\b", r"\bwhereas\b", r"\bnonetheless\b", r"\bnull model\b",
        r"\blimitation\b", r"\bcaveat\b", r"\bself[- ]report(?:ed|s|ing)?\b", r"\binteraction(?:al)?\s+sequences?\b",
        r"\bgeneraliz(?:e|ation|ability)\b", r"\bextrapolat(?:e|ion)\b",
    ],
}

# R1 colloquialism redline (Chinese + English)
COLLOQUIAL_PATTERNS: dict[str, list[str]] = {
    "zh": [
        "走过弯路", "干脆砍掉", "有个通病", "飙了", "灌进", "咱", "咱们", "挺好", "特别棒",
        "搞定", "踩坑", "实锤", "拉满", "一顿操作", "说白了", "话不多说",
    ],
    "en": [
        r"\bkind of\b", r"\bsort of\b", r"\ba lot of\b", r"\bpretty much\b",
        r"\bsuper\s+\w+\b", r"\btons of\b", r"\bgonna\b", r"\bwanna\b", r"\bawesome\b",
    ],
}

# Bilingual AI-tell detectors (for diagnostic & before/after auditing)
AI_TELL_PATTERNS: dict[str, list[tuple[str, str]]] = {
    "zh": [
        ("ZH_A_SCAFFOLD", r"(?:综上所述|总而言之|由此可见|值得注意的是|需要指出的是|不容忽视的是|总体来看|整体而言|综合来看|换言之|在某种程度上|在一定程度上|具有重要(?:生态学|理论|实践|现实)?意义|提供了重要参考|奠定了坚实基础)"),
        ("ZH_A_INFLATED", r"(?:极大地|显著地?赋能|赋能|闭环|多维度|全流程|全链路|旨在|致力于|全面提升|深度融合|有机结合|相辅相成|协同增效|跨越式|起到(?:了)?(?:关键|重要|核心|决定性)作用|为.{1,15}提供(?:有力|坚实)?(?:支撑|保障)|揭示(?:了)?(?:内在|深层)?机制|深入(?:探究|探讨|剖析)|深刻反映|进一步阐明)"),
        ("ZH_A_INSTRUMENTAL", r"(?:通过.{1,25}(?:实现|达到|完成|确保|保障)|(?:进行|开展)(?:了)?(?:系统|全面|深入|有效)?(?:的)?(?:分析|评估|验证|测试|探讨|构建|检查|比对|梳理)|以.{1,15}为(?:抓手|核心|基础|前提|导向|目标))"),
        ("ZH_A_PARALLEL", r"(?:不仅.{1,30}(?:而且|还|更|同时)|一方面.{1,40}另一方面|首先[，,].{1,80}其次[，,])"),
        ("ZH_B_CHAIN", r"(?:此外|另外|同时|进一步地|在此基础上|与此同时)[，,]"),
        ("ZH_B_TRAIL_BENEFIT", r"(?:从而|进而|以此)(?:有效)?(?:提升|增强|提高|降低|缓解|保障|促进)"),
    ],
    "en": [
        ("EN_A_INFLATED", r"\b(?:delve(?:s|d)?\s+into|pivotal|paramount|tapestry|testament|underscores?\s+the\s+(?:vital|crucial|pivotal)|realm|foster(?:s|ed|ing)?|holistic|synerg(?:y|istic)|leverage(?:s|d|ing)?|multifaceted|nuanced|comprehensive|robust|seamless|intricate|landscape|paradigm|elucidate|unravel|unpack|shed\s+light\s+on|illuminate)\b"),
        ("EN_A_HOLLOW", r"\b(?:it is worth noting that|it is important to note that|it should be noted that|in conclusion,|in summary,|needless to say|taken together,|overall,|collectively,|notably,|crucially,|importantly,|in order to|aims? to|seeks? to|strives? to|plays a (?:crucial|vital|pivotal|key|important|significant|central) role)\b"),
        ("EN_A_PARALLEL", r"\b(?:not only\b.{1,40}\bbut also|by\s+[a-z]+ing\b.{1,35}\b(?:achieves?|enables?|ensures?|improves?))\b"),
        ("EN_B_CHAIN", r"\b(?:Moreover|Furthermore|Additionally|Consequently),"),
        ("EN_B_PARTICIPLE_BENEFIT", r",\s+(?:thereby\s+)?(?:enhancing|ensuring|highlighting|underscoring|facilitating|paving the way|enabling|demonstrating|revealing|reflecting|contributing to|offering|providing|supporting)\b"),
    ],
}


def normalize_text(text: str) -> str:
    return unicodedata.normalize("NFKC", text.translate(SUPERSCRIPT_PRE_MAP)).translate(FW_MAP)


def detect_language(text: str) -> str:
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_words = len(re.findall(r"\b[A-Za-z]{2,}\b", text))
    if zh_chars >= 15 and en_words >= 15 and en_words > zh_chars * 0.5:
        return "bilingual"
    return "zh" if zh_chars >= en_words else "en"


def _canonicalize_stat(raw: str) -> str:
    compact = re.sub(r"\s+", "", raw).replace("β", "beta")
    compact = re.sub(r"(<=|>=|!=|≈|±|<|>|=)\.(\d+)", r"\g<1>0.\2", compact)
    m = re.match(r"^([A-Za-zηχ\^2]+)(.*)$", compact)
    if m:
        return m.group(1).lower() + m.group(2)
    return compact.lower()


def extract_numbers_and_stats(text: str) -> dict[str, list[str]]:
    norm = normalize_text(text)
    stats = sorted(_canonicalize_stat(m.group(0)) for m in STAT_EXPR_RE.finditer(norm))
    # Strip numeric citations [1-3] before extracting raw numbers so [1-3] -> [1, 2, 3] never false-blocks
    num_src = CITE_NUMERIC_RE.sub(" ", norm)
    # Also strip ^2 / ^3 from stat expressions so R^2 doesn't leak a bare "2"
    num_src = re.sub(r"(?:[rRηχ]|cm|mm|km|dm|m)\^[23]", " ", num_src)
    nums = []
    for m in NUM_UNIT_RE.finditer(num_src):
        raw = re.sub(r"\s+", "", m.group(0)).replace(",", "")
        nums.append(raw)
    zh_numerals = sorted(m.group(0) for m in ZH_NUMERAL_RE.finditer(norm))
    alnum_codes = sorted(
        m.group(0).upper()
        for m in ALNUM_CODE_RE.finditer(num_src)
        if not _ALNUM_IGNORE_RE.match(m.group(0))
    )
    return {
        "stats": stats,
        "numbers": sorted(nums),
        "zh_numerals": zh_numerals,
        "alnum_codes": alnum_codes,
    }


def extract_citations(text: str) -> dict[str, list[str]]:
    norm = normalize_text(text)
    numeric_ids: list[str] = []
    for m in CITE_NUMERIC_RE.finditer(norm):
        inner = m.group(0)[1:-1]
        for part in re.split(r"[,，;；]", inner):
            part = part.strip()
            if not part:
                continue
            rng = re.match(r"^(\d+)\s*[-–—]\s*(\d+)$", part)
            if rng:
                lo, hi = int(rng.group(1)), int(rng.group(2))
                if 0 < hi - lo <= 50:
                    numeric_ids.extend(str(x) for x in range(lo, hi + 1))
                else:
                    numeric_ids.append(part)
            else:
                numeric_ids.append(part)

    author_year: list[str] = []
    for rx in (CITE_EN_PAREN_RE, CITE_EN_NARR_RE, CITE_ZH_NARR_RE, CITE_ZH_PAREN_RE):
        for m in rx.finditer(norm):
            tok = re.sub(r"\s+", " ", m.group(0)).replace(" and ", " & ").replace("，", ", ").strip()
            tok = re.sub(r"\s*,\s*", ", ", tok)
            tok = re.sub(r"\s*[;；]\s*", "; ", tok)
            author_year.append(tok)

    return {
        "numeric_expanded": sorted(numeric_ids),
        "author_year": sorted(set(author_year)),
    }


_ZH_NEG_PREFIX_RE = re.compile(r"(?:尚未|仍未|并未|暂未|未曾|没有|未|尚待|待|不可|不能|难以|无法)\s*$")
_EN_NEG_PREFIX_RE = re.compile(
    r"(?:\bto\s+be|\bnot\s+yet|\bnot|\bnever|\bcannot\s+be|\bcan\s+not\s+be|\byet\s+to\s+be|"
    r"\bremains?\s+to\s+be|\bneeds?\s+to\s+be|\bdoes\s+not|\bdid\s+not|\bdo\s+not|\bhas\s+not(?:\s+yet)?|\bhave\s+not(?:\s+yet)?|\bno\s+longer)(?:\s+been)?\s+$",
    re.IGNORECASE,
)


def extract_modalities(text: str) -> dict[str, dict[str, list[str]]]:
    norm = normalize_text(text)
    out: dict[str, dict[str, list[str]]] = {}
    for tier, spec in MODALITY_PATTERNS.items():
        present: list[str] = []
        for pat in spec["zh"]:
            for m in re.finditer(pat, norm):
                present.append(m.group(0))
        for pat in spec["en"]:
            for m in re.finditer(pat, norm, re.IGNORECASE):
                present.append(m.group(0).lower())

        upgrades: list[str] = []
        for pat in spec["forbidden_upgrade_zh"]:
            for m in re.finditer(pat, norm):
                prefix = norm[max(0, m.start() - 8) : m.start()]
                if _ZH_NEG_PREFIX_RE.search(prefix):
                    continue
                upgrades.append(m.group(0))
        for pat in spec["forbidden_upgrade_en"]:
            for m in re.finditer(pat, norm, re.IGNORECASE):
                prefix = norm[max(0, m.start() - 28) : m.start()]
                if _EN_NEG_PREFIX_RE.search(prefix):
                    continue
                upgrades.append(m.group(0).lower())

        out[tier] = {
            "present": sorted(set(present)),
            "strong_markers": sorted(set(upgrades)),
        }
    return out


def extract_soft_hedges(text: str) -> list[str]:
    norm = normalize_text(text)
    hits: list[str] = []
    for pat in SOFT_HEDGE_PATTERNS["zh"]:
        for m in re.finditer(pat, norm):
            hits.append(m.group(0))
    for pat in SOFT_HEDGE_PATTERNS["en"]:
        for m in re.finditer(pat, norm, re.IGNORECASE):
            hits.append(m.group(0).lower())
    return sorted(set(hits))


def extract_scope_and_universal(text: str) -> dict[str, list[str]]:
    norm = normalize_text(text)
    bounded: list[str] = []
    universal: list[str] = []
    for pat in BOUNDED_SCOPE_PATTERNS["zh"]:
        for m in re.finditer(pat, norm):
            bounded.append(m.group(0))
    for pat in BOUNDED_SCOPE_PATTERNS["en"]:
        for m in re.finditer(pat, norm, re.IGNORECASE):
            bounded.append(m.group(0).lower())
    for pat in UNIVERSAL_OVERGEN_PATTERNS["zh"]:
        for m in re.finditer(pat, norm):
            universal.append(m.group(0))
    for pat in UNIVERSAL_OVERGEN_PATTERNS["en"]:
        for m in re.finditer(pat, norm, re.IGNORECASE):
            universal.append(m.group(0).lower())
    return {"bounded": sorted(set(bounded)), "universal": sorted(set(universal))}


def extract_directions(text: str) -> dict[str, list[str]]:
    norm = normalize_text(text)
    out: dict[str, list[str]] = {}
    for bucket, spec in DIRECTION_PATTERNS.items():
        hits: list[str] = []
        for w in spec["zh"]:
            if w in norm:
                hits.append(w)
        for pat in spec["en"]:
            for m in re.finditer(pat, norm, re.IGNORECASE):
                hits.append(m.group(0).lower())
        out[bucket] = sorted(set(hits))
    return out


def _canonicalize_exception(tok: str) -> str:
    low = tok.lower().strip()
    if re.match(r"^self[- ]report(?:ed|s|ing)?$", low):
        return "self-report"
    if re.match(r"^interaction(?:al)?\s+sequences?$", low):
        return "interaction sequence"
    return low


def extract_exceptions(text: str) -> list[str]:
    norm = normalize_text(text)
    hits: list[str] = []
    for w in EXCEPTION_PATTERNS["zh"]:
        if w in norm:
            hits.append(w)
    for pat in EXCEPTION_PATTERNS["en"]:
        for m in re.finditer(pat, norm, re.IGNORECASE):
            hits.append(_canonicalize_exception(m.group(0)))
    return sorted(set(hits))


def detect_colloquialisms(text: str) -> list[str]:
    norm = normalize_text(text)
    hits: list[str] = []
    for w in COLLOQUIAL_PATTERNS["zh"]:
        if w in norm:
            hits.append(w)
    for pat in COLLOQUIAL_PATTERNS["en"]:
        for m in re.finditer(pat, norm, re.IGNORECASE):
            hits.append(m.group(0).lower())
    return sorted(set(hits))


def detect_ai_tells(text: str) -> list[dict[str, str]]:
    norm = normalize_text(text)
    hits: list[dict[str, str]] = []
    for lang_key in ("zh", "en"):
        for code, pat in AI_TELL_PATTERNS[lang_key]:
            for m in re.finditer(pat, norm, re.IGNORECASE):
                hits.append({"rule": code, "match": m.group(0)})
    return hits


def extract_all_locks(text: str) -> dict[str, Any]:
    return {
        "lang": detect_language(text),
        "numbers_and_stats": extract_numbers_and_stats(text),
        "citations": extract_citations(text),
        "modalities": extract_modalities(text),
        "soft_hedges": extract_soft_hedges(text),
        "scope": extract_scope_and_universal(text),
        "directions": extract_directions(text),
        "exceptions": extract_exceptions(text),
        "ai_tells": detect_ai_tells(text),
        "colloquialisms": detect_colloquialisms(text),
    }


def multiset_diff(before: list[str], after: list[str]) -> dict[str, list[str]]:
    cb, ca = Counter(before), Counter(after)
    missing = sorted((cb - ca).elements())
    added = sorted((ca - cb).elements())
    return {"missing": missing, "added": added}
