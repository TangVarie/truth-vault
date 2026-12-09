#!/usr/bin/env python3
"""新表的飞书坐标存库、不进仓库 (W-69) 的守卫。假的库、假的飞书, 一眼假的坐标; 不连库、不联网。

  §1 名单里老的 19 份 mapping (字面坐标) + 合成的老写法: resolve_feishu_tables 的结果和改之前一字不差 (有 / 没
     FEISHU_APP_TOKEN / FEISHU_TABLE_ID 兜底), 不连库, Actions 里也不打 ::add-mask::; 名单外的新 mapping 不在这里核
  §2 coords: db: 只读 truth_vault.feishu_sources 里本项目的行 (按 table_id 排), 值去掉首尾空白, 空 view_id 记 None;
     同步真的 main() 拿这几张表去抓飞书
  §3 表没建 / 0 行 → FeishuCoordsNotReady, 一行、不带表标识; 同步 exit 0 只有这一行、不连飞书; preflight 和没填坐标一样
     exit 2。连不上库 / 读出错 (超时、没权限、钥匙过期、断网) / 值不是字母数字 (贴了整条链接) → FeishuCoordsReadError,
     一行、不带表标识、不说「跳过」; 同步 exit 2 (不连飞书), preflight exit 2 (D-153: 只有没这张表才算没接入)
  §4 coords: db 又写了字面坐标 / coords 写错 → 配置错: ValueError, 同步 exit 2, preflight exit 2, 都不连库
  §5 GITHUB_ACTIONS=true: 读到的每个值先打 ::add-mask:: (值里有换行就一行一个), 在抓飞书之前; 不在 Actions 里不打
  §6 只打后 4 位: 同步抓表失败那一行和「抓取失败的表」、飞书回包 msg、读表结构失败、preflight 读飞书失败, 都不带完整坐标
  §7 CI 守卫 check_mapping_coords: 名单里的老 mapping 过 / 名单外写字面坐标红 / coords: db 过 / coords: db + 字面坐标红 /
     coords 写错红; 本仓现在的 mappings 过; 报错里只有键名
  §8 preflight 还是不写库、不调模型: 源码里没有库调用 (.table / .schema / 写库) / 模型调用; preflight.yml 的 Supabase 钥匙只给 Preflight 那一步,
     和 daily-sync 同名; 没有 worker / 模型的 secret; job 的 GITHUB_TOKEN 只有 contents: read
"""
from __future__ import annotations

import contextlib
import io
import logging
import os
import sys
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml
from postgrest.exceptions import APIError

import _common as C
import check_mapping_coords as G
import check_sync_runs as csr
import preflight_mapping as pf
import sync_feishu_notes_to_truth_vault as sync

ROOT = Path(__file__).resolve().parent.parent
PID = "SYN_phase1"
APP1, TBL1, VIEW1 = "bascnSYNTHETIC0000A001", "tblSYNTHETIC0001", "vewSYNTHETIC0001"
APP2, TBL2 = "bascnSYNTHETIC0000A002", "tblSYNTHETIC0002"
ALL_VALUES = (APP1, TBL1, VIEW1, APP2, TBL2)
ROWS = [  # 故意乱序、带空白、空 view_id, 外加别的项目一行
    {"project_id": PID, "app_token": f" {APP2} ", "table_id": TBL2, "view_id": ""},
    {"project_id": PID, "app_token": APP1, "table_id": TBL1, "view_id": VIEW1},
    {"project_id": "OTHER_phase1", "app_token": "bascnSYNTHETICOTHER", "table_id": "tblSYNTHETIC9999", "view_id": None},
]
WANT = [{"app_token": APP1, "table_id": TBL1, "view_id": VIEW1},
        {"app_token": APP2, "table_id": TBL2, "view_id": None}]


def _no_db():
    raise AssertionError("这条路不该连库")


def _no_secret_values(text: str, where: str) -> None:
    leaked = [i for i, v in enumerate(ALL_VALUES) if v in text]
    assert not leaked, f"{where}: 完整坐标进了输出 (第 {leaked} 个假值)"


