"""
annotate_essence_pass.py
═══════════════════════════════════════════════════════════════════════════

LLM annotation pass. Reads truth_vault.notes rows where essence is unset,
runs Mode A prompt (prediction_feature, performance-blind), writes back to
the notes table.

⚠️ Runs SEPARATELY from sync_feishu_notes_to_truth_vault.py — D-028 mandates
that essence annotation never share a process with tier extraction, because
sharing risks performance signals leaking into the Mode A prompt context.

Usage:
    python annotate_essence_pass.py NUC_phase1 --limit 30           # pilot
    python annotate_essence_pass.py NUC_phase1                       # full
    python annotate_essence_pass.py NUC_phase1 --dry-run --limit 5   # render only

Environment:
    SUPABASE_URL
    SUPABASE_SERVICE_ROLE_KEY
    ANTHROPIC_API_KEY               (skipped with --dry-run)
    ESSENCE_MODEL                   (default: claude-sonnet-5-5)

Two-pass LLM flow (per note):
  Pass 1 · sub_direction classification (skipped if mapping has no
           direction_decomposition with sub_directions for this note's
           _direction_raw). When present, the LLM picks one name from the
           allowed set; the chosen sub_direction's config (content_format,
           target_audience, user_pain_point, product_focus) is lifted into
           notes alongside direction_subtype = chosen name. Failure here
           does NOT fail the note — essence still proceeds, the row just
           lacks direction_subtype.
  Pass 2 · essence annotation (Mode A, performance-blind). Always runs.
           Failure routes to failed_essence_queue.jsonl.

Resumability:
    notes.essence_annotated_at + essence_vocab_version are written on
    success. Reruns skip rows that already have essence_annotated_at NOT
    NULL. Use --reannotate to overwrite (e.g. after a vocab version bump).

Content changes (外部审计 11-02 F02 第一期, D-137; schemas/notes_v1_23_content_sha.sql):
    每次标都把取数时那份正文的指纹 (notes.content_sha, 生成列) 写进 essence_content_sha。默认路径的选取 =
    「essence_annotated_at IS NULL  OR  essence_content_sha IS DISTINCT FROM content_sha」: 先取没标过的, 再取标过、
    但正文后来改过的 (只改空白 / 标点 / #话题 不算), 同一个 --limit 预算, 没标过的排前面。两列还没建的库上照旧只取
    没标过的、不写指纹, 打一行 warning (_common.notes_content_sha_supported)。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Optional

try:
    import relay_failover  # repo root, stdlib only (same home and reason as service_auth.py)
except ImportError:        # run as a script: sys.path[0] is the script's dir, the repo root is not on sys.path
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    import relay_failover  # noqa: E402

from _common import (
    brief_exc,
    fetch_all_pages,
    get_supabase_client,
    install_public_excepthook,
    is_gateway_filtered,
    load_mapping,
    mask_secrets,
    notes_content_sha_supported,
    public_log,
    setup_logger,
    _iso_now,
    effective_direction_key,
)


logger = setup_logger("annotate_essence")


# ─────────────────────────────────────────────────────────────────────────
# Vocab v0.2 — must match docs/05-controlled-vocab.md exactly.
# Used for response validation; LLM outputs outside this set are rejected
# and retried once before being dropped to a failed queue.
# ─────────────────────────────────────────────────────────────────────────

VOCAB_VERSION = "v0.2"
ANNOTATION_MODE = "prediction_feature"
DEFAULT_ESSENCE_MODEL = "claude-sonnet-5-5"    # repo variable ESSENCE_MODEL 覆盖 (D-098); daily-sync 里没设的会 unset


def essence_model() -> str:
    return os.environ.get("ESSENCE_MODEL", DEFAULT_ESSENCE_MODEL)

EMOTIONAL_LEVERS = {
    "焦虑撬动", "羞耻撬动", "恐惧撬动", "愤怒撬动", "罪恶感撬动",
    "造梦投射", "认同感建立", "归属感建立", "共鸣释放", "虚荣撬动",
    "好奇驱动", "信息差利用",
}
EMOTIONAL_VALENCE = {"positive", "negative", "neutral"}
EMOTIONAL_INTENSITY = {"low", "medium", "high"}
HUMAN_TRUTH_ARCHETYPES = {
    "同辈比较", "伴侣关系", "代际冲突", "职场关系", "宠物相关",
    "自我形象维护", "身份认同", "时间流逝感", "自由意志",
    "阶层焦虑", "经济焦虑", "健康焦虑", "育儿焦虑",
    "情感缺位", "归属缺失", "认同缺失",
    "控制感渴望", "自我提升", "消费愉悦",
}
TREND_DEPENDENCIES = {
    "特定平台事件", "特定IP引用", "时事热点", "季节性事件", "节日",
    "行业事件", "当代流行词", "时代语言范式", "平台话术", "通用",
}
CONTENT_FORMATS = {
    "情感叙事", "认知重构", "横评对比", "教程攻略",
    "直给推荐", "场景植入", "提问求助", "反差破圈",
}

# ─────────────────────────────────────────────────────────────────────────
# Mode A prompt template — performance-blind, no {tier}/{interactions}/etc
# placeholders. Project context built separately so it can be sanity-checked.
# Full prompt body is in prompts/essence_annotator.md; this is the runtime
# template used for the actual API call.
# ─────────────────────────────────────────────────────────────────────────

MODE_A_SYSTEM_TEMPLATE = """你是一个内容营销分析师，专精小红书种草笔记的深度分析。基于内容本身（不基于结果数据）输出严格 JSON 标注。

下面是【标注 schema 与闭集词表】（每条笔记都相同）。用户消息会给你【项目上下文 + 一条笔记内容】，据此按下面的 schema 输出标注。

═══════════════════════════════════════════════
你的任务
═══════════════════════════════════════════════

按 JSON schema 输出标注。所有闭集字段只能从允许的值中选。

essence.emotional_lever (单选 1 个):
{emotional_levers_block}

essence.emotional_valence (单选):
  positive (对应造梦/认同/归属/共鸣/虚荣)
  negative (对应焦虑/羞耻/恐惧/愤怒/罪恶感)
  neutral (对应好奇/信息差)

essence.emotional_intensity (单选): low / medium / high

essence.human_truth_archetype (1-2 个):
{archetypes_block}

essence.trend_dependencies (多选, 但"通用"排他):
{trend_deps_block}

essence.content_format (单选):
{content_formats_block}

audience.demographic (闭集):
  age_band (1-2 个相邻): 20-29 / 30-39 / 40-49 / 50+
  gender_skew (单选): female / male / mixed
  city_tier (1-3 个): 1线 / 新1线 / 2线 / 3-4线 / 5线及以下
  life_stage (单选): 学生 / 职场新人 / 已婚未育 / 育儿期 / 空巢 / 退休
  value_orientation (单选): 务实 / 精致 / 自洽 / 表达 / 反叛
  income_band (单选): 学生 / 入门 / 中产 / 高净值

audience.psychographic (自由文本, 每项 1-2 句):
  primary_pain, primary_aspiration, likely_objections

audience.confidence (0-1)

reasoning (字符串, 100-200 字): 关键标注的依据 (边界 case 必须说明)

═══════════════════════════════════════════════
重要约束
═══════════════════════════════════════════════
1. 严格 JSON, 无 markdown 包装
2. 闭集字段必须从允许值中选, 不能造新值
3. emotional_lever 和 emotional_valence 必须语义一致
4. trend_dependencies "通用" 是排他标签
5. 信号不足时降 audience.confidence (<0.5)
"""

# 变动块(进 user message;每条笔记不同 → 不缓存)。项目上下文 + 笔记内容。
MODE_A_USER_TEMPLATE = """═══════════════════════════════════════════════
项目上下文
═══════════════════════════════════════════════
{project_context}

═══════════════════════════════════════════════
笔记内容
═══════════════════════════════════════════════
标题: {title}
正文: {body}
话题标签: {hashtags}

按上方 system 给定的 JSON schema 与约束, 对这条笔记输出严格 JSON 标注(无 markdown 包装)。"""


def build_project_context(project: dict, note: dict) -> str:
    """Render the project_context block. Performance fields are EXCLUDED.

    raw_extra 是 NULL 也得能拼 (库里这一列可空、没默认值; PostgREST 回的是键在、值 None, .get 的默认值不起作用)。
    sync 读失败那一晚 (I-17, D-178) 新篇整行插入失败时会落一行 NULL, essence 同一晚就选到它 —— 抛了会把整个项目这一晚的
    essence 停在这一篇。同 get_sub_directions_for_note 的写法。check_direction_switch §9B 钉住。"""
    return f"""- 品牌: {project.get('brand', '(未填)')}
