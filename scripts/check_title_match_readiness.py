#!/usr/bin/env python3
"""封面大字与标题差异题（img_text_matches_title）只读准入核验（2026-12-15 加，P4）。

只读：--db 模式只对生产库发 SELECT（经 Supabase REST），绝不 INSERT / UPDATE / DDL，也不打印 note_id 或标题原文。
公开输出只含项目代号与汇总计数。

用法:
    python scripts/check_title_match_readiness.py --selftest   # 离线自检（CI 跑这一条）
    python scripts/check_title_match_readiness.py --db         # 只读统计生产库（要 SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY）

准入判据（三条全满足才判 READY_AFTER_W62）:
  · 有效带字样本（不一样 + 一样或差不多）>= 150；
  · 少数类（不一样 或 一样或差不多 里少的那一类）占有效带字样本 >= 15%；
  · source_invalid 占本题全部行 < 15%。
注意：W-62 单双号留出实验到 2027-02-08 结束；READY_AFTER_W62 只表示「到期后」可以做 1 行 YAML 改动，
把 img_text_matches_title 移进 surfaced_questions（无需重跑历史图片、0 元即时生效），本轮不提前改 surfaced_questions。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BANK_VERSION = "fi-v0.3"
QUESTION_ID = "img_text_matches_title"
RUN_TAG = "img-primary"
LABELS = ("不一样", "一样或差不多", "没有字")
TEXT_VALUES = ("不一样", "一样或差不多")
EXCLUDED_INVALID = frozenset({"source_invalid", "no_title", "project_excluded", "cover_unconfirmed"})
MIN_TEXT_SAMPLES = 150
MIN_MINORITY_SHARE = 0.15
MAX_SOURCE_INVALID_RATE = 0.15
VERDICT_READY = "READY_AFTER_W62"
VERDICT_NOT_READY = "NOT_READY"
W62_FREEZE_UNTIL = "2027-02-08"
READY_NOTE = ("READY_AFTER_W62：须待 2027-02-08 W-62 留出期结束后，再做 1 行 YAML 改动把 "
              "img_text_matches_title 移入 surfaced_questions，无需重跑历史图片、0 元即时生效。")
NOT_READY_NOTE = "NOT_READY：暂不放到写手可见字段集，继续积累 fi-v0.3 只读样本。"


def _record_valid(rec: dict) -> tuple[bool, str]:
    """一条答案记录 → (是否有效, 排除原因代码)。"""
    answer = rec.get("answer")
    why = str(rec.get("invalid_reason") or "").strip()
    if rec.get("project_excluded"):
        return False, "project_excluded"
    if rec.get("cover_unconfirmed"):
        return False, "cover_unconfirmed"
    if why:
        return False, why
    if answer not in TEXT_VALUES and answer != "没有字":
        return False, "answer_missing" if answer is None else "answer_out_of_vocab"
    return True, ""


def summarize(records, labels=()) -> dict:
    """纯函数：records = [{note_id, answer, invalid_reason, project_id, project_excluded, cover_unconfirmed}]；
    labels = [{note_id, project_id, y}]（v_l2_labels）。返回汇总与 2×2。"""
    records = list(records or [])
    label_by_note = {str(r.get("note_id")): r for r in (labels or ()) if r.get("note_id")}
    counts = {v: 0 for v in LABELS}
    invalid_counts: dict[str, int] = {}
    valid = 0
    source_invalid = 0
    table: dict[str, dict[str, dict[str, int]]] = {}
    for rec in records:
        why_raw = str(rec.get("invalid_reason") or "").strip()
        if why_raw == "source_invalid":
            source_invalid += 1
        ok, why = _record_valid(rec)
        if not ok:
            invalid_counts[why] = invalid_counts.get(why, 0) + 1
            continue
        valid += 1
        answer = rec["answer"]
        counts[answer] += 1
        lab = label_by_note.get(str(rec.get("note_id")))
        if lab is not None and lab.get("y") in (0, 1):
            project = str(lab.get("project_id") or rec.get("project_id") or "?")
            cell = table.setdefault(project, {}).setdefault(answer, {"爆+大爆": 0, "趴": 0})
            cell["爆+大爆" if int(lab["y"]) == 1 else "趴"] += 1
    text_samples = counts["不一样"] + counts["一样或差不多"]
    minority = min(counts["不一样"], counts["一样或差不多"]) if text_samples else 0
    minority_share = (minority / text_samples) if text_samples else 0.0
    total_rows = len(records)
    source_invalid_rate = (source_invalid / total_rows) if total_rows else 0.0
    reasons = []
    if text_samples < MIN_TEXT_SAMPLES:
        reasons.append(f"有效带字样本 {text_samples} < {MIN_TEXT_SAMPLES}")
    if minority_share < MIN_MINORITY_SHARE:
        reasons.append(f"少数类占比 {minority_share:.4f} < {MIN_MINORITY_SHARE:.2f}")
    if not (source_invalid_rate < MAX_SOURCE_INVALID_RATE):
        reasons.append(f"source_invalid 占比 {source_invalid_rate:.4f} >= {MAX_SOURCE_INVALID_RATE:.2f}")
    ready = not reasons
    return {
        "bank_version": BANK_VERSION,
        "question_id": QUESTION_ID,
        "total_rows": total_rows,
        "valid_samples": valid,
        "text_samples": text_samples,
        "counts": counts,
        "shares": {v: (counts[v] / valid if valid else 0.0) for v in LABELS},
        "minority": minority,
        "minority_share": minority_share,
        "source_invalid": source_invalid,
        "source_invalid_rate": source_invalid_rate,
        "invalid_counts": dict(sorted(invalid_counts.items())),
        "table": {p: table[p] for p in sorted(table)},
        "verdict": VERDICT_READY if ready else VERDICT_NOT_READY,
        "failed_reasons": reasons,
        "note": READY_NOTE if ready else NOT_READY_NOTE,
        "w62_freeze_until": W62_FREEZE_UNTIL,
    }


def format_report(report: dict) -> str:
    c = report["counts"]
    lines = [
        f"封面大字与标题差异题只读核验（{report['bank_version']} / {report['question_id']}）",
        f"全部行：{report['total_rows']}；有效样本：{report['valid_samples']}；有效带字样本（不一样 + 一样或差不多）：{report['text_samples']}",
        f"分布：不一样={c['不一样']}（{report['shares']['不一样']:.1%}），一样或差不多={c['一样或差不多']}（{report['shares']['一样或差不多']:.1%}），"
        f"没有字={c['没有字']}（{report['shares']['没有字']:.1%}）",
        f"少数类占比：{report['minority_share']:.1%}（门槛 >= {MIN_MINORITY_SHARE:.0%}）；"
        f"source_invalid：{report['source_invalid']}（{report['source_invalid_rate']:.1%}，门槛 < {MAX_SOURCE_INVALID_RATE:.0%}）",
    ]
    if report["invalid_counts"]:
        lines.append("排除计数：" + "、".join(f"{k}={v}" for k, v in report["invalid_counts"].items()))
    if report["table"]:
        lines.append("各项目 2×2（爆+大爆 vs 趴）：")
        for project, by_value in report["table"].items():
            parts = []
            for value in LABELS:
                cell = by_value.get(value)
                if cell:
                    parts.append(f"{value} 爆+大爆={cell['爆+大爆']} 趴={cell['趴']}")
            lines.append(f"  {project}: " + "；".join(parts))
    lines.append(f"判定：{report['verdict']}" + (f"（未过：{'；'.join(report['failed_reasons'])}）" if report["failed_reasons"] else ""))
    lines.append(report["note"])
    return "\n".join(lines)


def _fetch_all(client, schema: str, table: str, columns: str, page: int = 1000, **filters):
    """只读翻页拉全一张表 / 视图（PostgREST 服务端有 max-rows 上限，按空页停）。"""
    out = []
    offset = 0
    while True:
        q = client.schema(schema).table(table).select(columns)
        for key, value in filters.items():
            q = q.eq(key, value)
        rows = q.range(offset, offset + page - 1).execute().data or []
        if not rows:
            break
        out.extend(rows)
        offset += len(rows)
    return out


def load_from_db(client) -> tuple[list[dict], list[dict]]:
    """只读加载：note_feature_answers（本题 fi-v0.3 img-primary）+ v_first_image_features 排除标记 + v_l2_labels。"""
    answers = _fetch_all(client, "truth_vault", "note_feature_answers", "subject_id, answer, invalid_reason",
                         question_id=QUESTION_ID, bank_version=BANK_VERSION, run_tag=RUN_TAG,
                         subject_type="note")
    features = _fetch_all(client, "truth_vault", "v_first_image_features",
                          "note_id, project_id, cover_unconfirmed, project_excluded, bank_version", page=1000)
    feat_by_note = {str(r.get("note_id")): r for r in features if r.get("note_id")}
    labels = _fetch_all(client, "truth_vault", "v_l2_labels", "note_id, project_id, y", page=1000)
    label_by_note = {str(r.get("note_id")): r for r in labels if r.get("note_id")}
    records = []
    for a in answers:
        nid = str(a.get("subject_id") or "")
        feat = feat_by_note.get(nid) or {}
        lab = label_by_note.get(nid) or {}
        records.append({
            "note_id": nid,
            "answer": a.get("answer"),
            "invalid_reason": a.get("invalid_reason"),
            "project_id": feat.get("project_id") or lab.get("project_id") or "",
            "project_excluded": bool(feat.get("project_excluded")),
            "cover_unconfirmed": bool(feat.get("cover_unconfirmed")),
        })
    return records, labels


# ── 离线自检 ────────────────────────────────────────────────────────────

def selftest() -> None:
    # 1) 空表
    r = summarize([])
    assert r["valid_samples"] == 0 and r["verdict"] == VERDICT_NOT_READY and r["text_samples"] == 0
    # 2) 分桶 + 排除 source_invalid / no_title / project_excluded / cover_unconfirmed
    recs = [
        {"note_id": "n1", "answer": "不一样", "invalid_reason": None},
        {"note_id": "n2", "answer": "一样或差不多", "invalid_reason": None},
        {"note_id": "n3", "answer": "没有字", "invalid_reason": None},
        {"note_id": "n4", "answer": None, "invalid_reason": "source_invalid"},
        {"note_id": "n5", "answer": None, "invalid_reason": "no_title"},
        {"note_id": "n6", "answer": None, "invalid_reason": "inconsistent:text_kind_without_text"},
        {"note_id": "n7", "answer": "不一样", "invalid_reason": None, "project_excluded": True},
        {"note_id": "n8", "answer": "不一样", "invalid_reason": None, "cover_unconfirmed": True},
        {"note_id": "n9", "answer": "不一样", "invalid_reason": "project_excluded"},
        {"note_id": "n10", "answer": "不一样", "invalid_reason": "cover_unconfirmed"},
    ]
    r = summarize(recs)
    assert r["total_rows"] == 10 and r["valid_samples"] == 3
    assert r["counts"] == {"不一样": 1, "一样或差不多": 1, "没有字": 1}
    assert r["source_invalid"] == 1 and abs(r["source_invalid_rate"] - 0.1) < 1e-9
    assert r["invalid_counts"] == {"cover_unconfirmed": 2, "inconsistent:text_kind_without_text": 1,
                                   "no_title": 1, "project_excluded": 2, "source_invalid": 1}
    # 3) 准入边界：150 / 15% / <15%
    def build(n_diff, n_same, n_none=0, n_src=0):
        out = []
        for i in range(n_diff):
            out.append({"note_id": f"d{i}", "answer": "不一样", "invalid_reason": None})
        for i in range(n_same):
            out.append({"note_id": f"s{i}", "answer": "一样或差不多", "invalid_reason": None})
        for i in range(n_none):
            out.append({"note_id": f"x{i}", "answer": "没有字", "invalid_reason": None})
        for i in range(n_src):
            out.append({"note_id": f"v{i}", "answer": None, "invalid_reason": "source_invalid"})
        return out
    assert summarize(build(127, 22))["verdict"] == VERDICT_NOT_READY, "149 带字样本不够"
    at = summarize(build(127, 23))
    assert at["text_samples"] == 150 and at["verdict"] == VERDICT_READY, "150 / 15.33% 过线"
    assert summarize(build(128, 22))["verdict"] == VERDICT_NOT_READY, "22/150=14.67% 少数类不够"
    src15 = summarize(build(127, 23, n_src=26))                 # 26/(150+26)=14.77% < 15%
    assert src15["verdict"] == VERDICT_READY, src15["source_invalid_rate"]
    src_eq = summarize(build(127, 23, n_src=27))                # 27/177=15.25% >= 15%
    assert src_eq["verdict"] == VERDICT_NOT_READY, src_eq["source_invalid_rate"]
    # 没有字 不进「有效带字样本」，但算有效样本
    r = summarize(build(127, 23, n_none=50))
    assert r["valid_samples"] == 200 and r["text_samples"] == 150 and r["verdict"] == VERDICT_READY
    # 4) 2×2 聚合（按项目、按取值、爆+大爆 y=1 vs 趴 y=0）
    recs = [
        {"note_id": "n1", "answer": "不一样", "invalid_reason": None, "project_id": "P1"},
        {"note_id": "n2", "answer": "不一样", "invalid_reason": None, "project_id": "P1"},
        {"note_id": "n3", "answer": "一样或差不多", "invalid_reason": None, "project_id": "P1"},
        {"note_id": "n4", "answer": "没有字", "invalid_reason": None, "project_id": "P2"},
    ]
    labels = [
        {"note_id": "n1", "project_id": "P1", "y": 1},
        {"note_id": "n2", "project_id": "P1", "y": 0},
        {"note_id": "n3", "project_id": "P1", "y": 0},
        {"note_id": "n4", "project_id": "P2", "y": 1},
    ]
    r = summarize(recs, labels)
    assert r["table"]["P1"]["不一样"] == {"爆+大爆": 1, "趴": 1}
    assert r["table"]["P1"]["一样或差不多"] == {"爆+大爆": 0, "趴": 1}
    assert r["table"]["P2"]["没有字"] == {"爆+大爆": 1, "趴": 0}
    # 5) 文案与冻结边界
    assert VERDICT_READY == "READY_AFTER_W62" and W62_FREEZE_UNTIL == "2027-02-08"
    assert "2027-02-08" in READY_NOTE and "surfaced_questions" in READY_NOTE
    text = format_report(at)
    assert "判定：READY_AFTER_W62" in text and "2027-02-08" in text
    assert "判定：NOT_READY" in format_report(summarize(build(128, 22)))
    print("check_title_match_readiness selftest: PASS")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="封面大字与标题差异题只读准入核验")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--selftest", action="store_true", help="离线自检（不连库）")
    g.add_argument("--db", action="store_true", help="只读统计生产库（输出仅项目代号与汇总计数）")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import _common  # noqa: E402 — 延迟导入：--selftest 不依赖第三方库
    client = _common.get_supabase_client()
    records, labels = load_from_db(client)
    report = summarize(records, labels)
    print(format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
