#!/usr/bin/env python3
"""Deterministic bilingual fidelity gate (BLOCK / WARN / INFO) for Bohrium ai-e194e609.
Enforces 5 hard locks + R1 colloquialism redline + language isolation + placeholder gate.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from lock_extractor import (
    detect_language,
    extract_all_locks,
    multiset_diff,
)

PLACEHOLDER_RE = re.compile(r"\[(?:待作者补充|Author verification needed|TBD|INSERT)[^\]]*\]", re.IGNORECASE)

_ZH_SPLIT_STATUS_UPGRADE_RE = re.compile(
    r"(?<!尚)(?<!仍)(?<!并)(?<!暂)(?<!未)(?:已(?:通过.{0,8})?验证|(?<!没有)得到.{0,4}验证|已实证|已确认|实验已?证明)"
)
_ZH_NEG_BEFORE_RE = re.compile(r"(?:尚未|仍未|并未|暂未|未曾|没有|未|尚待|待|无法|难以)\s*$")
_DIR_WORDS_STRIP_RE = re.compile(
    r"上升|升高|增加|增大|增强|提高|正相关|高于|大于|优于|下降|降低|减少|减小|减弱|负相关|低于|小于|差于"
    r"|\b(?:increase[sd]?|increasing|higher|greater|positive\s+correlation|rose|risen|decrease[sd]?|decreasing|lower|less|negative\s+correlation|declined?|reduced?)\b",
    re.I,
)
_EN_WORD_RE = re.compile(r"[a-zA-Z]{3,}")
_ZH_BIGRAM_SRC_RE = re.compile(r"[\u4e00-\u9fff]{2,}")
_CITE_STRIP_RE = re.compile(
    r"\[\s*\d+(?:\s*[-–—~至到,，]\s*\d+)*\s*\]"
    r"|\([^()]*\b(?:19|20)\d{2}[a-z]?\b[^()]*\)"
    r"|（[^（）]*\b(?:19|20)\d{2}[a-z]?\b[^（）]*）"
)
_NEGATED_DIR_ZH_RE = re.compile(r"(?:不|未|没有|并未|并不)(?:显著)?(?:上升|升高|增加|增大|增强|提高|下降|降低|减少|减小|减弱)")
_NEGATED_DIR_EN_RE = re.compile(r"\b(?:did not|do not|does not|not|never|no)\s+(?:significantly\s+)?(?:increase|rise|decrease|decline|reduce|improve)\b", re.I)
_EN_CONTRAST_NEG_RE = re.compile(r"\b(?:not|without|no|instead of|rather than|but not)\b", re.I)
_FORBID_KEEP_RE = re.compile(r"(?:不得原样保留|必须修改|禁止保留原句|must be rewritten|do not keep verbatim)", re.I)
_ITEM_PREFIX_STRIP_RE = re.compile(r"^\s*(?:[\[\(【]E\d{1,3}[\]\)】]\s*|E\d{1,3}(?:[\s:：.\-、\t]+|$))")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def _strip_item_prefix(text: str) -> str:
    return _ITEM_PREFIX_STRIP_RE.sub("", text, count=1).strip()


def _split_clauses_safe(text: str) -> list[str]:
    """Split on clause delimiters outside () / （） / [] brackets."""
    out: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in text:
        if ch in "([（【":
            depth += 1
            buf.append(ch)
        elif ch in ")]）】":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif depth == 0 and ch in "，,；;。\n.":
            seg = "".join(buf).strip()
            if seg:
                out.append(seg)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def _clause_tokens(clause: str) -> set[str]:
    clean = _CITE_STRIP_RE.sub(" ", clause).lower()
    clean = _DIR_WORDS_STRIP_RE.sub(" ", clean)
    toks = set(_EN_WORD_RE.findall(clean))
    stop = {"the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has", "been", "our", "but", "not", "while", "whereas", "under", "into", "over", "more", "than", "reduces", "reduced", "improve", "improves"}
    toks = {t for t in toks if t not in stop}
    for run in _ZH_BIGRAM_SRC_RE.findall(clean):
        for i in range(len(run) - 1):
            bg = run[i:i + 2]
            if bg not in {"但是", "然而", "而且", "并且", "因此", "因为", "由于", "表明", "显示", "进行", "通过", "可以", "可能", "已经", "研究", "模型", "实验", "数据", "结果"}:
                toks.add(bg)
    return toks


def _extract_clause_polarity(clause: str) -> str | None:
    if _NEGATED_DIR_ZH_RE.search(clause) or _NEGATED_DIR_EN_RE.search(clause):
        return "NEG"
    inc = bool(re.search(r"上升|升高|增加|增大|增强|提高|正相关|高于|大于|优于|increase[sd]?|increasing|higher|greater|positive\s+correlation|rose|risen", clause, re.I))
    dec = bool(re.search(r"下降|降低|减少|减小|减弱|负相关|低于|小于|差于|decrease[sd]?|decreasing|lower|less|negative\s+correlation|declined?|reduced?", clause, re.I))
    if inc and not dec:
        return "INC"
    if dec and not inc:
        return "DEC"
    return None


def _check_clause_citation_and_polarity(
    orig_text: str,
    rew_text: str,
    orig_locks: dict[str, Any],
    check_cites: bool = True,
    check_dirs: bool = True,
    check_mods: bool = True,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    extra_blocks: list[dict[str, str]] = []
    extra_warns: list[dict[str, str]] = []

    # A. Split Chinese status upgrade check
    orig_mods = orig_locks.get("modalities") or {}
    if check_mods and (orig_mods.get("planned_pending") or {}).get("present"):
        orig_hits = set(_ZH_SPLIT_STATUS_UPGRADE_RE.findall(orig_text))
        rew_hits = set(_ZH_SPLIT_STATUS_UPGRADE_RE.findall(rew_text))
        new_up = sorted(rew_hits - orig_hits)
        if new_up:
            extra_blocks.append({
                "code": "MODALITY_UPGRADE_PLANNED_PENDING",
                "detail": f"Planned/pending segment upgraded to verified status: {new_up}",
            })

    orig_clauses = _split_clauses_safe(orig_text)
    rew_clauses = _split_clauses_safe(rew_text)

    # B. Clause-level citation attribution shift check
    if check_cites:
        cite_pats = [
            re.compile(r"\[\s*\d+(?:\s*[-–—~至到,，]\s*\d+)*\s*\]"),
            re.compile(r"\([^()]*\b(?:19|20)\d{2}[a-z]?\b[^()]*\)"),
            re.compile(r"（[^（）]*\b(?:19|20)\d{2}[a-z]?\b[^（）]*）"),
        ]
        _FILLER_TAIL_RE = re.compile(r"^(?:并|且|从而|因此|因而)?(?:具有|有着)?(?:重要|重大|深远|关键|积极|显著)?(?:的)?(?:意义|价值|影响|作用|启示|前景|意义重大|值得关注)[。．.!！]*$")

        def map_cites(clauses: list[str]) -> dict[str, list[set[str]]]:
            m: dict[str, list[set[str]]] = {}
            for i, cl in enumerate(clauses):
                found = []
                for cp in cite_pats:
                    found.extend(cp.findall(cl))
                if not found:
                    continue
                stripped = _CITE_STRIP_RE.sub("", cl).strip(" ，,。；;：:")
                if i > 0 and _FILLER_TAIL_RE.match(stripped):
                    ctoks = _clause_tokens(clauses[i - 1])
                else:
                    ctoks = _clause_tokens(cl)
                for fc in found:
                    key = re.sub(r"\s+", "", fc)
                    m.setdefault(key, []).append(ctoks)
            return m

        om = map_cites(orig_clauses)
        rm = map_cites(rew_clauses)
        for cite_key, o_sets in om.items():
            if cite_key not in rm:
                continue
            r_sets = rm[cite_key]
            if len(o_sets) == 1 and len(r_sets) == 1:
                ot, rt = o_sets[0], r_sets[0]
                if len(ot) >= 2 and len(rt) >= 2:
                    jaccard = len(ot & rt) / max(1, len(ot | rt))
                    recall = len(ot & rt) / max(1, len(ot))
                    score = max(jaccard, recall)
                    if score < 0.25:
                        extra_warns.append({
                            "code": "CITATION_ATTRIBUTION_SHIFT",
                            "detail": f"Citation {cite_key} clause recall/overlap low (recall={recall:.2f}, jaccard={jaccard:.2f}); verify attribution stayed on original claim.",
                        })
                    elif score < 0.45:
                        extra_warns.append({
                            "code": "CITATION_CONTEXT_COMPRESSED",
                            "detail": f"Citation {cite_key} clause tokens heavily compressed (recall={recall:.2f}, jaccard={jaccard:.2f}); verify attribution.",
                        })

    # C. Clause-level mixed INC/DEC polarity swap & conditional negation collapse
    if check_dirs:
        o_pols = [(_clause_tokens(c), _extract_clause_polarity(c)) for c in orig_clauses]
        r_pols = [(_clause_tokens(c), _extract_clause_polarity(c)) for c in rew_clauses]
        o_pols = [(t, p) for t, p in o_pols if p is not None]
        r_pols = [(t, p) for t, p in r_pols if p is not None]

        # Conditional negation collapse (e.g. "A条件下X上升，B条件下X不上升" -> "A和B条件下X均上升")
        o_has_neg = any(p == "NEG" for _, p in o_pols)
        r_has_neg = any(p == "NEG" for _, p in r_pols)
        r_has_null = bool(extract_all_locks(rew_text)["directions"]["NULL"])
        if o_has_neg and not r_has_neg and not r_has_null:
            extra_blocks.append({
                "code": "CONDITIONAL_NEGATION_DROPPED",
                "detail": "Original contained a negated direction/condition clause that was dropped or collapsed in rewrite.",
            })

        o_has_inc_cl = any(p == "INC" for _, p in o_pols)
        o_has_dec_cl = any(p == "DEC" for _, p in o_pols)
        r_has_inc_cl = any(p == "INC" for _, p in r_pols)
        r_has_dec_cl = any(p == "DEC" for _, p in r_pols)
        if o_has_inc_cl and o_has_dec_cl and (not r_has_inc_cl or not r_has_dec_cl):
            extra_blocks.append({
                "code": "DIRECTION_POLARITY_DROPPED",
                "detail": "Mixed INC+DEC clause structure lost an entire polarity clause in rewrite.",
            })

        if len(o_pols) >= 2 and len(r_pols) >= 2:
            for ot, op in o_pols:
                if not ot:
                    continue
                best_score = 0.0
                best_rp = None
                for rt, rp in r_pols:
                    sc = len(ot & rt) / max(1, len(ot | rt))
                    if sc > best_score:
                        best_score = sc
                        best_rp = rp
                if best_score >= 0.45 and best_rp is not None and best_rp != op:
                    extra_blocks.append({
                        "code": "DIRECTION_CLAUSE_SWAP",
                        "detail": f"Clause-level polarity flipped ({op} -> {best_rp}) for matching entity clause.",
                    })
                    break

    return extra_blocks, extra_warns


def check_item(
    orig_item: dict[str, Any],
    draft_item: dict[str, Any],
    config: dict[str, Any],
    case_specific_instruction: str = "",
) -> dict[str, Any]:
    item_id = orig_item["item_id"]
    orig_text = orig_item["original_text"]
    rew_text = draft_item.get("rewritten_text", "")
    decision = draft_item.get("c01e01_decision", "LIGHT_SURGICAL")

    locked_cfg = config.get("locked_ranges", {})
    ar_cfg = config.get("author_requirements", {})
    check_nums = locked_cfg.get("numbers_stats", True)
    check_cites = locked_cfg.get("citations", True)
    check_mods = locked_cfg.get("study_status_modalities", True)
    check_dirs = locked_cfg.get("comparison_directions_and_exceptions", True)
    forbid_colloq = ar_cfg.get("forbid_colloquialisms", True)

    blocks: list[dict[str, Any]] = []
    warns: list[dict[str, Any]] = []
    infos: list[dict[str, Any]] = []

    if not rew_text.strip():
        blocks.append({"code": "EMPTY_REWRITE", "detail": "rewritten_text is empty"})
        return {
            "item_id": item_id,
            "decision": decision,
            "gate_status": "BLOCK",
            "blocks": blocks,
            "warns": warns,
            "infos": infos,
            "metrics": {},
        }

    # Re-extract locks fresh if cached locks lack v5 keys (zh_numerals / alnum_codes / scope / soft_hedges)
    cached_locks = orig_item.get("must_keep_tokens") or {}
    if "scope" in cached_locks and "zh_numerals" in (cached_locks.get("numbers_and_stats") or {}):
        orig_locks = cached_locks
    else:
        orig_locks = extract_all_locks(orig_text)
    rew_locks = extract_all_locks(rew_text)

    # NO_EDIT_KEEP exact verification (allows either verbatim original_text or prefix-stripped body)
    if decision == "NO_EDIT_KEEP":
        has_prose_hl = any(
            isinstance(h, dict)
            and str(h.get("text", "")).strip()
            and not re.fullmatch(r"[\[\(【]?E\d{1,3}[\]\)】]?[:：.\-、]?", str(h.get("text", "")).strip())
            for h in (orig_item.get("highlights") or [])
        )
        has_ai_tells = bool(orig_locks.get("ai_tells"))
        if not config.get("allow_no_edit_keep", True) or (
            case_specific_instruction and _FORBID_KEEP_RE.search(case_specific_instruction)
        ):
            blocks.append({
                "code": "KEEP_DECISION_DISALLOWED",
                "detail": "NO_EDIT_KEEP is disallowed by config or case_specific_instruction.",
            })
        elif has_prose_hl and has_ai_tells:
            blocks.append({
                "code": "KEEP_DECISION_HAS_HIGHLIGHTS",
                "detail": "NO_EDIT_KEEP is disallowed when prose yellow highlights and AI tells coexist; resolve highlighted target(s).",
            })
        elif orig_text.strip() != rew_text.strip() and _strip_item_prefix(orig_text) != _strip_item_prefix(rew_text):
            blocks.append({
                "code": "KEEP_DECISION_MODIFIED",
                "detail": "Decision is NO_EDIT_KEEP but rewritten_text differs from original_text.",
            })
        elif not (draft_item.get("keep_rationale") or draft_item.get("rationale") or "").strip():
            warns.append({
                "code": "MISSING_KEEP_RATIONALE",
                "detail": "NO_EDIT_KEEP should include explicit rationale (required by C01E01 rule).",
            })

    # Lock 0: Strict language preservation (C03 English & bilingual must not leak NEW Chinese)
    cfg_lang = str(config.get("language", "auto")).lower()
    orig_lang = cfg_lang if cfg_lang in ("zh", "en") else orig_locks["lang"]
    rew_lang = rew_locks["lang"]
    orig_no_quotes = re.sub(r"[\x22\u201c\u201d\x27\u2018\u2019][^\x22\u201c\u201d\x27\u2018\u2019]{0,120}[\x22\u201c\u201d\x27\u2018\u2019]", " ", orig_text)
    orig_zh_outside_quotes = len(re.findall(r"[\u4e00-\u9fff]", orig_no_quotes))
    if orig_lang == "en" or (orig_lang == "bilingual" and orig_zh_outside_quotes < 8):
        orig_zh = set(re.findall(r"[\u4e00-\u9fff]+", orig_text))
        rew_zh = set(re.findall(r"[\u4e00-\u9fff]+", rew_text))
        new_zh = sorted(rew_zh - orig_zh)
        if new_zh:
            blocks.append({
                "code": "LANGUAGE_LEAK_ZH_IN_EN",
                "detail": f"New Chinese characters leaked into an {orig_lang} target segment: {new_zh[:5]}.",
            })
    elif orig_lang == "zh" and rew_lang == "en":
        blocks.append({
            "code": "LANGUAGE_SWITCH_ZH_TO_EN",
            "detail": "Chinese target segment was unexpectedly rewritten into English.",
        })

    # Lock 1: Numbers, units, statistical expressions, Chinese numerals, alphanumeric model codes
    stat_diff = {"missing": [], "added": []}
    num_diff = {"missing": [], "added": []}
    zh_num_diff = {"missing": [], "added": []}
    alnum_diff = {"missing": [], "added": []}
    if check_nums:
        stat_diff = multiset_diff(
            orig_locks["numbers_and_stats"]["stats"],
            rew_locks["numbers_and_stats"]["stats"],
        )
        if stat_diff["missing"] or stat_diff["added"]:
            blocks.append({
                "code": "STAT_SYMBOL_DRIFT",
                "detail": f"Statistical expressions changed: missing={stat_diff['missing']}, added={stat_diff['added']}",
            })

        _ZH_TO_ARABIC = {"二": "2", "两": "2", "三": "3", "四": "4", "五": "5", "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}
        o_nums_merged = list(orig_locks["numbers_and_stats"]["numbers"]) + [
            _ZH_TO_ARABIC.get(z, z) for z in orig_locks["numbers_and_stats"].get("zh_numerals", [])
        ]
        r_nums_merged = list(rew_locks["numbers_and_stats"]["numbers"]) + [
            _ZH_TO_ARABIC.get(z, z) for z in rew_locks["numbers_and_stats"].get("zh_numerals", [])
        ]
        num_diff = multiset_diff(o_nums_merged, r_nums_merged)
        if num_diff["missing"] or num_diff["added"]:
            blocks.append({
                "code": "NUMERIC_VALUE_DRIFT",
                "detail": f"Numeric values/units changed: missing={num_diff['missing']}, added={num_diff['added']}",
            })

        alnum_diff = multiset_diff(
            orig_locks["numbers_and_stats"].get("alnum_codes", []),
            rew_locks["numbers_and_stats"].get("alnum_codes", []),
        )
        if alnum_diff["missing"] or alnum_diff["added"]:
            blocks.append({
                "code": "MODEL_CODE_DRIFT",
                "detail": f"Alphanumeric model/version codes changed: missing={alnum_diff['missing']}, added={alnum_diff['added']}",
            })

    # Lock 2: Bilingual citations (numeric + Author-Year)
    num_cite_diff = {"missing": [], "added": []}
    ay_cite_diff = {"missing": [], "added": []}
    if check_cites:
        num_cite_diff = multiset_diff(
            orig_locks["citations"]["numeric_expanded"],
            rew_locks["citations"]["numeric_expanded"],
        )
        if num_cite_diff["missing"] or num_cite_diff["added"]:
            blocks.append({
                "code": "NUMERIC_CITATION_DRIFT",
                "detail": f"Numeric citations changed: missing={num_cite_diff['missing']}, added={num_cite_diff['added']}",
            })

        ay_cite_diff = multiset_diff(
            orig_locks["citations"]["author_year"],
            rew_locks["citations"]["author_year"],
        )
        if ay_cite_diff["missing"] or ay_cite_diff["added"]:
            blocks.append({
                "code": "AUTHOR_YEAR_CITATION_DRIFT",
                "detail": f"Author-Year citations changed: missing={ay_cite_diff['missing']}, added={ay_cite_diff['added']}",
            })

    # Lock 3: Epistemic & completion modality tiers + bounded-scope overgeneralization
    if check_mods:
        for tier, o_mod in orig_locks["modalities"].items():
            r_mod = rew_locks["modalities"][tier]
            if o_mod["present"]:
                new_strong = sorted(set(r_mod["strong_markers"]) - set(o_mod["strong_markers"]))
                if new_strong:
                    blocks.append({
                        "code": f"MODALITY_UPGRADE_{tier.upper()}",
                        "detail": f"Original had {o_mod['present']}; rewrite introduced forbidden stronger markers {new_strong}.",
                    })
                if not r_mod["present"]:
                    _strict_hyp = {"构造示例", "constructed example", "illustrative", "hypothetical", "for illustration", "示意", "示例"}
                    if tier == "planned_pending":
                        blocks.append({
                            "code": "MODALITY_DROPPED_PLANNED_PENDING",
                            "detail": f"Original status markers {o_mod['present']} were completely removed.",
                        })
                    elif tier == "hypothetical_illustrative" and (set(o_mod["present"]) & _strict_hyp):
                        blocks.append({
                            "code": "MODALITY_DROPPED_CONSTRUCTED_EXAMPLE",
                            "detail": f"Original constructed/illustrative markers {o_mod['present']} were completely removed.",
                        })
                    else:
                        warns.append({
                            "code": f"MODALITY_DROPPED_{tier.upper()}",
                            "detail": f"Original {tier} markers {o_mod['present']} rephrased/removed; verify claim strength did not increase.",
                        })
                elif tier == "planned_pending":
                    _planned_grp = {"拟", "计划", "拟定", "拟采用", "拟开展", "拟构建", "拟建立", "概念方案", "研究方案", "proposed", "planned", "proposes", "conceptual"}
                    _pending_grp = {"待验证", "尚待验证", "有待验证", "待冻结", "尚待冻结", "暂定", "未冻结", "尚未验证", "尚未得到验证", "尚未", "尚待", "有待", "仍待", "to be verified", "to be frozen", "pending", "tentative", "remain to be", "not yet"}
                    _o_set = {str(x).lower() for x in o_mod["present"]}
                    _r_set = {str(x).lower() for x in r_mod["present"]}
                    _rl_mod = rew_text.lower()
                    if (_o_set & _planned_grp) and not (_r_set & _planned_grp):
                        blocks.append({
                            "code": "MODALITY_DROPPED_PLANNED_INTENT",
                            "detail": f"Planned-intent marker(s) {sorted(_o_set & _planned_grp)} dropped while pending markers remained.",
                        })
                    if (_o_set & _pending_grp) and not ((_r_set & _pending_grp) or any(tok in _rl_mod for tok in _pending_grp)):
                        blocks.append({
                            "code": "MODALITY_DROPPED_PENDING_STATUS",
                            "detail": f"Pending/to-be-frozen marker(s) {sorted(_o_set & _pending_grp)} dropped while planned markers remained.",
                        })

        # Soft hedges (理论上 / in principle) -> WARN only if removed
        o_soft = set(orig_locks.get("soft_hedges", []))
        r_soft = set(rew_locks.get("soft_hedges", []))
        if o_soft and not r_soft:
            warns.append({
                "code": "SOFT_HEDGE_REMOVED",
                "detail": f"Rhetorical hedge(s) {sorted(o_soft)} removed; verify no unintended claim strengthening.",
            })

        # Bounded scope -> universal overgeneralization check
        o_scope = orig_locks.get("scope") or {"bounded": [], "universal": []}
        r_scope = rew_locks.get("scope") or {"bounded": [], "universal": []}
        new_univ = sorted(set(r_scope["universal"]) - set(o_scope["universal"]))
        if new_univ and (o_scope["bounded"] or orig_locks["numbers_and_stats"]["numbers"] or orig_locks["numbers_and_stats"].get("zh_numerals")):
            blocks.append({
                "code": "OVERGENERALIZATION_UNIVERSAL",
                "detail": f"Bounded-scope finding extrapolated with universal claim marker(s): {new_univ}.",
            })

    # Lock 4: Comparison direction polarity & exception/null-model anchors
    if check_dirs:
        o_dir = orig_locks["directions"]
        r_dir = rew_locks["directions"]
        if o_dir["INC"] and not r_dir["INC"] and (set(r_dir["DEC"]) - set(o_dir["DEC"])):
            blocks.append({
                "code": "DIRECTION_FLIP_INC_TO_DEC",
                "detail": f"Positive direction {o_dir['INC']} flipped to negative {r_dir['DEC']}.",
            })
        if o_dir["DEC"] and not r_dir["DEC"] and (set(r_dir["INC"]) - set(o_dir["INC"])):
            blocks.append({
                "code": "DIRECTION_FLIP_DEC_TO_INC",
                "detail": f"Negative direction {o_dir['DEC']} flipped to positive {r_dir['INC']}.",
            })
        # Mixed INC + DEC dropping one side entirely
        if o_dir["INC"] and o_dir["DEC"]:
            if not r_dir["INC"]:
                blocks.append({
                    "code": "DIRECTION_POLARITY_DROPPED",
                    "detail": f"Mixed INC+DEC segment dropped positive direction {o_dir['INC']}.",
                })
            if not r_dir["DEC"]:
                blocks.append({
                    "code": "DIRECTION_POLARITY_DROPPED",
                    "detail": f"Mixed INC+DEC segment dropped negative direction {o_dir['DEC']}.",
                })
        if o_dir["NULL"] and not r_dir["NULL"]:
            blocks.append({
                "code": "NULL_MODEL_OR_NONSIG_DROPPED",
                "detail": f"Null-model / non-significant anchor {o_dir['NULL']} was dropped.",
            })

        o_exc = set(orig_locks["exceptions"])
        r_exc = set(rew_locks["exceptions"])
        strict_anchors = {"种子质量", "零模型", "null model", "self-report", "interaction sequence", "自述", "互动序列"}
        missing_strict = sorted((o_exc & strict_anchors) - r_exc)
        if missing_strict:
            blocks.append({
                "code": "CRITICAL_EXCEPTION_OR_BOUNDARY_DROPPED",
                "detail": f"Critical boundary/exception anchor(s) dropped: {missing_strict}",
            })

        # Contrastive negation anchors (but not / rather than): downgrade to WARN if negation remains
        contrast_anchors = {"but not", "rather than"}
        missing_contrast = sorted((o_exc & contrast_anchors) - r_exc)
        if missing_contrast:
            if _EN_CONTRAST_NEG_RE.search(rew_text):
                warns.append({
                    "code": "CONTRAST_MARKER_REPHRASED",
                    "detail": f"Contrast marker(s) {missing_contrast} rephrased while negation remains; verify contrast scope.",
                })
            else:
                blocks.append({
                    "code": "CRITICAL_EXCEPTION_OR_BOUNDARY_DROPPED",
                    "detail": f"Contrastive negation anchor(s) dropped without negation replacement: {missing_contrast}",
                })
        elif o_exc and not r_exc and not missing_strict:
            warns.append({
                "code": "EXCEPTION_CONTRAST_WEAKENED",
                "detail": f"Original contrast/exception markers {sorted(o_exc)} absent in rewrite.",
            })

    # Lock 5: R1 colloquialism redline + placeholder gate + custom locked regexes
    if forbid_colloq:
        new_colloq = sorted(set(rew_locks["colloquialisms"]) - set(orig_locks["colloquialisms"]))
        if new_colloq:
            blocks.append({
                "code": "R1_COLLOQUIALISM_VIOLATION",
                "detail": f"Informal colloquialism(s) introduced: {new_colloq}",
            })

    placeholders = PLACEHOLDER_RE.findall(rew_text)
    if placeholders:
        warns.append({
            "code": "AUTHOR_PLACEHOLDER_PRESENT",
            "detail": f"Missing-evidence placeholder flagged for human sign-off: {placeholders}",
        })

    for pat in locked_cfg.get("custom_regex", []):
        o_hits = sorted(re.findall(pat, orig_text))
        r_hits = sorted(re.findall(pat, rew_text))
        if o_hits != r_hits:
            blocks.append({
                "code": "CUSTOM_LOCKED_REGEX_DRIFT",
                "detail": f"Locked pattern {pat!r} changed: {o_hits} -> {r_hits}",
            })

    for req_term in ar_cfg.get("preserve_terminology", []):
        t = str(req_term).strip()
        if t and orig_text.count(t) > rew_text.count(t):
            blocks.append({
                "code": "TERMINOLOGY_DRIFT",
                "detail": f"Required term {t!r} count dropped: {orig_text.count(t)} -> {rew_text.count(t)}",
            })

    max_len_ratio = ar_cfg.get("max_length_delta_ratio")
    if isinstance(max_len_ratio, (int, float)) and max_len_ratio > 0 and orig_text.strip():
        len_delta_ratio = abs(len(rew_text.strip()) - len(orig_text.strip())) / len(orig_text.strip())
        if len_delta_ratio > max_len_ratio:
            warns.append({
                "code": "LENGTH_DELTA_EXCEEDED",
                "detail": f"Length delta ratio {len_delta_ratio:.2f} exceeds max_length_delta_ratio={max_len_ratio}.",
            })

    ai_before = len(orig_locks["ai_tells"])
    ai_after = len(rew_locks["ai_tells"])
    if decision != "NO_EDIT_KEEP" and ai_before > 0 and ai_after >= ai_before:
        warns.append({
            "code": "RESIDUAL_AI_TELL",
            "detail": f"Diagnostic AI-tell count did not decrease on {decision}: {ai_before} -> {ai_after}. Consider structural cleanup without hurting fidelity.",
        })
    infos.append({
        "code": "AI_TELL_DELTA",
        "detail": f"AI-tell hits: {ai_before} -> {ai_after}",
    })

    extra_blocks, extra_warns = _check_clause_citation_and_polarity(
        orig_text, rew_text, orig_locks,
        check_cites=check_cites, check_dirs=check_dirs, check_mods=check_mods,
    )
    existing_block_codes = {b["code"] for b in blocks}
    for eb in extra_blocks:
        if eb["code"] not in existing_block_codes:
            blocks.append(eb)
            existing_block_codes.add(eb["code"])
    existing_warn_codes = {w["code"] for w in warns}
    for ew in extra_warns:
        if ew["code"] not in existing_warn_codes:
            warns.append(ew)
            existing_warn_codes.add(ew["code"])

    # Lightweight stage-order preservation check (C01: 第一阶段...第二阶段 / 阶段一...阶段二 / Phase 1...Phase 2)
    _stage_pairs = [
        ("第一阶段", "第二阶段"), ("第二阶段", "第三阶段"),
        ("阶段一", "阶段二"), ("阶段二", "阶段三"),
        ("phase 1", "phase 2"), ("phase 2", "phase 3"),
    ]
    _ol, _rl = orig_text.lower(), rew_text.lower()
    for _s1, _s2 in _stage_pairs:
        _o1, _o2 = _ol.find(_s1), _ol.find(_s2)
        _r1, _r2 = _rl.find(_s1), _rl.find(_s2)
        if _o1 != -1 and _o2 != -1 and _o1 < _o2 and _r1 != -1 and _r2 != -1 and _r1 > _r2:
            warns.append({
                "code": "STAGE_ORDER_REVERSED",
                "detail": f"Stage order '{_s1}' -> '{_s2}' appears reversed in rewrite.",
            })

    # v9.2 deterministic highlight-span check + clean-data-exempt shallow-edit telemetry
    char_sim = round(difflib.SequenceMatcher(None, orig_text, rew_text).ratio(), 3) if (orig_text or rew_text) else 1.0
    _rew_flat = re.sub(r"\s+", "", rew_text)
    unresolved_hls: list[str] = []
    if decision != "NO_EDIT_KEEP":
        for h in (orig_item.get("highlights") or []):
            if not isinstance(h, dict):
                continue
            htxt = str(h.get("text", "")).strip()
            hflat = re.sub(r"\s+", "", htxt)
            if not hflat or re.fullmatch(r"[\[\(【]?E\d{1,3}[\]\)】]?[:：.\-、]?", hflat):
                continue
            if len(hflat) >= 10 and hflat in _rew_flat:
                unresolved_hls.append(str(h.get("span_id") or htxt[:16]))
            elif len(hflat) >= 6 and ai_before > 0 and hflat in _rew_flat:
                unresolved_hls.append(str(h.get("span_id") or htxt[:16]))
    if unresolved_hls:
        warns.append({
            "code": "UNRESOLVED_HIGHLIGHT",
            "detail": f"Highlighted span(s) {unresolved_hls} appear verbatim in rewrite; verify targeted cleanup.",
        })
    if decision == "RESTRUCTURE" and ai_before > 0 and char_sim > 0.88:
        warns.append({
            "code": "SURFACE_EDIT_SUSPECTED",
            "detail": f"RESTRUCTURE item has high char_similarity={char_sim} (>0.88); verify genuine structural de-AI edit vs. shallow word swap.",
        })

    gate_status = "BLOCK" if blocks else ("WARN" if warns else "PASS")
    return {
        "item_id": item_id,
        "decision": decision,
        "gate_status": gate_status,
        "blocks": blocks,
        "warns": warns,
        "infos": infos,
        "metrics": {
            "lang": orig_lang,
            "orig_len": len(orig_text),
            "rew_len": len(rew_text),
            "char_similarity": char_sim,
            "ai_tells_before": ai_before,
            "ai_tells_after": ai_after,
            "numbers_preserved": not (
                num_diff["missing"] or num_diff["added"]
                or zh_num_diff["missing"] or zh_num_diff["added"]
                or alnum_diff["missing"] or alnum_diff["added"]
            ),
            "stats_preserved": not (stat_diff["missing"] or stat_diff["added"]),
            "citations_preserved": not (
                num_cite_diff["missing"] or num_cite_diff["added"] or ay_cite_diff["missing"] or ay_cite_diff["added"]
                or any(x["code"] == "CITATION_ATTRIBUTION_SHIFT" for x in blocks + warns)
            ),
            "modality_preserved": not any("MODALITY" in b["code"] or b["code"] == "OVERGENERALIZATION_UNIVERSAL" for b in blocks),
            "directions_preserved": not any(
                "DIRECTION" in b["code"] or "EXCEPTION" in b["code"] or b["code"] in ("CONDITIONAL_NEGATION_DROPPED", "NULL_MODEL_OR_NONSIG_DROPPED")
                for b in blocks
            ),
        },
    }


def run_guard(
    extracted: dict[str, Any],
    draft: dict[str, Any],
    config: dict[str, Any],
) -> dict[str, Any]:
    expected_ids = [it["item_id"] for it in extracted["editable_items"]]
    draft_items = draft.get("items", [])
    draft_map: dict[str, dict[str, Any]] = {}
    dup_draft_ids: list[str] = []
    for it in draft_items:
        iid = it["item_id"]
        if iid in draft_map:
            dup_draft_ids.append(iid)
        draft_map[iid] = it

    global_blocks: list[dict[str, Any]] = []
    global_warns: list[dict[str, Any]] = []

    if dup_draft_ids:
        global_blocks.append({"code": "DUPLICATE_DRAFT_ITEMS", "detail": f"Duplicate item_id(s) in draft: {dup_draft_ids}"})

    missing_ids = [eid for eid in expected_ids if eid not in draft_map]
    extra_ids = [eid for eid in draft_map if eid not in expected_ids]
    if missing_ids:
        global_blocks.append({"code": "MISSING_TARGET_ITEMS", "detail": f"Missing item IDs: {missing_ids}"})
    if extra_ids:
        global_blocks.append({"code": "UNEXPECTED_EXTRA_ITEMS", "detail": f"Out-of-scope item IDs: {extra_ids}"})

    # Verify read-only manifest if draft includes readonly_echo
    check_readonly = config.get("locked_ranges", {}).get("unnumbered_paragraphs_readonly", True)
    readonly_verified = True
    if not check_readonly:
        readonly_mode = "disabled_by_config"
    elif "readonly_echo" in draft and isinstance(draft["readonly_echo"], list):
        echo_map = {r["block_id"]: r["text"] for r in draft["readonly_echo"] if isinstance(r, dict) and "block_id" in r and "text" in r}
        missing_ro = []
        for ro in extracted.get("readonly_manifest", []):
            bid = ro["block_id"]
            if bid not in echo_map:
                missing_ro.append(bid)
            elif sha256_text(echo_map[bid]) != ro["sha256"]:
                readonly_verified = False
                global_blocks.append({
                    "code": "READONLY_PARAGRAPH_MODIFIED",
                    "detail": f"Read-only block {bid} ({ro['source_loc']}) hash mismatch!",
                })
        if not readonly_verified:
            readonly_mode = "echo_hash_mismatch"
        elif missing_ro:
            readonly_mode = "echo_hash_partial"
            global_warns.append({
                "code": "READONLY_ECHO_INCOMPLETE",
                "detail": f"readonly_echo omitted {len(missing_ro)} block_id(s): {missing_ro[:10]}",
            })
        else:
            readonly_mode = "echo_hash_verified"
    else:
        readonly_mode = "enforced_by_write_scope"

    case_spec_instr = (extracted.get("instructions") or {}).get("case_specific_instruction", "")
    item_reports = []
    for orig_it in extracted["editable_items"]:
        eid = orig_it["item_id"]
        if eid in draft_map:
            item_reports.append(check_item(orig_it, draft_map[eid], config, case_specific_instruction=case_spec_instr))

    block_count = len(global_blocks) + sum(1 for r in item_reports if r["gate_status"] == "BLOCK")
    warn_count = len(global_warns) + sum(1 for r in item_reports if r["gate_status"] == "WARN")
    overall = "BLOCK" if block_count > 0 else ("WARN" if warn_count > 0 else "PASS")

    return {
        "case_id": extracted["case_id"],
        "overall_status": overall,
        "readonly_context_unchanged": readonly_verified,
        "readonly_verification_mode": readonly_mode,
        "summary": {
            "total_items": len(expected_ids),
            "pass_items": sum(1 for r in item_reports if r["gate_status"] == "PASS"),
            "warn_items": sum(1 for r in item_reports if r["gate_status"] == "WARN"),
            "block_items": sum(1 for r in item_reports if r["gate_status"] == "BLOCK"),
            "global_blocks": len(global_blocks),
            "global_warns": len(global_warns),
        },
        "global_blocks": global_blocks,
        "global_warns": global_warns,
        "item_reports": item_reports,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Run deterministic bilingual fidelity guard on rewritten draft")
    ap.add_argument("--extracted", required=True, help="Path to extracted_case.json")
    ap.add_argument("--draft", required=True, help="Path to rewritten_draft.json")
    ap.add_argument("--config", default="", help="Optional path to rewrite config JSON")
    ap.add_argument("--out", required=True, help="Output path for guard_report.json")
    args = ap.parse_args()

    extracted = json.loads(Path(args.extracted).read_text(encoding="utf-8"))
    draft = json.loads(Path(args.draft).read_text(encoding="utf-8"))
    config = json.loads(Path(args.config).read_text(encoding="utf-8")) if args.config and Path(args.config).is_file() else {}

    report = run_guard(extracted, draft, config)
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    blocking_items = []
    for ir in report["item_reports"]:
        if ir["gate_status"] == "BLOCK":
            blocking_items.append({
                "id": ir["item_id"],
                "blocks": [
                    {"code": b["code"], "detail": (b.get("detail") or "")[:120]}
                    for b in ir.get("blocks", [])[:4]
                ],
            })
    warn_by_code: dict[str, list[str]] = {}
    for gw in report["global_warns"]:
        warn_by_code.setdefault(gw["code"], []).append("GLOBAL")
    for ir in report["item_reports"]:
        for w in ir.get("warns", []):
            warn_by_code.setdefault(w["code"], []).append(ir["item_id"])
    warn_summary = [{"code": c, "count": len(ids), "items": ids[:6]} for c, ids in sorted(warn_by_code.items())]

    compact = {
        "case_id": report["case_id"],
        "overall_status": report["overall_status"],
        "readonly_verification_mode": report["readonly_verification_mode"],
        "summary": report["summary"],
        "global_blocks": [{"code": b["code"], "detail": (b.get("detail") or "")[:120]} for b in report["global_blocks"][:5]],
        "blocking_items": blocking_items,
        "warn_summary": warn_summary,
        "full_report_path": str(out_p),
    }
    encoded = json.dumps(compact, ensure_ascii=False)
    if len(encoded) > 3000:
        compact["truncated"] = True
        while compact["warn_summary"] and len(json.dumps(compact, ensure_ascii=False)) > 3000:
            compact["warn_summary"].pop()
        omitted_ids: list[str] = []
        while compact["blocking_items"] and len(json.dumps(compact, ensure_ascii=False)) > 2900:
            popped = compact["blocking_items"].pop()
            omitted_ids.append(popped["id"])
        if omitted_ids:
            compact["omitted_blocking_ids"] = list(reversed(omitted_ids))
        encoded = json.dumps(compact, ensure_ascii=False)
        if len(encoded) > 3000:
            encoded = json.dumps({
                "case_id": report["case_id"],
                "overall_status": report["overall_status"],
                "summary": report["summary"],
                "truncated": True,
                "full_report_path": str(out_p),
            }, ensure_ascii=False)
    print(encoded)
    return 0 if report["overall_status"] != "BLOCK" else 2


if __name__ == "__main__":
    sys.exit(main())
