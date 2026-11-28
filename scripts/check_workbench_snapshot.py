#!/usr/bin/env python3
"""工作台每天快照那一步的守卫 (W-63, D-169; docs/35-workbench.md 第 4 节「每天谁调快照」)。
全是合成数据: 不连库、不联网 (GitHub 的接口和 PostgREST 都换成假的)。库那一半 (函数算得对不对) 在 ci.yml 的 sql job:
scripts/check_workbench_pg.sql。

  §1 拍不拍: 夜跑跑完之后 / 手动 → 拍; 兜底定时 → 今天拍过就不动, 漂过了北京零点不动, 查不到照拍
  §2 「今天拍没拍」: 只认本 workflow 今天 (北京日期) 别的那几趟里「拍好了」那一步跑成了; 自己这一趟、昨天的、跳过的不算;
     GitHub 的接口出错 → 查不到
  §3 不会变红、只打计数和状态词: 缺 secret / 没装依赖 / SQL 没跑 / 8 秒上限 / 别的错, 都是一行、退出码 0 (--strict 才非 0);
     地址、钥匙、报错正文、回包里多出来的键一个字都不出; 拍成了才往 GITHUB_OUTPUT 写 taken=true, 而且只写一次
  §4 调用的样子: 走 truth_vault 的 rpc, 不传参数 (p_day 只给 CI); 回包的键、块名和 schemas/workbench_v1.sql 对得上
  §5 workflow 接线: 名字、三种触发 (夜跑按 name 认、任何结论; 兜底一天一趟、非整点、落在北京 20 点以后; 手动)、自己的
     concurrency、只读权限、只用两把已有的 secret + GITHUB_TOKEN、每个 run 步骤不让 job 变红、「拍好了」那一步和脚本同名;
     把 run 步骤原样丢进 bash 跑一遍 (缺 secret 时 Summary 有那一行、退出 0、「拍好了」不跑); 夜跑的 workflow 不碰它;
     看门狗盯它、认得它被停用
  §6 文档: docs/35 第 4、9 节写的是这份 workflow, 不再说「下一个 PR」

反证 (改坏之后必须变红):
  ① decide() 里去掉 skip_late 那一支 / 查不到时改成不拍                     → §1
  ② taken_today() 不排除自己这一趟 / 不看 conclusion / 按 UTC 日期算「今天」  → §2
  ③ take() 把报错正文拼进短代码 / taken_lines() 原样打印回包                 → §3
  ④ rpc 传了 p_day / 换了函数名                                              → §4
  ⑤ workflow 的 workflows 写成文件名 / 加 conclusion 过滤 / 兜底 cron 排到北京 20 点以前 / 去掉 continue-on-error /
     「拍好了」改名只改一边 / 看门狗 MAY_BE_OFF 去掉它                         → §5
跑法: cd scripts && python check_workbench_snapshot.py
"""
from __future__ import annotations

import ast
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import types
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import workbench_snapshot as W  # noqa: E402

WF = ROOT / ".github" / "workflows" / "workbench-snapshot.yml"
SQL = ROOT / "schemas" / "workbench_v1.sql"
DOC = ROOT / "docs" / "35-workbench.md"
UTC = timezone.utc

# 合成的金丝雀: 哪一个出现在输出里都算漏
URL_CANARY = "https://canary-ref.supabase.example"
KEY_CANARY = "sb_secret_CANARYKEYVALUE0123456789"
ERR_CANARY = "CANARY_ERROR_BODY 0123456789abcdef01234567"
REPLY_CANARIES = ("CANARYNOTE01", "CANARYPROJ_phase9", "CANARYBLOCK", "CANARYACCT")
DB_ENV = {"SUPABASE_URL": URL_CANARY, "SUPABASE_SERVICE_ROLE_KEY": KEY_CANARY}


def bj(y: int, mo: int, d: int, h: int, mi: int = 0) -> datetime:
    return datetime(y, mo, d, h, mi, tzinfo=W.BJ)


def _no_leak(what: str, text: str) -> None:
    for c in (URL_CANARY, KEY_CANARY, ERR_CANARY, "CANARY_ERROR", *REPLY_CANARIES):
        assert c not in text, f"{what}: 输出里出现了 {c!r}:\n{text}"


