#!/usr/bin/env python3
"""采集三道新闸 (2026-10-08 架构审计 A-06 / B-13 / B-14, D-091): 未来 publish_time 夹掉 ·
状态格清空写回默认 + 状态值没映上打旗 · 整批 tier 翻转在 upsert 之前挡住。

断行为不断源码 (D-051): §1 / §2b 真的走 transform_row; §2 / §3 / §4 走纯函数; §5 打桩 fetch_all_pages
核分批; §6 / §7 只核接线 (旗标与 workflow 输入存在、调用顺序在 upsert 之前) —— 这两条是形态守卫,
挡的是"闸写了没接上"。

反证 (改坏之后必须变红, 每条在 D-091 里记了实跑结果):
  ① _is_future_publish_time 恒 False                 → §1 未来日期照样入库, 红
  ② apply_cleared_status 不看 seen_cols              → §2 「列改名不动」那条红
  ③ plan_tier_flip 只数升不数降                      → §3 降档用例红
  ④ 阈值去掉 max(MIN, …) 只按比例                    → §3 小项目用例红
  ⑤ apply_tier_flip_block 把没翻的篇也剥掉 tier      → §4 红
  ⑥ _current_tiers 不分批                            → §5 单次 in_ 超 100, 红
  ⑦ --allow-mass-tier-flip 不读 ALLOW_MASS_TIER_FLIP → §6 红

§10 (2026-12-02) 稿件 ID 格被改坏: 写作台把稿件 ID 直接写进飞书表之后, 这两格有值但不是 UUID 的行不再整行进不来 ——
不写那两列、原值留 raw_extra._lineage_id_invalid、main 按项目出一行告警计数, 其余内容照常入库。真走 transform_row;
main 的计数和告警借 §9 那一趟端到端核。反证 (12-02 临时替换引擎里的东西实跑, 不改文件):
  ⑧ _UUID_RE 换成什么都认 (= 改动前)                 → §10 坏值照样写进 UUID 列, 红
  ⑨ 坏值写成 None 而不是不带键                       → §10 红 (None 会把库里写作台回填的冲掉)
  ⑩ _UUID_RE 只认小写带连字符的标准写法              → §10 红 (库认的大写 / 无连字符 / 花括号写法被新挡)
  ⑪ main 里不数 lineage_id_invalid                   → §9 那一趟红
告警要看得见、找得到行 (12-02 复审后补; 行照常入库、退出码不变, 只剩注解看得见), 同样的办法实跑:
  ⑫ 不打 ::warning 注解 / 注解标题不带项目           → §9 那一趟红
  ⑬ 计数按坏格子数累加 (一行两格都坏被数成 2)        → §9 那一趟红
  ⑭ 告警不带 record_id                               → §9 那一趟红
  ⑮ 告警里回显格子的原值                             → §9 那一趟红

§0 / §11 (D-235): 隔离写入的重试认 PostgREST 自己的 503 / 504 码 (PGRST000-003) 和 httpx 超时 / 断线, 永久错误照旧 1 次就抛;
main 里每处 quarantine_writer.write 都在 try 里 (AST), 继承分支写隔离表抛了只算这一行没处理成, 后面的行照常入库。
§0b (2026-12-22): 早就在隔离表里的行不再一行发一个请求 (12-21 那晚 331 行、约 200 秒全花在这上面): 先把本项目已有的
键读一次, 结果和一行一行写完全一样; 读不到就照旧写。反证: 不看已有的键 / 键不带 reason / 不按项目分 / 只读第一页 → §0b 红。
反证 (12-17 在临时副本里实跑): 继承分支的写入挪回 try 外 → §11 AST 和行为两处都红; 判据改回只认 502/503/504 → §0 红。

跑法: cd scripts && python check_ingest_guards.py
"""
from __future__ import annotations

import ast
import logging
import os
import re
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sync_feishu_notes_to_truth_vault as engine

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime.now(timezone.utc)

RULES = [{"match_contains": ["大爆"], "tier": "大爆"},
         {"match_contains": ["爆贴"], "tier": "爆"},
         {"match_contains": ["无水花"], "tier": "趴"}]
MAPPING = {
    "project_id": "T_phase1", "platform": "xiaohongshu",
    "field_mapping": {"标题": "title", "正文": "raw_content", "发布时间": "publish_time",
                      "流量状态": "_status_raw"},
    "tier_extraction": {"source": "状态字段", "rules": RULES},
}


def _ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def _row(**fields) -> dict:
    base = {"标题": "t", "正文": "正文正文正文正文正文正文正文正文正文正文"}
    base.update(fields)
    return base


def _note(fields: dict) -> dict:
    note, _metric, _und = engine.transform_row(MAPPING, "rec1", fields)
    return note


# ── §1 未来 publish_time ───────────────────────────────────────────────────────
def check_future_publish_time() -> None:
    fut = _note(_row(**{"发布时间": _ms(NOW + timedelta(days=3)), "流量状态": "爆贴"}))
    assert fut["publish_time"] is None, "§1 未来 3 天的 publish_time 该置空"
    assert fut["raw_extra"]["_publish_time_raw"][:4] == str((NOW + timedelta(days=3)).year), "§1 原值要留在 raw_extra"
    assert fut["data_quality_flags"]["publish_time_future"], "§1 要打旗子"
    assert fut["tier"] == "爆", "§1 夹 publish_time 不该动 tier"

    past = _note(_row(**{"发布时间": _ms(NOW - timedelta(days=1)), "流量状态": "爆贴"}))
    assert isinstance(past["publish_time"], str) and "publish_time_future" not in (past.get("data_quality_flags") or {}), \
        "§1 昨天的日期不能被夹"
    soon = _note(_row(**{"发布时间": _ms(NOW + timedelta(hours=23)), "流量状态": "爆贴"}))
    assert isinstance(soon["publish_time"], str), "§1 24 小时内的「未来」(时区 / 当天) 不夹"
    assert engine._is_future_publish_time("not a date") is False, "§1 认不出的格式不算未来"
    assert engine._is_future_publish_time((NOW + timedelta(days=2)).isoformat(timespec="seconds")) is True
    print("  §1 未来 publish_time: 置空 + 原值留 raw_extra + 旗子; 昨天 / 23h 内不动 ✓")


# ── §2 状态格清空 → 默认档 ─────────────────────────────────────────────────────
def check_cleared_status() -> None:
    def notes():
        return [{"note_id": "a"},
                {"note_id": "b", "tier": "爆", "tier_source": "状态字段"},
                {"note_id": "c", "tier": "大爆", "tier_source": "数值推断"}]

    ns = notes()
    assert engine.apply_cleared_status(MAPPING, ns, {"流量状态", "标题"}) == 1
    assert ns[0]["tier"] is None and ns[0]["tier_source"] is None and ns[0]["data_quality_flags"]["tier_cleared"] is True, \
        "§2 状态列还在、这篇没格 → tier 显式 NULL(规则无 default)"
    assert ns[1]["tier"] == "爆" and ns[2]["tier"] == "大爆" and ns[2]["tier_source"] == "数值推断", "§2 有 tier 的不动"

    ns = notes()
    assert engine.apply_cleared_status(MAPPING, ns, {"标题", "正文"}) == 0 and "tier" not in ns[0], \
        "§2 状态列本轮一行都没出现(改名 / 整列空) → 不动, 交给核心列消失闸"

    with_default = dict(MAPPING, tier_extraction={"source": "状态字段", "rules": RULES + [{"default": "趴"}]})
    ns = notes()
    assert engine.apply_cleared_status(with_default, ns, {"流量状态"}) == 1 and ns[0]["tier"] == "趴", "§2 规则有 default 就写 default"

    note_family = dict(MAPPING, field_mapping={"标题": "title", "备注": "_note_for_tier"},
                       tier_extraction={"source": "备注字段", "rules": RULES})
    ns = notes()
    assert engine.apply_cleared_status(note_family, ns, {"备注"}) == 1, "§2 备注字段那一族按 _note_for_tier 的源列判"
    assert engine.apply_cleared_status(note_family, notes(), {"流量状态"}) == 0, "§2 备注族看的不是状态列"
    print("  §2 状态格清空: 列还在才写默认; 列改名不动; 有 tier 的不动; 两族源列各判各的 ✓")


def check_unmapped_status_flag() -> None:
    n = _note(_row(**{"流量状态": "已发布"}))
    assert n["tier"] is None and n["tier_source"] == "状态字段", "§2b 没映上的状态值 tier 仍是 NULL(不改取值)"
    assert n["data_quality_flags"]["tier_unmapped"] == "已发布", "§2b 但要把原值打成旗子"
    ok = _note(_row(**{"流量状态": "爆贴"}))
    assert "tier_unmapped" not in (ok.get("data_quality_flags") or {}), "§2b 映上的不打旗"
    absent = _note(_row())
    assert "tier" not in absent, "§2b 格根本不在 → transform_row 不写 tier(由 apply_cleared_status 接手)"
    print("  §2b 状态值没映上: tier NULL + tier_unmapped 旗子; 映上 / 缺格不打 ✓")


