# Quick Demo (Before / After)

本目录提供一份完全脱敏的短篇学术草稿（`sample_draft.md`）及其经 L1–L3 校准后的对照稿（`sample_draft_calibrated.md`）。

在仓库根目录直接运行以下 4 条命令即可 1 分钟跑通核心脚本（macOS / Linux 若无 `python` 别名，可改用 `python3`；产物默认写入 `./out/`，全平台兼容）：

```bash
# 1. L1 盘古空格与括号体检清洗（自动保留 ### 2.1 标题与 4 °C / 19 d 等 SI 单位）
python skills/academic-style-calibrator/scripts/preprocess_typography.py examples/01_quick_demo/sample_draft.md -o ./out/cleaned.md --report ./out/l1.json

# 2. L1-L6 学术 AI 腔与学科基线对照诊断
python skills/academic-style-calibrator/scripts/detect_academic_ai.py ./out/cleaned.md --baseline profiles/exemplars/lzu_all_disciplines_combined.style_profile.json -o ./out/audit.json

# 3. 跨学科结构预检（支持 [1-2] 范围引用）
python skills/thesis-multi-review/scripts/precheck_integrity.py examples/01_quick_demo/sample_draft.md --degree master -o ./out/precheck.json

# 4. 参考文献双向闭环与 GB/T 7714-2015 格式核验
python skills/thesis-multi-review/scripts/verify_references.py examples/01_quick_demo/sample_draft.md -o ./out/ref_audit.json
```