class FakeAPIError(Exception):
    """长得像 postgrest 的 APIError: 带 code, 正文里有不该打出来的东西。"""

    def __init__(self, code: str):
        super().__init__(f"{ERR_CANARY} {URL_CANARY} {KEY_CANARY}")
        self.code = code
        self.message = ERR_CANARY


REPLY = {"day": "2026-11-28", "rule_version": "wb-v1", "projects": 5, "took_ms": 2034, "outcomes_new": 12,
         "items": {"accounts": 1234, "content_counts": 40, "content_notes": 61, "watch_24h": 9, "watch_72h": 7,
                   "exposure_hints": 61, "CANARYBLOCK": 3},
         "note_id": "CANARYNOTE01", "project_id": "CANARYPROJ_phase9", "account_id": "CANARYACCT"}


def run_main(argv, *, env, call=None, api=None, now=None):
    """跑一次 main, 回 (退出码, 打出来的字, GITHUB_OUTPUT 里写的行)。"""
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / "out"
        out_path.write_text("", encoding="utf-8")
        e = dict(env, GITHUB_OUTPUT=str(out_path))
        calls: list = []

        def counted():
            calls.append(1)
            return (call or (lambda: REPLY))()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = W.main(argv, call=counted, api=api, now=now, env=e)
        return rc, buf.getvalue(), out_path.read_text(encoding="utf-8").splitlines(), len(calls)


# ── §1 ────────────────────────────────────────────────────────────────────────
def check_decide() -> None:
    asked: list = []

    def seen(v):
        def f():
            asked.append(1)
            return v
        return f
    for ev in ("workflow_run", "workflow_dispatch"):
        for h in (1, 10, 21, 23):
            assert W.decide(ev, bj(2026, 11, 28, h), seen(True)) == ("take", None), (ev, h)
    assert asked == [], "夜跑之后那一趟和手动的都不查「今天拍没拍」"
    assert W.decide("schedule", bj(2026, 11, 28, 22, 53), seen(True)) == ("skip_taken", True)
    assert W.decide("schedule", bj(2026, 11, 28, 23, 59), seen(False)) == ("take", False)
    assert W.decide("schedule", bj(2026, 11, 28, 22, 53), seen(None)) == ("take", None), "查不到就照拍"
    assert W.decide("schedule", bj(2026, 11, 28, 20, 0), seen(False)) == ("take", False)
    n = len(asked)
    for h in (0, 1, 7, 19):
        assert W.decide("schedule", bj(2026, 11, 29, h, 30), seen(False)) == ("skip_late", None), h
    assert len(asked) == n, "漂过了零点就不拍, 也不用查"
    assert W.FALLBACK_FROM_HOUR == 20
    print("  §1 夜跑之后 / 手动 → 拍; 兜底: 拍过了不动、过了零点不动、查不到照拍 ✓")


# ── §2 ────────────────────────────────────────────────────────────────────────
def _run(rid, created_utc: str, steps):
    return rid, {"id": rid, "created_at": created_utc}, [{"steps": steps}]


def fake_api(runs, fail_on: str = ""):
    seen: list = []

    def api(path: str):
        seen.append(path)
        if fail_on and fail_on in path:
            raise OSError("HTTP Error 502")
        if path.startswith(f"actions/workflows/{W.WORKFLOW_FILE}/runs"):
            return {"workflow_runs": [r for _i, r, _j in runs]}
        m = re.fullmatch(r"actions/runs/(\d+)/jobs\?per_page=10", path)
        assert m, f"只许读本 workflow 的运行列表和某一趟的 job: {path}"
        return {"jobs": next(j for i, _r, j in runs if str(i) == m.group(1))}
    return api, seen


