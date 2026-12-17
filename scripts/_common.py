"""
Shared utilities for Truth Vault sync scripts.

Centralises:
  - Supabase client creation (always service_role; cross-schema explicit)
  - Mapping yaml loading + validation
  - Tier extraction / intent mapping rule engines
  - Quarantine helper for undeclared fields
  - Logging setup
"""

from __future__ import annotations

import base64
import json
import logging
import math
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import yaml
from supabase import create_client, Client


# ─────────────────────────────────────────────────────────────────────────
# Client creation
# ─────────────────────────────────────────────────────────────────────────

def _jwt_role_or_none(token: str) -> Optional[str]:
    """Decode the role claim from a Supabase JWT without verifying signature.

    Supabase issues HS256 JWTs whose payload contains `{"role": "anon"}` or
    `{"role": "service_role"}` (plus iss/iat/exp). We only need to read the
    role to refuse anon keys — signature verification belongs on the server
    side, not in a CLI sync script. base64url decode of payload is enough.
    Returns None if anything about the token doesn't look like a JWT.
    """
    parts = token.split(".")
    if len(parts) != 3:
        return None
    payload_b64 = parts[1]
    padding = "=" * (-len(payload_b64) % 4)
    try:
        payload_bytes = base64.urlsafe_b64decode(payload_b64 + padding)
        payload = json.loads(payload_bytes)
    except (ValueError, json.JSONDecodeError):
        return None
    role = payload.get("role")
    return role if isinstance(role, str) else None


# Supabase 2024+ "API keys" format. The role is encoded in the prefix:
#   sb_secret_*      → server-only, equivalent to legacy service_role JWT
#   sb_publishable_* → client-safe, equivalent to legacy anon JWT
# These are NOT JWTs (no dots, opaque payload), so _jwt_role_or_none returns
# None for them. We have to recognize the prefix to validate role.
_SB_SECRET_PREFIX = "sb_secret_"
_SB_PUBLISHABLE_PREFIX = "sb_publishable_"


def get_supabase_client() -> Client:
    """Return a Supabase client using SERVICE_ROLE_KEY (RLS bypass).

    Sync scripts MUST use service_role; they perform system-level operations
    that write to multiple users' rows. See docs/09-system-integration.md
    "TV sync 脚本必须用 SERVICE ROLE KEY" for the security rationale.

    Accepts both key formats:
      - Legacy: long HS256 JWT (role=service_role in payload)
      - New (2024+): opaque token prefixed with `sb_secret_`

    Every call explicitly does .schema('truth_vault'/'autowriter'/'public'),
    which sets the schema per-request, so the client default doesn't matter.
    Do NOT pass ClientOptions(schema=None): on supabase-py 2.30.0 a None
    schema becomes a None Accept-Profile header and every .execute() raises
    `AttributeError: 'NoneType' object has no attribute 'encode'` BEFORE any
    request is sent — that bug is why all sync steps failed with truth_vault
    staying empty (debugged 2026-05-27, see docs/12).
    """
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY env vars must be set. "
            "See scripts/.env.example for the full list."
        )

    # 1. New-format API key — the role is in the prefix. Bail early before
    #    trying JWT decode (these are opaque, not JWTs).
    if key.startswith(_SB_PUBLISHABLE_PREFIX):
        raise RuntimeError(
            "SUPABASE_SERVICE_ROLE_KEY starts with 'sb_publishable_' — that's "
            "a publishable (anon-equivalent) key. Sync scripts need a secret "
            "key (starts with 'sb_secret_'). Check Supabase Dashboard → "
            "Settings → API."
        )
    if key.startswith(_SB_SECRET_PREFIX):
        return create_client(url, key)

    # 2. Legacy JWT format — decode payload and check the role claim.
    role = _jwt_role_or_none(key)
    if role is not None:
        if role != "service_role":
            raise RuntimeError(
                f"SUPABASE_SERVICE_ROLE_KEY has role={role!r}, expected 'service_role'. "
                "Sync scripts need service_role to bypass RLS. Check Supabase "
                "Dashboard → Settings → API → service_role secret."
            )
        return create_client(url, key)

    # 3. Neither prefix matched, and not a JWT — last-resort guardrail
    #    against pasting an obviously wrong value (empty / "your-key-here" /
    #    accidentally pasted publishable). We're deliberately permissive
    #    here because Supabase may introduce more formats in the future;
    #    only the most obvious mistakes get rejected.
    if "anon" in key.lower() or len(key) < 20:
        raise RuntimeError(
            "SUPABASE_SERVICE_ROLE_KEY doesn't look like a known Supabase key "
            "format (not a JWT, not sb_secret_*, and is suspiciously short or "
            "contains 'anon'). Check Supabase Dashboard → Settings → API."
        )
    return create_client(url, key)


# ─────────────────────────────────────────────────────────────────────────
# 库结构前置检查 (D-046)
# ─────────────────────────────────────────────────────────────────────────
#
# 治的是「合并 ≠ 部署」: 代码里新写一个列, 而承载它的迁移没在生产库跑过。
#
# 2026-08-27 真出过一次: PR #109 让每条 note upsert 都带 notes.last_seen_at,
# 迁移 notes_v1_9 却从没跑 → **每一条 upsert 都 PGRST204 失败**, 而且是
# 【逐行】失败 —— 几百条一模一样的 traceback 把唯一有用那行信息淹了; 又只在
# "有新行要写"的项目上命中(当天 16 个项目只炸 2 个), 于是整轮看着像个别项目
# 抽风。daily sync 连红 4 天才被发现。
#
# 所以这道闸的价值不在"能发现", 而在【把 4 天 × 逐行 traceback 压成 5 秒 × 一行】。
#
# 探测手法: 拿这些列做一次 `select ... limit 0`。列不存在时 PostgREST 直接回
# 42703 "column X does not exist" —— 这不是推测, 正是那次事故日志里对账查询
# 打出来的那条 warning。比读 information_schema 省事(PostgREST 不暴露它),
# 也不用为此建 RPC; 全程只读, limit 0 不取数据。
# 成功路径每张表一次往返(~9 次, 亚秒级), 只有失败时才逐列再探一遍点名。

# 本仓 sync 链路会写的列。来源: 2026-08-30 用 workflow 把 7 个写库脚本逐个盘了一遍,
# 再拿结果对生产库 information_schema 做确定性核对(当时 128 列全部存在)。
# 新增写入列时【必须】同步加到这里 —— 否则这道闸就漏掉了它, 事故会原样重演。
_REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "notes": (
        "note_id", "project_id", "feishu_record_id", "platform",
        "raw_content", "publish_url", "publish_time", "account_id",
        "tier", "tier_source", "intent", "title",
        "impressions", "reads", "interactions",
        "comments_count",   # D-062: 判爆依据, notes_v1_12 加的
        "content_format", "target_audience", "user_pain_point", "product_focus",
        "direction_subtype", "hit_blue_keywords", "target_blue_keywords",
        "pinned_comment", "raw_extra",
        "data_quality_status", "data_quality_flags",
        "actual_audience_data", "audience_actual_synced_at",
        "last_seen_at", "last_seen_run_id",
        "essence_annotated_at", "essence_annotated_by",
        "essence_annotation_mode", "essence_vocab_version",
        "emotional_valence", "emotional_lever", "emotional_intensity",
        "human_truth_archetype", "inferred_audience_profile", "trend_dependencies",
        "audience_inferred_at",   # 批 4 ⑩c: write_essence_back 和人群画像一起写 (notes_v1_2 就有这一列, 一直没人写)
        "source_autowriter_item_id", "source_autowriter_version_id",
        "synced_autowriter_item_id", "synced_to_aw_at",
        # ssll 那对孪生列 —— sync_truth_vault_baokuan_to_sanshengliubu.mark_synced()
        # 每条推成功的爆款都写, retract 分支再置 NULL。手工列清单时漏过一次
        # (只记了 autowriter 那对), 靠 2026-08-30 那轮对抗盘点抓回来。
        "synced_to_ssll_at", "synced_ssll_reference_sample_id",
    ),
    "accounts": ("account_id", "platform", "owner_type", "first_seen_at"),
    "comments": (
        "comment_id", "note_id", "project_id", "content", "comment_role",
        "comment_order", "parent_comment_id", "is_pinned", "is_displayed", "created_at",
    ),
    "metric_snapshots": (
        "note_id", "source", "window_label", "collected_at", "hours_since_publish",
        "impressions", "reads", "interactions", "likes", "saves", "shares",
        "comments_count", "hit_blue_keywords", "keyword_rank", "search_rank",
    ),
    "projects": (
        "project_id", "brand", "product", "category", "platform", "mapping_config",
        "schema_family", "start_date", "end_date", "tier_thresholds",
        # tier_thresholds 已废(D-062), 但同步每轮仍显式写 NULL(见 ensure_project_exists), 所以列仍是前置。
    ),
    "prepublish_evaluations": (
        "autowriter_item_id", "evaluator_type", "evaluator_id", "decision", "created_at",
    ),
    "flywheel_lesson_annotations": (
        "note_id", "why_it_worked", "transferable_tactic", "hook_type", "structure",
        "curated_at", "curated_by", "curator_version",
    ),
    "undeclared_fields_quarantine": (
        "project_id", "feishu_record_id", "undeclared_field_names",
        "raw_row", "reason", "status", "quarantined_at",
    ),
    # librarian/core.py put_cache() 写的 —— 不在 scripts/ 下, 所以按脚本盘点时会漏。
    # 收进来是因为 daily-sync 确实碰这张表(prune_librarian_cache 那一步)。
    "flywheel_librarian_cache": (
        "cache_key", "consumer", "project_id", "brief_digest",
        "library_version", "selected", "created_at", "last_hit_at",
        "select_ms",        # D-074: 冷路径耗时, notes_v1_16 加的
    ),
}

# ── 以下三类【故意不收】, 免得下一个人"顺手补全"反而把闸弄坏 ──────────────
#
# ① 触发器写的列: notes.era_tag / notes.updated_at / notes.ingested_at /
#    projects.updated_at / accounts.updated_at / flywheel_lesson_annotations.updated_at
#    / audit_log.* —— 这些【我们的代码从来不发】, 是 schemas/notes_v1_2.sql 里的
#    BEFORE/AFTER 触发器写的。而列和触发器出自【同一个迁移文件】, 不可能只缺一半:
#    列没了触发器也没了, 于是"触发器要写一个不存在的列"这种态压根构造不出来。
#    收进来只会白花往返, 不会多挡住任何东西。
#
# ② 另一个库的表: public.reference_samples 在【三生六部那个 Supabase 实例】上,
#    不是本库。本函数拿的是 TV 的 client, 探不到, 也不该由 TV 的 sync 替它把关。
#
# ③ autowriter schema: 本函数只探 truth_vault。autowriter 的漂移该由写它的那个
#    脚本自己把关(它跑在另一条链路上, 挂了不该拖红夜间 TV 同步)。

# 哪个迁移文件加的 —— 报错时直接把"该跑哪个"说出来, 别让人再去翻 README 对清单。
# 只列【后加的、容易漏跑】的; 其余落回通用提示(建表迁移漏了的话报错会非常明显)。
_COLUMN_MIGRATION: dict[str, str] = {
    "last_seen_at":     "schemas/notes_v1_9_last_seen_reconcile.sql",
    "last_seen_run_id": "schemas/notes_v1_9_last_seen_reconcile.sql",
    "comments_count":   "schemas/notes_v1_12_comment_tier.sql",   # D-062
    "select_ms":        "schemas/notes_v1_16_librarian_select_ms.sql",  # D-074
}


def assert_db_schema_ready(client: Client, tables: Optional[Iterable[str]] = None) -> None:
    """开跑前核一次: 本仓会写的列在库里是否都存在; 缺了就【立刻】停, 别逐行撞墙。

    tables 不给就核 _REQUIRED_COLUMNS 全部。放在任何写入之前调用。
    列都在 → 静默返回。缺列 → RuntimeError, 消息里点名缺哪些、该跑哪个迁移。
    """
    names = tuple(tables) if tables is not None else tuple(_REQUIRED_COLUMNS)
    missing: list[str] = []
    for table in names:
        cols = _REQUIRED_COLUMNS.get(table)
        if not cols:
            continue
        try:
            client.schema("truth_vault").table(table).select(",".join(cols)).limit(0).execute()
        except Exception:
            # 整批探失败 → 逐列再探一遍, 把【所有】缺的列一次点全。
            # (PostgREST 一次只报第一个缺的, 一次修一个要来回好几轮。)
            for col in cols:
                try:
                    client.schema("truth_vault").table(table).select(col).limit(0).execute()
                except Exception:
                    missing.append(f"truth_vault.{table}.{col}")
    if not missing:
        return
    migrations = sorted({
        _COLUMN_MIGRATION[m.rsplit(".", 1)[-1]]
        for m in missing if m.rsplit(".", 1)[-1] in _COLUMN_MIGRATION
    })
    todo = ("请先应用: " + " · ".join(migrations)) if migrations else (
        "请对照 scripts/README.md 的「Step 0 · 必做前置 migrations」逐条确认 schemas/ 下的迁移都跑过了"
    )
    raise RuntimeError(
        f"库结构没跟上代码 —— 本仓会写的 {len(missing)} 个列在生产库里不存在:\n"
        + "\n".join(f"    · {m}" for m in missing)
        + f"\n  {todo}\n"
        "  (这道闸是 D-046: 2026-08-27 同类问题让 daily sync 连红 4 天 —— "
        "当时是每条 upsert 各撞一次墙, 几百条 traceback 淹掉了唯一有用的那行。"
        "现在改成开跑前一次性报出来。)"
    )


# ─────────────────────────────────────────────────────────────────────────
# Mapping yaml
# ─────────────────────────────────────────────────────────────────────────

