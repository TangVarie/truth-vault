#!/usr/bin/env python3
"""夜跑三个脚本 (入库 / 评论 / 通道 1) 的公开日志只打项目代号和个数 (W-69 接新表前, 12-08)。

TV 仓库和它的 Actions 日志都是公开的。mask_secrets 只盖密钥, 盖不住 note_id / record_id、客户表里没声明的列名、
格子里的字, 也盖不住 PostgREST 的报错正文 (23514 / 23502 的 details 是「Failing row contains (…)」= 整行)。
GITHUB_ACTIONS=true 时这三个脚本只打代号、个数、异常类名 + code; 名单在库里私下查, 或本地跑 (本地照旧全打)。

断行为不断源码 (D-051): 假飞书 + 假 PostgREST 链跑真的 main() / 写库函数。夹具全是编的:
rec_fake_* / smp_fake_* / FAKECOL_zz91 / FAKECELL_text_7731 / example.invalid。每一段跑两遍 ——
GITHUB_ACTIONS=true 断言这些字一个都不出现、个数出现; 不在 Actions 里断言它们照旧打出来 (守卫不是空转),
两边的退出码 / 返回值 / Done 行一样 (只换打印, 行为不变)。

  §1 入库 main() 真跑: 未声明列 (末尾汇总 · 核心列消失那条改名提示 · 风控来源列那条)、隔离按 reason 一行个数、
     逐行异常只打类名、补正文的逐行告警、稿件 ID 格不是 UUID、爆贴门槛对不上、content_format 恢复没读到库、绊线、
     正文留库里、对账消失的名单。
  §2 入库 --dry-run: [dry-run] upsert 只出一行总数; 整批 tier 翻转被挡不打名单。
  §3 写库失败: 23514 (details 带整行) 打进 accounts / notes (含留列的新篇) / metric_snapshots 三条批写和读库一篇、
     探内容层, 公开日志只有 APIError code=23514 和个数。
  §4 没接住的异常: install_public_excepthook 只打类名 + code, 退出码照旧 1; 三个脚本入口都装了 (子进程真跑)。
  §5 评论 main() --dry-run: 找不到了的评论、整条清空、巡查评论格认不出只打个数; comment_order 写失败的异常文字不带 note_id。
  §6 通道 1: 大批首推闸 (日志 + step summary) 不打名单; 放行后插入失败只打类名 + code; --dry-run 不逐篇打;
     回收和没轮到的不打 note_id / 样本 id; 预检失败的异常文字只有类名 + code。

反证 (改坏之后必须变红, 12-08 实跑):
  ① 末尾「运营新加了 N 个未声明列」改回打列名               → §1 红
  ② upsert_notes_batch 的 dry-run 改回逐篇打                → §2 红
  ③ notes 批写失败那行 warning 改回 %s exc                  → §3 红
  ④ 拿掉入库脚本入口的 install_public_excepthook            → §4 红
  ⑤ report_bulk_first_push 的名单改回 " ".join(new)          → §6 红

跑法: cd scripts && python check_public_log.py
"""
from __future__ import annotations

import contextlib
import io
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from postgrest.exceptions import APIError

import _common as c
import sync_comments_from_raw_extra as cm
import sync_feishu_notes_to_truth_vault as engine
import sync_truth_vault_baokuan_to_sanshengliubu as ssll

HERE = Path(__file__).resolve().parent
PID = "SPX_phase1"                 # 真 mapping (规则、声明列都是真的); 表里的行全是编的
TBL = "tbl_fake_0001"
CELL = "FAKECELL_text_7731"
FAKE = ("rec_fake_", "smp_fake_", "FAKECOL_zz91", "FAKECELL_", "example.invalid", "Failing row", "Traceback")


def _api_error() -> APIError:
    """PostgREST 拒一行时的样子: details 是整行 (正文、id、链接)。"""
    return APIError({"message": 'new row for relation "notes" violates check constraint "fake_check"', "code": "23514",
                     "details": f"Failing row contains ({PID}_rec_fake_001, {CELL}, https://example.invalid/p/1).",
                     "hint": None})