def check_taken_today() -> None:
    today = date(2026, 11, 28)
    ok = [{"name": "Set up job", "conclusion": "success"}, {"name": "拍快照 (一次 PostgREST 调用 · 不会让 job 变红)",
                                                            "conclusion": "success"},
          {"name": W.MARKER_STEP, "conclusion": "success"}]
    skipped = ok[:2] + [{"name": W.MARKER_STEP, "conclusion": "skipped"}]
    # 北京今天 00:30 = UTC 昨天 16:30: 算今天
    api, _ = fake_api([_run(11, "2026-11-27T16:30:00Z", ok)])
    assert W.taken_today(api, today, "99") is True
    # UTC 今天 15:59 = 北京今天 23:59: 算今天; UTC 今天 16:01 = 北京明天: 不算
    api, _ = fake_api([_run(12, "2026-11-28T15:59:00Z", ok)])
    assert W.taken_today(api, today, "99") is True
    api, _ = fake_api([_run(13, "2026-11-28T16:01:00Z", ok)])
    assert W.taken_today(api, today, "99") is False, "按北京日期算「今天」"
    # 北京昨天 23:00 = UTC 昨天 15:00: 不算
    api, seen = fake_api([_run(14, "2026-11-27T15:00:00Z", ok)])
    assert W.taken_today(api, today, "99") is False and not any("/jobs" in p for p in seen), "昨天的不用看 job"
    # 「拍好了」被跳过 (没拍成) 不算; 自己这一趟不算
    api, _ = fake_api([_run(15, "2026-11-28T10:00:00Z", skipped)])
    assert W.taken_today(api, today, "99") is False
    api, _ = fake_api([_run(16, "2026-11-28T10:00:00Z", ok)])
    assert W.taken_today(api, today, "16") is False, "自己这一趟不算"
    # 同名但没跑成 (cancelled / None) 不算; 前一趟没拍成、后一趟拍成了 → 拍过了
    api, _ = fake_api([_run(17, "2026-11-28T10:00:00Z", ok[:2] + [{"name": W.MARKER_STEP, "conclusion": None}]),
                       _run(18, "2026-11-28T09:00:00Z", skipped)])
    assert W.taken_today(api, today, "99") is False
    api, _ = fake_api([_run(19, "2026-11-28T12:00:00Z", skipped), _run(20, "2026-11-28T11:00:00Z", ok)])
    assert W.taken_today(api, today, "99") is True
    # 接口出错 / 回包坏了 → 查不到
    api, _ = fake_api([_run(21, "2026-11-28T10:00:00Z", ok)], fail_on="/jobs")
    assert W.taken_today(api, today, "99") is None
    api, _ = fake_api([], fail_on="/runs")
    assert W.taken_today(api, today, "99") is None
    assert W.taken_today(lambda p: {"workflow_runs": "坏"}, today, "99") is None
    assert W.taken_today(lambda p: {"workflow_runs": []}, today, "99") is False
    # 没有 token / 仓名就不连 GitHub (查不到 → 照拍)
    rc, out, outs, n = run_main(["--event", "schedule"], env=dict(DB_ENV), now=bj(2026, 11, 28, 22, 53))
    assert rc == 0 and n == 1 and "查不到今天拍没拍" in out and outs == ["taken=true"], (rc, out, outs)
    print("  §2 今天拍没拍: 北京日期、别的几趟、「拍好了」跑成了才算; 接口出错是查不到 ✓")