_MAPPINGS_DIR = Path(__file__).resolve().parent.parent / "mappings"


_ALLOWED_TIER_SOURCES = {"状态字段", "备注字段"}
_ALLOWED_TITLE_EXTRACTION = {"column", "markers", "none"}   # docs/28 §3 第 4 条
# sync_config.sync_interval (D-047): 只认这两个值; 不写 = 每晚跑 (只为老 mapping 兼容, skip_on_demand_on_cron 照跑)。
_ALLOWED_SYNC_INTERVALS = {"daily", "on_demand"}

# mapping yaml 允许出现的顶层键 (A11)。新增键要【同步】加进来, 否则 load_mapping 直接红。
# 这份清单是 2026-09-22 从 18 份 mapping 的并集取的, 外加 brand_aliases(Q3 要写进 14 份,
# 而它此前一份都没有 —— 正是"键名拼错没人知道"风险最大的那种新键)。
_ALLOWED_MAPPING_KEYS = {
    "project_id", "platform", "version", "brand", "product", "category",
    "start_date", "end_date", "schema_family", "onboarding_meta", "sync_config",
    "field_mapping", "project_specific_fields_to_raw_extra", "computed_fields",
    "intent_mapping", "tier_extraction", "title_extraction", "brand_aliases",
    "capabilities_absent", "compliance", "metrics_from_kv_text",
    "content_inherit_from_previous_row", "data_supplement_needed",
    "direction_decomposition", "direction_from_content", "excluded_directions",
    "reference_sub_direction_prompt",
    "direction_ignore_tokens",       # I-17 (2026-11-25): 方向格里不是方向的标 (BJS_phase2 的 成人款 / 儿童款), 查表前去掉
}


def load_mapping(project_id: str) -> dict:
    """Load `mappings/<project_id>.yaml`. Validates required keys exist
    and that any closed-set fields (e.g. tier_extraction.source) have
    legal values.
    """
    path = _MAPPINGS_DIR / f"{project_id}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Mapping yaml not found: {path}")
    with open(path, encoding="utf-8") as f:
        m = yaml.safe_load(f)
    required = {"project_id", "field_mapping"}
    missing = required - set(m.keys())
    if missing:
        raise ValueError(f"{path}: missing required keys: {missing}")
    if m["project_id"] != project_id:
        raise ValueError(
            f"{path}: project_id in yaml ({m['project_id']!r}) "
            f"does not match filename ({project_id!r})"
        )
    # tier_extraction.source picks which intermediate (_status_raw vs
    # _note_for_tier) the rule engine reads. A typo in the yaml ("souce",
    # "状态") used to silently fall back to "状态字段" via .get(default),
    # which means C-family projects (TGV/QSHG that map 备注→_note_for_tier)
    # would silently drop their tier. Reject unknown values here instead.
    tier_extraction = m.get("tier_extraction") or {}
    if "source" in tier_extraction:
        src = tier_extraction["source"]
        if src not in _ALLOWED_TIER_SOURCES:
            raise ValueError(
                f"{path}: tier_extraction.source={src!r} not in "
                f"{sorted(_ALLOWED_TIER_SOURCES)}. Check for typos."
            )
    _reject_shadowed_tier_rules(path, tier_extraction.get("rules") or [])
    # 内容特征层 (docs/28 §3 第 4 条): 标题从哪拿。缺省 none —— 宁可标题类题目全记 NULL,
    # 也不让一个拼错的值 (marker / colum) 静默退成"没有标题"而没人知道。
    te = m.get("title_extraction", "none")
    if te not in _ALLOWED_TITLE_EXTRACTION:
        raise ValueError(
            f"{path}: title_extraction={te!r} not in {sorted(_ALLOWED_TITLE_EXTRACTION)}. Check for typos."
        )
    aliases = m.get("brand_aliases")
    if aliases is not None and (not isinstance(aliases, list)
                                or not all(isinstance(a, str) and a.strip() for a in aliases)):
        raise ValueError(f"{path}: brand_aliases 必须是非空字符串的列表")
    # 内容层 (D-140): direction_decomposition.<方向>.layer 只能是 P / T / Q / J。写错一个字母 (如 "p" / "产品")
    # 不会报错, 只会让这个方向静默退回 token 规则或 intent —— 所以在这里挡。
    for dname, d in (m.get("direction_decomposition") or {}).items():
        if isinstance(d, dict) and "layer" in d and d["layer"] not in CONTENT_LAYERS:
            raise ValueError(f"{path}: direction_decomposition[{dname!r}].layer={d['layer']!r} "
                             f"不在 {list(CONTENT_LAYERS)} 里 (P 产品贴 / T 流量贴 / Q 提问贴 / J 精品贴)")
    # 方向格里要忽略的标 (I-17): 非空字符串的列表, 而且不能同时是一个方向 (那样它永远查不到)。
    ign = m.get("direction_ignore_tokens")
    if ign is not None:
        if not isinstance(ign, list) or not all(isinstance(t, str) and t.strip() for t in ign):
            raise ValueError(f"{path}: direction_ignore_tokens 必须是非空字符串的列表")
        both = sorted(set(ign) & set((m.get("direction_decomposition") or {}).keys()))
        if both:
            raise ValueError(f"{path}: {both} 既在 direction_ignore_tokens 里又是 direction_decomposition 的方向, 二选一")
    # sync_interval 闭集 (D-047): 夜跑判「跳不跳」只认 == "on_demand"。以前拼错 (ondemand / on-demand) 或写模板里列过的
    # weekly (从没实现) 都会静默当成 daily, 没验证过的表当晚就自动入库、按没拍板的方向做付费标注。不写照旧 = 每晚跑。
    sc = m.get("sync_config")
    si = sc.get("sync_interval") if isinstance(sc, dict) else None
    if si is not None and si not in _ALLOWED_SYNC_INTERVALS:
        raise ValueError(
            f"{path}: sync_config.sync_interval={si!r} 不在 {sorted(_ALLOWED_SYNC_INTERVALS)} 里。"
            f"没验证过的表写 on_demand, 验证过要进夜跑写 daily (D-047)。"
        )
    # ── 顶层键白名单 (A11, 2026-09-22)────────────────────────────────────────
    # 拼错一个顶层键, 今天的失效方式是【静默】: 上面每一处都是 m.get(...), 取不到就退成
    # 默认值, 整段校验跳过。brand_aliases 就是典型 —— 写成 brand_alias 的话 :329 拿到
    # None, 形状校验整段不跑, 特征层的品牌词典少了一半, 没有任何地方会红。
    # capabilities_absent 拼错同理(D-056 那套硬规矩全部绕过)。
    # ⚠️ 挡不住什么(D-051): 只挡【拼错/没登记】的键名, 挡不住键名对但内容错;
    # 也挡不住漏写一个【本该有】的键 —— 那是 preflight 和各自的形状校验的事。
    unknown = set(m.keys()) - _ALLOWED_MAPPING_KEYS
    if unknown:
        raise ValueError(
            f"{path}: 未登记的顶层键 {sorted(unknown)}。"
            f"拼错的话会静默失效(所有读取点都是 .get, 取不到就退默认值); "
            f"确实要新增就同步加进 _common._ALLOWED_MAPPING_KEYS。"
        )
    # ── field_mapping 右侧必须是真列或登记过的中间量 (2026-10-08 审计 B-16) ─────────────
    # 以前只校左侧(飞书列名)与闭集词表, 右侧写什么都收。写错一个列名 (``publish_tiem``) 的
    # 失效方式是: transform_row 把它当 notes 列塞进 upsert → PostgREST 400 整块拒 → 退回逐行
    # 又全拒 → 这个项目当晚 0 行入库, 日志里是 500 条 "per-row note upsert failed"。写成一个
    # 没登记的下划线中间量 (``_statusraw``) 更坏: 没人读它, tier 静默 NULL, 一行不报。
    bad_targets = sorted({
        str(t) for t in (m.get("field_mapping") or {}).values()
        if str(t) not in _KNOWN_NOTE_COLUMNS and str(t) not in _KNOWN_INTERMEDIATES
    })
    if bad_targets:
        raise ValueError(
            f"{path}: field_mapping 的目标 {bad_targets} 既不是 truth_vault.notes 的列, "
            f"也不是登记过的中间量。列名拼错会让这个项目整晚 0 行入库; 中间量拼错会让 tier / "
            f"intent 静默 NULL。真要加列: 先 schemas/ 迁移, 再加进 _common._KNOWN_NOTE_COLUMNS; "
            f"真要加中间量: 在 transform_row 里接上读它的代码, 再加进 _KNOWN_INTERMEDIATES。"
        )
    return m


# truth_vault.notes 的列 (按 2026-10-08 生产 information_schema 抄下来, 与 schemas/notes_v1_*
# 一致)。field_mapping 右侧只能落在这里或 _KNOWN_INTERMEDIATES 里。加列的顺序: 先迁移, 再这里。
_KNOWN_NOTE_COLUMNS = frozenset({
    "note_id", "project_id", "account_id", "source_sanshengliubu_output_id",
    "source_autowriter_item_id", "source_autowriter_version_id", "title", "body", "hashtags",
    "raw_content", "intent", "content_format", "emotional_lever", "emotional_valence",
    "emotional_intensity", "human_truth_archetype", "trend_dependencies", "target_audience",
    "inferred_audience_profile", "actual_audience_data", "user_pain_point", "product_focus",
    "direction_subtype", "publish_time", "publish_url", "target_blue_keywords", "impressions",
    "reads", "interactions", "hit_blue_keywords", "read_rate", "interaction_rate", "tier",
    "tier_source", "data_quality_status", "data_quality_flags", "pinned_comment",
    "has_compliance_issue", "compliance_notes", "essence_annotated_by", "essence_annotated_at",
    "essence_vocab_version", "essence_annotation_mode", "audience_inferred_at",
    "audience_actual_synced_at", "synced_to_ssll_at", "synced_to_aw_at",
    "synced_ssll_reference_sample_id", "synced_autowriter_item_id", "raw_extra", "era_tag",
    "feishu_record_id", "platform", "ingested_at", "created_at", "updated_at", "last_seen_at",
    "last_seen_run_id", "comments_count",
    # metric_snapshots 的分项: transform_row 先收进 note 再拆到 metric_dict (likes/saves/shares
    # 走 _NUMERIC_COLS), 这里一并放行, 否则早期表的分列映射会被挡。
    "likes", "saves", "shares", "search_rank", "keyword_rank",
})

# 下划线开头的中间量: transform_row 之后有代码读它才算数。17 张表 2026-10-08 实际用到的全在这,
# 外加模板 / onboarder 会写出来、transform_row 当"剩下的中间量"收进 raw_extra 的两个 (codex review on #169)。
_KNOWN_INTERMEDIATES = frozenset({
    "_status_raw", "_note_for_tier", "_note_status_raw", "_published_status",
    "_intent_raw", "_direction_raw", "_audience_raw", "_account_name",
    "_comment_text",
    # 「随贴评论素人」= 发这条随贴评论的素人编号, 不是评论 (列体检 2026-11-25 §3a #1)。以前映成 _comment_text_persona,
    # 被评论同步拼进 comments: 纯数字的编号被丢掉, 带字母的成了假评论。现在映成 _commenter_codes, transform_row 存成
    # raw_extra._commenter_codes 编号列表, 评论同步不读它。旧名从这里拿掉: 哪份 mapping 还写旧名, 加载时就红。
    "_commenter_codes",
    "_account_followers", "_account_url",       # mappings/_template.yaml:95 / onboarder/corpus.py:50 —— 透传进 raw_extra
})


def skip_on_demand_on_cron(sync_interval: Optional[str], scheduled: bool) -> bool:
    """夜间 cron(scheduled=True)是否应跳过该项目。

    sync_interval=on_demand 的项目【只】在显式 dispatch / 改成 daily 后才进夜间 cron ——
    防新接的表(填了飞书坐标但还没 preflight 验证)被 02:00 cron 自动灌(codex PR#67 review)。
    on_demand 是 onboarder 起草的安全默认: 接表填坐标 → preflight → 显式跑验证 → 改 daily。
    保守: 只有【确实 cron】且【确实 on_demand】才跳; 显式 dispatch / 本地手跑照跑, 不挡人工。

    ⚠️ 这个判据 daily-sync 里【每一个自动处理步骤】都要用同一份 —— 2026-08-30 之前它只
    挡住了「入库」那一步, essence 标注那步是裸 `for f in mappings/*.yaml` 全遍历, 于是
    on_demand 项目的笔记一落库, 当晚就会被 LLM 按【还没拍板】的方向拆解标注, 而标注按
    essence_annotated_at IS NULL 取, 标完即固化、顺着经验卡→三生六部→autowriter 传下去。
    那道闸的本意("没验证过的表不许自动处理")被只实现了一半。见 D-047。
    """
    return scheduled and sync_interval == "on_demand"