class _Q:
    """假 PostgREST 链: 什么方法都回自己; execute 照 fail 回空或抛 23514。table_ 给假 fetch_all_pages 分派用。"""

    def __init__(self, fail: bool = False):
        self.fail, self.table_ = fail, None

    def schema(self, _name):
        return _Q(self.fail)

    def table(self, name):
        self.table_ = name
        return self

    def execute(self):
        if self.fail:
            raise _api_error()
        return SimpleNamespace(data=[], count=0)

    def __getattr__(self, _name):
        return lambda *a, **k: self


def _run(fn, *, public: bool, env: dict | None = None):
    """跑 fn, 收下三个脚本的日志 + stdout + stderr。回 (返回值或抛出的异常, 全部文字)。
    public=True 照 Actions 里跑; 否则按本地跑 —— 真 CI 上 GITHUB_ACTIONS=true 是继承来的, 这里显式摘掉。"""
    buf, out, err = io.StringIO(), io.StringIO(), io.StringIO()
    h = logging.StreamHandler(buf)
    saved_log = [(lg, lg.handlers[:], lg.level) for lg in (engine.logger, cm.logger, ssll.logger)]
    for lg, _, _ in saved_log:
        lg.handlers = [h]
        lg.setLevel(logging.INFO)
    saved_env = dict(os.environ)
    for k in ("GITHUB_ACTIONS", "TV_SCHEDULED_RUN", "GITHUB_STEP_SUMMARY"):
        os.environ.pop(k, None)
    os.environ.update({"FEISHU_APP_ID": "synthetic", "FEISHU_APP_SECRET": "synthetic", **(env or {}),
                       **({"GITHUB_ACTIONS": "true"} if public else {})})
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                ret = fn()
            except Exception as exc:      # noqa: BLE001 —— 抛出来的异常文字也算打出去的
                ret = exc
    finally:
        for lg, hs, lv in saved_log:
            lg.handlers, lg.level = hs, lv
        os.environ.clear()
        os.environ.update(saved_env)
    text = buf.getvalue() + out.getvalue() + err.getvalue() + (str(ret) if isinstance(ret, Exception) else "")
    return ret, text


def _both(where: str, fn, public_must: tuple, local_must: tuple, env: dict | None = None):
    """公开跑一遍、本地跑一遍; 公开那遍一个假字都不许有、个数要有; 本地那遍假字要照旧打出来。回 (公开, 本地) 的返回值。"""
    rp, tp = _run(fn, public=True, env=env)
    rl, tl = _run(fn, public=False, env=env)
    brand = str(c.load_mapping(PID).get("brand") or "")
    leaked = [t for t in FAKE if t in tp] + (["品牌"] if brand and brand in tp else [])
    assert not leaked, f"{where}: 公开日志里出现了 {leaked}"          # 只打是哪一样, 不打上下文
    missing = [m for m in public_must if m not in tp]
    assert not missing, f"{where}: 公开日志里少了 {missing}"
    missing = [m for m in local_must if m not in tl]
    assert not missing, f"{where}: 本地跑该照旧打出来的没打: {missing} (守卫空转了?)"
    return rp, rl, tp, tl


def _done(text: str) -> str:
    return next((ln for ln in text.splitlines() if ln.startswith("Done: ")), "")


# ── §1 §2 入库 main() ─────────────────────────────────────────────────────────────────────────────
def _link(i):
    return {"link": f"https://example.invalid/p/{i}", "text": CELL}