# ── §3 ────────────────────────────────────────────────────────────────────────
def check_never_red() -> None:
    now = bj(2026, 11, 28, 19, 40)
    # 拍好了: 只有计数和状态词; 回包里多的键、认不出的块名都不出; GITHUB_OUTPUT 只写一行 taken=true
    rc, out, outs, n = run_main(["--event", "workflow_run"], env=dict(DB_ENV), now=now)
    assert rc == 0 and n == 1 and outs == ["taken=true"], (rc, outs)
    assert "拍好了" in out and "北京 2026-11-28" in out and "规则 wb-v1" in out and "5 个活跃项目" in out and "2,034 毫秒" in out
    assert "账号底子 1,234" in out and "投流前后 0" in out and "认不出的块 3" in out and "12 笔" in out, out
    assert "夜跑跑完之后那一趟" in out
    _no_leak("拍好了", out)
    # 回包不是 dict / 值不是数 → 不打印
    rc, out, outs, _ = run_main([], env=dict(DB_ENV), now=now, call=lambda: [ERR_CANARY])
    assert rc == 0 and "回包认不出" in out and outs == ["taken=true"]
    _no_leak("回包认不出", out)
    weird = {"day": ERR_CANARY, "rule_version": URL_CANARY, "projects": "5", "took_ms": True, "items": {"accounts": KEY_CANARY}}
    rc, out, _, _ = run_main([], env=dict(DB_ENV), now=now, call=lambda: weird)
    assert rc == 0 and "账号底子 0" in out and "个活跃项目" not in out
    _no_leak("回包的值不对", out)

    cases = [
        ("缺 secret", {"SUPABASE_URL": URL_CANARY}, None, "没配 SUPABASE_SERVICE_ROLE_KEY", 0),
        ("没装依赖", DB_ENV, W.NoDeps(), "没装 supabase", 1),
        ("SQL 没跑 (PGRST202)", DB_ENV, FakeAPIError("PGRST202"), "还没建", 1),
        ("SQL 没跑 (42883)", DB_ENV, FakeAPIError("42883"), "还没建", 1),
        ("8 秒上限", DB_ENV, FakeAPIError("57014"), "8 秒上限 (57014)", 1),
        ("别的库错", DB_ENV, FakeAPIError("XX000"), "调用失败 (FakeAPIError:XX000)", 1),
        ("连不上", DB_ENV, ConnectionError(f"{URL_CANARY} {ERR_CANARY}"), "调用失败 (ConnectionError)", 1),
        ("钥匙格式不对", DB_ENV, RuntimeError(f"{KEY_CANARY} 不是 service_role"), "调用失败 (RuntimeError)", 1),
    ]
    for what, env, exc, want, ncall in cases:
        def boom(exc=exc):
            raise exc
        for ev in ("workflow_run", "workflow_dispatch"):
            rc, out, outs, n = run_main(["--event", ev], env=dict(env), now=now, call=boom)
            assert rc == 0 and want in out and outs == ["taken=false"] and n == ncall, (what, ev, rc, out, outs, n)
            assert len(out.strip().splitlines()) == 1, f"{what}: 只打一行: {out}"
            _no_leak(what, out)
            if what != "缺 secret" and what != "没装依赖" and "还没建" not in want:
                assert "兜底定时" in out, f"{what}: 要说兜底定时会再试"
            rc, _o, _x, _n = run_main(["--event", ev, "--strict"], env=dict(env), now=now, call=boom)
            assert rc == 2, f"{what}: --strict 才非 0"
    # 跳过的两种: 退出 0, 不调用, taken=false
    api, _ = fake_api([_run(31, "2026-11-28T10:00:00Z", [{"name": W.MARKER_STEP, "conclusion": "success"}])])
    rc, out, outs, n = run_main(["--event", "schedule", "--strict"], env=dict(DB_ENV), api=api, now=bj(2026, 11, 28, 22, 53))
    assert rc == 0 and n == 0 and "已经拍过了" in out and outs == ["taken=false"], (rc, out, outs, n)
    rc, out, outs, n = run_main(["--event", "schedule", "--strict"], env=dict(DB_ENV), api=api, now=bj(2026, 11, 29, 0, 40))
    assert rc == 0 and n == 0 and "过了零点" in out and outs == ["taken=false"], (rc, out, outs, n)
    # 兜底: 查过了今天没拍 → 拍, 不多那一行「查不到」
    api, _ = fake_api([])
    rc, out, outs, n = run_main(["--event", "schedule"], env=dict(DB_ENV), api=api, now=bj(2026, 11, 28, 22, 53))
    assert rc == 0 and n == 1 and "兜底定时" in out and "查不到" not in out and outs == ["taken=true"], (out, outs)
    # 不认识的触发方式: 什么都不做
    rc, out, outs, n = run_main(["--event", "push"], env=dict(DB_ENV), now=now)
    assert rc == 0 and n == 0 and "不认识" in out and outs == ["taken=false"]
    # 没给 --event: 读 GITHUB_EVENT_NAME; 再没有就当手动
    rc, out, _, n = run_main([], env=dict(DB_ENV, GITHUB_EVENT_NAME="workflow_run"), now=now)
    assert n == 1 and "夜跑跑完之后" in out
    rc, out, _, n = run_main([], env=dict(DB_ENV), now=now)
    assert n == 1 and "(手动)" in out
    # 短代码只要类名和像样的错误码
    assert W._status_of(FakeAPIError("PGRST301")) == "FakeAPIError:PGRST301"
    assert W._status_of(FakeAPIError(f"{ERR_CANARY}")) == "FakeAPIError"
    assert W._status_of(ValueError(KEY_CANARY)) == "ValueError"
    print("  §3 缺 secret / 没装依赖 / 没建 / 超时 / 别的错: 一行、退出 0、不漏地址钥匙正文; 拍成了才写 taken=true ✓")


