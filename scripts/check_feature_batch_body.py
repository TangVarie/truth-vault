#!/usr/bin/env python3
"""
check_feature_batch_body.py — Task L 专项离线回归 (特征标注按待办取当前批正文 + 不变量守卫)。
纯内存假件运行，零联网、零数据库连接、零付费模型调用、零 DDL。
"""
from __future__ import annotations

from collections import Counter
import json
import logging
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from _common import content_sha, is_gateway_filtered
import annotate_feature_pass as A
from check_feature_failure_recovery import Query, Store, good_llm
import count_unannotated_features as C
import feature_bank as F


def _canonical_writes(store: Store) -> tuple[list, list]:
    answers = sorted(
        (
            r["subject_id"],
            r["question_id"],
            r.get("question_version"),
            r.get("bank_version"),
            r.get("bank_sha256"),
            r.get("extractor"),
            r.get("run_tag"),
            r.get("answer"),
            r.get("invalid_reason"),
        )
        for r in store.rows["note_feature_answers"]
    )
    raw_feats = sorted(
        (
            r["note_id"],
            r.get("title_len"),
            r.get("body_len"),
            r.get("hashtag_count"),
            r.get("mention_count"),
            r.get("extractor_version"),
        )
        for r in store.rows["note_features"]
    )
    return answers, raw_feats


def _build_corpus_store(total_notes: int, todo_k: int) -> Store:
    db = Store()
    base = db.rows["notes"][0]
    db.rows["notes"] = [
        dict(base, note_id=f"AUDIT_{i:05d}", raw_content="合成样本句子。" * 100)
        for i in range(total_notes)
    ]
    db.rows["note_feature_answers"] = [
        {
            "subject_type": "note",
            "subject_id": r["note_id"],
            "question_id": A.DONE_MARKER_QUESTION,
            "extractor": "llm:synthetic",
            "run_tag": "primary",
            "question_version": 1,
        }
        for r in db.rows["notes"][:-todo_k]
    ]
    return db


def _run_instrumented_batches(db: Store, budget: int, *, force_legacy: bool = False) -> tuple[Counter, int]:
    stats: Counter[str] = Counter()
    base_exec = Query.execute
    base_sel = Query.select

    def _sel(self, *args, **kw):
        self.fields = args[0] if args else ""
        return base_sel(self, *args, **kw)

    def _exec(self):
        out = base_exec(self)
        if hasattr(self, "fields"):
            stats["reads"] += 1
            stats["body_rows" if "raw_content" in str(self.fields) else "other_rows"] += len(out.data)
        return out

    calls: list[int] = []
    rem = budget
    saved_fetch = A.fetch_notes
    if force_legacy:
        A.fetch_notes = lambda sb, pid: saved_fetch(sb, pid)
    try:
        with tempfile.TemporaryDirectory() as tmp, \
             patch.dict(os.environ, ANTHROPIC_API_KEY="synthetic", FEATURE_MODEL="synthetic"), \
             patch.object(A, "get_supabase_client", return_value=db), \
             patch.object(A, "load_mapping", return_value={"title_extraction": "column"}), \
             patch.object(A, "_llm", side_effect=good_llm(calls)), \
             patch.object(C, "get_supabase_client", return_value=db), \
             patch.object(Query, "select", _sel), \
             patch.object(Query, "execute", _exec):
            while rem > 0 and C.count_remaining("AUDIT") > 0:
                rc = A.main(["AUDIT", "--qps", "0", "--limit", "2", "--failed-queue", f"{tmp}/failed.jsonl"])
                assert rc == 0
                rem -= 2
            assert C.count_remaining("AUDIT") == 0
    finally:
        A.fetch_notes = saved_fetch
    return stats, len(calls)


