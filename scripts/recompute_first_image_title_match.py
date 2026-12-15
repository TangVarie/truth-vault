#!/usr/bin/env python3
"""封面大字与标题差异题（fi-v0.3 img_text_matches_title）0 元原地重算（D-229, U6）。

背景：21/22 个项目的 mapping 是 title_extraction: markers（标题嵌在 notes.raw_content
的「【标题】…【正文】…」/「标题：…\\n正文：…」里，notes.title 恒为 NULL），旧
first_image_pass.py 只把 cand["title"] 传给 first_image.assemble，导致所有带字封面
被判成 invalid_reason='no_title'、有效带字样本恒为 0。

本脚本用库里已落盘的 img_main_text（模型抄出的封面大字）+ notes.raw_content 按
mapping 切出的标题，只读重算 img_text_matches_title 并原地回填 no_title 行：

  · 0 模型调用、0 飞书下载、0 SQL 迁移；
  · 绝不改 surfaced_questions（W-62 留出冻结至 2027-02-08）；
  · 只打印汇总计数，不打印帖子标题 / 封面文字 / raw_content 原文。

用法:
    python scripts/recompute_first_image_title_match.py --selftest   # 离线自检
    python scripts/recompute_first_image_title_match.py --dry-run    # 只读统计可救回篇数
    python scripts/recompute_first_image_title_match.py --apply      # 写回重算结果
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import first_image as FI  # noqa: E402
import first_image_pass as FIP  # noqa: E402

BANK_VERSION = FIP.BANK_VERSION
RUN_TAG = FIP.RUN_TAG
QID_MAIN = "img_main_text"
QID_MATCH = "img_text_matches_title"
NO_TITLE = FI.INVALID_NO_TITLE
LABELS = ("不一样", "一样或差不多", "没有字")


def compute_recompute(answers: list[dict], notes_by_id: dict, *, mode_cache: dict | None = None) -> dict:
    """纯函数：返回可修复列表与统计。

    answers: note_feature_answers 行（需含 subject_id, question_id, answer, invalid_reason、
             以及命中行的 question_version / extractor / run_tag）。
    notes_by_id: {note_id: {project_id, title, raw_content}}。
    """
    mains: dict[str, str] = {}
    targets: dict[str, dict] = {}
    for r in answers or ():
        nid = str(r.get("subject_id") or "")
        if not nid:
            continue
        qid = r.get("question_id")
        if qid == QID_MAIN:
            if r.get("answer") is not None and not str(r.get("invalid_reason") or "").strip():
                mains[nid] = str(r["answer"])
        elif qid == QID_MATCH and str(r.get("invalid_reason") or "").strip() == NO_TITLE:
            targets[nid] = {
                "question_version": r.get("question_version", 1),
                "extractor": r.get("extractor", FIP.CODE_EXTRACTOR),
                "run_tag": r.get("run_tag", RUN_TAG),
                "bank_version": r.get("bank_version", BANK_VERSION),
            }
    mode_cache = {} if mode_cache is None else mode_cache
    fixes: list[dict] = []
    still_no_title = 0
    distribution = {label: 0 for label in LABELS}
    for nid in sorted(targets):
        meta = targets[nid]
        note = notes_by_id.get(nid)
        main = mains.get(nid)
        if not isinstance(note, dict) or main is None:
            still_no_title += 1
            continue
        title = FIP.resolve_note_title(
            str(note.get("project_id") or ""), note.get("title"), note.get("raw_content"),
            mode_cache=mode_cache)
        if not title:
            still_no_title += 1
            continue
        ans, why, _grey = FI.text_matches_title(main, title)
        if why or ans not in LABELS:
            still_no_title += 1
            continue
        distribution[ans] += 1
        fixes.append({
            "subject_type": "note", "subject_id": nid, "question_id": QID_MATCH,
            "question_version": int(meta["question_version"] or 1),
            "bank_version": meta["bank_version"], "extractor": meta["extractor"],
            "run_tag": meta["run_tag"], "answer": ans,
        })
    return {"scanned_no_title": len(targets), "fixed": len(fixes), "fixes": fixes,
            "still_no_title": still_no_title, "distribution": distribution}


def fetch_answers(sb, page: int = 1000) -> list[dict]:
    rows: list[dict] = []
    off = 0
    while True:
        res = (sb.schema("truth_vault").table("note_feature_answers")
               .select("subject_type, subject_id, question_id, question_version, bank_version, extractor, run_tag, answer, invalid_reason")
               .eq("subject_type", "note").eq("bank_version", BANK_VERSION).eq("run_tag", RUN_TAG)
               .in_("question_id", [QID_MAIN, QID_MATCH]).order("subject_id")
               .range(off, off + page - 1).execute())
        chunk = res.data or []
        if not chunk:
            break
        rows.extend(chunk)
        off += len(chunk)
    return rows


def fetch_notes(sb, note_ids: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    ids = sorted({str(n) for n in note_ids if n})
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        res = (sb.schema("truth_vault").table("notes")
               .select("note_id, project_id, title, raw_content")
               .in_("note_id", chunk).execute())
        for n in res.data or []:
            nid = str(n.get("note_id") or "")
            if nid:
                out[nid] = n
    return out


def apply_fixes(sb, fixes: list[dict]) -> int:
    written = 0
    for fix in fixes:
        (sb.schema("truth_vault").table("note_feature_answers")
         .update({"answer": fix["answer"], "invalid_reason": None})
         .eq("subject_type", fix["subject_type"]).eq("subject_id", fix["subject_id"])
         .eq("question_id", fix["question_id"]).eq("question_version", fix["question_version"])
         .eq("extractor", fix["extractor"]).eq("run_tag", fix["run_tag"])
         .eq("bank_version", fix["bank_version"]).execute())
        written += 1
    return written


def format_summary(res: dict, *, applied: int | None = None) -> str:
    dist = res["distribution"]
    lines = [
        "封面大字与标题差异题 0 元重算（fi-v0.3 / img_text_matches_title）",
        f"扫描 no_title={res['scanned_no_title']} | 切出标题并修复={res['fixed']} | 仍缺标题={res['still_no_title']}",
        f"新分布：不一样={dist['不一样']} / 一样或差不多={dist['一样或差不多']} / 没有字={dist['没有字']}",
    ]
    if applied is not None:
        lines.append(f"已回填（--apply）：{applied} 行（surfaced_questions 未动，W-62 冻结至 2027-02-08）")
    return "\n".join(lines)


def run_selftest() -> None:
    answers = [
        # 1) markers 项目：两张带字封面，应分别救成「一样或差不多」与「不一样」
        {"subject_type": "note", "subject_id": "n1", "question_id": QID_MAIN, "answer": "夏日防晒实测", "invalid_reason": None,
         "question_version": 1, "extractor": "llm:test", "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        {"subject_type": "note", "subject_id": "n1", "question_id": QID_MATCH, "answer": None, "invalid_reason": NO_TITLE,
         "question_version": 1, "extractor": FIP.CODE_EXTRACTOR, "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        {"subject_type": "note", "subject_id": "n2", "question_id": QID_MAIN, "answer": "完全无关的大字", "invalid_reason": None,
         "question_version": 1, "extractor": "llm:test", "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        {"subject_type": "note", "subject_id": "n2", "question_id": QID_MATCH, "answer": None, "invalid_reason": NO_TITLE,
         "question_version": 1, "extractor": FIP.CODE_EXTRACTOR, "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        # 2) column 项目：独立列标题
        {"subject_type": "note", "subject_id": "n3", "question_id": QID_MAIN, "answer": "独立列标题", "invalid_reason": None,
         "question_version": 1, "extractor": "llm:test", "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        {"subject_type": "note", "subject_id": "n3", "question_id": QID_MATCH, "answer": None, "invalid_reason": NO_TITLE,
         "question_version": 1, "extractor": FIP.CODE_EXTRACTOR, "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        # 3) 冒号写法 + 未知项目回退 markers
        {"subject_type": "note", "subject_id": "n4", "question_id": QID_MAIN, "answer": "标题写法测试", "invalid_reason": None,
         "question_version": 1, "extractor": "llm:test", "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        {"subject_type": "note", "subject_id": "n4", "question_id": QID_MATCH, "answer": None, "invalid_reason": NO_TITLE,
         "question_version": 1, "extractor": FIP.CODE_EXTRACTOR, "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
        # 4) 没有 img_main_text：保持 no_title
        {"subject_type": "note", "subject_id": "n5", "question_id": QID_MATCH, "answer": None, "invalid_reason": NO_TITLE,
         "question_version": 1, "extractor": FIP.CODE_EXTRACTOR, "run_tag": RUN_TAG, "bank_version": BANK_VERSION},
    ]
    notes = {
        "n1": {"project_id": "HATHERINE_phase1", "title": None, "raw_content": "【标题】夏日防晒实测\n【正文】正文内容"},
        "n2": {"project_id": "HATHERINE_phase1", "title": None, "raw_content": "【标题】夏日防晒实测\n【正文】正文内容"},
        "n3": {"project_id": "TGV_phase1", "title": "独立列标题", "raw_content": "正文内容"},
        "n4": {"project_id": "TEST_unknown", "title": None, "raw_content": "标题：标题写法测试\n正文：正文内容"},
        "n5": {"project_id": "HATHERINE_phase1", "title": None, "raw_content": "【标题】无主文本\n【正文】正文"},
    }
    res = compute_recompute(answers, notes)
    assert res["scanned_no_title"] == 5 and res["fixed"] == 4 and res["still_no_title"] == 1, res
    by_id = {f["subject_id"]: f["answer"] for f in res["fixes"]}
    assert by_id == {"n1": "一样或差不多", "n2": "不一样", "n3": "一样或差不多", "n4": "一样或差不多"}, by_id
    assert res["distribution"] == {"不一样": 1, "一样或差不多": 3, "没有字": 0}
    text = format_summary(res)
    assert "扫描 no_title=5" in text and "切出标题并修复=4" in text and "仍缺标题=1" in text
    print("recompute_first_image_title_match selftest: PASS")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="封面大字与标题差异题 0 元只读重算 / 回填")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--selftest", action="store_true", help="离线自检（不连库）")
    g.add_argument("--dry-run", action="store_true", help="只读统计可救回篇数与新分布（0 写库）")
    g.add_argument("--apply", action="store_true", help="写回重算后的 img_text_matches_title 行")
    args = ap.parse_args(argv)
    if args.selftest:
        run_selftest()
        return 0
    from _common import get_supabase_client
    sb = get_supabase_client()
    answers = fetch_answers(sb)
    target_ids = [str(r.get("subject_id") or "") for r in answers
                  if r.get("question_id") == QID_MATCH and str(r.get("invalid_reason") or "").strip() == NO_TITLE]
    notes = fetch_notes(sb, target_ids)
    res = compute_recompute(answers, notes)
    applied = None
    if args.apply and res["fixes"]:
        applied = apply_fixes(sb, res["fixes"])
    print(format_summary(res, applied=applied))
    return 0


if __name__ == "__main__":
    sys.exit(main())
