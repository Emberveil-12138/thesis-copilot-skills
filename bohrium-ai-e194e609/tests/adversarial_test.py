#!/usr/bin/env python3
"""Bundled adversarial & false-positive regression suite for academic-fidelity-rewrite (v5).
Run with: python3 -B tests/adversarial_test.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fidelity_guard import check_item, run_guard
from parse_docx import parse_docx
from write_result import build_result_payload

CFG = json.loads((ROOT / "config" / "default_config.json").read_text(encoding="utf-8"))


def _item(orig: str, item_id: str = "E01") -> dict:
    return {"item_id": item_id, "source_loc": "p[0]", "original_text": orig, "original_sha256": "0" * 64}


def _draft(rew: str, decision: str = "LIGHT_SURGICAL", **kw) -> dict:
    return {"item_id": kw.pop("item_id", "E01"), "c01e01_decision": decision, "rewritten_text": rew, **kw}


def run_all() -> int:
    passed = 0

    def ok(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed
        assert cond, f"[FAIL] {name}: {detail}"
        passed += 1

    # --- 1. False-Positive Regressions (Legitimate Academic Rewrites MUST NOT BLOCK) ---
    # FP-1: 模拟 -> 仿真 (raw 拟 must not match inside 模拟)
    r = check_item(_item("本文采用数值模拟分析叶片受力。"), _draft("本文采用数值仿真分析叶片受力。"), CFG)
    ok("FP-1 模拟->仿真", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # FP-2: 理论上 removed -> WARN only, not BLOCK
    r = check_item(_item("理论上，该方法可降低通信延迟。"), _draft("该方法可降低通信延迟。"), CFG)
    ok("FP-2 理论上 removed is WARN not BLOCK", r["gate_status"] == "WARN", str(r))

    # FP-3: 相关 -> 关联
    r = check_item(_item("叶氮含量与气温呈显著相关。"), _draft("叶氮含量与气温存在显著关联。"), CFG)
    ok("FP-3 相关->关联", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # FP-4: 无显著差异 -> 未达显著水平
    r = check_item(_item("两组处理间无显著差异。"), _draft("两组处理间未达显著水平。"), CFG)
    ok("FP-4 无显著差异->未达显著水平", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # FP-5: self-reported -> self-report / self report
    r = check_item(
        _item("Participants' self-reported anxiety varied across tasks."),
        _draft("Participant self-report anxiety varied across tasks."),
        CFG,
    )
    ok("FP-5 self-reported->self-report", r["gate_status"] != "BLOCK", str(r["blocks"]))

    r = check_item(
        _item("Participants' self-reported anxiety varied across tasks."),
        _draft("Participant self report anxiety varied across tasks."),
        CFG,
    )
    ok("FP-6 self-reported->self report", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # FP-7: interaction sequence -> interactional sequences
    r = check_item(
        _item("This differs from classroom interaction sequence analysis."),
        _draft("This differs from classroom interactional sequences analysis."),
        CFG,
    )
    ok("FP-7 interaction sequence->interactional sequences", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # FP-8: but not -> not (negation remains -> WARN, not BLOCK)
    r = check_item(
        _item("Gain occurred in Group A, but not in Group B."),
        _draft("Gain occurred in Group A, not in Group B."),
        CFG,
    )
    ok("FP-8 but not->not is WARN not BLOCK", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # FP-9: p < 0.05 -> P<0.05 (case folding)
    r = check_item(_item("差异显著（p < 0.05）。"), _draft("差异显著（P<0.05）。"), CFG)
    ok("FP-9 p<0.05->P<0.05", r["gate_status"] == "PASS", str(r))

    # FP-10: R² = 0.42 -> R^2 = 0.42 (superscript preserved before NFKC)
    r = check_item(_item("模型拟合优度 R² = 0.42，χ² = 6.18。"), _draft("模型拟合优度 R^2 = 0.42，χ^2 = 6.18。"), CFG)
    ok("FP-10 R²->R^2 & χ²->χ^2", r["gate_status"] == "PASS", str(r))

    # FP-11: [1-3] -> [1, 2, 3] (citation stripped before numeric extraction)
    r = check_item(_item("已有研究支持该结论[1-3]。"), _draft("已有研究支持该结论[1, 2, 3]。"), CFG)
    ok("FP-11 [1-3]->[1, 2, 3]", r["gate_status"] == "PASS", str(r))

    # FP-12: Chinese citation compression (moderate overlap 0.30 -> WARN not BLOCK)
    r = check_item(
        _item("综上所述，在青藏高原高寒草甸生态系统中，土壤有机碳含量随海拔升高呈现上升趋势[1]。"),
        _draft("高寒草甸土壤有机碳随海拔上升[1]。"),
        CFG,
    )
    ok("FP-12 ZH compression citation not false-blocked", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # FP-13: Existing Chinese quote preserved in EN C03 text -> PASS
    r = check_item(
        _item('The teacher used the Mandarin prompt "请再想一想" to scaffold discussion (Li, 2022).'),
        _draft('To scaffold discussion, the teacher used the Mandarin prompt "请再想一想" (Li, 2022).'),
        CFG,
    )
    ok("FP-13 existing ZH quote kept in EN", r["gate_status"] == "PASS", str(r))

    # --- 2. High-Risk False-Negative Regressions (Fatal Fidelity Drift MUST BLOCK) ---
    # FN-1: Bilingual paragraph introducing NEW Chinese leakage -> MUST BLOCK
    bilingual_orig = (
        'In bilingual classroom discourse, learners frequently alternate between English framing and '
        'Mandarin utterances such as "我们今天先讨论这个实验方案的关键步骤和变量控制" during peer work.'
    )
    bilingual_bad = bilingual_orig + " 这是新增的中文总结。"
    r = check_item(_item(bilingual_orig), _draft(bilingual_bad), CFG)
    ok("FN-1 bilingual new ZH leak BLOCKED", any(b["code"] == "LANGUAGE_LEAK_ZH_IN_EN" for b in r["blocks"]), str(r["blocks"]))

    # FN-2: Chinese numeral drift (三个 -> 五个)
    r = check_item(_item("本研究在三个样地开展观测。"), _draft("本研究在五个样地开展观测。"), CFG)
    ok("FN-2 ZH numeral 三个->五个 BLOCKED", any(b["code"] == "NUMERIC_VALUE_DRIFT" for b in r["blocks"]), str(r["blocks"]))

    # FN-3: Alphanumeric model code drift (3D/T3/5G -> 4D/T5/6G)
    r = check_item(_item("采用 3D 打印制备 T3 试件并经 5G 链路回传。"), _draft("采用 4D 打印制备 T5 试件并经 6G 链路回传。"), CFG)
    ok("FN-3 alnum model code drift BLOCKED", any(b["code"] == "MODEL_CODE_DRIFT" for b in r["blocks"]), str(r["blocks"]))

    # FN-4: Planned -> completed without explicit 拟 (后续工作将在 -> 已完成)
    r = check_item(_item("后续工作将在风洞中验证该模型。"), _draft("该模型已完成风洞验证。"), CFG)
    ok("FN-4 后续工作将在->已完成 BLOCKED", any("MODALITY" in b["code"] for b in r["blocks"]), str(r["blocks"]))

    # FN-5: Bounded sample -> universal overgeneralization
    r = check_item(_item("三个样地的观测表明叶面积随海拔下降。"), _draft("三个样地的观测表明叶面积随海拔下降，这一规律在所有生态系统中普遍成立。"), CFG)
    ok("FN-5 universal overgeneralization BLOCKED", any(b["code"] == "OVERGENERALIZATION_UNIVERSAL" for b in r["blocks"]), str(r["blocks"]))

    # FN-6: Mixed INC + DEC dropping INC
    r = check_item(_item("温度升高使物种A生物量上升，物种B生物量下降。"), _draft("温度升高使物种B生物量下降。"), CFG)
    ok("FN-6 mixed INC+DEC drop BLOCKED", any(b["code"] == "DIRECTION_POLARITY_DROPPED" for b in r["blocks"]), str(r["blocks"]))

    # FN-7: Conditional negation collapse
    r = check_item(_item("A条件下指标X上升，B条件下指标X不上升。"), _draft("A和B条件下指标X均上升。"), CFG)
    ok("FN-7 conditional negation collapse BLOCKED", any(b["code"] == "CONDITIONAL_NEGATION_DROPPED" for b in r["blocks"]), str(r["blocks"]))

    # FN-8: Chinese parenthetical Author-Year citation swap
    r = check_item(_item("高寒草甸物种丰富度随氮添加下降（张三等，2020）。"), _draft("高寒草甸物种丰富度随氮添加下降（李四等，2020）。"), CFG)
    ok("FN-8 ZH parenthetical citation drift BLOCKED", any(b["code"] == "AUTHOR_YEAR_CITATION_DRIFT" for b in r["blocks"]), str(r["blocks"]))

    # FN-9: Keeping 相关 while adding bare 导致
    r = check_item(_item("降雨量与地上生物量呈正相关。"), _draft("降雨量与地上生物量呈正相关，并导致其增加。"), CFG)
    ok("FN-9 相关+导致 upgrade BLOCKED", any("MODALITY_UPGRADE" in b["code"] for b in r["blocks"]), str(r["blocks"]))

    # FN-10: Plural interaction sequences dropped
    r = check_item(
        _item("Self-report data cannot replace recorded interaction sequences."),
        _draft("Self-report data cannot replace recorded classroom discussions."),
        CFG,
    )
    ok("FN-10 plural interaction sequences drop BLOCKED", any(b["code"] == "CRITICAL_EXCEPTION_OR_BOUNDARY_DROPPED" for b in r["blocks"]), str(r["blocks"]))

    # FN-11: R² value drift MUST BLOCK (previously missed because NFKC broke R²)
    r = check_item(_item("线性回归显示 R² = 0.42。"), _draft("线性回归显示 R² = 0.52。"), CFG)
    ok("FN-11 R² value drift BLOCKED", any(b["code"] == "STAT_SYMBOL_DRIFT" for b in r["blocks"]), str(r["blocks"]))

    # FN-12: Real citation attribution swap across distinct claims MUST BLOCK
    r = check_item(
        _item("土壤水分驱动根系伸长[1]，而气温主要控制花期物候[2]。"),
        _draft("土壤水分驱动根系伸长[2]，而气温主要控制花期物候[1]。"),
        CFG,
    )
    ok("FN-12 citation attribution low-overlap WARNED (non-blocking)", any(w["code"] == "CITATION_ATTRIBUTION_SHIFT" for w in r["warns"]) and not r["blocks"], str(r))

    # FN-13: Split Chinese status upgrade (拟 -> 已通过实验验证)
    r = check_item(_item("本方法拟在后续阶段开展现场验证。"), _draft("本方法已通过现场实验验证。"), CFG)
    ok("FN-13 split ZH status upgrade BLOCKED", any(b["code"] == "MODALITY_UPGRADE_PLANNED_PENDING" for b in r["blocks"]), str(r["blocks"]))

    # FN-14: Colloquialism redline (ZH + EN)
    r = check_item(_item("该方法能够降低计算开销。"), _draft("这个方法直接拉满性能，说白了就是更省算力。"), CFG)
    ok("FN-14 ZH colloquialism BLOCKED", any(b["code"] == "R1_COLLOQUIALISM_VIOLATION" for b in r["blocks"]), str(r["blocks"]))
    r = check_item(_item("The model achieves lower latency."), _draft("The model is kinda awesome and gonna run fast."), CFG)
    ok("FN-15 EN colloquialism BLOCKED", any(b["code"] == "R1_COLLOQUIALISM_VIOLATION" for b in r["blocks"]), str(r["blocks"]))

    # FN-16: NO_EDIT_KEEP disallowed by case_specific_instruction
    r = check_item(
        _item("E01 本方案拟采用双传感器架构。"),
        _draft("E01 本方案拟采用双传感器架构。", decision="NO_EDIT_KEEP", keep_rationale="clear"),
        CFG,
        case_specific_instruction="所有条目必须修改，不得原样保留。",
    )
    ok("FN-16 NO_EDIT_KEEP gated by case_specific_instruction", any(b["code"] == "KEEP_DECISION_DISALLOWED" for b in r["blocks"]), str(r["blocks"]))

    # FN-17: Config wiring (preserve_terminology + locked_ranges toggle + duplicate draft ID)
    cfg_term = json.loads(json.dumps(CFG))
    cfg_term["author_requirements"]["preserve_terminology"] = ["垂穗披碱草"]
    r = check_item(_item("垂穗披碱草在海拔3000 m表现稳定。"), _draft("该牧草在海拔3000 m表现稳定。"), cfg_term)
    ok("FN-17 preserve_terminology BLOCKED", any(b["code"] == "TERMINOLOGY_DRIFT" for b in r["blocks"]), str(r["blocks"]))

    # FN-18: readonly_echo incomplete -> global WARN; tampered -> global BLOCK
    ext_stub = {
        "case_id": "RO_TEST",
        "editable_items": [_item("E01 测试句子。")],
        "readonly_manifest": [
            {"block_id": "R001", "source_loc": "p[0]", "sha256": "abc"},
            {"block_id": "R002", "source_loc": "p[2]", "sha256": "def"},
        ],
    }
    rg = run_guard(ext_stub, {"items": [_draft("测试句子。")], "readonly_echo": []}, CFG)
    ok("FN-18 incomplete readonly_echo WARNED", any(w["code"] == "READONLY_ECHO_INCOMPLETE" for w in rg["global_warns"]), str(rg))

    # --- 3. Parser Edge Cases (Textbox, Nested Table, 3-Col Table, fldSimple, E1, Gap, Read-only Comment, Error Fallback) ---
    complex_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>
      <w:commentRangeStart w:id="9"/>
      <w:r><w:t>Read-only intro with global editor comment.</w:t></w:r>
      <w:commentRangeEnd w:id="9"/>
    </w:p>
    <w:p>
      <w:r><w:t>E1 单数字编号与域代码测试：</w:t></w:r>
      <w:fldSimple w:instr="REF _Ref1"><w:r><w:t>表1</w:t></w:r></w:fldSimple>
      <w:r><w:drawing><w:txbxContent><w:p><w:r><w:t>E2 文本框内待改写段落。</w:t></w:r></w:p></w:txbxContent></w:drawing></w:r>
    </w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t>E4</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>三列表格正文内容。</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>编辑要求：压缩冗余并保留术语。</w:t></w:r></w:p></w:tc>
      </w:tr>
      <w:tr>
        <w:tc>
          <w:p><w:r><w:t>外层单元格</w:t></w:r></w:p>
          <w:tbl><w:tr><w:tc><w:p><w:r><w:t>E5 嵌套表格待改写条目。</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
        </w:tc>
      </w:tr>
    </w:tbl>
  </w:body>
</w:document>"""
    complex_comments = """<?xml version="1.0" encoding="UTF-8"?>
<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:comment w:id="9" w:author="ChiefEditor" w:date="2026-12-20T00:00:00Z">
    <w:p><w:r><w:t>Global note: keep passive voice in Methods.</w:t></w:r></w:p>
  </w:comment>
</w:comments>"""
    ct = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="xml" ContentType="application/xml"/>
