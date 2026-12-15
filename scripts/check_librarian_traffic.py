"""
check_librarian_traffic.py
═══════════════════════════════════════════════════════════════════════════

通道 2(TV → 写作台, pull / LLM 馆员, D-038)有没有人来借? —— 只读, 不写库。

2026-09-17 复核(D-063)发现这条通道暗了三个月没人知道: 30 天里写作台生成了 82 个
batch / 713 个版本, 馆员只收到 8 个 brief、集中在 3 天, 最重的三天一次都没调。
两边都不会红 —— aw 那边馆员客户端是 fail-open(任何失败静默返 `[]`, 包括
LIBRARIAN_URL / LIBRARIAN_API_KEY 没配), TV 这边夜跑的飞轮状态只印 →ssll。
本脚本就是给通道 2 装的那盏灯。

判据只有一条(故意不做比例启发式):
    窗口内写作台有 batch, 而馆员缓存零流量 → 通道暗着(rc=1)。
为什么不做比例: 缓存按 brief 摘要去重, 同一个 brief 反复命中只刷 last_hit_at 一次,
"brief 数 / batch 数"天然偏低, 拿比例告警会天天红(D-053: 天天红的 CI 等于没有 CI)。
"零 vs 非零"抓的正是复核里看到的形状(一天 15 个 batch、0 次借阅)。

数据来源:
    写作台生成量 = autowriter.batches(created_at 在窗口内), versions 只作参考
                   ⚠️ 不算 tv-sync 的补录批 (params.source = ingest, 每天 14:00 UTC 照常写): 那不是写作台在生成,
                   不借卡。以前算进去, 写作台两天没人用时 (只有补录批) 这盏灯就报「暗着」(D-126)。
    馆员流量     = truth_vault.flywheel_librarian_cache(last_hit_at 在窗口内; 新 brief 的
                   last_hit_at = created_at, 重复命中只刷 last_hit_at)
                   ⚠️ 只数写作台的两个 consumer(autowriter / deskcore, 见 _DESK_CONSUMERS)。
                   馆员是共享服务: ssll(R-033 可选升级)、docs/19 的诊断 curl 也会打它, 那些流量
                   不能替写作台"证明通着"(codex review on #133)。别的 consumer 照印, 不计。
    ⚠️ 缓存表由 prune_librarian_cache.py 按 30 天 TTL 清理, 本脚本窗口远在其内; 重抽 primary 答案后的
       --delivery-only 只把 selected 清空、不删行 (D-126), 借阅记录还在。

窗口: 默认 48 小时, 故意比每日 cron 长一倍 —— 夜跑 02:00 若被排队/漏跑一天, 24h 窗口会留下
    没人评估过的空档(codex review on #133); 48h 让每个 batch 至少被看两次, 漏一天也补得上。
    "零 vs 非零"的判据不因窗口变长而变软: 暗着就是暗着。

用法:
    python check_librarian_traffic.py                 # 默认看过去 48 小时(+7 天参考)
    python check_librarian_traffic.py --window-hours 72

退出码:
    0 = 窗口内没生成(无从判)或 生成了且馆员有流量
    1 = 窗口内有生成、馆员零流量 —— 通道 2 暗着(修在 aw 仓, 见 docs/27)

投流标注那一段 (D-151 第 13 条, 11-12 复审后加; 不改上面的判据和退出码):
    馆员回包前给出处帖投过流的卡写一句, 这一句不进缓存、读不到那两路时卡照常借出去, 所以馆员那头出了事库里看不出来。
    这里每晚做两件: ① 用夜跑的 service_role 钥匙把馆员读的那两路 (标了 paid_promoted 的帖、truth_vault.v_paid_boost_events)
    照样读一遍, 有一路读不到 (视图被迁移改了名、权限) → 打 ::warning: 馆员多半也读不到, 投过流的卡正在不带那一句地借出去;
    ② 数近 7 天新借给写作台的内部卡里出处帖投过流的占几成, 和 11-12 的基线 (165 张里 52 张) 并排印, 周检时看 ——
    owner 定的是照借, 这个数掉下去就是这些卡没在借了。只印不判 (同上: 不做比例启发式)。
    挡不住的: 馆员进程自己读不到 (它的钥匙 / 网络) 而夜跑读得到 —— 那要看馆员 /health 的 select.paid_boost (周检手看)。
品类分层那一段 (D-191, 12-01 加; 同样不改判据和退出码, 只印):
    近 7 天新写的写作台缓存行里, 带品类分层后缀 (library_version 末尾的 :ct{rev}.{src}.{q}.{sha6}) 的有几行、借出去的内部卡
    按关系 (本品牌 / 同品类 / 别的品类, 缓存行里 _enrich 写的 rel) 各几张、同品类占几成; 每个项目一行 (项目只印 sha256 的
    前 6 位, 不印 id): 借了几次、src/q、各关系几张。两种情况打 ::warning: ① 一个项目底子期 (q > 0)、认出了品类, 借了 3 次以上
    一张同品类的卡都没借到 (看是不是这个品类里本来就没有别的客户的卡, 或者模型一直不挑); ② 带后缀的缓存行里不是本品牌的内部卡
    还带着原文 (只借结构那一步漏了, D-191 第一条红线)。回包时馆员会按书架再算一遍关系、再拿掉一遍原文, 这里看的是进缓存的那份。
⚠️ 和登记册(docs/29)里其它哨兵灯同一个约定: 正常跑完末尾必打一行
`LIBRARIAN_TRAFFIC_CHECK_DONE rc=<码>`; daily-sync.yml 靠有没有这一行判定崩溃,
不靠退出码(Python 崩溃也是 1)。改这个约定要同步改那边的 grep。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from datetime import datetime, timedelta, timezone

# ⚠️ 故意【不】在模块顶层 import _common(会拖进 supabase / yaml)。report() 是纯函数,
# CI 在裸环境里直接 import 本模块测它 —— advisory 步骤崩了没人看见, 渲染路径必须真跑一次。

# 写作台的两个 consumer 值: aw 主路径(librarian_client 填 "autowriter") / deskcore MCP 路径。
# 只有它们的流量算"写作台来借了"。改 aw 那边的 consumer 值要同步改这里。
_DESK_CONSUMERS: tuple[str, ...] = ("autowriter", "deskcore")
# 默认窗口必须 > 24h(cron 间隔), 与相邻两次夜跑重叠 —— CI 钉着这一点。
DEFAULT_WINDOW_HOURS = 48


def report(stats: dict, window_hours: int) -> int:
    """把 gather() 的统计渲染成报告并返回退出码。纯函数, 不碰网络。"""
    b = stats["aw_batches"]
    v = stats.get("aw_versions", 0)
    hits = stats["lib_hits"]
    new = stats.get("lib_new_briefs", 0)
    by_consumer = stats.get("lib_by_consumer") or {}
    b7, hits7 = stats.get("aw_batches_7d", 0), stats.get("lib_hits_7d", 0)

    print()
    print("=" * 84)
    print(f"  通道 2 借阅流量 · 过去 {window_hours}h · 写作台 batch={b} (全部版本 {v}, 含补录批) · "
          f"馆员流量={hits} (其中新 brief {new})")
    print("=" * 84)
    if by_consumer:
        print("  按 consumer(只有 " + "/".join(_DESK_CONSUMERS) + " 算写作台): "
              + ", ".join(f"{k}={n}" for k, n in sorted(by_consumer.items())))
    print(f"  7 天参考: 写作台 batch={b7} · 写作台借阅={hits7}")
    others = sum(n for k, n in by_consumer.items() if k not in _DESK_CONSUMERS)

    if b == 0:
        print("  · 窗口内写作台没有生成, 通道 2 无从判定(不是健康, 是没活) —— ok")
        return 0
    if hits == 0:
        msg = (f"写作台过去 {window_hours}h 生成了 {b} 个 batch, 馆员一次都没被写作台调过"
               + (f"(馆员另有 {others} 次来自别的消费方, 不算)" if others else "")
               + f" —— 通道 2(TV → 写作台经验卡)暗着。修在 autowriter 仓: 生成主路径没接 "
               f"librarian_client, 或部署缺 LIBRARIAN_URL / LIBRARIAN_API_KEY(fail-open 静默返 [])。"
               f"接线说明见 docs/27。")
        print(f"  ⚠ {msg}")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=通道 2 暗着(写作台生成了但没来借)::{msg}", flush=True)
        return 1
    print(f"  ✓ 写作台在生成({b} batch), 也在向馆员借({hits}) —— 通道 2 通着")
    return 0


# ── 投流标注 (D-151 第 13 条): 馆员读的那两路夜里读不读得到; 借出去的卡里投过流的占几成 ─────────────────────
# 和 librarian.core._PAID_SOURCES 是同一个表 / 视图、同一个筛选 (check_librarian_shortlist.py §11 钉着两边一致);
# 这里不 import librarian (夜跑的环境不装馆员服务的依赖)。
PAID_SOURCES: tuple = (
    ("flagged", "notes", ("data_quality_flags->>paid_promoted", "true"), "note_id"),
    ("events", "v_paid_boost_events", None, "event_id"),
)
PAID_PAGE = 1000
PAID_MAX_PAGES = 20
# 11-12 只读: 馆员缓存里给写作台的 38 次借卡, 内部卡 165 张, 出处帖投过流的 52 张 (D-151 第 13 条)。只当参照, 不判。
PAID_BASELINE: tuple[int, int] = (52, 165)


def _paid_ids(sb, table: str, where, order: str) -> set:
    out: set = set()
    for i in range(PAID_MAX_PAGES):
        q = sb.schema("truth_vault").table(table).select("note_id")
        if where:
            q = q.eq(*where)
        rows = q.order(order).range(i * PAID_PAGE, (i + 1) * PAID_PAGE - 1).execute().data or []
        out.update(str(r["note_id"]) for r in rows if isinstance(r, dict) and r.get("note_id"))
        if len(rows) < PAID_PAGE:
            break
    return out


def gather_paid(sb, since7_iso: str) -> dict:
    """读馆员读的那两路 + 近 7 天新写的写作台缓存行。哪一步读不到都记在 errors 里 (只记哪一步、什么异常类型), 不抛。"""
    out: dict = {"errors": [], "flagged": None, "events": None, "rows": None, "lent": None, "lent_paid": None}
    ids: set = set()
    for name, table, where, order in PAID_SOURCES:
        try:
            got = _paid_ids(sb, table, where, order)
        except Exception as exc:  # noqa: BLE001 — 这一段只读只报, 不许带崩上面那盏灯
            out["errors"].append((name, type(exc).__name__))
            continue
        out[name] = len(got)
        ids |= got
    try:
        rows = (sb.schema("truth_vault").table("flywheel_librarian_cache")
                .select("selected, last_hit_at")
                .gte("created_at", since7_iso)
                .in_("consumer", list(_DESK_CONSUMERS))
                .execute()).data or []
        # D-232: 预热写入的行 last_hit_at 留空, 等写作台真命中才刷; 空值不算真借阅, 在 Python 里筛(假件也认)
        rows = [r for r in rows if isinstance(r, dict) and r.get("last_hit_at") is not None]
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(("cache", type(exc).__name__))
        return out
    lent = paid = 0
    for r in rows:
        sel = r.get("selected") if isinstance(r, dict) else None
        for c in sel if isinstance(sel, list) else []:
            nid = str(c.get("source_note_id") or "") if isinstance(c, dict) else ""
            if not nid or c.get("external") or nid.startswith("ext:"):
                continue                                  # 外部参考卡不归这条管
            lent += 1
            paid += nid in ids
    out.update(rows=len(rows), lent=lent, lent_paid=paid)
    return out


def report_paid(p: dict) -> bool:
    """把 gather_paid() 的结果印出来。纯函数。返回馆员读的那两路里有没有读不到的 (有 → 在 GHA 里打 ::warning)。"""
    names = {"flagged": "标了 paid_promoted 的帖", "events": "truth_vault.v_paid_boost_events", "cache": "馆员缓存"}
    errors = list(p.get("errors") or [])
    blind = [(n, e) for n, e in errors if n != "cache"]
    print("  投流标注 (D-151 第 13 条) · 馆员回包前读的两路: "
          + " · ".join(f"{names[n]} {'读不到' if p.get(n) is None else str(p[n]) + ' 篇'}" for n in ("flagged", "events")))
    if blind:
        msg = ("夜跑读不到 " + "、".join(f"{names[n]} ({e})" for n, e in blind)
               + ": 馆员用的是同一类钥匙, 多半也读不到 —— 出处帖投过流的经验卡正在不带「投流」那一句地借给写作台"
               "(借卡照常返回 ok, 别处都不会红)。看视图是不是被迁移改了名 / 权限, 再看馆员 /health 的 select.paid_boost。")
        print(f"  ⚠ {msg}")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=投流标注的读数读不到(投过流的卡可能没写明)::{msg}", flush=True)
    lent, paid = p.get("lent"), p.get("lent_paid")
    b_paid, b_all = PAID_BASELINE
    if lent is None:
        print("  近 7 天借出去的内部卡: 馆员缓存这次读不到, 没有数")
    elif blind:
        print(f"  近 7 天新借给写作台的内部卡 {lent} 张 ({p.get('rows')} 次借卡); 投过流的占几成这次数不出 (上面有一路读不到)")
    else:
        share = f"{paid / lent:.0%}" if lent else "没有借卡, 无从比"
        print(f"  近 7 天新借给写作台的内部卡 {lent} 张 ({p.get('rows')} 次借卡), 出处帖投过流的 {paid} 张 ({share}); "
              f"11-12 的基线 {b_paid} / {b_all} = {b_paid / b_all:.0%}。只印不判: owner 定的是照借, 周检时看这个数有没有掉下去")
    return bool(blind)


# ── 品类分层 (D-191): 近 7 天借给写作台的卡里, 同品类的占几成; 不是本品牌的卡有没有带着原文进缓存 ─────────────────────
# 和 librarian.tiers.SUFFIX_RE 是同一个式子 (check_librarian_shortlist.py §13 钉着两边一致); 这里不 import librarian。
TIERS_SUFFIX = re.compile(r":ct(\d+)\.([a-z]+)\.(\d+)\.([0-9a-f]{6})$")
TIERS_RELS = ("own", "same", "other")
TIERS_MIN_BORROWS = 3          # 底子期的项目借满这么多次一张同品类的都没有, 才打 ::warning


def _h6(project_id) -> str:
    """项目只印 sha256 的前 6 位 (夜跑日志是公开仓库的 Actions 日志, 不印完整 id)。"""
    return hashlib.sha256(str(project_id or "").encode("utf-8")).hexdigest()[:6]


def gather_tiers(sb, since7_iso: str) -> dict:
    """近 7 天新写的写作台缓存行 → 按项目 (6 位哈希) 数关系。读不到 → error 里记异常类型, 不抛。"""
    out: dict = {"error": None, "rows": None, "ct_rows": 0, "rel": dict.fromkeys(TIERS_RELS, 0), "ext": 0, "norel": 0,
                 "leaks": 0, "projects": {}}
    try:
        rows = (sb.schema("truth_vault").table("flywheel_librarian_cache")
                .select("project_id, library_version, selected, last_hit_at")
                .gte("created_at", since7_iso)
                .in_("consumer", list(_DESK_CONSUMERS))
                .execute()).data or []
        # D-232: 预热写入的行 last_hit_at 留空, 等写作台真命中才刷; 空值不算真借阅, 在 Python 里筛(假件也认)
        rows = [r for r in rows if isinstance(r, dict) and r.get("last_hit_at") is not None]
    except Exception as exc:  # noqa: BLE001 — 只读只报, 不许带崩上面那盏灯
        out["error"] = type(exc).__name__
        return out
    out["rows"] = len(rows)
    for r in rows:
        m = TIERS_SUFFIX.search(str((r or {}).get("library_version") or "")) if isinstance(r, dict) else None
        if not m:
            continue
        out["ct_rows"] += 1
        p = out["projects"].setdefault(_h6(r.get("project_id")), {"borrows": 0, "srcq": set(), "base": False,
                                                                  **dict.fromkeys(TIERS_RELS, 0)})
        p["borrows"] += 1
        p["srcq"].add(f"{m.group(2)}/{m.group(3)}")
        p["base"] = p["base"] or (int(m.group(3)) > 0 and m.group(2) != "none")
        sel = r.get("selected")
        for c in sel if isinstance(sel, list) else []:
            if not isinstance(c, dict):
                continue
            if c.get("external") or str(c.get("source_note_id") or "").startswith("ext:"):
                out["ext"] += 1
                continue
            rel = c.get("rel")
            if rel not in TIERS_RELS:
                out["norel"] += 1
                continue
            out["rel"][rel] += 1
            p[rel] += 1
            out["leaks"] += rel != "own" and bool(c.get("excerpt"))
    return out


def report_tiers(t: dict) -> int:
    """把 gather_tiers() 的结果印出来。纯函数。返回打了几条 ::warning (不进退出码)。"""
    gha = os.environ.get("GITHUB_ACTIONS") == "true"
    if t.get("error"):
        print(f"  品类分层 (D-191): 馆员缓存这次读不到 ({t['error']}), 没有数")
        return 0
    rel, inner = t["rel"], sum(t["rel"].values())
    share = f"{rel['same'] / inner:.0%}" if inner else "没有借卡, 无从比"
    print(f"  品类分层 (D-191) · 近 7 天写作台缓存行 {t['rows']} 行, 带分层后缀的 {t['ct_rows']} 行 · 借出去的内部卡: "
          f"本品牌 {rel['own']} / 同品类 {rel['same']} / 别的品类 {rel['other']} (同品类占 {share}) · 外部 {t['ext']} · "
          f"没写关系的 {t['norel']} · 不是本品牌却带着原文的 {t['leaks']} 张")
    warned = 0
    for h, p in sorted(t["projects"].items()):
        print(f"    项目 {h} · 借 {p['borrows']} 次 · src/q {','.join(sorted(p['srcq']))} · "
              f"本品牌 {p['own']} / 同品类 {p['same']} / 别的品类 {p['other']}")
        if p["base"] and p["same"] == 0 and p["borrows"] >= TIERS_MIN_BORROWS:
            msg = (f"项目 {h} 在底子期 (q > 0, 认出了品类), 近 7 天借了 {p['borrows']} 次, 一张同品类的卡都没借到: "
                   "看这个品类里是不是本来就没有别的客户的卡, 或者模型一直没挑 (只印不判)")
            print(f"  ⚠ {msg}")
            warned += 1
            if gha:
                print(f"::warning title=品类分层: 底子期项目没借到同品类的卡::{msg}", flush=True)
    if t["leaks"]:
        msg = (f"近 7 天带分层后缀的缓存行里, 有 {t['leaks']} 张不是本品牌的内部卡带着原文 (只借结构那一步漏了, D-191)。"
               "回包时馆员会再拿掉一遍, 但缓存里不该有: 看 librarian/core.py 的 _enrich 和 librarian/tiers.py 的 strip_row")
        print(f"  ⚠ {msg}")
        warned += 1
        if gha:
            print(f"::warning title=只借结构: 缓存里有别的客户的原文::{msg}", flush=True)
    return warned


def gather(sb, since_iso: str, since7_iso: str) -> dict:
    """读两边的计数。只 count, 不拉行。"""
    def _count(schema: str, table: str, col: str, since: str) -> int:
        res = (sb.schema(schema).table(table)
               .select("*", count="exact", head=True)
               .gte(col, since)
               .execute())
        return int(res.count or 0)

    def _desk_batches(since: str) -> int:
        # 减掉 tv-sync 的补录批 (D-126); 只用 eq 过滤 JSON 路径 —— params 没有 source 的老批照算写作台的。
        # 两次计数之间新进来的补录批只会让结果偏小 (先数总数、后数补录), 再兜底不低于 0: 宁可少报不误报。
        total = _count("autowriter", "batches", "created_at", since)
        ingest = (sb.schema("autowriter").table("batches")
                  .select("*", count="exact", head=True)
                  .gte("created_at", since)
                  .eq("params->>source", "ingest")
                  .execute())
        return max(0, total - int(ingest.count or 0))

    rows = (sb.schema("truth_vault").table("flywheel_librarian_cache")
            .select("consumer, created_at, last_hit_at")
            .gte("last_hit_at", since_iso)
            .execute()).data or []
    by_consumer: dict[str, int] = {}
    for r in rows:
        by_consumer[r.get("consumer") or "?"] = by_consumer.get(r.get("consumer") or "?", 0) + 1
    # 只有写作台的 consumer 算数(理由见文件头); 别的照印在 by_consumer 里, 不计入 hits。
    desk = [r for r in rows if (r.get("consumer") or "") in _DESK_CONSUMERS]
    res7 = (sb.schema("truth_vault").table("flywheel_librarian_cache")
            .select("*", count="exact", head=True)
            .gte("last_hit_at", since7_iso)
            .in_("consumer", list(_DESK_CONSUMERS))
            .execute())
    return {
        "aw_batches": _desk_batches(since_iso),
        "aw_versions": _count("autowriter", "versions", "created_at", since_iso),
        "lib_hits": len(desk),
        "lib_new_briefs": sum(1 for r in desk if (r.get("created_at") or "") >= since_iso),
        "lib_by_consumer": by_consumer,
        "aw_batches_7d": _desk_batches(since7_iso),
        "lib_hits_7d": int(res7.count or 0),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--window-hours", type=int, default=DEFAULT_WINDOW_HOURS,
                        help=f"看过去多少小时的生成与借阅(默认 {DEFAULT_WINDOW_HOURS}, 与每日 cron 重叠)")
    args = parser.parse_args()
    if args.window_hours < 1:
        print("--window-hours 必须 >= 1")
        return 2
    now = datetime.now(timezone.utc)
    since = (now - timedelta(hours=args.window_hours)).replace(tzinfo=None).isoformat(timespec="seconds")
    since7 = (now - timedelta(days=7)).replace(tzinfo=None).isoformat(timespec="seconds")

    from _common import get_supabase_client  # 局部 import, 理由见文件头
    sb = get_supabase_client()
    stats = gather(sb, since, since7)
    rc = report(stats, args.window_hours)
    # D-151 第 13 条: 投流标注那一段只读只报 (见文件头), 不改 rc; 它自己崩了也不许带掉上面那盏灯的哨兵行。
    try:
        report_paid(gather_paid(sb, since7))
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠ 投流标注那一段没跑完 ({type(exc).__name__}); 上面的判据不受影响")
    # D-191: 品类分层那一段同样只读只报, 不改 rc
    try:
        report_tiers(gather_tiers(sb, since7))
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠ 品类分层那一段没跑完 ({type(exc).__name__}); 上面的判据不受影响")
    # ⚠️ 哨兵行: daily-sync.yml 靠它区分"跑完了"和"崩了"(那边是 `|| true` 调的)。
    print(f"LIBRARIAN_TRAFFIC_CHECK_DONE rc={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
