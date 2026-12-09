#!/usr/bin/env python3
"""老帖的发布时间被往后挪 → 同步这一轮留库里的值 (12-09)。

12-09 夜跑: 3 个项目 12 篇九到十一月的帖, 飞书里的「发布时间」被改成了 12-08 / 12-09, 链接也都换了, 同步照写: 指标按 24h 档写进
metric_snapshots (盖掉同一档的行), era_tag / projects.end_date 跟着挪, 冻结前标过的篇落到闸三冻结日之后, GATE3 红。事后核下来
这 12 篇都按同一行换上的重发帖看, 当晚只看飞书分不出, 能分的只有帖子 ID。
闸 (sync_feishu_notes_to_truth_vault.plan_publish_time_hold / apply_publish_time_hold): 库里已有、库里 publish_time 不空的篇,
飞书的发布时间比库里晚 ≥ 3 天、库里在新发布时间之前就有一行指标不全是 0 的快照、现在挂的帖子 ID (24 位十六进制前 8 位 = 创建时刻,
同 workbench_v1 块 4) 不是新发布时间前一天之内或之后建的 (认不出也算) → 这一轮 publish_time 不写 (upsert_notes_batch 的 hold),
指标快照按库里的值算档, 飞书现在的值记在 raw_extra._publish_time_held。链接换没换不作数 (换了的另计 publish_time_held_link_changed)。
飞书改成未来日期 (D-091 置空) 的, 库里不空就留 (publish_time_held_future); 新日期过去 ≥3 天还在留的另计 publish_time_held_long。
往前挪、挪不到 3 天、新篇、库里是空的、之前没快照或快照全是 0 的照常写; 帖子 ID 是新日期前后建的 (重发) 照常写, 计
publish_time_newer_post。读库 / 读快照失败 → 那一批留库里的值、单独计、只告警; 库里的值读不到的篇的指标快照, 这一轮真插进去的
新篇照写, 别的不写、计 metrics_dropped_pt_unknown。

断行为不断源码 (D-051): §1–§3 纯函数 / 假读库; §4 真 postgrest-py 发请求 (check_batch_upsert_columns 的假 HTTP), 按 PostgREST 的
columns= 落进一个字典库; §5 驱动真的 main() 两晚, 公开日志 (GITHUB_ACTIONS=true) 和本地各跑一遍; 只有 §6 (接线位置) 读源码。
夹具全是编的 (T_PTHOLD 项目、rec_fake_pt_* 记录、example.invalid 链接、按日期拼出来的 24 位十六进制帖子 ID),
日期都按「现在」往前推, 哪天跑都一样。

  §1 判据: 晚 ≥ 3 天 (正好 3 天算) → 挪了, 链接不看; 晚 2 天 23 小时 / 往前挪 / 哪一边是空的 / 认不出 → 没挪。飞书带 +00:00、
     库里不带时区, 按同一个 UTC 时刻比。重发: 帖子 ID 建于飞书新日期前 1 天之内或之后 (正好 1 天算), 比的是新日期不是库里的旧日期。
     帖子 ID 的创建时刻: publish_url → raw_extra 顶层四个键 → _undeclared 下四个键, 取第一个; 抖音帖、认出来的时刻不像真的 → 没有。
  §2 读库: 只读这一轮带发布时间 (或被夹掉的未来日期) 的篇, ≤100 一批; 只给候选 (挪了的) 读快照, ≤100 一批、带 collected_at 上限;
     快照要在飞书的新发布时间之前、指标不全是 0 才算; 12-09 那种 (短链接换成另一条短链接、作品ID 还是九月的) 留, 计 link_changed;
     帖子 ID 比库里的旧日期晚、可还是九月建的 → 留 (不是重发); 帖子 ID 是新日期前后建的 → newer_post、不读它的快照;
     改成未来日期、库里不空 → 留 (future), 库里是空的照常; 新日期过去 ≥3 天还在留 → long;
     读发布时间失败 → 那一批全进 unverified (库里的值 None); 读快照失败 → 那一批候选进 unverified (库里的值照带); dry-run 不读库。
  §3 改这一轮要写的: 留下的篇 publish_time 换回库里的值, 有证据的在 raw_extra 记飞书的值; 指标快照的档和 hours 按库里的值重算
     (老帖是 final, 不是 24h); 库里的值读不到的篇的指标快照挪进 plan["unknown_metrics"]; 别的篇一个字不动; 回的 hold 只有 publish_time。
  §4 写库: 留下的篇请求里没有 publish_time (columns= 里也没有、逐行兜底也没有), 库里的值不动, 别的列照写; 和 content_format
     恢复留的 raw_extra 合在一起两列都不发; 留下的篇里库里没有的新篇照常整行插进去, 插进去的 note_id 回给 inserted。
  §5 main() 两晚: 第 0 晚入库九月的老帖; 第 1 晚飞书改成昨天 / 未来 / 五天前 → Done 行 publish_time_held 4 (换了链接 1、未来 1、
     留了 ≥3 天 1)、errors 0、退出码 0、公开日志「项目代号 篇数」的 ::warning (不带 note_id / record_id), 本地带 note_id; 库里
     publish_time 没动 (改成未来的也没被 NULL 盖掉)、raw_extra 记了飞书的值、指标快照档是 final; 快照全是 0 的、往前挪的、新篇、
     帖子 ID 是新的 (Done publish_time_newer_post 1) 照常写。读快照失败 → publish_time_hold_unverified 4、errors 0、退出码 0、
     ::warning; 读发布时间失败 → 库里已有的都不挪、新篇照常插入且指标快照照写、别的 7 条不写 (Done metrics_dropped_pt_unknown 7)。
     dry-run 不读库、绿。
  §6 接线: 在 content_format 恢复之后、写 notes / 指标之前; hold 和 content_format 恢复的合在一起传; 新插进去的篇的指标快照在
     写 notes 之后、写指标之前放回去; publish_time 不进 UPSERT_PROTECTED_COLS (它是飞书映射的列, 靠 hold 按篇留)。

反证 (改坏之后必须变红; 本文件实跑的标了「实跑」):
  ① 判据回到「链接变了就放行」(12-09 的写法)            → §2 / §5 的 link_changed 那几篇被放行, 红 (实跑于本 PR 的复核: 拿上一版
                                                          sync 脚本跑本文件)
  ② main 不把 hold 传给 upsert_notes_batch       → §4 库里的 publish_time 被挪走, 红 (实跑: hold=None)
  ③ 不重算指标快照的档                          → §3 老帖的档成了 24h, 红 (实跑: 换掉 engine._derive_metric_window)
  ④ 不认帖子 ID (post_created_at 永远回 None)       → §2 重发那篇被留, 红 (实跑: 换掉 engine.post_created_at)
  ⑤ 重发按库里的旧日期比 (12-09 第一版)              → §2 九月建的帖被放行, 红 (实跑: 换掉 engine.is_newer_post)
  读快照不分批 / 快照读失败当成「没快照」放行 / 读发布时间失败当成「新篇」放行 / 公开日志打 note_id → §2 / §5 红

跑法: cd scripts && python check_publish_time_hold.py
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sync_feishu_notes_to_truth_vault as engine
from check_batch_upsert_columns import _Client as _PgClient
from check_direction_switch import _DbRec, _apply, _ignore

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)


def _naive(dt: datetime) -> str:
    """库里 TIMESTAMP 列 PostgREST 回的样子: 不带时区的 UTC。"""
    return dt.astimezone(timezone.utc).replace(tzinfo=None).isoformat()


def _feishu(dt: datetime) -> str:
    """parse_feishu_date 给的样子: 带 +00:00。"""
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


SEP = NOW - timedelta(days=95)          # 老帖本来的发布时间
DEC = NOW - timedelta(days=1)           # 飞书改成的「昨天」
URL = "https://example.invalid/p/1"


# ── §1 判据 ─────────────────────────────────────────────────────────────────
def check_rule() -> None:
    f = engine.publish_time_moved_later
    assert f(_naive(SEP), _feishu(DEC)), "§1 往后挪 94 天 → 挪了"
    assert f(_naive(SEP), _feishu(SEP + timedelta(days=3))), "§1 正好 3 天算"
    assert not f(_naive(SEP), _feishu(SEP + timedelta(days=3) - timedelta(hours=1))), "§1 2 天 23 小时不算"
    assert not f(_naive(DEC), _feishu(SEP)), "§1 往前挪照常写"
    assert not f(None, _feishu(DEC)) and not f(_naive(SEP), None), "§1 哪一边是空的都不算"
    assert not f("不是时间", _feishu(DEC)) and not f(_naive(SEP), "不是时间"), "§1 认不出不算"
    # 时区: 库里不带时区 = UTC; 飞书 +08:00 写的同一个时刻不算挪
    assert not f(_naive(SEP), (SEP + timedelta(days=2)).astimezone(timezone(timedelta(hours=8))).isoformat())
    g = engine.is_newer_post
    assert g(DEC - timedelta(hours=3), _feishu(DEC)), "§1 帖子 ID 建于新日期前 3 小时 → 重发"
    assert g(DEC - timedelta(days=1), _feishu(DEC)), "§1 正好前 1 天算重发"
    assert not g(DEC - timedelta(days=1, hours=1), _feishu(DEC)), "§1 前 1 天 1 小时不算"
    assert not g(SEP + timedelta(days=4), _feishu(DEC)), "§1 九月建的帖 (比库里的旧日期晚) 也不是十二月发的"
    assert not g(None, _feishu(DEC)) and not g(DEC, None), "§1 没有帖子 ID / 日期认不出 → 不算重发"
    print("  §1 判据: 晚 ≥3 天就算挪 (链接不看); 2 天 23 小时 / 往前 / 空 / 认不出都照常; 时区按 UTC 比; "
          "重发 = 帖子 ID 建于新日期前 1 天之内或之后 ✓")


def _xid(at: datetime, tail: str = "0" * 16) -> str:
    """编一个帖子 ID: 前 8 位是 at 的 unix 秒 (十六进制), 后 16 位随便。"""
    return f"{int(at.timestamp()):08x}{tail}"


def check_post_id() -> None:
    f = engine.post_created_at
    at = SEP + timedelta(hours=7)
    want = at.replace(microsecond=0)
    assert f({"publish_url": f"https://example.invalid/explore/{_xid(at)}?x=1"}) == want, "§1b 链接里的 ID"
    assert f({"raw_extra": {"作品ID": f"{_xid(at)} ← https://example.invalid/s"}}) == want, "§1b 作品ID「ID ← 短链」"
    assert f({"raw_extra": {"_undeclared": {"笔记ID": _xid(at)}}}) == want, "§1b _undeclared 下的也认"
    assert f({"publish_url": "https://example.invalid/s/abc", "raw_extra": {"作品ID": _xid(DEC), "笔记ID": _xid(at)}}) == want, \
        "§1b 顶层先 笔记ID 后 作品ID (同 workbench_v1 块 4)"
    assert f({"platform": "douyin", "raw_extra": {"作品ID": _xid(at)}}) is None, "§1b 抖音帖不认"
    assert f({"raw_extra": {"作品ID": "f" * 24}}) is None, "§1b 时刻不像真的 (比现在晚) → 没有"
    assert f({"raw_extra": {"作品ID": "0" * 24}}) is None, "§1b 时刻不像真的 (1970) → 没有"
    assert f({"publish_url": URL, "raw_extra": {"作品ID": "", "x": _xid(at)}}) is None, "§1b 别的键不认"
    assert f({"raw_extra": "不是字典"}) is None and f({}) is None
    print("  §1b 帖子 ID: 链接 → 顶层四个键 → _undeclared, 前 8 位 = 创建时刻; 抖音 / 时刻不像真的 / 别的键 → 没有 ✓")


# ── §2 读库 ─────────────────────────────────────────────────────────────────
class _Q:
    """够 plan_publish_time_hold 用的假 query: 记 table / select / eq / in_ / lt。"""

    def __init__(self, table: str):
        self.table, self.sel, self.eqs, self.ids, self.upper = table, "", {}, None, None

    def schema(self, _s):
        return self

    def select(self, sel, *_a, **_k):
        self.sel = sel
        return self

    def eq(self, col, val):
        self.eqs[col] = val
        return self

    def in_(self, _col, vals):
        self.ids = list(vals)
        return self

    def lt(self, col, val):
        self.upper = (col, val)
        return self


class _SB:
    def schema(self, _s):
        return self

    def table(self, name):
        return _Q(name)


class _FakeDB:
    """notes / metric_snapshots 两张表 (字典), 记下每次读的 (表, 那一批 id 数, lt); fail = {(表, 第几次读)}。"""

    def __init__(self, notes: dict, snaps: list[dict], fail: set | None = None):
        self.notes, self.snaps, self.fail, self.log = notes, snaps, fail or set(), []

    def pages(self, q, page_size=1000, order_by=None):
        assert order_by in ("note_id", "snapshot_id"), f"§2 fetch_all_pages 要按唯一列翻页: {order_by}"
        k = sum(1 for t, *_ in self.log if t == q.table)
        self.log.append((q.table, len(q.ids or []), q.upper))
        if (q.table, k) in self.fail:
            raise RuntimeError("库挂了 (test)")
        if q.table == "notes":
            assert "publish_time" in q.sel and "publish_url" in q.sel and q.eqs.get("project_id"), q.sel
            return [self.notes[i] for i in q.ids if i in self.notes]
        assert q.table == "metric_snapshots" and q.upper and q.upper[0] == "collected_at", q.upper
        return [s for s in self.snaps if s["note_id"] in q.ids and s["collected_at"] < q.upper[1]]


def _snap(nid: str, at: datetime, **vals) -> dict:
    row = {"snapshot_id": f"snap_fake_{nid}_{at:%m%d%H}", "note_id": nid, "collected_at": _naive(at)}
    row.update({c: vals.get(c) for c in engine._SNAPSHOT_VALUE_COLS})
    return row


def _pn(nid: str, pt, url=URL) -> dict:
    n = {"note_id": nid, "project_id": "T_PTHOLD", "raw_content": "正文", "publish_url": url, "reads": 5}
    if pt is not None:
        n["publish_time"] = pt
    return n


def _with_pages(db: _FakeDB, fn):
    saved = engine.fetch_all_pages
    engine.fetch_all_pages = db.pages
    lg, level = engine.logger, engine.logger.level
    lg.setLevel(logging.CRITICAL)          # 读失败的 warning 是故意的
    try:
        return fn()
    finally:
        engine.fetch_all_pages = saved
        lg.setLevel(level)


def _stored(nid: str, pt: datetime | None, url=URL) -> dict:
    return {"note_id": nid, "publish_time": None if pt is None else _naive(pt), "publish_url": url}


def check_plan() -> None:
    LATE = NOW - timedelta(days=5)          # 飞书的新日期已经过去 5 天
    FUT = NOW + timedelta(days=5)           # 飞书改成了未来 (transform_row 置空、旗子里留原值)
    stored = {i: _stored(i, SEP) for i in ("a", "b", "c", "d", "e", "f", "p", "q", "s", "t", "L")}
    stored["d"] = _stored("d", DEC)
    stored["h"] = _stored("h", None)
    stored["hf"] = _stored("hf", None)
    stored["r"] = _stored("r", SEP, url="https://example.invalid/s/AAA")
    snaps = [_snap("a", SEP + timedelta(days=5), reads=40),           # 挪之前就有数据 → 留
             _snap("b", SEP + timedelta(days=5), reads=0, comments_count=0),   # 全是 0 → 照常写
             _snap("c", DEC + timedelta(hours=2), reads=40),          # 新发布时间之后才有的 → 照常写
             _snap("f", SEP + timedelta(days=5), reads=40),           # 有数据, 链接换了、没有帖子 ID → 留 (拿不准不挪)
             _snap("p", SEP + timedelta(days=5), reads=40),           # 有数据, 可现在的帖 ID 是新的 → 照常写 (不读快照)
             _snap("q", SEP + timedelta(days=5), reads=40),           # 帖 ID 就是库里那天建的 → 照留
             _snap("r", SEP + timedelta(days=5), reads=40),           # 12-09 那种: 短链换短链、作品ID 还是九月的 → 留
             _snap("s", SEP + timedelta(days=5), reads=40),           # 帖 ID 比库里的日期晚 4 天, 还是九月 → 留
             _snap("L", SEP + timedelta(days=5), reads=40)]           # 新日期过去 5 天还在留 → long
    future = dict(_pn("t", None), data_quality_flags={"publish_time_future": _feishu(FUT)})
    future["publish_time"] = None
    future_empty = dict(_pn("hf", None), data_quality_flags={"publish_time_future": _feishu(FUT)})
    future_empty["publish_time"] = None
    pending = [_pn("a", _feishu(DEC)), _pn("b", _feishu(DEC)), _pn("c", _feishu(DEC)),
               _pn("d", _feishu(SEP)),                                   # 往前挪
               _pn("e", _feishu(SEP + timedelta(days=2))),               # 挪 2 天
               _pn("f", _feishu(DEC), url="https://example.invalid/p/9"),
               _pn("g", _feishu(DEC)),                                   # 新篇
               _pn("h", _feishu(DEC)),                                   # 库里是空的
               _pn("x", None),                                           # 这一轮没发布时间: 不读
               dict(_pn("p", _feishu(DEC)), raw_extra={"作品ID": _xid(DEC - timedelta(hours=3))}),
               dict(_pn("q", _feishu(DEC)), raw_extra={"作品ID": _xid(SEP + timedelta(hours=20))}),
               dict(_pn("r", _feishu(DEC), url="https://example.invalid/s/BBB"),
                    raw_extra={"作品ID": f"{_xid(SEP - timedelta(hours=5))} ← https://example.invalid/s/AAA"}),
               dict(_pn("s", _feishu(DEC)), raw_extra={"作品ID": _xid(SEP + timedelta(days=4))}),
               future, future_empty,
               _pn("L", _feishu(LATE))]
    db = _FakeDB(stored, snaps)
    st = _with_pages(db, lambda: engine.plan_publish_time_hold(_SB(), "T_PTHOLD", pending, dry_run=False))
    want_held = {k: _naive(SEP) for k in ("a", "q", "f", "r", "s", "t", "L")}
    assert st["held"] == want_held and st["unverified"] == {}, f"§2 留下的: {sorted(st['held'])}"
    assert st["incoming"] == {**{k: _feishu(DEC) for k in ("a", "q", "f", "r", "s")}, "t": _feishu(FUT), "L": _feishu(LATE)}, \
        f"§2 incoming 只留真留下的 (未来的记旗子里的原值): {st['incoming']}"
    assert st["newer_post"] == {"p"}, f"§2 帖子 ID 是新日期前后建的 → 照常写: {st['newer_post']}"
    assert st["link_changed"] == {"f", "r"}, f"§2 换了链接、照样留的另计 (12-09 那种也在里面): {st['link_changed']}"
    assert st["future"] == {"t"}, f"§2 改成未来、库里不空 → 留; 库里是空的照常: {st['future']}"
    assert st["long"] == {"L"}, f"§2 新日期过去 ≥3 天还在留 → long: {st['long']}"
    assert [(t, n) for t, n, _lt in db.log] == [("notes", 15), ("metric_snapshots", 8)], \
        f"§2 只读带发布时间 / 未来日期的篇, 只给候选 a b c f q r s L 读快照 (p 是重发、t 是未来, 不读): {db.log}"
    assert db.log[1][2] == ("collected_at", _naive(DEC)), f"§2 快照读带 collected_at 上限 (不带时区的 UTC): {db.log[1]}"
    # 反证 ④: 不认帖子 ID → p 也被留
    saved = engine.post_created_at
    engine.post_created_at = lambda _n: None
    try:
        st4 = _with_pages(_FakeDB(stored, snaps), lambda: engine.plan_publish_time_hold(_SB(), "T_PTHOLD", pending,
                                                                                        dry_run=False))
    finally:
        engine.post_created_at = saved
    assert "p" in st4["held"] and not st4["newer_post"], "§2 反证 ④ 没变红"
    # 反证 ⑤: 重发按库里的旧日期比 (12-09 第一版: 创建时刻 ≥ 库里的日期 + 1 天) → 九月建的 s 被放行
    saved = engine.is_newer_post
    engine.is_newer_post = lambda created, _inc: created is not None and created >= SEP + timedelta(days=1)
    try:
        st5 = _with_pages(_FakeDB(stored, snaps), lambda: engine.plan_publish_time_hold(_SB(), "T_PTHOLD", pending,
                                                                                        dry_run=False))
    finally:
        engine.is_newer_post = saved
    assert "s" not in st5["held"] and "s" in st5["newer_post"], "§2 反证 ⑤ 没变红"

    # 分批: 250 篇都挪了 → 读发布时间 3 批、读快照 3 批, 每批 ≤ 100
    ids = [f"n{i:03d}" for i in range(250)]
    db = _FakeDB({i: _stored(i, SEP) for i in ids}, [_snap(i, SEP + timedelta(days=1), reads=1) for i in ids])
    st = _with_pages(db, lambda: engine.plan_publish_time_hold(_SB(), "T_PTHOLD", [_pn(i, _feishu(DEC)) for i in ids],
                                                               dry_run=False))
    assert len(st["held"]) == 250 and [n for _t, n, _l in db.log] == [100, 100, 50, 100, 100, 50], \
        f"§2 ≤100 一批: {[(t, n) for t, n, _l in db.log]}"

    # 读发布时间第 2 批失败 → 那 100 篇进 unverified (库里的值 None), 别的批照判
    db = _FakeDB({i: _stored(i, SEP) for i in ids}, [_snap(i, SEP + timedelta(days=1), reads=1) for i in ids],
                 fail={("notes", 1)})
    st = _with_pages(db, lambda: engine.plan_publish_time_hold(_SB(), "T_PTHOLD", [_pn(i, _feishu(DEC)) for i in ids],
                                                               dry_run=False))
    assert set(st["unverified"]) == set(ids[100:200]) and all(v is None for v in st["unverified"].values()), \
        "§2 读发布时间失败的那一批全进 unverified、库里的值不知道"
    assert set(st["held"]) == set(ids[:100] + ids[200:]), "§2 别的批照判"
    # 读快照第 1 批失败 → 那一批候选进 unverified (库里的值照带)
    db = _FakeDB({i: _stored(i, SEP) for i in ids}, [], fail={("metric_snapshots", 0)})
    st = _with_pages(db, lambda: engine.plan_publish_time_hold(_SB(), "T_PTHOLD", [_pn(i, _feishu(DEC)) for i in ids],
                                                               dry_run=False))
    assert set(st["unverified"]) == set(ids[:100]) and set(st["unverified"].values()) == {_naive(SEP)}, \
        "§2 读快照失败那一批不许当成「没快照」放行"
    assert st["held"] == {}, "§2 别的批没快照 → 照常写"
    # dry-run: 不读库
    db = _FakeDB(stored, snaps)
    st = _with_pages(db, lambda: engine.plan_publish_time_hold(_SB(), "T_PTHOLD", pending, dry_run=True))
    assert db.log == [] and st["held"] == {} and st["unverified"] == {} and not st["newer_post"], "§2 dry-run 不读库、不留"
    print("  §2 读库: 只读带发布时间的篇、只给候选读快照 (带上限), ≤100 一批; 快照要在新发布时间之前且不全是 0; 换了链接照留 "
          "(12-09 那种在内, 另计); 帖子 ID 是新日期前后建的照常写, 九月建的照留 (反证 ④ ⑤); 改成未来不拿 NULL 盖; "
          "≥3 天还在留另计; 读失败那一批进 unverified (不放行); dry-run 不读 ✓")


# ── §3 改这一轮要写的 ─────────────────────────────────────────────────────────
def check_apply() -> None:
    plan = {"held": {"a": _naive(SEP)}, "unverified": {"u": _naive(SEP), "z": None},
            "incoming": {"a": _feishu(DEC), "u": _feishu(DEC), "z": _feishu(DEC)}}
    notes = [_pn(i, _feishu(DEC)) for i in ("a", "u", "z", "k")]
    notes[0]["raw_extra"] = {"作品ID": "keep"}
    before_k = copy.deepcopy(notes[3])
    metrics = []
    for n in notes:
        hrs, win = engine._derive_metric_window(n["publish_time"])
        metrics.append({"note_id": n["note_id"], "window_label": win, "hours_since_publish": hrs, "reads": 5,
                        "source": "feishu_import"})
    assert {m["window_label"] for m in metrics} == {"24h"}, "§3 前提: 按飞书的值算是 24h"
    hold = engine.apply_publish_time_hold(notes, metrics, plan)
    by = {n["note_id"]: n for n in notes}
    assert hold == {"a": engine._PT_HOLD_COLS, "u": engine._PT_HOLD_COLS, "z": engine._PT_HOLD_COLS}, hold
    assert engine._PT_HOLD_COLS == frozenset({"publish_time"})
    assert by["a"]["publish_time"] == _naive(SEP) and by["u"]["publish_time"] == _naive(SEP), "§3 换回库里的值"
    assert by["a"]["raw_extra"] == {"作品ID": "keep", "_publish_time_held": _feishu(DEC)}, \
        f"§3 有证据的记飞书的值, 别的键不动: {by['a']['raw_extra']}"
    assert "_publish_time_held" not in (by["u"].get("raw_extra") or {}), "§3 没查成的不记 (不是证据)"
    assert by["z"]["publish_time"] == _feishu(DEC), "§3 库里的值读不到的: 这一份不改 (列由 hold 留住)"
    assert by["k"] == before_k, "§3 别的篇一个字不动"
    mby = {m["note_id"]: m for m in metrics}
    hrs, win = engine._derive_metric_window(_naive(SEP))
    assert win == "final" and mby["a"]["window_label"] == "final" and mby["a"]["hours_since_publish"] == hrs, \
        f"§3 老帖的档按库里的值算 (final, 不是 24h): {mby['a']}"
    assert mby["u"]["window_label"] == "final", "§3 没查成、库里的值读到了的也按库里的值算"
    assert "z" not in mby and [m["note_id"] for m in plan["unknown_metrics"]] == ["z"], \
        "§3 库里的值读不到 → 指标快照先放一边 (plan[unknown_metrics]), 写完 notes 再看是不是新插进去的"
    assert mby["k"]["window_label"] == "24h", "§3 别的篇的档不动"
    assert engine.apply_publish_time_hold(notes, metrics, {"held": {}, "unverified": {}, "incoming": {}}) == {}
    # 反证 ③: 不重算档 → 老帖的档还是 24h
    notes2 = [_pn("a", _feishu(DEC))]
    m2 = [{"note_id": "a", "window_label": "24h", "hours_since_publish": 24}]
    saved = engine._derive_metric_window
    engine._derive_metric_window = lambda _pt: (24, "24h")
    try:
        engine.apply_publish_time_hold(notes2, m2, {"held": {"a": _naive(SEP)}, "unverified": {}, "incoming": {}})
    finally:
        engine._derive_metric_window = saved
    assert m2[0]["window_label"] == "24h", "§3 反证没变红"
    print("  §3 改: publish_time 换回库里的值、有证据的记飞书的值; 指标快照按库里的值算档 (final); 库里的值读不到的快照先放一边; "
          "别的篇不动; 不重算就是 24h (反证 ③) ✓")


# ── §4 写库 (真 postgrest-py) ─────────────────────────────────────────────────
def check_upsert() -> None:
    db: dict = {}
    night0 = [dict(_pn("a", _naive(SEP)), raw_extra={"k": 0}), dict(_pn("k", _naive(SEP)), raw_extra={"k": 0})]
    rec = _DbRec(db)
    engine.upsert_notes_batch(_PgClient(rec), night0)
    _apply(db, rec)
    night1 = [dict(_pn("a", _naive(SEP)), raw_extra={"k": 1}, reads=9),           # 已经被 apply 换回库里的值
              dict(_pn("k", _feishu(DEC)), raw_extra={"k": 1}),                   # 别的篇照常挪 (没被留)
              dict(_pn("n", _feishu(DEC)), raw_extra={"k": 1})]                   # 新篇, 也在 hold 里 (读库失败那种)
    hold = {"a": engine._PT_HOLD_COLS, "n": engine._PT_HOLD_COLS}
    rec = _DbRec(db)
    ins: set = set()
    written = engine.upsert_notes_batch(_PgClient(rec), night1, hold=hold, inserted=ins)
    assert written == {"a", "k", "n"}, written
    assert ins == {"n"}, f"§4 inserted 只回这一轮真插进去的新篇 (a 库里已有): {ins}"
    for q in rec.requests:
        ids = {r["note_id"] for r in q["rows"]}
        if "a" in ids and not _ignore(q):
            assert "publish_time" not in (q["columns"] or []) and all("publish_time" not in r for r in q["rows"]), \
                f"§4 a 的请求不许带 publish_time (columns= 里有就是写 NULL): {q['columns']}"
    _apply(db, rec)
    assert db["a"]["publish_time"] == _naive(SEP) and db["a"]["reads"] == 9 and db["a"]["raw_extra"] == {"k": 1}, \
        f"§4 a 的 publish_time 留着、别的列照写: {db['a']}"
    assert db["k"]["publish_time"] == _feishu(DEC), "§4 没留的照常写"
    assert db["n"]["publish_time"] == _feishu(DEC) and db["n"]["raw_extra"] == {"k": 1}, \
        f"§4 hold 里的新篇照常整行插进去 (先插那一步): {db.get('n')}"
    # 和 content_format 恢复的 raw_extra 合在一起: 两列都不发
    rec = _DbRec(db)
    row = dict(_pn("a", _naive(SEP)), raw_extra={"k": 2}, reads=11)
    engine.upsert_notes_batch(_PgClient(rec), [row], hold={"a": engine._CF_HOLD_COLS | engine._PT_HOLD_COLS})
    _apply(db, rec)
    assert db["a"]["raw_extra"] == {"k": 1} and db["a"]["publish_time"] == _naive(SEP) and db["a"]["reads"] == 11, db["a"]
    # 逐行兜底: 批被拒 → 单行请求也不带 publish_time
    rec = _DbRec(db, fail_batch=True)
    engine.upsert_notes_batch(_PgClient(rec), [dict(_pn("a", _feishu(DEC)), reads=12)], hold={"a": engine._PT_HOLD_COLS})
    singles = [r for q in rec.requests if q["columns"] is None and not _ignore(q) for r in q["rows"]]
    assert singles and all("publish_time" not in r for r in singles), "§4 逐行兜底发的也是去掉 publish_time 的那一份"
    # 反证 ②: 不传 hold → a 的 publish_time 被挪走
    rec = _DbRec(db)
    engine.upsert_notes_batch(_PgClient(rec), [dict(_pn("a", _feishu(DEC)), reads=13)])
    tmp = json.loads(json.dumps(db))
    _apply(tmp, rec)
    assert tmp["a"]["publish_time"] == _feishu(DEC), "§4 反证没变红"
    print("  §4 写库: 留下的篇请求里没有 publish_time (columns= / 逐行兜底都没有), 库里不动、别的列照写; 和 raw_extra 一起留; "
          "hold 里的新篇整行插入、回给 inserted; 不传 hold 就被挪走 (反证 ②) ✓")


# ── §5 main() 两晚 ──────────────────────────────────────────────────────────
_PID = "T_PTHOLD"
_MAP = {"project_id": _PID, "platform": "xiaohongshu",
        "field_mapping": {"文案": "raw_content", "标题": "title", "发布时间": "publish_time", "链接": "publish_url",
                          "阅读": "reads"},
        "project_specific_fields_to_raw_extra": ["作品ID"],
        "sync_config": {"feishu_app_token": "app_fake", "feishu_table_id": "tbl_fake"}}
RID = {k: f"rec_fake_pt_{k}" for k in ("old", "zero", "relink", "earlier", "new", "repost", "future", "stale")}
LATE = NOW - timedelta(days=5)          # 飞书改成的「五天前」(新日期过去 ≥3 天还在留)
FUT = NOW + timedelta(days=5)           # 飞书改成的未来日期 (transform_row 按 D-091 置空)


def _nid(k: str) -> str:
    return engine.make_note_id(_PID, RID[k])


def _ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def _rows(night: int) -> dict:
    """第 0 晚: 七篇九月 (earlier 是十二月); 第 1 晚: old / zero / relink / repost 改成昨天 (relink 换了链接、没有帖子 ID;
    repost 链接没变、可「作品ID」换成昨天建的那条)、future 改成五天后、stale 改成五天前、earlier 改回九月、多一篇新的。"""
    pt = SEP if night == 0 else DEC
    rows = {"old": {"发布时间": _ms(pt), "链接": URL},
            "zero": {"发布时间": _ms(pt), "链接": "https://example.invalid/p/z"},
            "relink": {"发布时间": _ms(pt), "链接": "https://example.invalid/p/r" + ("2" if night else "")},
            "earlier": {"发布时间": _ms(DEC if night == 0 else SEP), "链接": "https://example.invalid/p/e"},
            "repost": {"发布时间": _ms(pt), "链接": "https://example.invalid/p/s",
                       "作品ID": _xid(DEC - timedelta(hours=2) if night else SEP + timedelta(hours=3))},
            "future": {"发布时间": _ms(FUT if night else SEP), "链接": "https://example.invalid/p/f"},
            "stale": {"发布时间": _ms(LATE if night else SEP), "链接": "https://example.invalid/p/t"}}
    if night:
        rows["new"] = {"发布时间": _ms(DEC), "链接": "https://example.invalid/p/n"}
    return rows


class _Read(_Q):
    def __getattr__(self, _name):
        return lambda *a, **k: self

    @property
    def not_(self):
        return self


class _Hybrid:
    """main 用的库: 读交给假 fetch_all_pages; upsert 走真 postgrest-py + 假 HTTP 录下来。"""

    def __init__(self, rec):
        self.rec = rec

    def schema(self, name):
        hy = self

        class _S:
            def table(self, t):
                class _T:
                    def select(self, sel, *a, **k):
                        return _Read(t).select(sel)

                    def upsert(self, rows, **k):
                        return _PgClient(hy.rec).schema(name).table(t).upsert(rows, **k)
                return _T()

            def rpc(self, *a, **k):
                raise AssertionError("§5 main: 这里不该调 rpc (账本已打桩)")
        return _S()


def _main_night(db: dict, snaps: list[dict], night: int, *, public: bool, fail: str = "", dry: bool = False):
    rec = _DbRec(db)
    metrics: list[dict] = []

    def pages(q, page_size=1000, order_by=None):
        if not isinstance(q, _Read):
            return []
        guard_read = q.sel == "note_id, publish_time, publish_url" or q.sel.startswith("snapshot_id, note_id, collected_at")
        if q.table == fail and guard_read:
            raise RuntimeError(f"库挂了 (test): {_nid('old')}")
        if q.table == "notes" and q.sel == "note_id, publish_time, publish_url":
            return [{"note_id": i, "publish_time": db[i].get("publish_time"), "publish_url": db[i].get("publish_url")}
                    for i in q.ids if i in db]
        if q.table == "metric_snapshots":
            return [s for s in snaps if s["note_id"] in q.ids and s["collected_at"] < q.upper[1]]
        return []

    class F:
        def __init__(self, *a, **k):
            pass

        def list_records(self, *a, **k):
            return iter([{"record_id": RID[k], "fields": {"文案": "正文正文", "标题": "t", "阅读": 30 + night, **f}}
                         for k, f in _rows(night).items()])

    def upsert_metrics(_sb, ms, **k):
        if not k.get("dry_run"):
            metrics.extend(copy.deepcopy(ms))
        return len(ms), []

    stubs = dict(
        FeishuClient=F, get_supabase_client=lambda *a, **k: _Hybrid(rec), assert_db_schema_ready=lambda *a, **k: None,
        begin_sync_run=lambda *a, **k: engine.LEDGER_MISSING, complete_sync_run=lambda *a, **k: None,
        ensure_project_exists=lambda *a, **k: None, quarantine_record=lambda *a, **k: None,
        fetch_acknowledged_quarantine=lambda *a, **k: set(), upsert_metrics_batch=upsert_metrics,
        update_project_date_range=lambda *a, **k: None, fetch_all_pages=pages, load_mapping=lambda _p: _MAP,
        resolve_feishu_tables=lambda *a, **k: [{"app_token": "app_fake", "table_id": "tbl_fake", "view_id": None}],
        _detect_missing_capabilities=lambda *a, **k: [], _detect_missing_core_columns=lambda *a, **k: [],
        prepare_content_layer=lambda *a, **k: True)
    saved = {k: getattr(engine, k) for k in stubs}
    saved_argv, out, buf = sys.argv, io.StringIO(), io.StringIO()
    handlers, level = engine.logger.handlers, engine.logger.level
    engine.logger.handlers = [logging.StreamHandler(buf)]
    engine.logger.setLevel(logging.INFO)
    keys = ("FEISHU_APP_ID", "FEISHU_APP_SECRET", "GITHUB_ACTIONS", "TV_SCHEDULED_RUN", "GITHUB_STEP_SUMMARY")
    env = {k: os.environ.get(k) for k in keys}
    try:
        for k, v in stubs.items():
            setattr(engine, k, v)
        os.environ.update(FEISHU_APP_ID="x", FEISHU_APP_SECRET="y")
        for k in ("GITHUB_ACTIONS", "TV_SCHEDULED_RUN", "GITHUB_STEP_SUMMARY"):
            os.environ.pop(k, None)
        if public:
            os.environ["GITHUB_ACTIONS"] = "true"
        sys.argv = ["x", _PID] + (["--dry-run"] if dry else [])
        with contextlib.redirect_stdout(out):
            rc = engine.main()
    finally:
        for k, v in saved.items():
            setattr(engine, k, v)
        for k, v in env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        engine.logger.handlers, engine.logger.level = handlers, level
        sys.argv = saved_argv
    _apply(db, rec)
    text = buf.getvalue() + out.getvalue()
    done = json.loads(text.split("Done: ")[1].split("\n")[0])
    return rc, done, text, {m["note_id"]: m for m in metrics}, rec


def _night0() -> tuple[dict, list[dict]]:
    db: dict = {}
    rc, done, _t, _m, _r = _main_night(db, [], 0, public=False)
    assert rc == 0 and done["errors"] == 0 and done["publish_time_held"] == 0, f"§5 第 0 晚要绿: {done}"
    assert str(db[_nid("old")]["publish_time"]).startswith(SEP.strftime("%Y-%m-%dT%H")), db[_nid("old")]
    snaps = [_snap(_nid("old"), SEP + timedelta(days=6), reads=30), _snap(_nid("zero"), SEP + timedelta(days=6), reads=0),
             _snap(_nid("relink"), SEP + timedelta(days=6), reads=30), _snap(_nid("repost"), SEP + timedelta(days=6), reads=30),
             _snap(_nid("stale"), SEP + timedelta(days=6), reads=30)]
    return db, snaps


_HELD = ("old", "relink", "future", "stale")      # 第 1 晚留库里的值的四篇


def check_main() -> None:
    texts = {}
    for public in (True, False):
        db, snaps = _night0()
        before = json.loads(json.dumps(db))
        rc, done, text, metrics, _rec = _main_night(db, snaps, 1, public=public)
        texts[public] = (rc, done)
        assert rc == 0 and done["errors"] == 0, f"§5 留下了只告警、不红: rc={rc} {done}"
        assert (done["publish_time_held"], done["publish_time_held_link_changed"], done["publish_time_held_future"],
                done["publish_time_held_long"], done["publish_time_hold_unverified"]) == (4, 1, 1, 1, 0), done
        assert done["publish_time_newer_post"] == 1 and done["metrics_dropped_pt_unknown"] == 0, done
        for k in _HELD:
            row = db[_nid(k)]
            assert row["publish_time"] == before[_nid(k)]["publish_time"], f"§5 {k} 的 publish_time 没动: {row['publish_time']}"
            assert row["raw_extra"].get("_publish_time_held"), f"§5 {k} 的 raw_extra 记了飞书的值: {row['raw_extra']}"
            assert metrics[_nid(k)]["window_label"] == "final", f"§5 {k} 的指标快照按库里的值算档: {metrics[_nid(k)]}"
        assert db[_nid("old")]["raw_extra"]["_publish_time_held"].startswith(DEC.strftime("%Y-%m-%dT%H"))
        assert db[_nid("future")]["raw_extra"]["_publish_time_held"].startswith(FUT.strftime("%Y-%m-%dT%H")), \
            "§5 改成未来的: 记的是飞书的原值, 库里的值没被 NULL 盖掉"
        assert db[_nid("old")]["reads"] == 31 and db[_nid("relink")]["publish_url"].endswith("/p/r2"), "§5 别的列照写 (链接也写)"
        for k in ("zero", "new", "repost"):
            assert str(db[_nid(k)]["publish_time"]).startswith(DEC.strftime("%Y-%m-%dT%H")), f"§5 {k} 照常写: {db[_nid(k)]}"
            assert "_publish_time_held" not in (db[_nid(k)].get("raw_extra") or {}), k
            assert metrics[_nid(k)]["window_label"] == "24h", f"§5 {k} 的档按飞书的值: {metrics[_nid(k)]}"
        assert str(db[_nid("earlier")]["publish_time"]).startswith(SEP.strftime("%Y-%m-%dT%H")), "§5 往前挪照常写"
        warn = [ln for ln in text.splitlines() if "留库里的值：" in ln]
        head = f"发布时间往后挪，留库里的值：{_PID} 4（其中换了链接 1、改成未来日期 1）。"
        assert warn and all(head in ln for ln in warn), f"§5 告警那一行要有「项目代号 篇数」: {warn}"
        long_ = [ln for ln in text.splitlines() if "发布时间留了 3 天以上：" in ln]
        assert long_ and all(f"发布时间留了 3 天以上：{_PID} 1。" in ln for ln in long_), f"§5 留了很久的单列一行: {long_}"
        newer = [ln for ln in text.splitlines() if "帖子 ID 是新的 (重发), 照常写" in ln]
        assert len(newer) == 1 and f"照常写：{_PID} 1" in newer[0], f"§5 帖子 ID 是新的那一行「项目代号 篇数」: {newer}"
        if public:
            assert any(ln.startswith(f"::warning title=发布时间往后挪、留库里的值 ({_PID})::") for ln in warn), warn
            assert any(ln.startswith(f"::warning title=发布时间留了 3 天以上 ({_PID})::") for ln in long_), long_
            assert "rec_fake_pt" not in text, "§5 公开日志里出现了 record_id / note_id"
        else:
            assert "::warning" not in text and _nid("old") in "\n".join(warn), "§5 本地跑带 note_id (守卫不是空转)"
            assert _nid("stale") in "\n".join(long_) and _nid("repost") in newer[0], "§5 本地跑带 note_id"
    assert texts[True] == texts[False], f"§5 公开 / 本地两遍的退出码和 Done 行要一样 (只换打印): {texts}"

    # 读快照失败 → 候选 (old、zero、relink、stale) 先留库里的值、告警不红 (D-053 / D-055 那两道闸拿读不动的库跑 main() 要绿);
    # 改成未来的不用读快照, 照留
    for public in (True, False):
        db, snaps = _night0()
        before = json.loads(json.dumps(db))
        rc, done, text, metrics, _rec = _main_night(db, snaps, 1, public=public, fail="metric_snapshots")
        assert rc == 0 and done["errors"] == 0 and done["publish_time_hold_unverified"] == 4 \
            and done["publish_time_held"] == 1, f"§5 读快照失败: 告警不红、unverified 4: rc={rc} {done}"
        for k in ("old", "zero", "relink", "stale", "future"):
            assert db[_nid(k)]["publish_time"] == before[_nid(k)]["publish_time"], f"§5 读快照失败: {k} 不挪"
            assert metrics[_nid(k)]["window_label"] == "final", f"§5 读快照失败: {k} 的档按库里的值"
        if public:
            assert f"::warning title=发布时间往后挪的闸没查成 ({_PID})::" in text and "rec_fake_pt" not in text, text
            assert "::error" not in text, "§5 读快照失败只告警"
            assert f"{_PID}: 发布时间往后挪的闸这一轮没查成" in text and "4 篇先留库里的发布时间" in text, text
        else:
            assert _nid("old") in text, "§5 本地跑带 note_id"

    # 读发布时间失败 → 库里已有的都不挪; 新篇照常插入、指标快照照写 (插的就是飞书的日期); 别的 7 条这一晚不写、计数
    for public in (True, False):
        db, snaps = _night0()
        before = json.loads(json.dumps(db))
        rc, done, text, metrics, _rec = _main_night(db, snaps, 1, public=public, fail="notes")
        assert rc == 0 and done["errors"] == 0 and done["publish_time_hold_unverified"] == 8, f"§5 读发布时间失败: {done}"
        assert all(db[_nid(k)]["publish_time"] == before[_nid(k)]["publish_time"]
                   for k in ("old", "zero", "relink", "earlier", "repost", "future", "stale")), \
            "§5 读发布时间失败: 库里已有的都不挪 (往前挪的、重发的也等下一轮)"
        assert str(db[_nid("new")]["publish_time"]).startswith(DEC.strftime("%Y-%m-%dT%H")), "§5 新篇照常整行插入"
        assert sorted(metrics) == [_nid("new")] and metrics[_nid("new")]["window_label"] == "24h", \
            f"§5 新插进去的新篇指标快照照写 (按飞书的日期): {sorted(metrics)}"
        assert done["metrics_dropped_pt_unknown"] == 7 and done["metrics_skipped_fk"] == 0, \
            f"§5 别的 7 条这一晚不写, Done 行看得见: {done}"
        assert done["upserted"] == 8, done
        if public:
            assert "rec_fake_pt" not in text, "§5 公开日志里出现了 record_id / note_id"

    # dry-run: 不读库、绿
    db, snaps = _night0()
    rc, done, text, metrics, rec = _main_night(db, snaps, 1, public=True, dry=True)
    assert rc == 0 and done["publish_time_held"] == 0 and rec.requests == [], f"§5 dry-run: {done}"
    print("  §5 main() 两晚: 老帖留库里的值 (Done publish_time_held 4: 换了链接 1、未来 1、≥3 天 1; 绿、::warning 只有代号和篇数, "
          "本地带 note_id), 档 final, 未来日期不拿 NULL 盖; 全是 0 / 往前 / 新篇 / 帖子 ID 是新的照常; 读快照失败只告警、不挪; "
          "读发布时间失败都不挪、新篇照插且快照照写、别的计 metrics_dropped_pt_unknown; dry-run 不读 ✓")


# ── §6 接线 ─────────────────────────────────────────────────────────────────
def check_wiring() -> None:
    src = Path(engine.__file__).read_text(encoding="utf-8")
    body = src[src.index("def main("):]
    i_cf = body.index("restore_content_format(sb, mapping, pending_notes, seen_cols, dry_run=args.dry_run)")
    i_plan = body.index("plan_publish_time_hold(sb, mapping[\"project_id\"], pending_notes, dry_run=args.dry_run)")
    i_apply = body.index("apply_publish_time_hold(pending_notes, pending_metrics, pt)")
    i_up = body.index("written_ids = upsert_notes_batch(sb, pending_notes, dry_run=args.dry_run, hold=note_hold, "
                      "inserted=inserted_new)")
    i_back = body.index("pending_metrics.extend(pt_back)")
    i_met = body.index("upsert_metrics_batch(")
    assert i_cf < i_plan < i_apply < i_up < i_back < i_met, \
        "§6 在 content_format 恢复之后、写 notes / 指标之前; 新插进去的篇的指标快照在两次写之间放回去"
    seg = body[i_apply:i_up]
    assert "note_hold = dict(cf_hold)" in seg and "note_hold[nid] = note_hold.get(nid, frozenset()) | cols" in seg, \
        "§6 两种留列按篇合在一起"
    assert "publish_time" not in engine.UPSERT_PROTECTED_COLS, "§6 publish_time 是飞书映射的列, 不进名单 (D-122), 靠 hold 按篇留"
    assert engine.PUBLISH_TIME_HOLD_MIN_DAYS == 3
    print("  §6 接线: content_format 恢复之后、写库之前; 两种留列合在一起; 新篇的快照写 notes 之后放回; "
          "publish_time 不进 UPSERT_PROTECTED_COLS ✓")


def main() -> int:
    check_rule()
    check_post_id()
    check_plan()
    check_apply()
    check_upsert()
    check_main()
    check_wiring()
    print("\ncheck_publish_time_hold: 6 节 + §1b 全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
