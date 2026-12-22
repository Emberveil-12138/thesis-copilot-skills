#!/usr/bin/env python3
"""Zero-dependency end-to-end smoke test for academic-fidelity-rewrite Skill.
Dynamically builds minimal in-memory .docx fixtures in a temporary directory,
verifies XML parsing (highlights, revisions, comments, read-only hashes),
bilingual 5-lock fidelity blocking, and atomic result.json contract output,
then cleans up all temporary binary files.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fidelity_guard import run_guard
from parse_docx import parse_docx
from write_result import atomic_write_json, build_result_payload

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

COMMENTS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:comment w:id="0" w:author="Editor" w:date="2026-12-20T00:00:00Z">
    <w:p><w:r><w:t>Keep pending acceptance status unchanged.</w:t></w:r></w:p>
  </w:comment>
</w:comments>"""

DOC_XML = """<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>Read-only header paragraph that must never be modified.</w:t></w:r></w:p>
    <w:p>
      <w:commentRangeStart w:id="0"/>
      <w:r><w:t>E01 </w:t></w:r>
      <w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>本方案拟在下一阶段开展</w:t></w:r>
      <w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>风电叶片检测验证，验收阈值待冻结（误差≤2.5 mm）。</w:t></w:r>
      <w:commentRangeEnd w:id="0"/>
    </w:p>
    <w:p>
      <w:r><w:t>E02 </w:t></w:r>
      <w:r><w:rPr><w:shd w:val="clear" w:fill="FFF2CC"/></w:rPr><w:t>综上所述，叶面积随海拔上升而显著下降（p &lt; 0.05），但种子质量为例外，与零模型无显著差异[1-2]。</w:t></w:r>
      <w:del w:author="Author"><w:r><w:delText>旧删改词</w:delText></w:r></w:del>
    </w:p>
    <w:p>
      <w:r><w:t>E03 </w:t></w:r>
      <w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>It is worth noting that this proposed illustrative example suggests that self-reported code-switching may differ from classroom interaction sequence (Smith et al., 2023).</w:t></w:r>
    </w:p>
    <w:p><w:r><w:t>Read-only closing paragraph untouched.</w:t></w:r></w:p>
  </w:body>
</w:document>"""


def make_test_docx(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES)
        zf.writestr("_rels/.rels", RELS)
        zf.writestr("word/document.xml", DOC_XML)
        zf.writestr("word/comments.xml", COMMENTS_XML)