# ── §3 翻转计划 ────────────────────────────────────────────────────────────────
def _pending(ids, tier):
    return [{"note_id": i, "tier": tier, "tier_source": "状态字段"} for i in ids]


def check_flip_plan() -> None:
    cur100 = {f"n{i}": "趴" for i in range(100)}
    p = engine.plan_tier_flip(_pending([f"n{i}" for i in range(20)], "爆"), cur100)
    assert p["existing"] == 20 and p["threshold"] == 15 and len(p["upgrades"]) == 20 and p["blocked"], \
        "§3 100 篇存量里 20 篇升爆 > max(15, 10%) → 挡"
    p = engine.plan_tier_flip(_pending([f"n{i}" for i in range(12)], "爆"), cur100)
    assert not p["blocked"] and len(p["upgrades"]) == 12, "§3 12 篇 ≤ 15 → 放"

    # 存量按 payload 里库里已有的篇数算: 整表同步时 = 项目存量
    full = _pending([f"n{i}" for i in range(100)], "趴")
    for n in full[:16]:
        n["tier"] = "爆"
    p = engine.plan_tier_flip(full, cur100)
    assert p["existing"] == 100 and p["threshold"] == 15 and p["blocked"], "§3 整表 100 篇、16 篇升 → 挡"
    big = {f"n{i}": "趴" for i in range(300)}
    fullbig = _pending([f"n{i}" for i in range(300)], "趴")
    for n in fullbig[:20]:
        n["tier"] = "爆"
    p = engine.plan_tier_flip(fullbig, big)
    assert p["threshold"] == 30 and not p["blocked"], "§3 300 篇存量阈值 30, 20 篇升 → 放"

    down = engine.plan_tier_flip(_pending([f"n{i}" for i in range(20)], "趴"), {f"n{i}": "爆" for i in range(100)})
    assert len(down["downgrades"]) == 20 and down["blocked"], "§3 降档同样算翻转(整批撤回同样要人确认)"

    same = engine.plan_tier_flip(_pending([f"n{i}" for i in range(50)], "大爆"), {f"n{i}": "爆" for i in range(100)})
    assert not same["flips"], "§3 正例内部换档(爆 → 大爆)不算翻转"
    same2 = engine.plan_tier_flip(_pending([f"n{i}" for i in range(50)], "评估中"), cur100)
    assert not same2["flips"], "§3 非正例内部换档(趴 → 评估中)不算"

    new = engine.plan_tier_flip(_pending([f"x{i}" for i in range(50)], "爆"), cur100)
    assert new["existing"] == 0 and not new["flips"] and not new["blocked"], "§3 库里没有的新篇不算(首次同步不会被挡)"
    notier = engine.plan_tier_flip([{"note_id": f"n{i}"} for i in range(50)], cur100)
    assert not notier["flips"], "§3 payload 不带 tier 的篇不算"

    nulls = engine.plan_tier_flip(_pending([f"n{i}" for i in range(20)], "参考"), {f"n{i}": None for i in range(100)})
    assert len(nulls["upgrades"]) == 20, "§3 库里 NULL → 参考 也是升(参考进通道 1)"

    small = {f"n{i}": "趴" for i in range(20)}
    assert engine.plan_tier_flip(_pending([f"n{i}" for i in range(16)], "爆"), small)["blocked"], "§3 小项目 16 > max(15, 2) → 挡"
    assert not engine.plan_tier_flip(_pending([f"n{i}" for i in range(15)], "爆"), small)["blocked"], "§3 15 = 阈值, 不超过 → 放"

    allowed = engine.plan_tier_flip(_pending([f"n{i}" for i in range(20)], "爆"), cur100, allow=True)
    assert not allowed["blocked"] and len(allowed["flips"]) == 20, "§3 放行开关: 不挡, 但翻转照数(日志里看得见)"
    assert allowed["current"]["n0"] == "趴", "§3 计划里带库里原值, 旗子要用"
    print("  §3 翻转计划: 升/降都算, 内部换档 / 新篇 / 无 tier 不算, 阈值 max(15, 10% 存量), 放行只关挡不关数 ✓")


# ── §4 挡 = 只剥翻转篇的 tier ─────────────────────────────────────────────────
def check_flip_block() -> None:
    cur = {f"n{i}": "趴" for i in range(100)}
    pend = _pending([f"n{i}" for i in range(20)], "爆") + _pending([f"n{i}" for i in range(20, 25)], "趴")
    pend[0]["raw_content"] = "正文"
    plan = engine.plan_tier_flip(pend, cur)
    assert plan["blocked"]
    assert engine.apply_tier_flip_block(pend, plan) == 20
    for n in pend[:20]:
        assert "tier" not in n and "tier_source" not in n, "§4 被挡的篇 payload 里不能有 tier(upsert 保留库值)"
        assert n["data_quality_flags"]["tier_flip_blocked"] == {"from": "趴", "to": "爆"}, "§4 旗子记本想写成什么"
    assert pend[0]["raw_content"] == "正文", "§4 内容照写"
    for n in pend[20:]:
        assert n["tier"] == "趴" and "data_quality_flags" not in n, "§4 没翻的篇一个字都不动"
    print("  §4 挡: 只剥翻转篇的 tier/tier_source, 内容 / 其它篇不动 ✓")


# ── §5 读库分批 ────────────────────────────────────────────────────────────────
class _Q:
    def __init__(self, rec):
        self.rec, self.ids = rec, None

    def schema(self, *_):
        return self

    def table(self, *_):
        return self

    def select(self, *_):
        return self

    def eq(self, *_):
        return self

    def in_(self, _col, ids):
        self.ids = list(ids)
        self.rec.append(self.ids)
        return self


def check_current_tiers_batched() -> None:
    calls: list[list[str]] = []
    client = _Q(calls)
    tiers = {f"n{i:03d}": ("爆" if i % 7 == 0 else "趴") for i in range(250)}
    saved = engine.fetch_all_pages
    engine.fetch_all_pages = lambda q, page_size=1000, order_by=None: [{"note_id": i, "tier": tiers[i]} for i in q.ids if i in tiers]
    try:
        got = engine._current_tiers(client, "T_phase1", list(tiers) + ["ghost"])
    finally:
        engine.fetch_all_pages = saved
    assert got == tiers, "§5 读回的 tier 要和库里一样, 不在库里的不出现"
    assert len(calls) == 3 and all(len(c) <= 100 for c in calls), f"§5 251 个 id 要分 3 批、每批 ≤ 100: {[len(c) for c in calls]}"

    def boom(*a, **k):
        raise RuntimeError("库挂了")
    engine.fetch_all_pages = boom
    try:
        assert engine._current_tiers(_Q([]), "T_phase1", ["n1"]) is None, "§5 读不到 → None(调用方记错、不挡)"
    finally:
        engine.fetch_all_pages = saved
    print("  §5 读库: 按 100 分批, 读不到回 None ✓")


# ── §6 / §7 接线 ─────────────────────────────────────────────────────────────
def check_wiring() -> None:
    src = Path(engine.__file__).read_text(encoding="utf-8")
    assert re.search(r'add_argument\("--allow-mass-tier-flip"', src), "§6 CLI 开关要在"
    assert 'os.environ.get("ALLOW_MASS_TIER_FLIP"' in src, "§6 开关要读 ALLOW_MASS_TIER_FLIP 环境变量(workflow 两条路都能放行)"
    yml = (ROOT / ".github" / "workflows" / "daily-sync.yml").read_text(encoding="utf-8")
    assert "allow_mass_tier_flip:" in yml and "--allow-mass-tier-flip" in yml, "§6 workflow_dispatch 要有放行输入并传给脚本"
    assert "schedule" in yml and "定时跑永远不放行" in yml, "§6 定时跑不能放行"

    body = src[src.index("def main("):]
    i_clear = body.index("apply_cleared_status(mapping, pending_notes, seen_cols)")
    i_plan = body.index("plan_tier_flip(pending_notes, current_tiers")
    i_block = body.index("apply_tier_flip_block(pending_notes, flip)")
    i_upsert = body.index("upsert_notes_batch(sb, pending_notes")
    i_stamp = body.index('n["last_seen_run_id"] = run_id')
    assert i_stamp < i_clear < i_plan < i_block < i_upsert, "§7 三道闸都要在盖戳之后、upsert 之前, 顺序 清空 → 计划 → 挡"
    assert 'stats["errors"] += 1' in body[i_block:i_upsert], "§7 挡住要红(errors+1), 不能只告警"
    # D-055 否决了 known_empty_core_columns 白名单, load_mapping 也不认这个键: 报错不能再叫人往 mapping 里写它 (D-235)
    import _common
    assert "known_empty_core_columns" not in _common._ALLOWED_MAPPING_KEYS and "known_empty_core_columns" not in body, \
        "§7 核心列消失的报错指向了不存在的 mapping 键: 照做下一晚 load_mapping 就红"
    print("  §6 开关三条路(CLI / env / workflow 输入)都在, 定时跑不放行; §7 调用顺序在 upsert 之前且挡住要红 ✓")


