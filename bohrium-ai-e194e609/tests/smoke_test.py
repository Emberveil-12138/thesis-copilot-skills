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


if __name__ == "__main__":
    run_tests()
    print("ALL 6 SMOKE TESTS PASSED!")