ROWS = [
    # 抖音行排第一: 上一行没有可继承的文案 → 隔离 (公开日志按 reason 计数)
    {"record_id": "rec_fake_005", "fields": {"方向": "抖音", "素人编号": "FAKECELL_acct_5", "反馈链接": _link(5)}},
    # 正例: 没声明的列、稿件 ID 格不是 UUID、爆 但评论数 16、没声明的「维护评论」20 行 (绊线)
    {"record_id": "rec_fake_001", "fields": {
        "笔记内容": CELL, "反馈链接": _link(1), "流量状态": ["爆贴"], "实时数据.评论数": 16, "素人编号": "FAKECELL_acct_1",
        "FAKECOL_zz91": CELL, "_source_autowriter_item_id": CELL, "维护评论": "\n".join(f"{CELL} {i}" for i in range(20))}},
    {"record_id": "rec_fake_002", "fields": {"反馈链接": _link(2), "素人编号": "FAKECELL_acct_2"}},   # 有链接没正文、库里也没有 → 隔离
    {"record_id": "rec_fake_003", "fields": {"笔记内容": CELL, "反馈链接": _link(3)}},               # transform 抛错, 文字带格子里的字
    {"record_id": "rec_fake_004", "fields": {"反馈链接": _link(4), "素人编号": "FAKECELL_acct_4"}},   # 飞书里正文空了、库里有 → 留库里那份
    {"record_id": "rec_fake_006", "fields": {"反馈链接": _link(7), "父记录": [                       # 父行同一个链接 → 不补, 隔离
        {"type": "text", "table_id": TBL, "text_arr": ["7"], "record_ids": ["rec_fake_007"], "text": "7"}]}},
    {"record_id": "rec_fake_007", "fields": {"笔记内容": CELL, "反馈链接": _link(7), "素人编号": "FAKECELL_acct_7"}},
]
STORED = {f"{PID}_rec_fake_004": {"note_id": f"{PID}_rec_fake_004", "raw_content": CELL, "title": None,
                                  "publish_url": "https://example.invalid/p/4", "data_quality_flags": {}}}
VANISHED = [{"note_id": f"{PID}_rec_fake_901", "tier": "爆", "last_seen_at": "2026-01-01T00:00:00+00:00",
             "last_seen_run_id": "run_fake", "synced_to_ssll_at": "2026-01-01T00:00:00+00:00"}]


class _Feishu:
    def __init__(self, *_a, **_k):
        pass

    def list_records(self, *_a, **_k):
        yield from ROWS


def _sync(*argv: str, **extra):
    real_transform = engine.transform_row

    def transform(mapping, rid, fields):
        if rid == "rec_fake_003":
            raise ValueError(f"格子认不出: {CELL} ({rid})")
        return real_transform(mapping, rid, fields)

    mocks = dict(
        FeishuClient=_Feishu, get_supabase_client=lambda: _Q(),
        resolve_feishu_tables=lambda *a: [{"app_token": "app_fake", "table_id": TBL, "view_id": None}],
        assert_db_schema_ready=lambda _sb: None, ensure_project_exists=lambda *a: None,
        begin_sync_run=lambda *a: engine.LEDGER_READY, complete_sync_run=lambda *a: None,
        fetch_acknowledged_quarantine=lambda *a: set(), fetch_previous_inheritance=lambda *a: {},
        read_stored_note=lambda _sb, nid: STORED.get(nid), quarantine_record=lambda *a, **k: True,
        _failed_rows_already_in_db=lambda *a: set(), transform_row=transform,
        _detect_missing_core_columns=lambda *a: ["发布时间"], _current_tiers=lambda *a: {},
        table_field_names=lambda *a: set(), stored_flags_batch=lambda *a: {},
        carry_risk_flags=lambda notes, *a, **k: {"维护情况": [n["note_id"] for n in notes[:1]]},
        restore_content_format=lambda _sb, _m, notes, _c, *, dry_run: {
            "restored": 0, "not_restored": 0, "held": [] if dry_run else [n["note_id"] for n in notes[:1]]},
        prepare_content_layer=lambda *a: True, _detect_missing_capabilities=lambda *a: [],
        update_project_date_range=lambda *a: None,
        fetch_all_pages=lambda q, **k: VANISHED if q.table_ == "v_notes_vanished" else [],
        **extra)

    def go():
        with patch.multiple(engine, **mocks), patch.object(sys, "argv", ["sync", PID, *argv]):
            return engine.main()
    return go