# ── §8 抖音行沿用以前已继承成功的正文 (2026-10-16, D-052 续) ─────────────────────────
class _Chain:
    """supabase 查询链的桩: 每一步都返回自己, 记下 not_.is_ 的列。"""
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def step(*args, **kwargs):
            self.calls.append((name, args))
            return self
        return step

    @property
    def not_(self):
        self.calls.append(("not_", ()))
        return self


def check_reuse_previous_inheritance() -> None:
    restore = {"方向": "_direction_raw"}
    stored = {"raw_content": "库里那份正文", "from": "recPREV",
              "raw_extra": {"_direction_raw": "提问贴", "_content_inherited_from": "recPREV"}}
    out, meta = engine.reuse_previous_inheritance({"方向": "抖音", "笔记内容": ""}, stored, "笔记内容", restore)
    assert out["笔记内容"] == "库里那份正文" and meta["reused"] is True and meta["from"] == "recPREV", "§8 有库里那份就沿用"
    assert out["方向"] == "提问贴" and meta["overrides"] == {"方向": "抖音"}, \
        "§8 also_inherit 的列复原成当初继承到的, 这行自己的「抖音」记进 overrides"
    half = {"raw_content": "x", "from": "r", "raw_extra": {"_content_inherited_from": "r"}}
    assert engine.reuse_previous_inheritance({"方向": "抖音"}, half, "笔记内容", restore)[1] is None, \
        "§8 方向复原不了 → 不沿用(半套继承会把形态/人群/痛点冲成 null, codex review on #193)"
    assert engine.reuse_previous_inheritance({}, stored, "笔记内容", {"方向": None})[1] is None, \
        "§8 also_inherit 落普通列(复原不了)→ 不沿用"
    same, none = engine.reuse_previous_inheritance({"笔记内容": ""}, None, "笔记内容", restore)
    assert none is None and same == {"笔记内容": ""}, "§8 库里没有就不沿用(照常隔离)"
    assert engine.reuse_previous_inheritance({}, {"raw_content": ""}, "笔记内容")[1] is None, "§8 库里正文为空不算"
    assert set(engine._REUSABLE_INHERIT_REASONS) == {"inherit_prev_row_is_same_kind", "inherit_parent_not_found"}, \
        "§8 只对「上一行判不了」放行, 其它理由照旧隔离"

    # 端到端: 真 SPX mapping, 沿用后 transform 拆出来的跟一次成功继承的一样
    spx = engine.load_mapping("SPX_phase1")
    keys = engine.inherit_restore_keys(spx["content_inherit_from_previous_row"], spx["field_mapping"])
    assert keys == {"方向": "_direction_raw"}, f"§8 SPX 的 also_inherit 应能复原: {keys}"
    row = {"方向": "抖音", "笔记内容": "", "素人编号": "S1"}
    parent = {"方向": "提问贴", "笔记内容": "【标题】跑完反胃？【正文】第三十公里那口胶", "素人编号": "S0"}
    inherited, _m, why = engine.inherit_content_from_previous_row(
        dict(row), parent, "recP", spx["content_inherit_from_previous_row"], "笔记内容")
    assert why is None
    first, _, _ = engine.transform_row(spx, "recD", inherited)
    db = {"raw_content": first["raw_content"], "from": "recP", "raw_extra": first["raw_extra"]}
    reused, _ = engine.reuse_previous_inheritance(dict(row), db, "笔记内容", keys)
    again, _, _ = engine.transform_row(spx, "recD", reused)
    for col in ("raw_content", "content_format", "target_audience", "user_pain_point"):
        assert again.get(col) is not None and again.get(col) == first.get(col), f"§8 沿用后 {col} 要跟当初一样"

    saved = engine.fetch_all_pages
    try:
        rows = [{"note_id": "P_recA", "raw_content": "a", "content_format": "x",
                 "raw_extra": {"_content_inherited_from": "recP", "_inherited_overrides": {"方向": "抖音"}}},
                {"note_id": "P_recB", "raw_content": "", "raw_extra": {"_content_inherited_from": "recQ"}},
                {"note_id": "OTHER_recC", "raw_content": "c", "raw_extra": {"_content_inherited_from": "recR"}}]
        chain = _Chain()
        engine.fetch_all_pages = lambda qb, order_by: rows
        got = engine.fetch_previous_inheritance(type("C", (), {"schema": lambda self, _s: chain})(), "P")
        assert set(got) == {"recA"} and got["recA"]["from"] == "recP", "§8 只收本项目、正文非空、真继承过的"
        assert ("not_", ()) in chain.calls, "§8 只查带 _content_inherited_from 的 note"

        def boom(qb, order_by):
            raise RuntimeError("db down")
        engine.fetch_all_pages = boom
        assert engine.fetch_previous_inheritance(type("C", (), {"schema": lambda self, _s: _Chain()})(), "P") == {}, \
            "§8 读不到库 → 不放宽"
    finally:
        engine.fetch_all_pages = saved

    src = Path(engine.__file__).read_text(encoding="utf-8")
    body = src[src.index("def main("):]
    i_reuse = body.index("reuse_previous_inheritance(")
    i_quar = body.index("reason=inh_reason)")
    assert i_reuse < i_quar, "§8 先试沿用, 沿用不了才隔离"
    assert "if (inherit_spec and content_col and not args.dry_run) else {}" in body, "§8 dry-run 不读库"
    assert "content_col, inherit_restore)" in body, "§8 主循环沿用时要带上 also_inherit 的复原表"
    print("  §8 抖音行: 以前继承成功的沿用库里那份(方向一并复原, 形态/人群/痛点不丢), 其它照旧隔离, 读不到库不放宽 ✓")



# ── §9 有链接、缺正文的行: 父记录子行接父行正文 / 正文被清空的老笔记留库里那份 (2026-11-03, D-144) ─────────
_BODY = "【标题】藻油到底怎么挑【正文】颗粒小、没腥味, 早饭后一粒"


def _bjs_row(rid: str, *, body: str | None = None, url: str | None = None, parent: str | None = None,
             kol: str = "LX02", table: str = "tblBJS") -> dict:
    f: dict = {"素人编号": kol, "发布时间": 1793635200000, "流量状态": ["观察中"], "实时数据.评论数": 3}
    if body is not None:
        f["笔记内容"] = body
    if url is not None:
        f["反馈链接"] = {"link": url, "text": url}
    if parent is not None:
        f["父记录"] = [{"type": "text", "table_id": table, "text_arr": ["1091"], "record_ids": [parent], "text": "1091"}]
    return {"record_id": rid, "fields": f}


class _StoredQ:
    """supabase 查询链的桩: schema/table/select/eq/limit/execute 读 note_id → 库里那篇; 其余查询走 fetch_all_pages 桩。"""
    def __init__(self, notes: dict, raise_on: set = frozenset()):
        self.notes, self.raise_on, self.asked_ids, self._id = notes, raise_on, [], None

    def schema(self, *a): return self
    def table(self, *a): return self
    def select(self, *a, **k): return self
    def or_(self, *a, **k): return self
    def limit(self, *a, **k): return self

    def eq(self, col, val):
        if col == "note_id":
            self._id = val
        return self

    def in_(self, col, vals):
        self.asked = list(vals)
        return self

    def execute(self):
        nid, self._id = self._id, None
        self.asked_ids.append(nid)
        if nid in self.raise_on:
            raise RuntimeError("db down")
        row = self.notes.get(nid)
        return type("R", (), {"data": [row] if row else []})()


