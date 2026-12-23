#!/usr/bin/env python3
"""Pure Python stdlib .docx parser for Bohrium ai-e194e609.
Extracts E01-E08 (or E1-E9 / P01) targets across body paragraphs, tables (including
nested tables and 3-column ID|Original|Instruction tables), textboxes (w:txbxContent),
simple fields (w:fldSimple), merged yellow highlights (w:highlight & w:shd),
comments (comments.xml, including read-only paragraph comments), accepted revisions
(w:ins kept, w:del ignored), read-only SHA-256 manifest, and pre-extracted bilingual
must-keep fidelity tokens.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from lock_extractor import detect_language, extract_all_locks

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"

ITEM_ID_PREFIX_RE = re.compile(r"^\s*(?:[\[\(【](E\d{1,3})[\]\)】]\s*|(E\d{1,3})(?:[\s:：.\-、\t]+|$))")
ITEM_ID_EXACT_RE = re.compile(r"^\s*[\[\(【]?(E\d{1,3})[\]\)】]?\s*$")
YELLOW_HIGHLIGHT_VALS = {"yellow", "darkyellow"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def is_yellow_hex(hex_str: str | None) -> bool:
    if not hex_str:
        return False
    s = hex_str.strip().lstrip("#").upper()
    if s in {"AUTO", "NONE", ""} or len(s) != 6:
        return False
    try:
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    except ValueError:
        return False
    return r >= 220 and g >= 180 and b <= 224 and (r - b) >= 31 and (g - b) >= 25


def load_yellow_rstyles(zf: zipfile.ZipFile) -> set[str]:
    if "word/styles.xml" not in zf.namelist():
        return set()
    root = ET.fromstring(zf.read("word/styles.xml"))
    direct_yellow: set[str] = set()
    based_on: dict[str, str] = {}
    for st in root.findall(f"{W}style"):
        sid = st.attrib.get(f"{W}styleId")
        if not sid:
            continue
        bo = st.find(f"{W}basedOn")
        if bo is not None and f"{W}val" in bo.attrib:
            based_on[sid] = bo.attrib[f"{W}val"]
        rpr = st.find(f"{W}rPr")
        if rpr is not None and rpr_highlight_source(rpr, set()) is not None:
            direct_yellow.add(sid)

    resolved = set(direct_yellow)
    changed = True
    while changed:
        changed = False
        for sid, parent in based_on.items():
            if parent in resolved and sid not in resolved:
                resolved.add(sid)
                changed = True
    return resolved


def load_comments(zf: zipfile.ZipFile) -> dict[str, dict[str, str]]:
    if "word/comments.xml" not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read("word/comments.xml"))
    out: dict[str, dict[str, str]] = {}
    for c in root.findall(f"{W}comment"):
        cid = c.attrib.get(f"{W}id", "")
        parts = [t.text or "" for t in c.iter(f"{W}t")]
        out[cid] = {
            "id": cid,
            "author": c.attrib.get(f"{W}author", ""),
            "date": c.attrib.get(f"{W}date", ""),
            "text": "".join(parts).strip(),
        }
    return out


def rpr_highlight_source(rpr: ET.Element | None, yellow_styles: set[str]) -> str | None:
    if rpr is None:
        return None
    hl = rpr.find(f"{W}highlight")
    if hl is not None:
        val = (hl.attrib.get(f"{W}val") or "").lower()
        if val in YELLOW_HIGHLIGHT_VALS:
            return f"w:highlight:{val}"
    shd = rpr.find(f"{W}shd")
    if shd is not None:
        fill = shd.attrib.get(f"{W}fill")
        if is_yellow_hex(fill):
            return f"w:shd:{fill}"
    rstyle = rpr.find(f"{W}rStyle")
    if rstyle is not None:
        sval = rstyle.attrib.get(f"{W}val", "")
        if sval in yellow_styles:
            return f"w:rStyle:{sval}"
    return None


def extract_run_text(run_elem: ET.Element) -> str:
    buf: list[str] = []
    for child in run_elem:
        tag = child.tag
        if tag == f"{W}t":
            buf.append(child.text or "")
        elif tag == f"{W}tab":
            buf.append("\t")
        elif tag in (f"{W}br", f"{W}cr"):
            buf.append("\n")
        elif tag == f"{W}noBreakHyphen":
            buf.append("-")
        elif tag == f"{W}softHyphen":
            pass
    return "".join(buf)


def parse_paragraph(
    p_elem: ET.Element,
    yellow_styles: set[str],
    comments_map: dict[str, dict[str, str]],
) -> dict[str, Any]:
    ppr = p_elem.find(f"{W}pPr")
    p_default_hl = rpr_highlight_source(ppr.find(f"{W}rPr") if ppr is not None else None, yellow_styles)

    pieces: list[tuple[str, str | None]] = []
    revisions: list[dict[str, str]] = []
    active_comment_starts: dict[str, int] = {}
    comment_spans: list[dict[str, Any]] = []
    textbox_paragraphs: list[ET.Element] = []
    cur_len = 0

    def walk(node: ET.Element, in_deleted: bool = False) -> None:
        nonlocal cur_len
        for child in node:
            tag = child.tag
            if tag == f"{W}pPr":
                continue
            elif tag in (f"{W}del", f"{W}moveFrom"):
                del_txt = "".join((dt.text or "") for dt in child.iter(f"{W}delText"))
                if del_txt:
                    revisions.append({
                        "type": "del",
                        "author": child.attrib.get(f"{W}author", ""),
                        "text": del_txt,
                    })
                continue
            elif tag in (f"{W}ins", f"{W}moveTo"):
                ins_before = cur_len
                walk(child, in_deleted=False)
                ins_txt = "".join(t for t, _ in pieces)[ins_before:]
                if ins_txt:
                    revisions.append({
                        "type": "ins",
                        "author": child.attrib.get(f"{W}author", ""),
                        "text": ins_txt,
                    })
            elif tag == f"{W}commentRangeStart":
                cid = child.attrib.get(f"{W}id", "")
                if cid:
                    active_comment_starts[cid] = cur_len
            elif tag == f"{W}commentRangeEnd":
                cid = child.attrib.get(f"{W}id", "")
                if cid in active_comment_starts:
                    st = active_comment_starts.pop(cid)
                    cmeta = comments_map.get(cid, {"id": cid, "author": "", "date": "", "text": ""})
                    comment_spans.append({
                        "id": cid,
                        "author": cmeta.get("author", ""),
                        "text": cmeta.get("text", ""),
                        "start_char": st,
                        "end_char": cur_len,
                    })
            elif tag == f"{W}r":
                if in_deleted:
                    continue
                # Collect any embedded textboxes (w:drawing / w:pict -> w:txbxContent -> w:p)
                for txbx in child.iter(f"{W}txbxContent"):
                    for tp in txbx.findall(f"{W}p"):
                        textbox_paragraphs.append(tp)
                txt = extract_run_text(child)
                if not txt:
                    continue
                hl_src = rpr_highlight_source(child.find(f"{W}rPr"), yellow_styles) or p_default_hl
                pieces.append((txt, hl_src))
                cur_len += len(txt)
            elif tag in (f"{W}hyperlink", f"{W}smartTag", f"{W}sdt", f"{W}sdtContent", f"{W}fldSimple"):
                walk(child, in_deleted=in_deleted)

    walk(p_elem)
    full_text = "".join(t for t, _ in pieces)

    # Merge contiguous yellow highlight runs (also bridging single whitespace between yellow runs)
    raw_spans: list[dict[str, Any]] = []
    pos = 0
    for txt, hl_src in pieces:
        end = pos + len(txt)
        if hl_src is not None:
            if raw_spans and raw_spans[-1]["end_char"] == pos:
                raw_spans[-1]["end_char"] = end
                raw_spans[-1]["text"] += txt
            elif (
                raw_spans
                and pos > raw_spans[-1]["end_char"]
                and full_text[raw_spans[-1]["end_char"]:pos].strip() == ""
            ):
                bridge = full_text[raw_spans[-1]["end_char"]:pos]
                raw_spans[-1]["end_char"] = end
                raw_spans[-1]["text"] += bridge + txt
            else:
                raw_spans.append({
                    "source": hl_src,
                    "start_char": pos,
                    "end_char": end,
                    "text": txt,
                })
        pos = end

    highlights: list[dict[str, Any]] = []
    for idx, sp in enumerate(raw_spans, 1):
        if not sp["text"].strip():
            continue
        st, ed = sp["start_char"], sp["end_char"]
        highlights.append({
            "span_index": idx,
            "source": sp["source"],
            "start_char": st,
            "end_char": ed,
            "text": sp["text"],
            "left_ctx": full_text[max(0, st - 30):st],
            "right_ctx": full_text[ed:min(len(full_text), ed + 30)],
        })

    return {
        "text": full_text,
        "highlights": highlights,
        "comments": comment_spans,
        "revisions": revisions,
        "_textbox_paragraphs": textbox_paragraphs,
    }


def _extract_table_blocks(
    tbl_elem: ET.Element,
    tbl_prefix: str,
    yellow_styles: set[str],
    comments_map: dict[str, dict[str, str]],
    blocks: list[dict[str, Any]],
    b_idx_ref: list[int],
) -> None:
    """Recursively extract blocks from a table, including nested tables and 3-column instruction cells."""
    for r_i, tr in enumerate(tbl_elem.findall(f"{W}tr")):
        cells = tr.findall(f"{W}tc")
        cell_parsed: list[dict[str, Any]] = []
        nested_tables: list[tuple[int, ET.Element]] = []
        for c_i, tc in enumerate(cells):
            ps = [parse_paragraph(p, yellow_styles, comments_map) for p in tc.findall(f"{W}p")]
            for nt_i, nt in enumerate(tc.findall(f"{W}tbl")):
                nested_tables.append((c_i, nt))
            joined_txt = "\n".join(p["text"] for p in ps if p["text"].strip())
            hls: list[dict[str, Any]] = []
            cmts: list[dict[str, Any]] = []
            revs: list[dict[str, str]] = []
            txbx_ps: list[ET.Element] = []
            for p in ps:
                hls.extend(p["highlights"])
                cmts.extend(p["comments"])
                revs.extend(p["revisions"])
                txbx_ps.extend(p.get("_textbox_paragraphs", []))
            cell_parsed.append({
                "col_idx": c_i,
                "text": joined_txt,
                "highlights": hls,
                "comments": cmts,
                "revisions": revs,
                "_textbox_paragraphs": txbx_ps,
            })

        # Detect table layout where col 0 is E0X and col 1 is target text (col 2+ = optional edit notes/instructions)
        if len(cell_parsed) >= 2 and ITEM_ID_EXACT_RE.match(cell_parsed[0]["text"]):
            eid = ITEM_ID_EXACT_RE.match(cell_parsed[0]["text"]).group(1)
            body_cell = cell_parsed[1]
            extra_notes = [c["text"].strip() for c in cell_parsed[2:] if c["text"].strip()]
            merged_comments = list(body_cell["comments"])
            for note_idx, note_txt in enumerate(extra_notes, 1):
                merged_comments.append({
                    "id": f"tbl_note_{r_i}_{note_idx}",
                    "author": "TableInstructionCol",
                    "text": note_txt,
                    "start_char": 0,
                    "end_char": len(body_cell["text"]),
                })
            blocks.append({
                "block_index": b_idx_ref[0],
                "source_loc": f"{tbl_prefix}.r[{r_i}].c[{body_cell['col_idx']}]",
                "block_type": "table_item",
                "explicit_item_id": eid,
                "text": body_cell["text"],
                "highlights": body_cell["highlights"],
                "comments": merged_comments,
                "revisions": body_cell["revisions"],
                "table_notes": extra_notes,
            })
            b_idx_ref[0] += 1
            for c in cell_parsed:
                for tb_i, tp in enumerate(c.get("_textbox_paragraphs", [])):
                    tp_parsed = parse_paragraph(tp, yellow_styles, comments_map)
                    if tp_parsed["text"].strip() or tp_parsed["highlights"]:
                        blocks.append({
                            "block_index": b_idx_ref[0],
                            "source_loc": f"{tbl_prefix}.r[{r_i}].c[{c['col_idx']}].txbx[{tb_i}]",
                            "block_type": "textbox_paragraph",
                            "text": tp_parsed["text"],
                            "highlights": tp_parsed["highlights"],
                            "comments": tp_parsed["comments"],
                            "revisions": tp_parsed["revisions"],
                        })
                        b_idx_ref[0] += 1
        else:
            for c in cell_parsed:
                if c["text"].strip() or c["highlights"] or c["comments"]:
                    blocks.append({
                        "block_index": b_idx_ref[0],
                        "source_loc": f"{tbl_prefix}.r[{r_i}].c[{c['col_idx']}]",
                        "block_type": "table_cell",
                        "text": c["text"],
                        "highlights": c["highlights"],
                        "comments": c["comments"],
                        "revisions": c["revisions"],
                    })
                    b_idx_ref[0] += 1
                for tb_i, tp in enumerate(c.get("_textbox_paragraphs", [])):
                    tp_parsed = parse_paragraph(tp, yellow_styles, comments_map)
                    if tp_parsed["text"].strip() or tp_parsed["highlights"]:
                        blocks.append({
                            "block_index": b_idx_ref[0],
                            "source_loc": f"{tbl_prefix}.r[{r_i}].c[{c['col_idx']}].txbx[{tb_i}]",
                            "block_type": "textbox_paragraph",
                            "text": tp_parsed["text"],
                            "highlights": tp_parsed["highlights"],
                            "comments": tp_parsed["comments"],
                            "revisions": tp_parsed["revisions"],
                        })
                        b_idx_ref[0] += 1

        for nt_col, nt_elem in nested_tables:
            _extract_table_blocks(
                nt_elem,
                f"{tbl_prefix}.r[{r_i}].c[{nt_col}].ntbl",
                yellow_styles,
                comments_map,
                blocks,
                b_idx_ref,
            )


def _check_sequence_continuity(item_ids: list[str]) -> list[str]:
    nums = []
    for iid in item_ids:
        m = re.match(r"^E(\d{1,3})$", iid)
        if m:
            nums.append(int(m.group(1)))
    if len(nums) < 2:
        return []
    uniq = sorted(set(nums))
    expected = list(range(uniq[0], uniq[-1] + 1))
    missing = [n for n in expected if n not in uniq]
    if missing:
        return [f"Non-contiguous E-item sequence detected; missing index number(s): {missing} (found: {item_ids})."]
    return []


def parse_docx(docx_path: Path, case_id: str = "", input_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    raw_bytes = docx_path.read_bytes()
    doc_sha = sha256_bytes(raw_bytes)
    parser_warnings: list[str] = []

    with zipfile.ZipFile(docx_path, "r") as zf:
        yellow_styles = load_yellow_rstyles(zf)
        comments_map = load_comments(zf)
        doc_root = ET.fromstring(zf.read("word/document.xml"))

    body = doc_root.find(f"{W}body")
    if body is None:
        raise ValueError("Invalid .docx: missing w:body")

    blocks: list[dict[str, Any]] = []
    b_idx_ref = [0]
    t_idx = 0

    def _iter_body_nodes(container: ET.Element):
        for ch in container:
            if ch.tag == f"{W}sdt":
                sc = ch.find(f"{W}sdtContent")
                if sc is not None:
                    yield from _iter_body_nodes(sc)
            else:
                yield ch

    for child in _iter_body_nodes(body):
        if child.tag == f"{W}p":
            parsed = parse_paragraph(child, yellow_styles, comments_map)
            txbx_ps = parsed.pop("_textbox_paragraphs", [])
            if parsed["text"].strip() or parsed["highlights"] or parsed["comments"]:
                blocks.append({
                    "block_index": b_idx_ref[0],
                    "source_loc": f"p[{b_idx_ref[0]}]",
                    "block_type": "paragraph",
                    **parsed,
                })
                b_idx_ref[0] += 1
            for tb_i, tp in enumerate(txbx_ps):
                tp_parsed = parse_paragraph(tp, yellow_styles, comments_map)
                tp_parsed.pop("_textbox_paragraphs", None)
                if tp_parsed["text"].strip() or tp_parsed["highlights"] or tp_parsed["comments"]:
                    blocks.append({
                        "block_index": b_idx_ref[0],
                        "source_loc": f"p[{b_idx_ref[0]}].txbx[{tb_i}]",
                        "block_type": "textbox_paragraph",
                        **tp_parsed,
                    })
                    b_idx_ref[0] += 1
        elif child.tag == f"{W}tbl":
            _extract_table_blocks(child, f"tbl[{t_idx}]", yellow_styles, comments_map, blocks, b_idx_ref)
            t_idx += 1

    # Classify editable_items vs readonly_manifest
    editable_items: list[dict[str, Any]] = []
    readonly_manifest: list[dict[str, Any]] = []
    editable_indices: set[int] = set()

    for idx, blk in enumerate(blocks):
        eid = blk.get("explicit_item_id")
        if not eid:
            m = ITEM_ID_PREFIX_RE.match(blk["text"])
            if m:
                eid = m.group(1) or m.group(2)
        if eid:
            editable_indices.add(idx)
            blk["resolved_item_id"] = eid

    # Fallback: if no E0X prefix found, treat highlighted blocks as H01, H02...
    if not editable_indices:
        h_seq = 1
        for idx, blk in enumerate(blocks):
            if blk["highlights"]:
                editable_indices.add(idx)
                blk["resolved_item_id"] = f"H{h_seq:02d}"
                h_seq += 1
        if editable_indices:
            parser_warnings.append("No explicit E0X IDs found; fell back to highlighted block IDs H01..HN.")

    all_text = "\n".join(b["text"] for b in blocks)
    doc_lang = detect_language(all_text)

    r_seq = 1
    readonly_comments_count = 0
    for idx, blk in enumerate(blocks):
        if idx in editable_indices:
            eid = blk["resolved_item_id"]
            prev_blk = blocks[idx - 1] if idx > 0 else None
            next_blk = blocks[idx + 1] if idx + 1 < len(blocks) else None
            spans = []
            for sp in blk["highlights"]:
                spans.append({
                    "span_id": f"{eid}_H{sp['span_index']}",
                    **sp,
                })
            item_obj: dict[str, Any] = {
                "item_id": eid,
                "block_index": blk["block_index"],
                "source_loc": blk["source_loc"],
                "original_text": blk["text"],
                "original_sha256": sha256_text(blk["text"]),
                "highlights": spans,
                "comments": blk["comments"],
                "revisions": blk["revisions"],
                "must_keep_tokens": extract_all_locks(blk["text"]),
                "context_window": {
                    "prev_tail": (prev_blk["text"][-120:] if prev_blk else ""),
                    "next_head": (next_blk["text"][:120] if next_blk else ""),
                },
            }
            if blk.get("table_notes"):
                item_obj["table_notes"] = blk["table_notes"]
            editable_items.append(item_obj)
        else:
            ro_entry: dict[str, Any] = {
                "block_id": f"R{r_seq:03d}",
                "block_index": blk["block_index"],
                "source_loc": blk["source_loc"],
                "sha256": sha256_text(blk["text"]),
                "preview": blk["text"][:60],
            }
            if blk["comments"]:
                ro_entry["comments"] = blk["comments"]
                readonly_comments_count += len(blk["comments"])
            readonly_manifest.append(ro_entry)
            r_seq += 1

    # Check duplicate IDs & sequence continuity
    seen_ids = [it["item_id"] for it in editable_items]
    if len(seen_ids) != len(set(seen_ids)):
        parser_warnings.append(f"Duplicate editable item IDs detected: {seen_ids}")
    parser_warnings.extend(_check_sequence_continuity(seen_ids))

    if readonly_comments_count > 0:
        parser_warnings.append(
            f"Found {readonly_comments_count} comment(s) attached to unnumbered/read-only paragraphs; review readonly_manifest comments for global editor guidance."
        )

    total_hl = sum(len(it["highlights"]) for it in editable_items)
    total_revs = sum(len(b["revisions"]) for b in blocks)
    if total_revs > 0:
        parser_warnings.append(f"Document contains {total_revs} tracked revision(s); accepted view used.")

    return {
        "case_id": case_id or (input_meta or {}).get("case_id", docx_path.stem),
        "doc_filename": docx_path.name,
        "doc_sha256": doc_sha,
        "lang": doc_lang,
        "input_metadata": input_meta or {},
        "stats": {
            "total_blocks": len(blocks),
            "editable_items": len(editable_items),
            "readonly_blocks": len(readonly_manifest),
            "highlight_spans": total_hl,
            "comments_count": len(comments_map),
            "readonly_comments_count": readonly_comments_count,
            "revisions_count": total_revs,
        },
        "editable_items": editable_items,
        "readonly_manifest": readonly_manifest,
        "parser_warnings": parser_warnings,
    }


def resolve_from_input_json(input_json_path: Path, explicit_docx: str = "") -> tuple[Path, dict[str, Any], dict[str, str], list[str]]:
    """Resolve official input.json relative material.path, common_task, and common_output."""
    input_meta = json.loads(input_json_path.read_text(encoding="utf-8"))
    base_dir = input_json_path.parent
    common_docs: dict[str, str] = {}
    warnings: list[str] = []

    for key, out_key in (("common_task", "common_task_text"), ("common_output", "common_output_text")):
        rel = input_meta.get(key)
        if isinstance(rel, str) and rel.strip():
            cand = (base_dir / rel).resolve()
            if cand.is_file():
                common_docs[out_key] = cand.read_text(encoding="utf-8").strip()
            else:
                warnings.append(f"Referenced {key} file not found: {rel}")

    if explicit_docx:
        docx_path = Path(explicit_docx)
    else:
        mat = input_meta.get("material") or {}
        rel_path = mat.get("path") or ""
        fname = mat.get("filename") or ""
        candidates = []
        if rel_path:
            candidates.append((base_dir / rel_path).resolve())
        if fname:
            candidates.append((base_dir / fname).resolve())
            candidates.append((base_dir / "materials" / fname).resolve())
        docx_path = next((c for c in candidates if c.is_file()), candidates[0] if candidates else Path(""))

    return docx_path, input_meta, common_docs, warnings


def _emit_error_result_json(out_path: Path, case_id: str, error_msg: str) -> None:
    payload = {
        "case_id": case_id or "UNKNOWN_CASE",
        "result": {
            "edited_items": [],
            "replacement_markdown": f"# Error ({case_id or 'UNKNOWN_CASE'})\n\n{error_msg}\n",
            "fidelity_checklist_markdown": f"# Fidelity Verification Checklist ({case_id or 'UNKNOWN_CASE'})\n\nStatus: ERROR — {error_msg}\n",
        },
        "evidence": {
            "doc_filename": "",
            "doc_sha256": "",
            "readonly_blocks_count": 0,
            "readonly_context_unchanged": True,
            "item_evidence": [],
        },
        "status": "ERROR",
        "uncertainties": [f"[PARSE_ERROR] {error_msg}"],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out_path)



def _render_marked_text(orig_text: str, highlights: list[dict[str, Any]]) -> str:
    """Insert non-destructive visual markers 【H1:...】 for Phase 1 display without mutating original_text."""
    if not highlights:
        return ""
    spans: list[tuple[int, int, str]] = []
    n = len(orig_text)
    for i, h in enumerate(highlights, start=1):
        s = h.get("start_char")
        e = h.get("end_char")
        if isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= n:
            spans.append((s, e, f"H{i}"))
    if not spans:
        return ""
    # Sort and drop overlapping spans to avoid broken brackets
    spans.sort(key=lambda x: (x[0], -x[1]))
    clean: list[tuple[int, int, str]] = []
    last_e = -1
    for s, e, tag in spans:
        if s >= last_e:
            clean.append((s, e, tag))
            last_e = e
    out = orig_text
    for s, e, tag in reversed(clean):
        out = out[:s] + f"【{tag}:" + out[s:e] + "】" + out[e:]
    return out


def _compact_locked_anchors(locks: dict[str, Any]) -> list[str]:
    """Render concise, high-signal locked anchors so Phase 1 sees redlines before drafting."""
    lines: list[str] = []
    ns = locks.get("numbers_and_stats") or {}
    nums = (ns.get("numbers") or []) + (ns.get("zh_numerals") or []) + (ns.get("alnum_codes") or [])
    stats = ns.get("stats") or []
    if nums or stats:
        parts = []
        if nums:
            parts.append("nums=" + ", ".join(nums[:16]))
        if stats:
            parts.append("stats=" + ", ".join(stats[:10]))
        lines.append("  - Data/Symbols: " + " | ".join(parts))

    cites = locks.get("citations") or {}
    c_all = [f"[{x}]" for x in (cites.get("numeric_expanded") or [])] + (cites.get("author_year") or [])
    if c_all:
        lines.append("  - Citations (keep bound to claim): " + ", ".join(c_all[:12]))

    mods = locks.get("modalities") or {}
    mod_parts = []
    for tier in ("planned_pending", "hypothetical_illustrative", "hedged_correlational"):
        pres = (mods.get(tier) or {}).get("present") or []
        if pres:
            mod_parts.append(f"{tier}={pres[:6]}")
    if mod_parts:
        lines.append("  - Status/Modality (do NOT upgrade): " + "; ".join(mod_parts))

    dirs = locks.get("directions") or {}
    dir_parts = [f"{k}={v[:5]}" for k in ("INC", "DEC", "NULL") if (v := dirs.get(k))]
    excs = locks.get("exceptions") or []
    if dir_parts or excs:
        dp = " | ".join(dir_parts)
        ep = (" | exceptions=" + ", ".join(excs[:8])) if excs else ""
        lines.append(f"  - Directions/Exceptions: {dp}{ep}".strip())

    scope = locks.get("scope") or {}
    if scope.get("bounded"):
        lines.append("  - Bounded scope (no universal extrapolation): " + ", ".join(scope["bounded"][:6]))
    return lines


def _render_item_md(it: dict[str, Any], *, include_marked: bool = True, ctx_len: int = 85) -> str:
    eid = it.get("item_id", "")
    orig = it.get("original_text", "")
    hls = it.get("highlights") or []
    comments = it.get("comments") or []
    tnotes = it.get("table_notes") or []
    locks = it.get("must_keep_tokens") or {}
    tells = locks.get("ai_tells") or []
    tell_hints = []
    seen_t: set[str] = set()
    for t in tells:
        if isinstance(t, dict):
            rule = t.get("rule") or t.get("type") or ""
            match = t.get("match") or ""
            tok = f"{rule}:{match}" if match else rule
            if tok and tok not in seen_t:
                seen_t.add(tok)
                tell_hints.append(tok)

    header_bits = [f"{len(hls)} yellow highlight(s)"]
    if comments or tnotes:
        header_bits.append(f"{len(comments) + len(tnotes)} editor note(s)")
    if tell_hints:
        header_bits.append(f"regex hints={len(tell_hints)}")
    lines = [f"### {eid} ({' | '.join(header_bits)})"]
    lines.append(f"- **original_text**: {orig}")

    if hls:
        lines.append("- **highlighted_targets (PRIORITY — resolve every yellow span cleanly)**:")
        for i, h in enumerate(hls, start=1):
            sid = h.get("span_id") or f"{eid}_H{i}"
            htxt = (h.get("text") or "").strip()
            lines.append(f"  - `{sid}`: 「{htxt}」")
        if include_marked:
            marked = _render_marked_text(orig, hls)
            if marked:
                lines.append(f"- **marked_preview (visual only)**: {marked}")
    else:
        lines.append("- **highlighted_targets**: None (evaluate editor notes + semantic/structural issues)")

    if comments or tnotes:
        lines.append("- **editor_notes**:")
        for c in comments:
            lines.append(f"  - [Comment] {c}")
        for tn in tnotes:
            lines.append(f"  - [TableNote] {tn}")

    anchors = _compact_locked_anchors(locks)
    if anchors:
        lines.append("- **locked_anchors (MUST preserve)**:")
        lines.extend(anchors)

    if tell_hints:
        lines.append("- **regex_ai_hints (advisory only, NOT a gate)**: " + ", ".join(tell_hints[:8]))

    cw = it.get("context_window") or {}
    prev_t = (cw.get("prev_tail") or cw.get("prev_readonly") or "").strip()
    next_h = (cw.get("next_head") or cw.get("next_readonly") or "").strip()
    if prev_t or next_h:
        p_snip = prev_t[-ctx_len:] if len(prev_t) > ctx_len else prev_t
        n_snip = next_h[:ctx_len] if len(next_h) > ctx_len else next_h
        ctx_parts = []
        if p_snip:
            ctx_parts.append(f"prev=「…{p_snip}」")
        if n_snip:
            ctx_parts.append(f"next=「{n_snip}…」")
        lines.append("- **context**: " + " | ".join(ctx_parts))

    return "\n".join(lines) + "\n"


def write_brief_views(
    result: dict[str, Any],
    brief_p: Path,
    *,
    max_single_chars: int = 7200,
    max_part_chars: int = 6800,
) -> dict[str, Any]:
    """Write DSH-safe (<7200 chars), highlight-first Markdown brief (+ untruncated task_rules.md).
    Never drops original_text, highlighted_targets, editor_notes, or case_specific_instruction.
    """
    instr_raw = result.get("instructions") or {}
    common_task = (instr_raw.get("common_task_text") or "").strip()
    common_out = (instr_raw.get("common_output_text") or "").strip()
    task_rules_p = brief_p.parent / "task_rules.md"
    rules_md_parts = [f"# Full Common Task & Output Rules ({result.get('case_id', '')})\n"]
    if common_task:
        rules_md_parts.append("## Common Task Instruction\n" + common_task + "\n")
    if common_out:
        rules_md_parts.append("## Common Output Requirements\n" + common_out + "\n")
    rules_md = "\n".join(rules_md_parts)
    task_rules_p.parent.mkdir(parents=True, exist_ok=True)
    task_rules_p.write_text(rules_md, encoding="utf-8")

    # Header (always complete, never truncated)
    hdr_lines = [
        f"# Case Brief: {result.get('case_id', '')} (lang={result.get('lang', 'auto')}, items={len(result.get('editable_items') or [])}, highlights={(result.get('stats') or {}).get('highlight_spans', 0)}, readonly={(result.get('stats') or {}).get('readonly_blocks', 0)})",
        "",
        "## Case Instructions (Complete)",
    ]
    for k in ("difficulty", "case_instruction", "case_specific_instruction"):
        v = (instr_raw.get(k) or "").strip()
        if v:
            hdr_lines.append(f"- **{k}**: {v}")

    if common_task or common_out:
        combined_len = len(common_task) + len(common_out)
        if combined_len <= 1600:
            if common_task:
                hdr_lines.append(f"- **common_task_text**: {common_task}")
            if common_out:
                hdr_lines.append(f"- **common_output_text**: {common_out}")
        else:
            hdr_lines.append(
                f"- **common_rules**: Full untruncated common instructions saved to `{task_rules_p}` ({len(rules_md)} chars — read if needed)."
            )

    raw_warns = result.get("parser_warnings") or []
    if raw_warns:
        hdr_lines.append("")
        hdr_lines.append("## Parser Warnings")
        for w in raw_warns[:8]:
            hdr_lines.append(f"- {w}")
    hdr_lines.append("")
    hdr_lines.append("## Editable Segments")
    header_md = "\n".join(hdr_lines) + "\n\n"

    items = result.get("editable_items") or []
    # L0: full view with marked_preview + 85-char context
    item_blocks_l0 = [_render_item_md(it, include_marked=True, ctx_len=85) for it in items]
    full_l0 = header_md + "\n".join(item_blocks_l0)
    if len(full_l0) <= max_single_chars:
        brief_p.write_text(full_l0, encoding="utf-8")
        return {
            "brief_path": str(brief_p),
            "brief_chars": len(full_l0),
            "brief_level": "L0_full",
            "brief_parts": [str(brief_p)],
            "task_rules_path": str(task_rules_p),
            "task_rules_chars": len(rules_md),
        }

    # L1: drop redundant marked_preview (KEEP 100% original_text + highlighted_targets + locked_anchors + editor_notes), trim context to 50 chars
    item_blocks_l1 = [_render_item_md(it, include_marked=False, ctx_len=50) for it in items]
    full_l1 = header_md + "\n".join(item_blocks_l1)
    if len(full_l1) <= max_single_chars:
        brief_p.write_text(full_l1, encoding="utf-8")
        return {
            "brief_path": str(brief_p),
            "brief_chars": len(full_l1),
            "brief_level": "L1_compact",
            "brief_parts": [str(brief_p)],
            "task_rules_path": str(task_rules_p),
            "task_rules_chars": len(rules_md),
        }

    # L2: split cleanly on E0X item boundaries into brief_part1.md, brief_part2.md, ... (each <= max_part_chars)
    parts: list[str] = []
    cur = header_md
    part_idx = 1
    for blk in item_blocks_l1:
        if len(cur) + len(blk) + 2 > max_part_chars and cur.strip() != header_md.strip():
            pp = brief_p.parent / f"brief_part{part_idx}.md"
            pp.write_text(cur, encoding="utf-8")
            parts.append(str(pp))
            part_idx += 1
            cur = f"# Case Brief (Part {part_idx}): {result.get('case_id', '')}\n\n" + blk + "\n"
        else:
            cur += blk + "\n"
    if cur.strip():
        pp = brief_p.parent / f"brief_part{part_idx}.md"
        pp.write_text(cur, encoding="utf-8")
        parts.append(str(pp))

    index_md = (
        header_md
        + f"NOTE: Full brief exceeds {max_single_chars} chars ({len(full_l1)} chars). "
        + "Read EVERY part below in order (never skip any E0X):\n"
        + "\n".join(f"- `{p}`" for p in parts)
        + "\n"
    )
    brief_p.write_text(index_md, encoding="utf-8")
    return {
        "brief_path": str(brief_p),
        "brief_chars": len(index_md),
        "brief_level": "L2_chunked",
        "brief_parts": parts,
        "task_rules_path": str(task_rules_p),
        "task_rules_chars": len(rules_md),
    }


def emit_compact_stdout(payload: dict[str, Any], max_chars: int = 3000) -> str:
    """Serialize payload as valid JSON guaranteed <= max_chars without slicing mid-string."""
    encoded = json.dumps(payload, ensure_ascii=False)
    if len(encoded) <= max_chars:
        return encoded
    trimmed = dict(payload)
    trimmed["truncated"] = True
    for list_key in ("items_preview", "blocking_items", "warn_summary", "parser_warnings"):
        if list_key in trimmed and isinstance(trimmed[list_key], list):
            arr = list(trimmed[list_key])
            while arr and len(json.dumps(trimmed, ensure_ascii=False)) > max_chars:
                arr.pop()
                trimmed[list_key] = arr
    encoded = json.dumps(trimmed, ensure_ascii=False)
    if len(encoded) <= max_chars:
        return encoded
    fallback = {
        "case_id": payload.get("case_id", ""),
        "status": payload.get("status", payload.get("overall_status", "OK")),
        "truncated": True,
        "read_path": payload.get("brief_path") or payload.get("full_report_path") or payload.get("out_json", ""),
    }
    return json.dumps(fallback, ensure_ascii=False)


def main() -> int:
    ap = argparse.ArgumentParser(description="Parse targeted .docx manuscript into extracted_case.json + extracted_brief.md")
    ap.add_argument("--docx", default="", help="Path to source .docx file (optional if --input-json provides material.path)")
    ap.add_argument("--input-json", default="", help="Path to official case input.json")
    ap.add_argument("--case-id", default="", help="Optional override for case_id")
    ap.add_argument("--out", required=True, help="Output path for extracted_case.json")
    ap.add_argument("--brief-out", default="", help="Output path for highlight-first DSH-safe extracted_brief.md (defaults to sibling extracted_brief.md)")
    ap.add_argument("--slim-out", default="", help="Deprecated alias for --brief-out (kept for backward compatibility)")
    ap.add_argument("--emit-error-result", default="", help="Optional result.json path to write structured ERROR payload if parsing fails")
    args = ap.parse_args()

    input_meta: dict[str, Any] = {}
    common_docs: dict[str, str] = {}
    resolve_warnings: list[str] = []
    try:
        if args.input_json and Path(args.input_json).is_file():
            docx_path, input_meta, common_docs, resolve_warnings = resolve_from_input_json(Path(args.input_json), args.docx)
        elif args.docx:
            docx_path = Path(args.docx)
        else:
            raise ValueError("Provide --docx or an existing --input-json with material.path.")

        if not docx_path.is_file():
            raise FileNotFoundError(f"Source .docx not found: {docx_path}")

        result = parse_docx(docx_path, case_id=args.case_id, input_meta=input_meta)
        result["parser_warnings"].extend(resolve_warnings)
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        if args.emit_error_result:
            cid = args.case_id or input_meta.get("case_id", "")
            _emit_error_result_json(Path(args.emit_error_result), cid, err_msg)
        print(f"ERROR: {err_msg}", file=sys.stderr)
        return 2

    # Verify material.sha256 if present in official input.json
    expected_sha = (input_meta.get("material") or {}).get("sha256", "")
    if expected_sha:
        matched = result["doc_sha256"].lower() == expected_sha.lower()
        result["expected_sha256"] = expected_sha
        result["sha256_verified"] = matched
        if not matched:
            result["parser_warnings"].append(
                f"SHA-256 mismatch: expected {expected_sha}, got {result['doc_sha256']}."
            )

    # Propagate official instructions from input.json and common/ files
    result["instructions"] = {
        "case_instruction": input_meta.get("instruction", ""),
        "case_specific_instruction": input_meta.get("case_specific_instruction", ""),
        "difficulty": input_meta.get("difficulty", ""),
        "common_task_text": common_docs.get("common_task_text", ""),
        "common_output_text": common_docs.get("common_output_text", ""),
    }

    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    brief_arg = args.brief_out or args.slim_out
    brief_p = Path(brief_arg) if brief_arg else (out_p.parent / "extracted_brief.md")
    brief_meta = write_brief_views(result, brief_p)

    stdout_payload = {
        "status": "OK",
        "case_id": result["case_id"],
        "lang": result["lang"],
        "item_count": result["stats"]["editable_items"],
        "highlight_spans": result["stats"]["highlight_spans"],
        "readonly_blocks": result["stats"]["readonly_blocks"],
        "parser_warnings_count": len(result["parser_warnings"]),
        "full_path": str(out_p),
        "brief_path": brief_meta["brief_path"],
        "brief_level": brief_meta["brief_level"],
        "brief_chars": brief_meta["brief_chars"],
        "brief_parts": brief_meta["brief_parts"],
        "task_rules_path": brief_meta["task_rules_path"],
        "items_preview": [
            {
                "id": it["item_id"],
                "chars": len(it["original_text"]),
                "hl": len(it.get("highlights") or []),
                "notes": bool(it.get("comments") or it.get("table_notes")),
                "tells": len((it.get("must_keep_tokens") or {}).get("ai_tells") or []),
            }
            for it in result["editable_items"]
        ],
    }
    print(emit_compact_stdout(stdout_payload, max_chars=3000))
    return 0


if __name__ == "__main__":
    sys.exit(main())