def check_batch_only_body_reads() -> None:
    # 1. 1,000 篇含 24 待办 (12 批 × 2): 正文读取 12,000 -> 24 (-99.8%), 模型调用 144 次与写入集合 100% 一致
    db_legacy = _build_corpus_store(1000, 24)
    st_leg, calls_leg = _run_instrumented_batches(db_legacy, 24, force_legacy=True)
    assert st_leg["body_rows"] == 12000 and calls_leg == 144, (st_leg, calls_leg)

    db_pruned = _build_corpus_store(1000, 24)
    st_opt, calls_opt = _run_instrumented_batches(db_pruned, 24, force_legacy=False)
    assert st_opt["body_rows"] == 24 and calls_opt == 144, (st_opt, calls_opt)
    assert _canonical_writes(db_pruned) == _canonical_writes(db_legacy), "1000 篇写入集合必须逐行一致"

    # 2. 5,000 篇含 24 待办 (12 批 × 2): 正文读取 60,000 -> 24 (-99.96%), 模型调用仍为 144 次
    db_5k = _build_corpus_store(5000, 24)
    st_5k, calls_5k = _run_instrumented_batches(db_5k, 24, force_legacy=False)
    assert st_5k["body_rows"] == 24 and calls_5k == 144, (st_5k, calls_5k)

    # 3. 0 待办时: 0 次正文读取、0 次模型调用
    st_zero, calls_zero = _run_instrumented_batches(db_pruned, 24, force_legacy=False)
    assert st_zero["body_rows"] == 0 and calls_zero == 0, (st_zero, calls_zero)

    # 4. 异常兜底: 按批取正文失败时自动退回全表扫描，按旧标记幂等完成
    db_fb = _build_corpus_store(20, 2)
    calls_fb: list[int] = []
    with tempfile.TemporaryDirectory() as tmp, \
         patch.dict(os.environ, ANTHROPIC_API_KEY="synthetic", FEATURE_MODEL="synthetic"), \
         patch.object(A, "get_supabase_client", return_value=db_fb), \
         patch.object(A, "load_mapping", return_value={"title_extraction": "column"}), \
         patch.object(A, "fetch_notes_by_ids", side_effect=RuntimeError("synthetic in_ error")), \
         patch.object(A, "_llm", side_effect=good_llm(calls_fb)), \
         patch.object(C, "get_supabase_client", return_value=db_fb):
        assert A.main(["AUDIT", "--qps", "0", "--limit", "2", "--failed-queue", f"{tmp}/failed.jsonl"]) == 0
        assert C.count_remaining("AUDIT") == 0 and len(calls_fb) == 12
    print("  ✓ §1 按待办只取当前批正文: 1000篇 12000->24 (-99.8%)、5000篇 60000->24、0待办 0正文、144次调用与写入集合100%一致、异常安全回退")