def check_sync_main() -> None:
    go = _sync(ensure_accounts_batch=lambda *a, **k: [],
               upsert_notes_batch=lambda _sb, notes, **k: {n["note_id"] for n in notes},
               upsert_metrics_batch=lambda _sb, ms, **k: (len(ms), []))
    rp, rl, tp, tl = _both(
        "§1 入库", go,
        public_must=("运营新加了 2 个未声明列", "raw_extra._undeclared", "同一轮里【新冒出来】2 个没声明的列",
                     "很可能就是上面那几列被【改名】了", "核心列消失", "发布时间",
                     "隔离 3 行", "undeclared_fields_quarantine", "一行没处理成: ValueError",
                     "【稿件 ID 格不是 UUID】SPX_phase1: 1 行", "raw_extra ? '_lineage_id_invalid'",
                     "【爆贴门槛对不上】SPX_phase1: 这一晚新升成 爆 / 大爆 的篇里有 1 篇", "爆 1 篇 · 大爆 0 篇",
                     "【风控来源列不见了】", "新冒出来的未声明列 2 个", "::error title=content_format 恢复没读到库",
                     "【未声明的铺评列落在爆款上】", "SPX_phase1: 1 篇已入库的笔记在飞书里正文空了",
                     "raw_extra ? '_content_kept_from_db'", "对账: 1 条 note", "v_notes_vanished (project_id=SPX_phase1)"),
        local_must=("FAKECOL_zz91", "record_id=rec_fake_002 missing required", f"格子认不出: {CELL}",
                    "SPX_phase1_rec_fake_001(爆 16<50)", "['rec_fake_001']", "['rec_fake_004']",
                    "SPX_phase1_rec_fake_901(tier=爆)", "record_id=rec_fake_006 的父记录 rec_fake_007"))
    assert rp == rl == 1, f"§1 退出码: 公开 {rp} · 本地 {rl}, 应都是 1"
    assert _done(tp) and _done(tp) == _done(tl), "§1 公开 / 本地两遍的 Done 行不一样 (只该换打印)"
    print("  §1 入库 main(): 未声明列 / 隔离 / 逐行异常 / 稿件 ID / 爆贴门槛 / 风控来源列 / content_format / 绊线 / 正文留库 / "
          "对账 公开日志只打个数和去哪查, 本地照旧打名单; 退出码和 Done 行两边一样 ✓")


def check_sync_dry_run() -> None:
    def flip(notes, current, *, allow=False):     # 整批翻转被挡 (阈值 0): 正例全算翻转
        ids = [n["note_id"] for n in notes if n.get("tier")]
        return {"upgrades": ids, "downgrades": [], "flips": ids, "existing": len(ids), "threshold": 0,
                "blocked": bool(ids) and not allow, "current": {i: None for i in ids}}
    rp, rl, tp, tl = _both(
        "§2 入库 dry-run", _sync("--dry-run", plan_tier_flip=flip),
        public_must=("[dry-run] would upsert 2 notes", "[dry-run] would upsert 1 metric_snapshots",
                     "【整批 tier 翻转被挡】", "data_quality_flags ? 'tier_flip_blocked'"),
        local_must=("[dry-run] would upsert note_id=SPX_phase1_rec_fake_001",
                    "would upsert metric_snapshot note_id=SPX_phase1_rec_fake_001", "升: ['SPX_phase1_rec_fake_001']"))
    assert rp == rl == 1 and _done(tp) == _done(tl), "§2 dry-run 两遍的退出码 / Done 行不一样"
    print("  §2 入库 --dry-run: upsert 只出一行总数, 整批翻转被挡不打名单; 本地照旧逐篇 ✓")