def _reject_shadowed_tier_rules(path, rules: list[dict]) -> None:
    """规则列序里靠前的短针,不许把靠后的长针整条遮死。

    `_first_matching_tier` 取【首个】命中,所以短针在前 = 长针永远不可达。
    实测(2026-08-28,BJS_phase1 起草稿):
        - match_contains: ["爆贴", "爆帖"]   → 爆        # 「伪爆帖500」在这里就命中了
        - match_contains: ["伪爆帖", "伪20评"] → 数据异常   # ← 永远走不到
    后果最严重的一类:运营手工标的假数据被判成【爆】,再叠加 synthetic 那道网当时也漏
    (只认「伪爆贴」不认「伪爆帖」),假爆款就以真爆款身份进了飞轮和看板爆款率。
    这是纯静态可查的 —— 全部既有 mapping 扫过零误报,唯一命中就是上面那条。
    修法是【调列序】:长针(伪爆帖)排到短针(爆帖)前面,与「爆贴预备 先于 爆贴」同理。
    """
    seen: list[tuple[str, Any, int]] = []
    for i, rule in enumerate(rules):
        needles = rule.get("match_contains")
        # 写成裸字符串(而不是列表)时别按字符逐个拆 —— 那会拿单字去比子串, 报一堆假遮死。
        # 这种 mapping 本身就坏(引擎也会逐字符匹配), 但那不是这道 lint 该报的错。
        if not isinstance(needles, list):
            continue
        for needle in map(str, needles):
            for prev_needle, prev_tier, prev_i in seen:
                if prev_needle != needle and prev_needle in needle:
                    raise ValueError(
                        f"{path}: tier 规则列序把长针遮死了 —— 规则#{prev_i} 的"
                        f"「{prev_needle}」(→{prev_tier})是规则#{i} 的「{needle}」"
                        f"(→{rule.get('tier')})的子串, 首个命中原则下后者永远不可达。"
                        f"把「{needle}」那条【上移】到「{prev_needle}」之前。"
                    )
            seen.append((needle, rule.get("tier"), i))


# ─────────────────────────────────────────────────────────────────────────
# Tier / intent / direction rule engines
# ─────────────────────────────────────────────────────────────────────────

# 状态【等级】优先级 —— 多选状态栏同时挂多个状态时, 取等级最高的那个为准。
# 数值只表相对大小; 顺序对齐既有规则表(大爆>爆>预备>参考>风控>趴>评估中>未知), 唯一修正是把
# 【爆】提到【预备】之上: 爆贴预备升成爆贴/大爆后, 不能再被列序里靠前的「预备」规则截胡
# (那会把已验证的爆款错判成预备、漏出爆款口径 —— 见本次修复)。所有 mapping 共用此表。
# 2026-09-17 (D-062): 评估中 成为正式档位(评论数 20~50), 插在 趴 之下、未知 之上 ——
#   运营的多选状态是追加式的(['评估中','无水花'] = 先评估、后判死), 后来的判决要能压过它,
#   所以 趴 仍高于 评估中; 而它比 未知 有信息, 高于 未知。其余相对顺序一个没动。
# 2026-11-25 (I-01 第 1 部分): 删除 插在 趴 之下、评估中 之上。linkcheck 10-26 起给死链写「链接失效」并保留热度标
#   (运营要爆过的帖留在参考库), 映成 删除 (D-119 #13 删帖状态 → 删除)。爆 / 大爆 + 链接失效 仍是 爆 / 大爆;
#   链接失效 + 观察中 / 评估中 → 删除 (帖子没了, 评估不会再有结论); 链接失效 + 无水花 → 趴 (已经判过死)。
_TIER_RANK = {"大爆": 9, "爆": 8, "预备": 7, "参考": 6, "风控": 5, "趴": 4, "删除": 3, "评估中": 2, "未知": 1}

# 风控否决位(统一表评估 A2, D-124): 多选格里任一标判成 风控 → 整格就是 风控, 不进 _TIER_RANK 择优。
# 风控说的是"这条还能不能看", 和"它有多火"不是一个维度; 「风控中」人会填进「流量状态」(运营 2026-10-22
# 第 9 条), 巡查机器人 linkcheck 在链接失效 / 上游标违规时也会写, 而且从来不摘 (ops-answers-2026-10-22 §8.2),
# 所以 ['爆贴','风控中'] 这种热度档 × 风控标同格会常见 —— 按 rank 取最高会判 爆,
# 风控帖照样进书架 / L2 正例。人工摘掉「风控中」后格子里没有风控标, 自然回到机器判的档。
# 只管多选 token: 单值 / C 家族「备注字段」长文本仍按规则列序取首个命中, 不在这里改语义。
_VETO_TIER = "风控"


def _status_tokens(raw_status: Any) -> list[str]:
    """飞书「状态/流量状态」cell → 各【独立状态标】列表。

    - 多选字段(list)→ 每个选项一个 token(再按 ，,、/| 兜底拆一次, 防一格塞多状态)。
      这是本次修复的关键: 多选时必须逐标判级再取最高, 不能把 "爆贴预备, 爆贴" 拼成一
      整串靠规则列序命中(那样「预备」永远先于「爆」命中)。
    - 单值(str/dict)→ 整串当一个 token, 保持旧的整串子串匹配语义不变。C 家族「备注字段」
      判级是长文本, 不能乱拆, 故只对多选 list 做拆分。
    """
    if isinstance(raw_status, list):
        toks: list[str] = []
        for x in raw_status:
            s = str(x.get("text", "")) if isinstance(x, dict) else str(x)
            for sep in ("，", "、", "/", "|"):
                s = s.replace(sep, ",")
            for part in s.split(","):
                p = part.strip()
                if p:
                    toks.append(p)
        return toks
    s = _direction_key(raw_status)
    return [s] if s else []


def _first_matching_tier(text: str, rules: list[dict]) -> Optional[str]:
    """单个状态值按 yaml 规则【顺序】取首个命中的 tier。

    规则列序在这里只负责【单值内消歧】: "爆贴预备" ⊃ "爆贴", 预备规则列在爆规则之前 →
    纯预备标正确判预备(不会被爆规则的子串命中误升)。跨多个状态值的择优交给
    _TIER_RANK(取最高级), 不再依赖规则列序 —— 这正是修复点。
    """
    for rule in rules:
        if "match_contains" in rule:
            for needle in rule["match_contains"]:
                if needle in text:
                    return rule.get("tier")
    return None


def extract_tier(raw_status: Any, rules: list[dict]) -> Optional[str]:
    """把飞书「状态」cell 判成 notes.tier。

    多选状态栏(list)同时挂多个状态时, 取【等级最高】的那个(_TIER_RANK):
      爆贴预备 + 爆贴  → 爆     (旧逻辑误判成 预备 —— 列序里 预备 在 爆 之前先命中)
      爆贴预备 + 大爆  → 大爆
    例外是风控否决位(_VETO_TIER): 任一标判成 风控 → 风控, 爆贴 + 风控中 → 风控。
    单选 / 单值 cell 行为与旧版完全一致。None / 空 → default。
    """
    if raw_status is None:
        return _default_tier(rules)
    tokens = _status_tokens(raw_status)
    if not tokens:
        return _default_tier(rules)
    hits = [t for t in (_first_matching_tier(tok, rules) for tok in tokens) if t is not None]
    if not hits:
        return _default_tier(rules)
    if _VETO_TIER in hits:
        return _VETO_TIER
    return max(hits, key=lambda t: _TIER_RANK.get(t, 0))


def _default_tier(rules: list[dict]) -> Optional[str]:
    for r in rules:
        if "default" in r:
            return r["default"]
    return None


# notes.intent 的 CHECK 约束取值(schemas/notes_v1_2.sql:200)。map_intent 必须只产出
# 这几个值或 None,否则 upsert 撞 check constraint(codex PR#53)。
_INTENT_ENUM = frozenset({"traffic", "conversion", "educational", "mixed", "other"})


def map_intent(raw_intent: Any, mapping: dict) -> Optional[str]:
    """把飞书「发布笔记」cell 映射成 notes.intent 合法 enum(或 None)。

    两个坑一起处理:
      1. Feishu 可能返回 list(多选 / list[str])或 {'text':...} dict —— 直接拿它做
         intent_mapping 的 dict-key 查找会 `TypeError: unhashable type: 'list'`
         (PR#51 NRT_2 全表 sync 失败根因)。先用 _direction_key 把每个元素展平成字符串。
      2. notes.intent 有 CHECK(只准 traffic/conversion/educational/mixed/other)。
         多选映射到【多个不同 intent】→ 收敛为 'mixed';有值但都没映射到合法 enum
         → 'other'。绝不把原始中文 / 逗号拼接串写进 intent,否则撞 check constraint(PR#53)。
    空 cell → None(intent 列 nullable)。
    """
    if raw_intent is None:
        return None
    raws = raw_intent if isinstance(raw_intent, list) else [raw_intent]
    values = [k for k in (_direction_key(v) for v in raws) if k]
    if not values:
        return None
    mapped = set()
    for v in values:
        m = mapping.get(v, v)        # 按 yaml 映射;无映射退回原值(原值恰好是合法 enum 也接受)
        if m in _INTENT_ENUM:
            mapped.add(m)
    if len(mapped) == 1:
        return next(iter(mapped))
    if len(mapped) >= 2:
        return "mixed"               # 多选落到多个 intent → mixed
    return "other"                   # 有值但都没落到合法 enum → other(不写非法字符串)


# ─────────────────────────────────────────────────────────────────────────
# Note ID generator
# ─────────────────────────────────────────────────────────────────────────

def make_note_id(project_id: str, feishu_record_id: str) -> str:
    """truth_vault.notes.note_id rule (see docs/02-schema-v1.md):
        f"{project_id}_{feishu_record_id}"
    """
    return f"{project_id}_{feishu_record_id}"


# ── 新表的飞书坐标不进仓库 (W-69, 照 11-23 交接的规矩: 表的 app_token 不进代码、文档、Actions 日志) ─────────────
# mapping 只写 sync_config.coords: db, 坐标在 truth_vault.feishu_sources (schemas/notes_v1_41_feishu_sources.sql),
# 由 owner 在 SQL editor 填。老的 19 份 mapping 照旧写字面值 (scripts/check_mapping_coords.py 的名单), 行为不变。
FEISHU_SOURCES_TABLE = "feishu_sources"
FEISHU_SOURCES_MIGRATION = "schemas/notes_v1_41_feishu_sources.sql"
_COORD_LITERAL_KEYS = ("feishu_app_token", "feishu_table_id", "feishu_view_id")


class FeishuCoordsNotReady(RuntimeError):
    """coords: db, 可这个项目的坐标还没进库 (表没建 / 0 行)。D-153: 当作还没接入 ——
    调用方把 str(exc) 打成一行 (里面没有任何表标识), 跳过这个项目, 退出码和没接入的项目一样。"""


class FeishuCoordsReadError(RuntimeError):
    """coords: db, 可坐标读不动 (连不上库 / 钥匙不对 / 超时 / 没权限 …) 或者读到的值不像表标识。
    这不是「还没接入」(D-153 只认没有这张表): 调用方把 str(exc) 打成一行 (里面没有任何表标识), 按出错退出
    (同步 2, preflight 2), 别让这个项目当晚悄悄不入库还报绿。"""


_FEISHU_COORD_RE = re.compile(r"[A-Za-z0-9]+")   # 表标识只有字母数字; 贴了整条链接的话, mask 和换后 4 位都盖不住里面那段


def feishu_tail(value: Any) -> str:
    """表标识进日志只留后 4 位 (和写作台一样)。"""
    s = str(value or "")
    return f"…{s[-4:]}" if s else "(空)"


def scrub_feishu_coords(text: str, specs: Any) -> str:
    """报错文本里出现的 app_token / table_id / view_id 换成后 4 位 (长的先换)。"""
    vals = {str(sp.get(k)) for sp in (specs or ()) for k in ("app_token", "table_id", "view_id") if sp.get(k)}
    for v in sorted(vals, key=len, reverse=True):
        text = text.replace(v, feishu_tail(v))
    return text


def _feishu_coords_mode(sc: dict) -> Optional[str]:
    """sync_config.coords: 不写 → None (老写法); db → 'db'。写错 / 和字面坐标同时写 → ValueError (配置错, 要响)。"""
    coords = sc.get("coords")
    if coords is None:
        return None
    if coords != "db":
        raise ValueError(f"sync_config.coords={coords!r}: 只能写 db (坐标在 truth_vault.{FEISHU_SOURCES_TABLE}), 或者不写")
    literal = [k for k in _COORD_LITERAL_KEYS if sc.get(k)] + (["tables"] if sc.get("tables") else [])
    if literal:
        raise ValueError(f"sync_config 写了 coords: db, 又写了 {literal}: 二选一。"
                         f"新表的坐标只放 truth_vault.{FEISHU_SOURCES_TABLE}, 不进仓库。")
    return "db"


def _read_feishu_sources(project_id: str, client_factory) -> list[dict]:
    """truth_vault.feishu_sources 里这个项目的行 → 表定位符列表。只读 (select)。
    在 GitHub Actions 里, 读到的每个值先打一行 ::add-mask::, 再交给别处用。"""
    where = f"project {project_id}: sync_config.coords=db"
    skip = "→ 当作还没接入, 跳过"
    try:
        sb = client_factory()
    except Exception as exc:  # noqa: BLE001  没配 SUPABASE_URL / KEY, 或钥匙不对
        raise FeishuCoordsReadError(
            f"{where}, 连不上库 ({type(exc).__name__}: SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY 没配或不对)") from None
    try:
        rows = (sb.schema("truth_vault").table(FEISHU_SOURCES_TABLE)
                .select("app_token, table_id, view_id")
                .eq("project_id", project_id).order("table_id").execute()).data or []
    except Exception as exc:  # noqa: BLE001
        if is_missing_db_object(exc):
            raise FeishuCoordsNotReady(
                f"{where}, 库里还没有 truth_vault.{FEISHU_SOURCES_TABLE} ({FEISHU_SOURCES_MIGRATION} 还没跑) {skip}") from None
        code = getattr(exc, "code", None)
        code = f" code={code}" if isinstance(code, str) and code else ""
        # 只写异常类名和 code: 报错正文里可能带着回包原文。超时 / 没权限 / 钥匙过期 / 断网都算出错, 不算没接入 (D-153)
        raise FeishuCoordsReadError(
            f"{where}, 读 truth_vault.{FEISHU_SOURCES_TABLE} 出错 ({type(exc).__name__}{code})") from None
    if not rows:
        raise FeishuCoordsNotReady(f"{where}, truth_vault.{FEISHU_SOURCES_TABLE} 里还没有这个项目的行 {skip}")

    def _clean(v: Any) -> Optional[str]:
        s = str(v).strip() if v is not None else ""
        return s or None

    specs = [{"app_token": _clean(r.get("app_token")), "table_id": _clean(r.get("table_id")),
              "view_id": _clean(r.get("view_id"))} for r in rows]
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for sp in specs:
            for v in sp.values():
                for part in (v or "").splitlines():   # 一行一个: 值里混进换行的话, 整串 mask 只盖得住第一行
                    if part.strip():
                        print(f"::add-mask::{part.strip()}", flush=True)
    bad = sorted({k for sp in specs for k, v in sp.items() if v is not None and not _FEISHU_COORD_RE.fullmatch(v)})
    if bad:   # 只报键名, 不报值
        raise FeishuCoordsReadError(f"{where}, truth_vault.{FEISHU_SOURCES_TABLE} 里的 {bad} 格式不对 "
                                    f"(只许字母数字: 填 id 本身, 别贴整条链接)")
    return specs


