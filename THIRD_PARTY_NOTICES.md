# Third-Party Notices & Attributions

This repository (`thesis-copilot-skills`) is licensed under the MIT License. All scripts, rules, and rubric files in this repository are clean-room implementations; no third-party source code or prompt text is copied verbatim. Design concepts draw inspiration from the following open-source projects and public academic specifications:

## 1. Open-Source Design Inspirations

- **lieflat-less-ai-tone** (MIT License — conceptual inspiration only; zero upstream code or prose copied)
  - Inspired the tiered A/B/C/X/F rule taxonomy, two-phase report-before-rewrite workflow, and closed-label semantic audit design in `academic-style-calibrator`.
- **Humanizer-zh** (MIT License — conceptual inspiration only; zero upstream code or prose copied)
  - Inspired Chinese AI-prose pattern catalogs and readability calibration heuristics.
- **Anthropic Agent Skills** (`https://github.com/anthropics/skills`, Apache-2.0 / open specification)
  - Follows the open `SKILL.md` + `references/` + `scripts/` progressive-disclosure directory structure.

- **nature-reviewer** (conceptual inspiration only; zero upstream code or prose copied)
  - Inspired the mutually blind isolated multi-perspective review and freeze-before-synthesis workflow in `thesis-multi-review`.
- **Voice Card exemplar profiling** (conceptual methodology inspiration only)
  - Inspired extracting discipline-level quantitative prose profiles from user-supplied exemplars in `academic-style-calibrator`.

## 2. University Template Specifications & Anonymized Corpus Metrics

- The structured parameter files in `profiles/lzu_*.style_spec.json` are extracted from publicly distributed Lanzhou University (兰州大学) undergraduate/master's thesis formatting specifications and community LaTeX template (`LZUThesis_xb.cls`) for research and formatting automation only.
- This repository does **not** redistribute original copyrighted thesis PDFs or official `.docx` templates, and has no official affiliation with or endorsement from Lanzhou University.
- All files in `profiles/exemplars/*.style_profile.json` contain strictly irreversible anonymized statistical summaries (sentence/paragraph distributions, punctuation rates, citation-system counts, per-document anonymous page/char counts, and generic academic verb frequencies) with zero original prose, author names, filenames, or titles retained.