# ── §3 写库失败 ──────────────────────────────────────────────────────────────────────────────────
def check_write_failures() -> None:
    mapping = c.load_mapping(PID)
    pairs = [engine.transform_row(mapping, r["record_id"], r["fields"]) for r in ROWS if r["record_id"] in ("rec_fake_001", "rec_fake_007")]
    notes = [p[0] for p in pairs]
    metrics = [pairs[0][1], dict(pairs[0][1], note_id=notes[1]["note_id"])]     # 第二条的 note 没写成 → FK 跳过

    def go():
        sb = _Q(fail=True)
        acc = engine.ensure_accounts_batch(sb, {"FAKECELL_acct_1": "xiaohongshu"})
        wrote = engine.upsert_notes_batch(sb, [dict(n) for n in notes], hold={notes[0]["note_id"]: frozenset({"raw_extra"})})
        mw, mf = engine.upsert_metrics_batch(sb, metrics, written_note_ids={notes[0]["note_id"]})
        stored = engine.read_stored_note(sb, notes[0]["note_id"])
        layer = engine.prepare_content_layer(sb, [dict(n) for n in notes])
        return len(acc), len(wrote), mw, len(mf), stored is engine.READ_FAILED, layer
    rp, rl, _, _ = _both(
        "§3 写库失败", go,
        public_must=("APIError code=23514", "accounts 有 1 个最终没建起来", "留列的篇先插新篇: 一篇没插成 (APIError code=23514)",
                     "per-row note upsert failed: APIError code=23514", "skipping 1 metric(s)",
                     "metric_snapshots 有 1 条最终没写进去", "读库里一篇失败(APIError code=23514)",
                     "探 notes.content_layer 失败 (APIError code=23514)"),
        local_must=("Failing row contains", "per-row account upsert failed: FAKECELL_acct_1",
                    "per-row note upsert failed note_id=SPX_phase1_rec_fake_001", "['SPX_phase1_rec_fake_007']",
                    "SPX_phase1_rec_fake_001@"))
    assert rp == rl and rp[:5] == (1, 0, 0, 1, True), f"§3 两遍的结果不一样或不对: 公开 {rp} · 本地 {rl}"
    print("  §3 写库失败 (23514, details 带整行): accounts / notes (含留列新篇) / metric_snapshots / 读库 / 内容层 "
          "公开日志只有 APIError code=23514 和个数 ✓")


# ── §4 没接住的异常 ──────────────────────────────────────────────────────────────────────────────
def _sub(args: list[str], public: bool) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("SUPABASE_") and k not in ("GITHUB_ACTIONS", "TV_SCHEDULED_RUN")}   # 不连任何库
    if public:
        env["GITHUB_ACTIONS"] = "true"
    p = subprocess.run([sys.executable, *args], cwd=HERE, env=env, capture_output=True, text=True, timeout=300)
    return p.returncode, p.stdout + p.stderr


def check_excepthook() -> None:
    code = ("import _common as c\nfrom postgrest.exceptions import APIError\nc.install_public_excepthook()\n"
            f"raise APIError({{'message': 'm', 'code': '23514', 'details': 'Failing row contains ({CELL})', 'hint': None}})\n")
    rc, out = _sub(["-c", code], public=True)
    assert rc == 1 and "没接住的异常: APIError code=23514" in out, f"§4 公开: rc={rc}"
    assert not [t for t in FAKE if t in out], "§4 公开日志里出现了报错正文 / traceback"
    rc2, out2 = _sub(["-c", code], public=False)
    assert rc2 == 1 and "Traceback" in out2 and "Failing row contains" in out2, "§4 本地该照旧打 traceback"
    for args, cls in ((["sync_feishu_notes_to_truth_vault.py", "NO_SUCH_fake_project"], "FileNotFoundError"),
                      (["sync_comments_from_raw_extra.py", "NO_SUCH_fake_project"], "FileNotFoundError"),
                      (["sync_truth_vault_baokuan_to_sanshengliubu.py", "--dry-run"], "RuntimeError")):
        rc, out = _sub(args, public=True)
        assert rc == 1 and f"没接住的异常: {cls}" in out and "Traceback" not in out, f"§4 {args[0]} 入口没装 excepthook: rc={rc}"
    print("  §4 没接住的异常: 公开日志只打类名 + code, 退出码照旧 1; 三个脚本入口都装了; 本地照旧 traceback ✓")