def check_write_order_and_secondary_isolation() -> None:
    # 1. 原值先写、含完成标记的答案后写; 若 write_raw_counts 抛错, 完成标记一行都不落库, 下一轮可恢复续跑
    db = _build_corpus_store(5, 1)
    events: list[str] = []
    orig_raw = A.write_raw_counts
    orig_ans = A.write_answers

    with tempfile.TemporaryDirectory() as tmp, \
         patch.dict(os.environ, ANTHROPIC_API_KEY="synthetic", FEATURE_MODEL="synthetic"), \
         patch.object(A, "get_supabase_client", return_value=db), \
         patch.object(A, "load_mapping", return_value={"title_extraction": "column"}), \
         patch.object(A, "_llm", side_effect=good_llm([])), \
         patch.object(A, "write_raw_counts", side_effect=RuntimeError("synthetic note_features failure")):
        rc = A.main(["AUDIT", "--qps", "0", "--limit", "1", "--failed-queue", f"{tmp}/failed.jsonl"])
        assert rc == 1
        assert not any(r["subject_id"] == "AUDIT_00004" for r in db.rows["note_feature_answers"]), \
            "原值写入失败时绝不可落完成标记"

    with tempfile.TemporaryDirectory() as tmp, \
         patch.dict(os.environ, ANTHROPIC_API_KEY="synthetic", FEATURE_MODEL="synthetic"), \
         patch.object(A, "get_supabase_client", return_value=db), \
         patch.object(A, "load_mapping", return_value={"title_extraction": "column"}), \
         patch.object(A, "_llm", side_effect=good_llm([])), \
         patch.object(A, "write_raw_counts", side_effect=lambda *a, **k: (events.append("raw"), orig_raw(*a, **k))[1]), \
         patch.object(A, "write_answers", side_effect=lambda *a, **k: (events.append("answers"), orig_ans(*a, **k))[1]):
        assert A.main(["AUDIT", "--qps", "0", "--limit", "1", "--failed-queue", f"{tmp}/failed.jsonl"]) == 0
    assert events == ["raw", "answers"], events

    # 2. 副题库 (--bank reader) 仅取点名待办正文, 不覆盖主题库原值表 note_features、不覆盖主题库答案
    raw_before = [dict(r) for r in db.rows["note_features"]]
    sec_bank, _ = F.load_bank_pair(F.BANKS["reader"])
    sec_idx = F.question_index(sec_bank)

    def sec_llm(system, _user, _model):
        qids = [ln.split(" · ")[0].split(". ", 1)[1] for ln in system.splitlines() if " · 看【" in ln]
        rows = [
            {"id": q, "answer": "否" if sec_idx[q]["type"] == "bool" else F.closed_set(sec_idx[q])[0], "evidence": ""}
            for q in qids
        ]
        return json.dumps({"answers": rows}, ensure_ascii=False)

    with tempfile.TemporaryDirectory() as tmp, \
         patch.dict(os.environ, ANTHROPIC_API_KEY="synthetic"), \
         patch.object(A, "get_supabase_client", return_value=db), \
         patch.object(A, "load_mapping", return_value={"title_extraction": "column"}), \
         patch.object(A, "_llm", side_effect=sec_llm):
        rc = A.main([
            "AUDIT", "--bank", "reader", "--run-tag", "fqr-g1-sonnet55-a",
            "--model", "synthetic", "--note-ids", "AUDIT_00004",
            "--qps", "0", "--failed-queue", f"{tmp}/failed.jsonl",
        ])
        assert rc == 0
    assert db.rows["note_features"] == raw_before, "副题库绝不可改写 note_features"
    print("  ✓ §2 写序与副题库隔离: 原值先写、答案后写; 原值失败零假完成标记; 副题库零覆盖主题库原值")