def check_missing_body_recovery() -> None:
    pid = engine.parent_record_id
    assert pid(_bjs_row("c", url="u", parent="recP")["fields"]) == "recP", "§9 父记录格 → 父行 record_id"
    assert pid(_bjs_row("c", url="u", parent="recP")["fields"], {"tblBJS"}) == "recP"
    assert pid(_bjs_row("c", url="u", parent="recP", table="tblOTHER")["fields"], {"tblBJS"}) is None, \
        "§9 父记录指到这个项目以外的表 → 不接"
    assert pid({"父记录": [{"type": "text", "table_id": "tblBJS", "text_arr": []}]}) is None, "§9 空占位行的父记录格 → None"
    assert pid({"父记录": [{"record_ids": ["a", "b"]}]}) is None and pid({}) is None, "§9 指了两条 / 没这一列 → None"

    m = engine.load_mapping("BJS_phase2")
    common = dict(project_id="BJS_phase2", content_col="笔记内容", title_col=None, url_cols=["反馈链接"],
                  allowed_tables={"tblBJS"})

    def never(_nid):
        raise AssertionError("§9 这种行不该读库")

    parent = _bjs_row("recP", body=_BODY, url="https://xhslink.cn/o/P", kol="1091")
    child = _bjs_row("recC", url="https://xhslink.cn/o/C", parent="recP")
    out, meta = engine.recover_missing_body(child["fields"], record_id="recC", pulled={"recP": parent["fields"]},
                                            stored=never, **common)
    assert out["笔记内容"] == _BODY and meta == {"route": "parent", "from": "recP", "source": "feishu",
                                                "filled": ["笔记内容"]}, f"§9 子行接这一轮飞书里的父行: {meta}"
    assert "笔记内容" not in child["fields"], "§9 不能改调用方手里的原始行"

    db = {"BJS_phase2_recP": {"raw_content": "库里父行正文", "title": None, "publish_url": "https://xhslink.cn/o/P"}}
    out, meta = engine.recover_missing_body(child["fields"], record_id="recC",
                                            pulled={"recP": _bjs_row("recP", url="https://xhslink.cn/o/P")["fields"]},
                                            stored=db.get, **common)
    assert out["笔记内容"] == "库里父行正文" and meta["source"] == "db", "§9 父行这一轮没正文 → 接库里父行那篇"
    out, meta = engine.recover_missing_body(child["fields"], record_id="recC", pulled={}, stored=db.get, **common)
    assert meta and meta["source"] == "db", "§9 父行这一轮没拉到 → 接库里父行那篇"
    reused_parent = _bjs_row("recP", url="https://xhslink.cn/o/P_NEW")["fields"]
    out, meta = engine.recover_missing_body(child["fields"], record_id="recC", pulled={"recP": reused_parent},
                                            stored=db.get, **common)
    assert meta is None and "笔记内容" not in out, \
        "§9 父行这一轮还在、换了链接、正文空了(拿去登记了另一篇)→ 库里那份是旧帖的, 不给子行(codex #267)"

    same = _bjs_row("recS", url="https://xhslink.cn/o/P", parent="recP")
    out, meta = engine.recover_missing_body(same["fields"], record_id="recS", pulled={"recP": parent["fields"]},
                                            stored=lambda _n: None, **common)
    assert meta is None and "笔记内容" not in out, "§9 子行和父行同一个链接(同一篇登记两次)→ 不接, 照旧隔离"
    same_db = {"BJS_phase2_recS": {"raw_content": "这一行以前的正文", "title": None, "publish_url": "https://xhslink.cn/o/S"}}
    out, meta = engine.recover_missing_body(same["fields"], record_id="recS", pulled={"recP": parent["fields"]},
                                            stored=same_db.get, **common)
    assert meta is None and "笔记内容" not in out, \
        "§9 同链接的子行库里有旧正文也不走「留库里那份」—— 同一篇登记两次要人看(codex #267)"

    kept_db = {"BJS_phase2_recK": {"raw_content": "库里这篇正文", "title": None, "publish_url": "https://xhslink.cn/o/K"}}
    cleared = _bjs_row("recK", url="https://xhslink.cn/o/K")
    out, meta = engine.recover_missing_body(cleared["fields"], record_id="recK", pulled={}, stored=kept_db.get, **common)
    assert out["笔记内容"] == "库里这篇正文" and meta == {"route": "kept", "filled": ["笔记内容"]}, \
        "§9 已入库的笔记飞书正文空了 → 正文留库里那份"
    assert engine.recover_missing_body(cleared["fields"], record_id="recK", pulled={}, stored=lambda _n: None,
                                       **common)[1] is None, "§9 库里也没有 → 补不上(照旧隔离)"
    moved = {"BJS_phase2_recK": dict(kept_db["BJS_phase2_recK"], publish_url="https://xhslink.cn/o/OLD")}
    assert engine.recover_missing_body(cleared["fields"], record_id="recK", pulled={}, stored=moved.get,
                                       **common)[1] is None, \
        "§9 库里那篇的链接和这一行现在的对不上(这一行换登记了另一篇)→ 不留旧正文, 照旧隔离(自审 #267)"
    spaced = {"BJS_phase2_recK": dict(kept_db["BJS_phase2_recK"], publish_url=" https://xhslink.cn/o/K ")}
    assert engine.recover_missing_body(cleared["fields"], record_id="recK", pulled={}, stored=spaced.get,
                                       **common)[1], "§9 库里老链接带首尾空白也算同一篇"
    orphan = _bjs_row("recO", url="https://xhslink.cn/o/O", parent="recGONE")
    assert engine.recover_missing_body(orphan["fields"], record_id="recO", pulled={}, stored=lambda _n: None,
                                       **common)[1] is None, "§9 父行哪儿都找不到、自己也不在库里 → 补不上"

    # 穷举: 父行这一轮(不在 / 有无正文 × 链接)× 库里父行 × 库里自己, 每一种都按 D-144 的四条规则核结果
    # (codex #267 连着三轮各找到一个「链接对不上却兜进了下一条」的组合 —— 按组合核, 不按点补)
    import itertools
    OWN = "https://xhslink.cn/o/C"
    links = {"P": "https://xhslink.cn/o/P", "C": OWN, "NEW": "https://xhslink.cn/o/NEW", "OLD": "https://xhslink.cn/o/OLD",
             "OTHER": "https://xhslink.cn/o/OTHER", "": ""}
    pf_states = [None] + [(b, l) for b in (True, False) for l in ("P", "C", "NEW", "")]
    pdb_states = [None, "FAIL"] + [l for l in ("P", "C", "OLD", "")]     # FAIL = 读库失败(READ_FAILED)
    own_states = [None, "FAIL"] + [l for l in ("C", "OTHER", "")]
    recovered = {"feishu": 0, "db": 0, "kept": 0, "none": 0}
    for pf_s, pdb_s, own_s in itertools.product(pf_states, pdb_states, own_states):
        pulled = {}
        if pf_s is not None:
            f = {"反馈链接": links[pf_s[1]]} if links[pf_s[1]] else {}
            if pf_s[0]:
                f["笔记内容"] = "父行飞书正文"
            pulled["recP"] = f
        st = {}
        if pdb_s == "FAIL":
            st["BJS_phase2_recP"] = engine.READ_FAILED
        elif pdb_s is not None:
            st["BJS_phase2_recP"] = {"raw_content": "库里父行正文", "title": None, "publish_url": links[pdb_s] or None}
        if own_s == "FAIL":
            st["BJS_phase2_recC"] = engine.READ_FAILED
        elif own_s is not None:
            st["BJS_phase2_recC"] = {"raw_content": "库里自己正文", "title": None, "publish_url": links[own_s] or None}
        row = _bjs_row("recC", url=OWN, parent="recP")["fields"]
        out, meta = engine.recover_missing_body(row, record_id="recC", pulled=pulled, stored=st.get, **common)
        # 规则(独立写一遍, 不调被测代码)
        pf_body = pf_s is not None and pf_s[0]
        pf_url = links[pf_s[1]] if pf_s is not None else ""
        pdb_ok = pdb_s not in (None, "FAIL")
        pdb_url = links[pdb_s] if pdb_ok else ""
        parent_now = pf_url or pdb_url          # D-144 规则 A: 父行这一轮没填链接就看库里父行那篇的, 和有没有正文无关
        case = f"父行飞书={pf_s} 库里父行={pdb_s} 库里自己={own_s} → {meta}"
        if pdb_s == "FAIL" and not pf_url:
            want = None                         # 规则 A 要靠库里父行的链接核, 读不到 → 不放宽
        elif parent_now == OWN:
            want = None                                                                  # A
        elif pf_body:
            want = ("parent", "feishu", "父行飞书正文")                                     # B
        elif pdb_ok and (not pf_url or pdb_url == pf_url):
            want = ("parent", "db", "库里父行正文")                                         # C
        elif own_s not in (None, "FAIL") and links[own_s] == OWN:
            want = ("kept", None, "库里自己正文")                                           # D
        else:
            want = None
        got = None if meta is None else (meta["route"], meta.get("source"), out["笔记内容"])
        assert got == want, f"§9 穷举: {case}, 应为 {want}"
        recovered[want[1] or want[0] if want else "none"] += 1
    assert all(recovered.values()), f"§9 穷举每条路都要走到过(不然是空跑): {recovered}"

    # 两列都映 publish_url 的表(TGV_phase1 笔记链接→反馈链接、TXQ_phase1 链接→反馈链接, D-059 新名优先):
    # 比的必须是 transform 会写进 publish_url 的那个(在场的后者), 不是第一列(自审 #267)
    for proj in ("TXQ_phase1", "TGV_phase1"):
        pm = engine.load_mapping(proj)
        ucols = [k for k, v in pm["field_mapping"].items() if v == "publish_url"]
        ccol = next(k for k, v in pm["field_mapping"].items() if v == "raw_content")
        old_c, new_c = ucols[0], ucols[-1]
        assert len(ucols) == 2 and new_c == "反馈链接", f"§9 前提: {proj} 两列映 publish_url {ucols}"
        kw = dict(project_id=proj, content_col=ccol, title_col=None, url_cols=ucols, allowed_tables=frozenset())
        OLDL, NEWL = "https://xhslink.com/o/OLD", "https://xhslink.com/o/NEW"
        st = {f"{proj}_recK": {"raw_content": "旧帖正文", "title": None, "publish_url": OLDL}}
        both = {old_c: {"link": OLDL, "text": OLDL}, new_c: {"link": NEWL, "text": NEWL}}
        note, _, _ = engine.transform_row(pm, "recK", dict(both))
        assert note["publish_url"] == NEWL, "§9 前提: transform 新名优先"
        assert engine.recover_missing_body(dict(both), record_id="recK", pulled={}, stored=st.get, **kw)[1] is None, \
            f"§9 {proj}: 旧名列没清、新名列换了一篇 → 不留旧正文"
        only_new = {new_c: {"link": OLDL, "text": OLDL}}
        got = engine.recover_missing_body(only_new, record_id="recK", pulled={}, stored=st.get, **kw)[1]
        assert got and got["route"] == "kept", f"§9 {proj}: 改名之后只剩新名列、链接没变 → 照样留库里那份"
        parent_row = {new_c: {"link": "https://xhslink.com/o/P", "text": "P"}, ccol: "父行正文"}
        child_row = {old_c: {"link": "https://xhslink.com/o/C_old", "text": "x"},
                     new_c: {"link": "https://xhslink.com/o/P", "text": "P"},
                     "父记录": [{"type": "text", "record_ids": ["recP"], "text": "1"}]}
        assert engine.recover_missing_body(child_row, record_id="recC", pulled={"recP": parent_row},
                                           stored=lambda _n: None, **kw)[1] is None, \
            f"§9 {proj}: 子行会写进去的链接和父行一样(同一篇登记两次)→ 规则 A 不补"

    placeholder = {"父记录": [{"type": "text", "table_id": "tblBJS", "text_arr": []}]}
    assert engine.recover_missing_body(placeholder, record_id="recE", pulled={}, stored=never, **common)[1] is None, \
        "§9 空占位行(没链接)不碰、不读库"
    linked_no_url = _bjs_row("recN", parent="recP")["fields"]
    assert engine.recover_missing_body(linked_no_url, record_id="recN", pulled={"recP": parent["fields"]},
                                       stored=never, **common)[1] is None, \
        "§9 有父记录但没反馈链接(评论碎片之类)→ 不接: 判「本该是笔记」只看反馈链接(D-052)"
    assert engine.recover_missing_body(parent["fields"], record_id="recP", pulled={}, stored=never, **common)[1] is None, \
        "§9 自己有正文 → 不碰"

    titled = {"标题": "title", "正文": "raw_content", "链接": "publish_url"}
    t_out, t_meta = engine.recover_missing_body(
        {"链接": "https://x/k"}, record_id="r", project_id="T", content_col="正文", title_col="标题", url_cols="链接",
        pulled={}, stored={"T_r": {"raw_content": "库里正文", "title": "库里标题", "publish_url": "https://x/k"}}.get)
    assert t_out == {"链接": "https://x/k", "正文": "库里正文", "标题": "库里标题"} and t_meta["filled"] == ["正文", "标题"], \
        f"§9 有标题列的表: 标题也空就一并补 {titled}"
    t_out, _ = engine.recover_missing_body(
        {"链接": "https://x/k", "标题": "飞书里的新标题"}, record_id="r", project_id="T", content_col="正文",
        title_col="标题", url_cols="链接", pulled={}, stored={"T_r": {"raw_content": "库里正文", "title": "旧", "publish_url": "https://x/k"}}.get)
    assert t_out["标题"] == "飞书里的新标题", "§9 飞书里标题还在 → 不拿库里的旧标题盖"

    # transform 之后: 子行自己的链接 / 素人 / 指标, 父行的正文, 双留痕
    out, meta = engine.recover_missing_body(child["fields"], record_id="recC", pulled={"recP": parent["fields"]},
                                            stored=never, **common)
    note, metric, _ = engine.transform_row(m, "recC", out)
    engine.mark_recovered_body(note, meta)
    assert note["raw_content"] == _BODY and note["publish_url"] == "https://xhslink.cn/o/C" and note["account_id"] == "LX02"
    assert note["data_quality_flags"]["content_inherited"] is True
    assert note["raw_extra"]["_content_from_parent"] == {"record_id": "recP", "source": "feishu", "filled": ["笔记内容"]}
    assert "_content_inherited_from" not in note["raw_extra"], "§9 不占 D-052 的键(它的「沿用」要读)"
    kept_meta = {"route": "kept", "filled": ["笔记内容"]}
    kn = {"note_id": "x"}
    engine.mark_recovered_body(kn, kept_meta, {})
    assert kn["data_quality_flags"] == {"content_cleared_in_feishu": True} and kn["raw_extra"]["_content_kept_from_db"]

    # data_quality_flags 是 upsert 保护列: transform 这一轮一个旗子都判不出来就不写这一列(留库里旧值)。
    # 补正文的旗子要以库里那份为底, 不能把 synthetic / 控评来路冲掉(codex #267)
    bare, _, _ = engine.transform_row(MAPPING, "recK", {"正文": "库里正文"})
    assert "data_quality_flags" not in bare, "§9 前提: 没有状态列 / 维护情况的行 transform 不写旗子"
    stored_flags = {"synthetic": True, "synthetic_reason": "伪爆贴", "content_cleared_in_feishu": True}
    n1 = dict(bare)
    engine.mark_recovered_body(n1, kept_meta, stored_flags)
    assert n1["data_quality_flags"] == {"synthetic": True, "synthetic_reason": "伪爆贴",
                                        "content_cleared_in_feishu": True}, n1["data_quality_flags"]
    n2 = dict(bare)
    engine.mark_recovered_body(n2, {"route": "parent", "from": "recP", "source": "db", "filled": ["正文"]}, stored_flags)
    assert n2["data_quality_flags"] == {"synthetic": True, "synthetic_reason": "伪爆贴", "content_inherited": True}, \
        "§9 以库里那份为底; 上一晚的 content_cleared_in_feishu 按这一晚的路重写"
    n5 = dict(bare)
    engine.mark_recovered_body(n5, kept_meta, {"synthetic": True, "publish_time_future": "2027-01-01",
                                               "tier_unmapped": "已发布", "content_inherited": True, "paid_promoted": False})
    assert n5["data_quality_flags"] == {"synthetic": True, "paid_promoted": False, "content_cleared_in_feishu": True}, \
        f"§9 库里旧的每轮检出旗子(未来发布时间 / 状态没映上…)不带回来, 不然被当成这一轮的检出计数: {n5['data_quality_flags']}"
    n3 = dict(bare)
    engine.mark_recovered_body(n3, kept_meta, None)
    assert "data_quality_flags" not in n3 and n3["raw_extra"]["_content_kept_from_db"], \
        "§9 读不到库里的旗子 → 这一轮不写这一列(留库里旧值), 只在 raw_extra 留痕"
    n4 = {"note_id": "y", "data_quality_flags": {"paid_promoted": False}}
    engine.mark_recovered_body(n4, kept_meta, {"synthetic": True})
    assert n4["data_quality_flags"] == {"paid_promoted": False, "content_cleared_in_feishu": True}, \
        "§9 transform 这一轮写了旗子 → 用这一轮判出来的(全量), 不拿库里的旧值掺"

    q = _StoredQ({"N_a": {"raw_content": "a", "title": None, "publish_url": "u"}, "N_e": {"raw_content": ""}}, {"N_x"})
    assert engine.fetch_stored_body(q, "N_a")["raw_content"] == "a"
    assert engine.fetch_stored_body(q, "N_e") is None and engine.fetch_stored_body(q, "N_missing") is None
    assert engine.fetch_stored_body(q, "N_x") is None, "§9 读不到库 → None(不放宽)"
    assert engine.read_stored_note(q, "N_x") is engine.READ_FAILED and engine.read_stored_note(q, "N_missing") is None, \
        "§9 读不到和没有这篇要分得开(旗子: 没有 = 新篇从空开始, 读不到 = 这一轮不写)"

    # 端到端: 驱动真的 main()。子行排在父行前面也接得上; 正文清空的老笔记照常入库盖戳; 只有找不到父行的那条红
    import contextlib, io, json, logging, os, sys
    os.environ.setdefault("FEISHU_APP_ID", "x")
    os.environ.setdefault("FEISHU_APP_SECRET", "y")
    with_ids = _bjs_row("recC2", url="https://xhslink.cn/o/C2", parent="recP", kol="YQ04")
    with_ids["fields"].update({_ITEM: _BAD_ID, _VER: _UUID_B})    # §10 借这一趟: 稿件 ID 一格被改坏、一格是好的
    both_bad = {"record_id": "recP", "fields": dict(parent["fields"], **{_ITEM: _BAD_ID, _VER: _BAD_ID})}   # §10 父行两格都坏: 数的是行, 不是格
    rows = [with_ids,                                                                       # 父行之前
            both_bad,
            child,
            {"record_id": "recE", "fields": {"父记录": [{"type": "text", "table_id": "tblBJS", "text_arr": []}]}},
            cleared,
            orphan]
    saved = {k: getattr(engine, k) for k in (
        "begin_sync_run", "complete_sync_run", "FeishuClient", "get_supabase_client", "assert_db_schema_ready", "ensure_project_exists", "quarantine_record",
        "fetch_acknowledged_quarantine", "ensure_accounts_batch", "upsert_metrics_batch", "update_project_date_range",
        "fetch_all_pages", "upsert_notes_batch", "load_mapping")}
    saved_argv = sys.argv
    saved_gha = os.environ.get("GITHUB_ACTIONS")
    try:
        os.environ["GITHUB_ACTIONS"] = "true"      # §10 连 ::warning 那行一起看 (print 的, 另收在 cap["out"])
        m2 = dict(m)
        m2["sync_config"] = dict(m["sync_config"], feishu_table_id="tblBJS")
        cap: dict = {"quarantined": []}

        def run(dry: bool):
            qb = _StoredQ(dict(kept_db))
            class F:
                def __init__(self, *a, **k): pass
                def list_records(self, *a, **k): return iter(rows)
            engine.FeishuClient = F
            engine.get_supabase_client = lambda *a, **k: qb
            engine.assert_db_schema_ready = lambda *a, **k: None
            engine.begin_sync_run = lambda *a, **k: None
            engine.complete_sync_run = lambda *a, **k: None
            engine.ensure_project_exists = lambda *a, **k: None
            engine.quarantine_record = lambda sb, p, rid, *a, **k: cap["quarantined"].append(rid)
            engine.fetch_acknowledged_quarantine = lambda sb, p: set()
            engine.ensure_accounts_batch = lambda *a, **k: []
            engine.upsert_metrics_batch = lambda *a, **k: (0, [])
            engine.update_project_date_range = lambda *a, **k: None
            engine.load_mapping = lambda _p: m2

            def pages(b, order_by=None):
                asked = getattr(b, "asked", None)
                if asked is not None:      # D-058「没处理成的行库里有没有 note」: 照库里真有的答, 不然盖戳断言空跑
                    b.asked = None
                    return [{"note_id": i} for i in asked if i in kept_db]
                return []
            engine.fetch_all_pages = pages

            def up(sb, notes, dry_run=False, **_):
                cap["notes"] = notes
                return [n["note_id"] for n in notes]
            engine.upsert_notes_batch = up
            buf = io.StringIO()
            h = logging.StreamHandler(buf)
            engine.logger.addHandler(h)
            sys.argv = ["x", "BJS_phase2"] + (["--dry-run"] if dry else [])
            cap["notes"] = []
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = engine.main()
            cap["out"] = out.getvalue()
            engine.logger.removeHandler(h)
            log = buf.getvalue()
            return rc, json.loads(log.split("Done: ")[1].split("\n")[0]), cap["notes"], log, qb

        rc, st, notes, log, qb = run(dry=False)
        by = {n["note_id"]: n for n in notes}
        assert st["body_from_parent"] == 2 and st["body_kept_from_db"] == 1, st
        # 合成行没填曝光 / 阅读 / 互动 / 档位, 「要害字段整列空」那道闸每列各计一次错(D-056), 和本节无关, 扣掉再看
        assert st["errors"] - len(st["missing_capabilities"]) == 1 and st["quarantined"] == 2 and rc == 1, \
            f"§9 只剩找不到父行的那条计错(空占位不计): {st}"
        assert st["empty_placeholder"] == 1 and st["undeclared_absorbed"] == 0, f"§9 父记录已在 mapping 里声明: {st}"
        assert set(by) == {"BJS_phase2_recC2", "BJS_phase2_recP", "BJS_phase2_recC", "BJS_phase2_recK"}, sorted(by)
        assert by["BJS_phase2_recC2"]["raw_content"] == _BODY, "§9 子行排在父行前面也接得上(先拉全再处理)"
        assert by["BJS_phase2_recC2"]["account_id"] == "YQ04" and by["BJS_phase2_recC2"]["publish_url"].endswith("/C2")
        assert by["BJS_phase2_recK"]["raw_content"] == "库里这篇正文"
        assert by["BJS_phase2_recK"]["data_quality_flags"]["content_cleared_in_feishu"] is True
        assert all(n.get("last_seen_at") for n in notes), "§9 接上的 / 留库里那份的都照常盖戳(找不到父行的那条库里没有, 不挡对账)"
        assert sorted(cap["quarantined"]) == ["recE", "recO"], cap["quarantined"]
        assert "BJS_phase2_recK" in qb.asked_ids and "BJS_phase2_recP" not in qb.asked_ids, \
            f"§9 父行这一轮飞书里有正文就不读库: {qb.asked_ids}"
        assert "飞书里正文空了" in log
        c2 = by["BJS_phase2_recC2"]
        assert st["lineage_id_invalid"] == 2 and log.count("稿件 ID 格不是 UUID") == 1 and "BJS_phase2: 2 行" in log, \
            f"§10 main 要按项目出一行告警计数, 数的是行(父行两格都坏也只算一行): {st}"
        notes_ = [ln for ln in cap["out"].splitlines() if ln.startswith("::warning title=稿件 ID 格不是 UUID (BJS_phase2)::")]
        assert len(notes_) == 1 and "BJS_phase2: 2 行" in notes_[0], \
            f"§10 行照常入库、退出码不变, 得打成 Actions 注解才看得见: {cap['out']!r}"
        # 这一趟开着 GITHUB_ACTIONS = 公开日志 (12-08): 告警和注解只报计数和去哪查, record_id 一个都不打 (逐行的那几种也不打)
        where = f"raw_extra ? '{engine._LINEAGE_INVALID_KEY}'"
        assert where in log and where in notes_[0], "§10 公开日志: 告警和注解给去库里哪查"
        leaked = [r for r in ("recC2", "recP", "recK", "recE", "recO") if r in log + cap["out"]]
        assert not leaked, f"§10 公开日志不打 record_id: {leaked}"
        assert _BAD_ID not in log and _BAD_ID not in cap["out"], "§10 告警只报计数, 不回显格里的原值(日志是公开的)"
        # 本地跑 (不在 Actions 里) 照旧带 record_id, 好去飞书找到是哪几行
        os.environ.pop("GITHUB_ACTIONS", None)
        cap["quarantined"] = []
        _, _, _, log_local, _ = run(dry=False)
        os.environ["GITHUB_ACTIONS"] = "true"
        assert "['recC2', 'recP']" in log_local and _BAD_ID not in log_local, "§10 本地跑告警带 record_id, 不带格里的原值"
        assert "source_autowriter_item_id" not in c2 and c2["source_autowriter_version_id"] == _UUID_B \
            and c2["raw_extra"][engine._LINEAGE_INVALID_KEY] == {_ITEM: _BAD_ID}, "§10 坏的那格不写列、原值留痕, 好的那格照写"
        assert engine._LINEAGE_INVALID_KEY not in (by["BJS_phase2_recC"].get("raw_extra") or {}), \
            "§10 子行只接父行的正文, 不接父行的稿件 ID 格"

        cap["quarantined"] = []
        rc, st, notes, log, qb = run(dry=True)
        assert st["body_from_parent"] == 2 and st["body_kept_from_db"] == 0 and not [i for i in qb.asked_ids if i], \
            f"§9 dry-run 不读库: 只接得上这一轮飞书里的父行 {st} {qb.asked_ids}"
    finally:
        for k, v in saved.items():
            setattr(engine, k, v)
        sys.argv = saved_argv
        if saved_gha is None:
            os.environ.pop("GITHUB_ACTIONS", None)
        else:
            os.environ["GITHUB_ACTIONS"] = saved_gha

    src = Path(engine.__file__).read_text(encoding="utf-8")
    body = src[src.index("def main("):]
    i_rec = body.index("recover_missing_body(")
    i_tr = body.index("note, metric, undeclared = transform_row(")
    i_req = body.index("REQUIRED_NOTE_FIELDS =")
    assert i_rec < i_tr < i_req, "§9 先补正文、再 transform、再过缺必填闸"
    print("  §9 有链接缺正文: 父记录子行接父行正文(飞书优先、库里兜底, 同链接不接), 老笔记正文空了留库里那份、"
          "不计错照常盖戳; 空占位 / 没链接的不碰; dry-run 不读库 ✓")