def resolve_feishu_tables(sync_config: Optional[dict], project_id: Optional[str] = None,
                          client_factory=None) -> list[dict]:
    """把 sync_config 归一成"飞书表定位符列表",支持三种形态:

      · 坐标存库(W-69, 新表都这样): sync_config['coords'] = 'db'
        → 读 truth_vault.feishu_sources 里 project_id 的行(一行一张表), 要 project_id 和
          client_factory(调用方传自己的 get_supabase_client; 不传就用本模块的)。
          表没建 / 0 行 → 抛 FeishuCoordsNotReady(调用方打一行、按没接入跳过);
          连不上库 / 读出错 / 值不是字母数字 → 抛 FeishuCoordsReadError(调用方打一行、按出错退出)。
          同时写了字面坐标 / coords 写错 → ValueError。
      · 多表(new): sync_config['tables'] = [
            {feishu_app_token, feishu_table_id, feishu_view_id?}, ... ]
        → 同一 project 合并多张飞书表(如 RIO 同期两表),全部写进 mapping['project_id'];
          note_id = {project_id}_{record} 仍唯一(record_id 跨表碰撞概率可忽略)。
      · 单表(legacy): sync_config 顶层 feishu_app_token / feishu_table_id / feishu_view_id
        (app_token/table_id 可被环境变量 FEISHU_APP_TOKEN / FEISHU_TABLE_ID 兜底)。

    返回 [{'app_token','table_id','view_id'}, ...]。**只做形状归一、不判合法性** ——
    空 / 半配置(只填一半)由调用方按各自退出码语义处理(sync: 占位→0 / 半配→2)。
    后两种写法只给老的 19 份 mapping 用, 不连库。
    """
    sc = sync_config or {}
    if _feishu_coords_mode(sc) == "db":
        if not project_id:
            raise ValueError("sync_config.coords=db: 调用方要传 project_id 才能去库里取坐标")
        return _read_feishu_sources(project_id, client_factory or get_supabase_client)
    raw = sc.get("tables")
    if raw:
        return [
            {
                "app_token": (t or {}).get("feishu_app_token"),
                "table_id": (t or {}).get("feishu_table_id"),
                "view_id": (t or {}).get("feishu_view_id"),
            }
            for t in raw
        ]
    return [
        {
            "app_token": sc.get("feishu_app_token") or os.environ.get("FEISHU_APP_TOKEN"),
            "table_id": sc.get("feishu_table_id") or os.environ.get("FEISHU_TABLE_ID"),
            "view_id": sc.get("feishu_view_id"),
        }
    ]


# ─────────────────────────────────────────────────────────────────────────
# Value coercion · numeric + date
# ─────────────────────────────────────────────────────────────────────────
#
# 飞书 Bitable 单元格的实际值五花八门：
#   - 数值字段（曝光量 / 阅读量 / 互动量等）可能出现:
#       "/" "-" "" "无" "N/A" "暂无"  → 应转 None
#       "1,234"  "1，234"  "１２３"   → 千位分隔/全角，应转 1234/123
#       1234 1234.0                  → 直接接受
#   - 日期字段（publish_time）飞书 API 返回毫秒时间戳（int），需转 ISO
#
# 这两个清洗逻辑由 docs/03-mapping-protocol.md Step 4.5 规定。

_NUMERIC_NULL_TOKENS = {"", "/", "-", "—", "无", "暂无", "/无", "N/A", "n/a", "null", "NULL", "None"}


def parse_array(value: Any) -> Optional[list]:
    """Convert a Feishu cell value to a list[str] suitable for PG TEXT[].

    The complication: 飞书表的 "关键词 / 蓝词记录" 这类字段可能是
        - 多选 cell  → list[dict{text: ...}]   (preferred)
        - 单行文本  → str "营养液, 全营养, 控糖"
        - 多行文本  → str "营养液\\n全营养\\n控糖"
        - 数组       → list[str]   (some Bitable variants)
        - 空 / "无" / "/"  → None

    We accept all of the above and emit list[str]. Returning None lets the
    caller leave the column unset; returning [] is a valid empty array if
    that's what makes sense for the column.

    Splitters: , 、 / ， \\n  (Chinese & English comma, ideographic comma,
    slash, newline).  All trimmed; empties dropped.
    """
    if value is None:
        return None
    if isinstance(value, list):
        if not value:
            return []
        if all(isinstance(x, dict) and "text" in x for x in value):
            return [str(x["text"]).strip() for x in value if x.get("text")]
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        s = value.strip()
        if not s or s in _NUMERIC_NULL_TOKENS:
            return None
        parts = re.split(r"[,，、/\n]+", s)
        return [p.strip() for p in parts if p.strip()]
    # int/float/bool/dict: stringify
    return [str(value)]


def _direction_key(value: Any) -> str:
    """Flatten a Feishu 方向 cell to a hashable string key for the
    direction_decomposition / excluded_directions lookups.

    Feishu returns this column as a str, or a list whose elements are plain
    strings (multi-select) or {'text': ...} dicts (rich-text / option cells).
    Using the raw list as a dict key raises `TypeError: unhashable type:
    'list'`. We join multi-value lists with ", " to match the mapping yaml's
    multi-direction keys (e.g. excluded_directions "女性自发, 男性自发"), the
    same per-element convention parse_array() uses. A single-value cell yields
    just that value, so single-direction configs still match.

    Used at BOTH sync time (transform_row) and annotation time
    (annotate_essence_pass.get_sub_directions_for_note) — keep them consistent
    by sharing this one helper, or a list-valued direction just moves the
    crash from one pass to the next. Also reused by extract_tier() to flatten a
    list/dict 状态 cell before substring matching (same generic Feishu-cell →
    string logic; the name says 方向 for historical reasons).
    """
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("text", "")).strip()
    if isinstance(value, list):
        parts = [
            str(x.get("text", "")).strip() if isinstance(x, dict) else str(x).strip()
            for x in value
        ]
        return ", ".join(p for p in parts if p)
    return "" if value is None else str(value)


def infer_direction_from_content(
    text: Any,
    spec: Optional[dict],
) -> Optional[dict[str, Any]]:
    """当飞书「方向」单元格的值【不在】direction_decomposition 里时, 退回用正文判方向。

    ⚠️ 这不是给 mapping 补方向用的通用工具, 是给【方向列被写坏了】兜底用的。
    调用点(transform_row)只在 direction_decomposition 查不到时才进来 —— 运营填对了的
    方向永远压过正文推断, 一行都不覆盖。规则本身必须写在 mapping 里(D-021 同款纪律:
    判据是声明出来的, 不是藏在代码里的), 没配 direction_from_content 的项目行为不变。

    spec 形状(见 mappings/XIWU_phase1.yaml):
        default: 流量贴                     # 所有 rules 都不命中时的落点
        rules:
          - direction: 产品贴
            require: ["XIWU", "型号A"]       # 【任一】命中 → 这条规则的正向条件成立
            unless:  ["求推荐", "纠结"]      # 【任一】命中 → 这条规则作废, 继续看下一条

    返回 {"direction": ..., "by": "正文推断", "rule": <序号或 "default">,
          "matched": [...]}, 或 None(没配 spec / 正文为空 / 连 default 都没给)。
    返回值会原样写进 raw_extra._direction_inferred —— 推断出来的东西必须自带出处,
    下游不能把它和运营手填的方向混为一谈(同 D-048 里 tier_source='数值推断' 的口径)。
    """
    if not spec:
        return None
    s = _audience_text(text).strip()
    if not s:
        return None
    for idx, rule in enumerate(spec.get("rules") or []):
        direction = rule.get("direction")
        if not direction:
            continue
        hits = [kw for kw in (rule.get("require") or []) if kw and kw in s]
        if not hits:
            continue
        if any(kw in s for kw in (rule.get("unless") or []) if kw):
            continue
        return {"direction": direction, "by": "正文推断",
                "rule": idx, "matched": hits}
    default = spec.get("default")
    if not default:
        return None
    return {"direction": default, "by": "正文推断",
            "rule": "default", "matched": []}


# ─────────────────────────────────────────────────────────────────────────
# 内容层 notes.content_layer (D-140; schemas/notes_v1_24_external_masks_content_layer.sql)
# ─────────────────────────────────────────────────────────────────────────
#
# owner 方法论里的四种帖: P 产品贴 (正文里带产品) / T 流量贴 (产品多半靠评论区种) / Q 提问贴 (和 T 同一族) /
# J 精品贴 (产品揉进内容)。飞书「方向」列有的项目直接写着这几个词, 老项目只有 notes.intent (traffic / conversion)。
# 判定顺序 (derive_layer):
#   ① mapping 里写明的 direction_decomposition.<方向>.layer (先看整格, 再逐个值看);
#   ② 严格的词规则 (_LAYER_*): 整个值就是 产品贴 / 流量贴 / 提问贴 / 精品贴, 或以 产品- / 流量- 开头, 或以 -产品贴 / -流量贴 结尾。
#      【绝不】在题目名里找「产品」「提问」这种子串: 「方向三 产品直给型」「方向四 提问与红黑榜」「付款与签约提问帖」
#      「极简提问」都是选题, 不是帖子的层 —— 要算哪一层, 在 mapping 里写明 layer。
#      多选的格子: 每个值都得出同一层才给; 有分歧, 或有的值认得出、有的认不出 → NULL (不退回 intent)。
#      一个值都认不出 → 往下看 ③;
#   ③ notes.intent: conversion → P, traffic → T;
#   ④ 都没有 → NULL。
# 只认运营填的方向原值, 不认 _direction_inferred (正文推断的方向是猜的)。

CONTENT_LAYERS: tuple[str, ...] = ("P", "T", "Q", "J")
_LAYER_EXACT = {"产品贴": "P", "流量贴": "T", "提问贴": "Q", "精品贴": "J"}
_LAYER_PREFIX = (("产品-", "P"), ("流量-", "T"))
_LAYER_SUFFIX = (("-产品贴", "P"), ("-流量贴", "T"))
_INTENT_LAYER = {"conversion": "P", "traffic": "T"}
_DASHES = str.maketrans({"－": "-", "—": "-", "–": "-", "‐": "-", "‑": "-"})


def direction_tokens(raw: Any) -> list[str]:
    """飞书「方向」格 → 一个个值 (去首尾空白, 丢空的)。和 _direction_key 同一套展平: 字符串 / 列表 / {'text': …};
    _direction_key 拼多选用的 ", " 在这里拆回去。库里读出来的 raw_extra 偶尔是 JSON 数组的字符串 (如 '["流量贴"]'),
    也按数组拆。"""
    if raw is None:
        return []
    if isinstance(raw, str):
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            try:
                parsed = json.loads(s)
            except ValueError:
                parsed = None
            if isinstance(parsed, list):
                return direction_tokens(parsed)
        return [p.strip() for p in s.split(", ") if p.strip()]
    if isinstance(raw, list):
        return [t for x in raw for t in direction_tokens(x if not isinstance(x, (int, float)) else str(x))]
    if isinstance(raw, dict):
        return direction_tokens(str(raw.get("text", "")))
    return direction_tokens(str(raw))


def token_layer(token: str) -> Optional[str]:
    """一个方向值按严格词规则 (见上) 判层; 认不出 → None。不做子串匹配。"""
    t = (token or "").strip().translate(_DASHES)
    if t in _LAYER_EXACT:
        return _LAYER_EXACT[t]
    for pre, lay in _LAYER_PREFIX:
        if t.startswith(pre) and len(t) > len(pre):
            return lay
    for suf, lay in _LAYER_SUFFIX:
        if t.endswith(suf) and len(t) > len(suf):
            return lay
    return None


def direction_ignore_set(mapping: Optional[dict]) -> frozenset[str]:
    """mapping 的 direction_ignore_tokens (I-17): 方向格里不是方向的标, 查表和判层之前去掉。"""
    return frozenset(t.strip() for t in ((mapping or {}).get("direction_ignore_tokens") or []) if isinstance(t, str))


def effective_direction_key(raw_direction: Any, mapping: Optional[dict]) -> str:
    """查 direction_decomposition 用的键: 去掉 direction_ignore_tokens 之后的方向值, 用 ", " 拼 (I-17)。

    没配 direction_ignore_tokens 的 mapping 和以前一字不差 (= _direction_key)。配了的: 按 direction_tokens 拆开、
    去掉要忽略的、再拼。全被去掉 → ""(查不到, 等于这格没有方向信息)。
    BJS_phase2 11-21 起把方向改成多选、加了 成人款 / 儿童款: 「提问贴, 成人款」去掉之后就是「提问贴」, 照常抬;
    只剩「成人款」的篇什么都不抬 (以前它们留着旧方向抬上来的人群 / 痛点)。"""
    ign = direction_ignore_set(mapping)
    if not ign:
        return _direction_key(raw_direction)
    return ", ".join(t for t in direction_tokens(raw_direction) if t not in ign)