def run_tests() -> None:
    config = json.loads((ROOT / "config" / "default_config.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        docx_p = tdp / "synthetic_case.docx"
        make_test_docx(docx_p)

        # 1. Parse test
        extracted = parse_docx(docx_p, case_id="SMOKE_01")
        assert extracted["stats"]["editable_items"] == 3, extracted["stats"]
        assert extracted["stats"]["readonly_blocks"] == 2, extracted["stats"]
        assert extracted["stats"]["highlight_spans"] == 3, extracted["stats"]
        e01 = extracted["editable_items"][0]
        assert len(e01["highlights"]) == 1, e01["highlights"]
        assert "拟在下一阶段开展风电叶片检测验证" in e01["highlights"][0]["text"]
        assert len(e01["comments"]) == 1
        e02 = extracted["editable_items"][1]
        assert "旧删改词" not in e02["original_text"]
        print("[PASS] Test 1: .docx XML parsing (E0X, merged highlights, w:shd, comments, w:del exclusion, readonly hashes)")

        # 2. Clean faithful rewrite -> PASS
        good_draft = {
            "items": [
                {
                    "item_id": "E01",
                    "c01e01_decision": "NO_EDIT_KEEP",
                    "keep_rationale": "Original directly states pending validation stage and to-be-frozen threshold without AI fluff.",
                    "rewritten_text": e01["original_text"],
                },
                {
                    "item_id": "E02",
                    "c01e01_decision": "LIGHT_SURGICAL",
                    "rationale": "Removed hollow opener '综上所述' while keeping direction, seed-mass exception, null model, and citations.",
                    "rewritten_text": "叶面积随海拔上升而显著下降（p < 0.05），但种子质量为例外，与零模型无显著差异[1, 2]。",
                },
                {
                    "item_id": "E03",
                    "c01e01_decision": "LIGHT_SURGICAL",
                    "rationale": "Removed 'It is worth noting that' while preserving proposed/illustrative status, self-report vs interaction sequence, and citation.",
                    "rewritten_text": "This proposed illustrative example suggests that self-reported code-switching may differ from classroom interaction sequence (Smith et al., 2023).",
                },
            ]
        }
        rep_good = run_guard(extracted, good_draft, config)
        assert rep_good["overall_status"] == "PASS", json.dumps(rep_good, ensure_ascii=False, indent=2)
        print("[PASS] Test 2: Clean bilingual faithful rewrite + NO_EDIT_KEEP passed all 5 locks")

        # 3. Adversarial fatal errors -> MUST BLOCK
        bad_draft = {
            "items": [
                {
                    "item_id": "E01",
                    "c01e01_decision": "RESTRUCTURE",
                    "rewritten_text": "本方案已完成风电叶片检测验证，验收阈值已验证（误差≤2.0 mm）。",
                },
                {
                    "item_id": "E02",
                    "c01e01_decision": "RESTRUCTURE",
                    "rewritten_text": "叶面积随海拔上升而上升（p < 0.05）。",
                },
                {
                    "item_id": "E03",
                    "c01e01_decision": "RESTRUCTURE",
                    "rewritten_text": "这个案例 confirmed empirical finding of code-switching.",
                },
            ],
            "readonly_echo": [
                {"block_id": "R001", "text": "TAMPERED read-only header!"},
                {"block_id": "R002", "text": "Read-only closing paragraph untouched."},
            ],
        }
        rep_bad = run_guard(extracted, bad_draft, config)
        assert rep_bad["overall_status"] == "BLOCK"
        assert rep_bad["summary"]["block_items"] == 3
        assert not rep_bad["readonly_context_unchanged"]
        e01_codes = {b["code"] for b in rep_bad["item_reports"][0]["blocks"]}
        e02_codes = {b["code"] for b in rep_bad["item_reports"][1]["blocks"]}
        e03_codes = {b["code"] for b in rep_bad["item_reports"][2]["blocks"]}
        assert "NUMERIC_VALUE_DRIFT" in e01_codes
        assert "MODALITY_UPGRADE_PLANNED_PENDING" in e01_codes
        assert "CRITICAL_EXCEPTION_OR_BOUNDARY_DROPPED" in e02_codes
        assert "NUMERIC_CITATION_DRIFT" in e02_codes
        assert "LANGUAGE_LEAK_ZH_IN_EN" in e03_codes
        assert "AUTHOR_YEAR_CITATION_DRIFT" in e03_codes
        print("[PASS] Test 3: Adversarial fatal errors (status upgrade, number drift, exception/null-model drop, EN->ZH leak, citation drop, readonly tamper) all BLOCKED")

        # 4. Atomic contract writer
        out_json = tdp / "result.json"
        payload, repl_md, check_md = build_result_payload(extracted, good_draft, rep_good)
        atomic_write_json(out_json, payload)
        loaded = json.loads(out_json.read_text(encoding="utf-8"))
        assert loaded["case_id"] == "SMOKE_01"
        assert loaded["status"] in ("COMPLETED", "PARTIAL")
        assert len(loaded["result"]["edited_items"]) == 3
        assert "## E01\n\nE01 " not in repl_md, "Duplicate E01 prefix in replacement_markdown"
        assert "Original vs. Rewrite Mapping" in check_md
        assert "Items Requiring Review" in check_md
        print("[PASS] Test 4: Atomic result.json contract & checklist validation passed")

    # 5. Strict binary-free & UTF-8 submission pack gate (NO __pycache__ exclusion!)
    ALLOWED_EXT = {".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".csv", ".tex", ".py", ".sh", ".js", ".html", ".css", ".svg", ""}
    all_files = [p for p in ROOT.rglob("*") if p.is_file()]
    assert len(all_files) <= 50, f"Too many files: {len(all_files)}"
    total_bytes = 0
    for f in all_files:
        assert "__pycache__" not in f.parts, f"__pycache__ artifact found (0-score risk): {f}"
        assert f.suffix.lower() in ALLOWED_EXT, f"Disallowed file type: {f}"
        sz = f.stat().st_size
        assert sz <= 500 * 1024, f"File > 500KB: {f}"
        f.read_text(encoding="utf-8")
        total_bytes += sz
    assert total_bytes <= 2 * 1024 * 1024, f"Total size > 2MB: {total_bytes}"
    # DSH compaction-tool-result-pruner safety gate (thresholdChars = 8192)
    for md_rel in ["SKILL.md"] + [str(p.relative_to(ROOT)) for p in sorted((ROOT / "references").glob("*.md"))]:
        md_chars = len((ROOT / md_rel).read_text(encoding="utf-8"))
        assert md_chars <= 6800, f"DSH pruner risk: {md_rel} has {md_chars} chars (>6800 safety ceiling)"
    print(f"[PASS] Test 5: Harbor strict pure-text & DSH <=6800-char pruner gate passed ({len(all_files)} UTF-8 text files, {total_bytes / 1024:.1f} KB, 0 binaries, 0 __pycache__)")

    # 6. Official input.json relative path + SHA-256 + common/ resolution (launched with -B)
    with tempfile.TemporaryDirectory() as td6:
        r6 = Path(td6)
        common_dir = r6 / "resources" / "common"
        case_dir = r6 / "resources" / "cases" / "C01"
        mat_dir = case_dir / "materials"
        common_dir.mkdir(parents=True)
        mat_dir.mkdir(parents=True)

        (common_dir / "task-instruction.txt").write_text("官方共用任务说明测试文本", encoding="utf-8")
        (common_dir / "output-requirements.md").write_text("统一外层字段：case_id、result、evidence、status、uncertainties。", encoding="utf-8")

        docx_p = mat_dir / "C01_固定案例.docx"
        make_test_docx(docx_p)
        sha = hashlib.sha256(docx_p.read_bytes()).hexdigest()

        inp_p = case_dir / "input.json"
        inp_p.write_text(
            json.dumps(
                {
                    "case_id": "C01",
                    "difficulty": "基础",
                    "material": {
                        "filename": "C01_固定案例.docx",
                        "path": "materials/C01_固定案例.docx",
                        "sha256": sha,
                        "format": "docx",
                    },
                    "common_task": "../../common/task-instruction.txt",
                    "common_output": "../../common/output-requirements.md",
                    "instruction": "路径相对于本 input.json；读取 Word 正文、表格及原生批注。",
                    "case_specific_instruction": "E01 若原句已清楚，可保留并说明理由，或作有实际改善的等义轻改。",
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        out_p = r6 / "extracted_c01.json"
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "parse_docx.py"), "--input-json", str(inp_p), "--out", str(out_p)],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(out_p.read_text(encoding="utf-8"))
        assert data["case_id"] == "C01"
        assert data["sha256_verified"] is True
        assert data["instructions"]["difficulty"] == "基础"
        assert "E01 若原句已清楚" in data["instructions"]["case_specific_instruction"]
        assert "官方共用任务说明" in data["instructions"]["common_task_text"]
        assert "uncertainties" in data["instructions"]["common_output_text"]
        assert data["stats"]["editable_items"] == 3
        print("[PASS] Test 6: Official input.json relative material.path, SHA-256 verification, common/ docs & case_specific_instruction passed")

    # 7. DSH compaction-tool-result-pruner runtime gate (8-item .docx) & manifest sync check
    def _dsh_prune(s: str) -> str:
        if len(s) <= 8192:
            return s
        return s[:4096] + "\n\n[... tool result middle pruned ...]\n\n" + s[-1024:]

    with tempfile.TemporaryDirectory() as td7:
        r7 = Path(td7)
        docx8 = r7 / "eight_items.docx"
        # Build a realistic 8-item E01..E08 bilingual .docx with numbers, stats, citations, exceptions
        paras8 = []
        samples = [
            "E01 本概念方案拟采用3D激光雷达与红外热成像融合技术，目标裂纹检出率≥90%，相关指标尚待冻结与验证（Zhang et al., 2019）。",
            "E02 值得注意的是，在很大程度上，木质密度与最大树高随降水增加均呈明显上升趋势，而种子质量例外，在零模型检验中未显著偏离随机期望（p > 0.05）。",
            "E03 不仅如此，模型T3在风速超过12 m/s条件下的信噪比下降了8.5%，但该阈值仍为本阶段暂定目标值，拟在后续试飞中验证。",
            "E04 一方面，土壤有机碳含量随海拔升高显著增加（R² = 0.68, p < 0.01）；另一方面，全氮含量在3000 m以上趋于平稳（Li et al., 2021）。",
            "E05 Furthermore, it is important to note that the instructor's use of \"对，然后呢\" helps maintain interactional flow, highlighting the pivotal role of translanguaging (Li, 2018; Lin, 2015).",
            "E06 Not only do participants report feeling more confident in Mandarin, but this constructed example also illustrates a plausible bilingual sequence in this seminar context (Wang, 2020).",
            "E07 总体而言，上述三个试验区（A1、B2、C3）的冠层覆盖度均在65%–78%之间波动，且仅在干旱年份出现小幅回落，未观察到普遍性退化。",
            "E08 综上所述，通过开展系统性分析与多源数据融合，本研究为后续开展跨区域对比提供了基础参考，具体因果机制仍有待长期观测证实（Chen et al., 2022）。",
        ]
        for idx_s, s in enumerate(samples):
            esc = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            if idx_s == 1:
                # Add a real yellow highlight on E02 to verify highlight-first brief visibility
                paras8.append(
                    '<w:p><w:r><w:t>E02 </w:t></w:r>'
                    '<w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>值得注意的是，在很大程度上，</w:t></w:r>'
                    '<w:r><w:t>木质密度与最大树高随降水增加均呈明显上升趋势，而种子质量例外，在零模型检验中未显著偏离随机期望（p &gt; 0.05）。</w:t></w:r></w:p>'
                )
            else:
                paras8.append(f'<w:p><w:r><w:t>{esc}</w:t></w:r></w:p>')
        paras8.append('<w:p><w:r><w:t>未编号只读结论段：本段不可被修改。</w:t></w:r></w:p>')
        doc8_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body>' + "".join(paras8) + '</w:body></w:document>'
        )
        with zipfile.ZipFile(docx8, "w") as zf:
            zf.writestr("word/document.xml", doc8_xml)

        full_json = r7 / "extracted_case.json"
        brief_md = r7 / "extracted_brief.md"
        p_run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "parse_docx.py"),
             "--docx", str(docx8), "--case-id", "DSH_8ITEM",
             "--out", str(full_json), "--brief-out", str(brief_md)],
            capture_output=True, text=True, check=True,
        )
        assert len(p_run.stdout) <= 3000, f"parse_docx stdout > 3000 chars: {len(p_run.stdout)}"
        p_out = json.loads(p_run.stdout)
        assert p_out["item_count"] == 8, f"Expected 8 items, got {p_out['item_count']}"
        assert p_out["highlight_spans"] >= 1, "Expected >=1 yellow highlight span"

        brief_text = brief_md.read_text(encoding="utf-8")
        assert len(brief_text) <= 7200, f"extracted_brief.md > 7200 chars ({len(brief_text)}): DSH pruner risk!"
        pruned_brief = _dsh_prune(brief_text)
        for idx in range(1, 9):
            eid = f"E0{idx}"
            assert f"### {eid}" in pruned_brief, f"{eid} lost after DSH pruning!"
        assert "highlighted_targets" in pruned_brief and "值得注意的是，在很大程度上，" in pruned_brief, "Yellow highlight missing from brief!"
        assert "locked_anchors" in pruned_brief, "locked_anchors missing from brief!"

        # Test fidelity_guard compact JSON stdout <= 3000 chars even under multi-BLOCK
        bad8_draft = r7 / "bad8_draft.json"
        bad8_draft.write_text(
            json.dumps({
                "items": [
                    {
                        "item_id": f"E0{i}",
                        "c01e01_decision": "RESTRUCTURE",
                        "rewritten_text": "已验证该方案普遍成立并导致所有指标大幅提升。",
                    }
                    for i in range(1, 9)
                ]
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        rep8 = r7 / "guard_report8.json"
        g_run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "fidelity_guard.py"),
             "--extracted", str(full_json), "--draft", str(bad8_draft),
             "--config", str(ROOT / "config" / "default_config.json"),
             "--out", str(rep8)],
            capture_output=True, text=True,
        )
        assert g_run.returncode == 2, f"Expected BLOCK exit 2, got {g_run.returncode}"
        assert len(g_run.stdout) <= 3000, f"fidelity_guard stdout > 3000 chars: {len(g_run.stdout)}"
        g_out = json.loads(g_run.stdout)
        assert g_out["overall_status"] == "BLOCK"
        assert g_out["readonly_verification_mode"] == "enforced_by_write_scope"

        # Test write_result compact JSON stdout <= 1500 chars
        res8 = r7 / "result8.json"
        w_run = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "write_result.py"),
             "--extracted", str(full_json), "--final-draft", str(bad8_draft),
             "--guard-report", str(rep8), "--out-json", str(res8)],
            capture_output=True, text=True,
        )
        assert w_run.returncode == 2, f"Expected ERROR exit 2 on BLOCK, got {w_run.returncode}"
        assert len(w_run.stdout) <= 1500, f"write_result stdout > 1500 chars: {len(w_run.stdout)}"
        w_out = json.loads(w_run.stdout)
        assert w_out["status"] == "ERROR"
        assert w_out["readonly_verification_mode"] == "enforced_by_write_scope"

    # Verify manifest file count matches live pack
    manifest = json.loads((ROOT / "m02_p01" / "00_self_check_manifest.json").read_text(encoding="utf-8"))
    assert manifest["pack_file_count"] == len(all_files), (
        f"Manifest pack_file_count ({manifest['pack_file_count']}) != actual ({len(all_files)})"
    )
    print(f"[PASS] Test 7: DSH 8-item highlight-first brief gate ({len(brief_text)} chars, E01-E08 + yellow highlights 100% visible), <=3000-char stdout caps & manifest sync passed")


if __name__ == "__main__":
    run_tests()
    print("ALL 7 SMOKE TESTS PASSED!")