# ── §10 稿件 ID 格被改坏 (2026-12-02) ────────────────────────────────────────────
_ITEM, _VER = "_source_autowriter_item_id", "_source_autowriter_version_id"
_UUID_A, _UUID_B = "00000000-0000-4000-8000-00000000000a", "00000000-0000-4000-8000-00000000000b"
_BAD_ID = "稿件一〔手改过〕"


def check_lineage_id_cells() -> None:
    fk = set(engine._LINEAGE_FK_COLS.values())
    key = engine._LINEAGE_INVALID_KEY

    def rest(n: dict) -> dict:      # 去掉稿件 ID 两列和坏值留痕之后的行
        out = {k: v for k, v in n.items() if k not in fk}
        out["raw_extra"] = {k: v for k, v in (n.get("raw_extra") or {}).items() if k != key}
        return out

    plain = _note(_row(**{"流量状态": "爆贴"}))
    ok = _note(_row(**{"流量状态": "爆贴", _ITEM: _UUID_A, _VER: [{"text": f" {_UUID_B} ", "type": "text"}]}))
    assert ok["source_autowriter_item_id"] == _UUID_A and ok["source_autowriter_version_id"] == _UUID_B, \
        "§10 合法值照旧原样写(富文本格展平、去首尾空白)"
    assert key not in (ok.get("raw_extra") or {}), "§10 合法值不留坏值痕"
    for form in (_UUID_A.upper(), _UUID_A.replace("-", ""), "{" + _UUID_A + "}"):
        assert _note(_row(**{_ITEM: form})).get("source_autowriter_item_id") == form, \
            f"§10 库认的写法今天进得了库, 不能新挡: {form[:9]}…"

    bad = _note(_row(**{"流量状态": "爆贴", _ITEM: _BAD_ID, _VER: _UUID_B}))
    assert "source_autowriter_item_id" not in bad, \
        "§10 坏值不写这一列, 而且是【不带这个键】: 写 None 会把库里写作台回填的值冲掉(这一列在 UPSERT_PROTECTED_COLS 里)"
    assert bad["source_autowriter_version_id"] == _UUID_B, "§10 两格各判各的"
    assert bad["raw_extra"][key] == {_ITEM: _BAD_ID}, "§10 原值留在 raw_extra._lineage_id_invalid, 按飞书列名"
    assert rest(bad) == rest(ok) == rest(plain) and bad["tier"] == "爆" and bad["raw_content"], \
        "§10 这一行其余内容和没有这两格的行一模一样"

    for cell in ("abc", _UUID_A[:-1], _UUID_A + "0", "urn:uuid:" + _UUID_A, f"{_UUID_A}, {_UUID_B}", "{" + _UUID_A, 12345,
                 [{"text": "改坏了", "type": "text"}]):
        n, _metric, und = engine.transform_row(MAPPING, "rec1", _row(**{_ITEM: cell, _VER: cell}))
        assert not fk & set(n), f"§10 不是 UUID 的值不许进 UUID 列: {cell!r}"
        assert n["raw_extra"][key] == {_ITEM: cell, _VER: cell}, "§10 留的是格里的原值(不是展平后的串)"
        assert rest(n) == rest(_note(_row())) and und == [], "§10 其余内容照常; 这两列仍是全局声明的, 不进 _undeclared"
    for cell in ("", "   ", None, []):
        n = _note(_row(**{_ITEM: cell}))
        assert not fk & set(n) and key not in (n.get("raw_extra") or {}), f"§10 空格 / 只有空白照旧: 不写, 也不算坏 {cell!r}"
    assert set(engine.UPSERT_PROTECTED_COLS) >= fk, "§10 「不带键 = 留库里的值」靠这两列在受保护名单里"
    print("  §10 稿件 ID 格: 合法值(含库认的大写 / 无连字符 / 花括号)照旧; 不是 UUID → 不带这一列 + 原值留 raw_extra + "
          "其余照常入库; 空格不算坏; main 按项目出一行告警 + Actions 注解(带 record_id, 按行计数; §9 那一趟) ✓")