# ── §5 评论 ────────────────────────────────────────────────────────────────────────────────────
def check_comments() -> None:
    n1, n2, n3 = (f"{PID}_rec_fake_00{i}" for i in (1, 2, 3))
    notes = [{"note_id": n1, "project_id": PID, "raw_extra": {"_comment_text": f"{CELL} 第一条\n{CELL} 第二条"}},
             {"note_id": n2, "project_id": PID, "raw_extra": {"评论区快照": f"{CELL} 认不出的快照"}}]
    by_note = {n1: [{"comment_id": f"{n1}_c_fake_old", "comment_role": "素人", "content": f"{CELL} 删掉的一条", "comment_order": 3}],
               n3: [{"comment_id": f"{n3}_c_fake_1", "comment_role": "素人", "content": f"{CELL} 整条清空", "comment_order": 1}]}

    def go():
        with patch.multiple(cm, load_mapping=lambda _p: {"sync_config": {"sync_interval": "daily"}},
                            get_supabase_client=lambda: _Q(), fetch_project_notes=lambda *a: notes,
                            fetch_project_comments_by_source=lambda *a: (by_note, {}, True),
                            existing_comments=lambda _sb, nid: by_note.get(nid, []),
                            apply_linkcheck_plans=lambda *a: (0, 0)), \
             patch.object(sys, "argv", ["sync_comments", PID, "--dry-run"]):
            return cm.main()
    rp, rl, tp, tl = _both(
        "§5 评论 dry-run", go,
        public_must=("1 篇有已入库的评论在本次源文本里找不到了, 共 1 条", "--vanished-out",
                     "[dry-run] would insert 2 comments", "1 条 note 库里有评论、但本次源文本里一条都解析不出来",
                     "1 篇巡查评论格认不出"),
        local_must=(f"note={n1} 有 1 条", f"content='{CELL}", f"['{n3}']", f"note={n2} 「评论区快照」认不出"))
    assert rp == rl == 0 and _done(tp) == _done(tl), "§5 两遍的退出码 / Done 行不一样"

    parsed = cm.parse_operator_comments(notes[0]["raw_extra"])
    swapped = [{"comment_id": f"{n1}_c_fake_{i}", "comment_role": r, "content": t, "comment_order": 2 - i}
               for i, (r, t) in enumerate(parsed)]                   # 顺序对调 → 两条要改 comment_order, 都写失败
    rp, rl, _, _ = _both(
        "§5 comment_order 写失败", lambda: cm.write_comments(_Q(fail=True), n1, PID, parsed, False, existing=swapped),
        public_must=("comment_order 更新失败: APIError code=23514", "2/2 条 comment_order 没更新成功"),
        local_must=(f"note={n1}: 2/2", "Failing row contains"))
    assert isinstance(rp, RuntimeError) and isinstance(rl, RuntimeError), "§5 写失败该照旧抛 RuntimeError"
    print("  §5 评论: 找不到了 / 整条清空 / 巡查格认不出 / dry-run 插入 只打个数; comment_order 写失败照旧抛, 文字不带 note_id ✓")