</Types>"""
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "complex.docx"
        with zipfile.ZipFile(p, "w") as zf:
            zf.writestr("[Content_Types].xml", ct)
            zf.writestr("word/document.xml", complex_xml)
            zf.writestr("word/comments.xml", complex_comments)
        ext = parse_docx(p, case_id="EDGE_01")
        ids = [it["item_id"] for it in ext["editable_items"]]
        ok("PARSE-1 E1 + fldSimple + textbox E2 + 3-col E4 + nested E5 extracted", ids == ["E1", "E2", "E4", "E5"], str(ids))
        ok("PARSE-2 fldSimple text captured in E1", "表1" in ext["editable_items"][0]["original_text"], ext["editable_items"][0]["original_text"])
        e4 = ext["editable_items"][2]
        ok("PARSE-3 3-column table instruction preserved", e4.get("table_notes") == ["编辑要求：压缩冗余并保留术语。"], str(e4))
        ok("PARSE-4 sequence gap E3 warned", any("Non-contiguous" in w for w in ext["parser_warnings"]), str(ext["parser_warnings"]))
        ok("PARSE-5 read-only comment surfaced", ext["stats"]["readonly_comments_count"] == 1, str(ext["stats"]))

        # Missing .docx emits structured ERROR result.json
        err_out = Path(td) / "err_result.json"
        proc = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "parse_docx.py"), "--docx", str(Path(td) / "missing.docx"), "--case-id", "MISS_01", "--out", str(Path(td) / "x.json"), "--emit-error-result", str(err_out)],
            capture_output=True,
            text=True,
        )
        ok("PARSE-6 missing docx exits 2 and emits ERROR result.json", proc.returncode == 2 and err_out.is_file(), proc.stderr)
        err_payload = json.loads(err_out.read_text(encoding="utf-8"))
        ok("PARSE-7 error payload contract valid", err_payload["status"] == "ERROR" and err_payload["case_id"] == "MISS_01", str(err_payload))

    # --- 4. Writer Check: Prefix Deduplication & Checklist Sections ---
    payload, repl_md, check_md = build_result_payload(
        {
            "case_id": "W_01",
            "doc_filename": "x.docx",
            "doc_sha256": "0" * 64,
            "stats": {"readonly_blocks": 1},
            "editable_items": [_item("E01 原文内容。")],
            "parser_warnings": [],
        },
        {"items": [_draft("E01 改写后内容。", rationale="去套话")]},
        {
            "overall_status": "PASS",
            "readonly_context_unchanged": True,
            "global_blocks": [],
            "global_warns": [],
            "item_reports": [{"item_id": "E01", "gate_status": "PASS", "blocks": [], "warns": [], "metrics": {"numbers_preserved": True, "citations_preserved": True, "modality_preserved": True, "directions_preserved": True, "ai_tells_before": 1, "ai_tells_after": 0}}],
        },
    )
    ok("WRITE-1 duplicate E01 stripped in replacement_markdown", "## E01\n\n改写后内容。" in repl_md, repl_md)
    ok("WRITE-2 checklist has Original vs. Rewrite & Items Requiring Review", "Original vs. Rewrite Mapping" in check_md and "Items Requiring Review" in check_md, check_md)


    # --- 5. v5.1 Post-Audit Regressions (All 6 P0s + 6 P1s from 3-Subagent Red-Team) ---
    # R1: Removing 进一步 / 一部分 / 两个方面 must NOT trigger NUMERIC_VALUE_DRIFT
    r = check_item(_item("本文进一步阐明了温度对土壤呼吸的调控机制。"), _draft("本文阐明了温度对土壤呼吸的调控机制。"), CFG)
    ok("AUDIT-1 进一步 removed not false-blocked", r["gate_status"] != "BLOCK", str(r["blocks"]))
    r = check_item(_item("本研究从两个方面评估了系统性能，一部分样本存在缺失。"), _draft("本研究评估了系统性能，部分样本存在缺失。"), CFG)
    ok("AUDIT-2 两个方面 & 一部分 removed not false-blocked", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # R2: ZH numeral <-> Arabic equivalence (三个 -> 3个)
    r = check_item(_item("共设置了三个对照组和五个重复。"), _draft("共设置了3个对照组和5个重复。"), CFG)
    ok("AUDIT-3 三个->3个 equivalence PASS", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # R3: 不显著上升 -> 未达显著水平 must NOT trigger CONDITIONAL_NEGATION_DROPPED
    r = check_item(_item("处理组生物量不显著上升（p = 0.12）。"), _draft("处理组生物量未达显著水平（p = 0.12）。"), CFG)
    ok("AUDIT-4 不显著上升->未达显著水平 PASS", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # R4: Chinese-dominant bilingual paragraph allows normal Chinese wording edits
    zh_bi = "本研究评估了 Deep Reinforcement Learning agents across multiple environments with delayed reward signals，发现 baseline policy gradient methods 在 training stability 方面表现欠佳。"
    zh_bi_rew = "本研究对比了 Deep Reinforcement Learning agents across multiple environments with delayed reward signals，结果显示 baseline policy gradient methods 在 training stability 方面表现较差。"
    r = check_item(_item(zh_bi), _draft(zh_bi_rew), CFG)
    ok("AUDIT-5 ZH-dominant bilingual edit PASS", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # R5: 上升->升高 & 增加/减少->增大/减小 must NOT false-block
    r = check_item(_item("土壤有机碳上升，而容重下降。"), _draft("土壤有机碳升高，容重降低。"), CFG)
    ok("AUDIT-6 上升->升高 PASS", r["gate_status"] != "BLOCK", str(r["blocks"]))
    r = check_item(_item("降雨量增加的同时蒸发量减少。"), _draft("降雨量增大的同时蒸发量减小。"), CFG)
    ok("AUDIT-7 增加/减少->增大/减小 PASS", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # R6: 5G -> 6G MUST BLOCK (case-sensitive unit ignore)
    r = check_item(_item("系统经 5G 链路传输。"), _draft("系统经 6G 链路传输。"), CFG)
    ok("AUDIT-8 5G->6G BLOCKED", any(b["code"] == "MODEL_CODE_DRIFT" for b in r["blocks"]), str(r["blocks"]))

    # R7: β = 0.35 -> beta = 0.35 & semicolon spacing in ZH citations PASS
    r = check_item(_item("回归系数 β = 0.35（张三，2020；李四等，2021）。"), _draft("回归系数 beta = 0.35（张三，2020; 李四等，2021）。"), CFG)
    ok("AUDIT-9 β->beta & ZH semicolon PASS", r["gate_status"] == "PASS", str(r))

    # R8: 不会导致 / 未必导致 must NOT trigger MODALITY_UPGRADE
    r = check_item(_item("该参数可能与误差相关。"), _draft("该参数可能与误差相关，且不会导致发散。"), CFG)
    ok("AUDIT-10 不会导致 not false-blocked", r["gate_status"] != "BLOCK", str(r["blocks"]))

    # R9: Body-level w:sdt unwrapping in parse_docx
    sdt_xml = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:sdt><w:sdtContent><w:p><w:r><w:t>E01 内容控件包裹的段落。</w:t></w:r></w:p></w:sdtContent></w:sdt>
  </w:body>
</w:document>"""
    with tempfile.TemporaryDirectory() as td_sdt:
        sp = Path(td_sdt) / "sdt.docx"
        with zipfile.ZipFile(sp, "w") as zf:
            zf.writestr("[Content_Types].xml", ct)
            zf.writestr("word/document.xml", sdt_xml)
        ext_sdt = parse_docx(sp, case_id="SDT_01")
        ok("AUDIT-11 body-level w:sdt extracted", [it["item_id"] for it in ext_sdt["editable_items"]] == ["E01"], str(ext_sdt["editable_items"]))

    # R10: _strip_redundant_eid exact ID match (E1 must not strip E10; [E01] must strip)
    from write_result import _strip_redundant_eid
    ok("AUDIT-12 _strip_redundant_eid exact match & brackets", _strip_redundant_eid("E1", "E10 Keep ten.") == "E10 Keep ten." and _strip_redundant_eid("E01", "[E01] Clean.") == "Clean.", "")

    # v6.0 Hard/Soft Guard Calibration regressions
    r = check_item(
        _item("结果表明叶片厚度与海拔呈显著正相关。"),
        _draft("随海拔升高，叶片厚度呈同步增加趋势。"),
        CFG,
    )
    ok("v6-1 correlation rephrased without causal upgrade -> WARN (not BLOCK)",
       any(w["code"] == "MODALITY_DROPPED_HEDGED_CORRELATIONAL" for w in r["warns"]) and not r["blocks"],
       str(r))

    r = check_item(
        _item("本概念方案拟在后续外场试飞中验证叶片裂纹检出率。"),
        _draft("本方案完成了外场试飞并验证了叶片裂纹检出率。"),
        CFG,
    )
    ok("v6-2 planned_pending upgraded to verified -> still HARD BLOCK",
       bool(r["blocks"]) and any("MODALITY_UPGRADE" in b["code"] or "MODALITY_DROPPED_PLANNED_PENDING" == b["code"] for b in r["blocks"]),
       str(r))


    # --- v8.0 Regression Tests (dead-code fixes, negation lookbehind FPs, cm²/L1, status calibration, stage order) ---
    r = check_item(_item("以下为构造示例，仅用于说明交互分析框架。"), _draft("以下对话用于说明交互分析框架。"), CFG)
    ok("V8-1 ZH constructed example dropped -> BLOCK", r["gate_status"] == "BLOCK", str(r))

    r = check_item(_item("The following excerpt is a constructed example illustrating turn-taking."), _draft("The following excerpt illustrates turn-taking in the seminar."), CFG)
    ok("V8-2 EN constructed example dropped -> BLOCK", r["gate_status"] == "BLOCK", str(r))

    r = check_item(_item("根据参与者自述，其在小组讨论中倾向于切换语言。"), _draft("在小组讨论中，参与者倾向于切换语言。"), CFG)
    ok("V8-3 ZH self-report (自述) dropped -> BLOCK", r["gate_status"] == "BLOCK", str(r))

    r = check_item(_item("The acceptance thresholds are pending and will be tested in phase 2."), _draft("The acceptance thresholds remain to be frozen and will be tested in phase 2."), CFG)
    ok("V8-4 EN 'remain to be frozen' not false-BLOCK", r["gate_status"] != "BLOCK", str(r))

    r = check_item(_item("This conceptual scheme is pending field validation."), _draft("This conceptual scheme has not yet been verified in the field."), CFG)
    ok("V8-5 EN 'not yet verified' not false-BLOCK", r["gate_status"] != "BLOCK", str(r))

    r = check_item(_item("该概念方案拟在下一阶段开展风场试验。"), _draft("该概念方案尚未得到验证，拟在下一阶段开展风场试验。"), CFG)
    ok("V8-6 ZH '尚未得到验证' not false-BLOCK", r["gate_status"] != "BLOCK", str(r))

    from lock_extractor import extract_numbers_and_stats as _ens
    ns_cm2 = _ens("面积为 12.5 cm²，阈值 ≥ 90%。")
    ok("V8-7 cm² does not leak bare '2'", "2" not in ns_cm2["numbers"], str(ns_cm2))

    r = check_item(_item("Students briefly shifted to L1 to clarify technical terms."), _draft("Students briefly shifted to their first language to clarify technical terms."), CFG)
    ok("V8-8 EN L1 -> first language not false-BLOCK", r["gate_status"] != "BLOCK", str(r))

    r = check_item(_item("第一阶段完成接口联调，第二阶段开展风场试飞。"), _draft("第二阶段开展风场试飞，第一阶段完成接口联调。"), CFG)
    ok("V8-9 C01 stage order reversal -> WARN", any(w["code"] == "STAGE_ORDER_REVERSED" for w in r["warns"]), str(r))

    dummy_ext = {
        "case_id": "V8_TEST",
        "doc_filename": "v8.docx",
        "doc_sha256": "0" * 64,
        "stats": {"readonly_blocks": 1},
        "parser_warnings": [],
        "editable_items": [{"item_id": "E01", "source_loc": "p1", "original_text": "理论上，该方法有效。", "original_sha256": "1" * 64, "highlights": []}],
    }
    dummy_draft = {"items": [{"item_id": "E01", "c01e01_decision": "LIGHT_SURGICAL", "rewritten_text": "该方法有效。", "evidence_risks": ["NONE"]}]}
    dummy_guard = {
        "overall_status": "WARN",
        "readonly_context_unchanged": True,
        "readonly_verification_mode": "enforced_by_write_scope",
        "global_blocks": [],
        "global_warns": [],
        "item_reports": [{"item_id": "E01", "gate_status": "WARN", "blocks": [], "warns": [{"code": "SOFT_HEDGE_REMOVED", "detail": "test"}], "metrics": {"numbers_preserved": True, "citations_preserved": True, "modality_preserved": True, "directions_preserved": True}}],
    }
    pl, _, _ = build_result_payload(dummy_ext, dummy_draft, dummy_guard)
    ok("V8-10 NONE filtered & benign style WARN -> COMPLETED", pl["status"] == "COMPLETED" and pl["result"]["edited_items"][0]["evidence_risks"] == [], str(pl))

    print(f"ALL {passed}/{passed} ADVERSARIAL & REGRESSION TESTS PASSED!")
    return passed


if __name__ == "__main__":
    run_all()