# ── §4 ────────────────────────────────────────────────────────────────────────
def check_call_shape() -> None:
    class Sb:
        def __init__(self):
            self.calls: list = []

        def schema(self, name):
            self._schema = name
            return self

        def rpc(self, fn, args):
            self.calls.append((self._schema, fn, args))
            return self

        def execute(self):
            return types.SimpleNamespace(data=dict(REPLY))
    import _common
    sb = Sb()
    old = _common.get_supabase_client
    try:
        _common.get_supabase_client = lambda: sb
        assert W.default_call()["projects"] == 5
    finally:
        _common.get_supabase_client = old
    assert sb.calls == [("truth_vault", "workbench_take_snapshot", {})], f"只调一次、走 truth_vault、不传 p_day: {sb.calls}"

    src = (HERE / "workbench_snapshot.py").read_text(encoding="utf-8")
    code = re.sub(r'(?s)""".*?"""', "", src)
    assert code.count(".rpc(") == 1 and "rpc(FUNCTION, {})" in code and W.FUNCTION == "workbench_take_snapshot"
    for verb in (".table(", ".upsert(", ".insert(", ".delete(", ".update(", ".storage", "execute_sql", "p_day",
                 "method=", "data=", "tempfile", ".write_text(", ".write_bytes("):
        assert verb not in code.replace("sys.path.insert(", ""), f"workbench_snapshot.py 里出现了 {verb}"
    assert len(re.findall(r"(?<![\w.])open\(", code)) == 1 and 'open(path, "a"' in code, "只往 GITHUB_OUTPUT 追加一行"
    assert code.count("https://") == 1 and "https://api.github.com/repos/" in code, "只连 GitHub 的只读接口 (库走 _common 的客户端)"

    sql = SQL.read_text(encoding="utf-8")
    assert "CREATE OR REPLACE FUNCTION truth_vault.workbench_take_snapshot(p_day DATE DEFAULT NULL)" in sql, "p_day 有缺省, 不传才行"
    assert "GRANT EXECUTE ON FUNCTION truth_vault.workbench_take_snapshot(DATE) TO service_role;" in sql
    m = re.search(r"RETURN jsonb_build_object\((.*?)\);\s*END", sql, re.S)
    assert m, "找不到快照函数的 RETURN"
    keys = set(re.findall(r"'(\w+)',", m.group(1)))
    assert keys == {"day", "rule_version", "projects", "items", "outcomes_new", "took_ms"}, f"回包的键变了: {sorted(keys)}"
    m = re.search(r"block\s+TEXT NOT NULL CHECK \(block IN \((.*?)\)\)", sql, re.S)
    assert m and set(re.findall(r"'(\w+)'", m.group(1))) == set(W.BLOCKS), "块名和 snapshot_items 的 CHECK 对不上"
    assert re.search(r"c_rule_version\s+CONSTANT TEXT\s+:= '(wb-v\d+)'", sql).group(1) and W._RULE.fullmatch("wb-v1")
    print("  §4 一次 rpc、truth_vault、不传参数; 回包的键和块名和 SQL 对得上; 不碰别的表、不写文件 (除了 GITHUB_OUTPUT) ✓")