def check_quarantine_retry():
    from unittest.mock import patch

    def failure(code):
        error = RuntimeError("private-row")
        error.code = code
        return error

    args = (None, "demo", "row", {}, ["body"])
    writer = engine._QuarantineWriter(retry_budget=2)
    with patch.object(engine.time, "sleep") as pause, patch.object(engine, "quarantine_record") as write:
        write.side_effect = [failure("503"), False, failure(502), True, failure("504")]
        assert writer.write(*args, reason="missing") is None
        assert write.call_args_list[0] == write.call_args_list[1]
        assert writer.write(*args, reason="missing") is True
        try:
            writer.write(*args, reason="missing")
        except RuntimeError:
            pass
        else:
            raise AssertionError("retry budget exhausted")
        assert pause.call_count == 2 and write.call_count == 5
        for code, row, count in [(400, "row", 1), (503, "", 1), (504, "row", 3)]:
            write.reset_mock()
            write.side_effect = failure(code)
            try:
                engine._QuarantineWriter().write(None, "demo", row, {}, ["body"], reason="missing")
            except RuntimeError:
                pass
            else:
                raise AssertionError("must propagate permanent or exhausted failure")
            assert write.call_count == count

    # D-235: PostgREST 自己回的 503 / 504 带的是它的错误码 (PGRST000-003), 不是 HTTP 码; httpx 超时 / 断线没有 code。
    # 这些是 Supabase 侧最常见的瞬时故障, 以前一律只试 1 次。永久错误 (PGRST116、SQLSTATE) 照旧 1 次就抛。
    import httpx
    from postgrest.exceptions import APIError

    def pg(code):
        return APIError({"code": code, "message": "private-row", "details": None, "hint": None})

    transient = [pg("PGRST000"), pg("PGRST001"), pg("PGRST002"), pg("PGRST003"),
                 httpx.ReadTimeout("private-row"), httpx.ConnectError("private-row")]
    for exc in transient:
        with patch.object(engine.time, "sleep"), patch.object(engine, "quarantine_record") as write:
            write.side_effect = [exc, True]
            assert engine._QuarantineWriter().write(*args, reason="missing") is True and write.call_count == 2, \
                f"§0 瞬时故障 {type(exc).__name__} {getattr(exc, 'code', '')} 要重试"
    for exc in (pg("PGRST116"), pg("23514"), pg("PGRST204")):
        with patch.object(engine.time, "sleep") as pause, patch.object(engine, "quarantine_record") as write:
            write.side_effect = [exc, True]
            try:
                engine._QuarantineWriter().write(*args, reason="missing")
            except APIError:
                pass
            else:
                raise AssertionError(f"§0 永久错误 {exc.code} 不该重试")
            assert write.call_count == 1 and not pause.called, exc.code
    with patch.object(engine.time, "sleep"), patch.object(engine, "quarantine_record") as write:
        write.side_effect = [pg("PGRST002")] * 3
        try:
            engine._QuarantineWriter().write(*args, reason="missing")
        except APIError:
            pass
        else:
            raise AssertionError("§0 试满 3 次要抛")
        assert write.call_count == 3
    print("  §0 隔离写入: 代理层 5xx / PostgREST 503·504 (PGRST000-003) / httpx 超时断线 重试, 永久错误 1 次就抛, 共享预算 ✓")