- 产品: {project.get('product', '(未填)')}
- 品类: {project.get('category', '(未填)')}
- 目标蓝词: {', '.join(note.get('target_blue_keywords') or []) or '无'}
- 内容意图: {note.get('intent') or '未知'}
- 项目级方向 (如有): {(note.get('raw_extra') or {}).get('_direction_raw') or '(项目未定义方向)'}"""


def build_mode_a_prompt(project: dict, note: dict) -> tuple[str, str]:
    """返回 (system_prompt, user_prompt)。

    system_prompt = 稳定的角色 + 任务 schema + 闭集词表 + 约束(跨所有笔记/项目相同)→
      调用方作为带 cache_control: ephemeral 的 system 块发送, prompt caching 命中大前缀、
      省 input token(词表是大头)。
    user_prompt = 本条笔记的项目上下文 + 内容(每条变, 不缓存)。
    """
    project_context = build_project_context(project, note)

    # D-028 hygiene checks — see prompts/essence_annotator.md.
    PERFORMANCE_KEYWORDS = (
        "tier", "大爆", "爆贴", "impressions", "reads", "interactions",
        "互动数", "阅读数", "曝光", "performance", "实际表现",
    )
    TEMPLATE_LEAK_PLACEHOLDERS = (
        "{performance", "{tier", "{interactions", "{reads", "{impressions",
    )
    for placeholder in TEMPLATE_LEAK_PLACEHOLDERS:
        assert (placeholder not in MODE_A_SYSTEM_TEMPLATE
                and placeholder not in MODE_A_USER_TEMPLATE), (
            f"Mode A template has a performance placeholder: {placeholder!r}. "
            "This breaks D-028 — Mode A must be performance-blind."
        )
    for kw in PERFORMANCE_KEYWORDS:
        assert kw not in project_context, (
            f"project_context leaked performance signal: {kw!r}. "
            "Check build_project_context() — Mode A must not pass "
            "tier/impressions/reads/interactions through context."
        )

    body = note.get("body") or note.get("raw_content") or ""
    system_prompt = MODE_A_SYSTEM_TEMPLATE.format(
        emotional_levers_block="  " + " / ".join(sorted(EMOTIONAL_LEVERS)),
        archetypes_block="  " + " / ".join(sorted(HUMAN_TRUTH_ARCHETYPES)),
        trend_deps_block="  " + " / ".join(sorted(TREND_DEPENDENCIES)),
        content_formats_block="  " + " / ".join(sorted(CONTENT_FORMATS)),
    )
    user_prompt = MODE_A_USER_TEMPLATE.format(
        project_context=project_context,
        title=note.get("title") or note.get("raw_content", "")[:60],
        body=body[:1500] + ("...（截断）" if len(body) > 1500 else ""),
        hashtags=", ".join(note.get("hashtags") or []) or "无",
    )
    return system_prompt, user_prompt


# ─────────────────────────────────────────────────────────────────────────
# Sub-direction classification (per-mapping direction_decomposition)
# ─────────────────────────────────────────────────────────────────────────
#
# The mapping yaml declares direction_decomposition: { <raw_direction>:
# { sub_directions: [ { name, detection_signal, content_format, ... } ] } }.
# When a note's raw _direction_raw matches a config with sub_directions, this
# pass asks the LLM to pick one name from the allowed set; the chosen
# sub_direction's deterministic config (content_format / target_audience /
# user_pain_point / product_focus) then gets lifted into the note alongside
# direction_subtype = chosen_name.
#
# Single-direction configs (no sub_directions) are handled at sync time by
# sync_feishu_notes_to_truth_vault.transform_row() — no LLM needed there
# since everything's deterministic.

SUB_DIRECTION_PROMPT_TEMPLATE = """你为一条小红书种草笔记做子方向分类。基于笔记内容选出最匹配的允许 sub_direction name。

═══════════════════════════════════════════════
飞书方向
═══════════════════════════════════════════════
{direction}

═══════════════════════════════════════════════
允许的子方向（必须从下列 name 中选一个）
═══════════════════════════════════════════════
{sub_directions_block}

═══════════════════════════════════════════════
笔记内容
═══════════════════════════════════════════════
标题: {title}
正文（前 500 字）: {body}

═══════════════════════════════════════════════
任务
═══════════════════════════════════════════════
根据笔记内容和每个子方向的 detection_signal，选出最匹配的子方向。