def derive_layer(raw_direction: Any, mapping: Optional[dict], intent: Optional[str]) -> Optional[str]:
    """notes.content_layer: 'P' / 'T' / 'Q' / 'J' / None。顺序见上面的说明。纯函数: sync 和 backfill_content_layer 共用。
    direction_ignore_tokens 里的标先去掉 (I-17): 「提问贴, 成人款」判 Q; 只有「成人款」→ 往下看 intent。"""
    ign = direction_ignore_set(mapping)
    toks = [t for t in direction_tokens(raw_direction) if t not in ign]
    if toks:
        dd = (mapping or {}).get("direction_decomposition") or {}
        whole = dd.get(", ".join(toks))
        if isinstance(whole, dict) and whole.get("layer") in CONTENT_LAYERS:
            return whole["layer"]
        per = []
        for t in toks:
            e = dd.get(t)
            per.append(e["layer"] if isinstance(e, dict) and e.get("layer") in CONTENT_LAYERS else token_layer(t))
        got = set(per)
        if got != {None}:
            return per[0] if len(got) == 1 else None
    return _INTENT_LAYER.get(intent) if isinstance(intent, str) else None


CONTENT_LAYER_MIGRATION = "schemas/notes_v1_24_external_masks_content_layer.sql"
_CONTENT_LAYER_WARNED: list[bool] = []


def notes_content_layer_supported(sb) -> bool:
    """生产库有没有 notes.content_layer (v1_24 跑没跑)。没有 → 一个进程只打一次 warning、回 False, sync 这一轮不写这一列、
    别的照旧 (owner 跑迁移之前什么都不能坏)。同 notes_content_sha_supported: 只吞「没有这一列」, 别的错照抛;
    回来的行里没有这个键也算没有 (假库); 0 行 (空库) 算有。故意不进 _REQUIRED_COLUMNS。"""
    try:
        rows = (sb.schema("truth_vault").table("notes").select("note_id, content_layer").limit(1).execute()).data or []
        ok = not rows or "content_layer" in rows[0]
    except Exception as exc:  # noqa: BLE001 —— 只吞「没有这一列」
        if not _is_missing_column_error(exc, ("content_layer",)):
            raise
        ok = False
    if not ok and not _CONTENT_LAYER_WARNED:
        _CONTENT_LAYER_WARNED.append(True)
        print(f"⚠️ notes.content_layer 还没建 (owner 在 SQL editor 跑 {CONTENT_LAYER_MIGRATION} 之前都是这样): "
              "这一轮不写内容层, 别的照旧 (D-140)", file=sys.stderr, flush=True)
    return ok


def parse_numeric(value: Any) -> Optional[float]:
    """Robustly convert a Feishu cell value to a number, or None if it's
    one of the conventional 'no data' tokens.

    Accepts:
        - int / float                  → unchanged
        - str "1,234"  "1，234"          → 1234.0 (Chinese/English thousands)
        - str "１２３"                    → 123.0 (full-width digits)
        - str "1.4万" "3.2w" "1.2亿"      → 14000.0 / 32000.0 / 120000000.0 (中文万位)
        - str "/" "-" "" "无" "N/A" ... → None
        - None                          → None
        - list/dict (non-numeric)       → None

    Returns float because numeric Feishu cells can be decimal.  Cast to int
    at write time if the target column is INT.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        f = float(value)
        return f if math.isfinite(f) else None
    if not isinstance(value, str):
        return None
    s = value.strip()
    if s in _NUMERIC_NULL_TOKENS:
        return None
    # Normalize: drop thousands separators (both CN ， and EN ,) + convert
    # full-width digits to ASCII via str.translate.
    fullwidth = str.maketrans("０１２３４５６７８９．", "0123456789.")
    s2 = s.translate(fullwidth).replace(",", "").replace("，", "")
    # 中文数量级后缀(2026-08-31 补)。小红书/抖音的后台在数大了之后会显示「1.4万」而不是
    # 14000 —— 在这之前这类值走到下面的 float() 会 ValueError → 返回 None, 也就是
    # 【静默丢掉】。丢的还偏偏是表现最好的那批行(只有数大了才会显示成万), 等于把高分行
    # 系统性地从指标里择出去。LNKT_phase1 的「数据汇总」文本里实测 2 行如此, 全库其余 1 行。
    # 只在原本会返回 None 的路径上补, 所以不会改变任何已经解析成功的值。
    _SUFFIX = {"万": 1e4, "w": 1e4, "W": 1e4, "亿": 1e8}
    if s2 and s2[-1] in _SUFFIX:
        try:
            f = float(s2[:-1]) * _SUFFIX[s2[-1]]
            return f if math.isfinite(f) else None
        except (ValueError, OverflowError):
            return None
    try:
        f = float(s2)
    except (ValueError, OverflowError):
        return None
    # COR-018: NaN / Inf(含字符串 "nan"/"inf"/"1e999" 溢出)会被 int() 之类
    # 下游操作炸掉, 或把脏数据写进指标列。非有限一律当"无数据"处理。
    return f if math.isfinite(f) else None


def parse_feishu_date(value: Any) -> Optional[str]:
    """Convert a Feishu Bitable date cell to a Postgres-friendly ISO string.

    Feishu returns dates as int milliseconds since epoch.  This function
    accepts that, plus strings that already look like ISO timestamps
    (passes them through unchanged after stripping).  Returns None for
    empty/invalid values rather than letting them crash the INSERT.
    """
    if value is None:
        return None
    if isinstance(value, str):
        s = value.strip()
        if not s or s in _NUMERIC_NULL_TOKENS:
            return None
        return s  # caller's problem if format is bad; Postgres will reject
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Heuristic: > 10**12 means milliseconds (since 2001-09-09 in ms);
        # smaller means seconds (since 2286-11-20 in s, which is far future,
        # so treating it as seconds is reasonable as a backup).
        ts = float(value)
        if ts > 10**12:
            ts = ts / 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="seconds")
        except (OSError, OverflowError, ValueError):
            return None
    return None


# ─────────────────────────────────────────────────────────────────────────
# 投流标记判据 (A4 → D-133: 按【元素】精确匹配)
# ─────────────────────────────────────────────────────────────────────────
#
# 同一份判据在 SQL 里还有一份: schemas/notes_v1_22_paid_boost_evidence.sql 的
# truth_vault.tv_cell_elements / tv_pyrepr_elements / tv_classify_paid_element。
# 下面每个正则、每个精确值、每个列名都和 SQL 里的字面量【逐字相同】——
# scripts/check_paid_boost.py 的 parity 段把 SQL 文件里的字面量抠出来和这里比, 两边漂开就红。
#
# 为什么不再是「元素里含 🍟 / 投流 就算」(2026-09-22 A4 的子串判据): 「准备投流」「不投流」
# 含「投流」, 子串判据会判成投流; 而「关注后续流量 爆贴」整串、「Sep15🍟」这种写法读不出日期。
# 认不出的一律不算投流 (paid_promoted 不写, 记 paid_marker_unrecognized), 进 SQL 的隔离视图。
# 只读白名单列, 从不扫整个 raw_extra: 生产里「帐号昵称」(RIO)、「评论区快照」(ANSHEN / XIWU_phase2)、
# 标题正文 (NUC)、paid_promoted_reason 都带 🍟。
PAID_COLS = ("维护情况", "关注情况")
PAID_TIER_KEY = "_tier_source_raw"
OPS_DATE_COL = "维护时间"
OPS_EFFECT_COL = "维护效果"
PAID_DATED_RE = re.compile(r"^([0-9]{1,2})/([0-9]{1,2}) *🍟$")          # 「9/15🍟」= 9 月 15 日投的薯条
PAID_UNDATED_EXACT = ("已投流，等回收数据",)                              # 全角逗号, 整格就这一个值
PAID_TIER_EXACT = ("关注后续流量",)                                       # TUGE tier 源多选里的一个选项
PAID_MARKER_LIKE_RE = re.compile(r"🍟|投流|薯条|关注后续流量")            # 像标记但上面都不是 → 认不出
OPS_EFFECT_NUMERIC_RE = re.compile(r"^[0-9]+(\.[0-9]+)?$")              # 「维护效果」纯数字才配得上来源 B
PAID_ELEM_WS = " \t\r\n"                                                 # 元素首尾去掉的空白 (SQL: E' \t\r\n')
PAID_HIT_CLASSES = ("paid_dated", "paid_undated")                        # sync 写 paid_promoted=true 的只有这两类


def _paid_elem_text(x: Any) -> Optional[str]:
    """数组里一个标量元素 → 文本; 和 SQL 的 `x #>> '{}'` 一致 (字符串原样, 数字 / 布尔按 JSON 写法)。"""
    if x is None:
        return None
    if isinstance(x, str):
        return x
    return json.dumps(x, ensure_ascii=False)


def paid_cell_elements(cell: Any) -> list[str]:
    """把一个飞书格子拆成元素文本 (去首尾空白、丢空串)。SQL 同一份: truth_vault.tv_cell_elements。

    - 多选 / 数组: 每个元素一个 (JSON null 跳过);
    - 数组里只要有 dict = 飞书文本格 [{text,type}…]: 拼成【一个】元素 (一段话被切成几段, 不是几个值);
    - 单个字符串 / 数字: 一个元素; dict 只认 text; None / "" / [] → []。
    tier 源 (`_tier_source_raw`) 也走这里, 但 Python 拿的是 intermediates 里的原值 (list / str),
    不是 raw_extra 里那份 str() —— SQL 那边用 tv_pyrepr_elements 把 str() 拆回来, 结果相同。
    """
    if cell is None:
        return []
    if isinstance(cell, list):
        if any(isinstance(x, dict) for x in cell):
            joined = "".join(
                (_paid_elem_text(x.get("text")) if isinstance(x, dict) else _paid_elem_text(x)) or ""
                for x in cell)
            t = joined.strip(PAID_ELEM_WS)
            return [t] if t else []
        out = []
        for x in cell:
            t = (_paid_elem_text(x) or "").strip(PAID_ELEM_WS)
            if t:
                out.append(t)
        return out
    if isinstance(cell, dict):
        t = (_paid_elem_text(cell.get("text")) or "").strip(PAID_ELEM_WS)
        return [t] if t else []
    t = (_paid_elem_text(cell) or "").strip(PAID_ELEM_WS)
    return [t] if t else []


def classify_paid_element(col: str, txt: str) -> Optional[str]:
    """一个元素的类别。SQL 同一份: truth_vault.tv_classify_paid_element。白名单外的列 → None。"""
    if col in PAID_COLS:
        if PAID_DATED_RE.fullmatch(txt):
            return "paid_dated"
        if txt in PAID_UNDATED_EXACT:
            return "paid_undated"
        if PAID_MARKER_LIKE_RE.search(txt):
            return "marker_like_unrecognized"
        return "non_paid"
    if col == PAID_TIER_KEY:
        if txt in PAID_TIER_EXACT:
            return "paid_undated"
        if PAID_MARKER_LIKE_RE.search(txt):
            return "marker_like_unrecognized"
        return "non_paid"
    if col == OPS_DATE_COL:
        return "ops_date"
    if col == OPS_EFFECT_COL:
        return "ops_effect_numeric" if OPS_EFFECT_NUMERIC_RE.fullmatch(txt) else "ops_effect_other"
    return None


# ─────────────────────────────────────────────────────────────────────────
# 起量后干预: 置顶 / 控评列只认「做过」的标签 (D-175 第 3 条)
# ─────────────────────────────────────────────────────────────────────────
#
# 夜跑同步 (sync_feishu_notes_to_truth_vault 判据点 ③ ④) 和闸二副题库的敏感性重跑 (gate2_run.pinned_done_labels,
# G-25, D-128 11-25 补) 用的是这同一个函数对象, 两边的口径不会漂开 (check_gate2_run §8r 钉着)。
# 11-25 从同步脚本原样挪过来, 函数体和两个正则一个字节没改。取值、判法、挡不住什么见同步脚本 _CM_POSTHOC_COLS 那段注释。
_CM_POSTHOC_PENDING_RE = re.compile(r"^[待等]|无法")
_CM_POSTHOC_SPLIT_RE = re.compile(r"[,，、;；\n]+")


def posthoc_done_labels(cell: Any) -> list[str]:
    """爆帖置顶评论 / 爆帖控评置顶 / pinned_comment 一格 → 里面「做过」的标签 (去掉待办和做不成的)。空 = 不算干预。

    多选回 list (元素是字符串或 {text}); 文本格或 typed 列可能是「成功, 待做评论」这种拼好的串, 按逗号顿号分号换行切。"""
    if cell in (None, "", []):
        return []
    items = cell if isinstance(cell, list) else [cell]
    out: list[str] = []
    for x in items:
        v = x.get("text") if isinstance(x, dict) else x
        if v is None or isinstance(v, bool):
            continue
        for part in _CM_POSTHOC_SPLIT_RE.split(str(v)):
            part = part.strip()
            if part and not _CM_POSTHOC_PENDING_RE.search(part):
                out.append(part)
    return out


def _audience_text(value: Any) -> str:
    """把飞书「观众分析」cell 归一成 parse_audience_analysis 期望的【；分段】文本。

    富文本/多段会返回 list[dict{text}] 或 list[str] —— 那是【一段连续文本的富文本 run】,
    原文的 ；分段在文本内容里, 所以各段【直接拼接(空串连)】即还原, 解析器照常按 ； 切段。
    绝不能用 _direction_key 的 ', ' 连 —— 逗号会破坏 ；分段 + 段内 ，pairs, 让后面的
    年龄/城市/阅读时长段被丢(codex PR#59 review)。str 原样; dict 取 text; None → ''。
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("text", ""))
    if isinstance(value, list):
        return "".join(
            (x.get("text", "") if isinstance(x, dict) else str(x if x is not None else ""))
            for x in value
        )
    return str(value)


