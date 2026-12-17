#!/usr/bin/env python3
"""
annotate_feature_pass.py — 内容特征层的抽取 pass（docs/28 §5, D-065 / D-070 P1）
═══════════════════════════════════════════════════════════════════════════

对一个项目的笔记跑问题库 prompts/feature_questions_v0_1.yaml:
  · 代码算的 8 个特征 + 3 道占位题（extractor = code:v1, 不花模型钱）
  · 20 道模型题, 按 call_groups 一次一组、同组 ≤ 4 题（防晕轮, docs/28 §5.3）
答案落 truth_vault.note_feature_answers（一题一行、带 bank 版本与校验和）,
数值原值落 truth_vault.note_features 现有四列（docs/28 §4.4）。

纯逻辑（切片 / 提示词 / 校验）在 feature_bank.py; 本文件只做库 I/O + LLM 调用 + 编排。
LLM 调用复用 annotate_essence_pass.call_claude（中转站 base_url + prompt caching + 退避）。

⚠️ 与 essence 同一条纪律（D-028）: 本 pass 绝不和 tier 抽取共进程, 提示词里只有切好的文本,
   不给 tier / 指标 / 评论 / 干预列。feature_bank.hygiene_check 每次渲染都断言。

Usage:
    python annotate_feature_pass.py NUC_phase1 --limit 30                # 增量（没答过的）
    python annotate_feature_pass.py NUC_phase1 --dry-run --limit 3       # 只渲染, 不调模型不写库
    python annotate_feature_pass.py NUC_phase1 --run-tag gate1-a --single --note-ids ids.txt
                                                                        # 闸一: 每题单问, 指定名单
    python annotate_feature_pass.py NUC_phase1 --code-only               # 只跑代码特征
    python annotate_feature_pass.py NUC_phase1 --code-only --code-extractor code:v2
                                                                        # G-24: 同一批代码题按 v2 标签剥离另写一份
    python annotate_feature_pass.py NUC_phase1 --bank reader --run-tag fqr-g1-sonnet55-a \
        --model claude-sonnet-5-5 --note-ids ids.txt                     # 副题库 (D-128), 见文末 --bank

Environment:
    SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY
    ANTHROPIC_API_KEY（--dry-run / --code-only 不需要）
    FEATURE_MODEL（默认取 ESSENCE_MODEL, 再默认 claude-sonnet-5-5）

Resumability:
    「答过」= 该 run_tag 下已有【标记题】那一行: 模型跑看 has_specific_time, --code-only 看
    body_len_bucket（code_rows 不产模型题, 拿模型题当标记会让 code-only 永远重跑, codex review on #141）。
    extractor 默认按前缀匹配 `llm:%` —— 计数脚本在 GitHub 上跑、真正写库的是 Railway worker,
    两边的 FEATURE_MODEL 可能不同; 换模型也不该让已经答过的笔记重答一遍。显式 --model 时按精确值匹配。
    v1.26 (D-153) 起多一张恢复队列 (feature_annotation_failures): 队列里还挂着的篇不算「跑过」, 哪怕标记题那行在
    (老版本整篇全 NULL 也会留下标记)。只有「问了模型、模型题一条有效答案都没有」才记一次失败: 第一次之后等约 20 小时、
    第二次之后等约 44 小时, 第三次之后隔离, 不再自动重抽。接口报错 / 写库被拒 / 卫生断言 / 进程被杀都不记次数,
    下一轮照常重试。等着的和隔离的只在 Done 行里报数 (retry_deferred / retry_quarantined), 不让本轮变红。
    一篇抽成功时, 这篇同一题库、同一 run_tag 下所有 llm:* 标签的队列行一起清掉 (换过模型名也不会反复重抽)。
    --reannotate 是显式重放一次、不看等待和隔离; 新的 NULL 不覆盖库里已有的有效答案。
    库里还没跑 v1.26: 喊一次 warning, 其余和 v1.26 之前一样 (不建队列、直接 upsert)。

    --done-by (D-085): 显式指定「谁答过就算答过」, 逗号分隔, 每项是精确的 extractor (jev:1.13.0)
    或以 % 结尾的前缀 (llm:% / jev:%)。给了就取代上面两条默认 (llm:% / --model 的精确值)。
    为什么要它: judge 服务 (独立仓) 写的是 extractor = jev:1.13.0、run_tag = primary, 默认的 llm:%
    认不出它 —— Jev 做 primary 之后, 不带 --done-by 的夜跑会把 judge 答过的笔记再用 Opus 抽一遍,
    计数脚本也会把它们算成「还没抽」。切换时 worker 请求体 (done_by) 与 count_unannotated_features.py
    要传同一个值, 两边一个口径。--code-only 不收它 (代码题的判据固定是 code:v1 的 body_len_bucket;
    judge 不产代码题, 那半边照旧要 TV 跑 --code-only)。
    ⚠️ 本 pass 只写 llm:<模型>。--model / FEATURE_MODEL 写成 jev:1.13.0 这种 extractor 标签会被拒 (退出 2):
    否则会拼出 llm:jev:1.13.0, 与 judge 的 jev:1.13.0 永远对不上, 续跑判据和闸一对照都会悄悄错位。
    解析失败 / 缺题的处理 (D-083): 整个回复解析不出 → 该组记 json_parse_failed → 重问一次 →
    仍「没答」的题逐题单问一次; 单问只在失败时发生 (stats.singles)。

    ⚠️ 一篇里**任何一组** LLM 调用系统性失败（api_error）→ 整篇一行不落, 下轮重跑。
    落一半会让标记题那一行先落库, 于是下轮 resume 跳过这篇, 失败的那几组【永远】补不回来
    (codex review on #141)。代价是重跑那几组已经成功的调用, 上限 6 次, 换的是不留永久空洞。

--code-extractor (G-24): 只配 --code-only, 只收 feature_bank.CODE_EXTRACTORS (code:v1 / code:v2), 默认 code:v1 ——
    不带它时一切和以前一样 (11 行/篇、写 note_features、续跑看 code:v1 的 body_len_bucket)。code:v2 时: 8 道代码题按
    extract_hashtags_v2 重算、3 道占位题照抄, 行上 extractor = code:v2 (新键, 不盖 code:v1 的行); 续跑看 code:v2 的
    body_len_bucket; 不写 note_features (那张表一篇一行, 写了会把 v1 的原值改掉)。配模型跑 / 副题库 → 退出 2。

--bank (D-128): 只收 feature_bank.BANKS 的【键】(primary / reader), 不收路径。默认 primary = 冻结的
    fq-v0.1, 走的还是上面那条路 (fb.load_bank()、8 个代码特征 + 3 道占位题、写 note_features、续跑看
    has_specific_time；另受 v1.26 恢复队列约束)。别的键是副题库, 拒跑 (退出 2) 的情况:
      · run_tag 不合 fb.check_run_tag (primary / 不带 fqr- 前缀): note_feature_answers 的主键不含
        bank_sha256, 用 primary 会按同一主键盖掉主题库的行;
      · --code-only (代码题只属于主题库) / 没给 --note-ids (副题库只跑点名的篇) / 没显式给 --model
        (续跑按精确的 llm:<model> 判) / --done-by (那是主题库夜跑的判据, 副题库不收);
    副题库跑的时候: fb.load_bank_pair (两道校验) 读题库; 代码特征只算它自己声明的 (last_para_has_qmark),
    主题库那 8 个一行都不写; 不写 note_features (那张表一篇一行、没有 run_tag, 写了会把
    extractor_version 改成副题库的); 续跑看本库的 done_marker (reader_ask_form) + 精确 extractor
    + bank_sha256 = 本库 sha, 主题库的 has_specific_time 行不算, 反过来也一样。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import errno
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from _common import (brief_exc, fetch_all_pages, get_supabase_client, is_gateway_filtered, is_missing_db_object,
                     load_mapping, setup_logger, warn_missing_migration_once, _iso_now)
import feature_bank as fb

logger = setup_logger("annotate_features")

DONE_MARKER_QUESTION = "has_specific_time"        # 模型跑的标记题（G2 组, 每篇必落一行）
CODE_DONE_MARKER_QUESTION = "body_len_bucket"    # --code-only 的标记题（code_rows 必落, 与模型题无关）
_RUN_TAG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$")
# 模型跑的默认「答过」判据 (不带 --done-by / --model 时)。改它就是改夜跑的续跑口径, CI 编排自检钉着。
DEFAULT_DONE_BY = ("llm:%",)
RECOVERY_MIGRATION = "schemas/notes_v1_26_feature_failure_recovery.sql"
MAX_AUTO_ATTEMPTS = 3
# finish 时的 error 值。只有 ERR_MODEL_INVALID 记一次失败 (p_consume); 其余是基础设施问题, 放开占位、不记次数。
ERR_MODEL_INVALID = "all_model_answers_invalid"
# --done-by 的每一项: <命名空间>:<值>, 可选以 % 结尾表示前缀。worker/app.py 有一份逐字相同的
# (它把 done_by 拼进子进程参数, 先在门口拦), CI 比对两份一致。前缀里不许有 _ —— LIKE 里 _ 是单字通配。
_DONE_BY_RE = re.compile(r"^[a-z]+:(?:[A-Za-z0-9.:/-][A-Za-z0-9_.:/-]{0,78}|[A-Za-z0-9.:/-]{0,79}%)$")
# 形如 jev:… / llm:… / code:… / human:… 的串是 extractor 标签, 不是模型名 (D-085)。
_EXTRACTOR_TAG_RE = re.compile(r"^[A-Za-z]+:")


def parse_done_by(spec: str) -> tuple[str, ...]:
    """--done-by 的值 → 去重保序的元组; 任一项不合 _DONE_BY_RE → ValueError。"""
    items = tuple(dict.fromkeys(x.strip() for x in (spec or "").split(",") if x.strip()))
    if not items:
        raise ValueError("--done-by 是空的")
    bad = [x for x in items if not _DONE_BY_RE.match(x)]
    if bad:
        raise ValueError(f"--done-by 里这些项不合 <命名空间>:<值>[%] (前缀里不许有 _): {bad}")
    return items


# ─────────────────────────────────────────────────────────────────────────
# 库 I/O
# ─────────────────────────────────────────────────────────────────────────

NOTE_SELECT_FIELDS = (
    "note_id, project_id, title, raw_content, target_blue_keywords, "
    "projects(brand, product)"
)


def fetch_notes(sb, project_id: str) -> list[dict]:
    q = (
        sb.schema("truth_vault").table("notes")
        .select(NOTE_SELECT_FIELDS)
        .eq("project_id", project_id)
    )
    return fetch_all_pages(q, order_by="note_id")


_DEFAULT_FETCH_NOTES = fetch_notes


def fetch_note_ids(sb, project_id: str) -> list[str]:
    """只读轻量扫描: 仅拉取 note_id 列 (不传 raw_content 正文), 供待办集合求差与计数共用。"""
    q = (
        sb.schema("truth_vault").table("notes")
        .select("note_id")
        .eq("project_id", project_id)
    )
    return [r["note_id"] for r in fetch_all_pages(q, order_by="note_id")]


def fetch_notes_by_ids(sb, project_id: str, note_ids: list[str], *, chunk_size: int = 200) -> list[dict]:
    """只取当前待办批次的正文及关联品牌词, 保持输入 note_ids 顺序。"""
    if not note_ids:
        return []
    by_id: dict[str, dict] = {}
    for start in range(0, len(note_ids), max(1, chunk_size)):
        chunk = note_ids[start : start + max(1, chunk_size)]
        base = (
            sb.schema("truth_vault").table("notes")
            .select(NOTE_SELECT_FIELDS)
            .eq("project_id", project_id)
        )
        if hasattr(base, "in_"):
            rows = fetch_all_pages(base.in_("note_id", chunk), order_by="note_id")
            for r in rows:
                by_id[r["note_id"]] = r
        else:
            for nid in chunk:
                q = (
                    sb.schema("truth_vault").table("notes")
                    .select(NOTE_SELECT_FIELDS)
                    .eq("project_id", project_id)
                    .eq("note_id", nid)
                )
                for r in fetch_all_pages(q, order_by="note_id"):
                    by_id[r["note_id"]] = r
    return [by_id[nid] for nid in note_ids if nid in by_id]


def plan_todo_note_ids(
    all_note_ids: list[str],
    *,
    keep_ids: Optional[set[str]] = None,
    done_ids: Optional[set[str]] = None,
    blocked_map: Optional[dict[str, str]] = None,
    reannotate: bool = False,
    need_llm: bool = True,
    limit: int = 0,
) -> tuple[list[str], int, dict[str, int]]:
    """统一只读待办规划: 返回 (当前批待办 note_ids, 全部可立即执行剩余数, 恢复队列跳过计数)。"""
    candidates = [nid for nid in all_note_ids if keep_ids is None or nid in keep_ids]
    if not reannotate and done_ids:
        candidates = [nid for nid in candidates if nid not in done_ids]
    retry_counts = {"deferred": 0, "quarantined": 0}
    if need_llm and not reannotate and blocked_map:
        eligible: list[str] = []
        for nid in candidates:
            state = blocked_map.get(nid, "ready")
            if state == "ready":
                eligible.append(nid)
            else:
                retry_counts[state] += 1
        candidates = eligible
    remaining_total = len(candidates)
    batch_ids = candidates[:limit] if limit > 0 else candidates
    return batch_ids, remaining_total, retry_counts


def feature_input_digest(
    note: dict,
    mapping: dict,
    bank: dict,
    *,
    extractor: str,
    code_extractor: str = fb.CODE_EXTRACTOR,
) -> str:
    """独立只读特征输入摘要 (Task L): 覆盖原始标点、话题标签(v1/v2)、标题抽取映射、品牌词典、题库版本/sha 与抽取器。
    区别于剥离标点与话题标签的 notes.content_sha, 仅供只读差异核查, 绝不自动改写冻结答案或触发付费重标。"""
    project = note.get("projects") or {}
    mode = mapping.get("title_extraction") or "none"
    raw_content = note.get("raw_content") or ""
    title_col = note.get("title")
    spans = fb.build_spans(raw_content, mode=mode, title_col=title_col)
    untruncated = spans.get("_body_untruncated") or ""
    payload = {
        "title_col": title_col,
        "raw_content": raw_content,
        "title_extraction": mode,
        "spans": {
            "title": spans.get("title"),
            "first_sentence": spans.get("first_sentence"),
            "last_para": spans.get("last_para"),
            "body": spans.get("body"),
            "full": spans.get("full"),
            "title_how": spans.get("_title_how"),
            "truncated": bool(spans.get("_truncated")),
        },
        "hashtags_v1": fb.extract_hashtags(untruncated),
        "hashtags_v2": fb.extract_hashtags_v2(untruncated),
        "brand_dictionary": fb.brand_dictionary(project, note, mapping),
        "bank_version": bank.get("bank_version"),
        "bank_sha256": bank.get("_sha256"),
        "bank_role": bank.get("role") or "primary",
        "extractor": extractor,
        "code_extractor": code_extractor,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def summarize_feature_input_digest_diffs(
    notes: list[dict],
    baseline_digests: dict[str, str],
    *,
    mapping: dict,
    bank: dict,
    extractor: str,
    code_extractor: str = fb.CODE_EXTRACTOR,
) -> dict[str, int]:
    """只读比较笔记当前特征输入摘要与历史摘要快照, 仅返回聚合差异数量 (不输出单篇 ID/正文、不改库、不调模型)。"""
    compared = 0
    changed = 0
    unchanged = 0
    new_without_baseline = 0
    for note in notes:
        nid = str(note.get("note_id") or "")
        cur = feature_input_digest(note, mapping, bank, extractor=extractor, code_extractor=code_extractor)
        prev = baseline_digests.get(nid)
        if prev is None:
            new_without_baseline += 1
            continue
        compared += 1
        if cur != prev:
            changed += 1
        else:
            unchanged += 1
    return {
        "compared": compared,
        "changed": changed,
        "unchanged": unchanged,
        "new_without_baseline": new_without_baseline,
    }


def fetch_done_ids(sb, project_id: str, *, run_tag: str = "primary",
                   code_only: bool = False, extractor: Optional[str] = None,
                   done_by: Optional[tuple[str, ...]] = None,
                   marker: str = DONE_MARKER_QUESTION, bank_sha: Optional[str] = None) -> set[str]:
    """这个项目里【已经跑过】的 note_id（判据见模块 docstring 的 Resumability）。

    extractor 给了就精确匹配（闸一按模型各自续跑）；done_by 给了就按它（D-085: 每项精确值或
    以 % 结尾的前缀, 各查一次取并集 —— 比如 judge 的 jev:1.13.0 加上现行的 llm:%）；都没给就按跑法:
    code-only → `code:v1`，模型跑 → DEFAULT_DONE_BY 即前缀 `llm:%`（GitHub 侧的计数脚本与 Railway 侧
    的 worker 可能配了不同的 FEATURE_MODEL，按前缀两边才对得上，codex review on #141）。
    extractor 与 done_by 同时给 → ValueError（两个判据谁说了算说不清, 不猜）。

    marker / bank_sha (D-128, 只有副题库传): 标记题换成本库的 done_marker, 再加一条 bank_sha256 = 本库 sha。
    不传时标记查询不另筛 sha；恢复队列始终按当前题库 sha 排除未解决项。code-only 的标记题固定, 不收 marker。
    """
    patterns = done_patterns(code_only=code_only, extractor=extractor, done_by=done_by)
    if code_only and (marker != DONE_MARKER_QUESTION or bank_sha):
        raise ValueError("--code-only 的标记题固定是 code:v1 的 body_len_bucket, 不收 marker / bank_sha")
    done: set[str] = set()
    for pat in patterns:
        # 每个判据一条独立查询 (查询构造器是可变的, 不能复用上一条)
        q = (
            sb.schema("truth_vault").table("note_feature_answers")
            .select("subject_id")
            .eq("subject_type", "note")
            .eq("question_id", CODE_DONE_MARKER_QUESTION if code_only else marker)
            .eq("run_tag", run_tag)
            .like("subject_id", f"{project_id}_%")
        )
        q = q.like("extractor", pat) if pat.endswith("%") else q.eq("extractor", pat)
        if bank_sha:
            q = q.eq("bank_sha256", bank_sha)
        done |= {r["subject_id"] for r in fetch_all_pages(q, order_by="subject_id")}
    if not code_only:
        # 队列里还挂着的不算跑过: 老版本整篇全 NULL 留下的标记 (v1.26 导入)、和失败过还没抽成的。
        # 旧题库 sha 下的有效标记也盖不住当前题库的失败 —— 队列按当前 sha 查。
        queued = fetch_recovery_rows(sb, project_id, bank_sha or fb.load_bank()["_sha256"], run_tag, patterns)
        done -= set(queued)
    return done


def done_patterns(*, code_only: bool = False, extractor: Optional[str] = None,
                  done_by: Optional[tuple[str, ...]] = None) -> tuple[str, ...]:
    """「谁答过就算答过」的 extractor 判据 (精确值或以 % 结尾的前缀)。fetch_done_ids、恢复队列、计数脚本共用这一份。"""
    if extractor and done_by:
        raise ValueError("extractor 与 done_by 只能给一个")
    if code_only:
        if done_by:
            raise ValueError("--code-only 的判据固定是 code:v1, 不收 done_by")
        return (extractor or fb.CODE_EXTRACTOR,)
    if extractor:
        return (extractor,)
    return tuple(done_by) if done_by else DEFAULT_DONE_BY


_RECOVERY_READY: dict[str, bool] = {}


def recovery_missing(exc: BaseException) -> bool:
    """这个错是不是「v1.26 还没跑」(缺表 / 缺函数)。是 → 一个进程喊一次、回 True, 调用方照 v1.26 之前的办法走。
    别的错回 False, 调用方照原样抛 —— 连不上不许说成「去跑迁移」。"""
    if not is_missing_db_object(exc):
        return False
    _RECOVERY_READY["ready"] = False
    warn_missing_migration_once(
        "notes_v1_26",
        f"特征恢复队列还没建 (owner 在 SQL editor 跑 {RECOVERY_MIGRATION} 之前都是这样): 这一轮照 v1.26 之前的办法抽 —— "
        "不建队列、不限重试、整篇全 NULL 也落标记。", log=logger)
    return True


def fetch_recovery_rows(sb, project_id: str, bank_sha: str, run_tag: str,
                        patterns: tuple[str, ...]) -> dict[str, list[dict]]:
    """{note_id: [队列行…]}: 本项目、本题库 sha、本 run_tag 下, extractor 合 patterns 的恢复队列行。
    表不在 (v1.26 没跑) → {} 并喊一次; 别的错照抛。"""
    out: dict[str, list[dict]] = {}
    seen: set = set()
    for pat in patterns:
        q = (sb.schema("truth_vault").table("feature_annotation_failures")
             .select("id,subject_id,extractor,attempts,next_retry_at,last_error")
             .eq("project_id", project_id).eq("run_tag", run_tag).eq("bank_sha256", bank_sha))
        q = q.like("extractor", pat) if pat.endswith("%") else q.eq("extractor", pat)
        try:
            rows = fetch_all_pages(q, order_by="id")
        except Exception as exc:  # noqa: BLE001 —— 只吞「没有这张表」
            if recovery_missing(exc):
                return {}
            raise
        for r in rows:
            if r.get("id") is not None:   # 两个判据都匹配到同一行 (llm:% 和精确值) 时只算一次
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
            out.setdefault(r["subject_id"], []).append(r)
    return out


def write_answers(sb, rows: list[dict], dry_run: bool) -> None:
    if dry_run or not rows:
        return
    # 「新的 NULL 不盖旧的有效答案」写在 SQL 的冲突条件里, 不在 Python 里先读后写 (中间会被别的写入插队)。
    if _RECOVERY_READY.get("ready", True):
        try:
            sb.schema("truth_vault").rpc("write_feature_answers_preserving_valid", {"p_rows": rows}).execute()
            return
        except Exception as exc:  # noqa: BLE001 —— 只吞「没有这个函数」, 别的照抛 (调用方记 write_rejected)
            if not recovery_missing(exc):
                raise
    # v1.26 还没跑: 和之前一样直接 upsert。
    sb.schema("truth_vault").table("note_feature_answers").upsert(rows).execute()


def retry_state(row: dict, now: Optional[datetime] = None) -> str:
    if row.get("attempts", 0) >= MAX_AUTO_ATTEMPTS:
        return "quarantined"
    due = datetime.fromisoformat(str(row["next_retry_at"]).replace("Z", "+00:00"))
    return "ready" if due <= (now or datetime.now(timezone.utc)) else "deferred"


_STATE_RANK = {"ready": 0, "deferred": 1, "quarantined": 2}


def subject_retry_state(rows: list[dict], now: Optional[datetime] = None) -> str:
    """一篇在队列里可能有几行 (换过模型名就一个标签一行): 取最严的那个状态。
    任何一行隔离了这篇就算隔离, 换模型名不会让它自动再抽 —— 要重抽走显式重放。"""
    return max((retry_state(r, now) for r in rows), key=_STATE_RANK.__getitem__, default="ready")


def blocked_ids(queued: dict[str, list[dict]], now: Optional[datetime] = None) -> dict[str, str]:
    """{note_id: "deferred" | "quarantined"}: 队列里现在不能抽的篇。"""
    out = {}
    for note_id, rows in queued.items():
        state = subject_retry_state(rows, now)
        if state != "ready":
            out[note_id] = state
    return out


def claim_attempt(sb, note: dict, bank_sha: str, extractor: str, run_tag: str, replay: bool) -> Optional[str]:
    """调模型之前占位 (20 小时的租约, 不记次数)。回令牌; None = 别的 worker 刚占了 / 还在等待期。
    v1.26 没跑 → 抛 RecoveryUnavailable (已喊过一次), 调用方这一轮关掉队列。别的错照抛, 调用方只跳过这一篇。"""
    try:
        data = sb.schema("truth_vault").rpc("claim_feature_annotation_attempt", {
            "p_subject_id": note["note_id"], "p_project_id": note["project_id"],
            "p_bank_sha256": bank_sha, "p_extractor": extractor, "p_run_tag": run_tag,
            "p_replay": replay}).execute().data
    except Exception as exc:  # noqa: BLE001
        if recovery_missing(exc):
            raise RecoveryUnavailable(str(exc)) from exc
        raise
    if data is None:
        return None
    if not isinstance(data, str) or not data:
        raise RuntimeError("claim_feature_annotation_attempt 返回值不是尝试令牌，拒绝调用模型")
    return data


class RecoveryUnavailable(RuntimeError):
    """v1.26 的表 / 函数不在。"""


def finish_attempt(sb, note_id: str, bank_sha: str, extractor: str, run_tag: str,
                   *, attempt: str, success: bool, error: str = "") -> None:
    """success → 清队列 (含别的 llm:* 标签下的行); error == ERR_MODEL_INVALID → 记一次失败并退避;
    其余 error → 放开占位、不记次数 (基础设施问题不吃重试额度)。"""
    sb.schema("truth_vault").rpc("finish_feature_annotation_attempt", {
        "p_subject_id": note_id, "p_bank_sha256": bank_sha,
        "p_extractor": extractor, "p_run_tag": run_tag,
        "p_claim_token": attempt, "p_success": success, "p_error": error[:100],
        "p_consume": (not success) and error == ERR_MODEL_INVALID}).execute()


def write_raw_counts(sb, note_id: str, counts: dict, bank_version: str, dry_run: bool) -> None:
    if dry_run:
        return
    row = {"note_id": note_id, **counts,
           "extracted_at": _iso_now(), "extractor_version": f"{bank_version}/{fb.CODE_EXTRACTOR}"}
    sb.schema("truth_vault").table("note_features").upsert(row).execute()


# ─────────────────────────────────────────────────────────────────────────
# 行构造
# ─────────────────────────────────────────────────────────────────────────

def _row(bank: dict, note_id: str, qid: str, version: int, extractor: str, run_tag: str,
         answer: Optional[str], evidence: Optional[str], reason: Optional[str]) -> dict:
    return {
        "subject_type": "note", "subject_id": note_id,
        "question_id": qid, "question_version": version,
        "bank_version": bank["bank_version"], "bank_sha256": bank["_sha256"],
        "extractor": extractor, "run_tag": run_tag,
        "answer": answer, "evidence": evidence, "prob": None,
        "invalid_reason": reason, "extracted_at": _iso_now(),
    }


def is_secondary(bank: dict) -> bool:
    """副题库 (D-128: role: secondary)。主题库没写 role。"""
    return bank.get("role") == fb.ROLE_SECONDARY


def declared_code_ids(bank: dict) -> Optional[list[str]]:
    """fb.code_features 的 only=: 主题库 → None (原样那 8 个, 与 D-128 之前逐字节一致);
    副题库 → 只算它自己声明的 (last_para_has_qmark), 主题库那 8 个一行都不写 (写了会按同一主键盖掉主题库的行)。"""
    if not is_secondary(bank):
        return None
    return [c["id"] for c in bank.get("code_features") or []]


def code_rows(bank: dict, note: dict, spans: dict, brand_words: list[str], run_tag: str,
              code_extractor: str = fb.CODE_EXTRACTOR) -> list[dict]:
    """8 个代码特征 + 3 道占位题, extractor 默认 code:v1。副题库只出它自己声明的代码特征 (declared_code_ids)。
    code_extractor=code:v2 (G-24, 只给主题库): 代码题按 v2 标签剥离算, 占位题照抄, 行上都记 code:v2。"""
    rows = []
    versions = {c["id"]: int(c.get("version") or 1) for c in bank.get("code_features") or []}
    if code_extractor == fb.CODE_EXTRACTOR:
        feats = fb.code_features(spans, brand_words, only=declared_code_ids(bank))
    elif code_extractor == fb.CODE_EXTRACTOR_V2 and not is_secondary(bank):
        feats = fb.code_features_v2(spans, brand_words)
    else:
        raise ValueError(f"代码抽取器 {code_extractor!r} 不认 (闭集 {fb.CODE_EXTRACTORS}; code:v2 只给主题库)")
    for qid, (ans, reason) in feats.items():
        rows.append(_row(bank, note["note_id"], qid, versions.get(qid, 1), code_extractor, run_tag,
                         ans, None, reason))
    for qid, ans in fb.placebo_answers(bank, note["note_id"]).items():
        rows.append(_row(bank, note["note_id"], qid, 1, code_extractor, run_tag, ans, None, None))
    return rows


# ─────────────────────────────────────────────────────────────────────────
# LLM
# ─────────────────────────────────────────────────────────────────────────

def _llm(system: str, user: str, model: str) -> str:
    # 延迟导入: --dry-run / --code-only 不需要 anthropic SDK。
    from annotate_essence_pass import call_claude
    return call_claude(user, model, cached_system=system)


def ask_group(bank: dict, call: dict, spans: dict, model: str, *, llm=_llm
              ) -> tuple[dict[str, dict], bool, list[str], int]:
    """问一组题: 一次 + 校验不过的题重问一次 + 仍是「没答」的题逐题单问兜底。
    返回 (每题结果, 是否重问过, 系统性错误列表, 单问兜底次数)。

    重问只针对没过的题（其余答案保留）; 仍不过 → NULL + 原因。
    api_error 是基础设施问题, 整组记 api_error, 调用方计 systemic。

    「没答」= missing (回复里没这题) 或 json_parse_failed (整个回复解析不出来)。2026-09-23 闸一
    100 篇里 59 格 missing 全是【整组一起】没的 (D-083): 不是模型漏一题, 是整段回复没解析出来
    ——原文里的英文双引号 / 换行被原样抄进 evidence 把 JSON 弄断, 重问一次照样断。所以:
      · 解析失败单独记 json_parse_failed, 不再冒充 missing (两种原因在库里分得开);
      · 重问的说明里点名格式问题 (双引号转义、不换行);
      · 重问后仍「没答」的题按【单题】再问一次 (回复短、更不容易断); 单问的结果替换原来的
        (答出来 / 仍 missing / 仍 json_parse_failed 都如实记); 单问 api 挂 → api_error → 整篇 systemic 不落行。
    单问只在失败时发生, 一组最多 4 次, 正常一篇不多花一次调用。
    """
    qids = call["question_ids"]
    try:
        raw = llm(call["system"], call["user"], model)
    except Exception as exc:  # noqa: BLE001
        reason, tag = _api_failure(exc)
        return ({q: {"answer": None, "evidence": None, "invalid_reason": reason} for q in qids},
                False, [f"{tag}: {exc!r}"], 0)
    parsed = fb.parse_answers(raw)
    results = _validate_or_parse_failed(bank, qids, parsed, spans, raw, "first")
    bad = fb.retryable(results)
    if not bad:
        return results, False, [], 0
    if parsed is None:
        note = ("- 上一次回复解析不出 JSON（可能是 markdown 包装、闲话、evidence 里没转义的英文双引号、"
                "或字符串里换行）。只输出一个 JSON 对象；英文双引号写成 \\\"，字符串里不要换行。")
    else:
        note = fb.correction_note(results)
    retry_user = (call["user"] + "\n\n═══ 你上一次的回复 ═══\n" + (raw or "")[:4000]
                  + "\n\n═══ 校验没过, 只重答下面这些题（其余可以照抄）═══\n" + note
                  + "\n\n严格按原格式重新输出全部题目的 JSON。")
    try:
        raw2 = llm(call["system"], retry_user, model)
    except Exception as exc:  # noqa: BLE001
        reason, tag = _api_failure(exc)
        for q in bad:
            results[q] = {"answer": None, "evidence": None, "invalid_reason": reason}
        return results, True, [f"retry_{tag}: {exc!r}"], 0
    parsed2 = fb.parse_answers(raw2)
    results2 = _validate_or_parse_failed(bank, qids, parsed2, spans, raw2, "retry")
    for q in bad:
        results[q] = results2[q]
    # 单题兜底: 重问之后仍然「没答」的题
    singles = 0
    errs: list[str] = []
    for q in [q for q in bad if results[q].get("invalid_reason") in _UNANSWERED]:
        single_call = fb.render_call(bank, [q], spans)
        if not single_call["question_ids"]:
            continue
        singles += 1
        try:
            raw3 = llm(single_call["system"], single_call["user"], model)
        except Exception as exc:  # noqa: BLE001
            # 单问也挂在 api 上: 记 api_error (不是"没答"), 让调用方按 systemic 处理 —— 这篇不落行,
            # 下轮幂等重跑。悄悄保留 json_parse_failed 会把一个 api 故障写成"模型没答", 且标记题
            # 一落库这篇就永远不会再来 (自审 on #156; 同 codex review on #141 的洞)。
            reason, tag = _api_failure(exc)
            logger.warning("single_%s q=%s: %r", tag, q, exc)
            errs.append(f"single_{tag} {q}: {exc!r}")
            results[q] = {"answer": None, "evidence": None, "invalid_reason": reason}
            continue
        r3 = _validate_or_parse_failed(bank, [q], fb.parse_answers(raw3), spans, raw3, f"single:{q}")[q]
        # 单问的结果替换原来的: 答出来最好; 没答出来也换成单问看到的原因 (json_parse_failed → missing
        # 说明单问解析出了 JSON 但没这题 —— 两种"没答"在库里分得开, 都不冒充对方)。
        results[q] = r3
    return results, True, errs, singles


_UNANSWERED = (fb.INVALID_MISSING, fb.INVALID_JSON)


def _api_failure(exc: Exception) -> tuple[str, str]:
    """调用挂了记什么: 中转站敏感词拦截 (D-125) → gateway_filtered (这一组的内容问题, 这几题记 NULL,
    不算 systemic); 其余一律 api_error (基础设施, 整篇不落行、下轮重跑)。"""
    if is_gateway_filtered(exc):
        return fb.INVALID_FILTERED, "gateway_filtered"
    return fb.INVALID_API, "api_error"


def _is_systemic(st: dict, reannotate: bool = False) -> bool:
    """这一篇按 systemic 处理 (整篇不落行、下轮重跑) 吗。任一组 api_error → 是。被中转站敏感词拦的组
    (D-125) 只是那几题记 NULL 落库; 但【模型题一组都没答成】(全被拦) 仍算 systemic —— 整篇只剩 NULL
    落库就再也不会重抽, 中转站整体收紧拦截时会悄悄写一库空答案, 宁可红。
    reannotate (重抽已答过的篇) 时有一组被拦也算 systemic: 同 PK 覆盖会拿 NULL 盖掉原来答好的那几题。"""
    if reannotate and st.get("filtered"):
        return True
    return bool(st.get("systemic")) or (bool(st.get("filtered")) and not st.get("groups_ok"))


def _validate_or_parse_failed(bank: dict, qids: list[str], parsed, spans: dict, raw: str, stage: str
                              ) -> dict[str, dict]:
    """parsed 为 None → 整组记 json_parse_failed, 日志只记回复的长度 / 指纹 / 像不像 JSON;
    否则照常 validate_answers (缺题记 missing)。

    回复原文不进日志: stdout 经 worker 的 stdout_tail 回到 GitHub Actions 日志 (公开仓库), 而 evidence
    按设计就是笔记原文的引用 —— 以前记的 raw_head 前 200 字会把客户笔记带进公开日志。"""
    if parsed is None:
        s = raw or ""
        logger.warning("parse_failed(%s) qids=%s raw_len=%d raw_sha=%s json_like=%s", stage, qids, len(s),
                       hashlib.sha256(s.encode("utf-8")).hexdigest()[:12], s.lstrip()[:1] in ("{", "[", "`"))
        return {q: {"answer": None, "evidence": None, "invalid_reason": fb.INVALID_JSON} for q in qids}
    return fb.validate_answers(bank, qids, parsed, spans)


def fb_parse(parse_fn, raw: str) -> Optional[dict]:
    """保留给旧调用方; 本 pass 已改用 feature_bank.parse_answers。"""
    try:
        return parse_fn(raw)
    except Exception:  # noqa: BLE001
        return None


# ─────────────────────────────────────────────────────────────────────────
# 一篇笔记
# ─────────────────────────────────────────────────────────────────────────

def annotate_note(bank: dict, note: dict, mapping: dict, *, model: str, extractor: str,
                  run_tag: str, single: bool, code_only: bool, dry_run: bool, llm=None,
                  sleep_s: float = 0.0, code_extractor: str = fb.CODE_EXTRACTOR,
                  early_stop_systemic: bool = False) -> dict:
    """返回 {rows, raw_counts, stats}。stats: groups_ok / groups_retry / systemic / invalid。

    llm 默认取模块级 _llm（运行时查, 不在 def 时绑定 —— CI 自检 monkeypatch 它走假模型）。
    early_stop_systemic=True 时: 仅在某组历经格式纠错、单题兜底与底层退避切换后仍确认为不可恢复基础设施故障
    (fb.INVALID_API, 不含敏感词拦截 gateway_filtered 或 JSON 解析失败) 时停止后续模型题组, 整篇按 systemic 不落行。"""
    llm = llm or _llm
    project = note.get("projects") or {}
    mode = (mapping.get("title_extraction") or "none")
    spans = fb.build_spans(note.get("raw_content") or "", mode=mode, title_col=note.get("title"))
    brand_words = fb.brand_dictionary(project, note, mapping)
    rows = code_rows(bank, note, spans, brand_words, run_tag, code_extractor)
    stats = {"groups_ok": 0, "groups_invalid": 0, "groups_retry": 0, "singles": 0, "systemic": 0, "filtered": 0, "invalid": 0, "answered": 0,
             "title_how": spans["_title_how"], "truncated": bool(spans["_truncated"])}
    if code_only:
        return {"rows": rows, "raw_counts": fb.raw_counts(spans), "stats": stats, "spans": spans}

    idx = fb.question_index(bank)
    errors: list[str] = []
    planned_groups = list(fb.plan_calls(bank, single=single))
    for group_idx, qids in enumerate(planned_groups):
        call = fb.render_call(bank, qids, spans)   # 守卫 2 / 4 在这里断言
        for q, reason in call["skipped"].items():
            rows.append(_row(bank, note["note_id"], q, idx[q]["version"], extractor, run_tag, None, None, reason))
        if not call["question_ids"]:
            continue
        if dry_run:
            for q in call["question_ids"]:
                rows.append(_row(bank, note["note_id"], q, idx[q]["version"], extractor, run_tag, None, None, "dry_run"))
            continue
        results, retried, errs, singles = ask_group(bank, call, spans, model, llm=llm)
        errors += errs
        # 组里【任一】题最后停在 api_error 就算 systemic: 整篇不落行, 下轮重跑。以前是"全组都 api"才算,
        # 重问 / 单问阶段的 api 故障会漏成"组成功、格子 api_error"落库, 标记题一落这篇就永远补不回来
        # (codex review on #141 说的洞, 自审 on #156 又找到一条路)。
        group_is_api_error = any(r.get("invalid_reason") == fb.INVALID_API for r in results.values())
        if group_is_api_error:
            stats["systemic"] += 1
        elif any(r.get("invalid_reason") == fb.INVALID_FILTERED for r in results.values()):
            stats["filtered"] += 1   # D-125: 被中转站拦的组, 这几题 NULL 落库, 不拖累整篇
        elif any(r.get("answer") is not None for r in results.values()):
            stats["groups_ok"] += 1
        else:
            stats["groups_invalid"] += 1
        if retried:
            stats["groups_retry"] += 1
        stats["singles"] += singles
        for q, r in results.items():
            rows.append(_row(bank, note["note_id"], q, idx[q]["version"], extractor, run_tag,
                             r["answer"], r["evidence"], r["invalid_reason"]))
            if r["answer"] is None:
                stats["invalid"] += 1
            else:
                stats["answered"] += 1
        if early_stop_systemic and group_is_api_error:
            stats["early_stopped_groups"] = len(planned_groups) - (group_idx + 1)
            break
        if sleep_s:
            time.sleep(sleep_s)
    stats["errors"] = errors
    return {"rows": rows, "raw_counts": fb.raw_counts(spans), "stats": stats, "spans": spans}


# ─────────────────────────────────────────────────────────────────────────
# main
# ─────────────────────────────────────────────────────────────────────────

def _exit_code_for_stats(stats: dict) -> int:
    """同 annotate_essence_pass._exit_code_for_stats 的口径:
    卫生断言失败任意一条 → 1; systemic>0 且一篇都没成功 → 1; 其余 0（单篇抽风幂等下轮续）。
    D-153: 【这一轮】有篇模型题零有效 (model_no_valid) → 1。队列里等着的 / 隔离的 (retry_deferred /
    retry_quarantined) 是存量, 只报数、不变红 —— 不然一篇隔离会让夜跑天天红。"""
    if stats.get("hygiene_failed"):
        return 1
    if stats.get("model_no_valid"):
        return 1
    if stats.get("systemic_failed", 0) > 0 and stats.get("ok", 0) == 0:
        return 1
    return 0


def _secondary_refusal(args) -> Optional[str]:
    """副题库 (--bank 不是 primary) 不收的参数组合; None = 可以。run_tag 前缀要读了题库才知道, 在 main 里查。"""
    if args.code_only:
        return "--code-only 只属于主题库 (代码题的行按同一主键会盖掉主题库的)"
    if not args.note_ids:
        return "副题库只跑点名的篇, 要给 --note-ids"
    if not args.model:
        return "要显式给 --model (续跑按精确的 llm:<model> 判, 不跟着 worker 的 FEATURE_MODEL 走)"
    if args.done_by:
        return "--done-by 是主题库夜跑的续跑判据, 副题库不收 (续跑看本库 done_marker + 精确 extractor + 本库 sha)"
    return None


def _read_note_ids(spec: str) -> set[str]:
    p = Path(spec)
    try:
        is_file = p.is_file()
    except OSError as exc:
        if exc.errno != errno.ENAMETOOLONG:
            raise
        # 逗号拼成的一批 id 可能超过文件名长度上限, 仍是合法的参数。
        is_file = False
    if is_file:
        return {ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()}
    return {x.strip() for x in spec.split(",") if x.strip()}


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("project_id")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true", help="只渲染提示词, 不调模型、不写库")
    ap.add_argument("--code-only", action="store_true", help="只跑代码特征 + 占位题")
    ap.add_argument("--code-extractor", choices=fb.CODE_EXTRACTORS, default=fb.CODE_EXTRACTOR,
                    help="G-24: 代码题用哪个抽取器 (默认 code:v1; code:v2 只配 --code-only、只给主题库)")
    ap.add_argument("--reannotate", action="store_true", help="忽略「已答过」标记, 全部重跑（同 PK 覆盖）")
    ap.add_argument("--run-tag", default="primary", help="primary 进分析; retest-* / gate1-* 只给闸一")
    ap.add_argument("--single", action="store_true", help="每题单问（闸一「分组 vs 单问」对比用）")
    ap.add_argument("--note-ids", default="", help="只跑这些 note_id（逗号分隔或文件路径）")
    ap.add_argument("--model", default="", help="覆盖 FEATURE_MODEL")
    ap.add_argument("--done-by", default="",
                    help="「谁答过就算答过」(D-085): 逗号分隔的 extractor 精确值或以 %% 结尾的前缀, "
                         "如 jev:1.13.0 或 llm:%%,jev:%%; 给了就取代默认的 llm:%% / --model 精确值")
    ap.add_argument("--qps", type=float, default=2.0)
    ap.add_argument("--failed-queue", default="failed_feature_queue.jsonl")
    ap.add_argument("--bank", choices=tuple(fb.BANKS), default="primary",
                    help="题库键 (D-128, feature_bank.BANKS): primary = 冻结的 fq-v0.1 (默认, 夜跑); "
                         "reader = 副题库, 只许 fqr-* run_tag + --note-ids + 显式 --model")
    ap.add_argument("--early-stop-systemic", action="store_true",
                    help="可选: 首组历经格式纠错/单题兜底/退避后仍不可恢复失败 (api_error) 时停止其余五组")
    args = ap.parse_args(argv)

    if not _RUN_TAG_RE.match(args.run_tag):
        logger.error("run_tag 只能是字母数字 _ . -, ≤40 字: %r", args.run_tag)
        return 2
    v2_code = args.code_extractor != fb.CODE_EXTRACTOR
    if v2_code and (not args.code_only or args.bank != "primary"):
        # 模型跑也会写代码题的行 (code_rows 每篇都落), 混进 code:v2 = 一篇两套代码答案; 副题库没有这 8 道题。
        logger.error("--code-extractor %s 只配 --code-only 且只给主题库 (G-24)", args.code_extractor)
        return 2
    secondary = args.bank != "primary"
    if secondary:
        refusal = _secondary_refusal(args)
        if refusal:
            logger.error("bank=%s 拒跑 (D-128): %s", args.bank, refusal)
            return 2
    model = args.model or os.environ.get("FEATURE_MODEL") or os.environ.get("ESSENCE_MODEL", "claude-sonnet-5-5")
    if _EXTRACTOR_TAG_RE.match(model):
        # 本 pass 的 extractor 是 f"llm:{model}"。传 jev:1.13.0 会拼出 llm:jev:1.13.0 —— 与 judge 写的
        # jev:1.13.0 永远对不上, 续跑判据和闸一对照都会悄悄错位 (D-085)。
        logger.error("model %r 看起来是 extractor 标签 (jev:/llm:/code:/human:…), 不是模型名。本 pass 只写 "
                     "llm:<模型>; judge 的答案由 judge 服务写, 要让续跑认它们用 --done-by jev:1.13.0", model)
        return 2
    done_by: Optional[tuple[str, ...]] = None
    if args.done_by:
        if args.code_only:
            logger.error("--done-by 只管模型题的「答过」; --code-only 的判据固定是 code:v1 的 %s",
                         CODE_DONE_MARKER_QUESTION)
            return 2
        try:
            done_by = parse_done_by(args.done_by)
        except ValueError as exc:
            logger.error("%s", exc)
            return 2
    need_llm = not (args.dry_run or args.code_only)
    if need_llm and not os.environ.get("ANTHROPIC_API_KEY"):
        logger.error("ANTHROPIC_API_KEY must be set (or use --dry-run / --code-only)")
        return 2

    if secondary:
        try:
            bank, _primary = fb.load_bank_pair(fb.BANKS[args.bank])   # 自己的结构 + 对主题库的跨库校验
        except ValueError as exc:
            logger.error("问题库结构不合法, 拒绝开跑: %s", exc)
            return 2
        tag_err = fb.check_run_tag(bank, args.run_tag)
        if tag_err:
            logger.error("bank=%s 拒跑 (D-128): %s", args.bank, tag_err)
            return 2
    else:
        bank = fb.load_bank()
        errs = fb.validate_bank(bank)
        if errs:
            logger.error("问题库结构不合法, 拒绝开跑: %s", errs)
            return 2
    extractor = f"llm:{model}"
    mapping = load_mapping(args.project_id)
    mode = mapping.get("title_extraction") or "none"
    logger.info("bank=%s sha=%s… model=%s run_tag=%s title_extraction=%s single=%s",
                bank["bank_version"], bank["_sha256"][:12], model, args.run_tag, mode, args.single)

    sb = get_supabase_client()
    # 恢复队列 (v1.26): 用和「跑过」判据同一组 extractor 去查, 再加上本 worker 自己的标签 —— 判据是 llm:%、
    # 队列行却挂在别的模型名下时 (库里换过模型), 两边才看得到同一批行。没建表 → {} + 喊一次, 本轮不用队列。
    _RECOVERY_READY.pop("ready", None)
    blocked: dict[str, str] = {}
    if need_llm:
        if secondary or args.model:
            q_patterns: tuple[str, ...] = (extractor,)
        else:
            q_patterns = tuple(dict.fromkeys((*(done_by or DEFAULT_DONE_BY), extractor)))
        blocked = blocked_ids(fetch_recovery_rows(sb, args.project_id, bank["_sha256"], args.run_tag, q_patterns))
    recovery_on = need_llm and _RECOVERY_READY.get("ready", True)
    keep = _read_note_ids(args.note_ids) if args.note_ids else None
    done: set[str] = set()
    if not args.reannotate:
        if secondary:
            # 副题库: 本库的标记题 + 精确 extractor + 本库 sha。主题库的 has_specific_time 行不会把这篇算成跑过,
            # 本库的行也不会被主题库的续跑认走 (主题库的标记题不在本库里, validate_secondary 钉着)。
            done = fetch_done_ids(sb, args.project_id, run_tag=args.run_tag, extractor=extractor,
                                  marker=fb.done_marker(bank), bank_sha=bank["_sha256"])
        elif done_by:
            logger.info("续跑判据 done_by=%s (D-085; 不带时是 %s)", ",".join(done_by), ",".join(DEFAULT_DONE_BY))
            done = fetch_done_ids(sb, args.project_id, run_tag=args.run_tag, done_by=done_by)
        elif v2_code:
            # code:v2 的续跑: 同一道标记题 (body_len_bucket), 只认 code:v2 的行 —— code:v1 跑过的篇不算跑过
            done = fetch_done_ids(sb, args.project_id, run_tag=args.run_tag, code_only=True,
                                  extractor=args.code_extractor)
        else:
            done = fetch_done_ids(sb, args.project_id, run_tag=args.run_tag, code_only=args.code_only,
                                  extractor=extractor if args.model else None)

    if fetch_notes is _DEFAULT_FETCH_NOTES:
        all_note_ids = fetch_note_ids(sb, args.project_id)
        batch_ids, _remaining_eligible, retry_counts = plan_todo_note_ids(
            all_note_ids,
            keep_ids=keep,
            done_ids=done,
            blocked_map=blocked,
            reannotate=args.reannotate,
            need_llm=need_llm,
            limit=args.limit,
        )
        try:
            notes = fetch_notes_by_ids(sb, args.project_id, batch_ids)
            if len(notes) != len(batch_ids):
                raise ValueError(f"batch body read returned {len(notes)}/{len(batch_ids)} rows")
        except Exception as exc:  # noqa: BLE001 —— 按批取正文异常时安全回退原全表扫描, 按旧标记幂等续作
            logger.warning("按批取正文回退全表扫描 (%s): %s", args.project_id, exc)
            full_by_id = {n["note_id"]: n for n in fetch_notes(sb, args.project_id)}
            notes = [full_by_id[nid] for nid in batch_ids if nid in full_by_id]
    else:
        # 兼容单测对 fetch_notes 的打桩
        all_notes = fetch_notes(sb, args.project_id)
        full_by_id = {n["note_id"]: n for n in all_notes}
        batch_ids, _remaining_eligible, retry_counts = plan_todo_note_ids(
            [n["note_id"] for n in all_notes],
            keep_ids=keep,
            done_ids=done,
            blocked_map=blocked,
            reannotate=args.reannotate,
            need_llm=need_llm,
            limit=args.limit,
        )
        notes = [full_by_id[nid] for nid in batch_ids if nid in full_by_id]

    if v2_code:
        logger.info("code_extractor=%s (G-24): 只写这个抽取器的代码题 + 占位题, 不写 note_features", args.code_extractor)
    logger.info("Found %d notes to annotate for project %s", len(notes), args.project_id)

    stats = {"ok": 0, "failed": 0, "systemic_failed": 0, "hygiene_failed": 0, "gateway_filtered": 0,
             "groups_ok": 0, "groups_invalid": 0, "groups_retry": 0, "singles": 0, "answered": 0, "invalid": 0,
             "title_how": {}, "truncated": 0, "model_no_valid": 0,
             "retry_deferred": retry_counts["deferred"], "retry_quarantined": retry_counts["quarantined"]}
    sleep_s = 1.0 / args.qps if args.qps > 0 else 0
    fq = Path(args.failed_queue).resolve()
    for i, note in enumerate(notes):
        attempt = None
        if recovery_on:
            try:
                attempt = claim_attempt(sb, note, bank["_sha256"], extractor, args.run_tag, args.reannotate)
            except RecoveryUnavailable:
                recovery_on = False   # 表在、函数不在 (迁移只跑了一半): 已喊过, 这一轮照老办法
            except Exception as exc:  # noqa: BLE001
                # 占位这一下没成 (库抖了一下 / 超时): 只丢这一篇, 不调模型、不记次数, 这一批剩下的照常抽。
                # 算 systemic: 整批都这样 (ok == 0) 时照旧退出 1, 库真断了看得见。
                logger.warning("恢复队列占位没成 %s, 这一篇本轮跳过: %s", note["note_id"], exc)
                stats["failed"] += 1
                stats["systemic_failed"] += 1
                _append_failed(fq, note, args.project_id, [f"claim_failed: {type(exc).__name__}: {exc}"])
                continue
            else:
                if attempt is None:   # 读完队列之后别的 worker 占了这一篇 / 它还在等待期
                    stats["retry_deferred"] += 1
                    continue

        def finish(success: bool, error: str = "") -> None:
            if attempt is None:
                return
            try:
                finish_attempt(sb, note["note_id"], bank["_sha256"], extractor, args.run_tag,
                               attempt=attempt, success=success, error=error)
            except Exception as exc:  # noqa: BLE001
                # 收尾没写上不改这一篇的结果: 占位到期 (约 20 小时) 后下一轮自己会再认领, 不记次数。
                logger.warning("恢复队列收尾没写上 %s (success=%s error=%s): %s", note["note_id"], success, error, exc)

        try:
            res = annotate_note(bank, note, mapping, model=model, extractor=extractor,
                                run_tag=args.run_tag, single=args.single, code_only=args.code_only,
                                dry_run=args.dry_run, sleep_s=sleep_s, code_extractor=args.code_extractor,
                                early_stop_systemic=args.early_stop_systemic)
        except AssertionError as exc:
            logger.error("Hygiene assertion failed on %s: %s", note["note_id"], exc)
            stats["hygiene_failed"] += 1
            _append_failed(fq, note, args.project_id, [f"hygiene_failed: {exc}"])
            finish(False, "hygiene_failed")
            continue
        st = res["stats"]
        stats["title_how"][st["title_how"]] = stats["title_how"].get(st["title_how"], 0) + 1
        stats["truncated"] += int(st["truncated"])
        if args.dry_run:
            call_n = sum(1 for _ in fb.plan_calls(bank, single=args.single))
            logger.info("[dry-run] %s title=%r calls=%d rows=%d", note["note_id"],
                        (res["spans"]["title"] or "")[:30], call_n, len(res["rows"]))
            stats["ok"] += 1
            continue
        def tally() -> None:   # 只把落了结论的篇计进合计 (抽成的 / 判了零有效的); 接口失败的篇和之前一样不计
            for k in ("groups_ok", "groups_retry", "singles", "answered", "invalid"):
                stats[k] += st[k]
            stats["groups_invalid"] += st.get("groups_invalid", 0)

        if (attempt is not None and st.get("invalid", 0) > 0 and st.get("answered", 0) == 0
                and not _is_systemic(st, args.reannotate)):
            # 只数真的问过模型的题: 没有输入 / 跳过的题不在 invalid 里, 真的不适用的篇不会进队列。
            # attempt is None (v1.26 没跑) 时不走这一支: 和之前一样整篇落库、带标记。
            tally()
            stats["failed"] += 1
            stats["model_no_valid"] += 1
            finish(False, ERR_MODEL_INVALID)
            _append_failed(fq, note, args.project_id, [ERR_MODEL_INVALID])
            logger.error("模型题零有效 note_id=%s: 不写完成标记, 记一次失败; 自动最多试 %d 次, 之后隔离、要显式重放",
                         note["note_id"], MAX_AUTO_ATTEMPTS)
            continue
        if _is_systemic(st, args.reannotate):
            # 任何一组 api 失败就整篇不落行（哪怕别的组成功了）。落一半 = 标记题那行先落库,
            # 下轮 resume 跳过这篇, 失败的那几组永远补不回来 (codex review on #141)。
            stats["failed"] += 1
            stats["systemic_failed"] += 1
            errs = st.get("errors") or ["systemic"]
            # 原因也打一行日志(每条截 300 字, 只有异常文本、没有正文): failed_queue 是 worker 本地文件,
            # 调用方只看得到 stdout_tail。10-23 XIWU_phase2 一篇每次都 InternalServerError, 原因没处看。
            logger.warning("systemic %s: %s", note["note_id"], " | ".join(e[:300] for e in errs[-3:]))
            _append_failed(fq, note, args.project_id, errs)
            finish(False, "systemic")
            continue   # 下轮幂等重跑整篇
        try:
            if any(r.get("bank_sha256") != bank["_sha256"] or r.get("bank_version") != bank["bank_version"] for r in res["rows"]):
                raise RuntimeError("bank version or sha256 drifted before write")
            # ⚠️ 写序: 数值原值在前, 带标记题的答案在后。反过来的话 note_features 那一写
            # 失败时标记题已经落库 → 下轮 resume 跳过这篇, 原值永远缺 (codex review on #141)。
            # 副题库不写 note_features (D-128): 一篇一行、主键没有 run_tag, 写了会把 extractor_version 改成副题库的。
            if not secondary and not v2_code:
                write_raw_counts(sb, note["note_id"], res["raw_counts"], bank["bank_version"], dry_run=False)
            write_answers(sb, res["rows"], dry_run=False)
        except Exception as exc:  # noqa: BLE001
            # 日志只打类名 + code: 拒行时 PostgREST 的 details 是整行 (answer、evidence = 笔记原句), 这行会进 worker 的
            # stdout_tail, 而 worker 在 Railway 上判不出是不是公开日志。完整报错只留在 worker 本地的失败记录里 (下一行)。
            logger.warning("write rejected %s: %s", note["note_id"], brief_exc(exc))
            stats["failed"] += 1
            stats["systemic_failed"] += 1
            _append_failed(fq, note, args.project_id, [f"write_rejected: {exc}"])
            finish(False, "write_rejected")
            continue
        finish(True)
        stats["ok"] += 1
        if st.get("filtered"):
            stats["gateway_filtered"] += 1
            logger.warning("gateway_filtered %s: %d 组被中转站敏感词拦截, 这几题记 NULL 落库; 中转站关了拦截后用 "
                           "backfill-features reannotate 重抽 (D-125)", note["note_id"], st["filtered"])
        if st.get("errors"):
            # 落了行但过程里有非致命错误 (比如单问阶段的 api 抖动被后面的成功盖过): 也记一笔, 只做线索
            _append_failed(fq, note, args.project_id, ["partial: " + e for e in st["errors"]])
        tally()
        if i % 10 == 0:
            logger.info("[%d/%d] %s ok=%d failed=%d answered=%d invalid=%d",
                        i + 1, len(notes), note["note_id"], stats["ok"], stats["failed"],
                        stats["answered"], stats["invalid"])

    # 2026-10-12: 中转站后台看到缓存几乎没命中 —— 这里带出本进程实际的缓存读写 (判读见 annotate_essence_pass
    # 里 PROMPT_CACHE_USAGE 的注释)。只在真调过模型时才有: dry-run / --code-only 不 import 那个模块。
    _ess = sys.modules.get("annotate_essence_pass")
    if _ess is not None:
        stats["prompt_cache"] = _ess.prompt_cache_summary()
    _rf = sys.modules.get("relay_failover")   # D-148 备用中转站: 只在配了备用站 (mode 不是 primary_only) 时进 Done 行
    if _rf is not None and _rf.mode() != _rf.MODE_PRIMARY_ONLY:
        stats["relay"] = _rf.summary()
    model_total = stats["answered"] + stats["invalid"]
    stats["model_valid_rate"] = round(stats["answered"] / model_total, 4) if model_total else None
    if stats["model_no_valid"]:
        logger.error("特征恢复: 本轮 %d 篇模型题零有效 (已进恢复队列, 本轮判红); 另有等下一轮 %d 篇、已隔离 %d 篇; "
                     "有效答案 %d/%d", stats["model_no_valid"], stats["retry_deferred"], stats["retry_quarantined"],
                     stats["answered"], model_total)
    elif stats["retry_deferred"] or stats["retry_quarantined"]:
        logger.warning("特征恢复队列里的存量 (不算本轮失败): 等下一轮 %d 篇、已隔离 %d 篇。隔离的不会自动再抽, "
                       "要重抽用 backfill-features 点名 note_ids + reannotate。",
                       stats["retry_deferred"], stats["retry_quarantined"])
    elif model_total and stats["model_valid_rate"] < 0.5:
        logger.warning("特征有效答案率偏低：%d/%d；见invalid计数，零星无效保留D-083口径", stats["answered"], model_total)
    logger.info("Done: %s", json.dumps(stats, ensure_ascii=False))
    code = _exit_code_for_stats(stats)
    if code:
        logger.error("feature pass 判红: hygiene_failed=%d systemic_failed=%d model_no_valid=%d ok=%d",
                     stats["hygiene_failed"], stats["systemic_failed"], stats["model_no_valid"], stats["ok"])
    return code


def _append_failed(path: Path, note: dict, project_id: str, errors: list[str]) -> None:
    rec = {"note_id": note.get("note_id"), "project_id": project_id, "errors": errors,
           "attempted_at": _iso_now()}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    sys.exit(main())