输出严格 JSON（无 markdown 包装、无解释）:
{{"sub_direction": "<必须从允许 name 中选一个>", "confidence": <0-1>, "reasoning": "<一句话>"}}
"""


def get_sub_directions_for_note(mapping: dict, note: dict
                                 ) -> Optional[tuple[str, list[dict]]]:
    """Return (raw_direction, sub_directions_list) if this note's _direction_raw
    has sub_directions defined in mapping.direction_decomposition. Else None.

    Returns None for: missing _direction_raw, unknown direction, or
    single-direction configs (no sub_directions key) — the deterministic
    lift for those happens at sync time in transform_row().
    """
    raw_dir = (note.get("raw_extra") or {}).get("_direction_raw")
    if not raw_dir:
        return None
    # raw_extra stores the original Feishu cell, which may be a list
    # (multi-select / rich-text); normalize to the same hashable key sync uses.
    # 去掉 direction_ignore_tokens 再查 (I-17), 和 sync 的 transform_row 同一个键。没配的 mapping 就是 _direction_key。
    dir_key = effective_direction_key(raw_dir, mapping)
    decomp = (mapping.get("direction_decomposition") or {}).get(dir_key)
    if decomp is None:
        return None
    sub_dirs = decomp.get("sub_directions")
    if not sub_dirs:
        return None
    return dir_key, sub_dirs


def build_sub_direction_prompt(direction: str, sub_dirs: list[dict],
                                note: dict) -> str:
    """Render the sub_direction prompt with the allowed names + their
    detection_signal blocks inline so the LLM has everything it needs to
    pick a name in one call."""
    blocks = []
    for sd in sub_dirs:
        signal_text = (sd.get("detection_signal") or "").strip()
        # Indent detection_signal lines so they read as a block under the name
        signal_indented = "\n      ".join(signal_text.splitlines())
        blocks.append(
            f"  - name: {sd['name']}\n"
            f"    detection_signal:\n      {signal_indented}"
        )
    body = note.get("body") or note.get("raw_content") or ""
    return SUB_DIRECTION_PROMPT_TEMPLATE.format(
        direction=direction,
        sub_directions_block="\n\n".join(blocks),
        title=note.get("title") or body[:60],
        body=body[:500] + ("...（截断）" if len(body) > 500 else ""),
    )


def classify_sub_direction(prompt: str, model: str, allowed_names: set[str]
                            ) -> tuple[Optional[str], list[str]]:
    """One-shot sub_direction classification. No retry — failure routes back
    to the caller, which logs and proceeds with essence-only annotation
    (the row gets essence but no direction_subtype). Returns (chosen, errors).
    """
    try:
        raw = call_claude(prompt, model)
    except Exception as exc:
        return None, [f"sub_dir_api_error: {exc!r}"]
    parsed = parse_claude_json(raw)
    if parsed is None:
        return None, ["sub_dir_json_parse_failed"]
    chosen = parsed.get("sub_direction")
    if chosen not in allowed_names:
        return None, [
            f"sub_direction {chosen!r} not in allowed: {sorted(allowed_names)}"
        ]
    return chosen, []


def apply_sub_direction_to_update(update: dict, sub_dirs: list[dict],
                                   chosen_name: str) -> None:
    """Find the chosen sub_direction's config and lift its deterministic
    columns (content_format, target_audience, user_pain_point, product_focus)
    into the update dict. Sets direction_subtype = chosen_name. Mutates
    `update` in place.
    """
    chosen_cfg = next((sd for sd in sub_dirs if sd.get("name") == chosen_name), None)
    if not chosen_cfg:
        return
    update["direction_subtype"] = chosen_name
    for col in ("content_format", "target_audience",
                "user_pain_point", "product_focus"):
        val = chosen_cfg.get(col)
        if val is not None:
            update[col] = val


# ─────────────────────────────────────────────────────────────────────────
# Validation
# ─────────────────────────────────────────────────────────────────────────

def validate_essence(data: Any) -> list[str]:
    # Valid JSON can still be an array/scalar. Treat malformed structure as
    # a validation failure so the existing retry/failed_queue path handles it.
    if not isinstance(data, dict):
        return ["response must be a JSON object"]
    e = data.get("essence")
    if not isinstance(e, dict):
        return ["essence must be a JSON object"]
    scalar_fields = ("emotional_lever", "emotional_valence",
                     "emotional_intensity", "content_format")
    shape_errors = [f"{field} must be a string" for field in scalar_fields
                    if not isinstance(e.get(field), str)]
    if shape_errors:
        return shape_errors
    errors: list[str] = []
    if e.get("emotional_lever") not in EMOTIONAL_LEVERS:
        errors.append(f"emotional_lever {e.get('emotional_lever')!r} not in vocab")
    if e.get("emotional_valence") not in EMOTIONAL_VALENCE:
        errors.append(f"emotional_valence {e.get('emotional_valence')!r} invalid")
    if e.get("emotional_intensity") not in EMOTIONAL_INTENSITY:
        errors.append(f"emotional_intensity {e.get('emotional_intensity')!r} invalid")
    archetypes = e.get("human_truth_archetype") or []
    if not isinstance(archetypes, list) or not (1 <= len(archetypes) <= 2):
        errors.append("human_truth_archetype must be a list of 1-2 values")
    else:
        bad = [a for a in archetypes
               if not isinstance(a, str) or a not in HUMAN_TRUTH_ARCHETYPES]
        if bad:
            errors.append(f"human_truth_archetype values not in vocab: {bad}")
    deps = e.get("trend_dependencies") or []
    if not isinstance(deps, list) or not deps:
        errors.append("trend_dependencies missing or not a list")
    else:
        bad = [d for d in deps
               if not isinstance(d, str) or d not in TREND_DEPENDENCIES]
        if bad:
            errors.append(f"trend_dependencies values not in vocab: {bad}")
        if "通用" in deps and len(deps) > 1:
            errors.append("trend_dependencies '通用' must be exclusive")
    if e.get("content_format") not in CONTENT_FORMATS:
        errors.append(f"content_format {e.get('content_format')!r} not in vocab")

    # essence_lever ↔ valence consistency
    negative = {"焦虑撬动", "羞耻撬动", "恐惧撬动", "愤怒撬动", "罪恶感撬动"}
    positive = {"造梦投射", "认同感建立", "归属感建立", "共鸣释放", "虚荣撬动"}
    neutral = {"好奇驱动", "信息差利用"}
    lever = e.get("emotional_lever")
    valence = e.get("emotional_valence")
    if lever in negative and valence != "negative":
        errors.append(f"lever {lever} is negative but valence={valence}")
    if lever in positive and valence != "positive":
        errors.append(f"lever {lever} is positive but valence={valence}")
    if lever in neutral and valence != "neutral":
        errors.append(f"lever {lever} is neutral but valence={valence}")
    return errors


# ─────────────────────────────────────────────────────────────────────────
# Retry-with-correction prompt builder (spec: docs/06-essence-annotation.md
# "校验失败 → retry 一次（加修正提示）→ 仍失败 → 进 failed_queue")
# ─────────────────────────────────────────────────────────────────────────

def build_retry_prompt(original_prompt: str, raw_first_attempt: str,
                        errors: list[str]) -> str:
    """Append a correction block to the original prompt and ask for a retry.

    We keep the entire first prompt + first response visible to the model so
    it can see exactly what shape it produced; then list the specific
    validation failures as bullet points + remind it of the vocab constraint.
    Single-shot retry — if this still fails, the row goes to the failed queue.
    """
    correction = "\n".join(f"  - {e}" for e in errors)
    return (
        original_prompt
        + "\n\n═══════════════════════════════════════════════\n"
        "你上一次的回复（需修正）\n"
        "═══════════════════════════════════════════════\n"
        + raw_first_attempt
        + "\n\n═══════════════════════════════════════════════\n"
        "校验失败 — 修正以下问题后重新输出严格 JSON\n"
        "═══════════════════════════════════════════════\n"
        + correction
        + "\n\n严格按以上格式重新输出，不要 markdown 包装、不要解释。"
        "闭集字段必须严格在词表内（见上方任务说明）。"
    )


# ─────────────────────────────────────────────────────────────────────────
# Anthropic call (deferred import so --dry-run works without the SDK)
# ─────────────────────────────────────────────────────────────────────────

# prompt caching 降级计数 (审计 C-02, 同 librarian/clients.py): 进 Done 行的 stats, 让 daily-sync 日志里看得见
# "这一跑有多少次在多付 input token"。
PROMPT_CACHE_FALLBACKS: dict = {"count": 0, "last_error": ""}
# prompt caching 实测 (2026-10-12, owner 在中转站后台看到缓存几乎没命中): 以前只数"带缓存块被拒、降级"的次数,
# 不数每次调用真正读写了多少缓存 —— 网关【静默】丢掉 cache_control、或把请求轮转到不同上游账号 (缓存按账号隔离)
# 时降级计数恒为 0, 从我们这边完全看不出来。这里按 Anthropic usage 的三项累加 (input_tokens 只是最后一个缓存
# 断点之后的部分; 总输入 = input + cache_creation + cache_read), Done 行带出去:
#   cache_write = 0 且 cache_read = 0 → 缓存标记没到上游 (网关剥掉 / 走了不支持缓存的通道 / 前缀不够长);
#   cache_write > 0 而 cache_read ≈ 0  → 写进去了却读不到 (多上游账号轮转、或两次调用间隔超过 5 分钟)。
PROMPT_CACHE_USAGE: dict = {"calls": 0, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0}


def prompt_cache_enabled() -> bool:
    """要不要给 cached_system 打 ``cache_control``。D-113 (2026-10-16) 起默认【不打】。

    中转站按请求轮转上游账号、没有固定账号的分组 (owner 10-16 问过), 缓存按账号隔离: 写进去的几乎读不回来
    (F-02 实测 10-13/14 特征层 1,082 次调用 read_share 3.2%)。按官方计价 (写 1.25 倍、读 0.1 倍) 带着
    cache_control 输入侧比不带还贵 ~19%; 中转站若不收写缓存的溢价, 关掉也只少省 ~3%。两头不对称, 默认关。
    换了能粘住同一上游账号的通道再设 ``PROMPT_CACHE_ENABLED=1``。内容一字不变, 只差一个缓存标记。
    """
    return (os.environ.get("PROMPT_CACHE_ENABLED") or "").strip().lower() in ("1", "true", "yes", "on")


def _record_usage(msg) -> None:
    u = getattr(msg, "usage", None)
    if u is None:
        return
    PROMPT_CACHE_USAGE["calls"] += 1
    for key, attr in (("input", "input_tokens"), ("cache_write", "cache_creation_input_tokens"),
                      ("cache_read", "cache_read_input_tokens"), ("output", "output_tokens")):
        PROMPT_CACHE_USAGE[key] += int(getattr(u, attr, 0) or 0)


def prompt_cache_summary() -> dict:
    """本进程累计: 调用数、四项 token、缓存读占总输入的比例、降级次数。进 essence / 特征层的 Done 行。"""
    out = dict(PROMPT_CACHE_USAGE)
    total_in = out["input"] + out["cache_write"] + out["cache_read"]
    out["read_share"] = round(out["cache_read"] / total_in, 3) if total_in else None
    out["fallbacks"] = PROMPT_CACHE_FALLBACKS["count"]
    out["enabled"] = prompt_cache_enabled()
    return out


def _backup_client_for_model(anthropic_module, model: str):
    """备用站客户端 (D-148)。11-10 补: 备用站的 Haiku 走单独的通道钥匙 (和通用钥匙不通用), 设了
    ANTHROPIC_API_KEY_BACKUP_HAIKU 且模型名里带 haiku 时用它, 地址照旧是 ANTHROPIC_BASE_URL_BACKUP;
    其它模型、或没设这把钥匙时, 和 relay_failover.sdk_backup_client 一模一样。只在这里换钥匙, 共享核心不动。"""
    haiku_key = (os.environ.get("ANTHROPIC_API_KEY_BACKUP_HAIKU") or "").strip()
    if not haiku_key or "haiku" not in (model or "").lower():
        return relay_failover.sdk_backup_client(anthropic_module)
    client = anthropic_module.Anthropic(api_key=haiku_key, base_url=relay_failover.backup_base_url())
    try:
        client.auth_token = None   # 同 sdk_backup_client: 有的 SDK 版本给了 api_key 也会读 ANTHROPIC_AUTH_TOKEN
    except Exception:  # noqa: BLE001
        pass
    return client


def call_claude(prompt: str, model: str, *, cached_system: str | None = None,
                max_attempts: int = 3, max_tokens: int = 2000, meta: dict | None = None,
                images: list | None = None, sdk_max_retries: int | None = None,
                reply: dict | None = None) -> str:
    """Single Mode A call with exponential-backoff retry on transient errors.

    meta: 若给定 (一个 dict), 成功那次的 ``stop_reason`` 写进 meta["stop_reason"] —— 调用方据此分得清「回到一半被
      max_tokens 截断」和「回的就是垃圾」(外部帖遮挡词截断了就拆批重列, D-140 review)。不给 → 行为不变。
      11-16 (D-157) 起成功那次的四项 token 也写进 meta["usage"] (只在给了 meta、回包里带用量时), 首图试跑按次记账用。

    images: 首图试跑用 (D-157)。一组 (media_type, base64 字符串); 给了就把图片块放在文字前面一起作 user message。
      不给 (默认, 现有调用方全都不给) → 发出去的请求和以前一个字节不差 (check_first_image.py §9 钉着)。

    sdk_max_retries: 首图试跑用 (D-157)。SDK 自己还会悄悄重试 (默认 2 次), 一次 call_claude 实际能发 3 个请求; 试跑的
      调用上限要按「真发出去的请求」数, 所以它传 0: 主站、备用站的客户端都不再自己重试 (配了备用站时一次最多两个请求:
      主站一个、备用站一个)。不给 (默认 None, 现有调用方全都不给) → 客户端的构造和以前一字不差 (§9 钉着)。

    reply: 首图每晚那一步用 (11-25, I-38)。若给定 (一个 dict), 成功那次回包的三样写进去: reply["model"] (回包里的模型名)、
      reply["id"] (消息 id, 调用方只留开头的前缀)、reply["usage_fields"] (四项用量里中转站真回报了的那几项的键;
      meta["usage"] 把没回报的记成 0, 分不出「没回报」和「回报了 0」)。只读回包, 发出去的请求一个字节不变;
      不给 (默认, 别的调用方全都不给) → 什么都不变, meta 也和以前一样。

    cached_system: 若给定, 作为带 `cache_control: ephemeral` 的 system 块发送(Anthropic
      prompt caching), `prompt` 作 user message —— 稳定大前缀(essence 词表/schema)跨请求命中
      缓存, 省 ~90% input token/延迟(同 librarian)。不给(默认)→ 老行为:prompt 作单条 user
      message、无 system 块(curate / sub_direction / comment_threading 复用本函数, 行为不变)。
      网关不支持 cache_control 时自动降级成纯 system 重试(见下), 只损失缓存、不让标注失败。

    Lazy-imports anthropic so --dry-run works without the SDK installed.

    备用中转站 (D-148, relay_failover.py): 只有 ANTHROPIC_BASE_URL_BACKUP + ANTHROPIC_API_KEY_BACKUP 都配了才生效;
      没配 (或 RELAY_FORCE=primary) → 下面的客户端构造 / 重试一字不变。配了 → 下面重试循环的每一次尝试先打主站
      (只给一次机会: SDK max_retries=0, 限时 60 秒, max_tokens>4000 的遮挡词 150 秒), 主站超时 / 连不上 / 429 /
      5xx / 401-404 → 这一次改打备用站 (SDK 默认重试与超时); 主站连续 2 次失败或慢 (>25 秒, 遮挡词 >60 秒) → 熔断
      20 分钟直接走备用站。400 这类请求本身的问题、中转站敏感词拦截 (D-125) 不切。日志只出 primary/backup 与状态码。

    Retry policy: up to `max_attempts` total, with 2s/4s/8s backoff between
    attempts. Retries only on transient classes (rate limit, network blip,
    5xx). Validation or permission errors fail fast — they'd repeat the
    same way. The validation-retry layer (`_annotate_with_retry`) sits on
    top and handles vocab mismatches separately by sending a correction
    prompt; this layer just makes the raw HTTP call robust.
    """
    import anthropic  # noqa: WPS433 (intentional lazy import)

    # 中转站 / 第三方网关支持(同 autowriter clients.get_anthropic_client + librarian):
    # 设了 ANTHROPIC_BASE_URL 就作 base_url, 空则走官方。essence + 复用本函数的
    # curate_flywheel_lessons 都靠这个才能在帆谷的中转站上跑(api_key SDK 自动读 ANTHROPIC_API_KEY)。
    _kwargs: dict = {}
    _base_url = os.environ.get("ANTHROPIC_BASE_URL")
    if _base_url:
        _kwargs["base_url"] = _base_url
    _relay_mode = relay_failover.mode()
    if _relay_mode == relay_failover.MODE_PRIMARY_ONLY:
        client = (anthropic.Anthropic(**_kwargs) if sdk_max_retries is None            # unchanged
                  else anthropic.Anthropic(**_kwargs, max_retries=int(sdk_max_retries)))

        def _create(kw: dict):
            return client.messages.create(**kw)
    else:
        _long = max_tokens > 4000                           # mask_external_names (8000)
        _primary_timeout = relay_failover.primary_timeout_s(150.0 if _long else 60.0)
        _slow = relay_failover.slow_s(60.0 if _long else 25.0)
        _built: dict = {}

        def _client(target: str):
            if target not in _built:
                _built[target] = (anthropic.Anthropic(**_kwargs, max_retries=0, timeout=_primary_timeout)
                                  if target == "primary" else _backup_client_for_model(anthropic, model))
                if target != "primary" and sdk_max_retries is not None:
                    _built[target].max_retries = int(sdk_max_retries)   # 没设上会直接报错, 不会悄悄多发
            return _built[target]

        def _create(kw: dict):
            return relay_failover.call(lambda target: _client(target).messages.create(**kw),
                                       relay_mode=_relay_mode, primary_url=_base_url or "", slow_after_s=_slow)
    # Exception types we want to retry. getattr with default () means the
    # isinstance check evaluates to False on any anthropic SDK version that
    # doesn't expose that exception name — safer than a hard import.
    _retryable = tuple(
        cls for cls in (
            getattr(anthropic, "RateLimitError", None),
            getattr(anthropic, "APIConnectionError", None),
            getattr(anthropic, "APITimeoutError", None),
            getattr(anthropic, "InternalServerError", None),
        ) if cls is not None
    )
    _retryable_substrings = ("429", "503", "504", "timeout", "connection")

    def _run(system_payload) -> str:
        create_kwargs: dict = {
            "model": model,
            "max_tokens": max_tokens,     # 默认 2000 (essence / curate 一直是这个); 外部帖遮挡词一次列好几篇, 给 8000 (D-140)
            "messages": [{"role": "user", "content": prompt}],
        }
        if images:
            create_kwargs["messages"] = [{"role": "user", "content": [
                *({"type": "image", "source": {"type": "base64", "media_type": mt, "data": b64}} for mt, b64 in images),
                {"type": "text", "text": prompt}]}]
        if system_payload is not None:
            create_kwargs["system"] = system_payload
        for attempt in range(max_attempts):
            try:
                msg = _create(create_kwargs)
                _record_usage(msg)
                if meta is not None:
                    meta["stop_reason"] = getattr(msg, "stop_reason", None)
                    _u = getattr(msg, "usage", None)
                    if _u is not None:
                        meta["usage"] = {k: int(getattr(_u, a, 0) or 0) for k, a in (
                            ("input", "input_tokens"), ("cache_write", "cache_creation_input_tokens"),
                            ("cache_read", "cache_read_input_tokens"), ("output", "output_tokens"))}
                if reply is not None:
                    _u = getattr(msg, "usage", None)
                    reply["model"] = getattr(msg, "model", None)
                    reply["id"] = getattr(msg, "id", None)
                    reply["usage_fields"] = () if _u is None else tuple(k for k, a in (
                        ("input", "input_tokens"), ("cache_write", "cache_creation_input_tokens"),
                        ("cache_read", "cache_read_input_tokens"), ("output", "output_tokens"))
                        if getattr(_u, a, None) is not None)
                # Concatenate text blocks. Mode A responses are JSON, never tool calls.
                parts = [b.text for b in msg.content if getattr(b, "type", None) == "text"]
                return "".join(parts)
            except Exception as exc:
                is_retryable = (
                    (_retryable and isinstance(exc, _retryable))
                    or any(s in str(exc).lower() for s in _retryable_substrings)
                )
                if not is_retryable or attempt == max_attempts - 1:
                    raise
                wait = 2 ** (attempt + 1)
                logger.warning(
                    "call_claude attempt %d/%d failed (%s); retrying after %ds",
                    attempt + 1, max_attempts, type(exc).__name__, wait,
                )
                time.sleep(wait)
        raise RuntimeError("call_claude exhausted retries without raising")

    if not cached_system:
        return _run(None)  # 老行为:无 system 块(curate / sub_direction / comment_threading)
    if not prompt_cache_enabled():
        return _run(cached_system)  # D-113: 默认纯字符串 system, 不打缓存标记(见 prompt_cache_enabled)

    # 稳定大块进 system + cache_control(prompt caching, 同 librarian build_system_blocks)。
    cached_block = [{
        "type": "text",
        "text": cached_system,
        "cache_control": {"type": "ephemeral"},
    }]
    try:
        return _run(cached_block)
    except Exception as exc:
        # cache_control 降级(同 librarian/clients.py call_anthropic): 很多中转站/转卖通道
        # 【不支持 Anthropic prompt caching】, 透传 cache_control 会 400/被通道吞 —— 去掉缓存块、
        # 用纯 system 再试一次。只损失缓存省钱, 不改内容/结果;真错误(余额/鉴权/模型不存在)纯
        # system 也会同样失败 → 仍抛出, 不被本降级掩盖。这避免"加了缓存反把能跑的网关跑挂"。
        PROMPT_CACHE_FALLBACKS["count"] += 1
        PROMPT_CACHE_FALLBACKS["last_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
        logger.warning(
            "essence 带 cache_control 的调用失败, 去掉缓存块用纯 system 重试一次"
            "(疑似该中转站通道不支持 prompt caching;只损失缓存、不影响标注; 本跑累计 %d 次)",
            PROMPT_CACHE_FALLBACKS["count"],
        )
        return _run(cached_system)  # 纯字符串 system(无 cache_control)


def parse_claude_json(text: str) -> Optional[dict]:
    """Strip stray markdown fences and parse JSON. Returns None on failure."""
    t = text.strip()
    if t.startswith("```"):
        # Strip leading fence (```json or ```)
        t = t.split("\n", 1)[1] if "\n" in t else ""
        if t.endswith("```"):
            t = t.rsplit("```", 1)[0]
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        return None


# ─────────────────────────────────────────────────────────────────────────
# Database I/O
# ─────────────────────────────────────────────────────────────────────────

NOTE_SELECT = ("note_id, project_id, title, body, raw_content, hashtags, "
               "intent, target_blue_keywords, raw_extra, "
               "projects(brand, product, category)")
STALE_IDS_CHUNK = 150     # .in_ 走 URL (同 curate 的 NOTE_IDS_CHUNK)


_ANNOTATOR_COLS = ("essence_vocab_version", "essence_annotated_by", "essence_annotation_mode")
_FROZEN_WARNED = [False]


def gate3_relabel_spec() -> Optional[tuple[str, dict]]:
    """闸三冻结的 essence 标注器和冻结日 (gate3_score 的冻结文件, 读的时候校验 digest), 只在这一轮用的标注器【就是】它时回
    (冻结日, 冻结的标注器); 不是 → None: 拿别的模型重标也对不上, 每晚白花钱、永远标不完。读不了冻结文件 → None
    (只是不加「标注器对不上」这一路, 不挡别的标注), warning 一个进程只打一次。"""
    try:
        from gate3_score import load_scorer
        sc = load_scorer()
        fa, freeze = dict(sc["frozen_annotator"]), str(sc["freeze_publish_time"])
    except Exception as exc:                                    # noqa: BLE001 — 冻结文件坏了是闸三那一步的事, 这里只是不加这一路
        if not _FROZEN_WARNED[0]:
            _FROZEN_WARNED[0] = True
            # 打到 stderr、不走 logger (logger 写 stdout): count_unannotated_essence 也走这里, 它的 stdout 只许一个整数
            # (daily-sync 拿它和 "0" 比、backfill-essence 拿它比大小); 同 _common.notes_content_sha_supported。
            print(f"⚠️ 读不了闸三的冻结文件 ({type(exc).__name__}), 这一轮不重标「冻结后标注器对不上」的篇 (D-207)",
                  file=sys.stderr, flush=True)
        return None
    mine = {"essence_vocab_version": VOCAB_VERSION, "essence_annotated_by": essence_model(),
            "essence_annotation_mode": ANNOTATION_MODE}
    if any(mine[k] != fa.get(k) for k in _ANNOTATOR_COLS):
        return None
    return freeze, fa


def needs_gate3_relabel(row: dict, spec: Optional[tuple[str, dict]]) -> bool:
    """纯函数: 冻结日之后发布、标注器不是冻结的那一个 = 闸三的 annotator_mismatch (gate3_score.annotator_ok 同一口径)。
    12-09: 运营重发是在原行换链接、换发布时间 (owner: 换了时间就当新的一篇), 九月用旧模型标的老帖被挪到冻结日之后,
    闸三每晚红。当新帖看就该用冻结的标注器重标 (D-207)。"""
    if spec is None:
        return False
    freeze, fa = spec
    return (str(row.get("publish_time") or "") >= freeze
            and any(row.get(k) != fa.get(k) for k in _ANNOTATOR_COLS))


GATE3_RELABEL, CONTENT_CHANGED = "gate3", "content"


def fetch_stale_essence_ids(sb, project_id: str) -> list[str]:
    """标过 essence、但要重标的篇 (note_id 升序), 两种见 stale_essence_reasons。"""
    return sorted(stale_essence_reasons(sb, project_id))


def stale_essence_reasons(sb, project_id: str) -> dict[str, str]:
    """标过 essence、但要重标的篇 → 为什么 (GATE3_RELABEL / CONTENT_CHANGED; 两种都中算 GATE3_RELABEL), 两种:
    ① 标的时候那份正文和现在不是一份: essence_content_sha IS DISTINCT FROM content_sha (D-137)。PostgREST 不能拿两列互相比,
       所以取 (note_id, 两个指纹) 回来在这边比 —— 一个项目千级行、两列 32 位短串, 几页就完。两列还没建 (v1_23 没跑) → 不查这一种。
    ② 闸三冻结日之后发布、标注器不是冻结的那一个 (needs_gate3_relabel; 只在这一轮用的就是冻结的标注器时查, 见 gate3_relabel_spec)。
       重标写回的就是冻结的标注器, 下一轮不再选中 (收敛)。
    两种都查不了 → 空, 调用方照今天的行为走。"""
    sha_ok = notes_content_sha_supported(sb)
    spec = gate3_relabel_spec()
    if not sha_ok and spec is None:
        return {}
    cols = ["note_id"] + (["content_sha", "essence_content_sha"] if sha_ok else []) \
        + (["publish_time", *_ANNOTATOR_COLS] if spec is not None else [])
    rows = fetch_all_pages(
        sb.schema("truth_vault").table("notes")
        .select(", ".join(cols))
        .eq("project_id", project_id)
        .not_.is_("essence_annotated_at", None),
        order_by="note_id")
    out: dict[str, str] = {}
    for r in rows:
        if needs_gate3_relabel(r, spec):
            out[r["note_id"]] = GATE3_RELABEL
        elif sha_ok and r.get("essence_content_sha") != r.get("content_sha"):
            out[r["note_id"]] = CONTENT_CHANGED
    return out


def fetch_unannotated_notes(sb, project_id: str, reannotate: bool,
                            only_missing_subtype: bool = False, mapping: Optional[dict] = None,
                            include_stale: bool = True) -> list[dict]:
    """默认: 还没标 essence 的。--reannotate: 全部 (不收敛: 每轮 --limit 都从 note_id 最小的开始重做)。
    --only-missing-subtype (审计 C-03): 已标 essence、但 direction_subtype 空、且飞书给了方向原文
    (raw_extra._direction_raw 非空) 的 —— NUC 10-08 实查 206 篇。以前只有 --reannotate 全重做能补,
    从没跑过。这条路收敛: 标上 direction_subtype 之后下一轮就不再选中; 子方向持续判不出的那几篇
    每轮还会被选到, 由 backfill-essence 的"两轮 remaining 没下降就停"兜住。
    ⚠️ 给了 mapping 就再筛一道: 只留方向在 direction_decomposition 里**定义了 sub_directions** 的篇
    (codex review on #169, P1)。单方向配置 (NUC 的 糖尿病相关 / 抗癌放化疗相关) 本来就没有子方向可判,
    get_sub_directions_for_note 回 None、direction_subtype 永远空 —— 不筛的话这些篇每轮都被重标、
    remaining 永远不到 0、backfill 最后判失败。count_unannotated_essence 走同一个函数, 两边判据一致。
    默认路径 (外部审计 11-02 F02, D-137): 没标过的之后再接上「正文改过、essence 过期」的和「闸三冻结后、标注器对不上」的
    (fetch_stale_essence_ids, D-207), 没标过的
    排前面 —— 调用方的 --limit 截断时先标没标过的。include_stale=False 只要没标过的。两列在库里时, 所有路径都把
    content_sha 一起取回来, 写回时记成 essence_content_sha (这一轮 LLM 看到的就是这份正文)。"""
    sha_ok = notes_content_sha_supported(sb)
    cols = NOTE_SELECT + (", content_sha" if sha_ok else "")
    q = (
        sb.schema("truth_vault")
        .table("notes")
        .select(cols)
        .eq("project_id", project_id)
    )
    if only_missing_subtype:
        q = (q.not_.is_("essence_annotated_at", None)
              .is_("direction_subtype", None)
              .not_.is_("raw_extra->_direction_raw", None))
    elif not reannotate:
        q = q.is_("essence_annotated_at", None)
    notes = fetch_all_pages(q, order_by="note_id")
    if only_missing_subtype and mapping is not None:
        notes = [n for n in notes if get_sub_directions_for_note(mapping, n) is not None]
    if include_stale and not reannotate and not only_missing_subtype:      # 两列不在时 fetch_stale_essence_ids 只查 ②
        seen = {n["note_id"] for n in notes}
        why = stale_essence_reasons(sb, project_id)
        stale_ids = [i for i in sorted(why) if i not in seen]
        stale: list[dict] = []
        for i in range(0, len(stale_ids), STALE_IDS_CHUNK):
            stale += (sb.schema("truth_vault").table("notes").select(cols)
                      .in_("note_id", stale_ids[i:i + STALE_IDS_CHUNK]).execute()).data or []
        # _essence_stale = 为什么要重标, 只给日志数数用 (main 截完预算就 pop), 不进 prompt (build_mode_a_prompt 只读固定几个键)。
        # 闸三要重标的排在正文改过的前面 (再按 note_id): 闸三红会拖红夜跑, 正文改过的晚一晚不要紧; 预算截断时先标它们。
        notes += sorted((dict(n, _essence_stale=why[n["note_id"]]) for n in stale),
                        key=lambda n: (n["_essence_stale"] != GATE3_RELABEL, n["note_id"]))
    return notes


def subtype_backfill_candidates(sb, project_id: str, mapping: dict) -> list[dict]:
    """--only-missing-subtype 到底会碰哪些篇: 抽取和 count_unannotated_essence 都调这一个, 判据只有一处。"""
    return fetch_unannotated_notes(sb, project_id, True, only_missing_subtype=True, mapping=mapping)


def write_essence_back(
    sb,
    note_id: str,
    model: str,
    parsed: dict,
    sub_dir_result: Optional[tuple[str, list[dict]]],
    dry_run: bool,
    content_sha: Optional[str] = None,
) -> None:
    """Write essence + (optional) sub_direction fields back to the note.

    If sub_dir_result is (chosen_name, sub_dirs_list), the chosen config's
    content_format / target_audience / user_pain_point / product_focus get
    lifted in alongside direction_subtype. Sub-direction's content_format
    overrides essence's content_format (the sub_direction config is more
    specific / project-aware).

    content_sha: 取数时这一行的 notes.content_sha (LLM 这一轮看到的那份正文), 写成 essence_content_sha (D-137)。
    None (两列还没建 / 调用方没取) → 不写这一列, 和以前一样。
    """
    e = parsed["essence"]
    a = parsed.get("audience") or {}
    # 一个时刻两处用: audience_inferred_at 和 essence_annotated_at 必须一字不差 (批 4 ⑩c, D-169 ⑦; verify #117 按这个查,
    # v1_40 回填存量也是拿 essence_annotated_at 填)。人群画像是空的 ({}) → audience_inferred_at 写 NULL:
    # 「盖了戳 ⇔ 有非空的推断人群」, 重标成空的也把旧戳清掉。守卫: check_audience_actual.py §5。
    now = _iso_now()
    update = {
        "emotional_lever": e["emotional_lever"],
        "emotional_valence": e["emotional_valence"],
        "emotional_intensity": e["emotional_intensity"],
        "human_truth_archetype": e["human_truth_archetype"],
        "trend_dependencies": e["trend_dependencies"],
        "content_format": e["content_format"],
        "inferred_audience_profile": a,
        "audience_inferred_at": now if a else None,
        "essence_annotated_by": model,
        "essence_annotated_at": now,
        "essence_vocab_version": VOCAB_VERSION,
        "essence_annotation_mode": ANNOTATION_MODE,
    }
    if content_sha is not None:
        update["essence_content_sha"] = content_sha
    if sub_dir_result is not None:
        chosen_name, sub_dirs = sub_dir_result
        apply_sub_direction_to_update(update, sub_dirs, chosen_name)

    # Defensive payload-size cap. validate_essence() only checks closed-set
    # vocab membership; the free-form `inferred_audience_profile` JSON could
    # be returned by the LLM at unbounded size (especially under output
    # truncation edge cases). 100KB is generous (typical payload < 2KB) and
    # well below Postgres TOAST thresholds; anything beyond is almost
    # certainly a runaway response and would index-bloat downstream JSONB
    # scans. Surface as a hard error rather than write — the failed_queue
    # path is the right place to triage this.
    _MAX_PAYLOAD_BYTES = 100_000
    payload_bytes = len(json.dumps(update, ensure_ascii=False).encode("utf-8"))
    if payload_bytes > _MAX_PAYLOAD_BYTES:
        raise RuntimeError(
            f"essence payload for note {note_id} is {payload_bytes} bytes "
            f"(> {_MAX_PAYLOAD_BYTES} cap). Likely a runaway LLM response; "
            "review inferred_audience_profile size and either tighten the "
            "prompt or raise the cap if legitimately needed."
        )

    if dry_run:
        preview_keys = ("emotional_lever", "content_format",
                        "direction_subtype", "target_audience")
        logger.info("[dry-run] would update note %s with %s", note_id,
                    {k: v for k, v in update.items() if k in preview_keys})
        return
    (
        sb.schema("truth_vault")
        .table("notes")
        .update(update)
        .eq("note_id", note_id)
        .execute()
    )


# ─────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────

def _annotate_with_retry(prompt: str, model: str, cached_system: str | None = None
                         ) -> tuple[Optional[dict], list[str], str, bool]:
    """Run Mode A once; if validation fails, retry once with a correction
    prompt. Returns (parsed_or_None, last_errors, last_raw_response, used_retry).

    used_retry is True iff the function had to make a second API call (either
    because the first response failed JSON parse or vocab validation). The
    caller uses it to distinguish first-shot wins from second-shot wins in
    stats, which surfaces "is the prompt getting worse over time" trends.

    Failures that propagate as exceptions (API error, JSON parse error on
    the retry, retry validation still fails) all return parsed=None with
    a populated errors list; the caller logs to failed_queue.
    """
    def _call(p: str) -> str:
        # 仅在 cached_system 非空时传该 kwarg —— CI 把 call_claude monkeypatch 成 2 参
        # lambda(p, m), 传 kwarg 会 TypeError;essence 真跑 cached_system 非空 → 走带缓存路径。
        return (call_claude(p, model, cached_system=cached_system)
                if cached_system is not None else call_claude(p, model))

    try:
        raw = _call(prompt)
    except Exception as exc:
        return None, [f"api_error: {exc!r}"], "", False

    parsed = parse_claude_json(raw)
    if parsed is None:
        # Retry with explicit "your output was not valid JSON" hint.
        retry_prompt = build_retry_prompt(
            prompt, raw, ["上一次回复不是合法 JSON / 含 markdown 包装"]
        )
        try:
            raw2 = _call(retry_prompt)
        except Exception as exc:
            return None, [f"retry_api_error: {exc!r}"], raw, True
        parsed2 = parse_claude_json(raw2)
        if parsed2 is None:
            return None, ["json_parse_failed_after_retry"], raw2, True
        errors2 = validate_essence(parsed2)
        if errors2:
            return None, errors2, raw2, True
        return parsed2, [], raw2, True

    errors = validate_essence(parsed)
    if not errors:
        return parsed, [], raw, False

    # Validation failed on first attempt — retry with correction prompt
    retry_prompt = build_retry_prompt(prompt, raw, errors)
    try:
        raw2 = _call(retry_prompt)
    except Exception as exc:
        return None, [f"retry_api_error: {exc!r}"], raw, True
    parsed2 = parse_claude_json(raw2)
    if parsed2 is None:
        return None, ["retry_json_parse_failed"], raw2, True
    errors2 = validate_essence(parsed2)
    if errors2:
        return None, errors2, raw2, True
    return parsed2, [], raw2, True


def _classify_api_failure(errors: list) -> Optional[str]:
    """_annotate_with_retry 失败时的 errors → "systemic"(api 挂了) / "gateway_filtered"(api 挂的
    全是中转站敏感词拦截, D-125: 这一篇的内容问题, 按单篇计) / None(纯校验类)。"""
    api_errs = [e for e in errors if str(e).startswith(("api_error", "retry_api_error"))]
    if not api_errs:
        return None
    return "gateway_filtered" if all(is_gateway_filtered(e) for e in api_errs) else "systemic"


def _exit_code_for_stats(stats: dict) -> int:
    """essence pass 退出码(对齐 curate #56「仅全军覆没才判失败」)。

    判红 = ① hygiene_failed(任意一条)或 ② systemic_failed>0 且 ok==0。
    - hygiene_failed(build_mode_a_prompt 卫生断言 = label-leakage / project context
      漂移, D-017/D-028 头号不变量, 系统性 bug)→ 任意一条都判失败。
    - systemic_failed = 【非内容校验类】失败: api_error/连通(余额/限流/鉴权/中转站连不上)
      + write_rejected(payload 超限 / 写入端结构·schema 拒绝)+ 其它未归类。若【无任何成功】
      (ok==0)→ 判失败。这既保留 #56 抓"全军覆没(余额耗尽等)"的本意, 又覆盖写入端/schema 持续
      回归(否则所有笔记都被 write_essence_back 拒绝时会每晚静默绿过、一条不标; codex PR#100 review)。
    - 仅【纯校验类】失败(坏 JSON / 越界词表 = 单条 LLM 内容抽风)是【幂等】的(下轮续标), 即便
      ok==0 也【不判失败】—— 否则近乎标完的项目只剩 1 条卡壳笔记(批 ok=0)被误判"全军覆没"每晚
      拖红(#55 实测 HXZ_QD/TXQ 各剩 1 条)。【只】豁免它, 其余一律计 systemic(fail-safe)。
    - 中转站敏感词拦截(gateway_filtered, D-125)= 这一篇的内容被中转站拦, 和纯校验类一样按单篇算、
      幂等续标, 不计 systemic。但一轮里 ≥3 篇被拦且一篇没成 → 先拿无害假笔记探一次(_gateway_canary):
      探针也过不去 = 中转站整体开了/收紧了拦截 → 判红; 探针过了 = 是这几篇各自的内容(被拦的篇夜夜回来,
      一个项目攒到 3 篇、又赶上没有新篇的晚上就会凑成这种轮次)→ 不判红。没探(gateway_canary_ok 缺省)按红。
    - 纯校验类整批零产出(外部评审 11-04 F06): 一轮里 ≥3 篇校验类失败(validation_failed)且一篇没成 → 同样先拿
      无害假笔记探一次(_validation_canary), 但要它的回复【解析 + 词表校验都过】: 过不了 = 中转站回空 / 回散文 /
      模型换了词表, 整批都会这样 → 判红; 过了 = 这几篇各自卡壳 → 不判红。只剩 1~2 篇卡壳的照旧不红(#55、D-100)。
    - 其余(含 no-op 空跑)→ 0。
    """
    if stats.get("hygiene_failed"):
        return 1
    if stats.get("systemic_failed", 0) > 0 and stats.get("ok", 0) == 0:
        return 1
    if (stats.get("gateway_filtered", 0) >= 3 and stats.get("ok", 0) == 0
            and not stats.get("gateway_canary_ok")):
        return 1
    if (stats.get("validation_failed", 0) >= 3 and stats.get("ok", 0) == 0
            and not stats.get("validation_canary_ok")):
        return 1
    return 0


_CANARY_TEXT = ("周末带娃去哪儿", "上周六早上九点去了公园，孩子玩得很开心，回家路上就睡着了。")


def _canary_note(note_like: dict) -> dict:
    """探针用的假笔记: 项目上下文照旧 (意图 / 蓝词 / 方向), 标题正文换成无害的, 原笔记的字一个都不带。"""
    title, body = _CANARY_TEXT
    return {"note_id": "canary", "title": title, "body": body,
            "raw_content": f"【标题】{title}\n【正文】{body}", "hashtags": [],
            "intent": note_like.get("intent"),
            "target_blue_keywords": note_like.get("target_blue_keywords") or [],
            "raw_extra": {"_direction_raw": (note_like.get("raw_extra") or {}).get("_direction_raw")}}


def _gateway_canary(model: str, project_info: dict, note_like: dict) -> bool:
    """一轮里 ≥3 篇被中转站拦、一篇没成时探一次: 项目上下文照旧 (品牌 / 蓝词 / 意图 / 方向), 正文换成无害的
    假笔记, 走同一条 call_claude 路径。过了 = 中转站没有整体拦, 是那几篇各自的内容; 被拦 / 挂了 = 整体问题。
    只看调用通不通, 不看回复对不对。"""
    fake = _canary_note(note_like)
    try:
        system_prompt, user_prompt = build_mode_a_prompt(project_info, fake)
        call_claude(user_prompt, model, cached_system=system_prompt)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error("gateway canary failed: %r", exc)
        return False


def _validation_canary(model: str, project_info: dict, note_like: dict) -> bool:
    """一轮里 ≥3 篇校验类失败、一篇没成时探一次 (外部评审 11-04 F06): 同一张无害假笔记, 走和正式标注一样的
    _annotate_with_retry (含一次纠错重试), 回复要解析得出来、词表校验也要过才算过。过了 = 那几篇各自卡壳;
    过不了 (空回复 / 散文 / 词表外 / 调用挂了) = 整批输出出了问题。"""
    try:
        system_prompt, user_prompt = build_mode_a_prompt(project_info, _canary_note(note_like))
        parsed, errors, _raw, _retry = _annotate_with_retry(user_prompt, model, cached_system=system_prompt)
    except Exception as exc:  # noqa: BLE001
        logger.error("validation canary failed: %r", exc)
        return False
    if parsed is None:
        logger.error("validation canary failed: %s", errors[:3])
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project_id", help="e.g. NUC_phase1")
    parser.add_argument("--dry-run", action="store_true",
                        help="Render prompts and skip LLM + DB writes")
    parser.add_argument("--limit", type=int, default=0,
                        help="Process at most N rows")
    parser.add_argument("--reannotate", action="store_true",
                        help="Re-annotate rows that already have essence_annotated_at")
    parser.add_argument("--only-missing-subtype", action="store_true",
                        help="只重标「已标 essence 但 direction_subtype 空且飞书给了方向原文」的篇 (审计 C-03); 收敛, 可多轮")
    parser.add_argument("--qps", type=float, default=2.0,
                        help="Rate limit (default 2 req/sec, Anthropic free tier safe)")
    # 夜跑分两趟、给时限 (11-03): D-137 之后 OKMAN 那批真改过正文的旧篇 (268) 要几晚才消完, 项目按字母序一个接一个跑,
    # 中转站慢的那一小时 (11-03 09:40–10:42 约 96 秒一篇) 一来, 排在后面的项目 (TUGE / XIWU) 当晚的新篇就会被时限挤掉。
    # daily-sync 先给所有项目跑 new (没标过的), 再跑 stale (闸三要重标的 + 正文改过、essence 过期的), 每一篇开标前看一眼时限。
    parser.add_argument("--pass", dest="pass_", choices=("all", "new", "stale"), default="all",
                        help="all (默认: 没标过的在前、要重标的在后) / new (只标没标过的) / stale (只重标: 闸三冻结后标注器"
                             "对不上的在前、正文改过的在后, D-207 / D-137); "
                             "只用于默认路径, 不能和 --reannotate / --only-missing-subtype 一起用")
    parser.add_argument("--deadline-epoch", type=float, default=0.0,
                        help="到这个 Unix 时间就不再开标下一篇, 剩下的留到下一晚 (幂等续标); 0 = 不限")
    parser.add_argument("--failed-queue", default="failed_essence_queue.jsonl",
                        help="JSONL file for rows that failed after retry "
                             "(default: failed_essence_queue.jsonl in cwd). "
                             "Each line: {note_id, project_id, errors, raw_response, "
                             "attempted_at}. Re-run this script with this file as "
                             "input later to retry; for now operators review by hand.")
    args = parser.parse_args()
    if args.pass_ != "all" and (args.reannotate or args.only_missing_subtype):
        parser.error("--pass new / stale 只用于默认路径, 不能和 --reannotate / --only-missing-subtype 一起用")

    model = essence_model()
    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
        logger.error("ANTHROPIC_API_KEY must be set (or use --dry-run)")
        return 2

    mapping = load_mapping(args.project_id)  # loaded for direction_decomposition future use
    sb = get_supabase_client()
    notes = fetch_unannotated_notes(sb, args.project_id, args.reannotate or args.only_missing_subtype,
                                    only_missing_subtype=args.only_missing_subtype, mapping=mapping,
                                    include_stale=args.pass_ != "new")
    if args.pass_ == "stale":
        notes = [n for n in notes if n.get("_essence_stale")]
    if args.limit:
        notes = notes[: args.limit]
    why = [n.pop("_essence_stale", None) for n in notes]
    n_stale, n_gate3 = why.count(CONTENT_CHANGED), why.count(GATE3_RELABEL)
    logger.info("Found %d notes to annotate for project %s (model=%s, only_missing_subtype=%s, content_changed=%d, "
                "gate3_relabel=%d, pass=%s)",
                len(notes), args.project_id, model, args.only_missing_subtype, n_stale, n_gate3, args.pass_)

    failed_queue_path = Path(args.failed_queue).resolve()
    stats = {"ok": 0, "ok_after_retry": 0, "failed_after_retry": 0,
             "systemic_failed": 0, "gateway_filtered": 0, "validation_failed": 0,
             "hygiene_failed": 0,
             "sub_dir_ok": 0, "sub_dir_failed": 0, "sub_dir_not_applicable": 0}
    sleep_s = 1.0 / args.qps if args.qps > 0 else 0
    write_failed = 0   # 写回抛异常的篇数 (TV#301: 只跳这一篇、不重试); 只给收尾那句分开说, 不进 Done 行
    filtered_ctx: Optional[tuple[dict, dict]] = None   # D-125: 最后一篇被中转站拦的 (项目信息, 笔记), 探针借它的项目上下文
    invalid_ctx: Optional[tuple[dict, dict]] = None    # F06: 最后一篇校验类失败的, 同上
    for i, note in enumerate(notes):
        if args.deadline_epoch and time.time() >= args.deadline_epoch:
            stats["deferred"] = len(notes) - i
            logger.warning("到了时限: 还有 %d 篇没标, 留到下一晚 (幂等续标, 已标的不丢)", len(notes) - i)
            break
        # Inject project info one level up so prompt builder can read it
        project_info = note.pop("projects", {}) or {}
        try:
            system_prompt, user_prompt = build_mode_a_prompt(project_info, note)
        except AssertionError as exc:
            logger.error("Hygiene assertion failed on %s: %s", note["note_id"], exc)
            stats["hygiene_failed"] += 1
            _append_failed_queue(
                failed_queue_path, note, args.project_id,
                ["hygiene_failed: " + str(exc)], ""
            )
            continue

        if args.dry_run:
            logger.info("[dry-run] note %s prompt length: %d chars (system %d + user %d)",
                        note["note_id"], len(system_prompt) + len(user_prompt),
                        len(system_prompt), len(user_prompt))
            stats["ok"] += 1
            continue

        # Pass 1 · sub_direction (skipped when mapping has no
        # direction_decomposition with sub_directions for this note's
        # _direction_raw). Failure does NOT abort the note — essence still
        # runs; the row just lacks direction_subtype until next reannotate.
        sub_dir_info = get_sub_directions_for_note(mapping, note)
        sub_dir_result: Optional[tuple[str, list[dict]]] = None
        if sub_dir_info is None:
            stats["sub_dir_not_applicable"] += 1
        else:
            raw_direction, sub_dirs = sub_dir_info
            sub_dir_prompt = build_sub_direction_prompt(
                raw_direction, sub_dirs, note,
            )
            allowed = {sd["name"] for sd in sub_dirs}
            chosen, sub_errors = classify_sub_direction(
                sub_dir_prompt, model, allowed,
            )
            if chosen is None:
                stats["sub_dir_failed"] += 1
                logger.warning(
                    "sub_direction classification failed for %s: %s "
                    "(continuing with essence-only)",
                    note["note_id"], sub_errors,
                )
            else:
                sub_dir_result = (chosen, sub_dirs)
                stats["sub_dir_ok"] += 1
            time.sleep(sleep_s)  # respect QPS between back-to-back LLM calls

        # Pass 2 · essence (try once + retry-with-correction on failure)
        # essence 走 prompt caching:稳定的 system_prompt(词表/schema)作缓存块, 每条只发变动的
        # user_prompt(项目上下文+笔记)→ 同库连续标注命中大前缀缓存, 省 input token。
        parsed, errors, last_raw, used_retry = _annotate_with_retry(
            user_prompt, model, cached_system=system_prompt)
        if parsed is None:
            logger.warning("Failed after retry for %s: %s", note["note_id"], errors)
            stats["failed_after_retry"] += 1
            # 失败归类(见 _exit_code_for_stats):只豁免【纯校验类】(json_parse / 越界词表 =
            # 单条 LLM 内容抽风, 幂等);api_error/连通(余额/限流/鉴权/连不上)= 基础设施 → 计 systemic。
            # _annotate_with_retry 返回闭集(api_error/retry_api_error 或 json/vocab), 故"非 api 即校验类"。
            kind = _classify_api_failure(errors)
            if kind == "gateway_filtered":
                stats["gateway_filtered"] += 1
                filtered_ctx = (project_info, note)
                logger.warning("gateway_filtered %s: 中转站敏感词拦截, 本篇跳过, 下轮再试 (D-125)",
                               note["note_id"])
            elif kind == "systemic":
                stats["systemic_failed"] += 1
            else:
                stats["validation_failed"] += 1
                invalid_ctx = (project_info, note)
            _append_failed_queue(
                failed_queue_path, note, args.project_id, errors, last_raw
            )
            continue

        try:
            write_essence_back(sb, note["note_id"], model, parsed,
                                sub_dir_result, dry_run=False, content_sha=note.get("content_sha"))
        except Exception as exc:  # noqa: BLE001
            # write_essence_back raises RuntimeError on payload size cap / structural
            # post-validation failures, and APIError / network errors on transient
            # Supabase / Cloudflare 520/522 blips (S-14). Route to failed_queue instead
            # of crashing the loop so the rest of the batch still runs.
            # 公开日志 (daily-sync 直连跑, GITHUB_ACTIONS=true) 只打类名 + code: PostgREST 拒行时 details 是整行
            # (note_id、正文、证据), mask_secrets 盖不住。本地照旧打 note_id 和报错前 300 字 (check_public_log §9)。
            if public_log():
                logger.warning("write_essence_back failed: %s", brief_exc(exc))
            else:
                logger.warning("write_essence_back failed %s (%s): %s",
                               note["note_id"], type(exc).__name__, mask_secrets(str(exc))[:300])
            stats["failed_after_retry"] += 1
            write_failed += 1
            # 写入端拒绝 / 写库异常 = 非内容校验类 → 计 systemic:
            # 若所有笔记都因此失败(ok==0), 必须判红, 否则 schema/payload 持续回归或库故障
            # 会每晚静默绿过、一条不标(codex PR#100 review)。
            stats["systemic_failed"] += 1
            _append_failed_queue(
                failed_queue_path, note, args.project_id,
                [f"write_failed: {type(exc).__name__}"], last_raw,
            )
            continue
        stats["ok"] += 1
        if used_retry:
            stats["ok_after_retry"] += 1
        if i % 10 == 0:
            logger.info(
                "[%d/%d] %s ok=%d ok_after_retry=%d failed=%d "
                "sub_dir_ok=%d sub_dir_failed=%d",
                i + 1, len(notes), note["note_id"],
                stats["ok"], stats["ok_after_retry"],
                stats["failed_after_retry"],
                stats["sub_dir_ok"], stats["sub_dir_failed"],
            )
        time.sleep(sleep_s)

    stats["prompt_cache_fallbacks"] = PROMPT_CACHE_FALLBACKS["count"]   # 审计 C-02: 降级次数进 Done 行
    stats["prompt_cache"] = prompt_cache_summary()   # 2026-10-12: 实际缓存读写进 Done 行
    if relay_failover.mode() != relay_failover.MODE_PRIMARY_ONLY:   # D-148: 只在配了备用中转站时多这一项
        stats["relay"] = relay_failover.summary()
    logger.info("Done: %s", json.dumps(stats, ensure_ascii=False))
    if stats["failed_after_retry"] or stats["hygiene_failed"]:
        logger.info("Failed rows appended to %s — review then either fix the "
                    "underlying note + rerun, or feed the file back through "
                    "this script after correcting the prompt/vocab.",
                    failed_queue_path)
    # 返回码: 零星单条 essence 抽风(failed_after_retry, 幂等下轮续标)不该把整条 daily-sync
    # 拖红(NUC_1 首跑 45 条里 1 条抽风就让整 workflow 红 + 发邮件, 即此症)。只有全军覆没 /
    # hygiene 漂移才红。判定收敛到 _exit_code_for_stats(可单测)。
    if (stats["gateway_filtered"] >= 3 and stats["ok"] == 0 and not stats["systemic_failed"]
            and not stats["hygiene_failed"] and filtered_ctx is not None and not args.dry_run):
        stats["gateway_canary_ok"] = _gateway_canary(model, *filtered_ctx)
        if stats["gateway_canary_ok"]:
            logger.warning("gateway_filtered: %d 篇被中转站拦, 但无害探针能过 —— 是这几篇各自的内容问题, 不判红 (D-125)",
                           stats["gateway_filtered"])
    if (stats["validation_failed"] >= 3 and stats["ok"] == 0 and not stats["systemic_failed"]
            and not stats["hygiene_failed"] and invalid_ctx is not None and not args.dry_run):
        stats["validation_canary_ok"] = _validation_canary(model, *invalid_ctx)
        if stats["validation_canary_ok"]:
            logger.warning("essence: %d 篇校验类失败、一篇没成, 但无害探针能解析且过词表 —— 是这几篇各自卡壳, 不判红",
                           stats["validation_failed"])
    code = _exit_code_for_stats(stats)
    if code != 0:
        if stats["hygiene_failed"]:
            logger.error("essence 卫生断言失败 %d 条 —— prompt/project context 漂移"
                         "(label-leakage 风险), 需排查。", stats["hygiene_failed"])
        elif not stats["systemic_failed"]:
            # 哪个探针没过就报哪个原因; 两个都没过就两条都报 (两种失败可以同一轮出现)
            validation_red = stats["validation_failed"] >= 3 and not stats.get("validation_canary_ok")
            gateway_red = stats["gateway_filtered"] >= 3 and not stats.get("gateway_canary_ok")
            if validation_red:
                logger.error("essence 全部失败: 一篇没成, %d 篇是校验类失败(空回复 / 不是 JSON / 词表外), 无害探针也过不了 —— "
                             "像是中转站或模型的输出整体变了, 这一晚的调用白付了, 需排查 (外部评审 11-04 F06)。",
                             stats["validation_failed"])
            if gateway_red or not validation_red:
                logger.error("essence 全部失败, 其中 %d 篇被中转站敏感词拦截 —— 像是中转站整体开了/收紧了"
                             "拦截, 找中转站 (D-125)。", stats["gateway_filtered"])
        else:
            logger.error("essence 全部失败 (%d 条) —— 多半系统性(模型 env / 余额 / 限流), 需排查。",
                         stats["failed_after_retry"])
    elif stats["failed_after_retry"]:
        logger.warning("%s", _partial_failure_message(stats, write_failed))
    return code


def _partial_failure_message(stats: dict, write_failed: int) -> str:
    """收尾那句 (有失败、没判红): 按失败种类分开说, 只放计数和固定的字, 不放笔记内容。

    failed_after_retry = 校验类 (validation_failed) + 模型调用出错 (含中转站拦) + 写回失败, 三种各说各的:
    - 校验类: _annotate_with_retry 已带纠错提示重试过一次 (坏 JSON / 词表外)。
    - 模型调用出错: call_claude 里只对限流 / 超时 / 连不上 / 5xx 退避重试 (配了备用站另有切站, 缓存开着另有一次
      去掉缓存块的重跑), 所以不笼统说「重试过一次」。
    - 写回失败: write_essence_back 抛任何异常都只跳这一篇、不重试 (TV#301, S-14 ①), 不能说成「重试过」。
    开头「essence 有 N 条失败」别改: daily-sync / backfill-essence 按「有 [0-9]+ 条失败」grep 这一行进 job 日志。
    """
    total = stats.get("failed_after_retry", 0)
    validation = stats.get("validation_failed", 0)
    call_err = max(total - validation - write_failed, 0)
    parts = []
    if validation:
        parts.append(f"校验类 {validation} 条, 已带纠错提示重试一次")
    if call_err:
        parts.append(f"模型调用出错 {call_err} 条, 调用里只对限流 / 超时 / 连不上 / 5xx 退避重试")
    if write_failed:
        parts.append(f"写回失败 {write_failed} 条, 只跳这一篇、不重试")
    return (f"essence 有 {total} 条失败({'; '.join(parts)}), ok={stats.get('ok', 0)};"
            "失败行下轮 daily-sync 幂等续标, 不拖红本次。")


def _append_failed_queue(path: Path, note: dict, project_id: str,
                          errors: list[str], raw_response: str) -> None:
    """Append a single failed-row record to the JSONL queue.

    Designed so an operator can `grep` / `wc -l` / `jq` the file directly,
    and so a follow-up script can read it back to retry after fixing the
    prompt or vocab. We deliberately don't write to the DB here — a new
    table for failures is overkill at this scale; the JSONL is enough.

    Concurrent-write safety: when two annotate_essence processes run on
    the same project simultaneously (operator cron + manual rerun), a
    plain append could interleave bytes mid-line and corrupt the JSONL.
    fcntl.flock serializes writes through an OS file lock. Linux/macOS
    only; lazy import so module load doesn't fail on a Windows host.
    """
    record = {
        "note_id": note.get("note_id"),
        "project_id": project_id,
        "errors": errors,
        "raw_response": raw_response,
        "attempted_at": _iso_now(),
    }
    try:
        import fcntl  # noqa: WPS433 (POSIX-only; lazy import)
    except ImportError:
        fcntl = None  # type: ignore[assignment]
    with open(path, "a", encoding="utf-8") as f:
        if fcntl is not None:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        try:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        finally:
            if fcntl is not None:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


if __name__ == "__main__":
    install_public_excepthook()   # 公开日志里没接住的异常只打类名 + code (traceback 末行可能是带整行的报错正文)
    sys.exit(main())