# ── §5 ────────────────────────────────────────────────────────────────────────
def check_workflow() -> None:
    import yaml
    wf_dir = WF.parent
    raw = WF.read_text(encoding="utf-8")
    wf = yaml.safe_load(raw)
    assert wf["name"] == "Workbench snapshot"
    on = wf[True]
    assert set(on) == {"workflow_run", "schedule", "workflow_dispatch"}, set(on)
    daily_name = yaml.safe_load((wf_dir / "daily-sync.yml").read_text(encoding="utf-8"))["name"]
    assert on["workflow_run"] == {"workflows": [daily_name], "types": ["completed"]}, \
        f"夜跑跑完 (任何结论、任何分支) 都起一趟; workflows 写的是 workflow 的 name ({daily_name!r}), 不是文件名: {on['workflow_run']}"
    assert not on["workflow_dispatch"], "手动触发没有输入: 点了就拍"
    assert len(on["schedule"]) == 1
    mi, hr, *rest = on["schedule"][0]["cron"].split()
    assert rest == ["*", "*", "*"] and mi.isdigit() and hr.isdigit(), "兜底一天一趟, 固定的分和时"
    mi, hr = int(mi), int(hr)
    assert mi % 5 != 0, "非整点分钟 (D-064)"
    bj_min = (hr * 60 + mi + 8 * 60) % (24 * 60)
    assert 22 * 60 + 30 <= bj_min <= 23 * 60 + 30, f"兜底排在北京约 23 点: 现在是北京 {bj_min // 60}:{bj_min % 60:02d}"
    assert bj_min // 60 >= W.FALLBACK_FROM_HOUR, "兜底的点要在 FALLBACK_FROM_HOUR 之后, 不然它天天当自己漂过了零点"
    assert "22:53" in raw and f"{hr:02d}:{mi:02d} UTC" in raw, "注释里的时刻和 cron 一致"

    groups = {}
    for p in sorted(wf_dir.glob("*.yml")):
        g = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("concurrency")
        if isinstance(g, dict):
            groups.setdefault(str(g.get("group")), []).append(p.name)
    assert wf["concurrency"] == {"group": "workbench-snapshot", "cancel-in-progress": False}
    assert groups["workbench-snapshot"] == [WF.name], "concurrency 组是它自己的, 不和夜跑共用"

    assert list(wf["jobs"]) == ["snapshot"], "一个 job"
    job = wf["jobs"]["snapshot"]
    assert "if" not in job, "不按夜跑的结论过滤: 夜跑红了也拍"
    assert job["permissions"] == {"actions": "read", "contents": "read"}
    secrets = set(re.findall(r"secrets\.([A-Z_]+)", raw))
    assert secrets == {"SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "GITHUB_TOKEN"}, f"只用两把已有的 secret 和 GITHUB_TOKEN: {secrets}"
    known = set(re.findall(r"secrets\.([A-Z_]+)", (wf_dir / "daily-sync.yml").read_text(encoding="utf-8")))
    assert secrets - {"GITHUB_TOKEN"} <= known, "不加新 secret"
    assert "vars." not in raw and not any("upload-artifact" in str(s.get("uses")) for s in job["steps"])

    steps = job["steps"]
    run_steps = [s for s in steps if s.get("run")]
    snap = next(s for s in steps if s.get("id") == "snap")
    marker = steps[-1]
    assert marker["name"] == W.MARKER_STEP, f"「拍好了」那一步和 workbench_snapshot.py 的 MARKER_STEP 同名: {marker['name']!r}"
    assert sum(1 for s in steps if s.get("name") == W.MARKER_STEP) == 1
    assert re.sub(r"\s+", "", marker["if"]) == "steps.snap.outputs.taken=='true'", marker["if"]
    assert "continue-on-error" not in marker and marker["run"].startswith("echo ") and "$" not in marker["run"]
    for s in run_steps:
        if s is marker:
            continue
        assert s.get("continue-on-error") is True, f"{s.get('name')}: run 步骤不许让 job 变红"
    assert all(isinstance(s.get("timeout-minutes"), int) for s in run_steps)
    assert sum(s["timeout-minutes"] for s in run_steps) + 5 <= job["timeout-minutes"], \
        "每个 run 步骤自己的时限加起来比 job 的短 (撞 job 的时限是 cancelled, continue-on-error 管不了)"
    runs = "\n".join(s["run"] for s in run_steps)
    assert "python workbench_snapshot.py --event \"$GITHUB_EVENT_NAME\"" in snap["run"] and snap["working-directory"] == "scripts"
    assert "GITHUB_STEP_SUMMARY" in snap["run"] and "|| echo" in snap["run"]
    for bad in ("--strict", "exit 1", "2>&1", "<<", "set -x", "curl "):
        assert bad not in runs, f"workflow 里出现了 {bad}"
    assert "first_image" not in raw, "check_first_image.py 钉着: 别的 workflow 不提首图的脚本"

    # 把「拍快照」那一步原样丢进 bash: 缺 secret 时 Summary 里是那一行, 退出 0, taken=false (「拍好了」不跑)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "bin").mkdir()
        os.symlink(sys.executable, t / "bin" / "python")
        for name in ("summary", "output"):
            (t / name).write_text("", encoding="utf-8")
        env = {k: v for k, v in os.environ.items()
               if k not in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "GH_TOKEN", "GITHUB_REPOSITORY", "PYTHONPATH")}
        env.update(PATH=f"{t / 'bin'}{os.pathsep}{env.get('PATH', '')}", RUNNER_TEMP=tmp, GITHUB_EVENT_NAME="workflow_run",
                   GITHUB_STEP_SUMMARY=str(t / "summary"), GITHUB_OUTPUT=str(t / "output"))
        p = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", snap["run"]], cwd=HERE, env=env,
                           capture_output=True, text=True, timeout=120)
        summ = (t / "summary").read_text(encoding="utf-8")
        assert p.returncode == 0, (p.returncode, p.stdout, p.stderr)
        assert "没配 SUPABASE_URL、SUPABASE_SERVICE_ROLE_KEY, 没拍" in summ and summ.strip() == p.stdout.strip(), (summ, p.stdout)
        assert (t / "output").read_text(encoding="utf-8").splitlines() == ["taken=false"]
        assert "::warning::" not in p.stdout
        # 脚本自己崩了 (这里垫一个直接退 1 的 python): 只打一行 warning, 照样退 0
        shutil.rmtree(t / "bin")
        (t / "bin").mkdir()
        (t / "bin" / "python").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        (t / "bin" / "python").chmod(0o755)
        p = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", snap["run"]], cwd=HERE, env=env,
                           capture_output=True, text=True, timeout=60)
        assert p.returncode == 0 and "::warning::工作台快照这一步没有正常结束" in p.stdout, (p.returncode, p.stdout, p.stderr)

    # 夜跑那几个 workflow 不碰它 (不共用 job、锁和行)
    for other in ("daily-sync.yml", "features-sync.yml", "first-image-sync.yml"):
        text = (wf_dir / other).read_text(encoding="utf-8")
        assert "workbench" not in text.lower(), f"{other} 不该提工作台快照"
    # 看门狗: 盯它的兜底定时; 文档写的停法是停用 workflow, 看门狗要认得 (check_sync_watchdog.py ⑭)
    wd = yaml.safe_load((wf_dir / "sync-watchdog.yml").read_text(encoding="utf-8"))
    body = next(s["run"] for s in wd["jobs"]["watch"]["steps"] if s.get("run") and "WATCHED" in s["run"])
    tree = ast.parse(textwrap.dedent(re.search(r"python - <<'PY'\n(.*?)\n\s*PY\s*$", body, re.S).group(1)))
    lit = {t.id: n.value for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    watched = {e[0]: e for e in ast.literal_eval(lit["WATCHED"])}
    assert WF.name in watched and len(watched[WF.name]) == 2, "看门狗按默认 26 小时窗口盯它"
    off = ast.literal_eval(lit["MAY_BE_OFF"])
    assert WF.name in off and not off & {"daily-sync.yml", "features-sync.yml"}, off
    print("  §5 workflow: 夜跑按 name 认、兜底北京 22:53 一趟、手动; 自己的组、只读权限、不加 secret; 原样跑一遍不红; 看门狗盯它 ✓")


# ── §6 ────────────────────────────────────────────────────────────────────────
def check_docs() -> None:
    doc = DOC.read_text(encoding="utf-8")
    sec4 = doc[doc.index("**每天谁调快照**"):doc.index("**这份 SQL 就是开关。**")]
    for needle in ("`.github/workflows/workbench-snapshot.yml`", "**Workbench snapshot**", "`scripts/workbench_snapshot.py`",
                   "`SUPABASE_URL`", "`SUPABASE_SERVICE_ROLE_KEY`", "22:53", "「拍好了」", "过了北京零点", "看门狗"):
        assert needle in sec4, f"docs/35 第 4 节「每天谁调快照」里没写 {needle}"
    assert "暂名" not in sec4
    assert "下一个 PR" not in doc, "docs/35 还在说快照的 workflow 是下一个 PR"
    sql_head = SQL.read_text(encoding="utf-8").split("BEGIN;", 1)[0]
    assert "下一个 PR" not in sql_head and "workbench-snapshot.yml" in sql_head, "SQL 文件头说的每天谁调快照要跟上"
    for text in ((HERE / "workbench_snapshot.py").read_text(encoding="utf-8").split('"""')[1], __doc__ or ""):
        for rel in set(re.findall(r"(?:scripts|schemas|docs)/[\w./-]+\.(?:py|sql|md)", text)):
            assert (ROOT / rel).is_file(), f"点名的 {rel} 不存在"
    print("  §6 docs/35 第 4、9 节和 SQL 文件头写的是这份 workflow ✓")


def main() -> int:
    check_decide()
    check_taken_today()
    check_never_red()
    check_call_shape()
    check_workflow()
    check_docs()
    print("\ncheck_workbench_snapshot: 6 节全过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
