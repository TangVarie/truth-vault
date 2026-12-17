"""
curate_flywheel_lessons.py
═══════════════════════════════════════════════════════════════════════════

飞轮策展 pass (pull 建设 ②, D-038 / docs/14). 把已验证的真实爆款(爆/大爆/参考)
提炼成"经验卡"(hook_type / structure / why_it_worked / transferable_tactic),
写入 truth_vault.flywheel_lesson_annotations, 供 LLM 馆员按 brief 借阅。

候选来自 truth_vault.v_flywheel_lesson_cards (schema: notes_v1_4_flywheel_lesson_cards.sql)
里 is_curated=false 的行 —— 即合格、尚未策展的爆款。

⚠️ 与 annotate_essence_pass 的区别: essence 是 performance-BLIND (D-028); 本 pass 恰恰
   performance-AWARE —— 只处理已知爆款, 任务是解释"为什么爆"(posthoc success_pattern)。
   故 prompt 单独在 prompts/flywheel_curator.md, 不能并进 essence_annotator.md(会破坏
   D-028 盲标隔离)。

复用 annotate_essence_pass 的 call_claude / parse_claude_json (带重试的 Anthropic 调用 +
JSON 解析)。未来若再加第三个 LLM pass, 可把这两个 helper 提到 _common。

Usage:
    python curate_flywheel_lessons.py --dry-run --limit 5     # 渲染 prompt, 不调 LLM/不写库
    python curate_flywheel_lessons.py --limit 20              # 真跑 (夜跑模式: 先没策展过的, 预算有剩再重策展 essence 比卡新的, D-137)
    python curate_flywheel_lessons.py --project P --limit 5 --daily-pass new     # daily-sync 第一遍: 只策展没策展过的
    python curate_flywheel_lessons.py --project P --limit 5 --daily-pass stale   # 第二遍: 只重策展 essence 比卡新的
    python curate_flywheel_lessons.py --project WTG_phase1     # 只策展某项目
    python curate_flywheel_lessons.py --recurate              # 重策展(覆盖已有卡)
    python curate_flywheel_lessons.py --note-ids NUC_phase1_recA,NUC_phase1_recB --dry-run
                                                              # 只重策展这几张 (逗号分隔或文件路径, D-122 / D-123)

Environment:
    SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY
    ANTHROPIC_API_KEY          (--dry-run 时不需要)
    FLYWHEEL_CURATOR_MODEL     (default: claude-sonnet-5-5)

前置: schemas/notes_v1_4_flywheel_lesson_cards.sql 必须已应用到目标库, 否则
      v_flywheel_lesson_cards / flywheel_lesson_annotations 不存在。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from _common import (fetch_all_pages, fetch_vanished_note_ids, get_supabase_client, notes_content_sha_supported,
                     setup_logger, _iso_now)
# 复用 essence pass 的带重试 Anthropic 调用 + JSON 解析, 避免重复实现那套 retry。
# (导入 annotate_essence_pass 仅触发其 def/常量定义, main 有 __name__ guard, 无副作用。)
from annotate_essence_pass import call_claude, parse_claude_json


logger = setup_logger("curate_flywheel_lessons")

CURATOR_VERSION = "flywheel_curator_v1"
REQUIRED_FIELDS = ("hook_type", "structure", "why_it_worked", "transferable_tactic")

# 运行时模板 — 应与 prompts/flywheel_curator.md 保持一致 (改其一时同步另一个)。
CURATOR_PROMPT_TEMPLATE = """你是帆谷内容飞轮的"经验策展员"。下面这条小红书笔记是运营确认【值得借鉴】的真实笔记(等级见下: 爆/大爆 = 验证过的爆款; 参考 = 值得学的好内容)。
你的任务: 提炼出可【迁移】到别的选题/产品的写作经验, 输出严格 JSON。

═══════════════════════════════════════════════
已知上下文 (运营已确认值得借鉴; 你要解释它【为什么有效 / 值得学】)
═══════════════════════════════════════════════
- 等级: {tier}
- 品牌 / 品类: {brand} / {category}
- 情绪杠杆 (已标): {emotional_lever}
- 目标人群 (已标): {target_audience}
- 指标可信度: {evidence_note}