def parse_kv_metrics(value: Any) -> dict[str, float]:
    """把「键：值；键：值」半结构化文本解析成 {键: 数值}。

    与 parse_audience_analysis 是【同一形状】的文本(；分段, ：分键值), 所以共用
    _audience_text 做富文本归一 —— 那个函数本身与"受众"无关, 只是把
    str / dict{text} / list[富文本run] 拍平成一段连续文本。

    用途: 有些飞书表不给独立的指标列, 而是把一次数据回收的所有指标塞进一个文本 cell。
    LNKT_phase1(抖音)的「数据汇总-第N次」就是这样:
        "播放量：2187；点赞量：77；评论量：11；分享量：0；收藏量：2；划走率：49.18%；…"

    解析口径:
      - 只取【纯数值】键。带 % 的比率键(划走率/完读率/…)一律【跳过】——
        它们与计数键混在同一段文本里, 若按裸数字收会把 "49.18%" 当成 49.18 个单位,
        而调用方要的是计数。要比率请另写解析, 不要放宽这里。
      - 千分位逗号(1,234)会被 parse_numeric 处理; 空段 / 无值 / "无" 跳过。
      - 同名键重复出现取【最后一个】(与 dict 赋值语义一致, 实测未出现重复)。
      - 解析不出任何键 → 返回空 dict(不是 None), 调用方按"这个快照没数据"处理。
    """
    text = _audience_text(value).strip()
    if not text:
        return {}
    out: dict[str, float] = {}
    for seg in re.split(r"[；;]", text):
        parts = re.split(r"[：:]", seg.strip(), maxsplit=1)
        if len(parts) != 2:
            continue
        key, raw = parts[0].strip(), parts[1].strip()
        if not key or not raw or raw in ("无", "-"):
            continue
        # 比率键显式跳过。注意这是【防御层】而不是当前唯一屏障 —— 今天的 parse_numeric
        # 对 "49.18%" 本来就返回 None, 所以去掉这两行行为暂时不变。留着是因为
        # parse_numeric 是全仓共用的, 哪天有人给它加上"识别百分号"这种健壮性改造,
        # 比率就会静默流进计数指标(下游拿一个百分数去比互动量阈值)。CI 守卫用
        # monkeypatch 把 parse_numeric 换成会吃 % 的版本, 专门测这一层还在。
        if "%" in raw:
            continue
        num = parse_numeric(raw)
        if num is not None:
            out[key] = num
    return out


def parse_audience_analysis(value: Any) -> Optional[dict]:
    """Parse 半结构化「观众分析」文本 → notes.actual_audience_data (文档约定形状).

    WTG ROC素人分发表 的「观众分析」列格式 (；分段, ：分键值):
      "性别分布：男性4%，女性96%；年龄分布：<18占2%，18-24占5%，25-34占45%；
       城市分布：上海11%，北京5%；阅读时长：14.7秒"

    输出对齐 docs/07-audience-data.md 约定 (消费方 prompts/audience_inferrer.md
    直接 actual['gender_distribution']['female'] / actual['age_distribution']):
      - top-level 键: gender_distribution / age_distribution / city_distribution
      - 百分比【归一化成分数】(96% → 0.96), 不是原始 96.0 (否则下游 ×100 错)
      - 性别键映射英文 female / male (消费方按英文键直接索引)
      - 年龄/城市保留源 bucket 标签 (WTG 分桶 != 蒲公英标准桶, 消费方只 iterate
        items() 取 majority, 标签不影响)
      - read_duration_sec 是秒数, 不归一化
    空段 ("性别分布：" / "性别分布：无") 跳过. 全空 / None / 非字符串 → None.
    """
    text = _audience_text(value).strip()   # 归一 str/list/dict(富文本段空串拼接)→ ；分段文本
    if not text:
        return None

    _GENDER_KEY = {"男性": "male", "男": "male", "女性": "female", "女": "female"}

    def _pairs(s: str) -> dict:
        # "男性4%，女性96%" / "<18占2%，18-24占5%" → {name: pct_float}
        out: dict[str, float] = {}
        for part in re.split(r"[，,]", s):
            part = part.strip()
            if not part or part in ("无", "-"):
                continue
            m = re.match(r"^(.+?)占?(\d+(?:\.\d+)?)\s*%?$", part)
            if m:
                try:
                    out[m.group(1).strip()] = float(m.group(2))
                except ValueError:
                    pass
        return out

    def _as_fraction(d: dict, key_map: Optional[dict] = None) -> dict:
        # 百分比 → 分数 (96 → 0.96); 可选键名映射 (性别 → 英文 female/male)
        return {
            (key_map.get(k, k) if key_map else k): round(v / 100.0, 4)
            for k, v in d.items()
        }

    result: dict[str, Any] = {}
    for sec in re.split(r"[；;]", text):
        parts = re.split(r"[：:]", sec.strip(), maxsplit=1)
        if len(parts) != 2:
            continue
        key, val = parts[0].strip(), parts[1].strip()
        if not val or val == "无":
            continue
        if key.startswith("性别"):
            raw = _pairs(val)
            if raw:
                result["gender_distribution"] = _as_fraction(raw, _GENDER_KEY)
        elif key.startswith("年龄"):
            raw = _pairs(val)
            if raw:
                result["age_distribution"] = _as_fraction(raw)
        elif key.startswith("城市"):
            raw = _pairs(val)
            if raw:
                result["city_distribution"] = _as_fraction(raw)
        elif key.startswith("阅读时长"):
            mnum = re.search(r"(\d+(?:\.\d+)?)", val)
            if mnum:
                result["read_duration_sec"] = float(mnum.group(1))
    if not result:
        return None
    result["data_source"] = "feishu_观众分析"
    result["_raw"] = text[:500]
    return result


def quarantine_record(
    client: Client,
    project_id: str,
    feishu_record_id: str,
    raw_row: dict[str, Any],
    undeclared_fields: list[str],
    reason: str = "undeclared_fields",
) -> Optional[bool]:
    """Write the entire raw row to truth_vault.undeclared_fields_quarantine
    instead of silently dropping new/unknown fields. See D-021.

    返回这一行是不是**新**隔离 (2026-10-08 审计 B-15): True = 这次插进去的; False = 早就在表里
    (ignore_duplicates 下 PostgREST 只回插入的行, 回空就是已存在); None = 判不了 (假件 / 没回 data)。
    调用方用它数"pending 且今晚仍出现"的行 —— 5,013 条 pending 里哪些是还在天天冒的、哪些早没了,
    以前没人分得清, 因为写进去之后首见就冻结。

    Idempotent on (project_id, feishu_record_id, reason) — repeated runs of
    sync_feishu on a row that still has undeclared fields don't pile up rows
    in the quarantine table. Backed by the NON-partial unique index
    uq_quarantine_project_record_reason (notes_v1_2.sql): PostgREST emits a
    predicateless `ON CONFLICT (cols)` which Postgres CANNOT match to a partial
    index (raises 42P10), so the index must be non-partial. It uses the default
    NULLS DISTINCT — non-null feishu_record_id rows dedup, while anonymous
    (NULL feishu_record_id) rows are allowed to coexist. ignore_duplicates=True
    preserves any reviewer state (status/review_decision/reviewed_by) an operator
    has already set on the first-seen quarantine row.
    """
    res = (
        client.schema("truth_vault")
        .table("undeclared_fields_quarantine")
        .upsert(
            {
                "project_id": project_id,
                "feishu_record_id": feishu_record_id,
                "raw_row": raw_row,
                "undeclared_field_names": undeclared_fields,
                "reason": reason,
                "status": "pending",
                "quarantined_at": _iso_now(),
            },
            on_conflict="project_id,feishu_record_id,reason",
            ignore_duplicates=True,
        )
        .execute()
    )
    data = getattr(res, "data", None)
    if not isinstance(data, list):
        return None
    return len(data) > 0


# 「已知待办」= 人已经看过、决定先这么放着的隔离行(D-053, owner 2026-09-04)。
# 判据只有 status 一列, 且【只认人改过的值】:
#   pending  = sync 刚写进去、没人看过           → 是新情况, 照常计错、照常红
#   reviewed = 人看过了, review_decision 记着结论 → 已知待办, 不计错(红转黄)
#   rejected = 人决定这行就这么忽略               → 同上
#   resolved = 人认为已经修好了 —— 又冒出来说明【没修好或者退回去了】, 是新情况, 红
# quarantine_record 写的永远是 'pending' 且 ignore_duplicates=True(不覆盖已有行),
# 所以 sync 自己【没法】把自己豁免掉 —— 名单只能由人在隔离表里改 status 建立。
_QUARANTINE_ACKED_STATUSES = ("reviewed", "rejected")


def fetch_acknowledged_quarantine(
    client: Client, project_id: str,
) -> set[tuple[str, str]]:
    """本项目里【人已经认领过】的隔离行, 返回 {(feishu_record_id, reason)}。

    键是 (record, reason) 而不是单个 record —— 和隔离表的去重键、和 D-053 让
    reason 带上列名那条改动是同一套: 认领了「评论关键词」那次隔离, 不等于顺带
    认领了这条记录以后因【别的新列】被隔离。换一批列 = 换一个 reason = 新起一行,
    status 回到 'pending' → 照常红。

    读不到就返回空集(降级成"一条都没认领"= 全部照常计错), 不把整轮同步打死:
    这道闸的作用是把红压成黄, 读不到时保持红是安全的方向。
    """
    try:
        rows = fetch_all_pages(
            client.schema("truth_vault")
            .table("undeclared_fields_quarantine")
            .select("quarantine_id, feishu_record_id, reason, status")
            .eq("project_id", project_id)
            .in_("status", list(_QUARANTINE_ACKED_STATUSES)),
            order_by="quarantine_id",
        )
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "读取 %s 的已认领隔离行失败(%s) —— 本轮按「一条都没认领」处理, 隔离照常计错。",
            project_id, exc_for_log(exc),
        )
        return set()
    return {
        (r["feishu_record_id"], r["reason"])
        for r in rows if r.get("feishu_record_id")
    }


def ensure_account_exists(
    client: Client,
    account_id: Optional[str],
    platform: str = "xiaohongshu",
    owner_type: str = "素人",
) -> None:
    """UPSERT a row into truth_vault.accounts so subsequent notes inserts
    don't get rejected by the FK constraint
    `notes.account_id REFERENCES accounts(account_id)`.

    Called by sync_feishu_notes_to_truth_vault.py before each note upsert.
    Idempotent (on_conflict=account_id). Skips silently if account_id is
    None or empty (the note will be inserted without account_id, which is
    allowed because the FK is nullable).

    Owner_type default '素人' matches the Truth Vault docs convention for
    飞书素人编号 — KOC/KOL/brand accounts come from different ingest paths.
    """
    if not account_id:
        return
    (
        client.schema("truth_vault")
        .table("accounts")
        .upsert(
            {
                "account_id": account_id,
                "platform": platform,
                "owner_type": owner_type,
                "first_seen_at": _iso_now(),
            },
            on_conflict="account_id",
            # Don't overwrite existing first_seen_at on conflict — Supabase
            # upsert with default behavior would; instead use ignore_duplicates
            # so we keep the original first_seen_at the first time we saw it.
            ignore_duplicates=True,
        )
        .execute()
    )


def ensure_project_exists(client: Client, mapping: dict) -> None:
    """UPSERT a row into truth_vault.projects from the mapping yaml.

    Called by sync_feishu_notes_to_truth_vault.py before any notes are
    inserted.  Without this, the very first sync on a fresh deployment
    would fail with FK violation
    (`notes.project_id REFERENCES projects(project_id)`).

    Update semantics (split mapping-owned vs manually-curated):
      • mapping-owned fields (brand / product / category / platform /
        schema_family / mapping_config) ARE updated on
        re-sync. The yaml is the source of truth — if NRT_phase2's category
        flips from 处方药 to OTC药 (vocab v1 §9), the DB row should reflect
        that on the next sync.
      • cross-system mapping columns (mapping_to_autowriter_project_id /
        mapping_to_sanshengliubu_project_id) are manually maintained post-
        onboarding and MUST NOT be overwritten. We achieve this by simply
        not including them in `row` — Supabase upsert only touches columns
        sent in the payload, so absent keys preserve whatever's in the DB.
      • derived stats (total_notes / notes_with_data / etc) are likewise
        never sent here.
      • start_date / end_date are computed from notes.publish_time via
        update_project_date_range() called at the end of sync, not from
        the yaml (the yaml has placeholder strings like
        'auto_from_publish_time_min' that aren't DATE-castable).
    """
    project_id = mapping.get("project_id")
    if not project_id:
        raise ValueError("mapping yaml is missing required field: project_id")

    # Subset of the yaml that's safe to snapshot into projects.mapping_config JSONB
    # for traceability.  We strip out big or sensitive sections.
    mapping_snapshot = {
        k: v for k, v in mapping.items()
        if k in {
            "version", "schema_family", "intent_mapping",
            "tier_extraction", "data_supplement_needed",
            "project_specific_fields_to_raw_extra",
        }
    }

    row = {
        "project_id":     project_id,
        "brand":          mapping.get("brand") or "(未填)",
        "product":        mapping.get("product") or "(未填)",
        "category":       mapping.get("category") or "其他",
        "platform":       mapping.get("platform", "xiaohongshu"),
        "schema_family":  mapping.get("schema_family"),
        # tier_thresholds(项目级互动量阈值)已废(D-062): 不再写。yaml 校验拒绝这个键, 而这里的
        # None 过滤意味着"不送 = 库里旧值原样留着" —— 旧值由 notes_v1_12 一次性清空
        # (codex review on #130)。
        "mapping_config": mapping_snapshot,
    }
    # Trim None values that would violate NOT NULL CHECKs (brand/product/category
    # are NOT NULL).  Defaults above cover that, so this is belt-and-suspenders.
    row = {k: v for k, v in row.items() if v is not None}
    # 已废的项目级互动量阈值【显式】写 NULL, 每轮都写: notes_v1_12 清过一次, 但合并前主干上的
    # 旧代码若再跑一次夜跑, 会按旧 yaml 把它写回来, 而迁移不会再跑第二次回填 —— 靠"不送这列"
    # 收敛不了, 只有每轮写 NULL 才自愈(D-062, codex review on #130 P2 的延伸)。
    row["tier_thresholds"] = None

    # ignore_duplicates omitted → default UPDATE-on-conflict. Updates every
    # column present in `row`; columns absent from `row` (the cross-system
    # mapping cols, derived stats, start/end dates, created_at) are preserved.
    (
        client.schema("truth_vault")
        .table("projects")
        .upsert(row, on_conflict="project_id")
        .execute()
    )