class FakeSB:
    """只认 select 那一串; 别的方法 (insert / upsert / update / delete / rpc …) 一碰就红 = preflight 不写库。"""

    def __init__(self, rows=(), exc=None):
        self.rows, self.exc, self.calls, self._eq = list(rows), exc, [], None

    def schema(self, name):
        self.calls.append(("schema", name)); return self

    def table(self, name):
        self.calls.append(("table", name)); return self

    def select(self, cols):
        self.calls.append(("select", cols)); return self

    def eq(self, col, val):
        self.calls.append(("eq", col, val)); self._eq = (col, val); return self

    def order(self, col):
        self.calls.append(("order", col)); return self

    def execute(self):
        self.calls.append(("execute",))
        if self.exc is not None:
            raise self.exc
        col, val = self._eq
        return SimpleNamespace(data=sorted((r for r in self.rows if r[col] == val), key=lambda r: r["table_id"]))

    def __getattr__(self, name):
        raise AssertionError(f"读坐标只该 select, 却调了 {name}")


class SourcesDB(csr.Database):
    """同步 main() 用的假库: feishu_sources 走 FakeSB, 别的表照 check_sync_runs 的假库。"""

    def __init__(self, rows=(), exc=None):
        super().__init__()
        self.src = FakeSB(rows, exc)

    def table(self, name):
        return self.src.table(name) if name == C.FEISHU_SOURCES_TABLE else super().table(name)


def _resolve(sc, factory=_no_db, env=None):
    """跑 resolve_feishu_tables, 回 (结果或异常, stdout)。env 里没写 GITHUB_ACTIONS 就当不在 Actions 里。"""
    out = io.StringIO()
    with patch.dict(os.environ, {}, clear=False), contextlib.redirect_stdout(out):
        for k in ("GITHUB_ACTIONS", "FEISHU_APP_TOKEN", "FEISHU_TABLE_ID"):
            os.environ.pop(k, None)
        os.environ.update(env or {})
        try:
            res = C.resolve_feishu_tables(sc, PID, factory)
        except Exception as exc:  # noqa: BLE001
            res = exc
    return res, out.getvalue()


def _old_resolve(sc):
    """改之前的 resolve_feishu_tables, 逐字抄 (对照用)。"""
    sc = sc or {}
    raw = sc.get("tables")
    if raw:
        return [{"app_token": (t or {}).get("feishu_app_token"), "table_id": (t or {}).get("feishu_table_id"),
                 "view_id": (t or {}).get("feishu_view_id")} for t in raw]
    return [{"app_token": sc.get("feishu_app_token") or os.environ.get("FEISHU_APP_TOKEN"),
             "table_id": sc.get("feishu_table_id") or os.environ.get("FEISHU_TABLE_ID"),
             "view_id": sc.get("feishu_view_id")}]


def _mapping(sc):
    return {"project_id": PID, "platform": "xiaohongshu", "category": "其他",
            "field_mapping": {"body": "raw_content"}, "sync_config": sc}


class NoFeishu:
    def __init__(self, *a, **k):
        raise AssertionError("这条路不该连飞书")


class MarkFeishu:
    calls: list = []

    def __init__(self, *a, **k):
        pass

    def list_records(self, app, tbl, view=None, **k):
        print("FEISHU-FETCH", flush=True)
        MarkFeishu.calls.append((app, tbl, view))
        yield {"record_id": f"r{len(MarkFeishu.calls)}", "fields": {"body": "synthetic"}}


class FailFeishu:
    def __init__(self, *a, **k):
        pass

    def list_records(self, app, tbl, view=None, **k):
        raise RuntimeError(f"Invalid URL /open-apis/bitable/v1/apps/{app}/tables/{tbl}/records?view_id={view}")
        yield  # noqa: unreachable — 让它是个生成器