═══════════════════════════════════════════════
笔记内容
═══════════════════════════════════════════════
{raw_excerpt}

═══════════════════════════════════════════════
输出 (严格 JSON, 无 markdown 包装, 4 个 key 都必填非空)
═══════════════════════════════════════════════
{{
  "hook_type": "钩子类型(短语,便于按类型检索): 痛点共鸣/反差/福利/悬念/身份认同/场景代入/信息差…",
  "structure": "结构骨架(1-2句): 开场怎么抓→正文怎么铺→转折→CTA→评论区怎么设计",
  "why_it_worked": "为什么有效/值得学(1-2句, 最核心且可迁移的原因, 不是复述内容)",
  "transferable_tactic": "可直接借走的具体手法(1句, 别的产品/选题也能套)"
}}

约束: 每个字段 1-2 句、简洁; why_it_worked / transferable_tactic 必须可迁移(写成别人也能借的经验)。
"""


def build_curator_prompt(card: dict) -> str:
    aud = card.get("target_audience")
    aud_str = ", ".join(aud) if isinstance(aud, list) else (aud or "未标")
    # TV-05: 把证据边界写进 prompt。synthetic=true 是【运营人工判定的假爆款】
    # (伪爆贴/刷量), 指标不可信 —— 它的写法仍可借鉴, 但"为什么有效"不能拿指标当论据。
    # 不传这一句, 策展模型会把刷出来的数字当成功证据去解释。
    #
    # ⚠️ false 的那一侧【不能】写成"指标为真实回收数据"(codex review P2)。这个 flag
    #    是三态被压成了两态:
    #      · true          = 运营明确判定为假;
    #      · 显式 false    = 看到了状态/流量状态源, 没有假数据字样;
    #      · 【压根没判过】= 入库时那两个源一个都不在场 → 不写这个键 → 视图的
    #        COALESCE(..., 'false') 把它也变成 false。
    #    生产实测(2026-09-17): 策展库 332 张卡里 189 张 data_quality_flags 整个为
    #    NULL, 占 57% —— 它们全都以 synthetic=false 的身份进来。也就是说旧文案对
    #    一多半的卡断言了一件我们根本没核过的事。
    #    退一步说, 就算显式 false 也只代表"没被标成假", 本系统从不逐条核验指标真伪。
    #    所以只说到 flag 真正能支持的程度为止。
    if card.get("synthetic"):
        evidence_note = (
            "⚠️ 本条指标【不可信】(运营判定为人工假数据)。写法可以借鉴, 但【不要】"
            "用曝光/互动数字论证它有效, 只从内容本身讲为什么值得学。"
        )
    elif (card.get("tier") or "") == "参考":
        # 参考不是靠数据进来的, 是运营人工挑的"值得参考" —— 更不能拿指标论证。
        evidence_note = (
            "本条是运营人工挑的「参考」, 不是靠数据达标进来的; 未被标记为人工假数据, "
            "但指标未经逐条核验。讲「为什么有效」请以内容本身为准, 别把数字当论据。"
        )
    else:
        evidence_note = (
            "未被标记为人工假数据; 但指标未经逐条核验, 也可能压根没做过真假判定。"
            "讲「为什么有效」时以内容本身为主, 别把具体数字当成论据。"
        )
    return CURATOR_PROMPT_TEMPLATE.format(
        evidence_note=evidence_note,
        tier=card.get("tier") or "?",
        brand=card.get("brand") or "(未填)",
        category=card.get("category") or "(未填)",
        emotional_lever=card.get("emotional_lever") or "未标",
        target_audience=aud_str,
        raw_excerpt=(card.get("raw_excerpt") or "").strip() or "(无正文)",
    )


def validate_lesson(data) -> list[str]:
    """轻校验: 4 个 key 都在且为非空字符串。策展字段是自由文本, 不查闭集词表。"""
    if not isinstance(data, dict):
        return ["response is not a JSON object"]
    errors = []
    for f in REQUIRED_FIELDS:
        v = data.get(f)
        if not isinstance(v, str) or not v.strip():
            errors.append(f"{f} missing or empty")
    return errors


def _ts(v) -> Optional[datetime]:
    """ISO 串 → naive UTC datetime (两列都是 TIMESTAMP WITHOUT TIME ZONE 的 UTC; 带偏移的也收)。"""
    if not v:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.astimezone(timezone.utc).replace(tzinfo=None) if d.tzinfo else d


def stale_cards(cards: list[dict], essence_at: dict[str, Optional[str]]) -> list[dict]:
    """已策展、但 essence 比卡新的 (notes.essence_annotated_at > curated_at) —— 这些卡的内容
    冻结在第一次策展, 后来 essence 重标过它们却不知道 (2026-10-08 审计 B-02: 164/306)。
    纯函数, 给 CI 守卫用。essence 时间缺失 / 认不出 / 卡没 curated_at → 不算陈旧 (不乱花钱)。"""
    out = []
    for c in cards:
        cur = _ts(c.get("curated_at"))
        ess = _ts(essence_at.get(c.get("source_note_id")))
        if cur is not None and ess is not None and ess > cur:
            out.append(c)
    return out


def fetch_essence_annotated_at(sb, note_ids: list[str]) -> dict[str, Optional[str]]:
    """notes.essence_annotated_at, 按 150 个一组 in_ 查 (视图没导出这一列; 加列要改视图 —— 这里
    客户端拼, 306 张卡两三个请求)。"""
    out: dict[str, Optional[str]] = {}
    ids = sorted(set(note_ids))
    for i in range(0, len(ids), 150):
        rows = (
            sb.schema("truth_vault").table("notes")
            .select("note_id, essence_annotated_at")
            .in_("note_id", ids[i:i + 150])
            .execute()
        ).data or []
        for r in rows:
            out[r["note_id"]] = r.get("essence_annotated_at")
    return out


NOTE_IDS_CHUNK = 150      # .in_ 走 URL (_common.fetch_all_pages 注释: 整个请求头 ~26 KB 撞线); 一个 note_id ~30 字节


def read_note_ids(spec: str) -> list[str]:
    """--note-ids 的值: 逗号分隔, 或一个文件路径 (一行一个或一行几个逗号分隔, # 开头的行跳过) ——
    和 annotate_feature_pass --note-ids 同一约定 (路径存在就当文件读)。保序去重。
    ⚠️ 判「是不是文件」要接住 OSError: 15 个 id 逗号连起来 ~400 字节, 超过文件名上限 255, Path.exists() 直接抛 ENAMETOOLONG。"""
    p = Path(spec)
    try:
        is_file = p.is_file()
    except OSError:
        is_file = False
    if is_file:
        lines = [ln for ln in p.read_text(encoding="utf-8").splitlines() if not ln.strip().startswith("#")]
        raw = ",".join(lines)
    else:
        raw = spec
    out: list[str] = []
    for x in raw.split(","):
        x = x.strip()
        if x and x not in out:
            out.append(x)
    return out


def fetch_uncurated_cards(sb, project_id, recurate: bool, stale_only: bool = False,
                          note_ids: Optional[list[str]] = None) -> list[dict]:
    """从策展库视图取合格爆款。默认只取 is_curated=false; --recurate 取全部;
    --recurate-stale 只取已策展且 essence 比卡新的 (见 stale_cards);
    --note-ids 只取这几张 (已策展、没策展都取, 不看 is_curated; D-122 修复计划第 5 条: NUC 15 张卡策展时人群被冲掉,
    essence_annotated_at 没变, --recurate-stale 永远挑不到它们)。飞书已删的照样跳过。

    按 rank_score 降序取 —— 去掉发布时间硬切后(PR#58 回归 D-001 穿越周期), 全历史都合格;
    若不排序, daily-sync 每轮 ≤15 的策展预算可能花在任意老行上, 让高 rank 的新卡长期
    is_curated=false、迟迟不上架(codex PR#58 review)。排序保证预算先策展最该上架的卡。"""
    def _view():
        return (
            sb.schema("truth_vault")
            .table("v_flywheel_lesson_cards")
            .select(
                "source_note_id, project_id, tier, brand, category, "
                "emotional_lever, target_audience, raw_excerpt, is_curated, rank_score, "
                # curated_at: --recurate-stale 要拿它和 notes.essence_annotated_at 比 (D-096)
                "curated_at, "
                # 2026-09-17 外部评测 TV-05: synthetic 此前没进 select, 策展模型因此
                # 看不见"这条的指标是不是运营判定的假数据"。馆员的 fetch_candidates 一直
                # 选了这一列, 只有策展这头漏了 —— 同一个证据边界必须两头一致。
                "synthetic"
            )
        )
    if note_ids is not None:
        # 按 id 取: 分块 in_, 合起来再按 rank_score 降序 (同默认路的排序, --limit 截断时先策展最该上架的)
        ids = list(dict.fromkeys(note_ids))
        cards = []
        for i in range(0, len(ids), NOTE_IDS_CHUNK):
            q = _view().in_("source_note_id", ids[i:i + NOTE_IDS_CHUNK])
            if project_id:
                q = q.eq("project_id", project_id)
            cards += fetch_all_pages(q.order("rank_score", desc=True), order_by="source_note_id")
        cards.sort(key=lambda c: (-(c.get("rank_score") or 0), c["source_note_id"]))
    else:
        q = _view()
        if project_id:
            q = q.eq("project_id", project_id)
        if stale_only:
            q = q.eq("is_curated", True)
        elif not recurate:
            q = q.eq("is_curated", False)
        # rank_score 含 recency 项、随时间连续重排, 不能当唯一分页键 ——
        # 它作主排序, source_note_id 作次级键把跨页顺序钉死。
        cards = fetch_all_pages(q.order("rank_score", desc=True),
                                order_by="source_note_id")
    # 飞书里已删的篇不再策展 / 重策展 (审计 B-21, D-103): 卡是从删前快照生成的, 之后没人维护。已有的卡不动。
    vanished = fetch_vanished_note_ids(sb, project_id)
    if vanished:
        before = len(cards)
        cards = [c for c in cards if c["source_note_id"] not in vanished]
        if before != len(cards):
            logger.info("跳过 %d 张飞书里已删 (v_notes_vanished) 的卡", before - len(cards))
    if stale_only:
        ess = fetch_essence_annotated_at(sb, [c["source_note_id"] for c in cards])
        cards = stale_cards(cards, ess)
    return cards


def fetch_daily_cards(sb, project_id, limit: int = 0, which: str = "both") -> list[dict]:
    """夜跑 (不带 --recurate / --recurate-stale / --note-ids) 取哪些卡: 先没策展过的 (is_curated=false, 和以前一样),
    预算还有剩再接上「essence 比卡新」的已策展卡 —— 就是 --recurate-stale 那一路 (stale_cards), 不另写判据。
    ``which``: "new" 只要没策展过的, "stale" 只要 essence 比卡新的, "both" 两样 (先新后旧)。daily-sync 分两遍跑 (先每个项目
    "new"、再拿剩下的预算每个项目 "stale"): 预算是全局共享、按项目字母序扣的, 一遍里先新后旧只在一个项目里成立, 排在前面
    的项目的重策展会抢掉后面项目的新卡 (复审 on 52f690e)。
    "stale" 那一路只在 v1_23 跑过 (notes_content_sha_supported) 之后才走: 没迁移之前夜跑策展和以前一模一样 (owner 11-02:
    代码先能在没迁移的库上照常跑), essence 比卡新的照旧靠手动的 recurate-lessons.yml。

    外部审计 11-02 F02 第一期 (D-137): 飞书里正文改了, essence 夜跑会按新正文重标 (essence_content_sha ≠ content_sha);
    重标之后 essence_annotated_at 比卡新, 这张卡就是按旧正文策展的。以前只有手动的 recurate-lessons.yml 才会去重策展
    它们, 书架上就一直挂着旧正文的卡 (11-02 生产: OKMAN 33 张, 10-21 有两次借阅把其中的卡给了写手)。
    没策展过的永远排前面; limit 给了且没策展过的已经占满, 就不去查 essence 时间 (省两三个请求)。两边去重, 同一张卡只出现一次。"""
    cards = fetch_uncurated_cards(sb, project_id, False) if which != "stale" else []
    if which == "new" or (limit and len(cards) >= limit) or not notes_content_sha_supported(sb):
        return cards
    seen = {c["source_note_id"] for c in cards}
    # _stale 只给日志数数用 (main 数完就 pop), 不进 prompt (build_curator_prompt 只读固定几个键); 拷一份, 不改取回来的行
    stale = [dict(c, _stale=True) for c in fetch_uncurated_cards(sb, project_id, True, stale_only=True)
             if c["source_note_id"] not in seen]
    return cards + stale


def write_lesson_back(sb, note_id: str, model: str, parsed: dict, dry_run: bool) -> None:
    row = {
        "note_id": note_id,
        "hook_type": parsed["hook_type"].strip(),
        "structure": parsed["structure"].strip(),
        "why_it_worked": parsed["why_it_worked"].strip(),
        "transferable_tactic": parsed["transferable_tactic"].strip(),
        "curated_by": model,
        "curator_version": CURATOR_VERSION,
        "curated_at": _iso_now(),
    }
    if dry_run:
        logger.info("[dry-run] would upsert lesson for %s: hook=%r", note_id, row["hook_type"])
        return
    (
        sb.schema("truth_vault")
        .table("flywheel_lesson_annotations")
        .upsert(row, on_conflict="note_id")
        .execute()
    )


def _warm_active_librarian_cache(sb) -> None:
    """D-232 W1: 策展收尾给近 30 天活跃映射项目预热空 delta 馆员缓存(规律臂 explore=False)。
    失败只记日志, 绝不把策展夜跑拖红。默认关 (D-235), 设 FLYWHEEL_WARM_ON_CURATE=1 才预热: 不带 --project 的重策展
    (recurate-lessons 最多 20 轮的循环、worker /curate) 每一轮都把 curated_at 置成现在, 整架的 library_version 跟着变,
    上一轮收尾付钱写进去的缓存行马上作废。定时预热只走 daily-sync 那一步 (D-233)。"""
    if (os.environ.get("FLYWHEEL_WARM_ON_CURATE") or "0").strip().lower() not in ("1", "true", "on", "yes"):
        return
    try:
        root = Path(__file__).resolve().parent.parent
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from librarian.core import warm_active_projects
        res = warm_active_projects(sb, days=30)
        logger.info("Warm active librarian cache: active=%s attempted=%s succeeded=%s skipped=%s cached=%s failed=%s "
                    "statuses=%s error=%s",
                    res.get("active_projects"), res.get("attempted"), res.get("succeeded"), res.get("skipped"),
                    res.get("cached"), res.get("failed"), res.get("statuses"), res.get("error"))
    except Exception as exc:  # noqa: BLE001 — 预热是增强项, 不能拖垮策展
        logger.warning("Warm active librarian cache skipped: %s", type(exc).__name__)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--project", help="只策展某项目 (如 WTG_phase1)")
    parser.add_argument("--dry-run", action="store_true",
                        help="渲染 prompt, 跳过 LLM + 写库")
    parser.add_argument("--limit", type=int, default=0, help="最多处理 N 条")
    parser.add_argument("--recurate", action="store_true",
                        help="重策展已有卡 (默认只处理 is_curated=false)")
    parser.add_argument("--recurate-stale", action="store_true",
                        help="只重策展 essence 比卡新的已有卡 (notes.essence_annotated_at > curated_at); "
                             "重策展后 curated_at 变新, 多轮 --limit 会自然收敛 (D-096)")
    parser.add_argument("--note-ids",
                        help="只重策展这几张卡 (source_note_id; 逗号分隔或文件路径, 一行一个)。已策展的也重来, "
                             "不和 --recurate / --recurate-stale 一起用; 有一个不在候选视图里 (不是合格爆款 / "
                             "项目对不上 / 飞书已删 / 拼错) 就一张都不跑 (D-122 修复计划第 5 条)")
    parser.add_argument("--daily-pass", choices=("new", "stale", "both"), default="both",
                        help="夜跑模式 (不带 --recurate / --recurate-stale / --note-ids) 取哪些卡: new 只要没策展过的, stale 只要 "
                             "essence 比卡新的 (v1_23 跑过才有), both 两样、先新后旧 (默认)。daily-sync 先每个项目 new、再每个项目 "
                             "stale, 新卡先占全局预算 (D-137)")
    parser.add_argument("--qps", type=float, default=2.0,
                        help="限速 (default 2 req/s)")
    args = parser.parse_args(argv)

    note_ids: Optional[list[str]] = None
    if args.note_ids is not None:
        if args.recurate or args.recurate_stale:
            logger.error("--note-ids 不和 --recurate / --recurate-stale 一起用 (按 id 选卡本身就是重策展这几张)")
            return 2
        note_ids = read_note_ids(args.note_ids)
        if not note_ids:
            logger.error("--note-ids 是空的: %r", args.note_ids)
            return 2

    if args.daily_pass != "both" and (args.recurate or args.recurate_stale or note_ids is not None):
        logger.error("--daily-pass 只给夜跑模式用, 不和 --recurate / --recurate-stale / --note-ids 一起用")
        return 2

    model = os.environ.get("FLYWHEEL_CURATOR_MODEL", "claude-sonnet-5-5")
    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY"):
        logger.error("ANTHROPIC_API_KEY must be set (or use --dry-run)")
        return 2

    sb = get_supabase_client()
    daily = not (args.recurate or args.recurate_stale or note_ids is not None)
    if daily:
        # 夜跑: 没策展过的在前, 预算有剩再重策展 essence 比卡新的 (D-137)
        cards = fetch_daily_cards(sb, args.project, args.limit, args.daily_pass)
    else:
        cards = fetch_uncurated_cards(sb, args.project, args.recurate or args.recurate_stale,
                                      stale_only=args.recurate_stale, note_ids=note_ids)
    if note_ids is not None:
        # 点名的卡少一张就一张都不跑: 静默跑一个子集, 日志看着像「点名的都重策展了」(和预算截断不静默同一个道理)。
        got = {c["source_note_id"] for c in cards}
        missing = [x for x in note_ids if x not in got]
        if missing:
            logger.error("--note-ids 里 %d/%d 个不在候选视图里 (不是合格爆款 / 项目对不上 / 飞书已删 / 拼错), "
                         "一张都不跑: %s", len(missing), len(note_ids), ", ".join(missing))
            return 2
    if args.limit and len(cards) > args.limit:
        if note_ids is not None:
            logger.warning("预算截断: --limit %d < 点名的 %d 张, 这一轮推迟 (按 rank_score 排在后面的): %s",
                           args.limit, len(cards), ", ".join(c["source_note_id"] for c in cards[args.limit:]))
        cards = cards[: args.limit]
    # dry_run 写进这一行 (小写 true / false, 和 workflow 输入同形): recurate-lessons.yml 从这里取「脚本实际是不是 dry-run」,
    # 不回显输入 —— 参数传丢了, ✅ 行也不会照样写 dry_run=true (D-123 复审)
    n_stale = sum(1 for c in cards if c.pop("_stale", False))
    # daily_stale = 夜跑模式里接在没策展过的后面、因为 essence 比卡新而重策展的张数 (D-137); dry_run 必须留在行尾
    # (check_curate_note_ids §3 / recurate-lessons.yml 从行尾取)
    logger.info("Found %d card(s) to curate (model=%s, recurate=%s, stale_only=%s, note_ids=%s, daily_stale=%d, "
                "dry_run=%s)",
                len(cards), model, args.recurate or args.recurate_stale or note_ids is not None,
                args.recurate_stale, "-" if note_ids is None else len(note_ids), n_stale, str(args.dry_run).lower())

    stats = {"ok": 0, "ok_after_retry": 0, "failed": 0}
    failed_ids: list[str] = []
    sleep_s = 1.0 / args.qps if args.qps > 0 else 0
    for i, card in enumerate(cards):
        note_id = card["source_note_id"]   # 视图导出列名是 source_note_id; 写回仍落 note_id PK
        prompt = build_curator_prompt(card)
        if args.dry_run:
            logger.info("[dry-run] %s prompt len=%d", note_id, len(prompt))
            stats["ok"] += 1
            continue
        # 单卡最多试 2 次。call_claude 自身只重试【API 错误】,不重试"HTTP 200 但返回非法 JSON /
        # 不合规"——而 LLM 偶发吐坏 JSON 正是此类(实测 NRT_2 15 张里偶发 1 张 json_parse_failed)。
        # curate 是 best-effort 富集,单卡抽风不该拖红整条 daily-sync,故失败重提一次。
        # 外层只为 json_parse_failed / validate 失败重提: call_claude 抛出来的 API 错误, 要么它自己已经按退避重试过,
        # 要么是 400 / 鉴权这类再发也一样的, 外层不再整轮重来 (D-235: 以前单卡最坏 2×3×3 个请求)。
        parsed, errors = None, ["not_attempted"]
        for attempt in (1, 2):
            try:
                raw = call_claude(prompt, model)
            except Exception as exc:
                errors = [f"api_failed: {exc!r}"]
                logger.warning("curate API failed for %s (try %d): %r", note_id, attempt, exc)
                break
            parsed = parse_claude_json(raw)
            errors = validate_lesson(parsed) if parsed is not None else ["json_parse_failed"]
            if not errors:
                if attempt == 2:
                    stats["ok_after_retry"] += 1
                break
            logger.warning("curate validation failed for %s (try %d): %s", note_id, attempt, errors)
        if errors:
            stats["failed"] += 1
            failed_ids.append(note_id)
            continue
        write_lesson_back(sb, note_id, model, parsed, dry_run=False)
        stats["ok"] += 1
        if i % 10 == 0:
            logger.info("[%d/%d] %s ok=%d failed=%d", i + 1, len(cards), note_id,
                        stats["ok"], stats["failed"])
        time.sleep(sleep_s)

    _rf = sys.modules.get("relay_failover")   # D-148 备用中转站: 只在配了备用站 (mode 不是 primary_only) 时进 Done 行
    if _rf is not None and _rf.mode() != _rf.MODE_PRIMARY_ONLY:
        stats["relay"] = _rf.summary()
    logger.info("Done: %s", json.dumps(stats, ensure_ascii=False))
    if note_ids is not None and failed_ids:
        # 点名模式的失败卡单独一行点名 (workflow 原样打出来): 逐卡的 validation failed 行会被过滤掉,
        # 不写这一行, 跑的人只知道「失败 2 张」, 不知道该拿哪几张再触发 (D-123 复审)
        logger.warning("note_ids 失败 %d 张: %s", len(failed_ids), ",".join(failed_ids))
    # 返回码策略:只有【全军覆没】(一张都没成功却有失败)才判失败 —— 那多半是系统性问题
    # (FLYWHEEL_CURATOR_MODEL 配错 / 中转站余额耗尽 / 限流),该红该告警。零星单卡失败(ok>0)
    # 容忍并返回 0:curate 幂等(失败卡 is_curated=false),下轮 daily-sync 自动重试,不该
    # 因 LLM 偶发抽风把整条 sync 拖红(对齐 best-effort 富集定位)。
    if stats["failed"] > 0 and stats["ok"] == 0:
        logger.error("curate 全部失败 (%d 张) —— 多半系统性(模型 env / 余额 / 限流),需排查。",
                     stats["failed"])
        return 1
    if stats["failed"] > 0:
        if note_ids is not None:
            # 点名的卡多半已策展 (is_curated=true): 夜跑只策展没策展过的, --recurate-stale 只挑 essence 比卡新的,
            # 两条都挑不到它们 —— 这里不能说「下轮重试」, 要拿上面那行的 id 再触发一次 (D-123 复审)
            logger.warning("curate 有 %d 张失败(坏 JSON / 不合规的已各重提一次, API 错误按 call_claude 自己的重试),ok=%d;点名模式没有夜跑兜底,"
                           "用上一行「note_ids 失败」的 id 再触发一次 --note-ids。", stats["failed"], stats["ok"])
        else:
            logger.warning("curate 有 %d 张失败(坏 JSON / 不合规的已各重提一次, API 错误按 call_claude 自己的重试),ok=%d;失败卡下轮幂等重试,不拖红本次。",
                           stats["failed"], stats["ok"])
    # D-232 W1: 整库手动真跑(不带 --project / --note-ids / --dry-run)、且显式设了 FLYWHEEL_WARM_ON_CURATE=1 时, 收尾预热
    # 活跃项目缓存 (D-235 起默认关); daily-sync 的 per-project 循环另在 workflow 收尾只调一次 warm-active (D-233)。
    if not args.dry_run and note_ids is None and not args.project:
        _warm_active_librarian_cache(sb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