def update_project_date_range(client: Client, project_id: str) -> None:
    """Compute and write projects.start_date / end_date from notes.publish_time.

    The mapping yaml carries `start_date: auto_from_publish_time_min` placeholders
    that aren't database-castable, so ensure_project_exists() can't fill them.
    Run this at the END of sync (after all notes are upserted) to keep the
    project-level date range honest.

    No-op if the project has no notes with publish_time set yet.

    2026-05-22 audit P1: 老版本是两次独立 SELECT + 一次 UPDATE 三步, 中间没
    事务保护. 同一时刻另一个 sync_feishu 写入新 note, 可能让 start_date >
    end_date (查 earliest 时数据是 A, 查 latest 时数据更新成 B). 改成单条
    AGGREGATE: client 端 fetch 完所有 publish_time 再算 min/max, 一次 UPDATE.
    PostgREST 不支持 SELECT MIN/MAX 子查询 + UPDATE 的原子写, 但 client 端
    one-shot 算完已经把 race window 关掉了 (要 race, 得在 fetch 那一瞬间
    insert; 而 insert 走 upsert + 不动 start/end_date 列, 不会产生 start>end).
    """
    # 一次 fetch 拿到所有 publish_time. 行数大时 fetch_all_pages 自动分页.
    # note_id 只为分页做稳定键(publish_time 不唯一), 不参与下面的 min/max。
    rows = fetch_all_pages(
        client.schema("truth_vault").table("notes")
        .select("note_id, publish_time")
        .eq("project_id", project_id)
        .not_.is_("publish_time", None),
        order_by="note_id",
    )
    if not rows:
        return
    times = [str(r["publish_time"])[:10] for r in rows if r.get("publish_time")]
    if not times:
        return
    update = {
        "start_date": min(times),
        "end_date":   max(times),
    }
    (
        client.schema("truth_vault")
        .table("projects")
        .update(update)
        .eq("project_id", project_id)
        .execute()
    )


# ─────────────────────────────────────────────────────────────────────────
# Secret masking (2026-05-22 audit P3)
# ─────────────────────────────────────────────────────────────────────────

# 2026-11-25 S-09: 正则和 mask_secrets 搬到只用标准库的 secret_mask.py (离线脚本不 import _common 也能打码);
# 这里原样转出, 老的 `from _common import mask_secrets` / `_common._SECRET_PATTERNS` 照常能用。
from secret_mask import SECRET_PATTERNS as _SECRET_PATTERNS  # noqa: E402,F401
from secret_mask import mask_secrets  # noqa: E402,F401


# ─────────────────────────────────────────────────────────────────────────
# Pagination helper
# ─────────────────────────────────────────────────────────────────────────

# Supabase PostgREST default response cap. Configurable in Settings → API →
# Max Rows; production default is 1000 unless changed. If we want to avoid
# silently truncating large result sets, every "fetch all" path needs to
# loop until the page is short.
_DEFAULT_PAGE_SIZE = 1000


def fetch_all_pages(query_builder, page_size: int = _DEFAULT_PAGE_SIZE,
                    *, order_by: str) -> list:
    """Drain a Supabase PostgREST query across all pages.

    Usage:
        rows = fetch_all_pages(
            sb.schema("truth_vault").table("notes")
              .select("note_id, ...")
              .in_("tier", ["爆", "大爆"]),
            order_by="note_id",
        )

    ⚠️ ``order_by`` 是**必填**的, 且必须是【唯一 + 稳定】的列, 还必须出现在
    ``.select()`` 里。这不是洁癖, 是这个函数的正确性前提:

    OFFSET 分页的每一页是一次**独立的 HTTP 请求**(各自的事务快照, 相隔数秒)。
    SQL 对没有 ORDER BY 的查询【不保证任何行序】, 两次请求的顺序完全可以不同,
    于是跨页时**有的行被跳过、有的行被取两遍** —— 而且不报错, 脚本照常打印
    成功。这不是理论: 本库 synchronize_seqscans=on(PG 默认, seq scan 允许从
    表中间开始并绕回), 且 truth_vault.notes 插入 4.2k 行却被 UPDATE 过 12 万次
    (每行约 28.6 次), 每次 UPDATE 都把新元组写到可能不同的页 —— 物理顺序被
    反复重排。2026-08-23 审计时已有 4 个调用点跨过 1000 行页边界。

    "稳定"= 值不随时间变。**不能**用 rank_score / injection_score 这类含
    recency 项、随墙钟连续变化的计算列做唯一排序键: 页与页之间它就重排了。
    那些列可以作为**主排序**保留在 builder 里(``.order(...)`` 先调), 本函数
    再追加 ``order_by`` 作次级键把顺序钉死。

    ⚠️ builder 里的 ``.in_(col, 列表)`` 走 **URL**, 不走 body。生产实测
    (2026-09-23, D-080): 边缘按整个请求头(URL + headers)约 26 KB 就回裸的
    400 'Bad Request'; 一个 UUID 占 39 字节, 600 出头就撞线。列表来自库里
    的行数(会长)就必须分批(≤200 一批)调本函数, 见
    sync_autowriter_decisions_to_prepublish._fetch_existing_evaluations。

    另外两点实现约束(都验证过, 别改回去):

    1. ``.order()`` 是**追加**语义(postgrest-py 把新列拼到已有 order 串后面),
       所以只能在循环**外**调一次; 放循环里会拼成 ``id.asc,id.asc,id.asc,...``。
    2. ``.range()`` 用的是 ``params.add()`` 而非 ``set()``, 循环里重复调会累积成
       ``offset=0&offset=1000&offset=2000&...``。实测 PostgREST 取**最后一个**,
       所以现在能正常翻页 —— 但这是**未文档化行为**, 万一哪天改成取第一个,
       每页都会返回同一批行、``len(page)==page_size`` 永真 → **死循环**。
       下面的 ``seen`` 去重兼进度检查就是这条的保险: 一页里一条新行都没有就
       判定没有进展并报错, 不会静默转圈也不会返回重复行。
    """
    q = query_builder.order(order_by)      # 一次, 循环外 —— 见上方约束 1
    rows: list = []
    seen: set = set()
    start = 0
    while True:
        page = (q.range(start, start + page_size - 1).execute()).data or []
        if page and order_by not in page[0]:
            raise RuntimeError(
                f"fetch_all_pages: order_by={order_by!r} 不在返回列里 —— "
                f"请把它加进 .select()。拿到的列: {sorted(page[0])}"
            )
        fresh = [r for r in page if r.get(order_by) not in seen]
        if page and not fresh:
            raise RuntimeError(
                f"fetch_all_pages: offset={start} 这一页 {len(page)} 行全是重复的, "
                "分页没有前进。多半是 PostgREST 对重复 offset 参数的取值行为变了"
                "(见本函数 docstring 约束 2), 或 order_by 不唯一。"
            )
        seen.update(r.get(order_by) for r in fresh)
        rows.extend(fresh)
        # ⚠️ 终止判据是【空页】而不是【短页】, offset 按【实拿到的行数】前进。
        # PostgREST 的 max-rows 会把请求钳短。本库实测 max-rows=1000, 而
        # _DEFAULT_PAGE_SIZE 也是 1000 —— 正好相等才没出事, 零余量:
        #   curl 'stage_logs?select=id' -H 'Range: 0-1071'
        #     → 只回 1000 行, content-range: 0-999/*
        # 上限一旦被调低(或哪天 PostgREST 换了默认值), 每一页都成"短页",
        # 按 len(page) < page_size 收工 = 第一页就返回 = 24 个调用点集体静默截断,
        # 恰好是本函数存在的理由。按空页收工则与服务端上限无关, 代价是末尾多发
        # 一次空请求。(codex aw#57 review 指出同类问题, 本仓同一缺陷)
        if not page:
            return rows
        start += len(page)


# ─────────────────────────────────────────────────────────────────────────
# Time helpers
# ─────────────────────────────────────────────────────────────────────────