def run_sync(mapping, db, feishu, env=None, factory=None):
    """真的 sync.main(), 外面的 I/O 全换成假的 (照 check_sync_runs.run)。回 (rc, 日志, stdout)。
    factory 给了就拿它当 get_supabase_client (核连不上库那条路)。"""
    def transform(_, record_id, fields):
        return dict(note_id=f"{PID}_{record_id}", project_id=PID, raw_content="synthetic"), None, []
    mocks = dict(FeishuClient=feishu, get_supabase_client=factory or (lambda: db), load_mapping=lambda _: mapping,
                 assert_db_schema_ready=lambda _: None, ensure_project_exists=lambda *a: None,
                 fetch_acknowledged_quarantine=lambda *a: set(), ensure_accounts_batch=lambda *a, **k: [],
                 upsert_notes_batch=db.write, upsert_metrics_batch=lambda *a, **k: (0, []),
                 update_project_date_range=lambda *a: None, _detect_missing_core_columns=lambda *a: [],
                 _detect_missing_capabilities=lambda *a: [], _current_tiers=lambda *a: {},
                 risk_source_columns=lambda *a: {}, prepare_content_layer=lambda *a: True,
                 transform_row=transform, fetch_all_pages=db.pages)
    log, out = io.StringIO(), io.StringIO()
    old = list(sync.logger.handlers)
    sync.logger.handlers = [logging.StreamHandler(log)]       # 不打码的 handler: 坐标要在源头就干净
    try:
        with patch.multiple(sync, **mocks), patch.object(sys, "argv", ["sync", PID]), \
             patch.dict(os.environ, {"FEISHU_APP_ID": "synthetic", "FEISHU_APP_SECRET": "synthetic"}), \
             contextlib.redirect_stdout(out):
            os.environ.pop("GITHUB_ACTIONS", None)
            os.environ.pop("TV_SCHEDULED_RUN", None)
            os.environ.update(env or {})
            rc = sync.main()
    finally:
        sync.logger.handlers = old
    return rc, log.getvalue(), out.getvalue()


def run_preflight(mapping, factory, feishu=NoFeishu, env=None):
    out = io.StringIO()
    with patch.multiple(pf, load_mapping=lambda _: mapping, get_supabase_client=factory, FeishuClient=feishu), \
         patch.object(sys, "argv", ["preflight_mapping.py", PID]), \
         patch.dict(os.environ, {"FEISHU_APP_ID": "synthetic", "FEISHU_APP_SECRET": "synthetic"}), \
         contextlib.redirect_stdout(out):
        os.environ.pop("GITHUB_ACTIONS", None)
        os.environ.update(env or {})
        rc = pf.main()
    return rc, out.getvalue()