# ── §6 通道 1 ────────────────────────────────────────────────────────────────────────────────────
def check_ssll() -> None:
    todo = [{"note_id": f"{PID}_rec_fake_{100 + i}", "project_id": PID, "tier": "爆", "title": CELL} for i in range(31)]
    summary = Path(tempfile.mkdtemp()) / "step_summary.md"

    def main_with(*argv, fail=False):
        def go():
            summary.write_text("", encoding="utf-8")
            with patch.multiple(ssll, get_supabase_client=lambda: _Q(fail), preflight_check=lambda _sb: None,
                                retract_stale_synthetic_from_ssll=lambda *a, **k: 0,
                                fetch_pending_baokuan=lambda *a, **k: [dict(n) for n in todo],
                                drop_on_demand_projects=lambda pending, _inc: (pending, {}),
                                existing_ssll_sample_id=lambda *a: None, fetch_top_comments=lambda *a, **k: [],
                                build_reference_sample=lambda n, _c: {"id": n["note_id"].replace("rec_fake_", "smp_fake_"),
                                                                      "source_truth_vault_note_id": n["note_id"], "content_text": CELL}), \
                 patch.object(sys, "argv", ["ssll", *argv]):
                return ssll.main(), summary.read_text(encoding="utf-8")
        return go
    env = {"GITHUB_STEP_SUMMARY": str(summary)}
    # 大批首推闸挡住: 日志和 step summary (run 页上谁都看得见) 都只有按项目的个数
    rp, rl, tp, tl = _both("§6 大批首推被挡", main_with(), env=env,
                           public_must=("【大批首推被挡】本轮要往三生六部新插 31 篇", '{"SPX_phase1": 31}', "名单公开日志不打"),
                           local_must=(f"{PID}_rec_fake_100 ",))
    assert rp[0] == rl[0] == 1, "§6 被挡时退出码该是 1"
    assert "名单公开日志不打" in rp[1] and not [t for t in FAKE if t in rp[1]], "§6 公开的 step summary 里出现了名单"
    assert "<details><summary>新插名单" in rl[1] and f"{PID}_rec_fake_130" in rl[1], "§6 本地的 step summary 该照旧有名单"
    # --dry-run: 逐篇的 would insert / would mark 公开日志不打
    rp, rl, tp, tl = _both("§6 dry-run", main_with("--dry-run"), env=env,
                           public_must=("大批首推闸 [dry-run]: 本轮新插 31 篇", '"synced": 31'),
                           local_must=("would insert reference_sample id=SPX_phase1_smp_fake_100",
                                       "would mark note SPX_phase1_rec_fake_100"))
    assert rp[0] == rl[0] == 0 and _done(tp) == _done(tl), "§6 dry-run 两遍不一样"
    # 放行后每篇插入都被拒: 只打类名 + code, 照旧计错
    rp, rl, tp, tl = _both("§6 插入失败", main_with("--allow-bulk-push", fail=True), env=env,
                           public_must=("已放行 (--allow-bulk-push)", "一篇没推成: APIError code=23514", '"errors": 31'),
                           local_must=("note_id=SPX_phase1_rec_fake_100 failed", "Failing row contains"))
    assert rp[0] == rl[0] == 1 and _done(tp) == _done(tl), "§6 插入失败两遍不一样"

    # 回收: 飞书里删了满 36 小时的 7 篇, 一轮撤 5 篇、2 篇没轮到
    gone = {f"{PID}_rec_fake_2{i:02d}" for i in range(7)}
    samples = [{"id": nid.replace("rec_fake_", "smp_fake_"), "source_truth_vault_note_id": nid} for nid in sorted(gone)]

    def retract(dry):
        def go():
            with patch.multiple(ssll, vanished_retract_enabled=lambda: True, fetch_long_vanished=lambda *a: (set(gone), set()),
                                fetch_all_pages=lambda q, **k: samples if q.table_ == "reference_samples" else []):
                return ssll._retract_vanished_from_ssll(_Q(), project_filter=None, dry_run=dry, done=set())
        return go
    for dry in (False, True):
        rp, rl, _, _ = _both(f"§6 回收 dry_run={dry}", retract(dry),
                             public_must=("这一轮没轮到 2 篇", "v_notes_vanished",
                                          "would retract from ssll: 一篇 (vanished, 1 个样本" if dry
                                          else "Retracted from ssll (vanished 不污染飞轮): 一篇 (1 个样本; note_id 公开日志不打"),
                             local_must=(f"{PID}_rec_fake_205", f"{PID}_smp_fake_200"))
        assert rp == rl == 5, f"§6 回收篇数: 公开 {rp} · 本地 {rl}"
    # 预检失败: 异常文字 (没接住, 公开日志只打类名) 和日志都不带报错正文
    rp, rl, _, _ = _both("§6 预检", lambda: ssll.preflight_check(_Q(fail=True)),
                         public_must=("public.reference_samples preflight failed (APIError code=23514)",),
                         local_must=("Failing row contains",))
    assert isinstance(rp, RuntimeError) and isinstance(rl, RuntimeError), "§6 预检失败该照旧抛 RuntimeError"
    print("  §6 通道 1: 大批首推闸 (日志 + step summary) / dry-run / 插入失败 / 回收和没轮到的 / 预检 公开日志不打 id 和正文 ✓")


def main() -> int:
    check_sync_main()
    check_sync_dry_run()
    check_write_failures()
    check_excepthook()
    check_comments()
    check_ssll()
    print("\ncheck_public_log: 6 节全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