def _iso_now() -> str:
    """UTC ISO timestamp, suitable for PostgREST TIMESTAMP columns.

    The schema uses `TIMESTAMP WITHOUT TIME ZONE` (not TIMESTAMPTZ), so we
    emit a naive UTC string. If we included the `+00:00` suffix, Postgres
    would silently strip the timezone on insert and downstream readers
    would have no way to know the value is UTC. Naive UTC + a project
    convention ("all timestamps are UTC") is more predictable until/unless
    the schema migrates to TIMESTAMPTZ.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def _iso_now_tz() -> str:
    """UTC ISO timestamp **带偏移量**, 给 ``TIMESTAMPTZ`` 列用。

    ⚠️ 和上面那个 ``_iso_now()`` 是两件事, 别混:

      · ``_iso_now()`` 故意去掉时区, 因为本仓绝大多数列是
        ``TIMESTAMP WITHOUT TIME ZONE``, 带上 ``+00:00`` 会被 Postgres 悄悄
        丢掉、读的人再也判不出它是不是 UTC;
      · ``TIMESTAMPTZ`` 列**正相反** —— 给它一个 naive 串, Postgres 会按
        **会话时区**解释再转成 UTC 存。会话时区不是 UTC 时(连接默认不保证是),
        存进去的时刻整体偏几个小时, 基于它算的"消失了多久"跟着错, 而且不报错。
        (codex review)

    ``notes.last_seen_at`` 是 ``TIMESTAMPTZ``(见 schemas/notes_v1_9), 走这个。
    以后新增 TIMESTAMPTZ 列也走这个。
    """
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ─────────────────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────────────────

class SecretMaskingFormatter(logging.Formatter):
    """把 ``mask_secrets`` 挂在 formatter 上: 消息、参数、traceback 全部经它一遍再出去。

    为什么在 formatter 而不是靠调用点自觉 (2026-10-08 审计 B-11): ``mask_secrets`` 2026-05-22
    加进来之后**一个调用点都没有**, RISKS R-023 却记着"TV 已关闭"。supabase-py / requests 的
    异常文本会带 URL 和 bearer, ``logger.exception`` 原样打进 Actions 日志。formatter 是所有
    走 ``setup_logger`` 的脚本唯一的出口, 挂这里不用改 18 个脚本。
    ⚠️ 挡不住什么: 直接 ``print()`` 的、以及不走 ``setup_logger`` 自建 handler 的, 不经这里。
    """

    def format(self, record: logging.LogRecord) -> str:
        return mask_secrets(super().format(record))


# ── 公开日志只打项目代号和个数 (W-69 接新表前, 12-08) ─────────────────────────────────────────────
# TV 仓库是公开的, Actions 日志也公开。mask_secrets 只盖密钥, 盖不住 note_id / record_id / 客户表里没声明的列名 / 格子里的字,
# 也盖不住 PostgREST 的报错正文: 23514 / 23502 的 details 是「Failing row contains (…)」= 整行 (正文、账号、链接)。
# 夜跑三个脚本 (入库 / 评论 / 通道 1) 在 Actions 里只打代号、个数、异常类名和 code; 名单在库里私下查, 或本地跑 (本地照旧全打)。
_EXC_CODE_RE = re.compile(r"[A-Za-z0-9_.-]{1,16}")


def public_log() -> bool:
    """在 GitHub Actions 里跑 = 日志公开 → 只打个数。和上面 ::add-mask:: 那几处、preflight_mapping 用同一个判断。"""
    return os.environ.get("GITHUB_ACTIONS") == "true"


def brief_exc(exc: BaseException) -> str:
    """异常的公开写法: 类名 + code (PostgREST 的 SQLSTATE / HTTP 码), 不带正文。code 不像个码 (太长、带空格) 就不打。"""
    code = getattr(exc, "code", None)
    if isinstance(code, bool) or not isinstance(code, (str, int)) or not _EXC_CODE_RE.fullmatch(str(code)):
        return type(exc).__name__
    return f"{type(exc).__name__} code={code}"


def exc_for_log(exc: BaseException):
    """日志里放异常的那一格: 本地照旧是异常本身 (%s 出来就是原来的正文), 公开日志换成 brief_exc。"""
    return brief_exc(exc) if public_log() else exc


def install_public_excepthook() -> None:
    """公开日志里没接住的异常只打类名 + code。默认的 excepthook 把整段 traceback 连同报错正文打到 stderr,
    不经 SecretMaskingFormatter。只换打印: 解释器在 excepthook 之后照旧以 1 退出。
    只在脚本入口 (if __name__ == "__main__") 装 —— 测试进程直接调 main() 的不受影响, 断言失败照常看得见。"""
    if not public_log():
        return

    def _hook(exc_type, exc, tb):  # noqa: ARG001
        print(f"没接住的异常: {brief_exc(exc)} (公开日志不打正文和 traceback; 本地重跑看全)", file=sys.stderr, flush=True)

    sys.excepthook = _hook


# ── 「迁移还没跑」只认这四个码 (owner 11-02: 代码要先能在没迁移的库上跑) ─────────────────────────
# PostgREST: PGRST202 = schema cache 里没有这个函数 · PGRST205 = 没有这张表 / 视图
# Postgres:  42883 = undefined_function · 42P01 = undefined_table
# 别的错 (连不上 / 超时 / 权限 / 约束) 一律不是「没跑迁移」, 调用方照原样报, 不许说成「去跑 SQL」。
_MISSING_DB_OBJECT_CODES = frozenset({"PGRST202", "PGRST205", "42883", "42P01"})
_MISSING_DB_OBJECT_RE = re.compile(r"(?<![A-Za-z0-9])(?:PGRST202|PGRST205|42883|42P01)(?![A-Za-z0-9])")
_MISSING_DB_OBJECT_WARNED: set[str] = set()


def is_missing_db_object(exc: BaseException) -> bool:
    """这个错是不是「库里没有这张表 / 这个函数」。APIError 带 code 就只看 code; 没有 code 属性 (假客户端 / 包了一层的
    RuntimeError) 才在报错文本里找这四个码。"""
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code:
        return code in _MISSING_DB_OBJECT_CODES
    return bool(_MISSING_DB_OBJECT_RE.search(f"{exc!r} {exc}"))


def warn_missing_migration_once(key: str, message: str, *, log: Optional[logging.Logger] = None) -> bool:
    """同一个 key 一个进程只喊一次。在 GitHub Actions 里另打一行 ::warning:: (run 摘要顶上看得见);
    worker 等服务里只走 logger.warning。回 True = 这次真喊了。"""
    if key in _MISSING_DB_OBJECT_WARNED:
        return False
    _MISSING_DB_OBJECT_WARNED.add(key)
    (log or logging.getLogger(__name__)).warning("%s", message)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::warning title=迁移还没跑 ({key})::{message}", file=sys.stderr, flush=True)
    return True


def fetch_vanished_note_ids(sb, project_id: Optional[str] = None) -> set[str]:
    """飞书里已经删掉的篇 (审计 B-21, D-103): 读 v_notes_vanished。三个新生产路径 (新策展 / 通道 1 推送 / 闸二取数)
    用它排除; 只报不删, 删不删是 owner 的事。
    视图的定义看库里跑到哪一版, 这里不探、不挑:
      · 只跑到 v1_21: 盖过 last_seen 戳、但【本项目最近一次完整同步】没见到的 note_id;
      · 跑过 v1_25 (D-153): 【本项目最近一次已完成的整轮扫描】没见到的 note_id, 空表也算一轮, 没写全的不算。
    两版都是: 从没被整轮扫描见过的 (on_demand 项目) 不算; 比的是本项目自己的最近一轮, 不是固定天数。
    视图不存在就直接抛 —— 三条路一起红好过静默把删了的篇继续喂下游 (B-10 的道理)。"""
    q = sb.schema("truth_vault").table("v_notes_vanished").select("note_id")
    if project_id:
        q = q.eq("project_id", project_id)
    return {r["note_id"] for r in fetch_all_pages(q, order_by="note_id")}


# 飞书里删了的篇缺席多久才算「真删了」(D-154 第 8 条): 本项目最近一轮扫描的时刻比这篇最后被看到的时刻晚至少这么久。
# 和写作台 (aw deskcore TV_VANISHED_GRACE)、馆员 (librarian/core.py VANISHED_GRACE_S) 是同一条: TV 一次同步写坏,
# 活着的篇只会短暂进视图。check_vanished_notes.py §2b 钉着 TV 这两处是同一个数。
VANISHED_GRACE = timedelta(hours=36)


def _vanished_ts(val: Any) -> Optional[datetime]:
    """v_notes_vanished 里的时刻 → 带时区的 datetime; 读不懂回 None。小数秒位数不定、空格分隔、+00 时区都认。"""
    if not isinstance(val, str) or not val.strip():
        return None
    raw = val.strip().replace(" ", "T", 1)
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    m = re.match(r"^(.*?T\d{2}:\d{2}:\d{2})(\.\d+)?(.*)$", raw)
    if m:
        tz = m.group(3)
        if re.fullmatch(r"[+-]\d{2}", tz):
            tz += ":00"
        raw = m.group(1) + (m.group(2) or ".0")[:7].ljust(7, "0") + tz
    try:
        out = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return out if out.tzinfo is not None else out.replace(tzinfo=timezone.utc)


def fetch_long_vanished(sb, project_id: Optional[str] = None,
                        min_gap: timedelta = VANISHED_GRACE) -> tuple[dict[str, dict], set[str]]:
    """v_notes_vanished 里的篇分两堆: ({缺席满 min_gap 的 note_id: 视图那一行}, 还在宽限里的 note_id)。
    D-154 第 8 条: 已经推去三省六部的样本只撤前一堆。缺席 = latest_seen_at - last_seen_at (v1.21 和 v1.25 的视图都有
    这两列和 synced_to_ssll_at, 读法一样); 有一个时刻读不懂的算还在宽限里 (不撤)。视图读不到直接抛, 调用方自己决定怎么退。"""
    q = (sb.schema("truth_vault").table("v_notes_vanished")
         .select("note_id, project_id, last_seen_at, latest_seen_at, synced_to_ssll_at"))
    if project_id:
        q = q.eq("project_id", project_id)
    gone: dict[str, dict] = {}
    grace: set[str] = set()
    for r in fetch_all_pages(q, order_by="note_id"):
        seen, latest = _vanished_ts(r.get("last_seen_at")), _vanished_ts(r.get("latest_seen_at"))
        if seen is not None and latest is not None and latest - seen >= min_gap:
            gone[r["note_id"]] = r
        else:
            grace.add(r["note_id"])
    return gone, grace


# D-129 挪表的 id 映射 (old_id → new_id, 9 行废稿 new_id 为空)。发现半 / 留出半按 old_id 定 (D-128 补记)。
# ⚠️ 它名字里带 backup, 但只要还有人按半区取数 (读者题闸二、每季度找新特征 G-18) 就不能删 —— 删了 fetch_half_alias
#    会让这两条路 fail closed。所以永久保留: verify_supabase_state.sql #92 把它除外、OPEN-ITEMS 里任何说「可删」的分句
#    都不带它 (S-02 开着时还要写明永久保留; check_gate2_run §8c 守着这几处, 条目关了挪进「已关」也照核, D-235)。
D129_ID_MAP_TABLE = "backup_d129_ids_20261026"


def fetch_half_alias(sb) -> dict[str, str]:
    """{new_id: old_id}: D-129 换了 id 的行, 定半区时用旧 id (discover_feature_candidates.half_id)。

    fail closed (D-128 补记 1 / 4): 表读不到就让异常抛出去; 读出 0 对也抛 —— D-129 记的是 70 对, 0 对多半是权限或表被
    删了, 照常跑会让 41 篇悄悄换半区。按 old_id 翻页 (它唯一; fetch_all_pages 按 order_by 那一列去重, new_id 有空值),
    new_id 重复也抛 (一个新行不能对两个旧行)。"""
    rows = fetch_all_pages(sb.schema("truth_vault").table(D129_ID_MAP_TABLE).select("old_id, new_id"), order_by="old_id")
    alias: dict[str, str] = {}
    for r in rows:
        new, old = r.get("new_id"), r.get("old_id")
        if not new:
            continue
        if not old or new in alias:
            raise RuntimeError(f"fetch_half_alias: {D129_ID_MAP_TABLE} 的 new_id {new!r} 重复或 old_id 为空 —— 映射不是一一对应")
        alias[new] = old
    if not alias:
        raise RuntimeError(f"fetch_half_alias: {D129_ID_MAP_TABLE} 读出 0 对 (D-129 是 70 对) —— 权限 / 表被删? 不按半区取数")
    return alias


# ── 正文指纹 (外部审计 11-02 F02 第一期, D-137; schemas/notes_v1_23_content_sha.sql) ──────────────────────
# 库里是生成列 notes.content_sha = truth_vault.tv_content_sha(title, raw_content); essence 标的时候那份的指纹记在
# notes.essence_content_sha。两者不同 = essence 是按旧正文标的, 夜跑重标。这里的 content_sha() 是 SQL 那个函数的
# Python 同一份: 线上判过期只用库里的生成列 (写回的也是取数时库里那一列的值), Python 这份给 CI 用 —— 三组字符类
# 和 SQL 逐字一样 (ASCII 以外的字符都写成 \uXXXX: 文件里没有看不见的字符, 复制粘贴不会丢; 不依赖 locale),
# CI 拿 scripts/check_content_sha_cases.json 两边各算一遍对。
CONTENT_SHA_MIGRATION = "schemas/notes_v1_23_content_sha.sql"
CONTENT_SHA_TOPIC = r"\[话题\]"                                     # 「[话题]」
CONTENT_SHA_HASHTAG = (r"#[^#\[\]\u0001- \u007f-\u00a0\u1680\u2000-\u200b\u2028\u2029\u202f\u205f\u3000\ufeff]"
                       r"{1,40}")                                           # 同 feature_bank._HASHTAG_BARE, 空白写全
CONTENT_SHA_STRIP = (r"[\u0001-/:-@[-`{-\u00bf\u1680\u2000-\u206f"
                     r"\u3000-\u3004\u3008-\u3020\u3030\u303d-\u303f\ufe00-\ufe19\ufe30-\ufe6b\ufeff"
                     r"\uff01-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65]")  # 空白 + 标点 (字母 / 数字 / 汉字 / 表情留着)


def content_sha_text(title: Optional[str], raw_content: Optional[str]) -> str:
    """指纹前的归一化: 标题 + 换行 + 正文 → 去「[话题]」→ 去 #话题 → 去全部空白和标点。顺序同 SQL, 不能换。"""
    t = (title or "") + "\n" + (raw_content or "")
    t = re.sub(CONTENT_SHA_TOPIC, "", t)
    t = re.sub(CONTENT_SHA_HASHTAG, "", t)
    return re.sub(CONTENT_SHA_STRIP, "", t)


def content_sha(title: Optional[str], raw_content: Optional[str]) -> str:
    """= truth_vault.tv_content_sha(title, raw_content)。"""
    import hashlib
    return hashlib.md5(content_sha_text(title, raw_content).encode("utf-8")).hexdigest()


_CONTENT_SHA_COLS = ("content_sha", "essence_content_sha")
_CONTENT_SHA_WARNED: list[bool] = []


def _is_missing_column_error(exc: BaseException, cols: tuple[str, ...]) -> bool:
    """PostgREST 说「没有这一列」: select 不存在的列回 42703 (column ... does not exist), update 写不存在的列回
    PGRST204 (Could not find the '…' column)。只认带列名的这两种; 连不上 / 权限 / 别的错照抛。"""
    s = f"{exc!r} {exc}"
    return any(c in s for c in cols) and any(m in s for m in ("42703", "PGRST204", "does not exist", "Could not find"))


def notes_content_sha_supported(sb) -> bool:
    """生产库有没有 notes.content_sha / essence_content_sha (v1_23 跑没跑)。没有 → 一个进程只打一次 warning、回 False,
    调用方 (essence 取数 / 计数 / 写回) 照今天的行为走: 只标没标过的、不写 essence_content_sha。
    ⚠️ 两列故意不收进 _REQUIRED_COLUMNS: 收了, owner 跑迁移之前 sync 会先红 (owner 11-02: 代码要先能在没迁移的库上跑)。
    探的方式: select 这两列 limit 1。抛「没有这一列」= 没迁移; 回来的行里没有这两个键也算没有 (CI 的假库就是这样);
    0 行 (空库) 算有。别的错照抛, 不把连不上当成「没迁移」悄悄降级。"""
    try:
        rows = (sb.schema("truth_vault").table("notes")
                .select("note_id, " + ", ".join(_CONTENT_SHA_COLS)).limit(1).execute()).data or []
        ok = not rows or all(c in rows[0] for c in _CONTENT_SHA_COLS)
    except Exception as exc:  # noqa: BLE001 —— 只吞「没有这一列」, 别的照抛
        if not _is_missing_column_error(exc, _CONTENT_SHA_COLS):
            raise
        ok = False
    if not ok and not _CONTENT_SHA_WARNED:
        _CONTENT_SHA_WARNED.append(True)
        print(f"⚠️ notes.content_sha 还没建 (owner 在 SQL editor 跑 {CONTENT_SHA_MIGRATION} 之前都是这样): essence 照旧"
              "只标没标过的 (和闸三冻结后标注器对不上的, D-207)、不写 essence_content_sha, 正文改过的篇这一轮不重标 "
              "(外部审计 11-02 F02 / D-137)",
              file=sys.stderr, flush=True)
    return ok


# 中转站 (new-api) 的敏感词拦截: 回 HTTP 500, message 里是 "sensitive_words_detected"。这是【这一篇
# 内容】的问题, 不是连通 / 余额 / 鉴权: 同一篇重发多半还被拦, 别的篇照常 (10-23 XIWU_phase2 一篇,
# 正文里有个词在中转站词表里, 要引原句做证据的几组次次被拦)。标注 pass 用它把这类失败和真正的系统性失败分开计 (D-125)。
GATEWAY_FILTER_MARKERS = ("sensitive_words_detected",)


def is_gateway_filtered(err) -> bool:
    """异常对象或错误串里带中转站敏感词拦截的标记。"""
    s = f"{err!r} {err}" if isinstance(err, BaseException) else str(err)
    return any(m in s for m in GATEWAY_FILTER_MARKERS)


def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # already configured
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(
        SecretMaskingFormatter("%(asctime)s [%(levelname)s] %(name)s · %(message)s")
    )
    logger.addHandler(h)
    return logger