class _QuarantineDB:
    """假的隔离表: 按真表的唯一键 (project, record, reason) 去重, 冲突不动、只回新插进去的行; record 为空的可以并存。"""

    def __init__(self, rows=(), read_error=None):
        self.rows = [dict(r, quarantine_id=i) for i, r in enumerate(rows)]
        self.read_error, self.reads, self.writes = read_error, 0, 0

    def schema(self, name):
        assert name == "truth_vault"
        return self

    def table(self, name):
        assert name == "undeclared_fields_quarantine"
        return _QuarantineQuery(self)


class _QuarantineQuery:
    def __init__(self, db):
        self.db, self.project, self.row, self.span = db, None, None, (0, 0)

    def select(self, cols):
        assert {"quarantine_id", "feishu_record_id", "reason"} <= {c.strip() for c in cols.split(",")}, cols
        return self

    def eq(self, col, value):
        assert col == "project_id"
        self.project = value
        return self

    def order(self, *_a, **_k): return self

    def range(self, start, end):
        self.span = (start, end + 1)
        return self

    def upsert(self, row, *, on_conflict, ignore_duplicates):
        assert on_conflict == "project_id,feishu_record_id,reason" and ignore_duplicates is True
        self.row = row
        return self

    def execute(self):
        db = self.db
        if self.row is None:
            db.reads += 1
            if db.read_error:
                raise db.read_error
            hit = [dict(r) for r in db.rows if r["project_id"] == self.project]
            return types.SimpleNamespace(data=hit[slice(*self.span)])
        db.writes += 1
        key = ("project_id", "feishu_record_id", "reason")
        if self.row["feishu_record_id"] and any(all(r[k] == self.row[k] for k in key) for r in db.rows):
            return types.SimpleNamespace(data=[])
        db.rows.append(dict(self.row, quarantine_id=len(db.rows)))
        return types.SimpleNamespace(data=[db.rows[-1]])


