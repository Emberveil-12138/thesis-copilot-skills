#!/usr/bin/env python3
"""Academic AI-tone detector & L1-L6 engineering auditor (v1.2.1, UTF-8 native, zero external deps).

Covers:
  - L1: Manual Pangu space count & non-citation explanatory parenthesis density (mixed-case metric whitelist)
  - L2: Semicolon rate ceiling (< 2/1k chars, target 0 non-citation), same-sentence colon+semicolon nesting ban,
        body-paragraph ordinal skeleton cloning (protecting X-tier heading ordinals), topic shells,
        "综上，" openers, and conclusion-prompt colons ("依据如下：")
  - L3: Repetitive formulaic counting/definition sentence patterns (>= 2 consecutive)
  - L4: Pure parallel list blocks (>= 5 lines without intro sentence) & long standalone meta-commentary (400-600 chars)
  - D1-D3: Discourse anti-patterns (coined acronym stacking, trailing benefit symmetry, 3-sentence scorecard ending)
  - G1-G5: LZU-13 corpus-grounded Green-Zone diagnostics (core-term persistence, burstiness CV, paragraph asymmetry,
           locative-shell opener cap, unpacked Chinese syntax)
  - L5/L6: Optional third-party segment score JSON ingestion -> Green-Zone Freeze (<0.45),
           Surgical Edit Zone (>=0.50), Multi-Subagent trigger, and Auto-Stop check.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

# (tier, rule_name, regex, note)
RULES: list[tuple[str, str, str, str]] = [
    ("A", "翻案式对举", r"(?:不是|并非|不在于|与其说)[^，。！？\n]{1,20}[，]?(?:而是|而在于|不如说)", "检查是否为无信息增量假对比；纠正真实误解则保留"),
    ("A", "结论提示冒号", r"(?:依据如下|原因如下|结论如下|一句话(?:总结|说|概括)|简单说|说白了|总结|小结|核心(?:是|在于|观点)?|关键(?:是|在于)?|重点(?:是)?|本质(?:是|上)?|换句话说|也就是说)[：:]", "L2 硬清零：删提示语直接陈述结论，保留真实图表/定义冒号"),
    ("A", "起手式与空壳开头", r"(?:综上[，,]|总而言之[，,]|接下来让我们|下面我们将深入探讨|值得注意的是[，,]?|需要指出的是[，,]?|有必要指出的是[，,]?|毫无疑问[，,]?)", "L2 硬清零：删去空洞起手式，直接给出具体判断或实证事实"),
    ("A", "前置话题壳", r"(?:就[^，。]{1,14}而言|在[^，。]{1,14}方面|对于[^，。]{1,14}来说)", "L2 硬清零：去掉“……方面/就……而言”话题壳，直接主语起句"),
    ("A", "意义拔高套话", r"(?:标志着[^，。]{1,15}新时代|充分彰显了|提供了坚实的理论支撑|具有里程碑式的意义|为[^，。]{1,15}赋能)", "L3 替代：用具体数据、机理或废案取舍替代空泛拔高"),
    ("A", "正文序数骨架复刻", r"(?:首先[^\n]{4,120}其次[^\n]{4,120}(?:最后|再次)|第一[，、][^\n]{4,120}第二[，、][^\n]{4,120}第三[，、]|其一[，、][^\n]{4,120}其二[，、][^\n]{4,120}其三[，、])", "L2 硬清零正文逐字复刻骨架（注意：章节小标题序数词属 X 级禁区，不在此列）"),
    ("B", "顿号密集并列(≥3)", r"[^，。！？；：、\n]{1,14}、[^，。！？；：、\n]{1,14}、[^，。！？；：、\n]{1,14}", "检查是否同义堆叠；真实实验指标/基因名/材料清单必须保留"),
    ("B", "过长前置定语", r"(?:一个|一种|一套|这种|这个)[^，。、；：！？\n]{15,}的[\u4e00-\u9fff]{2,5}", "长定语影响可读性时可拆为主谓结构，保持修饰对象不变"),
    ("B", "轻动词冗长表达", r"(?:进行|作出|给予|予以)了?[^，。]{0,6}(?:分析|调整|优化|探讨|评估|研究|比较|处理)", "学术文本允许自然使用“进行”；仅在句式明显拖沓时改直接动词"),
    ("X", "小标题序数词(X级禁区)", r"(?:^|\n)#{1,6}\s*(?:[一二三四五六七八九十]+、|\d+\.|第[一二三四五六七八九十]+章)", "X 级禁区：永不改动正常章节/条目标题的序数词"),
    ("X", "「这意味着」复述(X级禁区)", r"(?:这意味着|这表明|这说明)", "X 级禁区：学术结果解释高频正常表达，永不机械删除"),
    ("A", "介词状语前置起句壳(A7)", r"(?:^|[。！？\n]\s*)(?:围绕(?:这一|上述|该)|基于(?:这批|上述|该|此)|针对(?:这一|上述|该|[\u4e00-\u9fff]{2,12}(?:问题|环节|风险|场景|文档))|为(?:避免|解决|克服|缓解|提升)[\u4e00-\u9fff]{2,14}[，,]|进入[\u4e00-\u9fff]{2,12}(?:阶段|环节)后|在[\u4e00-\u9fff]{2,12}(?:阶段|环节|层面)[，,]|与此形成(?:强烈)?反差的是|相比之下[，,])", "密度 >2.5/千字警告：去掉句首介词框定壳，改用具体实验对象/方法/变量直接起句"),
    ("A", "通过X实现Y工具骨架(A8)", r"(?:通过|借助|利用|依托|借由|以(?!及|上|下|前|后|内|外|来))[^，。！？\n]{2,28}(?:实现|完成|达成|消除|修复|定位|打通|提升|降低|缓解|改变|约束|替代|构建)", "密度 >1.5/千字警告：打破单一工具-结果长句，拆为方法动作句与独立结果句"),
    ("A", "段尾闭环收束尾缀(A9)", r"(?:从而|进而|以此|由此|势必|这才|才(?:彻底|实现|修复|定位|消除)|致使|阻断了|说明[^，。]{2,18}天然|可以满足[^，。]{2,24}(?:要求|需求)|缓解[^，。]{2,24}(?:带来的|引发的|导致的))[^。！？\n]{0,32}[。！？]", "密度 >1.5/千字警告：删去空泛意义收口，让段落自然停在具体数据或机制事实处"),
    ("A", "摘要套话起手与二元总分壳(A10)", r"(?:(?:针对|围绕|面向)[^，。]{2,24}(?:问题|矛盾|挑战|不足|困境)[，,]?(?:本文|本研究|研究团队)(?:提出|构建|设计|瞄准|采用|引入)|(?:大致分为|分为|分化为|暴露出|重点(?:解决|啃))[^。！？\n]{0,16}(?:两类|两处|两个|两块|两大)[。：:][^\n]{0,100}(?:一类是|其一是|一方面|以及)|(?:通病|痛点|难题|硬骨头|问题在于|局限在于)[：:])", "摘要/正文硬清零：改用对象直入法起句，拆分二元总分模板与问题提示冒号"),
    ("A", "对称双效与平衡修辞壳(A11)", r"(?:既[^，。！？\n]{2,18}又|不仅[^，。！？\n]{2,18}(?:而且|还|同时)|在(?:保证|保持|兼顾|维持)[^，。！？\n]{2,18}的同时[，,]?(?:大幅|显著|有效|进一步)?(?:降低|减少|提升|提高|增强|压缩)|如何在[^，。！？\n]{4,28}是[^，。！？\n]{2,20}亟(?:需|待)解决的(?:核心|关键)?问题)", "摘要/正文尽量清零：打破对称平衡套话与痛点设问，直接陈述具体参数改动与实测结果"),
    ("A", "实验跑分与切入套话(A12)", r"(?:(?:实验|测试|消融实验|对比实验|仿真)(?:结果)?(?:表明|证明|验证了|显示)[，,]?(?:所提|本文所提|该)(?:方法|模型|算法|框架)在[^，。！？\n]{2,24}(?:上|中)?(?:均)?(?:取得了|表现出|展现出|达到了)(?:优异|卓越|良好|显著|领先|最佳)|本文从[^，。！？\n]{2,20}切入|用以强化|据此构建)", "摘要清零：删去泛化自夸起手与套话切入语，直接给出具体数据集/条件下的实测数值"),
    ("A", "价值升华与部署套话尾句(A13)", r"(?:为[^，。！？\n]{2,24}(?:提供了|奠定了|开辟了)(?:新的|重要|有效|可行|可靠)?(?:思路|路径|参考|依据|基础|方案|手段)|具有(?:重要|广泛|良好|显著)的(?:理论意义|实用价值|工程价值|应用前景|推广价值)|展现出(?:良好|较强|优异)的(?:鲁棒性|泛化能力|实用性|部署潜力)|同样取得更高的[^，。！？\n]{2,14}与更低的[^，。！？\n]{2,14})", "摘要/段尾清零：删除空泛意义拔高与无数据对称夸奖，直接停在实测数据或边界条件处"),
    ("B", "隐形抽象主语壳(B4)", r"(?:^|[。！？\n]\s*)(?:这种[^，。]{1,10}(?:做法|约束|现象|模式|策略)|该(?:设计|框架|方法|策略|模块|缺陷|机制)|这一(?:模块|矛盾|现象|特征|机制|流程)|现有(?:常见)?(?:做法|方法|研究)|多轮实测|实测数据|后续工作|功能实现上)", "密度 >2.5/千字警告：将泛指代词/抽象壳替换为具体变量、算法名、样本集或实体主语"),
    ("B", "四字公文与伪术语套语(B5)", r"(?:双重困境|天然差异|强烈反差|主观臆测|推翻重构|彻底消除|彻底剥离|彻底解耦|明确划定|严格限定|外科手术式|冷启动参考|保真前提|天然具备|显著提升|有效缓解|充分挖掘|深度融合|精准捕捉|有机结合|行之有效|不可或缺|亟待解决|蓬勃发展)", "密度 >3.0/千字警告：用量化差值或具体操作替代抽象四字评价词"),
    ("B", "高频AI修饰副词与抽象动词聚集(B7)", r"(?:有效(?:解决|提升|降低|改善|避免|弥补|平衡|兼顾|抑制|增强)|显著(?:提高|降低|增强|改善|优于|减少)|大幅(?:降低|减少|提升|压缩|削减)|充分(?:利用|融合|保留|捕捉|提取)|进一步(?:提升|增强|优化|降低|验证|压缩)|全面(?:提升|评估|验证)|精准(?:定位|提取|识别|感知))", "密度 >3.5/千字警告（短摘要 >=3 次警告）：用量化差值或具体操作替代抽象程度修饰；保留真实统计学显著性表述"),
    ("R", "口语化与网文味破戒(R1-语域红线)", r"(?:卡在|跑不动|往下掉|啃[^，。]{0,4}硬骨头|丢得太快|压不下来|那点|摘出来|走过弯路|飙了|干脆砍掉|光[^，。]{1,6}还不够|有个通病|灌进|拼出|拿到\s*\d|涨得最明显|装上|稳在\s*\d|说白了|老实说|说到底|其实吧|搞定|折腾|踩坑|拉满|直接起飞)", "R 级硬阻断（>0 即 FAIL）：严禁靠口语化降 AI 分，必须替换为正式书面学术表达"),
]

PANGU_SPACE_RE = re.compile(r"(?:[\u4e00-\u9fff][ \t]+[A-Za-z0-9]|[A-Za-z0-9][ \t]+[\u4e00-\u9fff])")
SI_ALLOW_RE = re.compile(r"\d+(?:\.\d+)?\s+(?:°C|℃|μmol|μL|μM|μg|μm|mL|mg|kg|mm|cm|nm|bp|kb|kDa|h|min|s|d)\b")
LABEL_ALLOW_RE = re.compile(r"(?:图|表|式)\s+\d+")
PAREN_RE = re.compile(r"[（(]([^（）()]{2,80})[）)]")
CITE_PAREN_RE = re.compile(
    r"(?:^[\d,\-–—\s]+$"
    r"|et\s+al\."
    r"|\b(?:19|20)\d{2}\b"
    r"|^[PpRrFf]\s*[<=>≤≥]"
    r"|^[A-Z][a-z]+\s+[a-z]+"
    r"|^(?:pH|qRT-PCR|RNA-seq|mAP|mIoU|IoU|FPS|GFLOPs|FLOPs|Fv/Fm)(?:[@0-9._/\-]*)$"
    r"|^(?=.*[A-Z0-9@/])[A-Za-z][A-Za-z0-9@._/\-]{1,15}$)"
)
META_HEADING_RE = re.compile(r"(?:研究局限|不足与展望|局限性)")

STANDARD_ACRONYMS = {
    "AI", "CNN", "RNN", "LSTM", "GRU", "GAN", "MLP", "SVM", "KNN", "PCA", "SVD",
    "YOLO", "FPN", "GPU", "CPU", "NPU", "TPU", "FPS", "MAP", "IOU", "MIOU", "FLOPS",
    "GFLOPS", "RGB", "HSV", "NDVI", "DEM", "GIS", "GPS", "RS", "DNA", "RNA", "PCR",
    "QRT-PCR", "SSR", "SNP", "QTL", "GWAS", "GO", "KEGG", "ANOVA", "RMSE", "MAE",
    "AUC", "ROC", "API", "JSON", "PDF", "DOCX", "CSV", "HTTP", "URL", "SI", "CK",
    "SD", "SE", "CV", "PH", "CO2", "H2O2", "O2", "N2", "FP16", "FP32", "INT8",
}

D1_COINED_ACRONYM_RE = re.compile(r"[\u4e00-\u9fff]{2,14}[（(]([A-Z][A-Za-z0-9\-]{1,10})[）)]")
D2_TRAILING_BENEFIT_RE = re.compile(
    r"(?:引入|采用|设计|构建|替换|融合|嵌入|结合|利用|通过|改进|加入|提出)"
    r"[^，。；！？\n]{2,26}[，,]"
    r"(?:在[^，。；！？\n]{2,18}的同时[，,]?)?"
    r"(?:有效|显著|大幅|进一步)?(?:保留|增强|降低|减少|提升|提高|压缩|缓解|避免|强化|恢复|抑制|改善|削减|弥补|兼顾|平衡)了?"
    r"[^，。；！？\n]{2,22}"
)
D3_SCORECARD_METRIC_RE = re.compile(
    r"(?:mAP|mIoU|IoU|FPS|GFLOPs|FLOPs|Params|参数量|计算量|浮点运算|召回率|准确率|精确率|F1|"
    r"(?:提升|提高|降低|下降|减少|压缩)了?\s*\d+(?:\.\d+)?\s*%?|"
    r"达到\s*\d+(?:\.\d+)?|相比(?:基线|原模型|基准|原始|YOLOv?\d|ResNet)|消融实验|对比实验|边缘(?:端|设备)|Jetson)"
)
D3_SCORECARD_WRAP_RE = re.compile(
    r"(?:满足[^，。！？\n]{2,20}(?:要求|需求)|适用于[^，。！？\n]{2,20}|"
    r"兼具[^，。！？\n]{2,16}与|实时(?:检测|推理|监测)|部署(?:需求|要求|条件|潜力)|"
    r"为[^，。！？\n]{2,20}(?:提供|奠定)|同样取得更高的)"
)
LOCATIVE_OPENER_RE = re.compile(r"^在[^，。！？\n]{1,18}(?:上|中|下|内|部分|阶段|环节|方面|场景|数据集上)[，,]")
X_YU_Y_RE = re.compile(r"[\u4e00-\u9fff]{2,4}与[\u4e00-\u9fff]{2,4}")


def load_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise SystemExit("python-docx is required to read .docx files.") from exc
        doc = Document(str(path))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return path.read_text(encoding="utf-8", errors="ignore")


def get_body_paragraphs(text: str) -> list[tuple[int, str]]:
    out = []
    in_code = False
    for idx, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or len(s) < 12 or s.startswith(("#", "|", ">", "- ", "* ", "![")):
            continue
        out.append((idx, s))
    return out


def sent_signature(sent: str) -> tuple[int, bool, bool, int]:
    return (sent.count("，"), "：" in sent, ("（" in sent or "(" in sent), len(sent) // 15)


def detect_l4_structural_risks(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    list_blocks = []
    i = 0
    while i < len(lines):
        if re.match(r"^\s*(?:[-*+]|\d+\.)\s+", lines[i]):
            start = i
            while i < len(lines) and re.match(r"^\s*(?:[-*+]|\d+\.)\s+", lines[i]):
                i += 1
            count = i - start
            if count >= 5:
                prev_nonempty = ""
                for k in range(start - 1, -1, -1):
                    if lines[k].strip():
                        prev_nonempty = lines[k].strip()
                        break
                has_intro = bool(prev_nonempty) and not prev_nonempty.startswith("#") and len(prev_nonempty) >= 18
                if not has_intro:
                    list_blocks.append({"start_line": start + 1, "item_count": count, "action": "L4: 列表前补 1 句 20–30 字分类脉络说明"})
        else:
            i += 1

    meta_blocks = []
    cur_heading = None
    cur_start = 0
    cur_chars = 0
    for idx, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith("#"):
            if cur_heading and 380 <= cur_chars <= 700:
                meta_blocks.append({"heading": cur_heading, "line": cur_start, "cjk_chars": cur_chars, "action": "L4: 压实至 200–260 字高密度事实段并紧邻实证/文献区"})
            cur_heading = s if META_HEADING_RE.search(s) else None
            cur_start = idx
            cur_chars = 0
        elif cur_heading:
            cur_chars += len(re.findall(r"[\u4e00-\u9fff]", s))
    if cur_heading and 380 <= cur_chars <= 700:
        meta_blocks.append({"heading": cur_heading, "line": cur_start, "cjk_chars": cur_chars, "action": "L4: 压实至 200–260 字高密度事实段并紧邻实证/文献区"})

    return {"unframed_parallel_lists": list_blocks, "long_meta_commentary_blocks": meta_blocks}


def detect_l3_repetitive_templates(paras: list[tuple[int, str]]) -> list[dict[str, Any]]:
    """Detect >= 2 consecutive sentences sharing identical counting/definition skeletons."""
    findings = []
    skeleton_re = re.compile(r"(?:占[^，。]{1,8}即\s*\d|叫[^，。]{1,12}[，,][^，。]{1,12}叫|标[^，。]{1,8}[，,]占)")
    for ln, p in paras:
        sents = [s.strip() for s in re.split(r"[。！？]", p) if len(s.strip()) >= 8]
        consec = 0
        for s in sents:
            if skeleton_re.search(s):
                consec += 1
            else:
                if consec >= 2:
                    findings.append({"line": ln, "consecutive_count": consec, "excerpt": p[:70]})
                consec = 0
        if consec >= 2:
            findings.append({"line": ln, "consecutive_count": consec, "excerpt": p[:70]})
    return findings


def extract_semantic_candidates(paras: list[tuple[int, str]]) -> dict[str, Any]:
    rename_cands = [{"type": "rename", "line": ln, "para": p} for ln, p in paras if len(p) >= 40]
    cohesion_cands = []
    for i in range(len(paras) - 1):
        p1_sents = [s.strip() for s in re.split(r"[。！？]", paras[i][1]) if s.strip()]
        p2_sents = [s.strip() for s in re.split(r"[。！？]", paras[i + 1][1]) if s.strip()]
        if p1_sents and p2_sents:
            cohesion_cands.append({"type": "cohesion", "line_prev": paras[i][0], "line_next": paras[i + 1][0], "prev_tail": p1_sents[-1], "next_head": p2_sents[0]})
    colon_cands, iso3_cands = [], []
    for ln, p in paras:
        sents = [s.strip() for s in re.split(r"[。！？]", p) if len(s.strip()) >= 8]
        for s in sents:
            if "：" in s or ":" in s:
                colon_cands.append({"type": "colon", "line": ln, "sentence": s})
        sigs = [sent_signature(s) for s in sents]
        for j in range(len(sigs) - 2):
            if sigs[j] == sigs[j + 1] == sigs[j + 2]:
                iso3_cands.append({"type": "iso3", "line": ln, "sentences": sents[j : j + 3]})
                break
    return {"meta": {"n_rename": len(rename_cands), "n_cohesion": len(cohesion_cands), "n_colon": len(colon_cands), "n_iso3": len(iso3_cands)}, "rename": rename_cands, "cohesion": cohesion_cands, "colon": colon_cands, "iso3": iso3_cands}


def detect_colon_semicolon_nesting(paras: list[tuple[int, str]]) -> list[dict[str, Any]]:
    """Flag any single sentence containing both a CJK-preceded colon (：/:) and a semicolon (；/;)."""
    hits = []
    for ln, p in paras:
        for s in re.split(r"[。！？]", p):
            s = s.strip()
            if len(s) >= 10 and ("：" in s or ":" in s) and ("；" in s or ";" in s):
                if re.search(r"[\u4e00-\u9fff][：:]", s):
                    hits.append({"line": ln, "excerpt": s[:80]})
    return hits


def detect_rhythm_homogeneity(paras: list[tuple[int, str]]) -> dict[str, Any]:
    sents = [s.strip() for _, p in paras for s in re.split(r"[。！？]", p) if len(s.strip()) >= 6]
    clauses = [c.strip() for s in sents for c in re.split(r"[，,；;：:]", s) if len(c.strip()) >= 2]
    if not sents or not clauses:
        return {
            "long_sent_ratio_ge45": 0.0,
            "max_sent_len": 0,
            "mean_sent_len": 0.0,
            "max_consec_multi_comma": 0,
            "clause_mid_11_20_ratio": 0.0,
            "status": "PASS",
        }
    slens = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s)) for s in sents]
    clens = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", c)) for c in clauses]
    long_ratio = sum(1 for x in slens if x >= 45) / len(slens)
    max_slen = max(slens)
    mean_slen = sum(slens) / len(slens)
    mid_ratio = sum(1 for x in clens if 11 <= x <= 20) / len(clens)
    consec, max_consec = 0, 0
    for s in sents:
        if (s.count("，") + s.count("；")) >= 2:
            consec += 1
            max_consec = max(max_consec, consec)
        else:
            consec = 0
    risks = []
    if len(sents) >= 3 and long_ratio > 0.55:
        risks.append(f"长句占比过高(≥45字占{long_ratio:.1%})")
    if max_slen >= 85:
        risks.append(f"单句过长(最长{max_slen}字)")
    if max_consec >= 6 or (long_ratio > 0.50 and max_consec >= 4):
        risks.append(f"长复句同构过密(连{max_consec}句多子句)")
    if len(clauses) >= 6 and mid_ratio > 0.52:
        risks.append(f"子句腰部塌缩(11-20字占比{mid_ratio:.1%})")
    return {
        "long_sent_ratio_ge45": round(long_ratio, 3),
        "max_sent_len": max_slen,
        "mean_sent_len": round(mean_slen, 1),
        "max_consec_multi_comma": max_consec,
        "clause_mid_11_20_ratio": round(mid_ratio, 3),
        "status": "WARN (" + "；".join(risks) + ")" if risks else "PASS",
    }


def detect_discourse_patterns(paras: list[tuple[int, str]], cjk_count: int) -> dict[str, Any]:
    # D1: Fake/stacked acronym coinage
    d1_hits = []
    d1_max_in_para = 0
    d1_max_in_sent = 0
    for ln, p in paras:
        para_coined = []
        for m in D1_COINED_ACRONYM_RE.finditer(p):
            abbr = m.group(1)
            if abbr.upper() not in STANDARD_ACRONYMS:
                para_coined.append({"line": ln, "abbr": abbr, "excerpt": m.group(0)})
        d1_hits.extend(para_coined)
        d1_max_in_para = max(d1_max_in_para, len(para_coined))
        for s in re.split(r"[。！？]", p):
            sent_coined = [m.group(1) for m in D1_COINED_ACRONYM_RE.finditer(s) if m.group(1).upper() not in STANDARD_ACRONYMS]
            d1_max_in_sent = max(d1_max_in_sent, len(sent_coined))
    d1_flag = (d1_max_in_sent >= 2) or (d1_max_in_para >= 3) or (cjk_count <= 900 and len(d1_hits) >= 3)

    # D2: Trailing benefit symmetry [做了X，保留/增强/降低了Y]
    d2_hits = []
    d2_max_in_para = 0
    for ln, p in paras:
        matches = [{"line": ln, "excerpt": m.group(0)[:60]} for m in D2_TRAILING_BENEFIT_RE.finditer(p)]
        d2_hits.extend(matches)
        d2_max_in_para = max(d2_max_in_para, len(matches))
    d2_flag = (d2_max_in_para >= 2) or (cjk_count <= 900 and len(d2_hits) >= 2)

    # D3: Benchmark-scorecard 3-sentence ending
    all_sents = [(ln, s.strip()) for ln, p in paras for s in re.split(r"[。！？]", p) if len(s.strip()) >= 8]
    tail3 = all_sents[-3:] if len(all_sents) >= 3 else all_sents
    tail_metric_hits = [
        {"line": ln, "excerpt": s[:60]}
        for ln, s in tail3
        if D3_SCORECARD_METRIC_RE.search(s) or D3_SCORECARD_WRAP_RE.search(s)
    ]
    has_metric = any(D3_SCORECARD_METRIC_RE.search(s) for _, s in tail3)
    d3_flag = len(tail3) >= 2 and has_metric and (
        len(tail_metric_hits) >= 3
        or (len(tail3) == 3 and len(tail_metric_hits) >= 2 and any(D3_SCORECARD_WRAP_RE.search(s) for _, s in tail3[-1:]))
    )

    risks = []
    if d1_flag:
        risks.append(f"D1-伪缩写堆叠(共{len(d1_hits)}处/单句最多{d1_max_in_sent}处)")
    if d2_flag:
        risks.append(f"D2-尾部收益对称(共{len(d2_hits)}处/单段最多{d2_max_in_para}处)")
    if d3_flag:
        risks.append(f"D3-末三句基准跑分记分牌(命中{len(tail_metric_hits)}/{len(tail3)}句)")

    return {
        "d1_acronym_stacking": {"count": len(d1_hits), "max_in_sent": d1_max_in_sent, "max_in_para": d1_max_in_para, "triggered": d1_flag, "samples": d1_hits[:6]},
        "d2_trailing_benefit_symmetry": {"count": len(d2_hits), "max_in_para": d2_max_in_para, "triggered": d2_flag, "samples": d2_hits[:6]},
        "d3_benchmark_scorecard_ending": {"tail_checked": len(tail3), "tail_hits": len(tail_metric_hits), "triggered": d3_flag, "samples": tail_metric_hits},
        "status": "WARN (" + "；".join(risks) + ")" if risks else "PASS",
    }


def detect_green_zone_metrics(paras: list[tuple[int, str]], body_text: str, cjk_count: int) -> dict[str, Any]:
    """LZU-13 corpus-grounded Green-Zone diagnostics (G1-G5)."""
    sents = [s.strip() for _, p in paras for s in re.split(r"[。！？]", p) if len(s.strip()) >= 6]
    per_1k = (1000.0 / cjk_count) if cjk_count > 0 else 0.0

    # G1: Core-term persistence (650-char window bigram TTR + adjacent-sentence bigram Jaccard)
    cjk_stream = "".join(re.findall(r"[\u4e00-\u9fff]", body_text))
    window = cjk_stream[:650]
    bigrams = [window[i : i + 2] for i in range(len(window) - 1)]
    ttr_650 = round(len(set(bigrams)) / len(bigrams), 3) if bigrams else 0.0

    sent_bgs = [set(re.findall(r"[\u4e00-\u9fff]", s)[i] + re.findall(r"[\u4e00-\u9fff]", s)[i + 1] for i in range(max(0, len(re.findall(r"[\u4e00-\u9fff]", s)) - 1))) for s in sents]
    jacs = []
    for i in range(len(sent_bgs) - 1):
        u = sent_bgs[i] | sent_bgs[i + 1]
        if u:
            jacs.append(len(sent_bgs[i] & sent_bgs[i + 1]) / len(u))
    adj_jac = round(sum(jacs) / len(jacs), 3) if jacs else 0.0

    # G2: Clause-length CV
    clauses = [c.strip() for s in sents for c in re.split(r"[，,；;：:]", s) if len(c.strip()) >= 2]
    clens = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", c)) for c in clauses]
    c_mean = sum(clens) / len(clens) if clens else 0.0
    c_std = math.sqrt(sum((x - c_mean) ** 2 for x in clens) / len(clens)) if clens else 0.0
    cl_cv = round((c_std / c_mean), 3) if c_mean > 0 else 0.0

    # G3: Paragraph asymmetry ratio (when >= 3 paragraphs)
    plens = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", p)) for _, p in paras]
    para_ratio = round(max(plens) / min(plens), 2) if len(plens) >= 2 and min(plens) > 0 else 1.0

    # G4: Locative-shell openers ("在…上/中/部分")
    loc_hits = sum(1 for s in sents if LOCATIVE_OPENER_RE.search(s))
    loc_ratio = round(loc_hits / len(sents), 3) if sents else 0.0

    # G5: Unpacked Chinese syntax ("和" share, "X与Y" pairs)
    he_cnt = body_text.count("和")
    yu_cnt = body_text.count("与")
    he_share = round(he_cnt / (he_cnt + yu_cnt), 3) if (he_cnt + yu_cnt) > 0 else 1.0
    x_yu_y_per_1k = round(len(X_YU_Y_RE.findall(body_text)) * per_1k, 2)

    advisories = []
    if cjk_count >= 400 and ttr_650 > 0.82 and adj_jac < 0.035:
        advisories.append(f"G1-同义词轮换偏高(TTR_650={ttr_650}, AdjJac={adj_jac})")
    if len(paras) >= 3 and para_ratio < 1.4:
        advisories.append(f"G3-段落字数过于均等(max/min={para_ratio}x)")
    if len(sents) >= 5 and loc_ratio > 0.15:
        advisories.append(f"G4-方位壳句首偏密({loc_hits}/{len(sents)}={loc_ratio:.1%})")
    if x_yu_y_per_1k > 5.0:
        advisories.append(f"G5-X与Y对称对仗偏密({x_yu_y_per_1k}/1k)")

    return {
        "g1_ttr_650": ttr_650,
        "g1_adj_bigram_jaccard": adj_jac,
        "g2_clause_len_cv": cl_cv,
        "g3_para_max_min_ratio": para_ratio,
        "g4_locative_opener_ratio": loc_ratio,
        "g5_he_share_of_he_yu": he_share,
        "g5_x_yu_y_per_1k": x_yu_y_per_1k,
        "status": "ADVISORY (" + "；".join(advisories) + ")" if advisories else "PASS",
    }



def detect_l3_placeholders(text: str) -> dict[str, Any]:
    """Deterministic L3 gate: detect any remaining [待作者补充...] placeholders before final submission."""
    matches = re.findall(r"[\[【]待作者补充[^\]】]{0,80}[\]】]", text)
    return {
        "count": len(matches),
        "samples": matches[:10],
        "status": "PASS (无残留占位符)" if not matches else f"ACTION_REQUIRED (检测到 {len(matches)} 处 [待作者补充]，请作者填实后再终稿)",
    }

def evaluate_l5_l6_zones(scores_path: Path | None) -> dict[str, Any] | None:
    """Ingest external detector JSON: {overall_suspect_pct, ai_feature_pct, segments:[{id, score, is_core_body}]}."""
    if not scores_path or not scores_path.is_file():
        return None
    data = json.loads(scores_path.read_text(encoding="utf-8"))
    segs = data.get("segments", [])
    green_locked = [s["id"] for s in segs if s.get("score", 1.0) < 0.45]
    deep_green_exemplars = [s["id"] for s in segs if s.get("score", 1.0) < 0.35]
    surgical_edit = [s["id"] for s in segs if s.get("score", 0.0) >= 0.50]
    core_scores = [s.get("score", 0.0) for s in segs if s.get("is_core_body", True)]
    max_core = max(core_scores) if core_scores else 0.0

    ai_feat = data.get("ai_feature_pct", 100.0)
    overall = data.get("overall_suspect_pct", 100.0)
    auto_stop = (ai_feat == 0) and (max_core < 0.35) and (overall <= 20.0)

    return {
        "green_zone_frozen_lt_0_45": green_locked,
        "deep_green_reference_lt_0_35": deep_green_exemplars,
        "surgical_edit_ge_0_50": surgical_edit,
        "max_core_body_score": max_core,
        "auto_stop_reached": auto_stop,
        "recommendation": (
            "L6 达标止损：建议停止机器迭代，保留专业术语与引文完整性；若学校硬性要求 <10%，改为作者手打仅剩 1–2 个橙块。"
            if auto_stop
            else "L5 建议：锁定绿区 (<0.45)，仅对 >=0.50 片段执行手术替换；若连续 2 轮未降或反弹，启动 3 路并行子代理交叉取证。"
        ),
    }


def analyze_draft(path: Path, baseline_path: Path | None = None, scores_path: Path | None = None) -> dict[str, Any]:
    text = load_text(path)
    paras = get_body_paragraphs(text)
    body_text = "\n".join(p for _, p in paras)
    cjk_count = len(re.findall(r"[\u4e00-\u9fff]", body_text))
    per_1k = (1000.0 / cjk_count) if cjk_count > 0 else 0.0

    sents = [s.strip() for _, p in paras for s in re.split(r"[。！？]", p) if len(s.strip()) >= 6]
    sent_lens = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s)) for s in sents]
    s_mean = sum(sent_lens) / len(sent_lens) if sent_lens else 0.0
    s_std = math.sqrt(sum((x - s_mean) ** 2 for x in sent_lens) / len(sent_lens)) if sent_lens else 0.0
    s_cv = (s_std / s_mean) if s_mean > 0 else 0.0

    # L1 checks
    masked = LABEL_ALLOW_RE.sub("", SI_ALLOW_RE.sub("", body_text))
    pangu_count = len(PANGU_SPACE_RE.findall(masked))
    non_cite_parens = sum(1 for m in PAREN_RE.finditer(body_text) if not CITE_PAREN_RE.search(m.group(1).strip()))

    # L2 semicolon ceiling + same-sentence colon+semicolon nesting
    semi_count = body_text.count("；")
    semi_per_1k = round(semi_count * per_1k, 3)
    colon_semi_hits = detect_colon_semicolon_nesting(paras)

    hits_by_rule: dict[str, Any] = {}
    for tier, name, pattern, note in RULES:
        found = []
        if tier == "X" and "小标题" in name:
            for m in re.finditer(pattern, text):
                found.append({"excerpt": m.group(0).strip()[:50]})
        else:
            for ln, p in paras:
                for m in re.finditer(pattern, p):
                    found.append({"line": ln, "excerpt": m.group(0)[:50]})
        hits_by_rule[name] = {
            "tier": tier,
            "count": len(found),
            "per_1k_chars": round(len(found) * per_1k, 3),
            "note": note,
            "samples": found[:8],
        }

    baseline_cmp = None
    semi_ceiling = 2.0
    paren_ref = None
    if baseline_path and baseline_path.is_file():
        base = json.loads(baseline_path.read_text(encoding="utf-8"))
        qb = base.get("quantitative_baseline", {})
        if qb.get("semicolon_per_1k_chars") is not None:
            semi_ceiling = round(max(2.0, float(qb["semicolon_per_1k_chars"]) * 1.15), 2)
        if qb.get("non_citation_parens_per_1k") is not None:
            paren_ref = round(float(qb["non_citation_parens_per_1k"]), 2)
        baseline_cmp = {
            "discipline": base.get("meta", {}).get("discipline"),
            "draft_sent_len_mean": round(s_mean, 2),
            "exemplar_sent_len_mean": qb.get("sentence_len_mean"),
            "draft_sent_len_cv": round(s_cv, 3),
            "exemplar_sent_len_cv": qb.get("sentence_len_cv"),
            "exemplar_semicolon_per_1k": qb.get("semicolon_per_1k_chars"),
            "exemplar_non_citation_parens_per_1k": paren_ref,
        }

    l2_fail_reasons = []
    if semi_per_1k >= semi_ceiling:
        l2_fail_reasons.append(f"分号密度>={semi_ceiling}/1k")
    if colon_semi_hits:
        l2_fail_reasons.append(f"同句冒号分号嵌套({len(colon_semi_hits)}处)")
    if l2_fail_reasons:
        l2_status = "FAIL (" + "；".join(l2_fail_reasons) + ")"
    elif semi_count > 0:
        l2_status = "WARN (>0, 可结合学科基线酌情拆句)"
    else:
        l2_status = "PASS"

    return {
        "schema_version": "1.2.1",
        "meta": {"file": path.name, "cjk_chars": cjk_count, "paragraphs": len(paras), "sentences": len(sents)},
        "l1_typography_signals": {
            "manual_pangu_spaces": pangu_count,
            "non_citation_explanatory_parens": non_cite_parens,
            "non_citation_parens_per_1k": round(non_cite_parens * per_1k, 2),
            "discipline_parens_reference_per_1k": paren_ref,
            "action": "建议先运行 scripts/preprocess_typography.py 清除盘古空格并结合学科基线压减非引用括号" if (pangu_count > 0 or non_cite_parens > 3) else "L1 状态良好",
        },
        "l2_semicolon_gate": {
            "count": semi_count,
            "per_1k_chars": semi_per_1k,
            "ceiling_per_1k": semi_ceiling,
            "same_sentence_colon_semicolon_count": len(colon_semi_hits),
            "same_sentence_colon_semicolon_samples": colon_semi_hits[:5],
            "status": l2_status,
        },
        "l3_repetitive_templates": detect_l3_repetitive_templates(paras),
        "l3_placeholder_gate": detect_l3_placeholders(text),
        "l4_sliding_window_risks": detect_l4_structural_risks(text),
        "b6_rhythm_and_clause_variance": detect_rhythm_homogeneity(paras),
        "d_tier_discourse_gate": detect_discourse_patterns(paras, cjk_count),
        "g_tier_green_zone_metrics": detect_green_zone_metrics(paras, body_text, cjk_count),
        "r1_academic_register_gate": "FAIL (检测到口语/网文破戒词)" if hits_by_rule.get("口语化与网文味破戒(R1-语域红线)", {}).get("count", 0) > 0 else "PASS",
        "l5_l6_zone_and_stop_gate": evaluate_l5_l6_zones(scores_path),
        "distribution_C_only": {
            "sentence_len_mean": round(s_mean, 2),
            "sentence_len_cv": round(s_cv, 3),
            "note": "C 级分布特征仅作诊断参考，严禁为了拉高 CV 强行拆碎通顺句子",
        },
        "fingerprints_F": {
            "破折号(——)": round(body_text.count("——") * per_1k, 3),
            "分号(；)": semi_per_1k,
            "冒号(：)": round((body_text.count("：") + body_text.count(":")) * per_1k, 3),
        },
        "rules": hits_by_rule,
        "exemplar_comparison": baseline_cmp,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Detect academic AI-tone markers and L1-L6 engineering risks.")
    parser.add_argument("input_file", type=Path, help="Draft file (.docx, .md, or .txt)")
    parser.add_argument("--baseline", type=Path, default=None, help="Optional style_profile.json from exemplars")
    parser.add_argument("--scores", type=Path, default=None, help="Optional external AIGC segment scores JSON for L5/L6 gating")
    parser.add_argument("-o", "--out", "--output", dest="out", type=Path, required=True, help="UTF-8 JSON output path")
    parser.add_argument("--candidates-out", type=Path, default=None, help="Optional semantic candidates JSON output path")
    args = parser.parse_args()

    result = analyze_draft(args.input_file, args.baseline, args.scores)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Analyzed {args.input_file.name} ({result['meta']['cjk_chars']} CJK chars, "
        f"L1_pangu={result['l1_typography_signals']['manual_pangu_spaces']}, "
        f"L2_semi={result['l2_semicolon_gate']['status']}, "
        f"D_gate={result['d_tier_discourse_gate']['status']}, "
        f"B6={result['b6_rhythm_and_clause_variance']['status']}, "
        f"G_metrics={result['g_tier_green_zone_metrics']['status']}) -> {args.out}"
    )

    if args.candidates_out:
        paras = get_body_paragraphs(load_text(args.input_file))
        cands = extract_semantic_candidates(paras)
        args.candidates_out.parent.mkdir(parents=True, exist_ok=True)
        args.candidates_out.write_text(json.dumps(cands, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Extracted semantic candidates -> {args.candidates_out} ({cands['meta']})")


if __name__ == "__main__":
    main()