def check_early_stop_and_digest() -> None:
    bank = F.load_bank()
    note = {
        "note_id": "AUDIT_1",
        "project_id": "AUDIT",
        "title": "合成标题",
        "raw_content": "合成正文第一句。" * 8 + "\n\n结尾提问？#测试#",
        "target_blue_keywords": ["K01"],
        "projects": {"brand": "合成品牌", "product": "合成产品"},
    }
    mapping = {"title_extraction": "column"}

    # 1. early_stop_systemic=True: 首组不可恢复 api_error 时停止其余 5 组 (仅 1 次调用而非 6 次)
    api_calls: list[int] = []
    def hard_api_err(*_a):
        api_calls.append(1)
        raise RuntimeError("503 upstream unrecoverable")
    res_stop = A.annotate_note(
        bank, note, mapping, model="m", extractor="llm:m", run_tag="primary",
        single=False, code_only=False, dry_run=False, llm=hard_api_err, early_stop_systemic=True,
    )
    assert len(api_calls) == 1 and res_stop["stats"]["early_stopped_groups"] == 5 and A._is_systemic(res_stop["stats"])

    # 2. early_stop_systemic=True 绝不跳过格式纠错重试与单题兜底!
    malformed_calls: list[int] = []
    res_mal = A.annotate_note(
        bank, note, mapping, model="m", extractor="llm:m", run_tag="primary",
        single=False, code_only=False, dry_run=False,
        llm=lambda *_a: (malformed_calls.append(1), "not valid json")[1],
        early_stop_systemic=True,
    )
    # 6 组 × (首次 1 + 纠错重问 1) + 20 道单题兜底 = 32 次完整执行, 0 次被提前截断
    assert len(malformed_calls) == 32 and res_mal["stats"].get("early_stopped_groups", 0) == 0

    # 3. early_stop_systemic=True 绝不把中转站敏感词拦截 (D-125) 当作不可恢复基础设施错误提前停掉后续组
    gf_calls: list[int] = []
    good = good_llm(gf_calls)
    def first_filtered(system, user, model):
        if len(gf_calls) == 0:
            gf_calls.append(1)
            exc = RuntimeError("Error code: 500 - {'error': {'message': 'sensitive_words_detected'}}")
            assert is_gateway_filtered(exc)
            raise exc
        return good(system, user, model)
    res_gf = A.annotate_note(
        bank, note, mapping, model="m", extractor="llm:m", run_tag="primary",
        single=False, code_only=False, dry_run=False, llm=first_filtered, early_stop_systemic=True,
    )
    assert len(gf_calls) == 6 and res_gf["stats"]["filtered"] == 1 and res_gf["stats"]["groups_ok"] == 5

    # 4. 独立只读特征输入摘要: 覆盖 content_sha 盲区的句末标点与话题标签 + 映射 / 词典 / 题库 / 抽取器, 只报差异数量
    content_shas = set()
    feat_digests = set()
    variants = []
    for i, suffix in enumerate(("。", "？", "？？", "。#测试")):
        v_note = dict(note, note_id=f"AUDIT_v{i}", raw_content="这件事办好了" + suffix)
        content_shas.add(content_sha(v_note["title"], v_note["raw_content"]))
        feat_digests.add(A.feature_input_digest(v_note, mapping, bank, extractor="llm:m"))
        variants.append(v_note)
    assert len(content_shas) == 1, "反例前提: content_sha 剥离标点和话题后四变体相同"
    assert len(feat_digests) == 4, "独立特征输入摘要必须区分全部四个标点/标签变体"

    # 映射模式、品牌词典、题库 sha、抽取器任一变化均改变摘要
    base_d = A.feature_input_digest(note, mapping, bank, extractor="llm:m")
    assert A.feature_input_digest(note, {"title_extraction": "markers"}, bank, extractor="llm:m") != base_d
    assert A.feature_input_digest(dict(note, projects={"brand": "新词典", "product": "合成产品"}), mapping, bank, extractor="llm:m") != base_d
    assert A.feature_input_digest(note, mapping, dict(bank, _sha256="0" * 64), extractor="llm:m") != base_d
    assert A.feature_input_digest(note, mapping, bank, extractor="llm:other") != base_d
    assert A.feature_input_digest(note, mapping, bank, extractor="llm:m", code_extractor=F.CODE_EXTRACTOR_V2) != base_d

    # 只读差异汇总只报数量, 不含单篇 ID/正文
    baseline_map = {
        variants[0]["note_id"]: A.feature_input_digest(variants[0], mapping, bank, extractor="llm:m"),
        variants[1]["note_id"]: A.feature_input_digest(variants[0], mapping, bank, extractor="llm:m"),  # 模拟标点被改
    }
    diff_summary = A.summarize_feature_input_digest_diffs(
        variants[:3], baseline_map, mapping=mapping, bank=bank, extractor="llm:m",
    )
    assert diff_summary == {"compared": 2, "changed": 1, "unchanged": 1, "new_without_baseline": 1}, diff_summary
    print("  ✓ §3 不可恢复首组早停保留纠错/单题/拦截语义; 独立只读特征输入摘要覆盖标点/标签/映射/词典/题库/抽取器且只报数量")


def main() -> int:
    logging.disable(logging.CRITICAL)
    try:
        check_batch_only_body_reads()
        check_write_order_and_secondary_isolation()
        check_early_stop_and_digest()
    finally:
        logging.disable(logging.NOTSET)
    print("check_feature_batch_body: 3 节全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