def check_quarantine_known_rows():
    """早就在表里的隔离行不再一行发一个请求: 结果 (回的 True / False、表里最后的行) 和一行一行写完全一样, 请求少了。"""
    from unittest.mock import patch

    def row(rid, reason="missing_required:raw_content", pid="demo", **kw):
        return dict({"project_id": pid, "feishu_record_id": rid, "reason": reason, "status": "pending"}, **kw)

    seeded = [row(f"r{i}") for i in range(1500)]              # 跨过一页 (1000 行), 第二页的也要认得
    seeded += [row("acked", status="reviewed"), row("r1", pid="other"), row("only_other", pid="other"), row(None)]
    # (record_id, reason): 一页内 / 第二页 / 人认领过的 / 同一条记录换了 reason / 只在别的项目有 / 没有 record_id 两次 / 新的、当晚又来一次
    miss, new = "missing_required:raw_content", "undeclared_fields:新列"
    asks = [("r1", miss), ("r1400", miss), ("acked", miss), ("r1", new), ("only_other", miss), (None, miss), (None, miss),
            ("fresh", miss), ("fresh", miss)]

    def run(db, writer):
        got = [writer.write(db, "demo", rid, {"x": 1}, ["c"], reason=reason) for rid, reason in asks]
        return got, [(r["project_id"], r["feishu_record_id"], r["reason"], r["status"]) for r in db.rows]

    class _OneByOne:                                          # 以前的写法: 每一行都发
        def write(self, sb, pid, rid, fields, cols, *, reason):
            return engine.quarantine_record(sb, pid, rid, fields, cols, reason=reason)
    old_db, new_db = _QuarantineDB(seeded), _QuarantineDB(seeded)
    old, new_ = run(old_db, _OneByOne()), run(new_db, engine._QuarantineWriter())
    assert old == new_, f"§0b 结果要和一行一行写一样: {old[0]} / {new_[0]}"
    assert new_[0] == [False, False, False, True, True, True, True, True, False], new_[0]
    assert (old_db.writes, new_db.writes) == (9, 6) and new_db.reads == 3, \
        f"§0b 早就在表里的 3 行不该再发请求, 已有的键只读一次 (2 页 + 翻到空页): {new_db.writes} / {new_db.reads}"
    # 读不到已有的键: 照旧一行一行写, 只试读一次, 结果一样; 公开日志不带报错正文
    broken = _QuarantineDB(seeded, read_error=RuntimeError("private-row"))
    with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}), patch.object(logging.getLogger("_common"), "warning") as warn:
        assert run(broken, engine._QuarantineWriter()) == old
    assert broken.writes == 9 and broken.reads == 1, (broken.writes, broken.reads)
    text = " ".join(map(str, warn.call_args.args))
    assert warn.call_count == 1 and "一行一行写" in text and "private-row" not in text, text
    print("  §0b 早就在表里的隔离行不再发请求: 回的结果和表里的行跟一行一行写一样 (跨页 / 认领过的 / 换 reason / 别的项目 / "
          "没 record_id); 读不到就照旧写 ✓")


# ── §11 继承分支的隔离写入抛了不中断整个项目 (D-235) ────────────────────────────────────────
class _CallsInTry:
    """main 里每个 quarantine_writer.write(...) 调用都要落在某个 try 的 body 里 (被 except 接住)。"""

    def __init__(self):
        self.calls: list[tuple[int, bool]] = []

    def visit(self, node, in_try=False):
        if isinstance(node, ast.Try):
            for child in node.body:
                self.visit(child, True)
            for child in node.handlers + node.orelse + node.finalbody:
                self.visit(child, in_try)
            return
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "write"
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "quarantine_writer"):
            self.calls.append((node.lineno, in_try))
        for child in ast.iter_child_nodes(node):
            self.visit(child, in_try)


def check_quarantine_write_failure_contained() -> None:
    import contextlib, io, json, logging, os, sys
    from unittest.mock import patch
    import httpx

    tree = ast.parse(Path(engine.__file__).read_text(encoding="utf-8"))
    main_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    v = _CallsInTry()
    v.visit(main_fn)
    assert len(v.calls) >= 2, f"§11 前提: main 里该有继承和缺必填两处隔离写入: {v.calls}"
    outside = [ln for ln, ok in v.calls if not ok]
    assert not outside, f"§11 main 里第 {outside} 行的 quarantine_writer.write 不在 try 里: 一次写失败会穿出循环、整个项目当晚中断"

    # 行为: 抖音行找不到上一行文案 → 隔离; 隔离写入抛 httpx.ReadTimeout (重试用完) → 这一行计错, 后面的行照常入库
    m = {"project_id": "INH_phase1", "platform": "xiaohongshu",
         "field_mapping": {"正文": "raw_content", "方向": "_direction_raw"},
         "content_inherit_from_previous_row": {"when": {"方向": "抖音"}, "platform_override": "douyin"},
         "sync_config": {"feishu_app_token": "app_fake", "feishu_table_id": "tbl_fake"}}
    rows = [{"record_id": "recD", "fields": {"方向": "抖音"}},                       # 没有上一行 → inherit_parent_not_found
            {"record_id": "recX", "fields": {"正文": "小红书正文正文正文", "方向": "别的"}},
            {"record_id": "recY", "fields": {"正文": "另一篇正文正文正文", "方向": "别的"}}]

    class F:
        def __init__(self, *a, **k): pass
        def list_records(self, *a, **k): return iter(rows)

    cap: dict = {"notes": [], "writes": 0}

    def boom(self, *a, **k):
        cap["writes"] += 1
        raise httpx.ReadTimeout("private-row")

    def up(_sb, notes, dry_run=False, **_):
        cap["notes"] = [n["note_id"] for n in notes]
        return set(cap["notes"])

    stubs = dict(FeishuClient=F, get_supabase_client=lambda *a, **k: _Chain(), assert_db_schema_ready=lambda *a, **k: None,
                 begin_sync_run=lambda *a, **k: None, complete_sync_run=lambda *a, **k: None,
                 ensure_project_exists=lambda *a, **k: None, fetch_acknowledged_quarantine=lambda *a: set(),
                 fetch_previous_inheritance=lambda *a: {}, ensure_accounts_batch=lambda *a, **k: [],
                 upsert_metrics_batch=lambda *a, **k: (0, []), update_project_date_range=lambda *a, **k: None,
                 fetch_all_pages=lambda *a, **k: [], upsert_notes_batch=up, load_mapping=lambda _p: m,
                 _detect_missing_core_columns=lambda *a, **k: [], _detect_missing_capabilities=lambda *a, **k: [],
                 _current_tiers=lambda *a, **k: {}, risk_source_columns=lambda *a, **k: {},
                 prepare_content_layer=lambda *a, **k: True)
    buf = io.StringIO()
    h = logging.StreamHandler(buf)
    engine.logger.addHandler(h)
    try:
        with patch.multiple(engine, **stubs), patch.object(engine._QuarantineWriter, "write", boom), \
             patch.object(sys, "argv", ["x", "INH_phase1"]), \
             patch.dict(os.environ, {"FEISHU_APP_ID": "x", "FEISHU_APP_SECRET": "y", "GITHUB_ACTIONS": "true"}), \
             contextlib.redirect_stdout(io.StringIO()):
            rc = engine.main()
    finally:
        engine.logger.removeHandler(h)
    log = buf.getvalue()
    st = json.loads(log.split("Done: ")[1].split("\n")[0])
    assert cap["writes"] == 1, f"§11 前提: 抖音行该走继承失败 → 隔离写入那条路: {cap}"
    assert sorted(cap["notes"]) == ["INH_phase1_recX", "INH_phase1_recY"], f"§11 后面的行要照常入库: {cap['notes']}"
    assert st["total"] == 3 and st["errors"] >= 1 and st["quarantined"] == 0 and rc == 1, \
        f"§11 写失败的那行计错、不算隔离成功, 整轮红但跑完: {st}"
    assert "一行没处理成: ReadTimeout" in log and "private-row" not in log and "recD" not in log, \
        "§11 公开日志只打类名, 不打 record_id / 报错正文"
    assert "inherit_parent_not_found" not in log, "§11 写失败的那行不算进公开日志的隔离个数"
    print("  §11 继承分支的隔离写入都在 try 里 (AST); 写失败那行计错、后面的行照常入库、Done 行照出, 公开日志只打类名 ✓")


def main() -> int:
    check_quarantine_retry()
    check_quarantine_known_rows()
    check_future_publish_time()
    check_cleared_status()
    check_unmapped_status_flag()
    check_flip_plan()
    check_flip_block()
    check_current_tiers_batched()
    check_wiring()
    check_reuse_previous_inheritance()
    check_missing_body_recovery()
    check_lineage_id_cells()
    check_quarantine_write_failure_contained()
    print("\ncheck_ingest_guards: 12 节全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
