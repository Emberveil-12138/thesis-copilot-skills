"""Automated unit tests covering all 7 deterministic scripts and 13 profile JSONs in thesis-copilot-skills."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm

REPO = Path(__file__).resolve().parent.parent
PY = sys.executable


def _run(script: str, args: list[str]) -> subprocess.CompletedProcess:
    cmd = [PY, str(REPO / script), *args]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert res.returncode == 0, f"Command failed: {cmd}\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}"
    return res


def _make_sample_docx(path: Path, bad_table_border: bool = False, bad_caption_seq: bool = False) -> Path:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.5)

    doc.add_heading("第 1 章 引言", level=1)
    doc.add_paragraph("2.1 未绑定样式的假标题")
    doc.add_paragraph("综上，本研究采用 Python 3.11 在 4 °C 条件下处理 19 d[1-2]。首先，清洗数据。其次，建立模型。最后，验证结果[3]。")
    doc.add_paragraph("图 1-1 试验设计示意图")
    if bad_caption_seq:
        doc.add_paragraph("图 1-3 跳号结果示意图")

    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "处理组"
    tbl.cell(0, 1).text = "均值"
    tbl.cell(1, 0).text = "CK"
    tbl.cell(1, 1).text = "12.4"
    if bad_table_border:
        tblPr = tbl._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        iv = OxmlElement("w:insideV")
        iv.set(qn("w:val"), "single")
        borders.append(iv)
        tblPr.append(borders)

    doc.add_paragraph("参考文献")
    doc.add_paragraph("[1] 张明. 样本预处理研究[J]. 测试学报, 2023, 10(1): 1-8.")
    doc.add_paragraph("[2] Li H. Multi-site modeling[J]. Applied Test, 2022, 5(2): 12-20.")
    doc.add_paragraph("[3] 王强. 统计验证方法[M]. 北京: 科学出版社, 2021.")
    doc.save(str(path))
    return path


def test_extract_template_and_audit_docx(tmp_path: Path) -> None:
    docx_p = _make_sample_docx(tmp_path / "draft.docx", bad_table_border=True)
    spec_p = tmp_path / "spec.json"
    audit_p = tmp_path / "audit.json"

    _run("skills/thesis-template-kit/scripts/extract_template.py", [str(docx_p), "-o", str(spec_p)])
    spec = json.loads(spec_p.read_text(encoding="utf-8"))
    assert spec["meta"]["template_archetype"].startswith("docx_")
    assert spec["meta"]["source_file"] == "<redacted>.docx"

    _run("skills/thesis-template-kit/scripts/audit_docx.py", [str(docx_p), "--spec", str(spec_p), "-o", str(audit_p)])
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    issue_ids = {i["id"] for i in audit["issues"]}
    assert "FMT-HEADING-STYLE" in issue_ids
    assert "FMT-TABLE-3LINE" in issue_ids
    assert audit["status"] == "NEEDS_FIX"


def test_audit_docx_caption_continuity_and_contract(tmp_path: Path) -> None:
    docx_p = _make_sample_docx(tmp_path / "draft_gap.docx", bad_table_border=False, bad_caption_seq=True)
    audit_p = tmp_path / "audit_gap.json"

    _run("skills/thesis-template-kit/scripts/audit_docx.py", [str(docx_p), "-o", str(audit_p)])
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    issue_ids = {i["id"] for i in audit["issues"]}
    assert "FMT-CAPTION-SEQ-FIG" in issue_ids
    for issue in audit["issues"]:
        assert "expected" in issue and "actual" in issue and "auto_fixable" in issue


def test_preprocess_typography_protects_headings_and_si(tmp_path: Path) -> None:
    md_in = REPO / "examples/01_quick_demo/sample_draft.md"
    md_out = tmp_path / "cleaned.md"
    rep_out = tmp_path / "l1.json"

    _run("skills/academic-style-calibrator/scripts/preprocess_typography.py", [str(md_in), "-o", str(md_out), "--report", str(rep_out)])
    cleaned = md_out.read_text(encoding="utf-8")
    assert "### 2.1 试验设计与数据处理" in cleaned
    assert "4 °C" in cleaned
    assert "19 d" in cleaned
    assert "图 2-1" in cleaned


def test_detect_academic_ai_docx_and_cross_sentence_skeleton(tmp_path: Path) -> None:
    docx_p = _make_sample_docx(tmp_path / "draft.docx")
    out_p = tmp_path / "ai_audit.json"
    baseline_p = REPO / "profiles/exemplars/lzu_bio_grassland_ecology.style_profile.json"

    _run("skills/academic-style-calibrator/scripts/detect_academic_ai.py", [str(docx_p), "--baseline", str(baseline_p), "-o", str(out_p)])
    data = json.loads(out_p.read_text(encoding="utf-8"))
    assert data["meta"]["cjk_chars"] > 30
    assert data["rules"]["正文序数骨架复刻"]["count"] >= 1
    assert data["l2_semicolon_gate"]["ceiling_per_1k"] > 2.0


def test_detect_academic_ai_l3_placeholder_gate_and_scores_schema(tmp_path: Path) -> None:
    md_p = tmp_path / "placeholder.md"
    md_p.write_text(
        "田间重复试验共设置三个处理组，其中土壤含水量测定精度为[待作者补充：请填写仪器精度]。\n",
        encoding="utf-8",
    )
    scores_p = tmp_path / "scores.json"
    scores_p.write_text(
        json.dumps(
            {
                "overall_suspect_pct": 16.0,
                "ai_feature_pct": 0.0,
                "segments": [
                    {"id": "p1", "score": 0.25, "is_core_body": True},
                    {"id": "p2", "score": 0.61, "is_core_body": False},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    out_p = tmp_path / "placeholder_audit.json"
    _run("skills/academic-style-calibrator/scripts/detect_academic_ai.py", [str(md_p), "--scores", str(scores_p), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    assert rep["l3_placeholder_gate"]["count"] == 1
    assert rep["l3_placeholder_gate"]["status"].startswith("ACTION_REQUIRED")
    assert rep["l5_l6_zone_and_stop_gate"]["auto_stop_reached"] is True
    assert "p1" in rep["l5_l6_zone_and_stop_gate"]["green_zone_frozen_lt_0_45"]
    assert "p2" in rep["l5_l6_zone_and_stop_gate"]["surgical_edit_ge_0_50"]


def test_precheck_integrity_neutral_and_range_cites(tmp_path: Path) -> None:
    md_p = tmp_path / "material.md"
    md_p.write_text("本研究对纳米材料进行了XRD表征[1-3]，并分析了结果[4]。图 1-1 显示了谱图。", encoding="utf-8")
    out_neutral = tmp_path / "neutral.json"
    out_agri = tmp_path / "agri.json"

    _run("skills/thesis-multi-review/scripts/precheck_integrity.py", [str(md_p), "-o", str(out_neutral)])
    r1 = json.loads(out_neutral.read_text(encoding="utf-8"))
    ids1 = {i["id"] for i in r1["issues"]}
    assert "PRE-REF-01" not in ids1
    assert "PRE-TERM-表征" not in ids1

    _run("skills/thesis-multi-review/scripts/precheck_integrity.py", [str(md_p), "--forbidden-terms", "表征,转录本", "-o", str(out_agri)])
    r2 = json.loads(out_agri.read_text(encoding="utf-8"))
    ids2 = {i["id"] for i in r2["issues"]}
    assert "PRE-TERM-表征" in ids2


def test_verify_references_bidirectional_and_gbt(tmp_path: Path) -> None:
    md_p = tmp_path / "refs.md"
    md_p.write_text(
        "已有研究[1-2]表明该方法有效，另有研究[4]指出局限。\n\n"
        "## 参考文献\n"
        "[1] 张明. 样本预处理研究[J]. 测试学报, 2023, 10(1): 1-8.\n"
        "[2] Li H. Multi-site modeling[J]. Applied Test, 2022, 5(2): 12-20.\n"
        "[3] 未被正文引用的文献. 某期刊, 无年份.\n",
        encoding="utf-8",
    )
    out_p = tmp_path / "ref_audit.json"
    _run("skills/thesis-multi-review/scripts/verify_references.py", [str(md_p), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    assert rep["bidirectional_closure"]["cited_but_missing_in_bib"] == [4]
    assert rep["bidirectional_closure"]["listed_but_uncited_in_body"] == [3]
    assert rep["gbt7714_audit"]["missing_year_indices"] == [3]
    assert 1 not in rep["gbt7714_audit"]["missing_year_indices"]
    assert 2 not in rep["gbt7714_audit"]["missing_year_indices"]
    assert rep["status"] == "NEEDS_FIX"


def test_profile_exemplars_on_markdown(tmp_path: Path) -> None:
    md_p = tmp_path / "ex.md"
    md_p.write_text(
        "第1章 绪论\n\n" + ("本研究通过多点长期观测分析了区域气候变化对生态系统的影响[1]。" * 40) + "\n\n参考文献\n[1] 测试文献.\n",
        encoding="utf-8",
    )
    out_p = tmp_path / "prof.json"
    _run("skills/academic-style-calibrator/scripts/profile_exemplars.py", [str(md_p), "--discipline", "测试学科", "-o", str(out_p)])
    prof = json.loads(out_p.read_text(encoding="utf-8"))
    assert prof["schema_version"] == "2.0.0"
    assert prof["meta"]["exemplar_count"] == 1
    assert prof["meta"]["total_cjk_chars"] > 500


def test_all_13_profiles_json_schema_integrity(tmp_path: Path) -> None:
    _ = tmp_path
    spec_files = sorted((REPO / "profiles").glob("*.style_spec.json"))
    exemplar_files = sorted((REPO / "profiles/exemplars").glob("*.style_profile.json"))
    assert len(spec_files) == 4, f"Expected 4 style_spec JSONs, found {len(spec_files)}"
    assert len(exemplar_files) == 9, f"Expected 9 exemplar JSONs, found {len(exemplar_files)}"

    for sf in spec_files:
        data = json.loads(sf.read_text(encoding="utf-8"))
        assert "schema_version" in data and "meta" in data, f"Missing core keys in {sf.name}"

    for ef in exemplar_files:
        data = json.loads(ef.read_text(encoding="utf-8"))
        assert "schema_version" in data and "meta" in data and "quantitative_baseline" in data, f"Missing core keys in {ef.name}"
        assert data["meta"]["total_cjk_chars"] > 0
        assert data["quantitative_baseline"]["sentence_len_mean"] > 0


def test_register_guard_r1_and_clause_variance(tmp_path: Path) -> None:
    bad_md = tmp_path / "colloquial.md"
    bad_md.write_text(
        "本文瞄准边缘端检测难题，重点啃两块硬骨头：算力根本跑不动，浅层细节丢得太快。\n"
        "早期走过弯路，后来干脆砍掉冗余分支，在开发板上稳在74.6 FPS，可以满足实时在线检测要求。\n",
        encoding="utf-8",
    )
    out_p = tmp_path / "r1_audit.json"
    _run("skills/academic-style-calibrator/scripts/detect_academic_ai.py", [str(bad_md), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    assert rep["r1_academic_register_gate"].startswith("FAIL")
    assert rep["rules"]["口语化与网文味破戒(R1-语域红线)"]["count"] >= 4
    assert rep["rules"]["摘要套话起手与二元总分壳(A10)"]["count"] >= 1


def test_v12_round4_goodhart_overfitting_caught(tmp_path: Path) -> None:
    md_p = tmp_path / "round4_overfit.md"
    md_p.write_text(
        "高空无人机航拍图像中的小目标检测受限于像素占比低与遮挡问题，如何在严格约束参数量的条件下保留浅层细节是亟需解决的核心问题。\n\n"
        "本文从下采样结构切入，主要改进包括：引入多尺度特征融合模块（MSFFM），有效增强细节保留；采用轻量化注意力机制（LAM），大幅降低参数规模；替换下采样卷积为空间重组单元（SRU），保留浅层边界响应。\n",
        encoding="utf-8",
    )
    out_p = tmp_path / "round4_audit.json"
    _run("skills/academic-style-calibrator/scripts/detect_academic_ai.py", [str(md_p), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    assert rep["l2_semicolon_gate"]["status"].startswith("FAIL")
    assert rep["l2_semicolon_gate"]["same_sentence_colon_semicolon_count"] >= 1
    assert rep["b6_rhythm_and_clause_variance"]["status"].startswith("WARN")
    assert rep["d_tier_discourse_gate"]["d1_acronym_stacking"]["triggered"] is True
    assert rep["d_tier_discourse_gate"]["d2_trailing_benefit_symmetry"]["triggered"] is True


def test_v12_scorecard_ending_and_a11_a13(tmp_path: Path) -> None:
    md_p = tmp_path / "scorecard.md"
    md_p.write_text(
        "本文在保持精度的同时大幅降低计算量，有效提升检测速度并充分保留浅层特征。\n\n"
        "实验结果表明，所提模型在VisDrone数据集上取得了优异性能，mAP@0.5提升3.2%。"
        "消融实验表明参数量降低41.5%，在Jetson边缘设备上达到74.6 FPS。"
        "所提方法兼具高精度与轻量化特性，满足实时检测部署需求，为边缘视觉监测提供了可行方案。\n",
        encoding="utf-8",
    )
    out_p = tmp_path / "scorecard_audit.json"
    _run("skills/academic-style-calibrator/scripts/detect_academic_ai.py", [str(md_p), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    assert rep["d_tier_discourse_gate"]["d3_benchmark_scorecard_ending"]["triggered"] is True
    assert rep["rules"]["对称双效与平衡修辞壳(A11)"]["count"] >= 1
    assert rep["rules"]["价值升华与部署套话尾句(A13)"]["count"] >= 1
    assert rep["rules"]["高频AI修饰副词与抽象动词聚集(B7)"]["count"] >= 2


def test_v12_mixed_case_acronym_whitelist(tmp_path: Path) -> None:
    md_p = tmp_path / "acronyms.md"
    md_p.write_text(
        "测试指标包括平均精度（mAP@0.5）、交并比（IoU）、平均交并比（mIoU）、荧光定量（qRT-PCR）、计算量（GFLOPs）、基准模型（YOLOv8）以及酸碱度（pH），但传统做法（即手工设计多级滤波器组合的流程）计算耗时较长。\n",
        encoding="utf-8",
    )
    out_p = tmp_path / "acronyms_audit.json"
    _run("skills/academic-style-calibrator/scripts/detect_academic_ai.py", [str(md_p), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    assert rep["l1_typography_signals"]["non_citation_explanatory_parens"] == 1


def test_v12_clean_formal_lzu_prose_passes_all_gates(tmp_path: Path) -> None:
    md_p = tmp_path / "clean_lzu.md"
    md_p.write_text(
        "无人机航拍图像中小于16×16像素的地面小目标占比偏高，常规YOLOv8n在五次下采样后容易丢失浅层细节。"
        "前期预实验中，直接增设P2检测头虽使小目标召回回升，但颈部计算量随之明显增加。\n\n"
        "本文剪除了YOLOv8n的P5深层分支，将通道预算集中到P2高分辨率层。四检测头并行带来的显存冗余由此消除。"
        "测试数据表明，改进模型在VisDrone2019上的mAP50由32.4%升至38.7%，参数量降至2.18M。强运动模糊片段中密集人群仍有漏检。\n",
        encoding="utf-8",
    )
    out_p = tmp_path / "clean_audit.json"
    _run("skills/academic-style-calibrator/scripts/detect_academic_ai.py", [str(md_p), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    assert rep["r1_academic_register_gate"] == "PASS"
    assert rep["l2_semicolon_gate"]["status"] == "PASS"
    assert rep["l3_placeholder_gate"]["status"].startswith("PASS")
    assert rep["b6_rhythm_and_clause_variance"]["status"] == "PASS"
    assert rep["d_tier_discourse_gate"]["status"] == "PASS"
    assert rep["rules"]["对称双效与平衡修辞壳(A11)"]["count"] == 0
    assert rep["rules"]["价值升华与部署套话尾句(A13)"]["count"] == 0
    assert "g1_ttr_650" in rep["g_tier_green_zone_metrics"]



def test_verify_references_edge_cases_author_year_array_zero_and_fullwidth_comma(tmp_path: Path) -> None:
    # 1) Author-year draft must not silently return PASS
    ay_md = tmp_path / "author_year.md"
    ay_md.write_text(
        "已有研究（张三，2023）与（Smith et al., 2022）讨论了该现象。\n\n"
        "## 参考文献\n"
        "张三. 生态学研究进展[J]. 生态学报, 2023, 43(1): 1-9.\n",
        encoding="utf-8",
    )
    ay_out = tmp_path / "ay_audit.json"
    _run("skills/thesis-multi-review/scripts/verify_references.py", [str(ay_md), "-o", str(ay_out)])
    ay_rep = json.loads(ay_out.read_text(encoding="utf-8"))
    assert ay_rep["status"] == "MANUAL_CHECK_NEEDED"
    assert any(i["id"] == "REF-STYLE-NON-NUMERIC" for i in ay_rep["issues"])

    # 2) Fullwidth comma [1，2] parsed & array index a[0] ignored
    fw_md = tmp_path / "fullwidth.md"
    fw_md.write_text(
        "数组首元素记为 a[0]，实验依据见前人工作[1，2]。\n\n"
        "## 参考文献\n"
        "[1] 张明. 样本预处理研究[J]. 测试学报, 2023, 10(1): 1-8.\n"
        "[2] Li H. Multi-site modeling[J]. Applied Test, 2022, 5(2): 12-20.\n",
        encoding="utf-8",
    )
    fw_out = tmp_path / "fw_audit.json"
    _run("skills/thesis-multi-review/scripts/verify_references.py", [str(fw_md), "-o", str(fw_out)])
    fw_rep = json.loads(fw_out.read_text(encoding="utf-8"))
    assert fw_rep["status"] == "PASS"
    assert fw_rep["meta"]["in_text_unique_citations"] == 2
    assert fw_rep["bidirectional_closure"]["cited_but_missing_in_bib"] == []


def test_audit_docx_arabic_fake_heading_and_prose_figure_no_false_positive(tmp_path: Path) -> None:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.5)
    doc.add_paragraph("第1章 绪论")
    doc.add_paragraph("图 1-1 显示了不同处理组在干旱胁迫下的叶绿素含量变化趋势，整体呈先升后降特征。")
    doc.add_paragraph("图 1-1 叶绿素含量变化示意图")
    p_in = tmp_path / "arabic_prose.docx"
    doc.save(str(p_in))

    out_p = tmp_path / "audit_arabic.json"
    _run("skills/thesis-template-kit/scripts/audit_docx.py", [str(p_in), "-o", str(out_p)])
    rep = json.loads(out_p.read_text(encoding="utf-8"))
    issue_ids = {i["id"] for i in rep["issues"]}
    assert "FMT-HEADING-STYLE" in issue_ids
    assert "FMT-CAPTION-SEQ-FIG" not in issue_ids
    assert rep["meta"]["figure_captions"] == 1


def test_extract_template_minimal_docx_and_usepackage_geometry(tmp_path: Path) -> None:
    # 1) Minimal docx with header/footer margin attrs stripped should not crash
    doc = Document()
    pgMar = doc.sections[0]._sectPr.find(qn("w:pgMar"))
    if pgMar is not None:
        for attr in ("w:header", "w:footer"):
            if qn(attr) in pgMar.attrib:
                del pgMar.attrib[qn(attr)]
    doc.add_paragraph("正文测试")
    min_docx = tmp_path / "minimal.docx"
    doc.save(str(min_docx))
    spec_docx = tmp_path / "spec_docx.json"
    _run("skills/thesis-template-kit/scripts/extract_template.py", [str(min_docx), "-o", str(spec_docx)])
    d_spec = json.loads(spec_docx.read_text(encoding="utf-8"))
    assert d_spec["page_setup_by_section"][0]["header_distance_cm"] is None

    # 2) LaTeX \usepackage[...]{geometry} parsed cleanly
    tex_p = tmp_path / "demo.tex"
    tex_p.write_text(
        "\\documentclass[a4paper]{article}\n"
        "\\usepackage[top=2.5cm,bottom=2.5cm,left=3.0cm,right=2.5cm]{geometry}\n",
        encoding="utf-8",
    )
    spec_tex = tmp_path / "spec_tex.json"
    _run("skills/thesis-template-kit/scripts/extract_template.py", [str(tex_p), "-o", str(spec_tex)])
    t_spec = json.loads(spec_tex.read_text(encoding="utf-8"))
    assert t_spec["latex_directives"]["geometry_parsed"]["top"] == "2.5cm"


if __name__ == "__main__":
    try:
        import pytest  # type: ignore

        raise SystemExit(pytest.main(["-q", __file__]))
    except ImportError:
        test_funcs = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
        passed = 0
        for fn in test_funcs:
            with tempfile.TemporaryDirectory() as td:
                fn(Path(td))
            print(f"PASS: {fn.__name__}")
            passed += 1
        print(f"\nAll {passed}/{len(test_funcs)} tests passed (standalone runner).")