# ── §1 老 mapping 不变 ──────────────────────────────────────────────────────────────────────────────
def check_old_unchanged() -> None:
    envs = ({}, {"FEISHU_APP_TOKEN": "bascnSYNTHETICENV", "FEISHU_TABLE_ID": "tblSYNTHETICENV"})

    def same_as_old(sc, where):
        for env in envs:                       # 第二个 env 核 FEISHU_APP_TOKEN / FEISHU_TABLE_ID 兜底
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("FEISHU_APP_TOKEN", None); os.environ.pop("FEISHU_TABLE_ID", None)
                os.environ.update(env)
                want = _old_resolve(sc)
            got, out = _resolve(sc, env={"GITHUB_ACTIONS": "true", **env})
            assert got == want, f"§1 {where}: 结果和改之前不一样"            # 不打值
            assert not out, f"§1 {where}: 老写法不该往 stdout 打东西 (含 ::add-mask::)"
    for name in sorted(G.GRANDFATHERED):       # 只核名单里的; 名单外的新 mapping 写 coords: db, 走库
        f = ROOT / "mappings" / name
        assert f.exists(), f"§1 名单里的 {name} 不在 mappings/ 里"
        same_as_old((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("sync_config"), name)
    synth = (None, {}, {"feishu_app_token": APP1, "feishu_table_id": TBL1, "feishu_view_id": VIEW1},
             {"feishu_app_token": APP1}, {"tables": [{"feishu_app_token": APP1, "feishu_table_id": TBL1}, None]},
             {"coords": None, "feishu_app_token": APP1, "feishu_table_id": TBL1})
    for sc in synth:
        same_as_old(sc, f"合成的老写法 {sorted((sc or {}).keys())}")
    got, _ = _resolve({}, env=envs[1])
    assert got[0]["app_token"] == "bascnSYNTHETICENV" and got[0]["table_id"] == "tblSYNTHETICENV", "§1 env 兜底没生效"
    print(f"  §1 {len(G.GRANDFATHERED)} 份老 mapping + {len(synth)} 种合成的老写法 (有 / 没 env 兜底): "
          f"结果和改之前一样, 不连库, 不打 add-mask ✓")


# ── §2 coords: db 读库 ──────────────────────────────────────────────────────────────────────────────
def check_db_reads() -> None:
    sb = FakeSB(ROWS)
    got, out = _resolve({"coords": "db", "sync_interval": "daily"}, lambda: sb)
    assert got == WANT, f"§2 读出来的表定位符不对: {got!r}"
    assert not out, "§2 不在 Actions 里, 不该打东西"
    assert sb.calls == [("schema", "truth_vault"), ("table", "feishu_sources"),
                        ("select", "app_token, table_id, view_id"), ("eq", "project_id", PID),
                        ("order", "table_id"), ("execute",)], f"§2 查询不对: {sb.calls}"
    got, _ = _resolve({"coords": "db"}, lambda: FakeSB(ROWS[:1]))
    assert got == [WANT[1]], f"§2 一张表: {got!r}"
    # 同步真的 main(): 按库里的两张表 (table_id 排序) 去抓飞书
    MarkFeishu.calls = []
    db = SourcesDB(ROWS)
    rc, log, _ = run_sync(_mapping({"coords": "db"}), db, MarkFeishu)
    assert rc == 0, f"§2 同步 rc={rc}\n{log[-800:]}"
    assert MarkFeishu.calls == [(APP1, TBL1, VIEW1), (APP2, TBL2, None)], "§2 同步抓的不是库里那两张表"
    _no_secret_values(log, "§2 同步日志")
    try:
        C.resolve_feishu_tables({"coords": "db"}, None, _no_db)
        raise AssertionError("§2 coords: db 没传 project_id 应该报错")
    except ValueError:
        pass
    print("  §2 coords: db 只 select 本项目的行, 按 table_id 排, 去空白, 空 view_id → None; 同步按它抓两张表 ✓")


# ── §3 没进库 = 还没接入; 读不动 / 值不对 = 出错 ───────────────────────────────────────────────────────
def check_not_ready() -> None:
    def bad_factory():
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY env vars must be set.")
    link = f"https://x.feishu.cn/base/{APP1}?table={TBL1}"        # 把整条 (假) 链接贴进 app_token
    cases = {   # 名字: (factory, 该是哪种异常, 报错里该有的字)
        "表没建 (PGRST205)": (lambda: FakeSB(exc=APIError({"code": "PGRST205", "message":
                             "Could not find the table 'truth_vault.feishu_sources' in the schema cache"})),
                             C.FeishuCoordsNotReady, "还没跑"),
        "表没建 (42P01, 没有 code 属性)": (lambda: FakeSB(exc=RuntimeError('relation "truth_vault.feishu_sources" '
                                                                       'does not exist (42P01)')),
                                         C.FeishuCoordsNotReady, "还没跑"),
        "0 行": (lambda: FakeSB(ROWS[2:]), C.FeishuCoordsNotReady, "还没有这个项目的行"),
        "读出错 (超时, 报错里带着值)": (lambda: FakeSB(exc=APIError({"code": "57014", "message": f"timeout {TBL1}",
                                                              "details": APP1})), C.FeishuCoordsReadError, "code=57014"),
        "读出错 (没权限)": (lambda: FakeSB(exc=APIError({"code": "42501", "message": f"permission denied {APP1}"})),
                       C.FeishuCoordsReadError, "code=42501"),
        "读出错 (钥匙过期)": (lambda: FakeSB(exc=APIError({"code": "PGRST301", "message": "JWT expired"})),
                        C.FeishuCoordsReadError, "code=PGRST301"),
        "读出错 (连不上)": (lambda: FakeSB(exc=ConnectionError(f"reset {APP1}")), C.FeishuCoordsReadError, "ConnectionError"),
        "连不上库 (没配钥匙)": (bad_factory, C.FeishuCoordsReadError, "SUPABASE_URL"),
        "值是整条链接": (lambda: FakeSB([{"project_id": PID, "app_token": link, "table_id": TBL1, "view_id": None}]),
                     C.FeishuCoordsReadError, "['app_token'] 格式不对"),
        "值里有空格 / 换行": (lambda: FakeSB([{"project_id": PID, "app_token": APP1, "table_id": f"{TBL1} x",
                                          "view_id": f"{VIEW1}\nx"}]), C.FeishuCoordsReadError, "['table_id', 'view_id']"),
    }
    for name, (factory, kind, want) in cases.items():
        got, out = _resolve({"coords": "db"}, factory, env={"GITHUB_ACTIONS": "true"})
        assert type(got) is kind, f"§3 {name}: 应该是 {kind.__name__}, 拿到 {type(got).__name__}"
        msg = str(got)
        assert want in msg and PID in msg and "\n" not in msg, f"§3 {name}: {msg}"
        assert ("还没跑" in msg) == (want == "还没跑"), f"§3 {name}: 别的错不许说成没跑迁移 (D-153): {msg}"
        assert ("跳过" in msg) == (kind is C.FeishuCoordsNotReady), f"§3 {name}: 只有没进库才说跳过: {msg}"
        masked = [ln for ln in out.splitlines() if ln.startswith("::add-mask::")]
        _no_secret_values(msg + "\n".join(ln for ln in out.splitlines() if ln not in masked), f"§3 {name}")
        if name.startswith("值"):
            assert masked, f"§3 {name}: 读到了值, 先 add-mask 再报错"
        else:
            assert not masked, f"§3 {name}: 没读到值, 不该打 add-mask"
    # 同步 main(): 没进库 → 一行 warning、exit 0; 出错 → 一行 error、exit 2; 都不连飞书。preflight 都是一行 ❌、exit 2
    for name in ("0 行", "表没建 (PGRST205)", "读出错 (超时, 报错里带着值)", "读出错 (没权限)", "连不上库 (没配钥匙)",
                 "值是整条链接"):
        factory, kind, want = cases[name]
        fake = factory if name == "连不上库 (没配钥匙)" else None
        db = SourcesDB()
        if fake is None:
            db.src = factory()
        rc, log, _ = run_sync(_mapping({"coords": "db", "sync_interval": "daily"}), db, NoFeishu, factory=fake)
        lines = [ln for ln in log.splitlines() if ln.strip()]
        want_rc = 0 if kind is C.FeishuCoordsNotReady else 2
        assert rc == want_rc and len(lines) == 1 and want in lines[0], f"§3 同步 {name}: rc={rc} 日志 {lines}"
        _no_secret_values(log, f"§3 同步 {name}")
        rc, out = run_preflight(_mapping({"coords": "db"}), factory)
        hits = [ln for ln in out.splitlines() if "feishu_sources" in ln or "连不上库" in ln]
        assert rc == 2 and len(hits) == 1 and "❌" in hits[0], f"§3 preflight {name}: rc={rc} {hits}"
        _no_secret_values(out, f"§3 preflight {name}")
    print("  §3 表没建 / 0 行 → 一行、同步 exit 0; 连不上库 / 读出错 / 值不是字母数字 → 一行、同步 exit 2; 都不带坐标、"
          "不连飞书, 别的错不说成没跑迁移; preflight 都 exit 2 ✓")


# ── §4 配置错 ───────────────────────────────────────────────────────────────────────────────────────
def check_config_errors() -> None:
    bad = {
        "coords: db + app_token": {"coords": "db", "feishu_app_token": APP1},
        "coords: db + table_id": {"coords": "db", "feishu_table_id": TBL1},
        "coords: db + view_id": {"coords": "db", "feishu_view_id": VIEW1},
        "coords: db + tables": {"coords": "db", "tables": [{"feishu_app_token": APP1, "feishu_table_id": TBL1}]},
        "coords 写成 DB": {"coords": "DB"},
        "coords 写成 true": {"coords": True},
    }
    for name, sc in bad.items():
        got, _ = _resolve(sc, _no_db)
        assert isinstance(got, ValueError), f"§4 {name}: 应该是 ValueError, 拿到 {type(got).__name__}"
        _no_secret_values(str(got), f"§4 {name}")
    rc, log, _ = run_sync(_mapping(bad["coords: db + table_id"]), SourcesDB(ROWS), NoFeishu)
    assert rc == 2 and "写错了" in log, f"§4 同步 rc={rc}"
    _no_secret_values(log, "§4 同步日志")
    rc, out = run_preflight(_mapping(bad["coords: db + tables"]), _no_db)
    assert rc == 2 and "写错了" in out, f"§4 preflight rc={rc}"
    _no_secret_values(out, "§4 preflight 输出")
    # 空的字面键 (模板那样写 null) 不算字面坐标
    got, _ = _resolve({"coords": "db", "feishu_app_token": None, "tables": []}, lambda: FakeSB(ROWS))
    assert got == WANT, "§4 null / 空列表不算字面坐标"
    print("  §4 coords: db + 字面坐标 (四种) / coords 写错 → ValueError, 同步 exit 2, preflight exit 2, 不连库 ✓")


# ── §5 ::add-mask:: ─────────────────────────────────────────────────────────────────────────────────
def check_masking() -> None:
    got, out = _resolve({"coords": "db"}, lambda: FakeSB(ROWS), env={"GITHUB_ACTIONS": "true"})
    masks = [ln for ln in out.splitlines() if ln.startswith("::add-mask::")]
    assert got == WANT and sorted(masks) == sorted(f"::add-mask::{v}" for v in ALL_VALUES), f"§5 add-mask 行不对: {len(masks)}"
    for env in ({}, {"GITHUB_ACTIONS": "false"}):
        _, out = _resolve({"coords": "db"}, lambda: FakeSB(ROWS), env=env)
        assert "::add-mask::" not in out, f"§5 不在 Actions 里不该打: {env}"
    two_line = [{"project_id": PID, "app_token": "bascnSYNTHETIC\nPARTTWO", "table_id": TBL1, "view_id": None}]
    got, out = _resolve({"coords": "db"}, lambda: FakeSB(two_line), env={"GITHUB_ACTIONS": "true"})
    assert "::add-mask::bascnSYNTHETIC" in out and "::add-mask::PARTTWO" in out, "§5 值里有换行要一行一个"
    assert isinstance(got, C.FeishuCoordsReadError), "§5 值里有换行: 先一行一个 add-mask, 再按格式不对报错"
    # 同步 main(): add-mask 在抓飞书之前
    MarkFeishu.calls = []
    rc, log, out = run_sync(_mapping({"coords": "db"}), SourcesDB(ROWS), MarkFeishu, env={"GITHUB_ACTIONS": "true"})
    first_fetch = out.index("FEISHU-FETCH")
    for v in ALL_VALUES:
        assert out.index(f"::add-mask::{v}") < first_fetch, "§5 add-mask 要在抓飞书之前"
    assert rc == 0, f"§5 rc={rc}"
    print("  §5 Actions 里每个读到的值先 ::add-mask:: (在抓飞书之前, 换行拆开); 不在 Actions 里不打 ✓")


# ── §6 只打后 4 位 ──────────────────────────────────────────────────────────────────────────────────
def check_last4() -> None:
    for sc, db in (({"feishu_app_token": APP1, "feishu_table_id": TBL1, "feishu_view_id": VIEW1}, csr.Database()),
                   ({"coords": "db"}, SourcesDB(ROWS[1:2]))):
        rc, log, _ = run_sync(_mapping(sc), db, FailFeishu)
        assert rc == 1, f"§6 抓表失败要红: rc={rc}"
        assert f"飞书表抓取失败 table_id=…{TBL1[-4:]}" in log, f"§6 日志里要有后 4 位: {log[-400:]}"
        assert f"抓取失败的表=['…{TBL1[-4:]}']" in log, "§6 「抓取失败的表」也只打后 4 位"
        assert "Traceback" in log and "RuntimeError" in log, "§6 不是飞书接口的错照旧带 traceback"
        _no_secret_values(log, f"§6 同步日志 ({sorted(sc)})")
    url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{APP1}/tables/{TBL1}/records"
    msg = sync._feishu_scrub(f"table {TBL1} of {APP1} view {VIEW1} not found", url, {"view_id": VIEW1})
    _no_secret_values(msg, "§6 飞书回包 msg")
    assert msg.count("<redacted>") == 3, msg

    class FailFields:
        def list_field_names(self, app, tbl, view=None):
            raise RuntimeError(f"bad url /apps/{app}/tables/{tbl}?view_id={view}")
    for env in ({}, {"GITHUB_ACTIONS": "true"}):     # 本地跑: 报错文字照打、坐标换后 4 位; 公开日志: 不是飞书接口的错只打类名
        log = io.StringIO()
        old = list(sync.logger.handlers)
        sync.logger.handlers = [logging.StreamHandler(log)]
        try:
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("GITHUB_ACTIONS", None)
                os.environ.update(env)
                assert sync.table_field_names(FailFields(), WANT) is None
        finally:
            sync.logger.handlers = old
        if env:
            assert "读飞书表结构失败(RuntimeError)" in log.getvalue() and "bad url" not in log.getvalue(), log.getvalue()
        else:
            assert f"…{TBL1[-4:]}" in log.getvalue(), log.getvalue()
        _no_secret_values(log.getvalue(), f"§6 读表结构失败 {env}")
    rc, out = run_preflight(_mapping({"coords": "db"}), lambda: FakeSB(ROWS), feishu=FailFeishu)
    assert rc == 1 and "读飞书或投影出错" in out and f"…{TBL1[-4:]}" in out, f"§6 preflight rc={rc}"
    _no_secret_values(out, "§6 preflight 读飞书失败")
    assert C.feishu_tail(TBL1) == "…0001" and C.feishu_tail(None) == "(空)"
    print("  §6 同步抓表失败 / 抓取失败的表 / 飞书回包 msg / 读表结构失败 / preflight 读飞书失败: 只有后 4 位 ✓")


# ── §7 CI 守卫 ──────────────────────────────────────────────────────────────────────────────────────
def check_guard() -> None:
    lit = {"feishu_app_token": APP1, "feishu_table_id": TBL1}
    cases = {
        "ANSHEN_phase1.yaml": ({"sync_config": dict(lit)}, None),                      # 名单里的老 mapping
        "RIO_phase1.yaml": ({"sync_config": {"tables": [dict(lit), dict(lit)]}}, None),
        "NEWA_phase1.yaml": ({"sync_config": {"coords": "db", "sync_interval": "on_demand"}}, None),
        "NEWB_phase1.yaml": ({"sync_config": {"feishu_app_token": None, "feishu_table_id": None}}, None),
        "NEWC_phase1.yaml": ({"project_id": "NEWC_phase1"}, None),
        "NEWD_phase1.yaml": ({"sync_config": dict(lit)}, "§1"),
        "NEWE_phase1.yaml": ({"sync_config": {"feishu_table_id": TBL1}}, "§1"),
        "NEWF_phase1.yaml": ({"sync_config": {"tables": [dict(lit)]}}, "§1"),
        "NEWG_phase1.yaml": ({"sync_config": {"coords": "db", "feishu_view_id": VIEW1}}, "§2"),
        "NEWH_phase1.yaml": ({"sync_config": {"coords": "db", "tables": [dict(lit)]}}, "§2"),
        "XIWU_phase1.yaml": ({"sync_config": {"coords": "db", **lit}}, "§2"),               # 名单里的也不许混写
        "NEWI_phase1.yaml": ({"sync_config": {"coords": "yes"}}, "§3"),
    }
    n_bad = 0
    with tempfile.TemporaryDirectory() as td:
        for name, (data, want) in cases.items():
            got = G.check_one(name, data)
            if want is None:
                assert not got, f"§7 {name} 应该过: {got}"
            else:
                assert any(g.startswith(f"{name}: {want}") for g in got), f"§7 {name} 应该 {want} 红: {got}"
                n_bad += len(got)
            _no_secret_values("\n".join(got), f"§7 {name}")
            (Path(td) / name).write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        (Path(td) / "BROKEN_phase1.yaml").write_text("sync_config: [unclosed\n", encoding="utf-8")
        got = G.check_dir(Path(td))
        assert len(got) == 1 + n_bad, f"§7 check_dir: {len(got)}"
        assert any(g.startswith("BROKEN_phase1.yaml: yaml 解析不了") for g in got)
        _no_secret_values("\n".join(got), "§7 check_dir")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = G.main()
    assert rc == 0, f"§7 本仓 mappings 不过:\n{buf.getvalue()}"
    with patch.object(G, "GRANDFATHERED", G.GRANDFATHERED - {"TUGE_phase1.yaml"}), contextlib.redirect_stdout(io.StringIO()):
        assert G.main() == 1, "§7 反证: 名单里拿掉一份老 mapping, 本仓就该红"
    print(f"  §7 守卫: {len(cases)} 个合成 mapping 按预期过 / 红, 坏 yaml 红, 本仓过, 名单少一份就红, 报错只有键名 ✓")


# ── §8 preflight 不写库、不调模型 ─────────────────────────────────────────────────────────────────────
def check_preflight_readonly() -> None:
    import re
    src = (ROOT / "scripts" / "preflight_mapping.py").read_text(encoding="utf-8")
    assert not re.search(r"\.(table|schema|insert|upsert|update|delete|rpc)\(", src), \
        "§8 preflight 源码里出现了库调用 (读坐标只走 _common.resolve_feishu_tables)"
    assert not re.search(r"anthropic|WORKER_URL|requests\.post", src), "§8 preflight 源码里出现了模型 / worker 调用"
    wf = yaml.safe_load((ROOT / ".github/workflows/preflight.yml").read_text(encoding="utf-8"))
    daily = yaml.safe_load((ROOT / ".github/workflows/daily-sync.yml").read_text(encoding="utf-8"))
    daily_env = daily["jobs"]["sync"]["env"]
    job = wf["jobs"]["preflight"]
    want = {k: daily_env[k] for k in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")}
    step = next(s for s in job["steps"] if s.get("name") == "Preflight")
    assert {k: step["env"].get(k) for k in want} == want, "§8 Preflight 那一步要拿到和 daily-sync 同名的 Supabase secret"
    others = [s.get("name") for s in job["steps"] if s is not step and "SUPABASE" in yaml.safe_dump(s)]
    assert not others and "SUPABASE" not in yaml.safe_dump(job.get("env") or {}), f"§8 Supabase 钥匙只给 Preflight 那一步: {others}"
    text = (ROOT / ".github/workflows/preflight.yml").read_text(encoding="utf-8")
    assert not re.search(r"secrets\.(ANTHROPIC|WORKER|OPENAI)", text), "§8 preflight.yml 不该有模型 / worker 的 secret"
    assert job.get("permissions") == {"contents": "read"}, "§8 拿着 service_role 钥匙的 preflight job 只给 contents: read"
    print("  §8 preflight 源码无库调用 / 模型调用; Supabase 钥匙只给 Preflight 那一步、和 daily-sync 同名; 没有模型 secret; "
          "GITHUB_TOKEN 只读 ✓")


def main() -> int:
    checks = (check_old_unchanged, check_db_reads, check_not_ready, check_config_errors, check_masking,
              check_last4, check_guard, check_preflight_readonly)
    for fn in checks:
        try:
            fn()
        except AssertionError:
            traceback.print_exc()
            print(f"❌ {fn.__name__} 不过")
            return 1
    print(f"\ncheck_feishu_sources: {len(checks)} 节全过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
